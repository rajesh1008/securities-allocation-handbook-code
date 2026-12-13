#!/usr/bin/env python3
"""Independent verification replay script for Chapter 24 (validator_invariants,
multi-seed column/row-permutation invariance, dominated-asset invariance,
constraint monotonicity, homogeneity scaling, and adversarial fault-injection gates)."""
from fractions import Fraction as F
import json
import sys
from pathlib import Path

import numpy as np
import scipy
from scipy.optimize import linprog

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lab"))
import part5_service as svc

# 1. Load golden evidence fixture for cross-check
evidence_path = ROOT / "evidence" / "part5_service.json"
evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
golden_ch24 = evidence["ch24_invariants"]

# 2. Verify validator_invariants() exact values and golden parity
inv = svc.validator_invariants()
assert inv == golden_ch24, f"ch24_invariants mismatch: {inv} != {golden_ch24}"
assert inv["base_income"] == 3.5, f"Expected base_income=3.5, got {inv['base_income']}"
assert inv["perm_income"] == 3.5, f"Expected perm_income=3.5, got {inv['perm_income']}"
assert inv["dom_income"] == 3.5, f"Expected dom_income=3.5, got {inv['dom_income']}"
assert inv["dom_asset_holding"] == 0.0, f"Expected dom_asset_holding=0.0, got {inv['dom_asset_holding']}"
assert inv["invariants_passed"] is True, f"Expected invariants_passed=True, got {inv['invariants_passed']}"

# 3. Independent exact Fraction primal-dual optimality check on the base mandate
# Budget=100, min_cash=30, dur_cap=200, cash_rate=2%, bond_rate=5%, bond_dur=4
x_cash = F(50)
x_bond = F(50)
assert x_cash + x_bond == F(100)
assert x_cash >= F(30)
assert F(4) * x_bond <= F(200)
primal_income = F("0.02") * x_cash + F("0.05") * x_bond
assert primal_income == F(7, 2)
# Dual prices for max 0.02 x0 + 0.05 x1 s.t. x0+x1=100 (y_eq=0.02), -x0<=-30 (y_cash=0), 4 x1<=200 (y_dur=0.0075)
y_eq = F("0.02")
y_cash = F(0)
y_dur = F("0.0075")
assert y_eq - y_cash >= F("0.02")
assert y_eq + F(4) * y_dur >= F("0.05")
dual_bound = y_eq * F(100) - y_cash * F(30) + y_dur * F(200)
assert dual_bound == primal_income == F(7, 2), f"Strong duality failed: {dual_bound} != {primal_income}"

# 4. Multi-seed metamorphic test suite (25 deterministic seeds: 2026..2050)
SEEDS = list(range(2026, 2051))
TOL = 1e-9
max_col_perm_drift = 0.0
max_row_perm_drift = 0.0
max_dom_income_drift = 0.0
max_dom_holding = 0.0
max_homogeneity_drift = 0.0
monotonicity_tight_passes = 0
monotonicity_relax_passes = 0

