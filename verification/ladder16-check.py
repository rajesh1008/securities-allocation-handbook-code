"""Independent verification replay script for Chapter 15 (ladder16, concealed gap, MILP, Tyne Mutual)."""
from fractions import Fraction as F
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lab"))
import ladder16

r = ladder16.report()
ev = json.loads((ROOT / "evidence" / "ladder16.json").read_text())

# 1. Exact match against stored evidence snapshot
assert r == ev, "Live ladder16.report() diverged from evidence/ladder16.json"

# 2. Independent exact Fraction verification of concealed peak gap
g = r["concealed_gap"]
exog_flows = [F(5), F(-10), F(-40), F(45), F(5)]
bal = F(30)
floor = F(20)
expected_cum = []
for f in exog_flows:
    bal += f
    expected_cum.append(bal)
assert expected_cum == [F(35), F(25), F(-15), F(30), F(35)]
assert g["day5_passes_floor"] is True
assert g["day5_closing_cash_m"] == "35"
assert g["peak_gap_day"] == 3
assert g["peak_gap_closing_cash_m"] == "-15"
assert g["peak_floor_shortfall_m"] == "35"

# 3. Independent exact Fraction verification of Day-3 MILP bridges
# Jump case (T+2, Day-3 haircut 20% -> £4.00m/lot; Bond C 99% -> £4.95m/lot, £50k loss/lot)
jump = r["milp_t2_jump"]
assert jump["status"] == 0
assert jump["repo_lots_by_day"] == [0, 0, 7, 0, 0]
assert jump["sell_C_lots_by_day"] == [2, 0, 0]
assert jump["overdraft_by_day"] == [0.0, 0.0, 0.0, 0.0, 0.0]
jump_cost = F(7, 1000) + F(10, 1000) + 2 * F(50, 1000)
assert jump_cost == F(117, 1000)
assert abs(jump["total_bridge_cost_m"] - float(jump_cost)) < 1e-9
assert F(-15) + 7 * F(4) + 2 * F(99, 20) == F(229, 10)  # £22.90m Day-3 closing

# No-jump case (T+2, Day-3 haircut 4% -> £4.80m/lot)
no_jump = r["milp_t2_no_jump"]
assert no_jump["status"] == 0
assert no_jump["repo_lots_by_day"] == [0, 0, 7, 0, 0]
assert no_jump["sell_C_lots_by_day"] == [1, 0, 0]
no_jump_cost = F(7, 1000) + F(10, 1000) + 1 * F(50, 1000)
assert no_jump_cost == F(67, 1000)
assert abs(no_jump["total_bridge_cost_m"] - float(no_jump_cost)) < 1e-9
assert F(-15) + 7 * F(24, 5) + 1 * F(99, 20) == F(471, 20)  # £23.55m Day-3 closing
assert jump_cost - no_jump_cost == F(50, 1000)  # Exact £50,000 haircut-jump cost

# T+1 lag with haircut jump
t1_jump = r["milp_t1_jump"]
assert t1_jump["status"] == 0
assert t1_jump["repo_lots_by_day"] == [0, 0, 7, 0, 0]
assert sum(t1_jump["sell_C_lots_by_day"]) == 2
assert abs(t1_jump["total_bridge_cost_m"] - float(jump_cost)) < 1e-9

# 4. Independent exhaustive Fraction verification of Tyne Mutual blind transfer
tyne = r["tyne_blind"]
best = None
for s1 in range(5):
    for r2 in range(3):
        cash_d2 = F(49, 10) * s1 + F(9, 2) * r2
        od2 = max(F(0), F(15) - cash_d2)
        cost = F(1, 10) * s1 + (F(2, 1000) * r2 + (F(8, 1000) if r2 > 0 else F(0))) + F(6, 100) * od2
        if best is None or cost < best[0]:
            best = (cost, s1, r2, od2, cash_d2 + od2)

assert best == (F(89, 500), 1, 2, F(11, 10), F(15))
assert tyne["sell_day1_lots"] == 1
assert tyne["repo_day2_lots"] == 2
assert tyne["overdraft_day2_m"] == "11/10"
assert tyne["day2_closing_cash_m"] == "15"
assert tyne["total_bridge_cost_m"] == "89/500"
assert tyne["total_bridge_cost_gbp"] == 178000.0

# Confirm selling 2 lots + 2 repo costs £212,000 (£34,000 worse than £178,000!)
cost_2_lots = 2 * F(1, 10) + 2 * F(2, 1000) + F(8, 1000)
assert cost_2_lots == F(212, 1000)
assert cost_2_lots - best[0] == F(34, 1000)

# 5. Independent verification of Section 15.6 break-even term repo & Section 15.8 myopic penalty
term_be_per_lot_day = F(57000, 21)  # £2,714.2857/lot/day
assert term_be_per_lot_day == F(19000, 7)
term_cost_1500 = F(10000) + 21 * F(1500) + F(50000)
assert term_cost_1500 == F(91500)
myopic_cost = F(17000) + F(7) * F(50000)
assert myopic_cost == F(367000)
assert myopic_cost - F(117000) == F(250000)

print(json.dumps({
    "evidence_exact_match": True,
    "day3_shortfall_m": 35,
    "milp_t2_jump_cost_gbp": 117000,
    "milp_t2_no_jump_cost_gbp": 67000,
    "haircut_jump_drag_gbp": 50000,
    "myopic_penalty_gbp": 250000,
    "tyne_opt_cost_gbp": 178000,
    "tyne_savings_vs_2lots_gbp": 34000,
}, indent=2))
