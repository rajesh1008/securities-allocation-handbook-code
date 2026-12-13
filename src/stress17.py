"""Chapter 16 Interest-Rate Stress lab: full nonlinear DCF repricing under parallel shifts,
steepening/flattening twists, credit spread widening, FX moves, haircut jumps, and deposit
outflows; distinguishes sum of independent scenario maxima from a coherent simultaneous stress;
demonstrates repricing BEFORE recomputing eligibility/haircuts; Reg Q OCI capital filter vs
non-filter re-ranking; and Mersey Bank blind stress transfer. All data are synthetic."""
from fractions import Fraction as F
import json
import math


def price_bond(face, coupon_rate, maturity_years, ytm):
    """Exact annual-coupon discounted cash flow (DCF) full repricing."""
    pv = 0.0
    for t in range(1, maturity_years + 1):
        cf = face * coupon_rate + (face if t == maturity_years else 0.0)
        pv += cf / ((1.0 + ytm) ** t)
    return pv


def mod_duration(face, coupon_rate, maturity_years, ytm, bump=0.0001):
    """Central-difference modified duration via +/-1 bp full repricing."""
    p0 = price_bond(face, coupon_rate, maturity_years, ytm)
    p_up = price_bond(face, coupon_rate, maturity_years, ytm + bump)
    p_dn = price_bond(face, coupon_rate, maturity_years, ytm - bump)
    return (p_dn - p_up) / (2.0 * bump * p0)


