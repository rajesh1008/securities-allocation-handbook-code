"""Independent verification script for Examination 3 (Chapters 11-15): Forth Bank & Clyde Mutual Retest.
Zero lab imports: verifies every LP, dual, MILP, collateral CTD, and multi-period ladder figure using
exact Fractions cross-checked against SciPy HiGHS MILP."""
from fractions import Fraction as F
import json
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp


def verify_forth_bank():
    # --- PART A & B: LP, Duals, Rounding Failure, True MILP ---
    # Budget: xA + xB <= 50; Duration: 2*xA + 7*xB <= 215; L1: xA >= 15; Cap: xB <= 30.
    # Yields: A = 4.40% (11/250), B = 6.20% (31/500).
    xB_lp = F(215 - 100, 5)  # 23
    xA_lp = F(50) - xB_lp    # 27
    assert (xA_lp, xB_lp) == (F(27), F(23))
    y_lp = xA_lp * F(44, 1000) + xB_lp * F(62, 1000)
    assert y_lp == F(2614, 1000)  # £2.614m/yr

    # Duals: lam_1 + 2*lam_2 = 0.044; lam_1 + 7*lam_2 = 0.062
    lam_dur = F(62 - 44, 5000)  # 0.0036
    lam_bud = F(44, 1000) - 2 * lam_dur  # 0.0368
    assert lam_dur == F(9, 2500)
    assert lam_bud == F(46, 1250)
    assert 50 * lam_bud + 215 * lam_dur == y_lp  # Complementary slackness

    # Nearest-integer rounding of (5.4, 4.6) lots -> (5, 5) = (£25m, £25m)
    dur_round = 2 * 25 + 7 * 25
    assert dur_round == 225 and dur_round > 215  # Breaches by 10 £m-yr

    # Naive floor repair (5, 4) = (£25m, £20m)
    y_floor = F(25) * F(44, 1000) + F(20) * F(62, 1000)
    assert y_floor == F(2340, 1000)

    # Exact exhaustive integer search over £5m lots
    best_milp = None
    for nA in range(11):
        for nB in range(7):
            xA, xB = 5 * nA, 5 * nB
            if xA + xB <= 50 and 2 * xA + 7 * xB <= 215 and xA >= 15 and xB <= 30:
                y = F(xA) * F(44, 1000) + F(xB) * F(62, 1000)
                if best_milp is None or y > best_milp[0]:
                    best_milp = (y, nA, nB, 2 * xA + 7 * xB)
    assert best_milp == (F(2560, 1000), 6, 4, 200)
    assert y_lp - best_milp[0] == F(54, 1000)       # Integrality gap £54,000/yr
    assert best_milp[0] - y_floor == F(220, 1000)   # Floor-repair loss £220,000/yr

    # Cross-check with SciPy MILP
    res = milp(
        c=np.array([-5 * 0.044, -5 * 0.062]),
        integrality=np.array([1, 1]),
        bounds=Bounds([0, 0], [10, 6]),
        constraints=LinearConstraint(np.array([[5, 5], [10, 35], [5, 0]]), [0, 0, 15], [50, 215, np.inf]),
    )
    assert res.status == 0
    assert [int(round(v)) for v in res.x] == [6, 4]
    assert abs(-res.fun - 2.56) < 1e-9

    # Discrete duration sensitivity (+9 £m-yr -> £0 gain; +10 £m-yr -> +£90,000/yr jump to (5,5))
    y_225 = F(25) * F(44, 1000) + F(25) * F(62, 1000)
    assert y_225 == F(2650, 1000)
    assert y_225 - best_milp[0] == F(90, 1000)

    # --- PART C: Collateral Reservation Ledger, Stale Lock & Bipartite CTD ---
    def solve_forth_ctd(f2_free_lots):
        best_obj = None
        tied = []
        for f1_cb in range(4):
            for f1_rp in range(4 - f1_cb):
                for f2_cb in range(f2_free_lots + 1):
                    for f2_rp in range(f2_free_lots + 1 - f2_cb):
                        for f3_rp in range(4):
                            cb = F(5) * (F(98, 100) * f1_cb + F(90, 100) * f2_cb)
                            rp = F(5) * (F(96, 100) * f1_rp + F(88, 100) * f2_rp + F(80, 100) * f3_rp)
                            if cb >= F(14) and rp >= F(15):
                                opp = F(5) * (
                                    F(41, 1000) * (f1_cb + f1_rp)
                                    + F(48, 1000) * (f2_cb + f2_rp)
                                    + F(58, 1000) * f3_rp
                                )
                                face = 5 * (f1_cb + f1_rp + f2_cb + f2_rp + f3_rp)
                                key = (opp, face)
                                rec = (opp, face, (f1_cb, f1_rp, f2_cb, f2_rp, f3_rp), cb, rp)
                                if best_obj is None or key < best_obj:
                                    best_obj = key
                                    tied = [rec]
                                elif key == best_obj:
                                    tied.append(rec)
        return tied

    strict_ties = solve_forth_ctd(2)
    rel_ties = solve_forth_ctd(4)
    assert strict_ties[0][0] == F(67, 40)  # £1.675m/yr
    assert rel_ties[0][0] == F(63, 40)     # £1.575m/yr
    assert strict_ties[0][0] - rel_ties[0][0] == F(1, 10)  # £100,000/yr stale-lock drag
    assert len(strict_ties) == 2  # (2,1,1,1,2) and (3,0,0,2,2) both optimal at £1.675m/yr
    assert len(rel_ties) == 2     # (2,1,1,3,0) and (3,0,0,4,0) both optimal at £1.575m/yr

    # --- PART D: Multi-Period Settlement Ladder (Day-3 Cliff + Examiner Change) ---
    flows = [F(4), F(-8), F(-36), F(38), F(4)]
    bal = F(28)
    cum = []
    for f in flows:
        bal += f
        cum.append(bal)
    assert cum == [F(32), F(24), F(-12), F(26), F(30)]
    assert cum[4] >= F(18)  # Day 5 looks healthy
    assert F(18) - cum[2] == F(30)  # Day-3 floor shortfall = £30.0m

    best_d = None
    for s1 in range(5):
        for r3 in range(6):
            cash_d3 = F(-12) + F(4925, 1000) * s1 + F(42, 10) * r3
            od3 = max(F(0), F(18) - cash_d3)
            cost = F(75, 1000) * s1 + (F(15, 10000) * r3 + (F(10, 1000) if r3 > 0 else F(0))) + F(55, 1000) * od3
            if best_d is None or cost < best_d[0]:
                best_d = (cost, s1, r3, od3, cash_d3 + od3)
    assert best_d == (F(1675, 10000), 2, 5, F(0), F(1885, 100))  # £167,500; sell 2, repo 5, OD 0, close £18.85m

    # Examiner Change (Day 2 morning: Day-3 haircut jumps 16% -> 24%, £3.80m/lot -> max £19.0m)
    cash_d3_chg = F(-12) + 2 * F(4925, 1000) + 5 * F(38, 10)
    assert cash_d3_chg == F(1685, 100)  # £16.85m pre-OD
    od_chg = F(18) - cash_d3_chg
    assert od_chg == F(23, 20)  # £1.15m
    od_cost_chg = od_chg * F(55, 1000)
    assert od_cost_chg == F(6325, 100000)  # £63,250
    total_chg = best_d[0] + od_cost_chg
    assert total_chg == F(23075, 100000)  # £230,750
    # Hindsight 3-lot sale on Day 1 would have cost 3*75k + 17.5k = £242,500 (£11,750 more!)
    hindsight_3_lots = 3 * F(75, 1000) + F(175, 10000)
    assert hindsight_3_lots == F(2425, 10000)
    assert hindsight_3_lots - total_chg == F(1175, 100000)  # £11,750

    return {
        "forth_lp_yield_m": float(y_lp),
        "forth_milp_yield_m": float(best_milp[0]),
        "forth_integrality_gap_gbp": 54000,
        "forth_floor_loss_gbp": 220000,
        "forth_ctd_strict_m": float(strict_ties[0][0]),
        "forth_ctd_released_m": float(rel_ties[0][0]),
        "forth_stale_drag_gbp": 100000,
        "forth_ladder_cost_gbp": 167500,
        "forth_change_od_m": float(od_chg),
        "forth_change_total_gbp": 230750,
    }


