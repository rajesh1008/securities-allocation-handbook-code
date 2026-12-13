"""Independent verification replay script for Chapter 14 (coll15, double pledge, stale lock, CTD, Solway)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lab"))
import coll15

r = coll15.report()
assert r["claim_bu1_ok"]["accepted"] is True
assert r["claim_bu2_double_rejected"]["accepted"] is False
assert r["claim_stale_blocked"]["accepted"] is False
assert r["atomic_substitution"]["substituted"] is True
assert r["atomic_substitution"]["released_lot"]["free_m"] == 20
assert r["ctd_strict_stale_locked"]["opp_cost_m_yr"] == 2.0786
assert r["ctd_after_stale_release"]["opp_cost_m_yr"] == 1.967
assert round(r["ctd_strict_stale_locked"]["opp_cost_m_yr"] - r["ctd_after_stale_release"]["opp_cost_m_yr"], 6) == 0.1116
assert r["solway_blind"]["opp_cost_m_yr"] == "77/50"

print(json.dumps({
    "double_pledge_blocked": not r["claim_bu2_double_rejected"]["accepted"],
    "stale_blocked": not r["claim_stale_blocked"]["accepted"],
    "stale_release_savings_gbp": round((r["ctd_strict_stale_locked"]["opp_cost_m_yr"] - r["ctd_after_stale_release"]["opp_cost_m_yr"]) * 1e6, 2),
    "solway_opp_cost": r["solway_blind"]["opp_cost_m_yr"],
}, indent=2))
