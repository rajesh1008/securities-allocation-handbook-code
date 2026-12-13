"""Unit tests for Chapter 15 Multi-Period Planning & Settlement Ladder lab (ladder16)."""
import unittest
import ladder16


class TestLadder16(unittest.TestCase):
    def test_concealed_peak_gap_despite_healthy_day5(self):
        g = ladder16.concealed_gap_case()
        self.assertTrue(g["day5_passes_floor"])
        self.assertEqual(g["day5_closing_cash_m"], "35")
        self.assertEqual(g["peak_gap_day"], 3)
        self.assertEqual(g["peak_gap_closing_cash_m"], "-15")
        self.assertEqual(g["peak_floor_shortfall_m"], "35")

    def test_multi_period_milp_bridges_day3_with_t2_and_haircut_jump(self):
        jump = ladder16.multi_period_milp(t2_sale_lag=True, day3_haircut_jump=True)
        no_jump = ladder16.multi_period_milp(t2_sale_lag=True, day3_haircut_jump=False)
        self.assertEqual(jump["status"], 0)
        self.assertEqual(no_jump["status"], 0)
        # Under Day-3 haircut jump (12%), 6 repo lots yield only 26.4m (short 8.6m of 35m gap!),
        # so MUST sell Bond C on Day 1 (T+2 settles Day 3!) to avoid punitive overdraft!
        self.assertGreater(jump["sell_C_lots_by_day"][0], 0)
        self.assertEqual(jump["overdraft_by_day"][2], 0.0)
        # Haircut jump strictly increases total bridge cost!
        self.assertGreater(jump["total_bridge_cost_m"], no_jump["total_bridge_cost_m"])

    def test_tyne_blind_transfer(self):
        t = ladder16.tyne_blind_transfer()
        self.assertEqual(t["day2_closing_cash_m"], "15")
        self.assertEqual(t["sell_day1_lots"], 1)
        self.assertEqual(t["repo_day2_lots"], 2)
        self.assertEqual(t["overdraft_day2_m"], "11/10")


if __name__ == "__main__":
    unittest.main()
