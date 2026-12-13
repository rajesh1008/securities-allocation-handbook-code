#!/usr/bin/env python3
"""Independent verification replay script for Chapter 29:
1. Golden parity and exact Fraction recomputation for ch29_policy_effective_date_switch()
   (t0_cap=50, t0_income=3.5, t2_cap=35, t2_income=3.05, exact income_shift=450_000 GBP/yr,
   exact bond_shift=15 GBPm strictly from effective date with zero market move).
2. Lesson 29.6 empirical study metrics: duration shift (200 -> 140 GBPm-yrs), DV01 shift,
   turnover execution costs (20/40/85 bps), and exact Policy/Market/Interaction counterfactual
   decomposition under a +60 bps concurrent bond spread shock.
3. Lesson 29.7 institutional cutover geometry: Sound EU split-window consolidated PRA breach
   (£65m vs £56m = £9m excess) and Willow Building Society £15m cut on £40m pot (37.50% shock,
   112.5 bps cash drag reduced to 30.0 bps via immediate 4.2% UK Gilt re-allocation).
4. Lesson 29.8 Tier A/B/C policy compiler gate blocking Tier C relaxation and unverified
   grandfathering assumptions.
5. Lesson 29.9 date-parameterised CI regression matrix across 2026-12-14 (T+0),
   2026-12-15 (T+1), and 2026-12-16 (T+2) with canonical SHA-256 manifest digests."""
from datetime import date
from fractions import Fraction as F
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lab"))
import part6_capstone as cap


class PolicyGovernanceError(ValueError):
    """Raised when an unverified or non-Tier-A policy record attempts to relax a hard cap."""


def canonical_manifest_hash(manifest: dict) -> str:
    """Exact Chapter 21 canonical JSON + SHA-256 manifest digest."""
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def compile_effective_cap(
    trade_date: date,
    settle_date: date,
    effective_date: date,
    old_cap_m: F,
    new_cap_m: F,
    grandfathering_enabled: bool = False,
    grandfathering_basis: str = "NONE",
    evidence_tier: str = "TIER_A",
    clause_ref: str | None = None,
    legal_signoff_id: str | None = None,
) -> F:
    """Fail-closed policy compiler: intersects trade_date and settle_date feasible caps
    unless an explicitly sourced Tier A legal grandfathering record is attached."""
    if grandfathering_enabled:
        if evidence_tier != "TIER_A":
            raise PolicyGovernanceError(
                f"Cannot relax hard cap using {evidence_tier}; Tier A statutory authority required."
            )
        if not clause_ref or not legal_signoff_id:
            raise PolicyGovernanceError(
                "Grandfathering relaxation requires explicit statutory clause_ref and legal_signoff_id."
            )
        if grandfathering_basis == "TRADE_DATE" and trade_date < effective_date:
            return old_cap_m
        if grandfathering_basis == "SETTLEMENT_DATE" and settle_date < effective_date:
            return old_cap_m
        return new_cap_m

    cap_trade = old_cap_m if trade_date < effective_date else new_cap_m
    cap_settle = old_cap_m if settle_date < effective_date else new_cap_m
    return min(cap_trade, cap_settle)


def solve_exact(cap_m: F, budget_m: F = F(100), cash_floor_m: F = F(30), r_c: F = F(2, 100), r_b: F = F(5, 100)) -> dict:
    """Exact rational solver for the Chapter 29 allocation problem."""
    bond_m = min(cap_m, budget_m - cash_floor_m)
    cash_m = budget_m - bond_m
    income_m = r_c * cash_m + r_b * bond_m
    return {
        "cap_m": cap_m,
        "cash_m": cash_m,
        "bond_m": bond_m,
        "income_m": income_m,
    }


# 1. Golden parity with lab/part6_capstone.py and evidence/part6_capstone.json
evidence_path = ROOT / "evidence" / "part6_capstone.json"
evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
golden = evidence["ch29_policy"]

lab_out = cap.ch29_policy_effective_date_switch()
assert lab_out == golden, f"Golden parity mismatch: {lab_out} != {golden}"

