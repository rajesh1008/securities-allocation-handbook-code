"""Unit and invariant tests for Chapter 14 Collateral & Encumbrance lab (coll15)."""
import unittest
import coll15


class TestColl15(unittest.TestCase):
    def test_double_pledge_and_stale_reservation_blocked(self):
        db = coll15.seed_ledger()
        # L04 is already pledged (20m of 20m): free must be 0
        self.assertEqual(coll15.lot_availability(db, "L04")["free_m"], 0)
        # Two business units claim L01 (20m free): 15m succeeds, simultaneous 10m fails!
        r1 = coll15.attempt_claim(db, "E03", "L01", "BU1", 15, "RESERVED", "2026-12-14T08:45:00Z")
        r2 = coll15.attempt_claim(db, "E04", "L01", "BU2", 10, "PLEDGED", "2026-12-14T08:46:00Z")
        self.assertTrue(r1["accepted"])
        self.assertFalse(r2["accepted"])
        self.assertIn("INSUFFICIENT_FREE_COLLATERAL", r2["reason"])
        # L02 has stale reservation (15m of 25m): claiming 15m MUST fail until released!
        r3 = coll15.attempt_claim(db, "E05", "L02", "OPS", 15, "PLEDGED", "2026-12-14T08:47:00Z")
        self.assertFalse(r3["accepted"])

    def test_atomic_substitution_preserves_coverage_and_releases_old(self):
        db = coll15.seed_ledger()
        # Attempt substitution with insufficient lot fails atomically without releasing E01!
        bad = coll15.atomic_substitution(db, "E01", "L02", "E99", 20, "2026-12-14T08:50:00Z")
        self.assertFalse(bad["substituted"])
        self.assertEqual(coll15.lot_availability(db, "L04")["pledged_m"], 20)
        # Valid substitution with L03 (30m free) locks L03 and releases L04
        ok = coll15.atomic_substitution(db, "E01", "L03", "E06", 20, "2026-12-14T08:50:00Z")
        self.assertTrue(ok["substituted"])
        self.assertEqual(ok["released_lot"]["free_m"], 20)
        self.assertEqual(ok["pledged_lot"]["pledged_m"], 20)
        self.assertEqual(ok["pledged_lot"]["free_m"], 10)

    def test_ctd_milp_respects_exclusivity_and_stale_lock(self):
        locked = coll15.ctd_collateral_milp(include_pledged_l04=False, stale_resolved=False)
        released = coll15.ctd_collateral_milp(include_pledged_l04=False, stale_resolved=True)
        self.assertEqual(locked["status"], 0)
        self.assertEqual(released["status"], 0)
        self.assertGreaterEqual(locked["cb_post_haircut_m"], 18.0)
        self.assertGreaterEqual(locked["repo_post_haircut_m"], 22.0)
        # Releasing the stale reservation on L02 strictly improves (lowers) collateral opp cost!
        self.assertLess(released["opp_cost_m_yr"], locked["opp_cost_m_yr"])
        # L04 must have 0 assigned in both compliant runs
        self.assertEqual(locked["assignments"]["L04"]["cb_face_m"], 0)
        self.assertEqual(locked["assignments"]["L04"]["repo_face_m"], 0)

    def test_solway_blind_transfer(self):
        s = coll15.solway_blind_transfer()
        self.assertEqual(s["S3_cb_ccp"][0], 0)  # S3 ineligible at CB
        self.assertGreaterEqual(float(eval(s["cb_post_haircut_m"])), 14.0)
        self.assertGreaterEqual(float(eval(s["ccp_post_haircut_m"])), 16.0)


if __name__ == "__main__":
    unittest.main()
