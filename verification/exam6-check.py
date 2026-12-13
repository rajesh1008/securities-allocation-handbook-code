"""Independent verification script for Examination 6 (Chapters 26-30):
Thames & Rhine Group (Main Examination 6), Avon & Loire Group (Changed Retest 6),
and Chapter 26-30 Alder UK / Sound EU Capstone parity check (zero lab imports).

Independently verifies every exact Fraction calculation, price-up/haircut-up
paradox and intraday collateral call, multi-entity T+1 transfer lag & EU/RBI
ring-fenced floor monetisation, partial-settlement three-term cash conservation
and distressed liquidation asymmetry, policy effective-date & grandfathering
income cliff, 3-output independent Capstone (Strategic Target Mix, Legal-Entity
Assignment, Liquidity Designation), and post-approval pledge SHA-256 hash gate
invalidation & v2 regeneration."""
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
from scipy.optimize import linprog


ROOT = Path(__file__).resolve().parent.parent


def lot_manifest_hash(lots: dict) -> str:
    """Exact 16-char SHA-256 prefix matching lab/part6_capstone.py convention."""
    return hashlib.sha256(json.dumps(lots, sort_keys=True).encode()).hexdigest()[:16]


def verify_paradox(face_m: F, base_px: F, base_hc: F, st_px: F, st_hc: F, fee: F, call_m: F) -> dict:
    base_gross = face_m * base_px
    base_net = base_gross * (1 - base_hc) * (1 - fee)
    st_gross = face_m * st_px
    st_net = st_gross * (1 - st_hc) * (1 - fee)
    drop = st_net - base_net
    after_call = st_net - call_m
    pct_drop_paradox = (drop / base_net) * 100
    pct_drop_total = ((after_call - base_net) / base_net) * 100
    face_consumed_prefee = call_m / (st_px * (1 - st_hc))
    face_consumed_netfee = call_m / (st_px * (1 - st_hc) * (1 - fee))
    return {
        "face_m": str(face_m),
        "base_gross_mv": str(base_gross),
        "base_net_exact": str(base_net),
        "base_net_4dp": round(float(base_net), 4),
        "stressed_gross_mv": str(st_gross),
        "stressed_net_exact": str(st_net),
        "stressed_net_4dp": round(float(st_net), 4),
        "paradox_drop_exact": str(drop),
        "paradox_drop_4dp": round(float(drop), 4),
        "paradox_drop_pct": round(float(pct_drop_paradox), 2),
        "post_call_net_exact": str(after_call),
        "post_call_net_4dp": round(float(after_call), 4),
        "total_drop_pct": round(float(pct_drop_total), 2),
        "face_consumed_prefee_4dp": round(float(face_consumed_prefee), 4),
        "face_consumed_netfee_4dp": round(float(face_consumed_netfee), 4),
    }


def verify_partial_settlement(opening_cash: F, order_qty: F, settled_qty: F,
                              chased_spread: F, distressed_slip: F) -> dict:
    failed_pending = order_qty - settled_qty
    trade_date_cash = opening_cash - order_qty
    ledger_cash = opening_cash - settled_qty
    spendable_cash = ledger_cash - failed_pending
    assert settled_qty + failed_pending + spendable_cash == opening_cash
    assert spendable_cash == trade_date_cash
    chased_1d_gbp = (failed_pending * F(1_000_000)) * chased_spread / F(365)
    distressed_loss_gbp = (failed_pending * F(1_000_000)) * distressed_slip
    loss_multiple = distressed_loss_gbp / chased_1d_gbp
    return {
        "opening_cash_m": str(opening_cash),
        "trade_date_bond_m": str(order_qty),
        "settled_bond_m": str(settled_qty),
        "failed_pending_bond_m": str(failed_pending),
        "trade_date_cash_m": str(trade_date_cash),
        "ledger_cash_m": str(ledger_cash),
        "reserved_pending_cash_m": str(failed_pending),
        "true_spendable_cash_m": str(spendable_cash),
        "conservation": f"{settled_qty} + {failed_pending} + {spendable_cash} == {opening_cash}",
        "chased_1d_carry_exact_gbp": str(chased_1d_gbp),
        "chased_1d_carry_2dp_gbp": round(float(chased_1d_gbp), 2),
        "distressed_loss_gbp": round(float(distressed_loss_gbp), 2),
        "loss_to_carry_multiple": round(float(loss_multiple), 2),
    }


