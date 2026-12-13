"""Chapter 17 Robust Allocation lab: compares Nominal LP, Expected-Return LP,
Worst-Case Maximin LP (epigraph variable t), CVaR Tail-Risk LP (Rockafellar-Uryasev),
and explicit Do-Nothing baseline across coherent rate/liquidity/haircut scenarios;
identifies the exact scenario whose inclusion flips the allocation; plus Severn Bank blind case.
All figures are synthetic teaching fixtures."""
import json
import numpy as np
from scipy.optimize import linprog


# 4 instruments (budget £100m, cash >= £20m, duration <= 220 £m-years in base):
#   0: Cash (dur 0.0)
#   1: 2Y Gilt (dur 1.9)
#   2: 5Y Covered (dur 4.4)
#   3: 7Y Corporate (dur 5.8)
# 5 Scenarios (1-year total return in %, including carry + MTM repricing under each scenario):
#   S0 Base (prob 0.45):          [ 2.0,  3.8,  5.0,  5.8]
#   S1 Bull Rally (prob 0.15):    [ 1.2,  5.4,  8.6, 10.4]
#   S2 Mild Steepener (prob 0.20):[ 2.5,  3.2,  2.2,  1.2]
#   S3 Short-End Spike (prob 0.12):[ 4.2,  0.8, -1.8, -4.0]
#   S4 Systemic Crisis (prob 0.08):[ 3.5,  1.5, -5.5, -9.8]
ASSETS = ["Cash", "2Y_Gilt", "5Y_Covered", "7Y_Corp"]
DURS = np.array([0.0, 1.9, 4.4, 5.8])
SCENARIOS = [
    ("S0_Base", 0.45, np.array([0.020, 0.036, 0.056, 0.068])),
    ("S1_Bull", 0.15, np.array([0.012, 0.052, 0.095, 0.120])),
    ("S2_Steep", 0.20, np.array([0.024, 0.030, 0.034, 0.026])),
    ("S3_ShortSpike", 0.12, np.array([0.042, 0.008, -0.020, -0.045])),
    ("S4_Crisis", 0.08, np.array([0.035, 0.015, -0.065, -0.115])),
]


def eval_portfolio(x, scen_list=SCENARIOS):
    x = np.asarray(x, dtype=float)
    returns = {name: round(float(r @ x), 4) for name, _, r in scen_list}
    exp_ret = round(sum(p * float(r @ x) for _, p, r in scen_list), 4)
    worst_name = min(returns, key=returns.get)
    # 20% tail CVaR (exact weighted average of worst 20% probability mass: S4 8% + S3 12% = 20%!)
    sorted_s = sorted([(float(r @ x), p, name) for name, p, r in scen_list], key=lambda t: t[0])
    rem = 0.20
    cvar_num = 0.0
    for val, p, _ in sorted_s:
        take = min(rem, p)
        cvar_num += val * take
        rem -= take
        if rem <= 1e-12:
            break
    return {
        "x": [round(float(v), 4) for v in x],
        "duration_used": round(float(DURS @ x), 4),
        "expected_return_m": exp_ret,
        "worst_scenario": worst_name,
        "worst_return_m": returns[worst_name],
        "cvar_20pct_m": round(cvar_num / 0.20, 4),
        "scenario_returns_m": returns,
    }


def solve_nominal(scen_idx=0):
    """Maximise return strictly in Base scenario S0."""
    r0 = SCENARIOS[scen_idx][2]
    res = linprog(
        c=-r0,
        A_ub=[[-1, 0, 0, 0], DURS.tolist(), [0, 0, 0, 1]],
        b_ub=[-20.0, 350.0, 35.0],
        A_eq=[[1, 1, 1, 1]],
        b_eq=[100.0],
        bounds=[(0, 100)] * 4,
        method="highs",
    )
    return eval_portfolio(res.x)


def solve_expected():
    """Maximise probability-weighted expected return across all 5 scenarios."""
    r_exp = sum(p * r for _, p, r in SCENARIOS)
    res = linprog(
        c=-r_exp,
        A_ub=[[-1, 0, 0, 0], DURS.tolist(), [0, 0, 0, 1]],
        b_ub=[-20.0, 350.0, 35.0],
        A_eq=[[1, 1, 1, 1]],
        b_eq=[100.0],
        bounds=[(0, 100)] * 4,
        method="highs",
    )
    return eval_portfolio(res.x)


