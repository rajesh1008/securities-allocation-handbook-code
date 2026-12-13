"""Chapter 12 Linear Programming lab: exact Fraction oracle, independent raw-mandate
checker, and SciPy HiGHS solver adapter. All fixtures are synthetic teaching data."""
from fractions import Fraction as F
from itertools import combinations
import json
from pathlib import Path
import numpy as np
from scipy.optimize import linprog

HOME = Path(__file__).parent


def solve_exact_2d(c, rows, eqs=()):
    """Free offline standard-library exact Fraction LP solver for bounded 2D programs.
    Minimises c[0]*x + c[1]*y subject to a*x + b*y <= r for (a,b,r) in rows
    and a*x + b*y == r for (a,b,r) in eqs."""
    lines = [(F(a), F(b), F(r)) for a, b, r in rows] + [(F(a), F(b), F(r)) for a, b, r in eqs]
    ineqs = [(F(a), F(b), F(r)) for a, b, r in rows]
    eq_list = [(F(a), F(b), F(r)) for a, b, r in eqs]
    pts = set()
    for (a1, b1, r1), (a2, b2, r2) in combinations(lines, 2):
        det = a1 * b2 - b1 * a2
        if det == 0:
            continue
        x = (r1 * b2 - b1 * r2) / det
        y = (a1 * r2 - r1 * a2) / det
        if all(a * x + b * y <= r for a, b, r in ineqs) and all(a * x + b * y == r for a, b, r in eq_list):
            pts.add((x, y))
    if not pts:
        return None
    c0, c1 = F(c[0]), F(c[1])
    scored = [(c0 * x + c1 * y, (x, y)) for x, y in sorted(pts)]
    best = min(v for v, _ in scored)
    winners = [p for v, p in scored if v == best]
    return {"fun": best, "income": -best, "winners": winners, "vertices": sorted(pts)}


def verify_m1_raw(cash_m, bond_m, budget=F(100), min_cash=F(30), cap=F(2),
                  cash_rate=F(2, 100), bond_rate=F(5, 100),
                  cash_dur=F(0), bond_dur=F(4), tol=F(0)):
    """Independent raw-mandate primal verifier for M1. Does not read A_ub or b_ub."""
    x, y = F(str(cash_m)), F(str(bond_m))
    budget_res = budget - (x + y)
    cash_slack = x - min_cash
    dur_used = cash_dur * x + bond_dur * y
    dur_limit = cap * budget
    dur_slack = dur_limit - dur_used
    income = cash_rate * x + bond_rate * y
    violations = []
    if abs(budget_res) > tol:
        violations.append(f"budget_residual={budget_res}")
    if cash_slack < -tol:
        violations.append(f"cash_shortfall={-cash_slack}")
    if dur_slack < -tol:
        violations.append(f"duration_excess={-dur_slack}")
    if x < -tol:
        violations.append(f"negative_cash={x}")
    if y < -tol:
        violations.append(f"negative_bonds={y}")
    return {
        "cash_m": str(x),
        "bond_m": str(y),
        "budget_residual": str(budget_res),
        "cash_slack": str(cash_slack),
        "duration_used": str(dur_used),
        "duration_limit": str(dur_limit),
        "duration_slack": str(dur_slack),
        "annual_income": str(income),
        "feasible": len(violations) == 0,
        "violations": violations,
    }