t0_lab = lab_out["today_t0_old_rule_grandfathered"]
t2_lab = lab_out["settlement_t2_new_rule_active"]

assert t0_lab["cap_m"] == 50
assert t0_lab["cash_m"] == 50
assert t0_lab["bond_m"] == 50
assert t0_lab["income_m"] == 3.5

assert t2_lab["cap_m"] == 35
assert t2_lab["cash_m"] == 65
assert t2_lab["bond_m"] == 35
assert t2_lab["income_m"] == 3.05

assert lab_out["income_shift_solely_from_effective_date_gbp"] == 450_000
assert lab_out["grandfathering_rule"] == "Explicitly sourced legal condition only; never assumed by solver."

# Exact Fraction recomputation
sol_t0 = solve_exact(F(50))
sol_t2 = solve_exact(F(35))
bond_shift_m = sol_t0["bond_m"] - sol_t2["bond_m"]
cash_shift_m = sol_t2["cash_m"] - sol_t0["cash_m"]
income_shift_m = sol_t0["income_m"] - sol_t2["income_m"]
income_shift_gbp = income_shift_m * F(1_000_000)
shadow_price_per_m = F(5, 100) - F(2, 100)  # £30,000/yr per £1m

assert sol_t0["income_m"] == F(7, 2)
assert sol_t2["income_m"] == F(61, 20)
assert bond_shift_m == F(15)
assert cash_shift_m == F(15)
assert income_shift_m == F(9, 20)
assert income_shift_gbp == F(450_000)
assert shadow_price_per_m * bond_shift_m == income_shift_m

# 2. Lesson 29.6: Reproducible empirical study metrics (duration, DV01, turnover, counterfactual)
dur_bond_yrs = F(4)
dur_cash_yrs = F(0)
t0_dollar_dur = sol_t0["bond_m"] * dur_bond_yrs  # 200 £m-yrs
t2_dollar_dur = sol_t2["bond_m"] * dur_bond_yrs  # 140 £m-yrs
dur_shift_m_yrs = t2_dollar_dur - t0_dollar_dur  # -60 £m-yrs
t0_port_dur_yrs = t0_dollar_dur / F(100)  # 2.00 yrs
t2_port_dur_yrs = t2_dollar_dur / F(100)  # 1.40 yrs
t0_dv01_gbp = t0_dollar_dur * F(1_000_000) * F(1, 10_000)  # £20,000/bp
t2_dv01_gbp = t2_dollar_dur * F(1_000_000) * F(1, 10_000)  # £14,000/bp
dv01_shift_gbp = t2_dv01_gbp - t0_dv01_gbp  # -£6,000/bp

assert t0_dollar_dur == F(200) and t2_dollar_dur == F(140) and dur_shift_m_yrs == F(-60)
assert t0_port_dur_yrs == F(2) and t2_port_dur_yrs == F(7, 5)
assert t0_dv01_gbp == F(20_000) and t2_dv01_gbp == F(14_000) and dv01_shift_gbp == F(-6_000)

# Turnover execution costs on forced £15m unwind
turnover_gbp = bond_shift_m * F(1_000_000)
cost_half_20bps = turnover_gbp * F(20, 10_000)  # £30,000
cost_norm_40bps = turnover_gbp * F(40, 10_000)  # £60,000
cost_stress_85bps = turnover_gbp * F(85, 10_000)  # £127,500
yr1_combined_norm = income_shift_gbp + cost_norm_40bps  # £510,000
yr1_combined_stress = income_shift_gbp + cost_stress_85bps  # £577,500

assert cost_half_20bps == F(30_000)
assert cost_norm_40bps == F(60_000)
assert cost_stress_85bps == F(127_500)
assert yr1_combined_norm == F(510_000)
assert yr1_combined_stress == F(577_500)

# Exact Policy / Market / Interaction counterfactual decomposition (+60 bps bond yield shift: 5.00% -> 5.60%)
r_b_m1 = F(56, 1000)
i_m0_pold = solve_exact(F(50), r_b=F(5, 100))["income_m"]  # 3.50
i_m0_pnew = solve_exact(F(35), r_b=F(5, 100))["income_m"]  # 3.05
i_m1_pold = solve_exact(F(50), r_b=r_b_m1)["income_m"]     # 3.80
i_m1_pnew = solve_exact(F(35), r_b=r_b_m1)["income_m"]     # 3.26