def verify_clyde_mutual():
    # --- RETEST PART A & B: LP, Duals, Rounding Failure, True MILP ---
    # Budget: xM + xN <= 40; Duration: 1.5*xM + 6.5*xN <= 150; L1: xM >= 10; Cap: xN <= 25.
    xN_lp = F(150 - 60, 5)  # 18
    xM_lp = F(40) - xN_lp   # 22
    assert (xM_lp, xN_lp) == (F(22), F(18))
    y_lp = xM_lp * F(42, 1000) + xN_lp * F(58, 1000)
    assert y_lp == F(1968, 1000)  # £1.968m/yr

    lam_dur = F(58 - 42, 5000)  # 0.0032
    lam_bud = F(42, 1000) - F(3, 2) * lam_dur  # 0.0372
    assert lam_dur == F(4, 1250)
    assert lam_bud == F(93, 2500)
    assert 40 * lam_bud + 150 * lam_dur == y_lp

    # Nearest rounding (4, 4) = (£20m, £20m) -> duration 160 > 150 (breach by 10)
    assert F(3, 2) * 20 + F(13, 2) * 20 == F(160)
    # Floor repair (4, 3) = (£20m, £15m) -> £1.710m/yr
    y_floor = F(20) * F(42, 1000) + F(15) * F(58, 1000)
    assert y_floor == F(1710, 1000)

    # True MILP (5, 3) = (£25m, £15m) -> duration 135 <= 150, yield £1.920m/yr
    best_milp = None
    for nM in range(9):
        for nN in range(6):
            xM, xN = 5 * nM, 5 * nN
            if xM + xN <= 40 and F(3, 2) * xM + F(13, 2) * xN <= 150 and xM >= 10 and xN <= 25:
                y = F(xM) * F(42, 1000) + F(xN) * F(58, 1000)
                if best_milp is None or y > best_milp[0]:
                    best_milp = (y, nM, nN, F(3, 2) * xM + F(13, 2) * xN)
    assert best_milp == (F(1920, 1000), 5, 3, F(135))
    assert y_lp - best_milp[0] == F(48, 1000)
    assert best_milp[0] - y_floor == F(210, 1000)

    # --- RETEST PART C: Collateral Reservation Ledger & CTD ---
    def solve_clyde_ctd(c2_free_lots):
        best = None
        for c1_cb in range(3):
            for c1_rp in range(3 - c1_cb):
                for c2_cb in range(c2_free_lots + 1):
                    for c2_rp in range(c2_free_lots + 1 - c2_cb):
                        for c3_rp in range(4):
                            cb = F(5) * (F(98, 100) * c1_cb + F(92, 100) * c2_cb)
                            rp = F(5) * (F(96, 100) * c1_rp + F(90, 100) * c2_rp + F(80, 100) * c3_rp)
                            if cb >= F(135, 10) and rp >= F(13):
                                opp = F(5) * (
                                    F(40, 1000) * (c1_cb + c1_rp)
                                    + F(46, 1000) * (c2_cb + c2_rp)
                                    + F(56, 1000) * c3_rp
                                )
                                face = 5 * (c1_cb + c1_rp + c2_cb + c2_rp + c3_rp)
                                cand = (opp, face, (c1_cb, c1_rp, c2_cb, c2_rp, c3_rp), cb, rp)
                                if best is None or (cand[0], cand[1]) < (best[0], best[1]):
                                    best = cand
        return best

    c_strict = solve_clyde_ctd(3)
    c_rel = solve_clyde_ctd(4)
    assert c_strict[0] == F(137, 100)  # £1.370m/yr
    assert c_rel[0] == F(33, 25)       # £1.320m/yr
    assert c_strict[0] - c_rel[0] == F(50, 1000)  # £50,000/yr stale-lock drag

    # --- RETEST PART D: Multi-Period Settlement Ladder + Day-2 Haircut Change ---
    flows = [F(2), F(-6), F(-30), F(32), F(4)]
    bal = F(24)
    cum = []
    for f in flows:
        bal += f
        cum.append(bal)
    assert cum == [F(26), F(20), F(-10), F(22), F(26)]
    assert F(16) - cum[2] == F(26)  # £26.0m Day-3 shortfall

    best_d = None
    for s1 in range(5):
        for r3 in range(5):
            cash_d3 = F(-10) + F(49, 10) * s1 + F(425, 100) * r3
            od3 = max(F(0), F(16) - cash_d3)
            cost = F(100, 1000) * s1 + (F(15, 10000) * r3 + (F(9, 1000) if r3 > 0 else F(0))) + F(50, 1000) * od3
            if best_d is None or cost < best_d[0]:
                best_d = (cost, s1, r3, od3, cash_d3 + od3)
    assert best_d == (F(215, 1000), 2, 4, F(0), F(168, 10))  # £215,000; sell 2, repo 4, OD 0, close £16.80m

    # Retest Change (Day 2 morning: Day-3 haircut jumps 15% -> 25%, £3.75m/lot -> max £15.0m)
    cash_d3_chg = F(-10) + 2 * F(49, 10) + 4 * F(375, 100)
    assert cash_d3_chg == F(148, 10)  # £14.80m
    od_chg = F(16) - cash_d3_chg
    assert od_chg == F(6, 5)  # £1.20m
    total_chg = best_d[0] + od_chg * F(50, 1000)
    assert total_chg == F(275, 1000)  # £275,000

    return {
        "clyde_lp_yield_m": float(y_lp),
        "clyde_milp_yield_m": float(best_milp[0]),
        "clyde_integrality_gap_gbp": 48000,
        "clyde_floor_loss_gbp": 210000,
        "clyde_ctd_strict_m": float(c_strict[0]),
        "clyde_ctd_released_m": float(c_rel[0]),
        "clyde_stale_drag_gbp": 50000,
        "clyde_ladder_cost_gbp": 215000,
        "clyde_change_od_m": float(od_chg),
        "clyde_change_total_gbp": 275000,
    }


if __name__ == "__main__":
    out = {
        "forth_bank": verify_forth_bank(),
        "clyde_mutual": verify_clyde_mutual(),
    }
    print(json.dumps(out, indent=2))
