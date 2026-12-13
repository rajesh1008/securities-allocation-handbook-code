"""Chapter 15 Multi-Period Planning & Settlement Ladder lab.
Models 5-business-day cash and security inventory roll-forwards with T+1/T+2 settlement lags,
scheduled maturities, coupon availability timing, Day-3 haircut jumps, peak intraday gap
concealed by matching end-of-horizon balances, multi-period MILP solver, and Tyne Bank blind case.
All figures are synthetic teaching data."""
from fractions import Fraction as F
import json
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp


def concealed_gap_case():
    """Acceptance Challenge: End-of-week (Day 5) cash balances match (+£35m >= £20m floor),
    yet Day 3 suffers a catastrophic -£15m cash shortfall (breaching the £20m floor by £35m!)
    because a £50m deposit outflow hits on Day 3 while a £45m bond maturity settles on Day 4
    and a £10m coupon arrives on Day 5!
    Opening cash Day 0 = £30m. Mandatory daily closing cash floor = £20m every day d=1..5."""
    opening_cash = F(30)
    floor = F(20)
    # Scheduled exogenous cash flows by business day (1..5):
    # Day 1: +5 retail inflows
    # Day 2: -10 tax/payment outflow
    # Day 3: -40 wholesale deposit outflow (PEAK GAP!)
    # Day 4: +45 maturing gilt principal redemption
    # Day 5: +5 scheduled coupon inflow
    # Sum of exogenous flows = +5 - 10 - 40 + 45 + 5 = +5 -> Day 5 ending cash = 35 (>= 20!)
    flows = [
        {"day": 1, "label": "Mon T+1", "inflow_m": 5, "outflow_m": 0, "event": "Retail deposit net credit"},
        {"day": 2, "label": "Tue T+2", "inflow_m": 0, "outflow_m": 10, "event": "Scheduled tax & clearing debit"},
        {"day": 3, "label": "Wed T+3", "inflow_m": 0, "outflow_m": 40, "event": "Wholesale maturity outflow (PEAK GAP)"},
        {"day": 4, "label": "Thu T+4", "inflow_m": 45, "outflow_m": 0, "event": "Maturing UKG-2026 principal redemption"},
        {"day": 5, "label": "Fri T+5", "inflow_m": 5, "outflow_m": 0, "event": "Semi-annual gilt coupon receipt"},
    ]
    bal = opening_cash
    ladder = []
    for row in flows:
        bal = bal + F(row["inflow_m"]) - F(row["outflow_m"])
        ladder.append({
            **row,
            "closing_cash_m": str(bal),
            "floor_m": str(floor),
            "headroom_m": str(bal - floor),
            "breach": bal < floor,
        })
    min_row = min(ladder, key=lambda r: F(r["closing_cash_m"]))
    return {
        "opening_cash_m": str(opening_cash),
        "floor_m": str(floor),
        "day5_closing_cash_m": ladder[-1]["closing_cash_m"],
        "day5_passes_floor": not ladder[-1]["breach"],
        "peak_gap_day": min_row["day"],
        "peak_gap_closing_cash_m": min_row["closing_cash_m"],
        "peak_floor_shortfall_m": str(floor - F(min_row["closing_cash_m"])),
        "ladder": ladder,
    }


