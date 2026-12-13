#!/usr/bin/env python3
"""Independent verification replay script for Chapter 27:
1. Golden parity and exact Fraction recomputation for ch27_multi_entity_scarce_lot_conflict()
   (Alder UK / Parent UK vs Sound EU / Sub EU T+0 floor conflict with T+1 transfer lag).
2. Host-supervisor ring-fence freeze check (T_{Parent->Sub} = 0, T_{Sub->Parent} = 0).
3. Exact INR RBI SLR / FALLCR / MSF non-double-counting check across live statutory
   (18% SLR, 16% FALLCR, 2% MSF) and stress policy-pack (15% FALLCR) carve-out ceilings."""
from fractions import Fraction as F
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lab"))
import part6_capstone as cap

# 1. Load golden evidence fixture and verify exact parity with lab/part6_capstone.py
evidence_path = ROOT / "evidence" / "part6_capstone.json"
evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
golden = evidence["ch27_conflict"]

lab_out = cap.ch27_multi_entity_scarce_lot_conflict()
assert lab_out == golden, f"Golden parity mismatch: {lab_out} != {golden}"

# 2. Exact Fraction recomputation of Chapter 27 multi-entity T+0 conflict
parent_cash = F(25)
parent_l1_lot = F(20)
parent_floor = F(30)

sub_cash = F(20)
sub_local_bond_face = F(10)
sub_local_bond_hc = F(5, 100)  # 5% haircut -> 19/20 advance
sub_advance = 1 - sub_local_bond_hc
sub_floor = F(25)

pooled_group_buffer = parent_cash + parent_l1_lot + sub_cash + sub_local_bond_face
pooled_combined_floor = parent_floor + sub_floor
pooled_apparent_surplus = pooled_group_buffer - pooled_combined_floor

parent_local_available = parent_cash + parent_l1_lot
sub_bond_monetisable = sub_local_bond_face * sub_advance

assert pooled_group_buffer == F(75) and lab_out["pooled_group_buffer_m"] == 75
assert pooled_combined_floor == F(55) and lab_out["pooled_combined_floor_m"] == 55
assert pooled_apparent_surplus == F(20) and lab_out["pooled_apparent_surplus_m"] == 20
assert parent_local_available == F(45) and lab_out["t0_parent_local_available_m"] == 45
assert parent_floor == F(30) and lab_out["t0_parent_floor_m"] == 30
assert sub_cash == F(20) and lab_out["t0_sub_local_cash_m"] == 20
assert sub_cash < sub_floor  # T+0 Sub breach without local monetisation
assert sub_bond_monetisable == F(19, 2) and lab_out["t0_sub_local_bond_monetisable_m"] == 9.5
assert sub_floor == F(25) and lab_out["t0_sub_floor_m"] == 25

# Verify shipping Parent's £20m L1 lot on T+0 breaches Parent AND fails to cure Sub on T+0
parent_if_ship_l1 = parent_local_available - parent_l1_lot
assert parent_if_ship_l1 == F(25) < parent_floor  # -£5m Parent breach
sub_t0_inbound_from_parent = F(0)  # T+1 lag => zero T+0 arrival
assert sub_cash + sub_t0_inbound_from_parent == F(20) < sub_floor  # -£5m Sub breach persists

# Verify exact minimum continuous vs discrete £1m clip monetisation for Sub EU on T+0
sub_t0_shortfall = sub_floor - sub_cash
assert sub_t0_shortfall == F(5)
min_continuous_face = sub_t0_shortfall / sub_advance  # 5 / (19/20) = 100/19 (~5.2632m)
assert min_continuous_face == F(100, 19)

# Discrete £5m clip fails; discrete £6m clip is the smallest feasible integer disposition
clip_5m_proceeds = F(5) * sub_advance
assert sub_cash + clip_5m_proceeds == F(99, 4)  # £24.75m < £25m (FAIL)
assert sub_cash + clip_5m_proceeds < sub_floor