def solve_m1_highs(cash_rate=0.02, bond_rate=0.05, budget=100.0, min_cash=30.0,
                   dur_limit=200.0, swap_dur=False, flip_cash_rhs=False,
                   flip_cash_coeff=False, scale_dur_lhs=1.0, unbounded=False):
    """Run SciPy HiGHS linprog on M1 with optional planted defects."""
    c = [-cash_rate, -bond_rate]
    A_eq = None if unbounded else [[1.0, 1.0]]
    b_eq = None if unbounded else [budget]
    cash_row = [1.0, 0.0] if flip_cash_coeff else [-1.0, 0.0]
    cash_rhs = min_cash if flip_cash_rhs else -min_cash
    dur_row = [4.0 * scale_dur_lhs, 0.0] if swap_dur else [0.0, 4.0 * scale_dur_lhs]
    A_ub = [cash_row, dur_row]
    b_ub = [cash_rhs, dur_limit]
    bounds = [(0.0, None), (0.0, None)]
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    out = {
        "status": int(res.status),
        "success": bool(res.success),
        "message": str(res.message),
    }
    if res.x is not None:
        out["x"] = [round(float(v), 10) for v in res.x]
        out["fun"] = round(float(res.fun), 10)
        out["income"] = round(float(-res.fun), 10)
        out["ineq_slack"] = [round(float(v), 10) for v in res.ineqlin.residual]
        out["ineq_marginals"] = [round(float(v), 10) for v in res.ineqlin.marginals]
        if res.eqlin is not None and len(res.eqlin.residual):
            out["eq_residual"] = [round(float(v), 10) for v in res.eqlin.residual]
            out["eq_marginals"] = [round(float(v), 10) for v in res.eqlin.marginals]
    return out


def solve_service_highs(bond_rate=0.03, budget=100.0, service_cap=130.0,
                        min_cash=30.0, max_bond=50.0, cash_rate=0.02):
    """11.3 service polygon LP in SciPy HiGHS.
    Rows: min_cash (-x <= -min_cash), max_bond (y <= max_bond),
          budget (x + y <= budget), service (x + 2y <= service_cap)."""
    c = [-cash_rate, -bond_rate]
    A_ub = [[-1.0, 0.0], [0.0, 1.0], [1.0, 1.0], [1.0, 2.0]]
    b_ub = [-min_cash, max_bond, budget, service_cap]
    bounds = [(0.0, None), (0.0, None)]
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method="highs")
    return {
        "status": int(res.status),
        "success": bool(res.success),
        "x": [round(float(v), 10) for v in res.x],
        "fun": round(float(res.fun), 10),
        "income": round(float(-res.fun), 10),
        "slacks": [round(float(v), 10) for v in res.ineqlin.residual],
        "marginals": [round(float(v), 10) for v in res.ineqlin.marginals],
        "income_shadow_prices": [round(float(-v), 10) for v in res.ineqlin.marginals],
    }


def service_perturbation_sweep(bond_rate=0.03):
    """Sweep service capacity and budget across basis breakpoints."""
    cap_sweep = []
    for cap in [90, 95, 100, 105, 120, 130, 131, 140, 150, 155, 160]:
        r = solve_service_highs(bond_rate=bond_rate, service_cap=float(cap))
        cap_sweep.append({
            "service_cap": cap,
            "x": r["x"],
            "income": r["income"],
            "budget_shadow": r["income_shadow_prices"][2],
            "service_shadow": r["income_shadow_prices"][3],
        })
    budget_sweep = []
    for bud in [70, 80, 90, 100, 101, 120, 130, 135, 140]:
        r = solve_service_highs(bond_rate=bond_rate, budget=float(bud))
        budget_sweep.append({
            "budget": bud,
            "x": r["x"],
            "income": r["income"],
            "budget_shadow": r["income_shadow_prices"][2],
            "service_shadow": r["income_shadow_prices"][3],
        })
    return {"capacity_sweep": cap_sweep, "budget_sweep": budget_sweep}


