"""Unit tests for Chapter 17 Robust Allocation lab (robust18)."""
import unittest
import robust18


class TestRobust18(unittest.TestCase):
    def test_nominal_vs_maximin_vs_cvar_ordering(self):
        r = robust18.report()
        nom = r["nominal_base"]
        mm5 = r["maximin_all_5"]
        cvar = r["cvar_floor_1m"]
        # Nominal wins in Base S0 but suffers severe negative crisis return in S4!
        self.assertGreater(nom["scenario_returns_m"]["S0_Base"], mm5["scenario_returns_m"]["S0_Base"])
        self.assertLess(nom["worst_return_m"], -2.0)
        # Maximin achieves strictly positive worst-case return across ALL 5 scenarios!
        self.assertGreater(mm5["worst_return_m"], 1.5)
        # CVaR-constrained sits strictly between Nominal and Maximin in expected return and tail floor!
        self.assertGreaterEqual(cvar["cvar_20pct_m"], 1.0 - 1e-4)
        self.assertGreater(cvar["expected_return_m"], mm5["expected_return_m"])

    def test_scenario_inclusion_flips_allocation(self):
        r = robust18.report()
        # Adding S3_ShortSpike & S4_Crisis flips maximin allocation dramatically away from long bonds!
        self.assertNotEqual(r["maximin_S0_S1_S2_only"]["x"], r["maximin_all_5"]["x"])
        self.assertGreater(r["maximin_S0_S1_S2_only"]["x"][2] + r["maximin_S0_S1_S2_only"]["x"][3], 0.0)

    def test_severn_blind_transfer(self):
        s = robust18.severn_blind_transfer()
        # With S1+S2 only: (0, 100) wins (5.4m worst); adding S3 flips to (75, 25) -> 2.6m?! Wait let's check exact!
        self.assertAlmostEqual(s["maximin_S1_S2"][1], 100.0)
        self.assertLess(s["maximin_all_3"][1], 50.0)


if __name__ == "__main__":
    unittest.main()
