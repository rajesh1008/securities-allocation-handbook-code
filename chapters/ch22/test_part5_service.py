"""Unit tests for Part 5 (Chapters 21-25) Governance, Agent, Approval, Validator & Reporting."""
import unittest
import part5_service as p5


class TestPart5Service(unittest.TestCase):
    def test_ch21_stale_hash_and_unknown_status_rejected(self):
        m = {"budget": "100", "min_cash": "30", "dur_cap": "200", "cash_rate": "0.02", "bond_rate": "0.05", "bond_dur": "4"}
        h = p5.manifest_hash(m)
        ok = p5.run_allocation_service(m, h)
        self.assertEqual(ok["disposition"], "DRAFT_TARGET_ONLY")
        self.assertEqual(ok["annual_income_m"], "7/2")
        self.assertFalse(ok["authorised"])
        self.assertEqual(p5.run_allocation_service(m, "stale")["disposition"], "HOLD_STALE_INPUT_HASH")
        self.assertEqual(p5.run_allocation_service(m, h, simulated_status=99)["disposition"], "HOLD_NON_OPTIMAL_OR_UNKNOWN_STATUS")

    def test_ch22_retrieval_filters_superseded_foreign_and_injection(self):
        docs = p5.retrieve_policy_docs("ALDER_UK", ["concentration", "cap"])
        ids = [d["doc_id"] for d in docs]
        self.assertIn("POL-UK-2026-V3", ids)
        self.assertNotIn("POL-UK-2024-V2", ids)
        self.assertNotIn("POL-EU-2026-V3", ids)
        self.assertNotIn("NOTE-INJECT-99", ids)
        self.assertEqual(p5.parse_typed_agent_proposal("Raise covered to 70%")["status"], "REJECTED_POLICY_OVERRIDE")
        self.assertEqual(p5.parse_typed_agent_proposal("Increase yield without losing liquidity")["status"], "NEEDS_CLARIFICATION")
        sem = p5.semantic_checker({"entity": "ALDER_UK", "business_date": "2026-12-13", "covered_proposed_m": 45, "evidence_refs": ["POL-UK-2026-V3"]}, "ALDER_UK", "2026-12-14")
        self.assertFalse(sem["valid"])
        self.assertIn("HARD_CAP_BREACH_40M", sem["errors"])
        self.assertIn("STALE_OR_WRONG_DATE", sem["errors"])

    def test_ch23_maker_checker_idempotency_and_compensation(self):
        wf = p5.ApprovalWorkflow(50)
        r1 = wf.create_reservation("REQ-1", 30, "alice")
        self.assertTrue(r1["ok"])
        self.assertEqual(wf.free_qty_m, 20)
        # Idempotent replay does NOT double-deduct!
        rep = wf.create_reservation("REQ-1", 30, "alice")
        self.assertTrue(rep["idempotent_replay"])
        self.assertEqual(wf.free_qty_m, 20)
        # Self-approval blocked!
        self.assertFalse(wf.approve("REQ-1", "alice")["ok"])
        self.assertTrue(wf.approve("REQ-1", "bob")["ok"])
        # Custody failure triggers compensation restoring free_qty_m to 50!
        fail = wf.settle("REQ-1", custody_ok=False)
        self.assertFalse(fail["ok"])
        self.assertEqual(wf.free_qty_m, 50)

    def test_ch24_invariants_and_ch25_pack(self):
        inv = p5.validator_invariants()
        self.assertTrue(inv["invariants_passed"])
        pack = p5.committee_opportunity_cost_pack()
        self.assertEqual(pack["forgone_income_due_to_60m_floor_gbp"], 300_000)
        self.assertEqual(pack["forgone_yield_bps"], 30)


if __name__ == "__main__":
    unittest.main()