def solve_fenwick_lp(service_cap=66.0, budget=48.0, min_deposit=12.0, max_notes=29.0):
    """Fenwick mutual society LP relaxation and exact discrete (£3m parcel) comparison.
    Variables: d = long deposit (3%, dur 2.5, cap 2), n = short notes (4.2%, dur 1.0, cap 1).
    Duration cap on invested pool: 2.5d + 1.0n <= 1.75(d + n) <=> 0.75d - 0.75n <= 0 <=> d - n <= 0."""
    c = [-0.03, -0.042]
    A_ub = [
        [-1.0, 0.0],    # d >= min_deposit
        [0.0, 1.0],     # n <= max_notes
        [1.0, 1.0],     # d + n <= budget
        [0.75, -0.75],  # duration <= 1.75*(d+n)
        [2.0, 1.0],     # 2d + n <= service_cap
    ]
    b_ub = [-min_deposit, max_notes, budget, 0.0, service_cap]
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, bounds=[(0.0, None), (0.0, None)], method="highs")

    # Exact Fraction 2D LP check
    exact_rows = [
        (F(-1), F(0), F(-int(min_deposit))),
        (F(0), F(1), F(int(max_notes))),
        (F(1), F(1), F(int(budget))),
        (F(3, 4), F(-3, 4), F(0)),
        (F(2), F(1), F(int(service_cap))),
        (F(0), F(-1), F(0)),
    ]
    exact = solve_exact_2d((F(-3, 100), F(-42, 1000)), exact_rows)

    # Discrete check: notes in £3m parcels, deposit divisible >= min_deposit
    best_disc = None
    for k in range(0, int(max_notes) // 3 + 1):
        n = F(3 * k)
        d_max = min(F(int(budget)) - n, n, (F(int(service_cap)) - n) / 2)
        if d_max >= F(int(min_deposit)):
            d = d_max
            inc = F(3, 100) * d + F(42, 1000) * n
            if best_disc is None or inc > best_disc[0]:
                best_disc = (inc, d, n)

    return {
        "service_cap": service_cap,
        "lp_x": [round(float(v), 10) for v in res.x],
        "lp_income": round(float(-res.fun), 10),
        "lp_slacks": [round(float(v), 10) for v in res.ineqlin.residual],
        "lp_shadow_income": [round(float(-v), 10) for v in res.ineqlin.marginals],
        "exact_lp_income": str(exact["income"]),
        "exact_lp_winners": [[str(a), str(b)] for a, b in exact["winners"]],
        "discrete_income": str(best_disc[0]),
        "discrete_x": [str(best_disc[1]), str(best_disc[2])],
        "integrality_gap": str(exact["income"] - best_disc[0]),
    }


def solve_cross_border_lp(pooled=False):
    """Cross-border 2-entity, 4-asset LP (Alder UK GBP + Sound EU EUR converted at fixed 1:1 teaching FX).
    Variables: [alder_cash (2.0%, dur 0), alder_bond (5.0%, dur 4),
                sound_cash (1.8%, dur 0), sound_bond (4.1%, dur 3)].
    Budgets: Alder 100, Sound 80.
    Local floors: Alder cash >= 30, Sound cash >= 25.
    Duration caps: Alder <= 2.0*100 = 200, Sound <= 1.5*80 = 120.
    Group shared bond-issuer cap: alder_bond + sound_bond <= 80."""
    c = [-0.02, -0.05, -0.018, -0.041]
    if pooled:
        A_eq = [[1.0, 1.0, 1.0, 1.0]]
        b_eq = [180.0]
        A_ub = [
            [-1.0, 0.0, -1.0, 0.0],  # pooled cash >= 55
            [0.0, 4.0, 0.0, 3.0],    # pooled duration <= 320
            [0.0, 1.0, 0.0, 1.0],    # shared issuer cap <= 80
        ]
        b_ub = [-55.0, 320.0, 80.0]
    else:
        A_eq = [
            [1.0, 1.0, 0.0, 0.0],    # Alder budget = 100
            [0.0, 0.0, 1.0, 1.0],    # Sound budget = 80
        ]
        b_eq = [100.0, 80.0]
        A_ub = [
            [-1.0, 0.0, 0.0, 0.0],   # Alder cash >= 30
            [0.0, 0.0, -1.0, 0.0],   # Sound cash >= 25
            [0.0, 4.0, 0.0, 0.0],    # Alder dur <= 200
            [0.0, 0.0, 0.0, 3.0],    # Sound dur <= 120
            [0.0, 1.0, 0.0, 1.0],    # shared issuer cap <= 80
        ]
        b_ub = [-30.0, -25.0, 200.0, 120.0, 80.0]
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq,
                  bounds=[(0.0, None)] * 4, method="highs")
    return {
        "pooled": pooled,
        "status": int(res.status),
        "x": [round(float(v), 10) for v in res.x],
        "income": round(float(-res.fun), 10),
        "eq_shadow": [round(float(-v), 10) for v in res.eqlin.marginals],
        "ineq_slacks": [round(float(v), 10) for v in res.ineqlin.residual],
        "ineq_shadow": [round(float(-v), 10) for v in res.ineqlin.marginals],
    }