naive_observed_delta = i_m1_pnew - i_m0_pold  # -0.24 (-£240,000/yr)
pure_policy_effect = i_m0_pnew - i_m0_pold    # -0.45 (-£450,000/yr)
pure_market_effect = i_m1_pold - i_m0_pold    # +0.30 (+£300,000/yr)
interaction_effect = (i_m1_pnew - i_m1_pold) - pure_policy_effect  # -0.09 (-£90,000/yr)
assert naive_observed_delta == F(-6, 25)
assert pure_policy_effect == F(-9, 20)
assert pure_market_effect == F(3, 10)
assert interaction_effect == F(-9, 100)
assert pure_policy_effect + pure_market_effect + interaction_effect == naive_observed_delta

# 3. Lesson 29.7: Cross-border split-date consolidated breach & Willow Building Society re-allocation
alder_pot_m = F(100)
sound_pot_m = F(60)
group_pot_m = alder_pot_m + sound_pot_m  # £160m
pra_group_cap_m = F(35, 100) * group_pot_m  # £56m
alder_solo_new_m = F(35)  # 35% of £100m (PRA active 2026-12-16)
sound_solo_old_m = F(30)  # 50% of £60m (EBA still old rule until 2027-01-01)
split_window_group_exp_m = alder_solo_new_m + sound_solo_old_m  # £65m
split_window_group_pct = split_window_group_exp_m / group_pot_m  # 65/160 = 40.625%
split_window_breach_m = split_window_group_exp_m - pra_group_cap_m  # £9m
sound_max_group_safe_m = pra_group_cap_m - alder_solo_new_m  # £21m (35% of £60m)

assert pra_group_cap_m == F(56)
assert split_window_group_exp_m == F(65)
assert split_window_group_pct == F(13, 32)  # 40.625%
assert split_window_breach_m == F(9)
assert sound_max_group_safe_m == F(21)

# Willow Building Society: £40m dedicated liquidity pot, £12m cash floor, £5m discrete lots
willow_pot_m = F(40)
willow_cut_m = F(15)  # Three £5m discrete lots
willow_cut_pct = willow_cut_m / willow_pot_m  # 3/8 = 37.50%
alder_cut_pct = bond_shift_m / alder_pot_m    # 3/20 = 15.00%
willow_vs_alder_scale = willow_cut_pct / alder_cut_pct  # 5/2 = 2.5x
willow_cash_drag_gbp = willow_cut_m * F(1_000_000) * (F(5, 100) - F(2, 100))  # £450,000/yr
willow_cash_drag_bps = willow_cash_drag_gbp / (willow_pot_m * F(1_000_000)) * F(10_000)  # 112.5 bps
r_gilt = F(42, 1000)  # 4.20% short-dated UK Gilt
willow_gilt_drag_gbp = willow_cut_m * F(1_000_000) * (F(5, 100) - r_gilt)  # £120,000/yr
willow_gilt_drag_bps = willow_gilt_drag_gbp / (willow_pot_m * F(1_000_000)) * F(10_000)  # 30.0 bps
willow_gilt_saving_gbp = willow_cash_drag_gbp - willow_gilt_drag_gbp  # £330,000/yr

assert willow_cut_pct == F(3, 8)
assert willow_vs_alder_scale == F(5, 2)
assert willow_cash_drag_gbp == F(450_000)
assert willow_cash_drag_bps == F(225, 2)  # 112.5 bps
assert willow_gilt_drag_gbp == F(120_000)
assert willow_gilt_drag_bps == F(30)
assert willow_gilt_saving_gbp == F(330_000)

# 4. Lesson 29.8: Tier A/B/C policy compiler gate tests
EFF_DATE = date(2026, 12, 16)
D_T0 = date(2026, 12, 14)
D_T1 = date(2026, 12, 15)
D_T2 = date(2026, 12, 16)
D_T3 = date(2026, 12, 17)
D_T4 = date(2026, 12, 18)