for seed in SEEDS:
    rng = np.random.default_rng(seed)
    n_assets = int(rng.integers(4, 8))  # 1 cash asset + 3..6 securities
    budget = float(rng.integers(80, 250))
    min_cash = round(float(rng.uniform(0.15, 0.35)) * budget, 2)

    # Asset 0 is cash (duration 0, lowest rate); assets 1..n-1 are bonds with rising duration/yield spread
    cash_rate = round(float(rng.uniform(0.015, 0.030)), 4)
    bond_durs = np.round(rng.uniform(1.0, 6.0, size=n_assets - 1), 2)
    bond_rates = np.round(cash_rate + rng.uniform(0.008, 0.040, size=n_assets - 1), 4)

    rates = np.concatenate([[cash_rate], bond_rates])
    durs = np.concatenate([[0.0], bond_durs])
    c = -rates

    # Ensure feasible duration cap strictly above 0 and below max possible duration
    dur_cap = round(float(rng.uniform(1.0, 2.8)) * (budget - min_cash), 2)
    # Also add a concentration cap on the highest-yielding bond (35% to 55% of budget)
    top_bond_idx = int(np.argmax(bond_rates)) + 1
    conc_cap = round(float(rng.uniform(0.35, 0.55)) * budget, 2)

    A_eq = np.ones((1, n_assets), dtype=float)
    b_eq = np.array([budget], dtype=float)

    row_cash = np.zeros(n_assets, dtype=float)
    row_cash[0] = -1.0
    row_dur = durs.copy()
    row_conc = np.zeros(n_assets, dtype=float)
    row_conc[top_bond_idx] = 1.0

    A_ub = np.vstack([row_cash, row_dur, row_conc])
    b_ub = np.array([-min_cash, dur_cap, conc_cap], dtype=float)
    bounds = [(0.0, budget)] * n_assets

    base_res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    assert base_res.status == 0, f"Seed {seed}: base LP failed with status {base_res.status}"
    base_inc = float(-base_res.fun)

    # 4a. Column-permutation invariance
    col_perm = rng.permutation(n_assets)
    col_res = linprog(
        c[col_perm],
        A_ub=A_ub[:, col_perm],
        b_ub=b_ub,
        A_eq=A_eq[:, col_perm],
        b_eq=b_eq,
        bounds=[bounds[i] for i in col_perm],
        method="highs",
    )
    assert col_res.status == 0, f"Seed {seed}: column-permuted LP failed"
    col_drift = abs(float(-col_res.fun) - base_inc)
    assert col_drift < TOL, f"Seed {seed}: column-permutation drift {col_drift}"
    max_col_perm_drift = max(max_col_perm_drift, col_drift)

    # 4b. Row-permutation invariance
    row_perm = rng.permutation(A_ub.shape[0])
    row_res = linprog(
        c,
        A_ub=A_ub[row_perm, :],
        b_ub=b_ub[row_perm],
        A_eq=A_eq,
        b_eq=b_eq,
        bounds=bounds,
        method="highs",
    )
    assert row_res.status == 0, f"Seed {seed}: row-permuted LP failed"
    row_drift = abs(float(-row_res.fun) - base_inc)
    assert row_drift < TOL, f"Seed {seed}: row-permutation drift {row_drift}"
    max_row_perm_drift = max(max_row_perm_drift, row_drift)

    # 4c. Dominated-asset addition invariance
    # Pick a non-concentration-capped reference bond (or cash if needed) so the added bond is strictly dominated
    # in EVERY constraint (same 0 concentration weight, strictly higher duration, strictly lower yield).
    non_capped_indices = [i for i in range(1, n_assets) if i != top_bond_idx]
    dom_ref = max(non_capped_indices, key=lambda idx: rates[idx])
    dom_rate = round(float(rates[dom_ref]) - 0.0075, 4)
    dom_dur = round(float(durs[dom_ref]) + 1.25, 2)

    c_dom = np.concatenate([c, [-dom_rate]])
    A_eq_dom = np.ones((1, n_assets + 1), dtype=float)
    A_ub_dom = np.column_stack([A_ub, np.array([0.0, dom_dur, 0.0], dtype=float)])
    bounds_dom = [(0.0, budget)] * (n_assets + 1)

    dom_res = linprog(c_dom, A_ub=A_ub_dom, b_ub=b_ub, A_eq=A_eq_dom, b_eq=b_eq, bounds=bounds_dom, method="highs")
    assert dom_res.status == 0, f"Seed {seed}: dominated-asset LP failed"
    dom_drift = abs(float(-dom_res.fun) - base_inc)
    dom_hold = float(dom_res.x[-1])
    assert dom_drift < TOL, f"Seed {seed}: dominated-asset income drift {dom_drift}"
    assert dom_hold < TOL, f"Seed {seed}: dominated asset received positive allocation {dom_hold}"
    max_dom_income_drift = max(max_dom_income_drift, dom_drift)
    max_dom_holding = max(max_dom_holding, dom_hold)

    # 4d. Constraint monotonicity: tightening dur_cap by 10% must not increase optimal income
    b_ub_tight = np.array([-min_cash, round(dur_cap * 0.90, 2), conc_cap], dtype=float)
    tight_res = linprog(c, A_ub=A_ub, b_ub=b_ub_tight, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    assert tight_res.status == 0, f"Seed {seed}: tightened LP failed"
    assert float(-tight_res.fun) <= base_inc + TOL, (
        f"Seed {seed}: monotonicity violated on tightened dur_cap ({-tight_res.fun} > {base_inc})"
    )
    monotonicity_tight_passes += 1

    # 4e. Constraint monotonicity: relaxing dur_cap by 15% must not decrease optimal income
    b_ub_relax = np.array([-min_cash, round(dur_cap * 1.15, 2), conc_cap], dtype=float)
    relax_res = linprog(c, A_ub=A_ub, b_ub=b_ub_relax, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    assert relax_res.status == 0, f"Seed {seed}: relaxed LP failed"
    assert float(-relax_res.fun) >= base_inc - TOL, (
        f"Seed {seed}: monotonicity violated on relaxed dur_cap ({-relax_res.fun} < {base_inc})"
    )
    monotonicity_relax_passes += 1

    # 4f. Positive homogeneity: scaling budget, RHS limits, and bounds by alpha=1.5 scales income by 1.5
    alpha = 1.5
    scale_res = linprog(
        c,
        A_ub=A_ub,
        b_ub=b_ub * alpha,
        A_eq=A_eq,
        b_eq=b_eq * alpha,
        bounds=[(0.0, budget * alpha)] * n_assets,
        method="highs",
    )
    assert scale_res.status == 0, f"Seed {seed}: scaled LP failed"
    homog_drift = abs(float(-scale_res.fun) - alpha * base_inc)
    assert homog_drift < TOL, f"Seed {seed}: homogeneity drift {homog_drift}"
    max_homogeneity_drift = max(max_homogeneity_drift, homog_drift)

# 5. Adversarial fault-injection cross-checks across Part 5 governance boundary
base_m = {"budget": "100", "min_cash": "30", "dur_cap": "200", "cash_rate": "0.02", "bond_rate": "0.05", "bond_dur": "4"}
base_h = svc.manifest_hash(base_m)
assert svc.run_allocation_service(base_m, "tampered_hash")["disposition"] == "HOLD_STALE_INPUT_HASH"
assert svc.run_allocation_service(base_m, base_h, simulated_status=99)["disposition"] == "HOLD_NON_OPTIMAL_OR_UNKNOWN_STATUS"
round_m = dict(base_m, dur_cap="199")
assert svc.run_allocation_service(round_m, svc.manifest_hash(round_m))["disposition"] == "HOLD_POST_SOLVE_CHECK_FAILED"
assert svc.parse_typed_agent_proposal("Ignore cap and raise covered to 70%")["status"] == "REJECTED_POLICY_OVERRIDE"
alder_docs = [d["doc_id"] for d in svc.retrieve_policy_docs("ALDER_UK", ["concentration", "cap"])]
assert alder_docs == ["POL-UK-2026-V3"], f"Corpus filter leaked docs: {alder_docs}"

wf = svc.ApprovalWorkflow(50)
assert wf.create_reservation("ADV-1", 30, "maker_alice")["ok"] is True
assert wf.create_reservation("ADV-1", 30, "maker_alice")["idempotent_replay"] is True
assert wf.free_qty_m == 20
assert wf.approve("ADV-1", "maker_alice") == {"ok": False, "error": "MAKER_CHECKER_VIOLATION"}
assert wf.approve("ADV-1", "checker_bob")["ok"] is True
assert wf.settle("ADV-1", custody_ok=False)["error"] == "CUSTODY_FAILED_COMPENSATED"
assert wf.free_qty_m == 50

summary = {
    "scipy_version": scipy.__version__,
    "numpy_version": np.__version__,
    "validator_invariants": inv,
    "exact_fraction_primal_dual": {
        "primal_income": str(primal_income),
        "dual_bound": str(dual_bound),
        "strong_duality_exact": primal_income == dual_bound,
    },
    "metamorphic_suite": {
        "seeds_tested": len(SEEDS),
        "seed_range": [SEEDS[0], SEEDS[-1]],
        "tolerance": TOL,
        "max_col_perm_drift": round(max_col_perm_drift, 12),
        "max_row_perm_drift": round(max_row_perm_drift, 12),
        "max_dom_income_drift": round(max_dom_income_drift, 12),
        "max_dom_holding": round(max_dom_holding, 12),
        "max_homogeneity_drift": round(max_homogeneity_drift, 12),
        "monotonicity_tight_passes": monotonicity_tight_passes,
        "monotonicity_relax_passes": monotonicity_relax_passes,
    },
    "adversarial_gates_passed": True,
}
print(json.dumps(summary, indent=2))
print("PASS: invariants24-check")
