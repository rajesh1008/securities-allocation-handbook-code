# The Securities Allocation for Bank Balance Sheets Handbook — Companion Code

Official companion repository for ***The Securities Allocation for Bank Balance Sheets Handbook*** (AI Practitioner Playbooks, Book 13) by **Rajesh Ranjan Mahapatra**.

All synthetic institutional fixtures (Alder Bank UK, Sound Bank EU, Willow Building Society, and blind transfer banks), deterministic LP/MILP/CVaR engines, collateral encumbrance ledgers, multi-period settlement ladders, governed API & maker-checker state machines, and Capstone verification scripts are offline-runnable with Python 3.11+ and SciPy HiGHS.

## Quick Start
```bash
pip install -r requirements.txt
PYTHONPATH=src python3 -m unittest discover -s tests -p "test_*.py" -v
```

## Chapter-Wise Code Directory
| Chapter | Topic | Primary Modules |
|:---|:---|:---|
| [Chapter 01](chapters/ch01/) | Balance Sheet Mechanics and Opening Mandate | `desk.py`, `starter.py`, `cases.py`, `accounts.py` |
| [Chapter 02](chapters/ch02/) | Settlement Pricing, Accrued Interest, and Custody Reconciliation | `lots.py`, `lot.py`, `returns.py`, `yields.py` |
| [Chapter 03](chapters/ch03/) | Funding, Rollover Risk, and Horizon Analysis | `funding.py`, `horizon.py`, `extension.py` |
| [Chapter 04](chapters/ch04/) | Income, Carry, and Accrual Accounting | `income.py` |
| [Chapter 05](chapters/ch05/) | Yield Curves, Duration, and Local Convexity | `curve5.py` |
| [Chapter 06](chapters/ch06/) | Investment Mandates and Operating Timetables | `mandates.py` |
| [Chapter 07](chapters/ch07/) | Liquidity Buffers, Haircuts, and Counterbalancing Capacity | `liquidity7.py` |
| [Chapter 08](chapters/ch08/) | Accounting Books, Classification, and Capital Filters | `books8.py` |
| [Chapter 09](chapters/ch09/) | Legal Entities, Ring-Fencing, and Group Pooling | `entity9.py`, `pooled.py` |
| [Chapter 10](chapters/ch10/) | Scoring, Candidate Ranking, and Decision Hygiene | `score10.py` |
| [Chapter 11](chapters/ch11/) | Inventory Freezing, Hand-Offs, and Pre-Optimisation Gates | `freeze11.py`, `hand12.py` |
| [Chapter 12](chapters/ch12/) | Linear Programming for Securities Allocation | `lp13.py` |
| [Chapter 13](chapters/ch13/) | Discrete Lots and Mixed-Integer Linear Programming | `milp14.py` |
| [Chapter 14](chapters/ch14/) | Collateral Encumbrance, Stale Locks, and Cheapest-to-Deliver | `coll15.py` |
| [Chapter 15](chapters/ch15/) | Multi-Period Planning and Settlement Ladders | `ladder16.py` |
| [Chapter 16](chapters/ch16/) | Interest-Rate Stress, Reprice-Before-Haircut, and Reg Q Filters | `stress17.py` |
| [Chapter 17](chapters/ch17/) | Robust Allocation, Maximin, and Rockafellar-Uryasev CVaR | `robust18.py` |
| [Chapter 18](chapters/ch18/) | Continuous and Discrete Efficient Frontiers | `part4_labs.py` |
| [Chapter 19](chapters/ch19/) | Sensitivity Analysis, Discrete Cliffs, and Liquidity Pricing | `part4_labs.py` |
| [Chapter 20](chapters/ch20/) | Infeasibility, Farkas Certificates, and Diagnostic Slacks | `part4_labs.py` |
| [Chapter 21](chapters/ch21/) | Governed Allocation Service and SHA-256 Input Hashing | `part5_service.py` |
| [Chapter 22](chapters/ch22/) | Constrained AI Assistants, Versioned Retrieval, and Eval Econs | `part5_service.py` |
| [Chapter 23](chapters/ch23/) | Maker-Checker Approval, Reservations, and Compensation | `part5_service.py` |
| [Chapter 24](chapters/ch24/) | Metamorphic Invariants and Independent Solver Testing | `part5_service.py` |
| [Chapter 25](chapters/ch25/) | ALCO Committee Reporting and Opportunity-Cost Attribution | `part5_service.py` |
| [Chapter 26](chapters/ch26/) | Stress Crises and the Price-Up / Haircut-Up Paradox | `part6_capstone.py` |
| [Chapter 27](chapters/ch27/) | Multi-Entity Transferability Lags and Jurisdictional Regimes | `part6_capstone.py` |
| [Chapter 28](chapters/ch28/) | Failed and Partial Settlements and Spendable Cash Replay | `part6_capstone.py` |
| [Chapter 29](chapters/ch29/) | Policy Effective Dates, Grandfathering, and Regime Shifts | `part6_capstone.py` |
| [Chapter 30](chapters/ch30/) | Independent Capstone Defence and Post-Approval Pledge Gate | `part6_capstone.py` |

## Verification & Reproducibility
- `src/` — Complete shared library of all 30-chapter treasury allocation engines
- `tests/` — 190 automated unit & invariant tests covering every model and governance gate
- `notebooks/` — Interactive Jupyter notebooks for key labs
- `verification/` — Zero-tolerance exact `Fraction` and SHA-256 replay verification scripts

*All bank names, CUSIPs/ISINs, customer portfolios, and policy figures in this repository are synthetic teaching fixtures.*