# Tier C relaxation MUST fail closed
tier_c_blocked = False
try:
    compile_effective_cap(
        trade_date=D_T0,
        settle_date=D_T2,
        effective_date=EFF_DATE,
        old_cap_m=F(50),
        new_cap_m=F(35),
        grandfathering_enabled=True,
        grandfathering_basis="TRADE_DATE",
        evidence_tier="TIER_C",
        clause_ref="DRAFT-CP-2026-09",
        legal_signoff_id="EMAIL-INFORMAL",
    )
except PolicyGovernanceError:
    tier_c_blocked = True
assert tier_c_blocked is True

# Tier A without citation MUST fail closed
missing_clause_blocked = False
try:
    compile_effective_cap(
        trade_date=D_T0,
        settle_date=D_T2,
        effective_date=EFF_DATE,
        old_cap_m=F(50),
        new_cap_m=F(35),
        grandfathering_enabled=True,
        grandfathering_basis="TRADE_DATE",
        evidence_tier="TIER_A",
        clause_ref=None,
        legal_signoff_id="GC-2026-12-14-01",
    )
except PolicyGovernanceError:
    missing_clause_blocked = True
assert missing_clause_blocked is True

# 5. Lesson 29.9: Date-parameterised CI regression matrix across T+0, T+1, T+2
cap_t0_failclosed = compile_effective_cap(D_T0, D_T2, EFF_DATE, F(50), F(35), grandfathering_enabled=False)
cap_t0_grandfathered = compile_effective_cap(
    D_T0, D_T2, EFF_DATE, F(50), F(35),
    grandfathering_enabled=True, grandfathering_basis="TRADE_DATE",
    evidence_tier="TIER_A", clause_ref="PRA-PS-2026-14-S4.2", legal_signoff_id="GC-2026-12-14-01",
)
cap_t1_std_t2 = compile_effective_cap(D_T1, D_T3, EFF_DATE, F(50), F(35), grandfathering_enabled=False)
cap_t1_accel_t1 = compile_effective_cap(D_T1, D_T2, EFF_DATE, F(50), F(35), grandfathering_enabled=False)
cap_t1_sameday_t0 = compile_effective_cap(D_T1, D_T1, EFF_DATE, F(50), F(35), grandfathering_enabled=False)
cap_t1_settle_gf_fail = compile_effective_cap(
    D_T1, D_T2, EFF_DATE, F(50), F(35),
    grandfathering_enabled=True, grandfathering_basis="SETTLEMENT_DATE",
    evidence_tier="TIER_A", clause_ref="PRA-PS-2026-14-S4.3", legal_signoff_id="GC-2026-12-14-02",
)
cap_t2_cutover_even_with_gf = compile_effective_cap(
    D_T2, D_T4, EFF_DATE, F(50), F(35),
    grandfathering_enabled=True, grandfathering_basis="TRADE_DATE",
    evidence_tier="TIER_A", clause_ref="PRA-PS-2026-14-S4.2", legal_signoff_id="GC-2026-12-14-01",
)

assert cap_t0_failclosed == F(35)
assert cap_t0_grandfathered == F(50)
assert cap_t1_std_t2 == F(35)
assert cap_t1_accel_t1 == F(35)
assert cap_t1_sameday_t0 == F(50)
assert cap_t1_settle_gf_fail == F(35)
assert cap_t2_cutover_even_with_gf == F(35)

