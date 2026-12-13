#!/usr/bin/env python3
"""Independent verification replay script for Chapter 26 (ch26_price_up_haircut_up_paradox:
exact Fraction arithmetic for base/stressed gross MV, net monetisable proceeds after
25 bps settlement friction, paradox liquidity drop, post-£12m collateral call buffer,
exact face consumed by the £12m pledge call, break-even haircut threshold, and golden
evidence parity)."""
from fractions import Fraction as F
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lab"))
import part6_capstone as cap

# 1. Load golden evidence fixture for cross-check
evidence_path = ROOT / "evidence" / "part6_capstone.json"
evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
golden = evidence["ch26_paradox"]

# 2. Run laboratory model and verify exact parity with golden JSON
lab_out = cap.ch26_price_up_haircut_up_paradox()
assert lab_out == golden, f"Golden parity mismatch: {lab_out} != {golden}"

# 3. Independent exact Fraction recomputation
face = F(40)
fee_rate = F(25, 10000)  # 25 bps (0.25%) settlement fee on gross post-haircut proceeds

base_price = F(100, 100)
base_haircut = F(10, 100)
base_advance = 1 - base_haircut  # 9/10

stressed_price = F(103, 100)
stressed_haircut = F(25, 100)
stressed_advance = 1 - stressed_haircut  # 3/4

collateral_call = F(12)

base_gross = face * base_price
base_net = base_gross * base_advance * (1 - fee_rate)

stressed_gross = face * stressed_price
stressed_net = stressed_gross * stressed_advance * (1 - fee_rate)

paradox_drop = stressed_net - base_net
post_12m_call = stressed_net - collateral_call

# 4. Assert exact Fraction identities
assert base_gross == F(40), f"Expected base_gross=40, got {base_gross}"
assert base_net == F(3591, 100), f"Expected base_net=3591/100 (35.91), got {base_net}"
assert stressed_gross == F(206, 5), f"Expected stressed_gross=206/5 (41.2), got {stressed_gross}"
assert stressed_net == F(123291, 4000), f"Expected stressed_net=123291/4000 (30.82275), got {stressed_net}"
assert paradox_drop == F(-20349, 4000), f"Expected drop=-20349/4000 (-5.08725), got {paradox_drop}"
assert post_12m_call == F(75291, 4000), f"Expected post_12m_call=75291/4000 (18.82275), got {post_12m_call}"

# Verify rounded values match laboratory output exactly
assert lab_out["face_m"] == str(face) == "40"
assert lab_out["base_gross_mv"] == str(base_gross) == "40"
assert lab_out["base_net_monetisable_m"] == round(float(base_net), 4) == 35.91
assert lab_out["stressed_gross_mv"] == str(stressed_gross) == "206/5"
assert lab_out["stressed_net_monetisable_m"] == round(float(stressed_net), 4) == 30.8227
assert lab_out["paradox_liquidity_drop_m"] == round(float(paradox_drop), 4) == -5.0873
assert lab_out["post_12m_collateral_call_m"] == round(float(post_12m_call), 4) == 18.8227

# 5. Verify exact face value consumed by the £12m collateral call under stressed advance rate
effective_pledge_advance = stressed_price * stressed_advance  # 103/100 * 3/4 = 309/400 = 0.7725
assert effective_pledge_advance == F(309, 400)

face_consumed_by_call = collateral_call / effective_pledge_advance
assert face_consumed_by_call == F(1600, 103), (
    f"Expected face_consumed=1600/103, got {face_consumed_by_call}"
)
assert round(float(face_consumed_by_call), 4) == 15.534

remaining_unpledged_face = face - face_consumed_by_call
assert remaining_unpledged_face == F(2520, 103)
assert round(float(remaining_unpledged_face), 4) == 24.466

# Verify exact parity check: pledging 1600/103 face at 1.03 price and 25% haircut covers £12m exactly
assert face_consumed_by_call * stressed_price * stressed_advance == collateral_call

# 6. Verify paradox break-even haircut threshold at stressed_price = 103%
# Paradox occurs whenever stressed_price * (1 - h) < base_price * (1 - base_haircut)
# => h > 1 - (90/100) / (103/100) = 13/103 (~12.6214%)
breakeven_haircut = 1 - (base_price * base_advance) / stressed_price
assert breakeven_haircut == F(13, 103)
assert stressed_haircut > breakeven_haircut
assert stressed_gross > base_gross and stressed_net < base_net

summary = {
    "face_m": str(face),
    "base_gross_mv_exact": str(base_gross),
    "base_net_monetisable_exact": str(base_net),
    "base_net_monetisable_m": lab_out["base_net_monetisable_m"],
    "stressed_gross_mv_exact": str(stressed_gross),
    "stressed_gross_mv_m": float(stressed_gross),
    "stressed_net_monetisable_exact": str(stressed_net),
    "stressed_net_monetisable_m": lab_out["stressed_net_monetisable_m"],
    "paradox_liquidity_drop_exact": str(paradox_drop),
    "paradox_liquidity_drop_m": lab_out["paradox_liquidity_drop_m"],
    "post_12m_collateral_call_exact": str(post_12m_call),
    "post_12m_collateral_call_m": lab_out["post_12m_collateral_call_m"],
    "effective_pledge_advance_exact": str(effective_pledge_advance),
    "face_consumed_by_12m_call_exact": str(face_consumed_by_call),
    "face_consumed_by_12m_call_m": round(float(face_consumed_by_call), 4),
    "remaining_unpledged_face_exact": str(remaining_unpledged_face),
    "remaining_unpledged_face_m": round(float(remaining_unpledged_face), 4),
    "paradox_breakeven_haircut_exact": str(breakeven_haircut),
    "paradox_breakeven_haircut_pct": round(float(breakeven_haircut) * 100, 4),
}
print(json.dumps(summary, indent=2))
print("PASS: paradox26-check")
