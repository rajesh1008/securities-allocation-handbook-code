"""Independent verification replay script for Chapter 21 (governed allocation service,
canonical SHA-256 manifest hashing, fail-closed dispositions, and post-solve exact checks)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lab"))
import part5_service as svc

EXPECTED_INPUT_HASH = "4324a236ef521c1eb9a5741d6d396fe32036b9c5ef4773d395958bbe72f7d655"
EXPECTED_CANDIDATE_ID = "94065b2c6b945ac1"
EXPECTED_ANNUAL_INCOME = "7/2"

# 1. Load golden evidence fixture for cross-check
evidence_path = ROOT / "evidence" / "part5_service.json"
evidence = json.loads(evidence_path.read_text(encoding="utf-8"))

# 2. Construct base manifest and verify canonical key-order invariance
base_manifest = {
    "budget": "100",
    "min_cash": "30",
    "dur_cap": "200",
    "cash_rate": "0.02",
    "bond_rate": "0.05",
    "bond_dur": "4",
}
reordered_manifest = {k: base_manifest[k] for k in reversed(list(base_manifest.keys()))}
actual_hash = svc.manifest_hash(base_manifest)
assert actual_hash == EXPECTED_INPUT_HASH, f"Hash mismatch: {actual_hash}"
assert svc.manifest_hash(reordered_manifest) == EXPECTED_INPUT_HASH, "Canonical key-order invariance failed"

# 3. Verify ch21_ok (normal DRAFT_TARGET_ONLY path)
ch21_ok = svc.run_allocation_service(base_manifest, actual_hash)
assert ch21_ok == evidence["ch21_ok"], f"ch21_ok drift: {ch21_ok} != {evidence['ch21_ok']}"
assert ch21_ok["disposition"] == "DRAFT_TARGET_ONLY"
assert ch21_ok["solver_status"] == 0
assert ch21_ok["input_hash"] == EXPECTED_INPUT_HASH
assert ch21_ok["holdings_m"] == ["50", "50"]
assert ch21_ok["annual_income_m"] == EXPECTED_ANNUAL_INCOME
assert ch21_ok["authorised"] is False
assert ch21_ok["candidate_id"] == EXPECTED_CANDIDATE_ID

# 4. Verify ch21_stale (HOLD_STALE_INPUT_HASH fail-closed guard)
ch21_stale = svc.run_allocation_service(base_manifest, "bad_hash")
assert ch21_stale == evidence["ch21_stale"], f"ch21_stale drift: {ch21_stale} != {evidence['ch21_stale']}"
assert ch21_stale["disposition"] == "HOLD_STALE_INPUT_HASH"
assert ch21_stale["expected_hash"] == "bad_hash"
assert ch21_stale["actual_hash"] == EXPECTED_INPUT_HASH
assert ch21_stale["authorised"] is False

# 5. Verify ch21_unknown_status (HOLD_NON_OPTIMAL_OR_UNKNOWN_STATUS allow-list guard)
ch21_unknown = svc.run_allocation_service(base_manifest, actual_hash, simulated_status=99)
assert ch21_unknown == evidence["ch21_unknown_status"], f"ch21_unknown drift: {ch21_unknown}"
assert ch21_unknown["disposition"] == "HOLD_NON_OPTIMAL_OR_UNKNOWN_STATUS"
assert ch21_unknown["solver_status"] == 99
assert ch21_unknown["input_hash"] == EXPECTED_INPUT_HASH
assert ch21_unknown["authorised"] is False

# 6. Verify HOLD_POST_SOLVE_CHECK_FAILED on integer-rounding duration breach (dur_cap = 199 -> raw 49.75 -> rounded 50 -> dur 200 > 199)
rounding_manifest = dict(base_manifest, dur_cap="199")
rounding_hash = svc.manifest_hash(rounding_manifest)
ch21_post_check = svc.run_allocation_service(rounding_manifest, rounding_hash)
assert ch21_post_check["disposition"] == "HOLD_POST_SOLVE_CHECK_FAILED"
assert ch21_post_check["input_hash"] == rounding_hash
assert ch21_post_check["authorised"] is False

print(json.dumps({
    "input_hash": actual_hash,
    "candidate_id": ch21_ok["candidate_id"],
    "holdings_m": ch21_ok["holdings_m"],
    "annual_income_m": ch21_ok["annual_income_m"],
    "dispositions": {
        "ch21_ok": ch21_ok["disposition"],
        "ch21_stale": ch21_stale["disposition"],
        "ch21_unknown_status": ch21_unknown["disposition"],
        "ch21_post_solve_check_failed": ch21_post_check["disposition"],
    },
    "all_authorised_false": all(
        r["authorised"] is False for r in (ch21_ok, ch21_stale, ch21_unknown, ch21_post_check)
    ),
}, indent=2))
print("PASS: service21-check")
