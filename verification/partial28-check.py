#!/usr/bin/env python3
"""Independent verification replay script for Chapter 28:
1. Golden parity and exact Fraction recomputation for ch28_partial_settlement_replay()
   (opening=50, order=20, settled_bond=12, failed_pending=8, ledger_cash=38,
   reserved_pending_cash=8, true_spendable_cash=30).
2. Exact conservation identity:
   settled_bond + reserved_pending_cash + true_spendable_cash == opening_cash (12 + 8 + 30 == 50),
   plus post-resolution conservation under MT548 CAND cancellation and MT545 SETT delivery finality.
3. Exact rational verification of Chapter 28.6 intraday overdraft cascade economics,
   Chapter 28.7 Willow Building Society free-reserve shock and CSDR daily cash penalties,
   and Chapter 28.9 canonical SHA-256 three-vector optimisation manifest hashes."""
from fractions import Fraction as F
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lab"))
import part6_capstone as cap


def canonical_manifest_hash(manifest: dict) -> str:
    """Exact Chapter 21 canonical JSON + SHA-256 manifest digest."""
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


# 1. Load golden evidence fixture and verify exact parity with lab/part6_capstone.py
evidence_path = ROOT / "evidence" / "part6_capstone.json"
evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
golden = evidence["ch28_partial"]

lab_out = cap.ch28_partial_settlement_replay()
assert lab_out == golden, f"Golden parity mismatch: {lab_out} != {golden}"

# 2. Exact Fraction recomputation of Chapter 28 partial settlement replay
opening_cash = F(50)
order_qty = F(20)
settled_bond = F(12)
failed_pending = order_qty - settled_bond
trade_date_cash = opening_cash - order_qty
ledger_cash = opening_cash - settled_bond
reserved_pending_cash = failed_pending
true_spendable_cash = ledger_cash - reserved_pending_cash

assert opening_cash == F(50)
assert order_qty == F(20) and lab_out["trade_date_bond_m"] == 20
assert settled_bond == F(12) and lab_out["settlement_date_bond_m"] == 12
assert failed_pending == F(8) and lab_out["failed_pending_bond_m"] == 8
assert trade_date_cash == F(30) and lab_out["trade_date_cash_m"] == 30
assert ledger_cash == F(38) and lab_out["settlement_date_ledger_cash_m"] == 38
assert reserved_pending_cash == F(8) and lab_out["reserved_pending_cash_commitment_m"] == 8
assert true_spendable_cash == F(30) and lab_out["true_spendable_free_cash_m"] == 30

# 3. Exact conservation identities across all states
# T+2 partial-fail state: settled_bond (12) + reserved_pending_cash (8) + true_spendable_cash (30) == 50
assert settled_bond + reserved_pending_cash + true_spendable_cash == opening_cash
# Naive ledger sum also equals 50 (12 + 38 == 50), explaining why ledger balance checks miss the £8m trap
assert settled_bond + ledger_cash == opening_cash
# Trade-date sum equals 50 (20 + 30 == 50)
assert order_qty + trade_date_cash == opening_cash

# Terminal Resolution A: Bilateral CSD cancellation confirmation (MT548 CAND)
cand_settled_bond = settled_bond  # 12
cand_reserved_cash = F(0)
cand_spendable_cash = ledger_cash  # 38 (now legally released!)
assert cand_settled_bond + cand_reserved_cash + cand_spendable_cash == opening_cash

# Terminal Resolution B: Late full delivery finality (MT545 SETT at T+3 14:40)
sett_settled_bond = settled_bond + failed_pending  # 20
sett_reserved_cash = F(0)
sett_ledger_cash = ledger_cash - failed_pending  # 30
sett_spendable_cash = sett_ledger_cash - sett_reserved_cash  # 30 (unchanged!)
assert sett_settled_bond == F(20)
assert sett_ledger_cash == F(30)
assert sett_spendable_cash == true_spendable_cash == F(30)
assert sett_settled_bond + sett_reserved_cash + sett_spendable_cash == opening_cash