# Canonical SHA-256 policy manifests across the effective-date boundary
manifest_t0_grandfathered = {
    "budget_m": "100",
    "cap_m": str(cap_t0_grandfathered),
    "cash_floor_m": "30",
    "entity": "ALDER_UK",
    "evidence_tier": "TIER_A",
    "grandfathering_active": True,
    "policy_version": "v_old_50pct_gf",
    "settle_date": "2026-12-16",
    "trade_date": "2026-12-14",
}
manifest_t0_failclosed = {
    "budget_m": "100",
    "cap_m": str(cap_t0_failclosed),
    "cash_floor_m": "30",
    "entity": "ALDER_UK",
    "evidence_tier": "TIER_A",
    "grandfathering_active": False,
    "policy_version": "v_new_35pct_intersect",
    "settle_date": "2026-12-16",
    "trade_date": "2026-12-14",
}
manifest_t1_cliff = {
    "budget_m": "100",
    "cap_m": str(cap_t1_std_t2),
    "cash_floor_m": "30",
    "entity": "ALDER_UK",
    "evidence_tier": "TIER_A",
    "grandfathering_active": False,
    "policy_version": "v_new_35pct_intersect",
    "settle_date": "2026-12-17",
    "trade_date": "2026-12-15",
}
manifest_t2_cutover = {
    "budget_m": "100",
    "cap_m": str(cap_t2_cutover_even_with_gf),
    "cash_floor_m": "30",
    "entity": "ALDER_UK",
    "evidence_tier": "TIER_A",
    "grandfathering_active": False,
    "policy_version": "v_new_35pct_live",
    "settle_date": "2026-12-18",
    "trade_date": "2026-12-16",
}

h_t0_gf = canonical_manifest_hash(manifest_t0_grandfathered)
h_t0_fc = canonical_manifest_hash(manifest_t0_failclosed)
h_t1_cliff = canonical_manifest_hash(manifest_t1_cliff)
h_t2_cut = canonical_manifest_hash(manifest_t2_cutover)
assert len({h_t0_gf, h_t0_fc, h_t1_cliff, h_t2_cut}) == 4

summary = {
    "t0_cap_m": t0_lab["cap_m"],
    "t0_cash_m": t0_lab["cash_m"],
    "t0_bond_m": t0_lab["bond_m"],
    "t0_income_m": t0_lab["income_m"],
    "t2_cap_m": t2_lab["cap_m"],
    "t2_cash_m": t2_lab["cash_m"],
    "t2_bond_m": t2_lab["bond_m"],
    "t2_income_m": t2_lab["income_m"],
    "bond_shift_m": int(bond_shift_m),
    "income_shift_gbp": int(income_shift_gbp),
    "shadow_price_gbp_per_m": int(shadow_price_per_m * 1_000_000),
    "duration_shift_m_yrs": int(dur_shift_m_yrs),
    "dv01_shift_gbp_per_bp": int(dv01_shift_gbp),
    "turnover_cost_20bps_gbp": int(cost_half_20bps),
    "turnover_cost_40bps_gbp": int(cost_norm_40bps),
    "turnover_cost_85bps_gbp": int(cost_stress_85bps),
    "counterfactual_decomp_m": {
        "naive_observed": float(naive_observed_delta),
        "pure_policy": float(pure_policy_effect),
        "pure_market": float(pure_market_effect),
        "interaction": float(interaction_effect),
    },
    "sound_eu_split_window_group_exp_m": int(split_window_group_exp_m),
    "sound_eu_split_window_pra_cap_m": int(pra_group_cap_m),
    "sound_eu_split_window_breach_m": int(split_window_breach_m),
    "sound_eu_split_window_group_pct": float(split_window_group_pct * 100),
    "willow_15m_cut_pct_of_40m": float(willow_cut_pct * 100),
    "willow_vs_alder_scale_multiple": float(willow_vs_alder_scale),
    "willow_cash_drag_bps": float(willow_cash_drag_bps),
    "willow_gilt_drag_gbp": int(willow_gilt_drag_gbp),
    "willow_gilt_drag_bps": float(willow_gilt_drag_bps),
    "willow_gilt_saving_gbp": int(willow_gilt_saving_gbp),
    "tier_c_relaxation_blocked": tier_c_blocked,
    "missing_clause_blocked": missing_clause_blocked,
    "manifest_hash_t0_grandfathered": h_t0_gf,
    "manifest_hash_t0_failclosed": h_t0_fc,
    "manifest_hash_t1_cliff": h_t1_cliff,
    "manifest_hash_t2_cutover": h_t2_cut,
}
print(json.dumps(summary, indent=2))
print("PASS: policy29-check")
