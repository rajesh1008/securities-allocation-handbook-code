"""Independent verification replay script for Chapter 13 (milp14, naive rounding, Big-M, Kestrel)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lab"))
import milp14

r = milp14.report()
assert r["naive_rounding"]["naive_round"]["feasible"] is False
assert r["naive_rounding"]["exact_oracle"]["income"] == "341/100"
assert r["naive_rounding"]["floor_suboptimality_gbp"] == 90000.0
assert r["fixed_charge_tight_m"]["milp_income"] == 3.55
assert r["fixed_charge_loose_m"]["milp_income"] == 3.55
assert r["fixed_charge_loose_m"]["integrality_gap_gbp"] > r["fixed_charge_tight_m"]["integrality_gap_gbp"]
assert r["fixed_charge_high_fee"]["exact_oracle"]["trades_active"] == 1
assert r["fixed_charge_high_fee"]["milp_income"] == 3.25
assert r["rebalance_dur180"]["net_income"] == "731/200"
assert r["kestrel_180"]["exact_oracle"]["net_income"] == "317/100"
assert r["kestrel_150"]["exact_oracle"]["net_income"] == "59/20"

print(json.dumps({
    "naive_round_dur": r["naive_rounding"]["naive_round"]["duration"],
    "milp_opt": [r["naive_rounding"]["exact_oracle"]["n_A"], r["naive_rounding"]["exact_oracle"]["n_B"], r["naive_rounding"]["milp_income"]],
    "tight_vs_loose_gap": [r["fixed_charge_tight_m"]["integrality_gap_gbp"], r["fixed_charge_loose_m"]["integrality_gap_gbp"]],
    "kestrel_180_150": [r["kestrel_180"]["milp_income"], r["kestrel_150"]["milp_income"]],
}, indent=2))
