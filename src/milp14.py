"""Chapter 13 Discrete Lots & Mixed-Integer Linear Programming (MILP) lab.
Combines a zero-dependency standard-library exact exhaustive/branch-and-bound oracle
with scipy.optimize.milp (HiGHS MILP backend) and independent raw-mandate checks.
All bank fixtures are synthetic teaching data."""
from fractions import Fraction as F
from itertools import product
import json
import math
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp


def naive_rounding_failure_case():
    """Required Investigation (3) & Acceptance Challenge:
    Alder Bank £100m mandate, 3 instruments:
    - Cash: 2.0%, dur 0.0, divisible (£1m steps)
    - Sovereign Bond A: 4.5%, dur 3.6, £10m minimum lot & £10m increments (n_A in Z>=0, qty = 10*n_A)
    - Covered Bond B: 5.3%, dur 4.4, £10m minimum lot & £10m increments (n_B in Z>=0, qty = 10*n_B)
    Constraints: cash + 10*n_A + 10*n_B == 100, cash >= 30,
    duration: 3.6*(10*n_A) + 4.4*(10*n_B) <= 200 (2.0 yr avg cap),
    concentration cap: 10*n_B <= 40 (at most 40% in covered bonds).
    Let's compute LP relaxation, naive rounding (nearest integer), floor rounding, and true MILP optimum!"""
    # Variables: [cash (£m), n_A (lots of 10m), n_B (lots of 10m)]
    # Income: 0.02*cash + 0.45*n_A + 0.53*n_B
    c = np.array([-0.02, -0.45, -0.53])
    A_eq = np.array([[1.0, 10.0, 10.0]])
    b_eq = np.array([100.0])
    A_ub = np.array([
        [-1.0, 0.0, 0.0],     # cash >= 30
        [0.0, 36.0, 44.0],    # duration <= 200
        [0.0, 0.0, 10.0],     # covered <= 40
    ])
    b_ub = np.array([-30.0, 200.0, 40.0])
    lp = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq,
                 bounds=[(0, None), (0, None), (0, None)], method="highs")

    # MILP via scipy.optimize.milp (integrality: cash=0 continuous, n_A=1 int, n_B=1 int)
    constraints = [
        LinearConstraint(A_eq, b_eq, b_eq),
        LinearConstraint(A_ub, -np.inf, b_ub),
    ]
    res_milp = milp(c=c, integrality=np.array([0, 1, 1]),
                    bounds=Bounds([0.0, 0.0, 0.0], [np.inf, np.inf, np.inf]),
                    constraints=constraints)

    # Exact Fraction exhaustive oracle over all integer lot pairs (n_A, n_B)
    exact_feasible = []
    for na in range(11):
        for nb in range(5):
            cash = F(100) - F(10) * na - F(10) * nb
            dur = F(36) * na + F(44) * nb
            if cash >= F(30) and dur <= F(200) and F(10) * nb <= F(40):
                inc = F(2, 100) * cash + F(45, 100) * na + F(53, 100) * nb
                exact_feasible.append((inc, cash, na, nb, dur))
    best_exact = max(exact_feasible, key=lambda t: t[0])

    # Naive nearest-integer rounding of LP relaxation lots (adjusting cash to keep budget=100)
    lp_na, lp_nb = float(lp.x[1]), float(lp.x[2])
    round_na, round_nb = round(lp_na), round(lp_nb)
    round_cash = 100 - 10 * round_na - 10 * round_nb
    round_dur = F(36) * round_na + F(44) * round_nb
    round_violations = []
    if round_cash < 30:
        round_violations.append(f"cash_shortfall={30 - round_cash}")
    if round_dur > 200:
        round_violations.append(f"duration_excess={round_dur - 200}")
    if 10 * round_nb > 40:
        round_violations.append(f"covered_excess={10 * round_nb - 40}")

    # Floor rounding of LP relaxation lots
    floor_na, floor_nb = math.floor(lp_na), math.floor(lp_nb)
    floor_cash = 100 - 10 * floor_na - 10 * floor_nb
    floor_dur = F(36) * floor_na + F(44) * floor_nb
    floor_inc = F(2, 100) * floor_cash + F(45, 100) * floor_na + F(53, 100) * floor_nb

    return {
        "lp_x": [round(float(v), 6) for v in lp.x],
        "lp_income": round(float(-lp.fun), 6),
        "naive_round": {
            "cash": round_cash, "n_A": round_na, "n_B": round_nb,
            "duration": str(round_dur), "feasible": len(round_violations) == 0,
            "violations": round_violations,
        },
        "floor_round": {
            "cash": floor_cash, "n_A": floor_na, "n_B": floor_nb,
            "duration": str(floor_dur), "income": str(floor_inc),
            "income_float": float(floor_inc),
        },
        "milp_status": int(res_milp.status),
        "milp_x": [round(float(v), 6) for v in res_milp.x],
        "milp_income": round(float(-res_milp.fun), 6),
        "exact_oracle": {
            "cash": str(best_exact[1]), "n_A": best_exact[2], "n_B": best_exact[3],
            "duration": str(best_exact[4]), "income": str(best_exact[0]),
            "income_float": float(best_exact[0]),
        },
        "integrality_gap_gbp": round((float(-lp.fun) - float(best_exact[0])) * 1_000_000, 2),
        "floor_suboptimality_gbp": round((float(best_exact[0]) - float(floor_inc)) * 1_000_000, 2),
    }