# 4. Lesson 28.6: Intraday overdraft cascade economics (re-spending £38m instead of £30m on T+2)
# Desk chases +300 bps (3.00% p.a.) carry spread on the phantom £8m for 1 day (ACT/365)
re_spent_cash_m = ledger_cash  # £38m
overdraft_principal_gbp = F(8_000_000)
carry_spread = F(3, 100)  # 3.00% p.a. (5.0% bond vs 2.0% cash)
one_day_carry_chased_gbp = overdraft_principal_gbp * carry_spread / F(365)
assert one_day_carry_chased_gbp == F(48000, 73)  # ~£657.53

# T+3 14:40 unexpected £8m delivery hits £0m free RTGS cash -> -£8m intraday overdraft breach
t3_pre_delivery_cash_m = ledger_cash - re_spent_cash_m  # 0
t3_post_delivery_rtgs_m = t3_pre_delivery_cash_m - failed_pending  # -8
assert t3_pre_delivery_cash_m == F(0)
assert t3_post_delivery_rtgs_m == F(-8)

# Cost comparison:
# (a) Emergency overnight central-bank standing facility / penalty overdraft at +200 bps spread (7.00% vs 5.00%)
penalty_rate_gross = F(7, 100)
penalty_spread = F(2, 100)
one_day_penalty_gross_gbp = overdraft_principal_gbp * penalty_rate_gross / F(365)
one_day_penalty_spread_gbp = overdraft_principal_gbp * penalty_spread / F(365)
assert one_day_penalty_gross_gbp == F(112000, 73)  # ~£1,534.25
assert one_day_penalty_spread_gbp == F(32000, 73)  # ~£438.36

# (b) Distressed late-day liquidation (14:50 UTC) across 35 bps total bid-ask + forced slippage
distressed_slippage = F(35, 10000)  # 35 bps
distressed_loss_gbp = overdraft_principal_gbp * distressed_slippage
assert distressed_loss_gbp == F(28000)  # £28,000 exact
loss_to_carry_multiple = distressed_loss_gbp / one_day_carry_chased_gbp
assert loss_to_carry_multiple == F(2555, 60) == F(511, 12)  # 42.5833x

# (c) CSDR daily cash penalties on €8.0m / £8.0m equivalent lack-of-cash (LACK) fail
csdr_sov_rate = F(1, 100000)   # 0.10 bps/day (sovereign bonds)
csdr_corp_rate = F(2, 100000)  # 0.20 bps/day (corporate & covered bonds)
csdr_sov_daily = overdraft_principal_gbp * csdr_sov_rate
csdr_corp_daily = overdraft_principal_gbp * csdr_corp_rate
assert csdr_sov_daily == F(80)
assert csdr_corp_daily == F(160)
assert csdr_sov_daily * 4 == F(320)
assert csdr_corp_daily * 4 == F(640)

# 5. Lesson 28.7: Cross-entity free-reserve shock comparison
# Alder UK: £8m overdraft vs £30m true spendable cash (4/15 = 26.67%) and vs £50m opening cash (4/25 = 16.00%)
alder_overdraft_pct_spendable = failed_pending / true_spendable_cash
alder_overdraft_pct_opening = failed_pending / opening_cash
assert alder_overdraft_pct_spendable == F(4, 15)
assert alder_overdraft_pct_opening == F(4, 25)

# Willow Building Society (Ch 1 fixture: £40m pot, £30m opening cash, £12m cash floor, £8m 10:00 member outflow
# -> £22m cash after withdrawal, £10m free cash reserve above £12m floor; under a £20m cash / £12m floor state, £8m free reserve)
willow_post_withdrawal_free_reserve = F(10)  # £22m - £12m floor
willow_shock_pct_10m = failed_pending / willow_post_withdrawal_free_reserve  # 8/10 = 80.00%
willow_tight_free_reserve = F(8)  # £20m - £12m floor
willow_shock_pct_8m = failed_pending / willow_tight_free_reserve  # 8/8 = 100.00%
assert willow_shock_pct_10m == F(4, 5)
assert willow_shock_pct_8m == F(1)