clip_6m_face = F(6)
clip_6m_proceeds = clip_6m_face * sub_advance
sub_post_monetisation_cash = sub_cash + clip_6m_proceeds
sub_residual_bond_face = sub_local_bond_face - clip_6m_face
sub_residual_bond_monetisable = sub_residual_bond_face * sub_advance

assert clip_6m_proceeds == F(57, 10)  # +£5.7m exact
assert sub_post_monetisation_cash == F(257, 10)  # £25.7m exact >= £25m
assert sub_post_monetisation_cash >= sub_floor
assert sub_residual_bond_face == F(4)
assert sub_residual_bond_monetisable == F(19, 5)  # £3.8m residual reserve

# 3. Host-regulator ring-fence freeze check (Lesson 27.8): T_{P->S} = 0, T_{S->P} = 0
parent_freeze_headroom = parent_local_available - parent_floor  # +£15.0m (L1 retained locally)
parent_freeze_cash_only_gap = parent_cash - parent_floor  # -£5.0m if L1 unmonetised/shipped
sub_freeze_max_local_buffer = sub_cash + sub_bond_monetisable  # £29.5m
sub_freeze_max_headroom = sub_freeze_max_local_buffer - sub_floor  # +£4.5m max solo survival cushion
sub_freeze_min_clip_headroom = sub_post_monetisation_cash - sub_floor  # +£0.7m under £6m clip
assert parent_freeze_headroom == F(15)
assert parent_freeze_cash_only_gap == F(-5)
assert sub_freeze_max_local_buffer == F(59, 2)
assert sub_freeze_max_headroom == F(9, 2)
assert sub_freeze_min_clip_headroom == F(7, 10)

# 4. Exact INR RBI SLR / FALLCR / MSF non-double-counting check (INR crore)
# Bank fixture: NDTL = ₹1,000 crore; Mandatory SLR = 18% (₹180 crore).
# Total G-Sec book = ₹220 crore:
#   - ₹20 crore encumbered in CCIL TREPS market repo (0 SLR credit, 0 HQLA credit)
#   - ₹12 crore pledged to RBI under active overnight MSF borrowing (counts toward 18% SLR
#     via MSF dipping allowance, 0 HQLA bond credit because cash proceeds are already in cash)
#   - ₹188 crore genuinely unencumbered SGL G-Secs
ndtl_cr = F(1000)
slr_rate = F(18, 100)
mandatory_slr_cr = ndtl_cr * slr_rate  # ₹180 crore

total_gsec_cr = F(220)
treps_encumbered_cr = F(20)
msf_drawn_pledged_cr = F(12)
unencumbered_gsec_cr = total_gsec_cr - treps_encumbered_cr - msf_drawn_pledged_cr
assert unencumbered_gsec_cr == F(188)

# SLR-qualifying G-Secs = unencumbered (188) + MSF-dipping-eligible pledged (12) = ₹200 crore
slr_counting_gsec_cr = unencumbered_gsec_cr + msf_drawn_pledged_cr
excess_slr_cr = slr_counting_gsec_cr - mandatory_slr_cr
assert excess_slr_cr == F(20)
unenc_mandatory_slr_cr = unencumbered_gsec_cr - excess_slr_cr
assert unenc_mandatory_slr_cr == F(168)

# Regime A: Live RBI statutory carve-outs (FALLCR 16% = ₹160cr, MSF 2% = ₹20cr; ₹12cr MSF drawn -> ₹8cr unused)
fallcr_live_cap_cr = ndtl_cr * F(16, 100)  # ₹160 crore
msf_statutory_cap_cr = ndtl_cr * F(2, 100)  # ₹20 crore
unused_msf_cr = msf_statutory_cap_cr - msf_drawn_pledged_cr  # ₹8 crore

live_carveout_eligible_cr = min(unenc_mandatory_slr_cr, fallcr_live_cap_cr + unused_msf_cr)
live_hqla_gsec_cr = excess_slr_cr + live_carveout_eligible_cr
assert live_carveout_eligible_cr == F(168)
assert live_hqla_gsec_cr == F(188)
# Non-double-counting invariants: never exceed unencumbered G-Secs, never add FALLCR on top
assert live_hqla_gsec_cr <= unencumbered_gsec_cr
naive_gross_overstatement_cr = total_gsec_cr - live_hqla_gsec_cr
naive_additive_overstatement_cr = (unencumbered_gsec_cr + fallcr_live_cap_cr) - live_hqla_gsec_cr
assert naive_gross_overstatement_cr == F(32)
assert naive_additive_overstatement_cr == F(160)

