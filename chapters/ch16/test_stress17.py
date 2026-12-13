"""Unit tests for Chapter 16 Interest-Rate Stress lab (stress17)."""
import unittest
import stress17


class TestStress17(unittest.TestCase):
    def test_reprice_before_haircut_and_coherent_vs_additive(self):
        r = stress17.portfolio_stress_suite()
        comb = r["scenarios"][-1]
        self.assertGreater(comb["stale_mv_overstatement_cov"], 2.0)
        # Naive sum of independent worst-case MTM shocks exceeds coherent combined loss
        self.assertLess(r["naive_sum_indep_mtm"], r["combined_mtm"])
        # Base post-haircut liquidity = 96.50m
        self.assertAlmostEqual(r["scenarios"][0]["post_hc_liquidity"], 96.50, places=2)

    def test_regq_aoci_filter_flips_winner_without_changing_prices(self):
        rq = stress17.portfolio_stress_suite()["regq_rerank"]
        self.assertEqual(rq["score_with_aoci_filter"]["winner"], "Alpha")
        self.assertEqual(rq["score_without_aoci_filter_lambda010"]["winner"], "Beta")

    def test_investigation_5_nominal_fails_t0_outflow_while_alt_survives(self):
        i5 = stress17.portfolio_stress_suite()["investigation_5"]
        self.assertFalse(i5["nominal_plan"]["survives_55m_t0_outflow"])
        self.assertTrue(i5["stress_tested_alt"]["survives_55m_t0_outflow"])
        self.assertGreater(i5["nominal_plan"]["base_income_m"], i5["stress_tested_alt"]["base_income_m"])

    def test_mersey_blind_transfer(self):
        m = stress17.mersey_blind_transfer()
        self.assertLess(m["mtm_loss"], -5.0)
        self.assertGreater(m["overstatement_from_stale_mv"], 4.0)


if __name__ == "__main__":
    unittest.main()
