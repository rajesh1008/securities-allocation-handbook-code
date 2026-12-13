"""Unit tests for Part 6 (Chapters 26-30) and Independent Capstone Defence."""
import unittest
from fractions import Fraction as F
import part6_capstone as p6


class TestPart6Capstone(unittest.TestCase):
    def test_ch26_price_rises_yet_net_liquidity_drops(self):
        r = p6.ch26_price_up_haircut_up_paradox()
        self.assertGreater(F(r["stressed_gross_mv"]), F(r["base_gross_mv"]))
        self.assertLess(r["stressed_net_monetisable_m"], r["base_net_monetisable_m"])
        self.assertLess(r["paradox_liquidity_drop_m"], -4.0)

    def test_ch28_partial_settlement_preserves_pending_cash_commitment(self):
        r = p6.ch28_partial_settlement_replay()
        self.assertEqual(r["settlement_date_ledger_cash_m"], 38)
        self.assertEqual(r["true_spendable_free_cash_m"], 30)

    def test_ch29_effective_date_shifts_allocation(self):
        r = p6.ch29_policy_effective_date_switch()
        self.assertEqual(r["today_t0_old_rule_grandfathered"]["bond_m"], 50)
        self.assertEqual(r["settlement_t2_new_rule_active"]["bond_m"], 35)
        self.assertEqual(r["income_shift_solely_from_effective_date_gbp"], 450_000)

    def test_ch30_capstone_blocks_v1_after_examiner_pledge_and_regenerates_v2(self):
        r = p6.verify_capstone_post_approval_block()
        self.assertTrue(r["v1_execution_blocked"])
        self.assertIn("CAP_L1", r["v1_preserved_historical"]["selected_lots"])
        self.assertNotIn("CAP_L1", r["v2_regenerated_actionable"]["selected_lots"])
        self.assertEqual(r["v2_regenerated_actionable"]["selected_lots"], ["CAP_L2", "CAP_L3"])
        self.assertGreaterEqual(r["v2_regenerated_actionable"]["post_haircut_value_m"], 28.0)


if __name__ == "__main__":
    unittest.main()