# Regime B: Tighter policy-pack / stress FALLCR cap (FALLCR 15% = ₹150cr, unused MSF ₹8cr => ₹158cr max carve-out)
# Out of ₹168 crore unencumbered mandatory SLR, ₹10 crore sits STRICTLY OUTSIDE FALLCR + unused MSF!
fallcr_stress_cap_cr = ndtl_cr * F(15, 100)  # ₹150 crore
stress_carveout_eligible_cr = min(unenc_mandatory_slr_cr, fallcr_stress_cap_cr + unused_msf_cr)
locked_outside_fallcr_msf_cr = unenc_mandatory_slr_cr - stress_carveout_eligible_cr
stress_hqla_gsec_cr = excess_slr_cr + stress_carveout_eligible_cr

assert stress_carveout_eligible_cr == F(158)
assert locked_outside_fallcr_msf_cr == F(10)  # ₹10 crore locked strictly outside HQLA
assert stress_hqla_gsec_cr == F(178)  # 20 excess + 150 FALLCR + 8 unused MSF = ₹178 crore (NOT ₹188 crore)
assert stress_hqla_gsec_cr + locked_outside_fallcr_msf_cr == unencumbered_gsec_cr

summary = {
    "ch27_conflict": {
        "pooled_group_buffer_m": float(pooled_group_buffer),
        "pooled_combined_floor_m": float(pooled_combined_floor),
        "pooled_apparent_surplus_m": float(pooled_apparent_surplus),
        "t0_parent_local_available_m": float(parent_local_available),
        "t0_parent_floor_m": float(parent_floor),
        "t0_sub_local_cash_m": float(sub_cash),
        "t0_sub_floor_m": float(sub_floor),
        "t0_sub_local_bond_monetisable_m": float(sub_bond_monetisable),
        "sub_min_continuous_face_exact": str(min_continuous_face),
        "sub_min_continuous_face_m": round(float(min_continuous_face), 4),
        "sub_5m_clip_post_cash_m": float(sub_cash + clip_5m_proceeds),
        "sub_6m_clip_proceeds_m": float(clip_6m_proceeds),
        "sub_6m_clip_post_cash_m": float(sub_post_monetisation_cash),
        "sub_residual_bond_face_m": float(sub_residual_bond_face),
        "sub_residual_bond_monetisable_m": float(sub_residual_bond_monetisable),
        "ring_fence_parent_headroom_m": float(parent_freeze_headroom),
        "ring_fence_sub_max_headroom_m": float(sub_freeze_max_headroom),
        "ring_fence_sub_min_clip_headroom_m": float(sub_freeze_min_clip_headroom),
    },
    "rbi_inr_slr_fallcr_check": {
        "ndtl_inr_cr": float(ndtl_cr),
        "mandatory_slr_inr_cr": float(mandatory_slr_cr),
        "total_gsec_inr_cr": float(total_gsec_cr),
        "treps_encumbered_inr_cr": float(treps_encumbered_cr),
        "msf_drawn_pledged_inr_cr": float(msf_drawn_pledged_cr),
        "unencumbered_gsec_inr_cr": float(unencumbered_gsec_cr),
        "excess_slr_inr_cr": float(excess_slr_cr),
        "live_16pct_fallcr_hqla_inr_cr": float(live_hqla_gsec_cr),
        "naive_gross_overstatement_inr_cr": float(naive_gross_overstatement_cr),
        "naive_additive_overstatement_inr_cr": float(naive_additive_overstatement_cr),
        "stress_15pct_fallcr_hqla_inr_cr": float(stress_hqla_gsec_cr),
        "locked_outside_fallcr_msf_inr_cr": float(locked_outside_fallcr_msf_cr),
    },
}

print(json.dumps(summary, indent=2))
print("PASS: conflict27-check")