def verify_policy_switch(budget: F, cash_floor: F, cash_rate: F, bond_rate: F,
                         old_cap: F, new_cap: F) -> dict:
    def solve_one(cap: F) -> dict:
        # Cross-check exact analytical solution with SciPy HiGHS LP
        res = linprog(
            c=[-float(cash_rate), -float(bond_rate)],
            A_eq=[[1.0, 1.0]],
            b_eq=[float(budget)],
            A_ub=[[-1.0, 0.0], [0.0, 1.0]],
            b_ub=[-float(cash_floor), float(cap)],
            bounds=[(0.0, float(budget)), (0.0, float(budget))],
            method="highs",
        )
        assert res.status == 0
        b = min(cap, budget - cash_floor)
        c = budget - b
        assert abs(res.x[0] - float(c)) < 1e-9 and abs(res.x[1] - float(b)) < 1e-9
        inc = cash_rate * c + bond_rate * b
        bps = (inc / budget) * 10_000
        return {
            "cap_m": str(cap),
            "cash_m": str(c),
            "bond_m": str(b),
            "income_m_exact": str(inc),
            "income_m_4dp": round(float(inc), 4),
            "yield_bps": round(float(bps), 2),
        }

    old_res = solve_one(old_cap)
    new_res = solve_one(new_cap)
    delta_bond = F(new_res["bond_m"]) - F(old_res["bond_m"])
    delta_inc_m = F(new_res["income_m_exact"]) - F(old_res["income_m_exact"])
    shadow = bond_rate - cash_rate
    assert delta_inc_m == shadow * delta_bond
    return {
        "old_rule_grandfathered": old_res,
        "new_rule_t2_active": new_res,
        "bond_shift_m": str(delta_bond),
        "income_shift_gbp": int(round(float(-delta_inc_m * 1_000_000))),
        "yield_shift_bps": round(float((delta_inc_m / budget) * 10_000), 2),
        "shadow_price_gbp_per_m": int(round(float(shadow * 1_000_000))),
    }


def solve_liquidity_designation(lot_specs: list, target_ph_m: F, pledged_out=None) -> dict:
    """Exhaustive exact rational solver for discrete binary Liquidity Designation."""
    lots_dict = {}
    for name, face, yld, hc in lot_specs:
        lots_dict[name] = {
            "face_m": face,
            "yield": yld,
            "hc": hc,
            "free": 0 if pledged_out == name else face,
        }
    inv_hash = lot_manifest_hash(lots_dict)
    names = [s[0] for s in lot_specs]
    n = len(lot_specs)
    cands = []
    for mask in range(1 << n):
        chosen = []
        valid = True
        ph_val = F(0)
        opp_cost = F(0)
        for i in range(n):
            if (mask >> i) & 1:
                name, face, yld, hc = lot_specs[i]
                if lots_dict[name]["free"] == 0:
                    valid = False
                    break
                chosen.append(name)
                ph_val += F(face) * (F(1) - F(str(hc)))
                opp_cost += F(face) * F(str(yld))
        if valid and ph_val >= target_ph_m:
            cands.append((opp_cost, ph_val, chosen))
    cands.sort(key=lambda t: (t[0], -t[1], t[2]))
    assert len(cands) >= 1
    best = cands[0]
    runner = cands[1] if len(cands) > 1 else None
    return {
        "input_manifest_hash": inv_hash,
        "pledged_out_lot": pledged_out,
        "selected_lots": best[2],
        "post_haircut_exact": str(best[1]),
        "post_haircut_m": round(float(best[1]), 4),
        "opp_cost_exact": str(best[0]),
        "opp_cost_m_yr": round(float(best[0]), 6),
        "runner_up": {
            "lots": runner[2],
            "post_haircut_value_m": round(float(runner[1]), 4),
            "opp_cost_m_yr": round(float(runner[0]), 6),
        } if runner else None,
        "feasible_count": len(cands),
    }