def solve_maximin(active_scenarios=None):
    """Worst-Case Robust Maximin LP: max t subject to r_s^T x >= t for all s in active_scenarios!
    Variables: [x0, x1, x2, x3, t] (t unrestricted)."""
    scens = SCENARIOS if active_scenarios is None else active_scenarios
    c = [0.0, 0.0, 0.0, 0.0, -1.0]
    A_eq = [[1.0, 1.0, 1.0, 1.0, 0.0]]
    b_eq = [100.0]
    A_ub = [
        [-1.0, 0.0, 0.0, 0.0, 0.0],
        [*DURS.tolist(), 0.0],
        [0.0, 0.0, 0.0, 1.0, 0.0],
    ]
    b_ub = [-20.0, 350.0, 35.0]
    for _, _, r in scens:
        # -r^T x + t <= 0
        A_ub.append([*(-r).tolist(), 1.0])
        b_ub.append(0.0)
    bounds = [(0, 100)] * 4 + [(None, None)]
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    out = eval_portfolio(res.x[:4])
    out["active_scenario_count"] = len(scens)
    out["active_worst_t"] = round(float(res.x[4]), 4)
    return out


def solve_cvar_constrained(cvar_floor_m=1.0, alpha=0.20):
    """Expected-return maximisation subject to Rockafellar-Uryasev CVaR_alpha(return) >= cvar_floor_m!
    Variables: [x0..x3, zeta, u0..u4] where CVaR = zeta - (1/alpha)*sum_s p_s*u_s >= cvar_floor,
    u_s >= zeta - r_s^T x, u_s >= 0."""
    r_exp = sum(p * r for _, p, r in SCENARIOS)
    n_s = len(SCENARIOS)
    c = list(-r_exp) + [0.0] + [0.0] * n_s
    A_eq = [[1, 1, 1, 1, 0] + [0] * n_s]
    b_eq = [100.0]
    A_ub = [
        [-1, 0, 0, 0, 0] + [0] * n_s,
        [*DURS.tolist(), 0] + [0] * n_s,
        [0, 0, 0, 1, 0] + [0] * n_s,
        # -zeta + (1/alpha)*sum p_s*u_s <= -cvar_floor
        [0, 0, 0, 0, -1.0] + [p / alpha for _, p, _ in SCENARIOS],
    ]
    b_ub = [-20.0, 350.0, 35.0, -cvar_floor_m]
    for s_idx, (_, _, r) in enumerate(SCENARIOS):
        # -r_s^T x + zeta - u_s <= 0
        row = list(-r) + [1.0] + [0.0] * n_s
        row[5 + s_idx] = -1.0
        A_ub.append(row)
        b_ub.append(0.0)
    bounds = [(0, 100)] * 4 + [(None, None)] + [(0, None)] * n_s
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    out = eval_portfolio(res.x[:4])
    out["cvar_floor_m"] = cvar_floor_m
    out["zeta"] = round(float(res.x[4]), 4)
    return out


def severn_blind_transfer():
    """Severn Bank blind robust LP (answer withheld from lab/severn18.md):
    £100m, 2 assets: Short Note (dur 1) & Long Bond (dur 4), budget=100, non-negative.
    Scenarios: S1 Base [3.0%, 5.4%], S2 Rally [2.0%, 7.8%], S3 Rate Shock [3.6%, -0.4%].
    Compare Nominal S1 (0, 100 -> 5.4m Base, -0.4m S3) vs Maximin over {S1, S2} vs Maximin over {S1, S2, S3}!"""
    def mm(scens):
        c = [0.0, 0.0, -1.0]
        A_eq = [[1.0, 1.0, 0.0]]
        b_eq = [100.0]
        A_ub = [[-r[0], -r[1], 1.0] for r in scens]
        b_ub = [0.0] * len(scens)
        res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq,
                      bounds=[(0, 100), (0, 100), (None, None)], method="highs")
        return [round(float(v), 4) for v in res.x]

    s1, s2, s3 = (0.030, 0.054), (0.020, 0.078), (0.036, -0.004)
    return {
        "maximin_S1_S2": mm([s1, s2]),
        "maximin_all_3": mm([s1, s2, s3]),
        "flip_scenario": "S3_RateShock",
    }


def report():
    return {
        "nominal_base": solve_nominal(0),
        "expected_return": solve_expected(),
        "maximin_S0_S1_S2_only": solve_maximin(SCENARIOS[:3]),
        "maximin_all_5": solve_maximin(SCENARIOS),
        "cvar_floor_1m": solve_cvar_constrained(1.0),
        "do_nothing_all_cash": eval_portfolio([100, 0, 0, 0]),
        "severn_blind": severn_blind_transfer(),
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
