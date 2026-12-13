"""Independent verification replay script for Chapter 17 (Robust Allocation & CVaR LP, robust18)."""
import json
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lab"))
import robust18  # noqa: E402


SCENARIOS_EXACT = [
    ("S0_Base", Fraction(45, 100), [Fraction(20, 1000), Fraction(36, 1000), Fraction(56, 1000), Fraction(68, 1000)]),
    ("S1_Bull", Fraction(15, 100), [Fraction(12, 1000), Fraction(52, 1000), Fraction(95, 1000), Fraction(120, 1000)]),
    ("S2_Steep", Fraction(20, 100), [Fraction(24, 1000), Fraction(30, 1000), Fraction(34, 1000), Fraction(26, 1000)]),
    ("S3_ShortSpike", Fraction(12, 100), [Fraction(42, 1000), Fraction(8, 1000), Fraction(-20, 1000), Fraction(-45, 1000)]),
    ("S4_Crisis", Fraction(8, 100), [Fraction(35, 1000), Fraction(15, 1000), Fraction(-65, 1000), Fraction(-115, 1000)]),
]
DURS_EXACT = [Fraction(0), Fraction(19, 10), Fraction(44, 10), Fraction(58, 10)]


def exact_eval(x_frac):
    """Exact rational portfolio evaluation and manual sorted-tail 20% CVaR integration."""
    assert sum(x_frac) == Fraction(100), f"Budget violation: {sum(x_frac)}"
    assert all(v >= 0 for v in x_frac), f"Negative holding: {x_frac}"
    assert x_frac[0] >= Fraction(20), f"Cash floor breach: {x_frac[0]}"
    dur = sum(d * v for d, v in zip(DURS_EXACT, x_frac))
    assert dur <= Fraction(350), f"Duration ceiling breach: {dur}"
    assert x_frac[3] <= Fraction(35), f"Corporate cap breach: {x_frac[3]}"

    rets = {}
    exp_ret = Fraction(0)
    tail_rows = []
    for name, p, rv in SCENARIOS_EXACT:
        val = sum(r * v for r, v in zip(rv, x_frac))
        rets[name] = val
        exp_ret += p * val
        tail_rows.append((val, p, name))

    tail_rows.sort(key=lambda t: t[0])
    alpha = Fraction(1, 5)
    rem = alpha
    cvar_num = Fraction(0)
    for val, p, _ in tail_rows:
        take = min(rem, p)
        cvar_num += val * take
        rem -= take
        if rem == 0:
            break
    cvar = cvar_num / alpha
    return {
        "x": [round(float(v), 4) for v in x_frac],
        "duration_used": round(float(dur), 4),
        "expected_return_m": round(float(exp_ret), 4),
        "scenario_returns_m": {k: round(float(v), 4) for k, v in rets.items()},
        "cvar_20pct_m": round(float(cvar), 4),
        "exact_rets": rets,
        "exact_exp": exp_ret,
        "exact_dur": dur,
        "exact_cvar": cvar,
    }


