"""Independent verification replay script for Chapter 19 (sens20: sensitivity, degeneracy, discrete cliffs)."""
from fractions import Fraction
import json
import sys
from pathlib import Path

from scipy.optimize import linprog

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lab"))
import part4_labs  # noqa: E402


def exact_oracle_row(floor: int) -> dict:
    """Zero-dependency exact Fraction oracle for the base 100-unit Alder liquidity sweep."""
    budget = Fraction(100)
    dur_cap = Fraction(200)
    r_cash = Fraction(2, 100)
    r_bond = Fraction(5, 100)
    floor_f = Fraction(floor)

    lp_bond = min(dur_cap / 4, budget - floor_f)
    lp_cash = budget - lp_bond
    lp_income = r_cash * lp_cash + r_bond * lp_bond

    n_b = min(5, (100 - floor) // 10)
    disc_bond = Fraction(10 * n_b)
    disc_cash = budget - disc_bond
    disc_income = r_cash * disc_cash + r_bond * disc_bond
    jump = lp_income - disc_income

    return {
        "cash_floor": floor,
        "lp_bond": lp_bond,
        "lp_income": lp_income,
        "disc10_bond": disc_bond,
        "disc10_income": disc_income,
        "integrality_jump_vs_lp": jump,
    }


def main() -> None:
    res = part4_labs.sensitivity_lp_vs_milp()
    rows = res["liquidity_price_sweep"]
    expected_floors = [30, 40, 49, 50, 51, 55, 60, 61, 70]
    assert [r["cash_floor"] for r in rows] == expected_floors, "Unexpected cash-floor grid"

    # Cross-check against frozen evidence JSON
    evidence_path = ROOT / "evidence" / "part4_labs.json"
    frozen = json.loads(evidence_path.read_text(encoding="utf-8"))["ch19_sensitivity"]["liquidity_price_sweep"]
    assert rows == frozen, "Live part4_labs output diverges from frozen evidence/part4_labs.json"

    by_floor = {r["cash_floor"]: r for r in rows}

    # Exact Fraction oracle verification on every single point
    for floor in expected_floors:
        row = by_floor[floor]
        oracle = exact_oracle_row(floor)
        assert abs(row["lp_bond"] - float(oracle["lp_bond"])) < 1e-9
        assert abs(row["lp_income"] - float(oracle["lp_income"])) < 1e-9
        assert row["disc10_bond"] == int(oracle["disc10_bond"])
        assert abs(row["disc10_income"] - float(oracle["disc10_income"])) < 1e-9
        assert abs(row["integrality_jump_vs_lp"] - float(oracle["integrality_jump_vs_lp"])) < 1e-9

    # Slack region: zero shadow price and zero integrality gap
    for floor in (30, 40, 49):
        assert abs(by_floor[floor]["lp_floor_shadow"]) < 1e-9, f"Expected 0 shadow at L={floor}"
        assert by_floor[floor]["lp_income"] == 3.5
        assert by_floor[floor]["disc10_income"] == 3.5
        assert by_floor[floor]["integrality_jump_vs_lp"] == 0.0

    # Active region (and default HiGHS corner at L=50): -0.03 LP shadow price
    for floor in (50, 51, 55, 60, 61, 70):
        assert abs(by_floor[floor]["lp_floor_shadow"] - (-0.03)) < 1e-9, f"Expected -0.03 shadow at L={floor}"

    # Verify one-sided finite differences around the degenerate kink L = 50
    left_lp_slope = Fraction(str(by_floor[50]["lp_income"])) - Fraction(str(by_floor[49]["lp_income"]))
    right_lp_slope = Fraction(str(by_floor[51]["lp_income"])) - Fraction(str(by_floor[50]["lp_income"]))
    assert left_lp_slope == Fraction(0), f"Left slope at L=50 must be 0, got {left_lp_slope}"
    assert right_lp_slope == Fraction(-3, 100), f"Right slope at L=50 must be -0.03, got {right_lp_slope}"

    # Verify solver tie-breaking sensitivity at L = 50 (presolve True vs False under highs-ds)
    r_pre_on = linprog(
        c=[-0.02, -0.05],
        A_eq=[[1.0, 1.0]], b_eq=[100.0],
        A_ub=[[-1.0, 0.0], [0.0, 4.0]], b_ub=[-50.0, 200.0],
        bounds=[(0, 100), (0, 100)], method="highs-ds", options={"presolve": True},
    )
    r_pre_off = linprog(
        c=[-0.02, -0.05],
        A_eq=[[1.0, 1.0]], b_eq=[100.0],
        A_ub=[[-1.0, 0.0], [0.0, 4.0]], b_ub=[-50.0, 200.0],
        bounds=[(0, 100), (0, 100)], method="highs-ds", options={"presolve": False},
    )
    assert abs(float(r_pre_on.ineqlin.marginals[0]) - (-0.03)) < 1e-9
    assert abs(float(r_pre_off.ineqlin.marginals[0]) - 0.0) < 1e-9
    assert abs(float(r_pre_off.ineqlin.marginals[1]) - (-0.0075)) < 1e-9

    # Exact discrete £10m-lot cliffs at 50 -> 51 and 60 -> 61
    cliff_50_51 = Fraction(str(by_floor[50]["disc10_income"])) - Fraction(str(by_floor[51]["disc10_income"]))
    cliff_60_61 = Fraction(str(by_floor[60]["disc10_income"])) - Fraction(str(by_floor[61]["disc10_income"]))
    assert cliff_50_51 == Fraction(3, 10), f"Expected £0.30m cliff at 50->51, got {cliff_50_51}"
    assert cliff_60_61 == Fraction(3, 10), f"Expected £0.30m cliff at 60->61, got {cliff_60_61}"
    assert by_floor[51]["integrality_jump_vs_lp"] == 0.27
    assert by_floor[61]["integrality_jump_vs_lp"] == 0.27
    assert by_floor[55]["integrality_jump_vs_lp"] == 0.15
    assert by_floor[60]["integrality_jump_vs_lp"] == 0.0
    assert by_floor[70]["integrality_jump_vs_lp"] == 0.0

    # Summary JSON + PASS marker
    summary = {
        "verified_points": len(rows),
        "slack_floors_zero_shadow": [30, 40, 49],
        "active_floors_minus_003_shadow": [50, 51, 55, 60, 61, 70],
        "kink_L50_left_slope_m": float(left_lp_slope),
        "kink_L50_right_slope_m": float(right_lp_slope),
        "kink_L50_presolve_true_shadow": round(float(r_pre_on.ineqlin.marginals[0]), 4),
        "kink_L50_presolve_false_shadow": round(float(r_pre_off.ineqlin.marginals[0]), 4),
        "cliff_50_to_51_total_m": float(cliff_50_51),
        "cliff_50_to_51_integrality_jump_m": by_floor[51]["integrality_jump_vs_lp"],
        "cliff_60_to_61_total_m": float(cliff_60_61),
        "cliff_60_to_61_integrality_jump_m": by_floor[61]["integrality_jump_vs_lp"],
        "forgone_income_at_60_vs_50_m": round(by_floor[50]["lp_income"] - by_floor[60]["lp_income"], 4),
    }
    print(json.dumps(summary, indent=2))
    print("PASS: sens20-check")


if __name__ == "__main__":
    main()
