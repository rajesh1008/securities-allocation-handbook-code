"""Independent verification replay script for Chapter 23 (ApprovalWorkflow:
idempotent reservation, maker-checker segregation, unauthorised settlement guard,
failed-trade compensation, double-compensation immunity, and golden evidence parity)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lab"))
import part5_service as svc

# 1. Load golden evidence fixture for cross-check
evidence_path = ROOT / "evidence" / "part5_service.json"
evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
golden = evidence["ch23_workflow"]

# 2. Instantiate ApprovalWorkflow with £50m opening unencumbered inventory
wf = svc.ApprovalWorkflow(50)
assert wf.free_qty_m == 50, f"Expected opening free_qty_m=50, got {wf.free_qty_m}"

# 3. Create initial reservation REQ-1 for £30m by maker_alice -> free_qty_m drops to £20m
r_reserve = wf.create_reservation("REQ-1", 30, "maker_alice")
assert r_reserve["ok"] is True, f"Initial reservation failed: {r_reserve}"
assert r_reserve["record"]["state"] == "RESERVED"
assert r_reserve["record"]["qty_m"] == 30
assert r_reserve["record"]["maker"] == "maker_alice"
assert r_reserve["record"]["checker"] is None
assert wf.free_qty_m == 20, f"Expected free_qty_m=20 after £30m hold, got {wf.free_qty_m}"

# 4. Idempotent lost-acknowledgement replay of REQ-1 must NOT double-deduct free_qty_m
r_replay = wf.create_reservation("REQ-1", 30, "maker_alice")
assert r_replay.get("idempotent_replay") is True, f"Expected idempotent_replay=True, got {r_replay}"
assert r_replay["record"]["state"] == "RESERVED"
assert wf.free_qty_m == 20, f"Idempotent replay mutated free_qty_m to {wf.free_qty_m}"

# 5. Over-allocation request REQ-OVER (£30m > £20m free) must fail closed
r_over = wf.create_reservation("REQ-OVER", 30, "maker_charlie")
assert r_over == {"ok": False, "error": "INSUFFICIENT_FREE_QTY"}, f"Over-allocation not blocked: {r_over}"
assert wf.free_qty_m == 20, f"Failed over-allocation mutated free_qty_m to {wf.free_qty_m}"

# 6. Unauthorised settlement attempt on unapproved (RESERVED) REQ-1 must fail closed
r_unauth_reserved = wf.settle("REQ-1", custody_ok=True)
assert r_unauth_reserved == {"ok": False, "error": "UNAUTHORISED_SETTLEMENT_RESERVED"}, (
    f"Unapproved settlement was not blocked: {r_unauth_reserved}"
)
assert wf.records["REQ-1"]["state"] == "RESERVED"
assert wf.free_qty_m == 20

# 7. Self-approval attempt by maker_alice must fail closed with MAKER_CHECKER_VIOLATION
r_self = wf.approve("REQ-1", "maker_alice")
assert r_self == {"ok": False, "error": "MAKER_CHECKER_VIOLATION"}, f"Self-approval not blocked: {r_self}"
assert r_self == golden["self_approve_blocked"], f"Self-approval mismatch against golden evidence: {r_self}"
assert wf.records["REQ-1"]["state"] == "RESERVED"
assert wf.records["REQ-1"]["checker"] is None

# 8. Independent four-eyes approval by checker_bob advances RESERVED -> APPROVED
r_approve = wf.approve("REQ-1", "checker_bob")
assert r_approve["ok"] is True, f"Independent checker approval failed: {r_approve}"
assert r_approve["record"]["state"] == "APPROVED"
assert r_approve["record"]["checker"] == "checker_bob"
assert wf.free_qty_m == 20

# 9. Duplicate approval attempt on already-APPROVED REQ-1 must fail closed
r_reapprove = wf.approve("REQ-1", "checker_diana")
assert r_reapprove == {"ok": False, "error": "INVALID_STATE_APPROVED"}, f"Duplicate approval not blocked: {r_reapprove}"

# 10. Custody failure triggers deterministic compensation restoring free_qty_m to £50m
r_comp = wf.settle("REQ-1", custody_ok=False)
assert r_comp["ok"] is False
assert r_comp["error"] == "CUSTODY_FAILED_COMPENSATED"
assert r_comp["record"]["state"] == "COMPENSATED"
assert r_comp["record"]["qty_m"] == 30
assert r_comp["record"]["maker"] == "maker_alice"
assert r_comp["record"]["checker"] == "checker_bob"
assert wf.free_qty_m == 50, f"Expected free_qty_m=50 after compensation, got {wf.free_qty_m}"
assert r_comp == golden["compensated"], f"Compensated record mismatch against golden evidence: {r_comp}"
assert wf.free_qty_m == golden["free_restored"]

# 11. Duplicate failure webhook on COMPENSATED REQ-1 must NOT double-credit free_qty_m
r_dup_fail = wf.settle("REQ-1", custody_ok=False)
assert r_dup_fail == {"ok": False, "error": "UNAUTHORISED_SETTLEMENT_COMPENSATED"}, (
    f"Duplicate compensation not blocked: {r_dup_fail}"
)
assert wf.free_qty_m == 50, f"Double compensation hallucinated inventory: {wf.free_qty_m}"

# 12. Clean re-submission REQ-2 after compensation settles DvP cleanly leaving free_qty_m=20
r_res2 = wf.create_reservation("REQ-2", 30, "maker_alice")
assert r_res2["ok"] is True and wf.free_qty_m == 20
r_app2 = wf.approve("REQ-2", "checker_bob")
assert r_app2["ok"] is True and r_app2["record"]["state"] == "APPROVED"
r_set2 = wf.settle("REQ-2", custody_ok=True)
assert r_set2["ok"] is True and r_set2["record"]["state"] == "SETTLED"
assert wf.free_qty_m == 20

summary = {
    "opening_free_qty_m": 50,
    "req1_reserved_free_qty_m": 20,
    "req1_idempotent_replay": r_replay["idempotent_replay"],
    "over_allocation_error": r_over["error"],
    "unauthorised_settlement_error": r_unauth_reserved["error"],
    "self_approval_error": r_self["error"],
    "req1_compensated_error": r_comp["error"],
    "req1_compensated_state": r_comp["record"]["state"],
    "req1_free_restored_m": 50,
    "duplicate_compensation_error": r_dup_fail["error"],
    "req2_settled_state": r_set2["record"]["state"],
    "req2_final_free_qty_m": wf.free_qty_m,
}
print(json.dumps(summary, indent=2))
print("PASS: workflow23-check")