def multi_period_milp(t2_sale_lag=True, day3_haircut_jump=True):
    """5-day Multi-Period Treasury Allocation & Liquidity Bridge MILP.
    Opening Day 0 state:
      Cash = £30m. Mandatory daily floor >= £20m on every day d=1..5.
      Exogenous net cash flows: d1:+5, d2:-10, d3:-40, d4:+45, d5:+5.
      Existing free securities at Day 0:
        - Bond G (T+1 repo eligible, £5m lots, 6 lots = £30m face, par 1.00, 4.0% yield):
            Can be pledged in overnight repo on any day d (receives cash same-day T+0 at haircut h_G(d),
            repaid on day d+1 with overnight repo cost 15 bps/yr = 0.000411% per day, plus £10k/day fixed ticket).
            Haircut h_G: 4% on days 1,2,4,5; jumps to 12% on stressed Day 3 if day3_haircut_jump else 4%!
        - Bond C (Corporate, £5m lots, 8 lots = £40m face, par 1.00, 5.2% yield):
            Outright sale settles T+2 (if t2_sale_lag=True; else T+1) at clean bid 99.0% (1.0% fire-sale loss = £50k per £5m lot!).
            Cannot be repoed at Central Bank; selling on Day 1 delivers cash on Day 3 (T+2) —
            selling on Day 2 delivers cash on Day 4 (TOO LATE for Day 3!).
      Emergency Unsecured Overdraft Line (last resort):
        Available any day d, costs 500 bps penalty (~10x repo!) = £0.05m per £1m borrowed per day (5% flat stress penalty).
    Decision variables (18 vars):
      0..4: repo_lots[d] (integer 0..6, £5m lots of Bond G pledged overnight on day d=1..5)
      5..9: repo_on[d] (binary, fixed ticket £10k = 0.01 £m if repo_lots[d] > 0)
      10..12: sell_C_lots[d] (integer 0..8, £5m lots of Bond C sold on day d=1,2,3; settles d+2 if t2 else d+1)
      13..17: overdraft[d] (continuous >= 0, emergency £m borrowed on day d=1..5, repaid d+1)
    Objective: minimise total 5-day bridge cost in £m (repo interest + fixed tickets + Bond C sale loss + overdraft penalty)!"""
    # Costs in £m over the 5-day stress window:
    # Overnight repo interest per £5m lot (net cash ~4.4m..4.8m): 0.001 £m/day (£1,000/day per £5m lot)
    # Fixed repo ticket: 0.01 £m (£10,000 per active day)
    # Outright sale loss on Bond C (1% discount + forgone carry): 0.05 £m per £5m lot (£50,000 per £5m lot)
    # Emergency overdraft penalty: 0.05 £m per £1m per day (£50,000 per £1m per day!)
    c = np.array(
        [0.001] * 5          # repo_lots[1..5]
        + [0.010] * 5        # repo_on[1..5]
        + [0.050] * 3        # sell_C_lots[1..3]
        + [0.050] * 5        # overdraft[1..5]
    )
    integrality = np.array([1] * 5 + [1] * 5 + [1] * 3 + [0] * 5)
    ub = np.array([7.0] * 5 + [1.0] * 5 + [8.0] * 3 + [100.0] * 5)
    lb = np.zeros(18)

    # Post-haircut cash per £5m lot of Bond G on day d (1..5): 4% base, jumps to 20% on Day 3 under stress
    h_G = [0.04, 0.04, 0.20 if day3_haircut_jump else 0.04, 0.04, 0.04]
    repo_cash_per_lot = [5.0 * (1.0 - h) for h in h_G]  # [4.8, 4.8, 4.0, 4.8, 4.8]
    sale_cash_per_lot = 5.0 * 0.99  # £4.95m cash per £5m lot of Bond C
    lag = 2 if t2_sale_lag else 1
    exog_cum = [35.0, 25.0, -15.0, 30.0, 35.0]  # cumulative cash without interventions at days 1..5
    floor = 20.0

    rows = []
    rlb = []
    rub = []

    # 1. Daily closing cash >= 20 on each day d in 0..4 (Days 1..5):
    # Cash(d) = exog_cum[d] + repo_cash[d]*repo_lots[d] (overnight repo outstanding on day d; prior day repaid!)
    #         + sum_{s: s + lag <= d+1} sale_cash_per_lot * sell_C_lots[s-1]
    #         + overdraft[d] (overnight overdraft outstanding on day d)
    # Wait: cash balance with overnight borrowing means cumulative cash = exog_cum[d] + cumulative settled sales + today's overnight repo + today's overnight overdraft >= 20!
    for d in range(5):
        day_num = d + 1
        row = [0.0] * 18
        row[d] = repo_cash_per_lot[d]
        for s_idx in range(3):
            trade_day = s_idx + 1
            if trade_day + lag <= day_num:
                row[10 + s_idx] = sale_cash_per_lot
        row[13 + d] = 1.0
        rows.append(row)
        rlb.append(floor - exog_cum[d])
        rub.append(np.inf)

    # 2. Binary ticket linking: repo_lots[d] - 7 * repo_on[d] <= 0
    for d in range(5):
        row = [0.0] * 18
        row[d] = 1.0
        row[5 + d] = -7.0
        rows.append(row)
        rlb.append(-np.inf)
        rub.append(0.0)

    # 3. Total Bond C sold across days 1..3 <= 8 lots
    row = [0.0] * 18
    row[10] = row[11] = row[12] = 1.0
    rows.append(row)
    rlb.append(-np.inf)
    rub.append(8.0)

    res = milp(
        c=c,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(np.array(rows), np.array(rlb), np.array(rub)),
    )
    repo_lots = [int(round(res.x[i])) for i in range(5)]
    repo_on = [int(round(res.x[5 + i])) for i in range(5)]
    sell_c = [int(round(res.x[10 + i])) for i in range(3)]
    od = [round(float(res.x[13 + i]), 4) for i in range(5)]

    # Independent exact Fraction daily roll-forward verification
    daily_audit = []
    for d in range(5):
        day_num = d + 1
        settled_sales = sum(F(99, 20) * sell_c[s] for s in range(3) if (s + 1) + lag <= day_num)
        repo_cash = F(str(repo_cash_per_lot[d])) * repo_lots[d]
        closing = F(str(exog_cum[d])) + settled_sales + repo_cash + F(str(od[d]))
        assert closing >= F(20), f"Day {day_num} breach: {closing}"
        daily_audit.append({
            "day": day_num,
            "exog_cum_m": exog_cum[d],
            "repo_lots": repo_lots[d],
            "repo_cash_m": float(repo_cash),
            "settled_sales_m": float(settled_sales),
            "overdraft_m": od[d],
            "closing_cash_m": float(closing),
        })

    return {
        "t2_sale_lag": t2_sale_lag,
        "day3_haircut_jump": day3_haircut_jump,
        "status": int(res.status),
        "total_bridge_cost_m": round(float(res.fun), 6),
        "repo_lots_by_day": repo_lots,
        "sell_C_lots_by_day": sell_c,
        "overdraft_by_day": od,
        "daily_audit": daily_audit,
    }


