"""Independent verification replay script for Chapter 18 (Efficient Frontier, continuous LP vs discrete MILP)."""
import json
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lab"))
import part4_labs  # noqa: E402


def main():
    res = part4_labs.sweep_efficient_frontier()
    cont = {pt["dur_cap"]: pt for pt in res["continuous_frontier"]}
    disc = {pt["dur_cap"]: pt for pt in res["discrete_frontier"]}
    existing = res["dominated_existing_book"]

    # 1. Cross-check against frozen evidence/part4_labs.json
    frozen = json.loads((ROOT / "evidence" / "part4_labs.json").read_text(encoding="utf-8"))["ch18_frontier"]
    assert res == frozen, "Live part4_labs output diverged from frozen evidence/part4_labs.json!"

    # 2. Verify continuous frontier kinks and exact slopes (D = 140, 160, 200, 260, 280)
    assert cont[140]["x"] == [30.0, 70.0, 0.0]
    assert cont[140]["income_m"] == 3.26
    assert cont[140]["dur_used"] == 140.0
    assert cont[140]["dur_shadow"] == 0.009

    assert cont[160]["x"] == [25.0, 71.0, 4.0]
    assert cont[160]["income_m"] == 3.402
    assert cont[160]["dur_used"] == 160.0
    assert cont[160]["dur_shadow"] == 0.0052

    assert cont[200]["x"] == [25.0, 55.0, 20.0]
    assert cont[200]["income_m"] == 3.61
    assert cont[200]["dur_used"] == 200.0
    assert cont[200]["dur_shadow"] == 0.0052

    assert cont[260]["x"] == [25.0, 31.0, 44.0]
    assert cont[260]["income_m"] == 3.922
    assert cont[260]["dur_used"] == 260.0
    assert cont[260]["dur_shadow"] == 0.0052

    assert cont[280]["x"] == [25.0, 30.0, 45.0]
    assert cont[280]["income_m"] == 3.935
    assert cont[280]["dur_used"] == 262.5
    assert cont[280]["dur_shadow"] == 0.0

    # Verify exact rational slopes across regimes
    slope_r1 = (Fraction(38, 1000) - Fraction(20, 1000)) / Fraction(2, 1)
    slope_r2 = (Fraction(51, 1000) - Fraction(38, 1000)) / (Fraction(9, 2) - Fraction(2, 1))
    assert slope_r1 == Fraction(9, 1000)
    assert slope_r2 == Fraction(13, 2500)
    assert float(slope_r1) == 0.009
    assert float(slope_r2) == 0.0052

    # 3. Verify discrete £10m-lot step frontier (D = 160 plateau at £3.26m, D = 240 cap at £3.78m)
    assert disc[140]["x_m"] == [30, 70, 0]
    assert disc[140]["income_m"] == 3.26
    assert disc[140]["dur_used"] == 140

    assert disc[160]["x_m"] == [30, 70, 0]
    assert disc[160]["income_m"] == 3.26
    assert disc[160]["dur_used"] == 140
    assert round(cont[160]["income_m"] - disc[160]["income_m"], 4) == 0.142

    assert disc[180]["x_m"] == [30, 60, 10]
    assert disc[180]["income_m"] == 3.39
    assert disc[180]["dur_used"] == 165

    assert disc[200]["x_m"] == [30, 50, 20]
    assert disc[200]["income_m"] == 3.52
    assert disc[200]["dur_used"] == 190

    assert disc[220]["x_m"] == [30, 40, 30]
    assert disc[220]["income_m"] == 3.65
    assert disc[220]["dur_used"] == 215

    assert disc[240]["x_m"] == [30, 30, 40]
    assert disc[240]["income_m"] == 3.78
    assert disc[240]["dur_used"] == 240

    for d_sat in (260, 280, 300):
        assert disc[d_sat]["x_m"] == [30, 30, 40]
        assert disc[d_sat]["income_m"] == 3.78
        assert disc[d_sat]["dur_used"] == 240
    assert round(cont[280]["income_m"] - disc[280]["income_m"], 4) == 0.155

    # 4. Verify strict dominance of existing book [40, 20, 40] vs discrete [30, 40, 30]
    assert existing["x_m"] == [40, 20, 40]
    assert existing["dur_used"] == 220
    assert existing["income_m"] == 3.6
    ex_inc = Fraction(40) * Fraction(2, 100) + Fraction(20) * Fraction(38, 1000) + Fraction(40) * Fraction(51, 1000)
    tgt_inc = Fraction(30) * Fraction(2, 100) + Fraction(40) * Fraction(38, 1000) + Fraction(30) * Fraction(51, 1000)
    assert ex_inc == Fraction(18, 5)
    assert tgt_inc == Fraction(73, 20)
    assert tgt_inc > ex_inc
    assert disc[220]["dur_used"] < existing["dur_used"]
    assert float(tgt_inc - ex_inc) == 0.05

    # 5. Verify Section 18.6 rebalancing payback arithmetic
    exec_cost = Fraction(30) * Fraction(15, 10000)
    assert exec_cost == Fraction(9, 200)
    assert exec_cost / (tgt_inc - ex_inc) == Fraction(9, 10)  # 0.90 years
    uw_loss = Fraction(4, 10)
    assert uw_loss / (tgt_inc - ex_inc) == Fraction(8, 1)  # 8.00 years

    summary = {
        "continuous_kinks": {
            "D140": {"x": cont[140]["x"], "income_m": cont[140]["income_m"], "shadow": cont[140]["dur_shadow"]},
            "D160": {"x": cont[160]["x"], "income_m": cont[160]["income_m"], "shadow": cont[160]["dur_shadow"]},
            "D200": {"x": cont[200]["x"], "income_m": cont[200]["income_m"], "shadow": cont[200]["dur_shadow"]},
            "D260": {"x": cont[260]["x"], "income_m": cont[260]["income_m"], "shadow": cont[260]["dur_shadow"]},
            "D280": {"x": cont[280]["x"], "income_m": cont[280]["income_m"], "dur_used": cont[280]["dur_used"], "shadow": cont[280]["dur_shadow"]},
        },
        "discrete_steps": {
            "D160_plateau": disc[160],
            "D220_dom_target": disc[220],
            "D240_cap": disc[240],
        },
        "strict_dominance": {
            "existing": existing,
            "discrete_target": disc[220],
            "income_gain_gbp": 50000,
            "duration_reduction": 5,
            "exec_payback_yr": 0.9,
            "underwater_loss_payback_yr": 8.0,
        },
    }
    print(json.dumps(summary, indent=2))
    print("PASS: frontier19-check")


if __name__ == "__main__":
    main()