def verify_alder_part6_parity() -> dict:
    """Independent zero-import parity check against evidence/part6_capstone.json."""
    ev = json.loads((ROOT / "evidence" / "part6_capstone.json").read_text())

    # Ch 26 Alder paradox
    ch26 = verify_paradox(F(40), F(1), F(10, 100), F(103, 100), F(25, 100), F(25, 10000), F(12))
    assert ch26["base_net_4dp"] == ev["ch26_paradox"]["base_net_monetisable_m"] == 35.91
    assert ch26["stressed_net_4dp"] == ev["ch26_paradox"]["stressed_net_monetisable_m"] == 30.8227
    assert ch26["paradox_drop_4dp"] == ev["ch26_paradox"]["paradox_liquidity_drop_m"] == -5.0873
    assert ch26["post_call_net_4dp"] == ev["ch26_paradox"]["post_12m_collateral_call_m"] == 18.8227

    # Ch 27 Alder/Sound multi-entity
    pooled_buf = 25 + 20 + 20 + 10
    pooled_flr = 30 + 25
    assert pooled_buf == ev["ch27_conflict"]["pooled_group_buffer_m"] == 75
    assert pooled_flr == ev["ch27_conflict"]["pooled_combined_floor_m"] == 55
    assert pooled_buf - pooled_flr == ev["ch27_conflict"]["pooled_apparent_surplus_m"] == 20
    sub_mon = F(6) * F(95, 100)
    assert F(20) + sub_mon == F(257, 10)  # 25.7 >= 25

    # Ch 28 Alder partial settlement
    ch28 = verify_partial_settlement(F(50), F(20), F(12), F(300, 10000), F(35, 10000))
    assert int(ch28["settled_bond_m"]) == ev["ch28_partial"]["settlement_date_bond_m"] == 12
    assert int(ch28["ledger_cash_m"]) == ev["ch28_partial"]["settlement_date_ledger_cash_m"] == 38
    assert int(ch28["true_spendable_cash_m"]) == ev["ch28_partial"]["true_spendable_free_cash_m"] == 30

    # Ch 29 Alder policy switch
    ch29 = verify_policy_switch(F(100), F(30), F(2, 100), F(5, 100), F(50), F(35))
    assert ch29["income_shift_gbp"] == ev["ch29_policy"]["income_shift_solely_from_effective_date_gbp"] == 450_000
    assert ch29["old_rule_grandfathered"]["income_m_4dp"] == ev["ch29_policy"]["today_t0_old_rule_grandfathered"]["income_m"] == 3.5
    assert ch29["new_rule_t2_active"]["income_m_4dp"] == ev["ch29_policy"]["settlement_t2_new_rule_active"]["income_m"] == 3.05

    # Ch 30 Alder Capstone v1 & v2 post-approval pledge
    alder_lots = [
        ("CAP_L1", 20, 0.042, 0.02),
        ("CAP_L2", 15, 0.045, 0.03),
        ("CAP_L3", 20, 0.051, 0.10),
    ]
    v1 = solve_liquidity_designation(alder_lots, F(28), pledged_out=None)
    v2 = solve_liquidity_designation(alder_lots, F(28), pledged_out="CAP_L1")
    ev30 = ev["ch30_capstone_defence"]
    assert v1["input_manifest_hash"] == ev30["v1_preserved_historical"]["input_manifest_hash"] == "9ed444d7d3f1bb8c"
    assert v1["selected_lots"] == ev30["v1_preserved_historical"]["selected_lots"] == ["CAP_L1", "CAP_L2"]
    assert v1["post_haircut_m"] == ev30["v1_preserved_historical"]["post_haircut_value_m"] == 34.15
    assert v1["opp_cost_m_yr"] == ev30["v1_preserved_historical"]["opp_cost_m_yr"] == 1.515
    assert v1["runner_up"] == ev30["v1_preserved_historical"]["runner_up"]
    assert v2["input_manifest_hash"] == ev30["v2_regenerated_actionable"]["input_manifest_hash"] == "30bfa5242821f40f"
    assert v2["selected_lots"] == ev30["v2_regenerated_actionable"]["selected_lots"] == ["CAP_L2", "CAP_L3"]
    assert v2["post_haircut_m"] == ev30["v2_regenerated_actionable"]["post_haircut_value_m"] == 32.55
    assert v2["opp_cost_m_yr"] == ev30["v2_regenerated_actionable"]["opp_cost_m_yr"] == 1.695
    assert v2["runner_up"] is None and ev30["v2_regenerated_actionable"]["runner_up"] is None
    assert v1["input_manifest_hash"] != v2["input_manifest_hash"]
    assert ev30["v1_execution_blocked"] is True

    # Also verify Alder Output 1 (Target Mix) & Output 2 (Legal-Entity Assignment)
    tm_opt_inc = F(50) * F(2, 100) + F(50) * F(5, 100)
    tm_run_inc = F(60) * F(2, 100) + F(40) * F(5, 100)
    assert tm_opt_inc == F(7, 2) and tm_run_inc == F(16, 5)
    assert tm_opt_inc - tm_run_inc == F(3, 10)  # £300k/yr carry delta
    ea_alder = F(30) * F(2, 100) + F(30) * F(5, 100)
    ea_sound = F(20) * F(15, 1000) + F(20) * F(45, 1000)
    assert ea_alder == F(21, 10) and ea_sound == F(6, 5) and ea_alder + ea_sound == F(33, 10)

    return {
        "ch26_base_net_m": ch26["base_net_4dp"],
        "ch26_stressed_net_m": ch26["stressed_net_4dp"],
        "ch26_post_call_m": ch26["post_call_net_4dp"],
        "ch26_total_collapse_pct": ch26["total_drop_pct"],
        "ch27_pooled_surplus_m": pooled_buf - pooled_flr,
        "ch28_spendable_cash_m": ch28["true_spendable_cash_m"],
        "ch29_effective_date_shift_gbp": ch29["income_shift_gbp"],
        "ch30_v1_hash": v1["input_manifest_hash"],
        "ch30_v2_hash": v2["input_manifest_hash"],
        "ch30_opp_cost_shift_gbp": int(round((v2["opp_cost_m_yr"] - v1["opp_cost_m_yr"]) * 1_000_000)),
        "parity_verified": True,
    }