# 6. Lesson 28.9: Canonical three-vector SHA-256 optimisation manifests (Chapter 21 contract)
manifest_t2_partial = {
    "as_of_date": "2026-12-16",
    "entity": "ALDER_UK",
    "ledger_cash_m": "38",
    "opening_cash_m": "50",
    "pending_buy_cash_m": "8",
    "pending_in_bond_not_hqla_m": "8",
    "settled_free_bond_m": "12",
    "true_spendable_cash_m": "30",
}
manifest_t3_cand = {
    "as_of_date": "2026-12-17",
    "entity": "ALDER_UK",
    "ledger_cash_m": "38",
    "opening_cash_m": "50",
    "pending_buy_cash_m": "0",
    "pending_in_bond_not_hqla_m": "0",
    "settled_free_bond_m": "12",
    "true_spendable_cash_m": "38",
}
manifest_t3_sett = {
    "as_of_date": "2026-12-17",
    "entity": "ALDER_UK",
    "ledger_cash_m": "30",
    "opening_cash_m": "50",
    "pending_buy_cash_m": "0",
    "pending_in_bond_not_hqla_m": "0",
    "settled_free_bond_m": "20",
    "true_spendable_cash_m": "30",
}

h_t2_partial = canonical_manifest_hash(manifest_t2_partial)
h_t3_cand = canonical_manifest_hash(manifest_t3_cand)
h_t3_sett = canonical_manifest_hash(manifest_t3_sett)
assert len({h_t2_partial, h_t3_cand, h_t3_sett}) == 3

# Verify exact manifest conservation invariants on all three states
for name, m in [("t2_partial", manifest_t2_partial), ("t3_cand", manifest_t3_cand), ("t3_sett", manifest_t3_sett)]:
    sb = F(m["settled_free_bond_m"])
    lc = F(m["ledger_cash_m"])
    pbc = F(m["pending_buy_cash_m"])
    tsc = F(m["true_spendable_cash_m"])
    oc = F(m["opening_cash_m"])
    assert tsc == lc - pbc, f"{name}: true_spendable_cash != ledger_cash - pending_buy_cash"
    assert sb + pbc + tsc == oc, f"{name}: conservation failed"

summary = {
    "opening_cash_m": str(opening_cash),
    "order_qty_m": str(order_qty),
    "settled_bond_m": str(settled_bond),
    "failed_pending_bond_m": str(failed_pending),
    "trade_date_cash_m": str(trade_date_cash),
    "ledger_cash_m": str(ledger_cash),
    "reserved_pending_cash_m": str(reserved_pending_cash),
    "true_spendable_cash_m": str(true_spendable_cash),
    "conservation_check": f"{settled_bond} + {reserved_pending_cash} + {true_spendable_cash} == {opening_cash}",
    "one_day_carry_chased_gbp_exact": str(one_day_carry_chased_gbp),
    "one_day_carry_chased_gbp": round(float(one_day_carry_chased_gbp), 2),
    "one_day_penalty_gross_gbp": round(float(one_day_penalty_gross_gbp), 2),
    "one_day_penalty_spread_gbp": round(float(one_day_penalty_spread_gbp), 2),
    "distressed_35bps_loss_gbp": int(distressed_loss_gbp),
    "loss_to_carry_multiple_exact": str(loss_to_carry_multiple),
    "loss_to_carry_multiple": round(float(loss_to_carry_multiple), 2),
    "csdr_sov_daily_penalty": int(csdr_sov_daily),
    "csdr_corp_daily_penalty": int(csdr_corp_daily),
    "alder_overdraft_pct_spendable": round(float(alder_overdraft_pct_spendable) * 100, 2),
    "alder_overdraft_pct_opening": round(float(alder_overdraft_pct_opening) * 100, 2),
    "willow_overdraft_pct_10m_free_reserve": round(float(willow_shock_pct_10m) * 100, 2),
    "willow_overdraft_pct_8m_free_reserve": round(float(willow_shock_pct_8m) * 100, 2),
    "manifest_hash_t2_partial": h_t2_partial,
    "manifest_hash_t3_cand": h_t3_cand,
    "manifest_hash_t3_sett": h_t3_sett,
}
print(json.dumps(summary, indent=2))
print("PASS: partial28-check")
