"""Unit and invariant tests for Chapter 13 Discrete Lots & MILP lab (milp14)."""
from fractions import Fraction as F
import unittest
import milp14


class TestMILP14(unittest.TestCase):
    def test_naive_rounding_violates_duration_and_floor_is_suboptimal(self):
        r = milp14.naive_rounding_failure_case()
        self.assertEqual(r["milp_status"], 0)
        # Naive nearest-integer rounding MUST fail a hard constraint!
        self.assertFalse(r["naive_round"]["feasible"])
        self.assertTrue(any("duration_excess" in v for v in r["naive_round"]["violations"]))
        # MILP must match exact Fraction exhaustive oracle identically
        self.assertAlmostEqual(r["milp_income"], r["exact_oracle"]["income_float"], places=6)
        # LP relaxation must strictly bound MILP from above
        self.assertGreaterEqual(r["lp_income"], r["milp_income"])
        # Floor rounding must be strictly worse than true MILP optimum (proving naive floor repair fails!)
        self.assertGreater(r["milp_income"], r["floor_round"]["income_float"])

    def test_tight_vs_loose_big_m_same_milp_different_lp_relaxation(self):
        tight = milp14.fixed_charge_and_min_piece_case(0.06, 10.0, big_m=None)
        loose = milp14.fixed_charge_and_min_piece_case(0.06, 10.0, big_m=1000.0)
        # Same exact integer optimum!
        self.assertAlmostEqual(tight["milp_income"], loose["milp_income"], places=6)
        self.assertAlmostEqual(tight["milp_income"], tight["exact_oracle"]["net_income_float"], places=6)
        # Loose big-M creates a strictly weaker (higher) LP relaxation bound and larger integrality gap!
        self.assertGreater(loose["lp_relax_income"], tight["lp_relax_income"])
        self.assertGreater(loose["integrality_gap_gbp"], tight["integrality_gap_gbp"])

    def test_high_fixed_fee_consolidates_trades(self):
        base = milp14.fixed_charge_and_min_piece_case(0.06, 10.0, big_m=None)
        high = milp14.fixed_charge_and_min_piece_case(0.25, 10.0, big_m=None)
        self.assertAlmostEqual(high["milp_income"], high["exact_oracle"]["net_income_float"], places=6)
        self.assertLessEqual(high["exact_oracle"]["trades_active"], base["exact_oracle"]["trades_active"])

    def test_rebalancing_turnover_respects_duration_cap(self):
        r180 = milp14.rebalancing_turnover_case(new_dur_cap=180)
        self.assertLessEqual(r180["duration"], 180)
        self.assertGreaterEqual(r180["cash_m"], 30)
        self.assertEqual(r180["cash_m"] + r180["old_bond_m"] + r180["new_bond_m"], 100)
        r160 = milp14.rebalancing_turnover_case(new_dur_cap=160)
        self.assertLessEqual(r160["duration"], 160)
        self.assertLessEqual(r160["net_income_float"], r180["net_income_float"])

    def test_kestrel_blind_transfer_matches_exact_oracle(self):
        for cap in (180, 150):
            k = milp14.kestrel_blind_transfer_case(cap)
            self.assertAlmostEqual(k["milp_income"], k["exact_oracle"]["net_income_float"], places=6)
            self.assertGreaterEqual(k["lp_relax_income"], k["milp_income"])


if __name__ == "__main__":
    unittest.main()
