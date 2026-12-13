"""Unit tests for Chapters 18, 19, and 20 labs (part4_labs)."""
import unittest
import part4_labs


class TestPart4Labs(unittest.TestCase):
    def test_ch18_frontier_monotonic_and_dominates_existing_book(self):
        f = part4_labs.sweep_efficient_frontier()
        c_inc = [p["income_m"] for p in f["continuous_frontier"]]
        d_inc = [p["income_m"] for p in f["discrete_frontier"]]
        # Monotonic non-decreasing income as duration cap relaxes
        self.assertEqual(c_inc, sorted(c_inc))
        self.assertEqual(d_inc, sorted(d_inc))
        # Continuous frontier >= discrete frontier at every duration cap
        for ci, di in zip(c_inc, d_inc):
            self.assertGreaterEqual(ci + 1e-9, di)
        # Existing book (dur 220, inc 3.60) is strictly dominated by frontier at dur 220!
        p220 = [p for p in f["continuous_frontier"] if p["dur_cap"] == 220][0]
        self.assertGreater(p220["income_m"], f["dominated_existing_book"]["income_m"])

    def test_ch19_liquidity_price_zero_slack_and_discrete_jump(self):
        rows = {r["cash_floor"]: r for r in part4_labs.sensitivity_lp_vs_milp()["liquidity_price_sweep"]}
        # Zero opp cost in slack region 30..50
        self.assertEqual(rows[30]["lp_income"], 3.5)
        self.assertEqual(rows[40]["lp_income"], 3.5)
        self.assertEqual(rows[50]["lp_income"], 3.5)
        self.assertEqual(rows[40]["lp_floor_shadow"], 0.0)
        # At floor 60: 0.30m forgone (3.5 -> 3.2)
        self.assertAlmostEqual(rows[60]["lp_income"], 3.2)
        self.assertAlmostEqual(rows[60]["lp_floor_shadow"], -0.03)
        # At floor 51 under indivisible £10m lots: income plunges from 3.50 to 3.20 (-£300k for 1 unit!)
        self.assertAlmostEqual(rows[50]["disc10_income"], 3.5)
        self.assertAlmostEqual(rows[51]["disc10_income"], 3.2)
        self.assertAlmostEqual(rows[51]["lp_income"], 3.47)

    def test_ch20_infeasibility_20_unit_conflict_and_farkas(self):
        inf = part4_labs.infeasibility_certificate_case()
        self.assertEqual(inf["hard_status"], 2)
        self.assertFalse(inf["hard_success"])
        self.assertAlmostEqual(inf["diagnostic_min_shortfall_units"], 20.0)


if __name__ == "__main__":
    unittest.main()
