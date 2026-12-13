"""Chapter 14 Collateral and Encumbrance lab: SQLite reservation ledger, double-pledge
detection, stale-reservation blocking, cheapest-to-deliver (CTD) MILP collateral
assignment with venue-specific haircuts, atomic substitution workflow, and Solway blind case.
All data are synthetic teaching fixtures."""
from fractions import Fraction as F
import json
import sqlite3
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp


def seed_ledger():
    """Create normalised SQLite reservation ledger tracking FREE, RESERVED, PLEDGED buckets."""
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE lots (
            lot_id TEXT PRIMARY KEY,
            owner_id TEXT NOT NULL,
            isin TEXT NOT NULL,
            currency TEXT NOT NULL,
            face_m INTEGER NOT NULL CHECK(face_m > 0),
            dirty_price_num INTEGER NOT NULL,
            dirty_price_den INTEGER NOT NULL,
            yield_bp INTEGER NOT NULL,
            hqla_level TEXT NOT NULL
        );
        CREATE TABLE encumbrances (
            enc_id TEXT PRIMARY KEY,
            lot_id TEXT NOT NULL REFERENCES lots(lot_id),
            claimant TEXT NOT NULL,
            state TEXT NOT NULL CHECK(state IN ('RESERVED', 'PLEDGED', 'RELEASED', 'EXPIRED')),
            qty_m INTEGER NOT NULL CHECK(qty_m > 0),
            created_at TEXT NOT NULL,
            expires_at TEXT,
            released_at TEXT
        );
    """)
    lots = [
        ("L01", "ALDER_UK", "UKG-2029", "GBP", 20, 100, 100, 420, "L1"),
        ("L02", "ALDER_UK", "UKG-2031", "GBP", 25, 98, 100, 460, "L1"),
        ("L03", "ALDER_UK", "COV-2030", "GBP", 30, 101, 100, 520, "L2A"),
        ("L04", "ALDER_UK", "CORP-2028", "GBP", 20, 99, 100, 590, "L2B"),
        ("L05", "SOUND_EU", "BUND-2030", "EUR", 25, 100, 100, 310, "L1"),
    ]
    db.executemany("INSERT INTO lots VALUES (?,?,?,?,?,?,?,?,?)", lots)
    # L04 (highest yield 5.90%!) is ALREADY PLEDGED to CCP_MARGIN (thought experiment!)
    # L02 has a STALE RESERVATION (expires_at 08:30, now 08:45, NOT YET EXPLICITLY RELEASED!)
    encs = [
        ("E01", "L04", "CCP_MARGIN", "PLEDGED", 20, "2026-12-14T07:15:00Z", None, None),
        ("E02", "L02", "REPO_DESK_A", "RESERVED", 15, "2026-12-14T08:00:00Z", "2026-12-14T08:30:00Z", None),
    ]
    db.executemany("INSERT INTO encumbrances VALUES (?,?,?,?,?,?,?,?)", encs)
    return db


def lot_availability(db, lot_id, resolve_stale=False):
    """Compute exact FREE, RESERVED, PLEDGED face amounts for one lot.
    CRITICAL RULE: A stale reservation (past expires_at, state='RESERVED', released_at IS NULL)
    STILL BLOCKS availability until an explicit release/expiry confirmation record is posted!"""
    face = db.execute("SELECT face_m FROM lots WHERE lot_id=?", (lot_id,)).fetchone()[0]
    rows = db.execute("SELECT enc_id, claimant, state, qty_m, expires_at FROM encumbrances WHERE lot_id=?", (lot_id,)).fetchall()
    pledged = sum(r[3] for r in rows if r[2] == "PLEDGED")
    if resolve_stale:
        reserved = sum(r[3] for r in rows if r[2] == "RESERVED" and r[4] is None)
    else:
        reserved = sum(r[3] for r in rows if r[2] == "RESERVED")
    free = face - pledged - reserved
    assert free >= 0, f"Over-encumbered lot {lot_id}: face={face}, pledged={pledged}, reserved={reserved}"
    return {"lot_id": lot_id, "face_m": face, "pledged_m": pledged, "reserved_m": reserved, "free_m": free}


def attempt_claim(db, enc_id, lot_id, claimant, qty_m, state, ts):
    """Attempt to reserve or pledge qty_m of lot_id. Rejects any double-pledge or stale-overlap."""
    avail = lot_availability(db, lot_id, resolve_stale=False)
    if qty_m > avail["free_m"]:
        return {
            "accepted": False,
            "reason": f"INSUFFICIENT_FREE_COLLATERAL: requested={qty_m}m, free={avail['free_m']}m, reserved={avail['reserved_m']}m, pledged={avail['pledged_m']}m",
            "lot_state": avail,
        }
    db.execute(
        "INSERT INTO encumbrances VALUES (?,?,?,?,?,?,NULL,NULL)",
        (enc_id, lot_id, claimant, state, qty_m, ts),
    )
    return {"accepted": True, "enc_id": enc_id, "lot_state": lot_availability(db, lot_id)}


def atomic_substitution(db, old_enc_id, new_lot_id, new_enc_id, qty_m, ts):
    """Perform safe collateral substitution: NEVER release old pledge before replacement is locked!
    Step 1: Verify replacement lot has sufficient free_m.
    Step 2: Lock replacement lot as PLEDGED.
    Step 3: Only after replacement lock succeeds, mark old encumbrance RELEASED."""
    old = db.execute("SELECT lot_id, claimant, state, qty_m FROM encumbrances WHERE enc_id=?", (old_enc_id,)).fetchone()
    if old is None or old[2] != "PLEDGED":
        return {"substituted": False, "reason": "OLD_PLEDGE_NOT_ACTIVE"}
    avail = lot_availability(db, new_lot_id, resolve_stale=False)
    if qty_m > avail["free_m"]:
        return {"substituted": False, "reason": f"REPLACEMENT_UNAVAILABLE: free={avail['free_m']}m < {qty_m}m"}
    with db:
        db.execute("INSERT INTO encumbrances VALUES (?,?,?,?,?,?,NULL,NULL)",
                   (new_enc_id, new_lot_id, old[1], "PLEDGED", qty_m, ts))
        db.execute("UPDATE encumbrances SET state='RELEASED', released_at=? WHERE enc_id=?", (ts, old_enc_id))
    return {
        "substituted": True,
        "released_lot": lot_availability(db, old[0]),
        "pledged_lot": lot_availability(db, new_lot_id),
    }


def ctd_collateral_milp(include_pledged_l04=False, stale_resolved=False):
    """Cheapest-to-Deliver (CTD) Collateral Assignment MILP across 2 exclusive venues at Alder UK.
    Objective: minimise opportunity cost (yield_bp / 10000 * assigned_m) + haircut drag,
    equivalently maximise retained yield on unpledged inventory while meeting:
    - Venue 1 (Central Bank Intraday): post-haircut value >= £18.0m (accepts L1, L2A ONLY; L2B ineligible!)
    - Venue 2 (Bilateral Repo Margin): post-haircut value >= £22.0m (accepts L1, L2A, L2B)
    Haircuts (synthetic):
      L01 (UKG-2029, L1, dirty 1.00, 4.20%, free 20): CB 2%, Repo 3%
      L02 (UKG-2031, L1, dirty 0.98, 4.60%, face 25, stale res 15 -> free 10 or 25): CB 3%, Repo 4%
      L03 (COV-2030, L2A, dirty 1.01, 5.20%, free 30): CB 8%, Repo 10%
      L04 (CORP-2028, L2B, dirty 0.99, 5.90%, ALREADY PLEDGED -> free 0 unless defect): CB INELIGIBLE (0%), Repo 20%
    Discrete step: £5m blocks per assignment!"""
    db = seed_ledger()
    lots_meta = [
        # (id, dirty, yield_rate, free_m, cb_net_factor, repo_net_factor)
        ("L01", 1.00, 0.042, lot_availability(db, "L01", stale_resolved)["free_m"], 1.00 * 0.98, 1.00 * 0.97),
        ("L02", 0.98, 0.046, lot_availability(db, "L02", stale_resolved)["free_m"], 0.98 * 0.97, 0.98 * 0.96),
        ("L03", 1.01, 0.052, lot_availability(db, "L03", stale_resolved)["free_m"], 1.01 * 0.92, 1.01 * 0.90),
        ("L04", 0.99, 0.059, 20 if include_pledged_l04 else lot_availability(db, "L04", stale_resolved)["free_m"], 0.0, 0.99 * 0.80),
    ]
    # Variables: for each lot i in 0..3: n_cb_i (£5m blocks to CB), n_repo_i (£5m blocks to Repo)
    # Minimise opportunity cost of encumbering high-yield / high-value lots:
    # Cost per £5m block assigned = 5 * dirty * yield_rate (prefer pledging LOWER-yield/cheaper collateral first!)
    # Wait: if CB/Repo pays no rebate for higher yield, assigning lower-yield lots keeps higher-yield lots free for sale/unencumbered use!
    # Also assign a tiny tie-breaker on face consumed (0.0001) to minimise excess over-collateralisation!
    c = []
    ub = []
    for _, dirty, yld, free_m, cb_f, repo_f in lots_meta:
        c.append(5.0 * dirty * yld + 0.0001)   # CB block cost
        c.append(5.0 * dirty * yld + 0.0001)   # Repo block cost
        max_blk = free_m // 5
        ub.append(max_blk if cb_f > 0 else 0)
        ub.append(max_blk if repo_f > 0 else 0)
    c = np.array(c)
    # Constraints:
    # 0..3: mutual exclusivity per lot: 5*(n_cb_i + n_repo_i) <= free_m_i
    # 4: CB requirement: sum_i 5*cb_f_i*n_cb_i >= 18.0
    # 5: Repo requirement: sum_i 5*repo_f_i*n_repo_i >= 22.0
    rows = []
    lbs = []
    ubs = []
    for i, (_, _, _, free_m, _, _) in enumerate(lots_meta):
        row = [0.0] * 8
        row[2 * i] = 5.0
        row[2 * i + 1] = 5.0
        rows.append(row)
        lbs.append(-np.inf)
        ubs.append(float(free_m))
    rows.append([5.0 * lots_meta[i // 2][4] if i % 2 == 0 else 0.0 for i in range(8)])
    lbs.append(18.0)
    ubs.append(np.inf)
    rows.append([5.0 * lots_meta[i // 2][5] if i % 2 == 1 else 0.0 for i in range(8)])
    lbs.append(22.0)
    ubs.append(np.inf)

    res = milp(
        c=c,
        integrality=np.ones(8),
        bounds=Bounds(np.zeros(8), np.array(ub, dtype=float)),
        constraints=LinearConstraint(np.array(rows), np.array(lbs), np.array(ubs)),
    )
    assign = {}
    cb_val = 0.0
    repo_val = 0.0
    tot_face = 0
    for i, (lid, dirty, yld, free_m, cb_f, repo_f) in enumerate(lots_meta):
        nc = int(round(res.x[2 * i]))
        nr = int(round(res.x[2 * i + 1]))
        assert 5 * (nc + nr) <= free_m
        assign[lid] = {"cb_face_m": 5 * nc, "repo_face_m": 5 * nr, "remaining_free_m": free_m - 5 * (nc + nr)}
        cb_val += 5 * cb_f * nc
        repo_val += 5 * repo_f * nr
        tot_face += 5 * (nc + nr)
    return {
        "include_pledged_l04": include_pledged_l04,
        "stale_resolved": stale_resolved,
        "status": int(res.status),
        "assignments": assign,
        "cb_post_haircut_m": round(cb_val, 4),
        "repo_post_haircut_m": round(repo_val, 4),
        "total_face_pledged_m": tot_face,
        "opp_cost_m_yr": round(float(res.fun - 0.0001 * (tot_face / 5)), 6),
    }


def solway_blind_transfer():
    """Solway Bank blind transfer (answer withheld from lab/solway15.md):
    3 UK lots in £5m blocks:
      S1 (Gilt, L1, dirty 1.00, 4.0%, free 15m): CB haircut 2% (net 0.98), CCP haircut 4% (net 0.96)
      S2 (Agency, L2A, dirty 1.00, 4.7%, free 20m): CB haircut 10% (net 0.90), CCP haircut 12% (net 0.88)
      S3 (Corp, L2B, dirty 1.00, 5.5%, face 15m, stale reservation 10m -> free 5m): CB INELIGIBLE, CCP haircut 20% (net 0.80)
    Demands: CB >= £14.0m post-haircut, CCP >= £16.0m post-haircut. Minimise pledged annual yield cost!"""
    # Brute-force exact Fraction oracle
    meta = [
        ("S1", F(40, 1000), 3, F(98, 100), F(96, 100)),
        ("S2", F(47, 1000), 4, F(90, 100), F(88, 100)),
        ("S3", F(55, 1000), 1, F(0), F(80, 100)),
    ]
    best = None
    for c1 in range(4):
        for p1 in range(4 - c1):
            for c2 in range(5):
                for p2 in range(5 - c2):
                    for p3 in range(2):  # S3 CB ineligible
                        cb = 5 * (c1 * meta[0][3] + c2 * meta[1][3])
                        ccp = 5 * (p1 * meta[0][4] + p2 * meta[1][4] + p3 * meta[2][4])
                        if cb >= 14 and ccp >= 16:
                            cost = 5 * ((c1 + p1) * meta[0][1] + (c2 + p2) * meta[1][1] + p3 * meta[2][1])
                            tot_f = 5 * (c1 + p1 + c2 + p2 + p3)
                            key = (cost, tot_f)
                            if best is None or key < best[0]:
                                best = (key, (5 * c1, 5 * p1), (5 * c2, 5 * p2), (0, 5 * p3), cb, ccp)
    return {
        "S1_cb_ccp": best[1], "S2_cb_ccp": best[2], "S3_cb_ccp": best[3],
        "cb_post_haircut_m": str(best[4]), "ccp_post_haircut_m": str(best[5]),
        "opp_cost_m_yr": str(best[0][0]), "total_face_m": best[0][1],
    }


def report():
    db = seed_ledger()
    inv_before = {lid: lot_availability(db, lid) for lid in ["L01", "L02", "L03", "L04", "L05"]}
    # Investigation 2: Two business units claim same lot L01 (£20m free)
    claim_bu1 = attempt_claim(db, "E03", "L01", "LIQUIDITY_BUFFER", 15, "RESERVED", "2026-12-14T08:45:00Z")
    claim_bu2_double = attempt_claim(db, "E04", "L01", "REPO_DESK_B", 10, "PLEDGED", "2026-12-14T08:46:00Z")
    # Stale reservation on L02 (15m reserved, expired 08:30, NOT released -> only 10m free!)
    claim_stale_blocked = attempt_claim(db, "E05", "L02", "TREASURY_OPS", 15, "PLEDGED", "2026-12-14T08:47:00Z")
    # Atomic substitution on L04 (pledged 20m to CCP_MARGIN -> substitute with L03 20m, freeing L04!)
    sub_result = atomic_substitution(db, "E01", "L03", "E06", 20, "2026-12-14T08:50:00Z")
    return {
        "inventory_opening": inv_before,
        "claim_bu1_ok": claim_bu1,
        "claim_bu2_double_rejected": claim_bu2_double,
        "claim_stale_blocked": claim_stale_blocked,
        "atomic_substitution": sub_result,
        "ctd_strict_stale_locked": ctd_collateral_milp(include_pledged_l04=False, stale_resolved=False),
        "ctd_after_stale_release": ctd_collateral_milp(include_pledged_l04=False, stale_resolved=True),
        "solway_blind": solway_blind_transfer(),
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