def portfolio_stress_suite():
    """Alder UK + Sound EU 4-asset portfolio (£100m eq. opening value):
      - Cash GBP: £25m (rate 2.0%, dur 0, haircut 0%)
      - 2Y UK Gilt (L1): £25m face, 4.0% cpn, base ytm 4.0% (par), base spread 0 bp, base haircut 2%
      - 5Y UK Covered Bond (L2A): £30m face, 5.0% cpn, base ytm 5.0% (par), base spread 60 bp, base haircut 8%
      - 4Y EUR Sovereign Bund (L1 EUR): €20m face at base FX 1.00 GBP/EUR, 3.5% cpn, base ytm 3.5% (par), base haircut 3%
    Base market value = 25 + 25 + 30 + 20 = £100.0m.
    Base post-haircut liquidity = 25 + 25*0.98 + 30*0.92 + 20*0.97 = 25 + 24.5 + 27.6 + 19.4 = £96.50m."""
    base = {
        "cash": 25.0,
        "gilt2": {"face": 25.0, "cpn": 0.04, "mat": 2, "ytm": 0.04, "hc": 0.02, "acct": "FVOCI"},
        "cov5": {"face": 30.0, "cpn": 0.05, "mat": 5, "ytm": 0.05, "hc": 0.08, "acct": "FVOCI"},
        "bund4": {"face": 20.0, "cpn": 0.035, "mat": 4, "ytm": 0.035, "hc": 0.03, "fx": 1.00, "acct": "AC"},
    }

    def eval_scenario(name, d_2y=0.0, d_5y=0.0, d_spread_cov=0.0, d_eur_y=0.0,
                      fx_eur_gbp=1.00, hc_gilt=0.02, hc_cov=0.08, hc_bund=0.03,
                      outflow_gbp=0.0, cov_ineligible=False):
        p_g2 = price_bond(base["gilt2"]["face"], base["gilt2"]["cpn"], 2, base["gilt2"]["ytm"] + d_2y)
        p_c5 = price_bond(base["cov5"]["face"], base["cov5"]["cpn"], 5, base["cov5"]["ytm"] + d_5y + d_spread_cov)
        p_b4_eur = price_bond(base["bund4"]["face"], base["bund4"]["cpn"], 4, base["bund4"]["ytm"] + d_eur_y)
        p_b4_gbp = p_b4_eur * fx_eur_gbp
        mv_total = base["cash"] + p_g2 + p_c5 + p_b4_gbp
        mtm_pnl = mv_total - 100.0
        # OCI hit (FVOCI assets only: gilt2 + cov5; bund4 is AC)
        oci_hit = (p_g2 - 25.0) + (p_c5 - 30.0)
        # Reprice FIRST, THEN apply stressed haircuts & eligibility!
        liq_g2 = p_g2 * (1.0 - hc_gilt)
        liq_c5 = 0.0 if cov_ineligible else p_c5 * (1.0 - hc_cov)
        liq_b4 = p_b4_gbp * (1.0 - hc_bund)
        post_hc_liq = base["cash"] + liq_g2 + liq_c5 + liq_b4
        net_liq_after_outflow = post_hc_liq - outflow_gbp
        # Also compute WRONG order (haircut on stale par MV then subtract MTM) vs CORRECT order (reprice then haircut)
        wrong_liq_cov = 0.0 if cov_ineligible else 30.0 * (1.0 - hc_cov)
        return {
            "scenario": name,
            "mv_gilt2": round(p_g2, 4), "mv_cov5": round(p_c5, 4), "mv_bund4_gbp": round(p_b4_gbp, 4),
            "total_mv": round(mv_total, 4),
            "mtm_pnl": round(mtm_pnl, 4),
            "oci_pnl": round(oci_hit, 4),
            "post_hc_liquidity": round(post_hc_liq, 4),
            "outflow_gbp": outflow_gbp,
            "net_survival_buffer": round(net_liq_after_outflow, 4),
            "stale_mv_overstatement_cov": round(wrong_liq_cov - liq_c5, 4),
        }

    # Base + 4 standalone single-factor shocks + 1 coherent combined stress + 1 bear-flattener twist
    s_base = eval_scenario("Base")
    s_rate_up200 = eval_scenario("Parallel +200 bps", d_2y=0.02, d_5y=0.02, d_eur_y=0.02)
    s_steepener = eval_scenario("Bear Steepener (+50bp 2Y, +250bp 5Y)", d_2y=0.005, d_5y=0.025, d_eur_y=0.015)
    s_spread = eval_scenario("Covered Spread +180 bps & Haircut 8%->20%", d_spread_cov=0.018, hc_cov=0.20)
    s_fx = eval_scenario("EUR Depreciation -12% (FX 0.88)", fx_eur_gbp=0.88)
    s_combined = eval_scenario(
        "Coherent Combined Stress (Twist + Spread + FX -8% + Haircuts + £25m Outflow)",
        d_2y=0.015, d_5y=0.020, d_spread_cov=0.015, d_eur_y=0.012,
        fx_eur_gbp=0.92, hc_gilt=0.05, hc_cov=0.22, hc_bund=0.06, outflow_gbp=25.0,
    )
    # Sum of worst independent MTM losses (naive additive worst-of-worst fallacy!)
    sum_indep_mtm = round(s_rate_up200["mtm_pnl"] + s_spread["mtm_pnl"] + s_fx["mtm_pnl"], 4)

    # Reg Q §217.22 OCI Capital Filter re-ranking illustration (two candidate portfolios, same economic paths!)
    # Portfolio Alpha: £60m FVOCI 5Y Covered + £40m Cash -> higher yield 3.80%, OCI loss under +200bp = -4.91m
    # Portfolio Beta: £30m FVOCI 5Y Covered + £30m AC 4Y Gilt (4.4%) + £40m Cash -> lower yield 3.62%, OCI loss = -2.45m
    # Capital-volatility-penalised score = Annual_Income - lambda_cap * |CET1_OCI_Hit|
    # Under AOCI Opt-Out (non-advanced bank electing §217.22(b)(2) filter): CET1_OCI_Hit = 0 -> Alpha wins (3.80 > 3.62)!
    # Under No AOCI Filter (Category I/II bank): CET1_OCI_Hit = full FVOCI MTM -> with lambda=0.10:
    #   Alpha score = 3.80 - 0.10*4.91 = 3.309; Beta score = 3.62 - 0.10*2.45 = 3.375 -> BETA WINS without changing price paths!
    p5_up200 = price_bond(60.0, 0.05, 5, 0.07)
    alpha_oci_200 = round(p5_up200 - 60.0, 4)
    beta_oci_200 = round((price_bond(30.0, 0.05, 5, 0.07) - 30.0), 4)
    regq_rerank = {
        "alpha_yield_m": 3.80, "beta_yield_m": 3.62,
        "alpha_fvoci_loss_200bp": alpha_oci_200, "beta_fvoci_loss_200bp": beta_oci_200,
        "score_with_aoci_filter": {"alpha": 3.80, "beta": 3.62, "winner": "Alpha"},
        "score_without_aoci_filter_lambda010": {
            "alpha": round(3.80 + 0.10 * alpha_oci_200, 4),
            "beta": round(3.62 + 0.10 * beta_oci_200, 4),
            "winner": "Beta",
        },
    }

    # Investigation 5 comparison: Nominal optimum (50 cash, 50 5Y Covered) vs Stress-tested alternative (50 cash, 35 2Y Gilt, 15 5Y Covered)
    # under +200bp rate + 150bp covered spread + covered haircut 8%->25% + £40m T+0 outflow (2Y Gilt T+0 repo @ 4% hc, 5Y Cov T+2 sale delayed!)
    nom_g_mv = price_bond(50.0, 0.05, 5, 0.085)  # +200bp rate +150bp spread = 8.5%
    alt_g2_mv = price_bond(35.0, 0.04, 2, 0.06)
    alt_c5_mv = price_bond(15.0, 0.05, 5, 0.085)
    inv5 = {
        "nominal_plan": {
            "holdings": "50 Cash, 50 5Y Covered",
            "base_income_m": 3.50,
            "stressed_mv_total": round(50.0 + nom_g_mv, 4),
            "t0_monetisable_cash": 50.0,  # Covered T+2 delayed -> £0 on T+0!
            "survives_55m_t0_outflow": False,
            "t0_shortfall_vs_55m": -5.0,
        },
        "stress_tested_alt": {
            "holdings": "50 Cash, 35 2Y Gilt, 15 5Y Covered",
            "base_income_m": round(50 * 0.02 + 35 * 0.04 + 15 * 0.05, 4),
            "stressed_mv_total": round(50.0 + alt_g2_mv + alt_c5_mv, 4),
            "t0_monetisable_cash": round(50.0 + alt_g2_mv * 0.96, 4),
            "survives_55m_t0_outflow": True,
            "t0_surplus_vs_55m": round(50.0 + alt_g2_mv * 0.96 - 55.0, 4),
        },
    }

    return {
        "scenarios": [s_base, s_rate_up200, s_steepener, s_spread, s_fx, s_combined],
        "naive_sum_indep_mtm": sum_indep_mtm,
        "combined_mtm": s_combined["mtm_pnl"],
        "regq_rerank": regq_rerank,
        "investigation_5": inv5,
    }