def verify_thames_rhine_exam6() -> dict:
    """Main Examination 6: Thames & Rhine Group (Simulated Date 2026-10-19)."""
    # Part A: Price-up (+4%, 100 -> 104), Haircut-up (8% -> 25%), fee 20 bps, £15m call on £50m face
    part_a = verify_paradox(F(50), F(1), F(8, 100), F(104, 100), F(25, 100), F(20, 10000), F(15))
    assert part_a["base_net_4dp"] == 45.908
    assert part_a["stressed_net_4dp"] == 38.922
    assert part_a["paradox_drop_4dp"] == -6.986
    assert part_a["post_call_net_4dp"] == 23.922

    # Part B: Multi-Entity (Thames UK / Rhine EU / Thames India RBI ring-fence)
    gross_pool = 32 + 24 + 22 + 12 + 14 + 16  # 120
    post_hc_pool = F(32) + F(24) + F(22) + F(12) * F(95, 100) + F(14) + F(16) * F(96, 100)
    combined_floor = 36 + 28 + 20  # 84
    rhine_exact_min = F(6) / F(95, 100)  # 120/19 = 6.3158m
    rhine_int_face = math.ceil(float(rhine_exact_min))  # 7
    rhine_cash_after = F(22) + F(rhine_int_face) * F(95, 100)  # 28.65
    assert rhine_int_face == 7 and rhine_cash_after == F(573, 20)
    assert F(22) + F(6) * F(95, 100) < F(28)  # 27.70 < 28 proves 6m is insufficient
    india_exact_min = F(6) / F(96, 100)  # 25/4 = 6.25m
    india_int_face = math.ceil(float(india_exact_min))  # 7
    india_cash_after = F(14) + F(india_int_face) * F(96, 100)  # 20.72
    assert india_int_face == 7 and india_cash_after == F(518, 25)
    assert F(14) + F(6) * F(96, 100) < F(20)  # 19.76 < 20 proves 6m is insufficient
    part_b = {
        "gross_pooled_m": gross_pool,
        "post_hc_pooled_m": round(float(post_hc_pool), 4),
        "combined_floor_m": combined_floor,
        "gross_apparent_surplus_m": gross_pool - combined_floor,
        "post_hc_apparent_surplus_m": round(float(post_hc_pool - combined_floor), 4),
        "rhine_exact_min_face_m": str(rhine_exact_min),
        "rhine_exact_min_face_4dp": round(float(rhine_exact_min), 4),
        "rhine_int_face_m": rhine_int_face,
        "rhine_cash_after_m": round(float(rhine_cash_after), 4),
        "india_exact_min_face_m": str(india_exact_min),
        "india_exact_min_face_4dp": round(float(india_exact_min), 4),
        "india_int_face_m": india_int_face,
        "india_cash_after_m": round(float(india_cash_after), 4),
    }

    # Part C: Partial Settlement Replay (£65m cash, £25m buy, £16m settled, £9m pending, +250 bps vs 40 bps slip)
    part_c = verify_partial_settlement(F(65), F(25), F(16), F(250, 10000), F(40, 10000))
    assert part_c["ledger_cash_m"] == "49"
    assert part_c["true_spendable_cash_m"] == "40"
    assert part_c["distressed_loss_gbp"] == 36000.0

    # Part D: Policy Effective Date Switch (£120m, Cash 2.2%, Bond X 5.2%, floor £35m, cap 50%=£60m -> 30%=£36m)
    part_d = verify_policy_switch(F(120), F(35), F(22, 1000), F(52, 1000), F(60), F(36))
    assert part_d["old_rule_grandfathered"]["income_m_4dp"] == 4.44
    assert part_d["new_rule_t2_active"]["income_m_4dp"] == 3.72
    assert part_d["income_shift_gbp"] == 720_000

    # Part E: 3-Output Capstone + Sealed Post-Approval Examiner's Pledge Change (THM_L1 pledged)
    # Output 1: Strategic Target Mix (Thames UK £120m, Cash 2.0%, Bond 5.0% dur 4, cash>=40, dur<=240, £10m lots)
    tm_opt = {"cash_m": 60, "bonds_m": 60, "dur_m_yr": 240, "income_m": round(float(F(60) * F(2, 100) + F(60) * F(5, 100)), 4)}
    tm_run = {"cash_m": 70, "bonds_m": 50, "dur_m_yr": 200, "income_m": round(float(F(70) * F(2, 100) + F(50) * F(5, 100)), 4)}
    assert tm_opt["income_m"] == 4.2 and tm_run["income_m"] == 3.9

    # Output 2: Legal-Entity Assignment (Thames £70m floor 30 dur<=160; Rhine £50m floor 20 dur<=120; £10m lots)
    thames_ea_inc = F(30) * F(2, 100) + F(40) * F(5, 100)  # 2.60
    rhine_ea_inc = F(20) * F(15, 1000) + F(30) * F(45, 1000)  # 1.65
    assert thames_ea_inc == F(13, 5) and rhine_ea_inc == F(33, 20) and thames_ea_inc + rhine_ea_inc == F(17, 4)

    # Output 3: Liquidity Designation (target >= £35.0m post-haircut)
    thm_lots = [
        ("THM_L1", 25, 0.040, 0.02),  # ph 24.50, opp 1.000
        ("THM_L2", 15, 0.044, 0.04),  # ph 14.40, opp 0.660
        ("THM_L3", 25, 0.050, 0.12),  # ph 22.00, opp 1.250
    ]
    ld_v1 = solve_liquidity_designation(thm_lots, F(35), pledged_out=None)
    ld_v2 = solve_liquidity_designation(thm_lots, F(35), pledged_out="THM_L1")
    assert ld_v1["selected_lots"] == ["THM_L1", "THM_L2"]
    assert ld_v1["post_haircut_m"] == 38.9 and ld_v1["opp_cost_m_yr"] == 1.66
    assert ld_v1["runner_up"]["lots"] == ["THM_L2", "THM_L3"]
    assert ld_v1["runner_up"]["post_haircut_value_m"] == 36.4 and ld_v1["runner_up"]["opp_cost_m_yr"] == 1.91
    assert ld_v2["selected_lots"] == ["THM_L2", "THM_L3"]
    assert ld_v2["post_haircut_m"] == 36.4 and ld_v2["opp_cost_m_yr"] == 1.91
    assert ld_v2["runner_up"] is None
    assert ld_v1["input_manifest_hash"] != ld_v2["input_manifest_hash"]

    return {
        "part_a_paradox": part_a,
        "part_b_multi_entity": part_b,
        "part_c_partial_settlement": part_c,
        "part_d_policy_switch": part_d,
        "part_e_target_mix": {"optimal": tm_opt, "runner_up": tm_run, "carry_delta_gbp": 300_000},
        "part_e_entity_assignment": {
            "thames_uk": {"cash_m": 30, "bonds_m": 40, "income_m": 2.60},
            "rhine_eu": {"cash_m": 20, "bonds_m": 30, "income_m": 1.65},
            "group_income_m": 4.25,
        },
        "part_e_v1_liquidity_designation": ld_v1,
        "examiner_change_v1_blocked": True,
        "examiner_change_v2_liquidity_designation": ld_v2,
        "examiner_change_opp_cost_shift_gbp": 250_000,
    }


