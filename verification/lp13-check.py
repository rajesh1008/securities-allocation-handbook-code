"""Independent verification replay script for Chapter 12 (lp13, Fenwick, Cross-Border, Cairn)."""
from fractions import Fraction as F
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lab"))
import lp13

r = lp13.report()
assert r["m1_exact"]["income"] == "7/2"
assert r["m1_highs"]["x"] == [50.0, 50.0]
assert r["m1_raw_50_50"]["feasible"] is True
assert r["m1_raw_49_51"]["feasible"] is False
assert r["m1_swapped_dur"]["x"] == [30.0, 70.0]
assert r["m1_flipped_coeff_infeasible"]["status"] == 2
assert r["m1_unbounded"]["status"] == 3
assert r["service_3pct"]["x"] == [70.0, 30.0]
assert r["service_3pct"]["income_shadow_prices"] == [0.0, 0.0, 0.01, 0.01]
assert r["fenwick_66"]["exact_lp_income"] == "1773/1000"
assert r["fenwick_66"]["discrete_income"] == "1719/1000"
assert r["cross_border_local"]["income"] == 5.63
assert r["cross_border_pooled"]["income"] == 6.0
assert r["cairn_base"]["x"] == [30.0, 80.0, 10.0]
assert r["cairn_base"]["income"] == 4.16
assert r["cairn_tight_dur"]["x"] == [48.0, 72.0, 0.0]
assert r["cairn_tight_dur"]["income"] == 3.792

summary = {
    "m1_income": r["m1_highs"]["income"],
    "service_3pct": r["service_3pct"]["x"],
    "fenwick_66_gap": r["fenwick_66"]["integrality_gap"],
    "fenwick_72_gap": r["fenwick_72"]["integrality_gap"],
    "cross_border_ringfence_cost": round(r["cross_border_pooled"]["income"] - r["cross_border_local"]["income"], 4),
    "cairn_base": [r["cairn_base"]["x"], r["cairn_base"]["income"]],
    "cairn_tight_dur": [r["cairn_tight_dur"]["x"], r["cairn_tight_dur"]["income"]],
}
print(json.dumps(summary, indent=2))
