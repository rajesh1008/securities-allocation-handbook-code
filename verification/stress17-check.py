"""Independent verification replay script for Chapter 16 (stress17, coherent stress,
reprice-before-haircut, Reg Q AOCI re-ranking, Investigation 5 T+0 survival, and Mersey Bank)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lab"))
import stress17


def analytical_par_bond_price(face: float, coupon_rate: float, maturity_years: int, ytm: float) -> float:
    """Independent closed-form annuity + redemption bond pricing oracle."""
    annuity = (1.0 - (1.0 + ytm) ** (-maturity_years)) / ytm
    return face * coupon_rate * annuity + face / ((1.0 + ytm) ** maturity_years)


def main() -> None:
    live = stress17.portfolio_stress_suite()
    live["mersey_blind"] = stress17.mersey_blind_transfer()
    ev = json.loads((ROOT / "evidence" / "stress17.json").read_text())

    # 1. Exact bit-for-bit match against frozen evidence/stress17.json
    assert live == ev, "Live stress17 output diverged from evidence/stress17.json"

    # 2. Independent closed-form analytical DCF oracle check (< 1e-12 across all bonds)
    checks = [
        (25.0, 0.04, 2, 0.06),
        (30.0, 0.05, 5, 0.07),
        (30.0, 0.05, 5, 0.085),
        (20.0, 0.035, 4, 0.047),
        (50.0, 0.05, 5, 0.085),
        (35.0, 0.04, 2, 0.06),
        (15.0, 0.05, 5, 0.085),
        (60.0, 0.05, 5, 0.07),
        (30.0, 0.04, 3, 0.055),
        (30.0, 0.052, 6, 0.087),
    ]
    for face, cpn, mat, ytm in checks:
        p_iter = stress17.price_bond(face, cpn, mat, ytm)
        p_an = analytical_par_bond_price(face, cpn, mat, ytm)
        assert abs(p_iter - p_an) < 1e-12, f"Analytical mismatch for {(face, cpn, mat, ytm)}: {p_iter} vs {p_an}"

    # 3. Verify all 6 Alder UK + Sound EU scenarios & coherent vs naive additive invariant
    sc = {s["scenario"]: s for s in live["scenarios"]}
    assert sc["Base"]["total_mv"] == 100.0
    assert sc["Base"]["post_hc_liquidity"] == 96.5
    assert sc["Parallel +200 bps"]["total_mv"] == 95.2211
    assert sc["Parallel +200 bps"]["mtm_pnl"] == -4.7789
    assert sc["Parallel +200 bps"]["oci_pnl"] == -3.3768
    assert sc["Parallel +200 bps"]["stale_mv_overstatement_cov"] == 2.2633

    assert sc["Bear Steepener (+50bp 2Y, +250bp 5Y)"]["total_mv"] == 95.6677
    assert sc["Bear Steepener (+50bp 2Y, +250bp 5Y)"]["mtm_pnl"] == -4.3323
    assert sc["Bear Steepener (+50bp 2Y, +250bp 5Y)"]["stale_mv_overstatement_cov"] == 2.7917

    assert sc["Covered Spread +180 bps & Haircut 8%->20%"]["total_mv"] == 97.774
    assert sc["Covered Spread +180 bps & Haircut 8%->20%"]["post_hc_liquidity"] == 91.1192
    assert sc["Covered Spread +180 bps & Haircut 8%->20%"]["stale_mv_overstatement_cov"] == 1.7808

    assert sc["EUR Depreciation -12% (FX 0.88)"]["mv_bund4_gbp"] == 17.6
    assert sc["EUR Depreciation -12% (FX 0.88)"]["mtm_pnl"] == -2.4
    assert sc["EUR Depreciation -12% (FX 0.88)"]["oci_pnl"] == 0.0
    assert sc["EUR Depreciation -12% (FX 0.88)"]["post_hc_liquidity"] == 94.172

    comb_key = "Coherent Combined Stress (Twist + Spread + FX -8% + Haircuts + £25m Outflow)"
    comb = sc[comb_key]
    assert comb["mv_gilt2"] == 24.3076
    assert comb["mv_cov5"] == 25.8623
    assert comb["mv_bund4_gbp"] == 17.6116
    assert comb["total_mv"] == 92.7815
    assert comb["mtm_pnl"] == -7.2185
    assert comb["oci_pnl"] == -4.83
    assert comb["post_hc_liquidity"] == 84.8197
    assert comb["net_survival_buffer"] == 59.8197
    assert comb["stale_mv_overstatement_cov"] == 3.2274

    # Naive sum of independent MTM losses strictly exceeds coherent combined MTM loss
    assert live["naive_sum_indep_mtm"] == -9.4049
    assert live["combined_mtm"] == -7.2185
    assert live["naive_sum_indep_mtm"] < live["combined_mtm"]

    # Cross-border solo UK T+0 check (excluding ring-fenced Sound EU Bund and T+2 UK Covered)
    uk_solo_post_hc = round(25.0 + comb["mv_gilt2"] * 0.95 + comb["mv_cov5"] * 0.78, 4)
    uk_solo_t0 = round(25.0 + comb["mv_gilt2"] * 0.95, 4)
    eu_trapped = round(comb["mv_bund4_gbp"] * 0.94, 4)
    assert abs((uk_solo_post_hc + eu_trapped) - comb["post_hc_liquidity"]) < 0.001
    assert uk_solo_t0 == 48.0922
    assert round(uk_solo_t0 - 55.0, 4) == -6.9078

    # 4. Reg Q §217.22 AOCI capital filter re-ranking verification
    rq = live["regq_rerank"]
    assert rq["alpha_yield_m"] == 3.8
    assert rq["beta_yield_m"] == 3.62
    assert rq["alpha_fvoci_loss_200bp"] == -4.9202
    assert rq["beta_fvoci_loss_200bp"] == -2.4601
    assert rq["score_with_aoci_filter"] == {"alpha": 3.8, "beta": 3.62, "winner": "Alpha"}
    assert rq["score_without_aoci_filter_lambda010"] == {"alpha": 3.308, "beta": 3.374, "winner": "Beta"}

    # 5. Required Investigation 5 (Nominal optimum vs Stress-tested survival under £55m T+0 outflow)
    i5 = live["investigation_5"]
    nom = i5["nominal_plan"]
    alt = i5["stress_tested_alt"]
    assert nom["base_income_m"] == 3.5
    assert nom["stressed_mv_total"] == 93.1039
    assert nom["t0_monetisable_cash"] == 50.0
    assert nom["survives_55m_t0_outflow"] is False
    assert nom["t0_shortfall_vs_55m"] == -5.0

    assert alt["base_income_m"] == 3.15
    assert alt["stressed_mv_total"] == 96.6478
    assert alt["t0_monetisable_cash"] == 82.368
    assert alt["survives_55m_t0_outflow"] is True
    assert alt["t0_surplus_vs_55m"] == 27.368
    assert round(nom["base_income_m"] - alt["base_income_m"], 4) == 0.35

    # 6. Mersey Bank blind transfer independent verification
    m = live["mersey_blind"]
    p3_an = analytical_par_bond_price(30.0, 0.04, 3, 0.055)
    p6_an = analytical_par_bond_price(30.0, 0.052, 6, 0.087)
    assert m["mv_gilt3"] == round(p3_an, 4) == 28.7859
    assert m["mv_cov6"] == round(p6_an, 4) == 25.2474
    assert m["total_mv"] == round(20.0 + p3_an + p6_an, 4) == 74.0333
    assert m["mtm_loss"] == round(20.0 + p3_an + p6_an - 80.0, 4) == -5.9667
    assert m["correct_post_hc_liq"] == round(20.0 + p3_an * 0.94 + p6_an * 0.75, 4) == 65.9943
    assert m["stale_par_hc_liq"] == 70.7
    assert m["overstatement_from_stale_mv"] == 4.7057
    assert m["net_buffer_after_35m_outflow"] == 30.9943
    mersey_t0_cash = round(20.0 + p3_an * 0.94, 4)
    assert mersey_t0_cash == 47.0588
    assert round(mersey_t0_cash - 35.0, 4) == 12.0588

    summary = {
        "evidence_exact_match": True,
        "analytical_dcf_max_err_lt_1e12": True,
        "combined_mtm_m": comb["mtm_pnl"],
        "naive_sum_indep_mtm_m": live["naive_sum_indep_mtm"],
        "combined_stale_overstatement_cov_m": comb["stale_mv_overstatement_cov"],
        "inv5_nominal_t0_shortfall_m": nom["t0_shortfall_vs_55m"],
        "inv5_alt_t0_surplus_m": alt["t0_surplus_vs_55m"],
        "regq_winner_flip": [
            rq["score_with_aoci_filter"]["winner"],
            rq["score_without_aoci_filter_lambda010"]["winner"],
        ],
        "mersey_correct_post_hc_liq_m": m["correct_post_hc_liq"],
        "mersey_overstatement_from_stale_mv_m": m["overstatement_from_stale_mv"],
        "mersey_net_buffer_m": m["net_buffer_after_35m_outflow"],
        "mersey_t0_surplus_m": round(mersey_t0_cash - 35.0, 4),
    }
    print(json.dumps(summary, indent=2))
    print("PASS: stress17-check")


if __name__ == "__main__":
    main()