def fixed_charge_and_min_piece_case(fixed_ticket_m=0.06, prop_bps=10.0, big_m=None):
    """Semi-continuous minimum piece + fixed ticket fee + proportional bid-ask cost.
    Budget = £100m, Cash (2.0%, dur 0, no fee, floor >= 30),
    Bond A (4.4%, dur 2.5, min piece £15m if traded, max £60m, £5m lots),
    Bond B (5.1%, dur 4.0, min piece £20m if traded, max £50m, £5m lots),
    Bond C (5.5%, dur 4.8, min piece £25m if traded, max £40m, £5m lots).
    Portfolio duration <= 200 £m-years.
    Each traded bond i incurs fixed ticket fee (fixed_ticket_m £m) + proportional cost (prop_bps/10000 * amount).
    Variables: [cash, n_A, n_B, n_C, z_A, z_B, z_C] where amount_i = 5*n_i, z_i in {0, 1}.
    Semi-continuous linking: min_lots_i * z_i <= n_i <= max_lots_i * z_i."""
    # Exact lot sizes: £5m each -> min_lots = [3, 4, 5], max_lots = [12, 10, 8]
    min_lots = [3, 4, 5]
    max_lots = [12, 10, 8]
    eff_max = [big_m / 5.0] * 3 if big_m is not None else max_lots
    prop_rate = prop_bps / 10000.0
    # Net 1-year return per £5m lot = 5 * (yield - prop_rate)
    net_lot_inc = [5.0 * (0.044 - prop_rate), 5.0 * (0.051 - prop_rate), 5.0 * (0.055 - prop_rate)]
    c = np.array([
        -0.02,
        -net_lot_inc[0], -net_lot_inc[1], -net_lot_inc[2],
        fixed_ticket_m, fixed_ticket_m, fixed_ticket_m,
    ])
    # Rows:
    # 0: budget: cash + 5*n_A + 5*n_B + 5*n_C == 100
    # 1: cash >= 30 (-cash <= -30)
    # 2: duration: 12.5*n_A + 20*n_B + 24*n_C <= 200
    # 3..5: n_i - eff_max_i * z_i <= 0
    # 6..8: min_lots_i * z_i - n_i <= 0
    # 9..11: n_i <= max_lots_i (always enforced by bounds too)
    A_eq = np.array([[1.0, 5.0, 5.0, 5.0, 0.0, 0.0, 0.0]])
    b_eq = np.array([100.0])
    A_ub = np.array([
        [-1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        [0.0, 12.5, 20.0, 24.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0, -eff_max[0], 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0, 0.0, -eff_max[1], 0.0],
        [0.0, 0.0, 0.0, 1.0, 0.0, 0.0, -eff_max[2]],
        [0.0, -1.0, 0.0, 0.0, min_lots[0], 0.0, 0.0],
        [0.0, 0.0, -1.0, 0.0, 0.0, min_lots[1], 0.0],
        [0.0, 0.0, 0.0, -1.0, 0.0, 0.0, min_lots[2]],
    ])
    b_ub = np.array([-30.0, 200.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
    bounds_list = [(0.0, 100.0), (0.0, 12.0), (0.0, 10.0), (0.0, 8.0), (0.0, 1.0), (0.0, 1.0), (0.0, 1.0)]

    # Continuous LP relaxation
    lp = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds_list, method="highs")

    # MILP solve
    res = milp(
        c=c,
        integrality=np.array([0, 1, 1, 1, 1, 1, 1]),
        bounds=Bounds([b[0] for b in bounds_list], [b[1] for b in bounds_list]),
        constraints=[LinearConstraint(A_eq, b_eq, b_eq), LinearConstraint(A_ub, -np.inf, b_ub)],
    )

    # Exact exhaustive oracle over all valid (n_A, n_B, n_C)
    best = None
    f_prop = F(int(round(prop_bps)), 10000)
    f_fix = F(str(fixed_ticket_m))
    rates = [F(44, 1000), F(51, 1000), F(55, 1000)]
    durs = [F(25, 10), F(4), F(48, 10)]
    for na in [0] + list(range(3, 13)):
        for nb in [0] + list(range(4, 11)):
            for nc in [0] + list(range(5, 9)):
                amt = [5 * na, 5 * nb, 5 * nc]
                cash = 100 - sum(amt)
                if cash < 30:
                    continue
                dur = sum(amt[i] * durs[i] for i in range(3))
                if dur > 200:
                    continue
                trades = sum(1 for a in amt if a > 0)
                net_inc = (F(2, 100) * cash
                           + sum(amt[i] * (rates[i] - f_prop) for i in range(3))
                           - trades * f_fix)
                if best is None or net_inc > best[0]:
                    best = (net_inc, cash, na, nb, nc, dur, trades)

    return {
        "big_m": big_m if big_m is not None else "tight_domain",
        "fixed_ticket_m": fixed_ticket_m,
        "lp_relax_income": round(float(-lp.fun), 6),
        "lp_relax_z": [round(float(v), 4) for v in lp.x[4:]],
        "milp_status": int(res.status),
        "milp_x": [round(float(v), 6) for v in res.x],
        "milp_income": round(float(-res.fun), 6),
        "exact_oracle": {
            "cash": best[1], "amounts_m": [5 * best[2], 5 * best[3], 5 * best[4]],
            "lots": [best[2], best[3], best[4]], "duration": str(best[5]),
            "trades_active": best[6], "net_income": str(best[0]),
            "net_income_float": float(best[0]),
        },
        "integrality_gap_gbp": round((float(-lp.fun) - float(best[0])) * 1_000_000, 2),
    }


def rebalancing_turnover_case(current_holdings=(50, 50), new_bond_rate=0.052,
                              sell_bps=15, buy_bps=15, fixed_ticket_m=0.05,
                              new_dur_cap=180):
    """Buy/sell split variables (x = x0 + buy - sell) with turnover costs and discrete £5m lots.
    Existing book: £50m cash (2.0%, dur 0) + £50m old bond (4.5%, dur 4.0).
    New bond available: yields new_bond_rate, dur 3.0, £5m lots, min £10m if bought.
    Budget equality: cash + old_bond + new_bond == 100 (funded from sale proceeds; txn costs charged to 1y net return).
    Duration <= new_dur_cap (e.g. tightened from 200 to 180)."""
    # Enumerate exact feasible trades in £5m lots for old_bond sell (0..10 lots) and new_bond buy (0 or 2..14 lots)
    best = None
    f_sell = F(sell_bps, 10000)
    f_buy = F(buy_bps, 10000)
    f_fix = F(str(fixed_ticket_m))
    r_new = F(str(new_bond_rate))
    for s_lots in range(11):  # sell s_lots * 5m of old bond (starting from 50m)
        old_b = 50 - 5 * s_lots
        for b_lots in [0] + list(range(2, 21)):  # buy b_lots * 5m of new bond
            new_b = 5 * b_lots
            cash = 100 - old_b - new_b
            if cash < 30:
                continue
            dur = 4 * old_b + 3 * new_b
            if dur > new_dur_cap:
                continue
            tickets = (1 if s_lots > 0 else 0) + (1 if b_lots > 0 else 0)
            gross = F(2, 100) * cash + F(45, 1000) * old_b + r_new * new_b
            cost = f_sell * (5 * s_lots) + f_buy * (5 * b_lots) + tickets * f_fix
            net = gross - cost
            if best is None or net > best[0]:
                best = (net, gross, cost, cash, old_b, new_b, s_lots, b_lots, dur)
    return {
        "new_dur_cap": new_dur_cap,
        "cash_m": best[3], "old_bond_m": best[4], "new_bond_m": best[5],
        "sell_old_lots": best[6], "buy_new_lots": best[7],
        "duration": best[8],
        "gross_income": str(best[1]), "txn_cost": str(best[2]),
        "net_income": str(best[0]), "net_income_float": float(best[0]),
    }


def kestrel_blind_transfer_case(dur_cap=200):
    """Kestrel Building Society blind MILP transfer case (answer withheld from lab/kestrel14.md).
    Budget = £90m, Cash (2.1%, dur 0, floor >= £25m, divisible),
    Bond X (4.3%, dur 2.8, £10m lots, min £10m if traded, max £60m, fixed ticket £40k),
    Bond Y (5.0%, dur 4.2, £15m lots, min £15m if traded, max £45m, fixed ticket £40k).
    Duration <= dur_cap (base 180 = 2.0 yr avg, stressed 150)."""
    best = None
    for nx in range(7):  # 0..6 lots of 10m
        for ny in range(4):  # 0..3 lots of 15m
            ax, ay = 10 * nx, 15 * ny
            cash = 90 - ax - ay
            if cash < 25:
                continue
            dur = F(28, 10) * ax + F(42, 10) * ay
            if dur > dur_cap:
                continue
            tickets = (1 if nx > 0 else 0) + (1 if ny > 0 else 0)
            net = F(21, 1000) * cash + F(43, 1000) * ax + F(50, 1000) * ay - tickets * F(4, 100)
            if best is None or net > best[0]:
                best = (net, cash, ax, ay, nx, ny, dur, tickets)
    # Also continuous LP relaxation (ignoring ticket fixed charge & integrality, or with tight z)
    c = np.array([-0.021, -0.43, -0.75, 0.04, 0.04])
    A_eq = np.array([[1.0, 10.0, 15.0, 0.0, 0.0]])
    b_eq = np.array([90.0])
    A_ub = np.array([
        [-1.0, 0.0, 0.0, 0.0, 0.0],
        [0.0, 28.0, 63.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, -6.0, 0.0],
        [0.0, 0.0, 1.0, 0.0, -3.0],
        [0.0, -1.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, -1.0, 0.0, 1.0],
    ])
    b_ub = np.array([-25.0, float(dur_cap), 0.0, 0.0, 0.0, 0.0])
    lp = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq,
                 bounds=[(0, 90), (0, 6), (0, 3), (0, 1), (0, 1)], method="highs")
    res = milp(
        c=c,
        integrality=np.array([0, 1, 1, 1, 1]),
        bounds=Bounds([0, 0, 0, 0, 0], [90, 6, 3, 1, 1]),
        constraints=[LinearConstraint(A_eq, b_eq, b_eq), LinearConstraint(A_ub, -np.inf, b_ub)],
    )
    return {
        "dur_cap": dur_cap,
        "lp_relax_income": round(float(-lp.fun), 6),
        "lp_x": [round(float(v), 4) for v in lp.x],
        "milp_x": [round(float(v), 4) for v in res.x],
        "milp_income": round(float(-res.fun), 6),
        "exact_oracle": {
            "cash": best[1], "ax": best[2], "ay": best[3], "nx": best[4], "ny": best[5],
            "duration": str(best[6]), "tickets": best[7], "net_income": str(best[0]),
            "net_income_float": float(best[0]),
        },
    }


def report():
    return {
        "naive_rounding": naive_rounding_failure_case(),
        "fixed_charge_tight_m": fixed_charge_and_min_piece_case(0.06, 10.0, big_m=None),
        "fixed_charge_loose_m": fixed_charge_and_min_piece_case(0.06, 10.0, big_m=1000.0),
        "fixed_charge_high_fee": fixed_charge_and_min_piece_case(0.25, 10.0, big_m=None),
        "rebalance_dur180": rebalancing_turnover_case(new_dur_cap=180),
        "rebalance_dur160": rebalancing_turnover_case(new_dur_cap=160),
        "kestrel_180": kestrel_blind_transfer_case(180),
        "kestrel_150": kestrel_blind_transfer_case(150),
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