def tyne_blind_transfer():
    """Tyne Mutual blind multi-period settlement ladder (answer withheld from lab/tyne16.md):
    Opening cash £22m, mandatory floor £15m on Days 1..4.
    Exogenous flows: Day 1: -4, Day 2: -18 (peak!), Day 3: +20 (maturity), Day 4: +5 (coupon).
    Cumulative exog cash: D1=18, D2=0 (gap -15 below floor!), D3=20, D4=25.
    Available bridge tools:
      - Overnight repo on 2 free £5m gilt lots (haircut 10% -> £4.5m cash/lot, max £9.0m/day), cost £2k/lot/day + £8k ticket.
      - T+1 outright bond sale (£5m lots, max 4 lots, settles next day at 98.0% = £4.90m/lot, sale loss £100k/lot).
      - Emergency overdraft at £60k per £1m per day.
    Find minimum-cost 4-day liquidity bridge!"""
    # Day 2 needs +15.0m cash! Max repo on Day 2 = 2 lots * 4.5m = £9.0m -> still £6.0m short!
    # Selling on Day 1 (T+1 settles Day 2!): 1 lot = £4.9m (leaving £1.1m overdraft), 2 lots = £9.8m (0 overdraft!).
    # Compare exact cost of sell_day1 = 0, 1, 2 lots + repo_day2 = 0, 1, 2 lots:
    best = None
    for s1 in range(5):
        for r2 in range(3):
            cash_d2 = F(0) + F(49, 10) * s1 + F(9, 2) * r2
            od2 = max(F(0), F(15) - cash_d2)
            cost = F(1, 10) * s1 + (F(2, 1000) * r2 + (F(8, 1000) if r2 > 0 else F(0))) + F(6, 100) * od2
            if best is None or cost < best[0]:
                best = (cost, s1, r2, od2, cash_d2 + od2)
    return {
        "day2_exog_cash_m": 0,
        "day4_exog_cash_m": 25,
        "sell_day1_lots": best[1],
        "repo_day2_lots": best[2],
        "overdraft_day2_m": str(best[3]),
        "day2_closing_cash_m": str(best[4]),
        "total_bridge_cost_m": str(best[0]),
        "total_bridge_cost_gbp": float(best[0] * 1_000_000),
    }


def report():
    return {
        "concealed_gap": concealed_gap_case(),
        "milp_t2_jump": multi_period_milp(t2_sale_lag=True, day3_haircut_jump=True),
        "milp_t2_no_jump": multi_period_milp(t2_sale_lag=True, day3_haircut_jump=False),
        "milp_t1_jump": multi_period_milp(t2_sale_lag=False, day3_haircut_jump=True),
        "tyne_blind": tyne_blind_transfer(),
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
