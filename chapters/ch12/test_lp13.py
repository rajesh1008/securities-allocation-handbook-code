"""Unit and property tests for Chapter 12 Linear Programming lab (lp13)."""
from fractions import Fraction as F
import unittest
import lp13


class TestLP13(unittest.TestCase):
    def test_m1_highs_matches_exact_and_raw(self):
        r = lp13.solve_m1_highs()
        self.assertEqual(r["status"], 0)
        self.assertTrue(r["success"])
        self.assertEqual(r["x"], [50.0, 50.0])
        self.assertAlmostEqual(r["fun"], -3.5)
        self.assertAlmostEqual(r["income"], 3.5)
        self.assertEqual(r["ineq_slack"], [20.0, 0.0])
        self.assertAlmostEqual(r["ineq_marginals"][0], 0.0)
        self.assertAlmostEqual(r["ineq_marginals"][1], -0.0075)
        self.assertAlmostEqual(r["eq_marginals"][0], -0.02)
        raw = lp13.verify_m1_raw(50, 50)
        self.assertTrue(raw["feasible"])
        self.assertEqual(raw["annual_income"], "7/2")
        self.assertEqual(raw["cash_slack"], "20")
        self.assertEqual(raw["duration_slack"], "0")

    def test_m1_rejects_51_bond_neighbour(self):
        raw = lp13.verify_m1_raw(49, 51)
        self.assertFalse(raw["feasible"])
        self.assertEqual(raw["duration_used"], "204")
        self.assertEqual(raw["duration_slack"], "-4")
        self.assertEqual(raw["annual_income"], "353/100")

    def test_m1_negative_rates_sign_discipline(self):
        r = lp13.solve_m1_highs(cash_rate=-0.02, bond_rate=-0.01)
        self.assertEqual(r["status"], 0)
        self.assertEqual(r["x"], [50.0, 50.0])
        self.assertAlmostEqual(r["fun"], 1.5)
        self.assertAlmostEqual(r["income"], -1.5)

    def test_m1_planted_defects_caught_by_raw_checker(self):
        swapped = lp13.solve_m1_highs(swap_dur=True)
        self.assertEqual(swapped["x"], [30.0, 70.0])
        self.assertAlmostEqual(swapped["income"], 4.1)
        raw_swapped = lp13.verify_m1_raw(*swapped["x"])
        self.assertFalse(raw_swapped["feasible"])
        self.assertEqual(raw_swapped["duration_used"], "280")

        # Missing sign hidden at cap 200, exposed at cap 320
        hidden = lp13.solve_m1_highs(flip_cash_rhs=True, dur_limit=200.0)
        self.assertEqual(hidden["x"], [50.0, 50.0])
        exposed = lp13.solve_m1_highs(flip_cash_rhs=True, dur_limit=320.0)
        self.assertEqual(exposed["x"], [20.0, 80.0])
        raw_exp = lp13.verify_m1_raw(*exposed["x"], cap=F(320, 100))
        self.assertFalse(raw_exp["feasible"])

        # Flipped coefficient => infeasible (status 2)
        inf = lp13.solve_m1_highs(flip_cash_coeff=True)
        self.assertEqual(inf["status"], 2)
        self.assertFalse(inf["success"])

        # Unbounded => status 3
        unb = lp13.solve_m1_highs(unbounded=True)
        self.assertEqual(unb["status"], 3)
        self.assertFalse(unb["success"])

        # One-sided scaling corrupts feasible bond limit to 0.05
        scaled = lp13.solve_m1_highs(scale_dur_lhs=1000.0)
        self.assertAlmostEqual(scaled["x"][1], 0.05)

    def test_service_3pct_primal_and_dual_verified_by_perturbation(self):
        base = lp13.solve_service_highs(bond_rate=0.03)
        self.assertEqual(base["x"], [70.0, 30.0])
        self.assertAlmostEqual(base["income"], 2.3)
        self.assertEqual(base["slacks"], [40.0, 20.0, 0.0, 0.0])
        self.assertEqual(base["income_shadow_prices"], [0.0, 0.0, 0.01, 0.01])

        # Verify shadow prices by +1 unit interior perturbation
        plus_bud = lp13.solve_service_highs(bond_rate=0.03, budget=101.0)
        plus_cap = lp13.solve_service_highs(bond_rate=0.03, service_cap=131.0)
        self.assertAlmostEqual(plus_bud["income"] - base["income"], 0.01)
        self.assertAlmostEqual(plus_cap["income"] - base["income"], 0.01)

        # Verify breakpoint above service_cap=150: marginal drops to 0
        past_bp = lp13.solve_service_highs(bond_rate=0.03, service_cap=155.0)
        self.assertEqual(past_bp["x"], [50.0, 50.0])
        self.assertAlmostEqual(past_bp["income"], 2.5)
        self.assertAlmostEqual(past_bp["income_shadow_prices"][3], 0.0)

    def test_service_4pct_tied_edge_and_5pct_triple_degeneracy(self):
        r4 = lp13.solve_service_highs(bond_rate=0.04)
        self.assertAlmostEqual(r4["income"], 2.6)
        self.assertAlmostEqual(r4["income_shadow_prices"][3], 0.02)
        self.assertAlmostEqual(r4["income_shadow_prices"][2], 0.0)

        r5 = lp13.solve_service_highs(bond_rate=0.05)
        self.assertEqual(r5["x"], [30.0, 50.0])
        self.assertAlmostEqual(r5["income"], 3.1)
        # Triple crossing: min_cash (idx 0), max_bond (idx 1), service (idx 3) all have zero slack
        self.assertEqual(r5["slacks"][0], 0.0)
        self.assertEqual(r5["slacks"][1], 0.0)
        self.assertEqual(r5["slacks"][3], 0.0)
        self.assertAlmostEqual(r5["slacks"][2], 20.0)

    def test_fenwick_lp_relaxation_bounds_discrete(self):
        f66 = lp13.solve_fenwick_lp(66.0)
        self.assertEqual(f66["lp_x"], [18.5, 29.0])
        self.assertAlmostEqual(f66["lp_income"], 1.773)
        self.assertAlmostEqual(f66["lp_shadow_income"][1], 0.027)
        self.assertAlmostEqual(f66["lp_shadow_income"][4], 0.015)
        # Discrete optimum with £3m note parcels <= LP bound
        self.assertLessEqual(F(f66["discrete_income"]), F(f66["exact_lp_income"]))
        self.assertEqual(f66["discrete_x"], ["39/2", "27"])
        self.assertEqual(f66["integrality_gap"], "27/500")
        # Capacity 72 crosses the breakpoint at 67: budget binds, service has slack 5
        f72 = lp13.solve_fenwick_lp(72.0)
        self.assertEqual(f72["lp_x"], [19.0, 29.0])
        self.assertAlmostEqual(f72["lp_income"], 1.788)
        self.assertAlmostEqual(f72["lp_shadow_income"][1], 0.012)
        self.assertAlmostEqual(f72["lp_shadow_income"][2], 0.03)
        self.assertAlmostEqual(f72["lp_shadow_income"][4], 0.0)
        self.assertEqual(f72["discrete_x"], ["21", "27"])
        self.assertEqual(f72["integrality_gap"], "3/125")

    def test_cross_border_pooled_violates_local_conservation(self):
        loc = lp13.solve_cross_border_lp(pooled=False)
        pool = lp13.solve_cross_border_lp(pooled=True)
        # Local optimal puts all 50 in Alder bond (earning 5% vs Sound 4.1%) + 30 in Sound bond (issuer cap 80)
        self.assertEqual(loc["x"], [50.0, 50.0, 50.0, 30.0])
        self.assertAlmostEqual(loc["income"], 5.63)
        # Pooled violates Alder budget by putting 80 in Alder bond!
        self.assertGreater(pool["income"], loc["income"])
        self.assertEqual(pool["x"], [100.0, 80.0, 0.0, 0.0])
        self.assertAlmostEqual(pool["income"], 6.0)
        # Alder's local holdings in pooled sum to 180 != 100!
        self.assertNotAlmostEqual(pool["x"][0] + pool["x"][1], 100.0)

    def test_cairn_blind_transfer_case(self):
        c_base = lp13.solve_cairn_transfer(2.0, 30.0)
        # Sovereign has higher return per duration unit: (3.8-2.2)/2.5 = 0.64%/yr vs Covered (4.6-2.2)/4.0 = 0.60%/yr!
        # Let's verify HiGHS allocates 30 cash, 90 sovereign, 0 covered? Wait: 90*2.5 = 225 <= 240, so remaining 15 dur-yrs upgrades 10 sovereign to covered!
        # 10 covered + 80 sovereign => dur = 40 + 200 = 240! Income = 30*0.022 + 80*0.038 + 10*0.046 = 0.66 + 3.04 + 0.46 = 4.16!
        self.assertEqual(c_base["x"], [30.0, 80.0, 10.0])
        self.assertAlmostEqual(c_base["income"], 4.16)
        c_tight = lp13.solve_cairn_transfer(1.5, 30.0)
        # Dur cap = 180 => 72 sovereign, 48 cash, 0 covered! Income = 48*0.022 + 72*0.038 = 1.056 + 2.736 = 3.792!
        self.assertEqual(c_tight["x"], [48.0, 72.0, 0.0])
        self.assertAlmostEqual(c_tight["income"], 3.792)


if __name__ == "__main__":
    unittest.main()
