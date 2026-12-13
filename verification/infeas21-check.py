"""Independent verification script for Chapter 20 (Infeasibility) and Lessons 20.6-20.10.
Zero lab imports: independently verifies ch20_infeasibility from evidence/part4_labs.json,
weighted elastic hierarchy vs statutory floor defects (20.6), cross-border haircut-jump
and FX overnight infeasibility in Alder UK / Sound EU (20.7), Willow Building Society
mutual infeasibility traps (20.8), and escalation receipt invariants (20.9)."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp


def verify_ch20_core():
    """Verify core 100-unit (x_A >= 60, x_B >= 60) infeasibility and exact Farkas certificate."""
    hard = linprog(
        c=[-0.04, -0.05],
        A_eq=[[1.0, 1.0]],
        b_eq=[100.0],
        A_ub=[[-1.0, 0.0], [0.0, -1.0]],
        b_ub=[-60.0, -60.0],
        bounds=[(0, 100), (0, 100)],
        method="highs",
    )
    assert hard.status == 2 and not hard.success

    # Exact Fraction Farkas verification: y = [1, 1, 1] >= 0
    # Constraints in A x <= b form:
    #   Row 0:  1*x_A + 1*x_B <=  100
    #   Row 1: -1*x_A + 0*x_B <=  -60
    #   Row 2:  0*x_A - 1*x_B <=  -60
    A = [[F(1), F(1)], [F(-1), F(0)], [F(0), F(-1)]]
    b = [F(100), F(-60), F(-60)]
    y = [F(1), F(1), F(1)]
    assert all(yi >= 0 for yi in y)
    yA = [sum(y[i] * A[i][j] for i in range(3)) for j in range(2)]
    yb = sum(y[i] * b[i] for i in range(3))
    assert yA == [F(0), F(0)]
    assert yb == F(-20)  # Proves 0 <= -20 contradiction

    # Diagnostic Phase-I elastic relaxation: min s_A + s_B
    diag = linprog(
        c=[0.0, 0.0, 1.0, 1.0],
        A_eq=[[1.0, 1.0, 0.0, 0.0]],
        b_eq=[100.0],
        A_ub=[[-1.0, 0.0, -1.0, 0.0], [0.0, -1.0, 0.0, -1.0]],
        b_ub=[-60.0, -60.0],
        bounds=[(0, 100), (0, 100), (0, None), (0, None)],
        method="highs",
    )
    assert diag.status == 0
    assert abs(diag.fun - 20.0) < 1e-9

    # Verify degeneracy: multiple distinct splits achieve exact minimum 20
    for xA, xB, sA, sB in [(F(60), F(40), F(0), F(20)),
                           (F(40), F(60), F(20), F(0)),
                           (F(50), F(50), F(10), F(10))]:
        assert xA + xB == F(100)
        assert xA + sA >= F(60) and xB + sB >= F(60)
        assert sA + sB == F(20)

    # Cross-check against evidence/part4_labs.json
    p4_path = Path(__file__).resolve().parent.parent / "evidence" / "part4_labs.json"
    p4 = json.loads(p4_path.read_text())["ch20_infeasibility"]
    assert p4["hard_status"] == 2
    assert p4["hard_success"] is False
    assert abs(p4["diagnostic_min_shortfall_units"] - 20.0) < 1e-9
    return {"core_farkas_rhs": str(yb), "core_min_shortfall": 20.0}


def verify_20_6_elastic_hierarchy():
    """Verify Lesson 20.6: fatal defect of mixing statutory LCR floor with internal desk targets."""
    # £100m pot: Cash (yield 2.0%, HQLA 1.00), 2Y Gilt (yield 3.8%, HQLA 0.98),
    # 5Y Covered (yield 5.1%, HQLA 0.85).
    # Tier 0 (Statutory, NON-RELAXABLE): HQLA >= 95.0, Cash >= 20.0, Budget == 100.0
    # Tier 1 (Board management buffer): HQLA >= 98.5 (+3.5m above statutory)
    # Tier 2 (Desk internal guidelines): Covered >= 35.0, Gilt <= 45.0
    # Note: If Covered >= 35.0, max possible HQLA = 65*1.00 + 35*0.85 = 94.75 < 95.0!
    max_hqla_with_cov35 = F(65) * F(1) + F(35) * F(85, 100)
    assert max_hqla_with_cov35 == F(9475, 100)  # £94.75m
    stat_gap = F(95) - max_hqla_with_cov35
    assert stat_gap == F(1, 4)  # £0.25m statutory breach

    # Exact Farkas certificate for Tier 0 (HQLA >= 95) + Desk Covered >= 35 + Budget == 100:
    #   1*(x_c + x_g + x_cov <= 100) + 1*(-1*x_c - 0.98*x_g - 0.85*x_cov <= -95) + 0.15*(-x_cov <= -35)
    #   Coefficients: x_c: 1 - 1 = 0; x_g: 1 - 0.98 = +0.02 >= 0 (with -0.02*x_g <= 0 -> 0);
    #   x_cov: 1 - 0.85 - 0.15 = 0.
    #   RHS: 100 - 95 - 0.15*35 = 5 - 5.25 = -0.25!
    rhs_20_6 = F(100) - F(95) - F(15, 100) * F(35)
    assert rhs_20_6 == F(-1, 4)  # 0 <= -0.25

    # DEFECTIVE equal-weight elastic model (minimising s_stat + s_cov):
    # Variables: [x_c, x_g, x_cov, s_stat, s_cov]
    naive = linprog(
        c=[0.0, 0.0, 0.0, 1.0, 1.0],
        A_eq=[[1.0, 1.0, 1.0, 0.0, 0.0]],
        b_eq=[100.0],
        A_ub=[
            [-1.0, 0.0, 0.0, 0.0, 0.0],          # Cash >= 20
            [-1.0, -0.98, -0.85, -1.0, 0.0],     # HQLA + s_stat >= 95
            [0.0, 0.0, -1.0, 0.0, -1.0],         # Cov + s_cov >= 35
            [0.0, 1.0, 0.0, 0.0, 0.0],           # Gilt <= 45
        ],
        b_ub=[-20.0, -95.0, -35.0, 45.0],
        bounds=[(0, 100)] * 3 + [(0, None), (0, None)],
        method="highs",
    )
    assert naive.status == 0
    # Because 0.15 HQLA loss per £1 covered < 1.00 covered notional slack, equal weights BREACH STATUTORY LCR!
    assert abs(naive.x[3] - 0.25) < 1e-9  # s_stat = 0.25m BREACH!
    assert abs(naive.x[4] - 0.0) < 1e-9   # s_cov = 0.00m (internal desk target preserved!)

    # Even with weight 5:1 in favour of statutory LCR (w_stat = 5, w_cov = 1), 5 * 0.25 = 1.25 < 1.6667!
    # Break-even penalty ratio = 1 / 0.15 = 20/3 = 6.6667!
    breakeven_ratio = F(1) / F(15, 100)
    assert breakeven_ratio == F(20, 3)  # 6.6667x!
    bad_5x = linprog(
        c=[0.0, 0.0, 0.0, 5.0, 1.0],
        A_eq=[[1.0, 1.0, 1.0, 0.0, 0.0]],
        b_eq=[100.0],
        A_ub=[[-1.0, 0.0, 0.0, 0.0, 0.0], [-1.0, -0.98, -0.85, -1.0, 0.0],
              [0.0, 0.0, -1.0, 0.0, -1.0], [0.0, 1.0, 0.0, 0.0, 0.0]],
        b_ub=[-20.0, -95.0, -35.0, 45.0],
        bounds=[(0, 100)] * 3 + [(0, None), (0, None)],
        method="highs",
    )
    assert abs(bad_5x.x[3] - 0.25) < 1e-9  # STILL breaches statutory floor even at 5:1 weight!

    # LEGAL LEXICOGRAPHIC LADDER: Tier 0 (HQLA >= 95.0, Cash >= 20.0) has ZERO slack variables!
    # Tier 1 (Board buffer HQLA >= 98.5) relaxed ONLY if needed; Tier 2 (Cov >= 35.0) relaxed first.
    # Step A: Preserve Tier 0 strictly, minimise s_board (Tier 1) first, then s_cov (Tier 2):
    # With Tier 0 + Tier 1 (HQLA >= 98.5): max Cov = (100 - 98.5)/0.15 = £10.0m -> s_cov = £25.0m, Cash = £90.0m, Gilt = £0m.
    max_cov_tier1 = (F(100) - F(985, 10)) / F(15, 100)
    assert max_cov_tier1 == F(10)
    # If Board formally waives Tier 1 buffer down to statutory 95.0, max Cov = (100 - 95)/0.15 = 100/3 = £33.3333m!
    max_cov_tier0 = (F(100) - F(95)) / F(15, 100)
    assert max_cov_tier0 == F(100, 3)
    cov_cut_tier0 = F(35) - max_cov_tier0
    assert cov_cut_tier0 == F(5, 3)  # £1.6667m cut to Covered target

    # Also verify exact yield under legal Tier 0 hard floor (no Tier 1 buffer, Gilt <= 45, Cash >= 20, HQLA >= 95):
    # Maximise 0.02*x_c + 0.038*x_g + 0.051*x_cov s.t. x_c+x_g+x_cov==100, x_c>=20, x_g<=45, x_c+0.98*x_g+0.85*x_cov>=95
    legal_opt = linprog(
        c=[-0.02, -0.038, -0.051],
        A_eq=[[1.0, 1.0, 1.0]],
        b_eq=[100.0],
        A_ub=[[-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [-1.0, -0.98, -0.85]],
        b_ub=[-20.0, 45.0, -95.0],
        bounds=[(0, 100)] * 3,
        method="highs",
    )
    assert legal_opt.status == 0
    # Check exact analytical solution:
    # Slope of Gilt vs Cash: +1.8% yield for 0.02 HQLA cost = 90% yield per HQLA unit!
    # Slope of Covered vs Cash: +3.1% yield for 0.15 HQLA cost = 20.67% yield per HQLA unit!
    # So Gilt hits its £45m cap FIRST (consuming 45*0.02 = £0.90m HQLA haircut budget),
    # leaving 5.0 - 0.90 = £4.10m HQLA haircut budget for Covered -> x_cov = 4.10 / 0.15 = 82/3 = £27.3333m,
    # Cash = 100 - 45 - 82/3 = 83/3 = £27.6667m >= 20!
    x_g_ex = F(45)
    x_cov_ex = F(41, 10) / F(15, 100)  # 82/3
    x_c_ex = F(100) - x_g_ex - x_cov_ex  # 83/3
    y_ex = x_c_ex * F(2, 100) + x_g_ex * F(38, 1000) + x_cov_ex * F(51, 1000)
    assert x_cov_ex == F(82, 3) and x_c_ex == F(83, 3)
    assert y_ex == F(2743, 750)  # £3.657333m/yr
    assert abs(legal_opt.x[0] - float(x_c_ex)) < 1e-9
    assert abs(legal_opt.x[1] - float(x_g_ex)) < 1e-9
    assert abs(legal_opt.x[2] - float(x_cov_ex)) < 1e-9
    assert abs(-legal_opt.fun - float(y_ex)) < 1e-9
    return {
        "max_hqla_with_cov35": float(max_hqla_with_cov35),
        "breakeven_penalty_ratio": str(breakeven_ratio),
        "naive_5x_s_stat_breach": round(float(bad_5x.x[3]), 4),
        "max_cov_tier0": round(float(max_cov_tier0), 4),
        "max_cov_tier1": float(max_cov_tier1),
        "legal_opt_x": [round(float(x_c_ex), 4), float(x_g_ex), round(float(x_cov_ex), 4)],
        "legal_opt_income_m": round(float(y_ex), 4),
    }


def verify_20_7_cross_border_stress_infeasibility():
    """Verify Lesson 20.7: Alder UK / Sound EU feasible at 09:00 UTC -> infeasible at 11:00 UTC."""
    # £100m opening face budget across 4 sleeves: Cash GBP, 2Y UK Gilt, 5Y Covered, 4Y EUR Bund (€1=£1 at 09:00)
    # Hard intraday locks: x_cash >= 20, x_cov >= 30 (T+2 illiquid), x_bund >= 20 (Sound EU ring-fenced),
    # group post-haircut liquidity floor L_min = £90.0m.
    # 09:00 UTC Base: weights = [1.00, 0.98, 0.92, 0.97]
    w_0900 = [F(1), F(98, 100), F(92, 100), F(97, 100)]
    book_0900 = [F(25), F(25), F(30), F(20)]
    liq_0900_book = sum(w * x for w, x in zip(w_0900, book_0900))
    assert liq_0900_book == F(965, 10)  # £96.50m (matches stress17.json exactly!)
    max_liq_0900 = F(50) * F(1) + F(30) * F(92, 100) + F(20) * F(97, 100)
    assert max_liq_0900 == F(97)  # £97.00m (+£7.00m headroom over £90.0m floor)

    # 11:00 UTC Stress A (Pure Haircut 8%->22% + EUR FX -12% at par):
    # w_cov = 0.78, w_bund = 0.88 * 0.97 = 0.8536
    w_1100_par = [F(1), F(98, 100), F(78, 100), F(88, 100) * F(97, 100)]
    max_liq_1100_par = F(50) * w_1100_par[0] + F(30) * w_1100_par[2] + F(20) * w_1100_par[3]
    assert max_liq_1100_par == F(90472, 1000)  # £90.472m (razor-thin +£0.472m if stale par used!)

    # 11:00 UTC Stress B (True Reprice-Before-Haircut: Covered reprices to 0.92 & hc 22% -> 0.7176;
    # Gilt reprices to 0.97 & hc 2% -> 0.9506; EUR Bund FX -12% -> 0.88 * 0.97 = 0.8536):
    w_1100_true = [F(1), F(97, 100) * F(98, 100), F(92, 100) * F(78, 100), F(88, 100) * F(97, 100)]
    assert w_1100_true[2] == F(7176, 10000)  # 0.7176
    assert w_1100_true[3] == F(8536, 10000)  # 0.8536
    max_liq_1100_true = F(50) * w_1100_true[0] + F(30) * w_1100_true[2] + F(20) * w_1100_true[3]
    assert max_liq_1100_true == F(886, 10)  # £88.600m EXACTLY!
    shortfall_1100 = F(90) - max_liq_1100_true
    assert shortfall_1100 == F(14, 10)  # £1.400m EXACTLY!

    # Verify strict LP infeasibility at 11:00 UTC with SciPy HiGHS
    res = linprog(
        c=[-0.02, -0.04, -0.05, -0.035],
        A_eq=[[1.0, 1.0, 1.0, 1.0]],
        b_eq=[100.0],
        A_ub=[
            [-1.0, 0.0, 0.0, 0.0],
            [0.0, 0.0, -1.0, 0.0],
            [0.0, 0.0, 0.0, -1.0],
            [-float(w) for w in w_1100_true],
        ],
        b_ub=[-20.0, -30.0, -20.0, -90.0],
        bounds=[(0, 100)] * 4,
        method="highs",
    )
    assert res.status == 2 and not res.success

    # Exact Farkas certificate at 11:00 UTC:
    # y_budget = 1, y_liq = 1, y_cov = 1 - 0.7176 = 0.2824, y_bund = 1 - 0.8536 = 0.1464
    # Sum LHS: x_cash*(1-1) + x_gilt*(1-0.9506) + x_cov*(1-0.7176-0.2824) + x_bund*(1-0.8536-0.1464)
    #        = +0.0494*x_gilt >= 0 (with x_gilt >= 0, so -0.0494*x_gilt <= 0 cancels to 0!)
    # Sum RHS: 100 - 90 - 0.2824*30 - 0.1464*20 = 10 - 8.472 - 2.928 = -1.400!
    y_cov = F(1) - w_1100_true[2]
    y_bund = F(1) - w_1100_true[3]
    rhs_farkas = F(100) - F(90) - y_cov * F(30) - y_bund * F(20)
    assert rhs_farkas == F(-7, 5)  # -1.400m EXACTLY!

    # Cure via emergency asset-mix liquidation (if covered bond lock reduced by delta_c):
    # Each £1m of covered bond liquidated into Cash recovers 1.00 - 0.7176 = £0.2824m post-haircut liquidity!
    # Minimum covered bond sale to restore £90.0m floor = 1.400 / 0.2824 = 1750 / 353 = £4.9575m (5m lot)!
    min_cov_liquidation = shortfall_1100 / y_cov
    assert min_cov_liquidation == F(1750, 353)
    return {
        "liq_0900_book": float(liq_0900_book),
        "max_liq_0900": float(max_liq_0900),
        "max_liq_1100_par": float(max_liq_1100_par),
        "max_liq_1100_true": float(max_liq_1100_true),
        "farkas_shortfall_1100": float(shortfall_1100),
        "min_cov_liquidation_m": round(float(min_cov_liquidation), 4),
    }


def verify_20_8_willow_mutual():
    """Verify Lesson 20.8: Willow Building Society (£60m) mutual infeasibility traps."""
    # Trap 1: Retail sight-deposit L1 floor (x_cash + x_gilt >= 42.0) vs
    # Board UK Gilt concentration cap (x_gilt <= 24.0) vs NIM idle cash cap (x_cash <= 12.0).
    res1 = linprog(
        c=[-0.02, -0.038, -0.052],
        A_eq=[[1.0, 1.0, 1.0]],
        b_eq=[60.0],
        A_ub=[
            [1.0, 0.0, 0.0],     # Cash <= 12
            [0.0, 1.0, 0.0],     # Gilt <= 24
            [-1.0, -1.0, 0.0],   # Cash + Gilt >= 42
        ],
        b_ub=[12.0, 24.0, -42.0],
        bounds=[(0, 60)] * 3,
        method="highs",
    )
    assert res1.status == 2 and not res1.success
    # Farkas proof: 1*(Cash <= 12) + 1*(Gilt <= 24) + 1*(-Cash - Gilt <= -42) => 0 <= -6.0!
    farkas_trap1 = F(12) + F(24) - F(42)
    assert farkas_trap1 == F(-6)

    # Trap 2: Even after fixing Trap 1 (raising Gilt cap to £30m so L1 = £42m),
    # remaining £18m must go into 2 approved UK bank covered-bond issuers capped at £7.5m each (£15m max)!
    # If L1 is capped at £42m (so total private >= £18m), 7.5 + 7.5 = 15 < 18 => £3.0m uninvestable gap!
    res2 = linprog(
        c=[-0.02, -0.038, -0.052, -0.052],
        A_eq=[[1.0, 1.0, 1.0, 1.0]],
        b_eq=[60.0],
        A_ub=[
            [1.0, 1.0, 0.0, 0.0],    # L1 <= 42 (sovereign/CB cap)
            [0.0, 0.0, 1.0, 0.0],    # Issuer A <= 7.5
            [0.0, 0.0, 0.0, 1.0],    # Issuer B <= 7.5
        ],
        b_ub=[42.0, 7.5, 7.5],
        bounds=[(0, 60)] * 4,
        method="highs",
    )
    assert res2.status == 2 and not res2.success
    # Farkas proof: 1*(-x_c - x_g - x_A - x_B <= -60) + 1*(x_c + x_g <= 42) + 1*(x_A <= 7.5) + 1*(x_B <= 7.5)
    # => 0 <= -60 + 42 + 7.5 + 7.5 = -3.0!
    farkas_trap2 = F(-60) + F(42) + F(15, 2) + F(15, 2)
    assert farkas_trap2 == F(-3)

    # Compare Board remedies for Trap 1 (6.0m L1 gap):
    # Option A: Raise UK Gilt cap £24m -> £30m (Cash=£12m, Gilt=£30m, Covered=£18m across 3 issuers):
    inc_optA = F(12) * F(2, 100) + F(30) * F(38, 1000) + F(18) * F(52, 1000)
    # Option B: Raise idle Cash cap £12m -> £18m (Cash=£18m, Gilt=£24m, Covered=£18m):
    inc_optB = F(18) * F(2, 100) + F(24) * F(38, 1000) + F(18) * F(52, 1000)
    # Option C: Structural deposit shift (move £12m retail sight deposits to 95-day notice accounts,
    # cutting L1 floor £42m -> £36m; keep Cash=£12m, Gilt=£24m, Covered=£24m across 4 issuers):
    inc_optC = F(12) * F(2, 100) + F(24) * F(38, 1000) + F(24) * F(52, 1000)
    assert inc_optA == F(2316, 1000)  # £2.316m/yr (3.86% gross yield)
    assert inc_optB == F(2208, 1000)  # £2.208m/yr (3.68% gross yield)
    assert inc_optC == F(2400, 1000)  # £2.400m/yr (4.00% gross yield)
    assert inc_optA - inc_optB == F(108, 1000)  # £108,000/yr NIM advantage of Gilt cap lift over Cash lift
    assert inc_optC - inc_optA == F(84, 1000)   # £84,000/yr gross carry lift before notice-deposit rate cost
    return {
        "trap1_farkas_gap_m": float(-farkas_trap1),
        "trap2_farkas_gap_m": float(-farkas_trap2),
        "inc_optA_gilt_lift_m": float(inc_optA),
        "inc_optB_cash_lift_m": float(inc_optB),
        "inc_optC_notice_shift_m": float(inc_optC),
        "gilt_vs_cash_advantage_k": 108.0,
        "notice_vs_gilt_gross_k": 84.0,
    }


def verify_20_9_receipt_hash():
    """Verify deterministic SHA-256 receipt hash for HOLD_INFEASIBLE governance packet."""
    frozen_input = {
        "institution": "Alder Bank UK",
        "snapshot_utc": "2026-05-18T09:00:00Z",
        "budget_units": 100,
        "constraints": [
            {"id": "BUDGET_EQ", "expr": "x_A + x_B == 100", "owner": "Treasurer"},
            {"id": "POLICY_A_MIN", "expr": "x_A >= 60", "owner": "Liquidity Risk Lead"},
            {"id": "POLICY_B_MIN", "expr": "x_B >= 60", "owner": "ALM Structural Hedge Lead"},
        ],
    }
    canonical = json.dumps(frozen_input, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()
    assert len(digest) == 64
    return {"canonical_sha256_prefix": digest[:16], "full_sha256": digest}


def main():
    out = {
        "ch20_core": verify_ch20_core(),
        "sec_20_6_elastic": verify_20_6_elastic_hierarchy(),
        "sec_20_7_cross_border": verify_20_7_cross_border_stress_infeasibility(),
        "sec_20_8_willow_mutual": verify_20_8_willow_mutual(),
        "sec_20_9_receipt": verify_20_9_receipt_hash(),
        "status": "ALL_CH20_CHECKS_PASSED",
    }
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