def mersey_blind_transfer():
    """Mersey Bank blind stress case (answer withheld from lab/mersey17.md):
    £80m book: £20m Cash, £30m 3Y Gilt (4.0% cpn, base 4.0% ytm, base hc 3%),
    £30m 6Y Covered (5.2% cpn, base 5.2% ytm, base hc 10%).
    Combined Stress: +150bp 3Y rate, +220bp 6Y rate, +130bp covered spread, gilt hc 6%, covered hc 25%, outflow £35m."""
    p3 = price_bond(30.0, 0.04, 3, 0.055)
    p6 = price_bond(30.0, 0.052, 6, 0.052 + 0.022 + 0.013)  # 8.7%
    mv = 20.0 + p3 + p6
    post_hc = 20.0 + p3 * 0.94 + p6 * 0.75
    stale_hc = 20.0 + 30.0 * 0.94 + 30.0 * 0.75
    return {
        "mv_gilt3": round(p3, 4), "mv_cov6": round(p6, 4), "total_mv": round(mv, 4),
        "mtm_loss": round(mv - 80.0, 4),
        "correct_post_hc_liq": round(post_hc, 4),
        "stale_par_hc_liq": round(stale_hc, 4),
        "overstatement_from_stale_mv": round(stale_hc - post_hc, 4),
        "net_buffer_after_35m_outflow": round(post_hc - 35.0, 4),
    }


if __name__ == "__main__":
    out = portfolio_stress_suite()
    out["mersey_blind"] = mersey_blind_transfer()
    print(json.dumps(out, indent=2))