def main():
    # 1. Cross-check live robust18.report() against frozen evidence/robust18.json
    rep = robust18.report()
    frozen = json.loads((ROOT / "evidence" / "robust18.json").read_text(encoding="utf-8"))
    assert rep == frozen, "Live robust18.report() diverged from frozen evidence/robust18.json!"

    # 2. Verify primal feasibility of every Alder portfolio in evidence/robust18.json
    alder_keys = [
        "nominal_base",
        "expected_return",
        "maximin_S0_S1_S2_only",
        "maximin_all_5",
        "cvar_floor_1m",
        "do_nothing_all_cash",
    ]
    for k in alder_keys:
        entry = rep[k]
        x = entry["x"]
        assert abs(sum(x) - 100.0) <= 1e-3, f"{k} budget mismatch: {sum(x)}"
        assert all(v >= -1e-6 for v in x), f"{k} negative weight: {x}"
        assert x[0] >= 20.0 - 1e-4, f"{k} cash floor breach: {x[0]}"
        assert entry["duration_used"] <= 350.0 + 1e-3, f"{k} duration breach: {entry['duration_used']}"
        assert x[3] <= 35.0 + 1e-4, f"{k} corporate cap breach: {x[3]}"

    # 3. Exact rational verification of Nominal Base LP
    nom_ex = exact_eval([Fraction(20), Fraction(204, 10), Fraction(246, 10), Fraction(35)])
    nom = rep["nominal_base"]
    assert nom["x"] == nom_ex["x"] == [20.0, 20.4, 24.6, 35.0]
    assert nom["duration_used"] == nom_ex["duration_used"] == 350.0
    assert nom["expected_return_m"] == nom_ex["expected_return_m"] == 3.4477
    assert nom["worst_scenario"] == "S4_Crisis"
    assert nom["worst_return_m"] == -4.618
    assert nom["cvar_20pct_m"] == nom_ex["cvar_20pct_m"] == -2.4855
    assert nom["scenario_returns_m"] == nom_ex["scenario_returns_m"]

    # 4. Exact rational verification of Expected-Return LP & Sanitised {S0, S1, S2} Maximin
    exp_ex = exact_eval([Fraction(20), Fraction(8, 10), Fraction(792, 10), Fraction(0)])
    er = rep["expected_return"]
    mm3 = rep["maximin_S0_S1_S2_only"]
    assert er["x"] == mm3["x"] == exp_ex["x"] == [20.0, 0.8, 79.2, 0.0]
    assert er["duration_used"] == mm3["duration_used"] == 350.0
    assert er["expected_return_m"] == mm3["expected_return_m"] == exp_ex["expected_return_m"] == 3.5556
    assert er["worst_scenario"] == mm3["worst_scenario"] == "S4_Crisis"
    assert er["worst_return_m"] == mm3["worst_return_m"] == -4.436
    assert er["cvar_20pct_m"] == mm3["cvar_20pct_m"] == exp_ex["cvar_20pct_m"] == -2.217
    assert er["scenario_returns_m"] == mm3["scenario_returns_m"] == exp_ex["scenario_returns_m"]
    assert mm3["active_scenario_count"] == 3
    assert mm3["active_worst_t"] == 3.1968

    # 5. Verify 4-scenario intermediate ablation {S0, S1, S2, S3}
    mm4 = robust18.solve_maximin(robust18.SCENARIOS[:4])
    mm4_ex = exact_eval([Fraction(55), Fraction(45), Fraction(0), Fraction(0)])
    assert mm4["x"] == mm4_ex["x"] == [55.0, 45.0, 0.0, 0.0]
    assert mm4["duration_used"] == 85.5
    assert mm4["active_worst_t"] == 2.67
    assert mm4["scenario_returns_m"]["S2_Steep"] == mm4["scenario_returns_m"]["S3_ShortSpike"] == 2.67
    assert mm4["scenario_returns_m"]["S4_Crisis"] == 2.6

    # 6. Exact rational verification of All-5 Maximin LP
    mm5_x = [Fraction(750, 13), Fraction(550, 13), Fraction(0), Fraction(0)]
    mm5_ex = exact_eval(mm5_x)
    mm5 = rep["maximin_all_5"]
    assert mm5["x"] == mm5_ex["x"] == [57.6923, 42.3077, 0.0, 0.0]
    assert mm5["duration_used"] == mm5_ex["duration_used"] == 80.3846
    assert mm5["expected_return_m"] == mm5_ex["expected_return_m"] == 2.7129
    assert mm5["active_scenario_count"] == 5
    assert mm5["active_worst_t"] == mm5["worst_return_m"] == mm5["cvar_20pct_m"] == 2.6538
    assert mm5_ex["exact_rets"]["S2_Steep"] == mm5_ex["exact_rets"]["S4_Crisis"] == Fraction(69, 26)
    assert mm5["scenario_returns_m"] == mm5_ex["scenario_returns_m"]

    # 7. Exact rational & Rockafellar-Uryasev verification of CVaR Floor £1.00m LP
    cvar_x = [Fraction(20), Fraction(4070, 61), Fraction(810, 61), Fraction(0)]
    cvar_ex = exact_eval(cvar_x)
    cv = rep["cvar_floor_1m"]
    assert cv["x"] == cvar_ex["x"] == [20.0, 66.7213, 13.2787, 0.0]
    assert cv["duration_used"] == cvar_ex["duration_used"] == 185.1967
    assert cv["expected_return_m"] == cvar_ex["expected_return_m"] == 3.1278
    assert cv["worst_scenario"] == "S4_Crisis"
    assert cv["worst_return_m"] == 0.8377
    assert cv["cvar_floor_m"] == 1.0
    assert cv["cvar_20pct_m"] == 1.0
    assert cvar_ex["exact_cvar"] == Fraction(1, 1)
    assert cv["scenario_returns_m"] == cvar_ex["scenario_returns_m"] == {
        "S0_Base": 3.5456,
        "S1_Bull": 4.971,
        "S2_Steep": 2.9331,
        "S3_ShortSpike": 1.1082,
        "S4_Crisis": 0.8377,
    }
    # Independent Rockafellar-Uryasev auxiliary reconciliation: zeta - (1/alpha) * sum p_s * u_s
    zeta_exact = cvar_ex["exact_rets"]["S3_ShortSpike"]
    assert zeta_exact == Fraction(338, 305)
    assert round(float(zeta_exact), 4) == cv["zeta"] == 1.1082
    alpha_exact = Fraction(1, 5)
    u_exact = [max(Fraction(0), zeta_exact - cvar_ex["exact_rets"][name]) for name, _, _ in SCENARIOS_EXACT]
    assert u_exact[:4] == [Fraction(0)] * 4
    assert u_exact[4] == Fraction(33, 122)
    ru_cvar = zeta_exact - sum(p * u for (_, p, _), u in zip(SCENARIOS_EXACT, u_exact)) / alpha_exact
    assert ru_cvar == Fraction(1, 1)
    assert round(cv["expected_return_m"] - mm5["expected_return_m"], 4) == 0.4149

    # 8. Exact verification of Do-Nothing All-Cash Baseline & Strict Dominance by All-5 Maximin
    dn_ex = exact_eval([Fraction(100), Fraction(0), Fraction(0), Fraction(0)])
    dn = rep["do_nothing_all_cash"]
    assert dn["x"] == [100.0, 0.0, 0.0, 0.0]
    assert dn["duration_used"] == 0.0
    assert dn["expected_return_m"] == dn_ex["expected_return_m"] == 2.344
    assert dn["worst_scenario"] == "S1_Bull"
    assert dn["worst_return_m"] == 1.2
    assert dn["cvar_20pct_m"] == dn_ex["cvar_20pct_m"] == 1.4
    assert dn["scenario_returns_m"] == dn_ex["scenario_returns_m"]
    assert mm5["expected_return_m"] > dn["expected_return_m"]
    assert mm5["worst_return_m"] > dn["worst_return_m"]
    assert mm5["cvar_20pct_m"] > dn["cvar_20pct_m"]
    assert mm5["scenario_returns_m"]["S0_Base"] > dn["scenario_returns_m"]["S0_Base"]

    # 9. Exact rational verification of Severn Bank Blind Transfer
    sev = rep["severn_blind"]
    assert sev["flip_scenario"] == "S3_RateShock"
    assert abs(sev["maximin_S1_S2"][0]) == 0.0
    assert sev["maximin_S1_S2"][1] == 100.0
    assert sev["maximin_S1_S2"][2] == 5.4

    x_s = Fraction(4100, 49)
    x_l = Fraction(800, 49)
    assert x_s + x_l == Fraction(100)
    r_s1 = Fraction(30, 1000) * x_s + Fraction(54, 1000) * x_l
    r_s2 = Fraction(20, 1000) * x_s + Fraction(78, 1000) * x_l
    r_s3 = Fraction(36, 1000) * x_s + Fraction(-4, 1000) * x_l
    assert r_s2 == r_s3 == Fraction(722, 245)
    assert r_s1 == Fraction(831, 245) > r_s2
    assert sev["maximin_all_3"] == [round(float(x_s), 4), round(float(x_l), 4), round(float(r_s2), 4)]
    assert sev["maximin_all_3"] == [83.6735, 16.3265, 2.9469]
    # Verify minimax dual weights flatten slope across S2 (+5.8%) and S3 (-4.0%)
    w_s2, w_s3 = Fraction(20, 49), Fraction(29, 49)
    assert w_s2 + w_s3 == Fraction(1)
    assert w_s2 * Fraction(58, 1000) + w_s3 * Fraction(-40, 1000) == Fraction(0)

    summary = {
        "frozen_json_match": True,
        "alder_five_paradigms": {
            "nominal_base": {"x": nom["x"], "exp_m": nom["expected_return_m"], "s4_m": nom["worst_return_m"], "cvar_m": nom["cvar_20pct_m"]},
            "expected_return": {"x": er["x"], "exp_m": er["expected_return_m"], "s4_m": er["worst_return_m"], "cvar_m": er["cvar_20pct_m"]},
            "cvar_floor_1m": {"x": cv["x"], "dur": cv["duration_used"], "exp_m": cv["expected_return_m"], "zeta": cv["zeta"], "s4_m": cv["worst_return_m"], "cvar_m": cv["cvar_20pct_m"], "u4_exact": str(u_exact[4])},
            "maximin_all_5": {"x": mm5["x"], "dur": mm5["duration_used"], "exp_m": mm5["expected_return_m"], "floor_m": mm5["active_worst_t"]},
            "do_nothing_all_cash": {"x": dn["x"], "exp_m": dn["expected_return_m"], "worst_m": dn["worst_return_m"], "cvar_m": dn["cvar_20pct_m"]},
        },
        "ablation_flip_diffs": {
            "maximin_S0_S1_S2_only_x": mm3["x"],
            "maximin_S0_S1_S2_only_s4_m": mm3["worst_return_m"],
            "maximin_S0_S1_S2_S3_x": mm4["x"],
            "maximin_S0_S1_S2_S3_floor_m": mm4["active_worst_t"],
            "cvar_over_maximin_exp_gain_m": round(cv["expected_return_m"] - mm5["expected_return_m"], 4),
        },
        "severn_blind": {
            "maximin_S1_S2": [0.0, 100.0, 5.4],
            "maximin_all_3": sev["maximin_all_3"],
            "exact_fractions": {"x_S": str(x_s), "x_L": str(x_l), "floor_t": str(r_s2), "S1_Base": str(r_s1)},
            "flip_scenario": sev["flip_scenario"],
            "dual_weights": {"S2_Rally": str(w_s2), "S3_RateShock": str(w_s3)},
        },
    }
    print(json.dumps(summary, indent=2))
    print("PASS: robust18-check")


if __name__ == "__main__":
    main()