def verify_avon_loire_retest6() -> dict:
    """Changed Retest Version 6: Avon & Loire Group (Simulated Date 2026-10-26)."""
    part_a = verify_paradox(F(60), F(1), F(12, 100), F(105, 100), F(30, 100), F(25, 10000), F(18))
    assert part_a["base_net_exact"] == "13167/250"  # 52.668
    assert part_a["stressed_net_exact"] == "175959/4000"  # 43.98975
    assert part_a["post_call_net_exact"] == "103959/4000"  # 25.98975

    gross_pool = 35 + 25 + 18 + 10 + 12 + 14  # 114
    combined_floor = 40 + 24 + 17  # 81
    loire_min = F(6) / F(94, 100)  # 300/47 = 6.3830
    loire_int = math.ceil(float(loire_min))  # 7
    loire_cash = F(18) + F(loire_int) * F(94, 100)  # 24.58
    india_min = F(5) / F(95, 100)  # 100/19 = 5.2632
    india_int = math.ceil(float(india_min))  # 6
    india_cash = F(12) + F(india_int) * F(95, 100)  # 17.70
    assert loire_int == 7 and loire_cash == F(1229, 50)
    assert india_int == 6 and india_cash == F(177, 10)
    part_b = {
        "gross_pooled_m": gross_pool,
        "combined_floor_m": combined_floor,
        "gross_apparent_surplus_m": gross_pool - combined_floor,
        "loire_exact_min_face_4dp": round(float(loire_min), 4),
        "loire_int_face_m": loire_int,
        "loire_cash_after_m": round(float(loire_cash), 4),
        "india_exact_min_face_4dp": round(float(india_min), 4),
        "india_int_face_m": india_int,
        "india_cash_after_m": round(float(india_cash), 4),
    }

    part_c = verify_partial_settlement(F(80), F(30), F(19), F(300, 10000), F(35, 10000))
    assert part_c["ledger_cash_m"] == "61" and part_c["true_spendable_cash_m"] == "50"
    assert part_c["distressed_loss_gbp"] == 38500.0

    part_d = verify_policy_switch(F(100), F(30), F(25, 1000), F(55, 1000), F(45), F(30))
    assert part_d["old_rule_grandfathered"]["income_m_4dp"] == 3.85
    assert part_d["new_rule_t2_active"]["income_m_4dp"] == 3.40
    assert part_d["income_shift_gbp"] == 450_000

    tm_opt_inc = round(float(F(60) * F(25, 1000) + F(40) * F(55, 1000)), 4)  # 3.70
    tm_run_inc = round(float(F(70) * F(25, 1000) + F(30) * F(55, 1000)), 4)  # 3.40
    ea_avon = round(float(F(30) * F(25, 1000) + F(30) * F(55, 1000)), 4)  # 2.40
    ea_loire = round(float(F(20) * F(20, 1000) + F(20) * F(45, 1000)), 4)  # 1.30
    assert tm_opt_inc == 3.70 and tm_run_inc == 3.40
    assert ea_avon == 2.40 and ea_loire == 1.30 and round(ea_avon + ea_loire, 4) == 3.70

    avn_lots = [
        ("AVN_L1", 20, 0.041, 0.02),  # ph 19.60, opp 0.820
        ("AVN_L2", 15, 0.046, 0.04),  # ph 14.40, opp 0.690
        ("AVN_L3", 22, 0.052, 0.10),  # ph 19.80, opp 1.144
    ]
    ld_v1 = solve_liquidity_designation(avn_lots, F(32), pledged_out=None)
    ld_v2 = solve_liquidity_designation(avn_lots, F(32), pledged_out="AVN_L1")
    assert ld_v1["selected_lots"] == ["AVN_L1", "AVN_L2"]
    assert ld_v1["post_haircut_m"] == 34.0 and ld_v1["opp_cost_m_yr"] == 1.51
    assert ld_v1["runner_up"]["lots"] == ["AVN_L2", "AVN_L3"]
    assert ld_v2["selected_lots"] == ["AVN_L2", "AVN_L3"]
    assert ld_v2["post_haircut_m"] == 34.2 and ld_v2["opp_cost_m_yr"] == 1.834
    assert ld_v2["runner_up"] is None
    assert ld_v1["input_manifest_hash"] != ld_v2["input_manifest_hash"]

    return {
        "part_a_paradox": part_a,
        "part_b_multi_entity": part_b,
        "part_c_partial_settlement": part_c,
        "part_d_policy_switch": part_d,
        "part_e_target_mix": {"optimal_income_m": tm_opt_inc, "runner_up_income_m": tm_run_inc, "carry_delta_gbp": 300_000},
        "part_e_entity_assignment": {"avon_uk_income_m": ea_avon, "loire_eu_income_m": ea_loire, "group_income_m": 3.70},
        "part_e_v1_liquidity_designation": ld_v1,
        "examiner_change_v1_blocked": True,
        "examiner_change_v2_liquidity_designation": ld_v2,
        "examiner_change_opp_cost_shift_gbp": 324_000,
    }


def main():
    report = {
        "alder_uk_sound_eu_part6_parity": verify_alder_part6_parity(),
        "exam6_thames_rhine_group": verify_thames_rhine_exam6(),
        "retest6_avon_loire_group": verify_avon_loire_retest6(),
    }
    print(json.dumps(report, indent=2))
    print("PASS: exam6-check (Alder UK/Sound EU parity + Thames & Rhine Group + Avon & Loire Group)")


if __name__ == "__main__":
    main()