def solve_cairn_transfer(cap_factor=2.0, covered_cap=30.0):
    """Cairn Bank blind transfer case (3 assets: cash 2.2% dur 0, sovereign 3.8% dur 2.5,
    covered 4.6% dur 4.0). Budget = 120 (full investment), cash >= 30, covered <= covered_cap,
    average duration <= cap_factor (i.e. exposure <= 120 * cap_factor)."""
    c = [-0.022, -0.038, -0.046]
    A_eq = [[1.0, 1.0, 1.0]]
    b_eq = [120.0]
    A_ub = [
        [-1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0],
        [0.0, 2.5, 4.0],
    ]
    b_ub = [-30.0, covered_cap, 120.0 * cap_factor]
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq,
                  bounds=[(0.0, None)] * 3, method="highs")
    return {
        "status": int(res.status),
        "x": [round(float(v), 10) for v in res.x],
        "income": round(float(-res.fun), 10),
        "eq_shadow": [round(float(-v), 10) for v in res.eqlin.marginals],
        "ineq_slacks": [round(float(v), 10) for v in res.ineqlin.residual],
        "ineq_shadow": [round(float(-v), 10) for v in res.ineqlin.marginals],
    }


def report():
    m1_exact = solve_exact_2d(
        (F(-2, 100), F(-5, 100)),
        rows=[(F(-1), F(0), F(-30)), (F(0), F(4), F(200)), (F(-1), F(0), F(0)), (F(0), F(-1), F(0))],
        eqs=[(F(1), F(1), F(100))],
    )
    return {
        "m1_exact": {
            "fun": str(m1_exact["fun"]),
            "income": str(m1_exact["income"]),
            "winners": [[str(a), str(b)] for a, b in m1_exact["winners"]],
        },
        "m1_highs": solve_m1_highs(),
        "m1_raw_50_50": verify_m1_raw(50, 50),
        "m1_raw_49_51": verify_m1_raw(49, 51),
        "m1_negative_rates": solve_m1_highs(cash_rate=-0.02, bond_rate=-0.01),
        "m1_swapped_dur": solve_m1_highs(swap_dur=True),
        "m1_missing_sign_cap200": solve_m1_highs(flip_cash_rhs=True, dur_limit=200.0),
        "m1_missing_sign_cap320": solve_m1_highs(flip_cash_rhs=True, dur_limit=320.0),
        "m1_true_sign_cap320": solve_m1_highs(flip_cash_rhs=False, dur_limit=320.0),
        "m1_flipped_coeff_infeasible": solve_m1_highs(flip_cash_coeff=True),
        "m1_scaled_lhs_only": solve_m1_highs(scale_dur_lhs=1000.0),
        "m1_unbounded": solve_m1_highs(unbounded=True),
        "service_3pct": solve_service_highs(bond_rate=0.03),
        "service_4pct": solve_service_highs(bond_rate=0.04),
        "service_5pct": solve_service_highs(bond_rate=0.05),
        "service_sweeps": service_perturbation_sweep(0.03),
        "fenwick_66": solve_fenwick_lp(66.0),
        "fenwick_72": solve_fenwick_lp(72.0),
        "fenwick_60": solve_fenwick_lp(60.0),
        "cross_border_local": solve_cross_border_lp(pooled=False),
        "cross_border_pooled": solve_cross_border_lp(pooled=True),
        "cairn_base": solve_cairn_transfer(2.0, 30.0),
        "cairn_tight_dur": solve_cairn_transfer(1.5, 30.0),
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
