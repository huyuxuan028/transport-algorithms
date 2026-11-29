# Workday refinement: baselines and elimination ablation

All 75 final schedules revalidated. Every run uses the same supplied
schedule within a case, population 32, up to 200 generations, search seeds
recorded in the CSV, cost objective, and a cap of 6032 combined counts.
Case 250 denotes the full 250-address parent; other case IDs denote frozen
suite subsets. Random search uses the same decoder, local 2-opt/short-trip
repair and supplied feasible seed, with independent random genomes instead
of evolutionary offspring. It is not pure random routing.

| Case | Method | Runs | Mean operating EUR | Mean penalty EUR | Mean total EUR | Sample SD total EUR | Zero penalty |
|---|---|---:|---:|---:|---:|---:|---:|
| 0 | random | 3 | 1,415.11 | 20,666.67 | 22,081.77 | 11708.815324835205 | 0 |
| 0 | ga | 3 | 825.58 | 0.00 | 825.58 | 17.85467542531465 | 3 |
| 0 | ga_relocate | 3 | 882.10 | 0.00 | 882.10 | 21.539076307725 | 3 |
| 0 | ga_dissolve | 3 | 866.05 | 0.00 | 866.05 | 16.162017710979075 | 3 |
| 0 | ga_relocate_dissolve | 3 | 875.28 | 0.00 | 875.28 | 62.21465458097471 | 3 |
| 49 | random | 3 | 1,586.39 | 272,000.00 | 273,586.39 | 0.0 | 0 |
| 49 | ga | 3 | 1,223.22 | 0.00 | 1,223.22 | 56.123336088149046 | 3 |
| 49 | ga_relocate | 3 | 1,511.48 | 102,000.00 | 103,511.48 | 0.0 | 0 |
| 49 | ga_dissolve | 3 | 1,333.71 | 38,000.00 | 39,333.71 | 0.0 | 0 |
| 49 | ga_relocate_dissolve | 3 | 1,334.34 | 18,000.00 | 19,334.34 | 0.0 | 0 |
| 74 | random | 3 | 1,692.99 | 246,000.00 | 247,692.99 | 0.0 | 0 |
| 74 | ga | 3 | 1,692.99 | 246,000.00 | 247,692.99 | 0.0 | 0 |
| 74 | ga_relocate | 3 | 1,574.93 | 128,000.00 | 129,574.93 | 0.0 | 0 |
| 74 | ga_dissolve | 3 | 1,482.00 | 90,000.00 | 91,482.00 | 0.0 | 0 |
| 74 | ga_relocate_dissolve | 3 | 1,609.51 | 70,000.00 | 71,609.51 | 0.0 | 0 |
| 99 | random | 3 | 1,856.11 | 250,000.00 | 251,856.11 | 0.0 | 0 |
| 99 | ga | 3 | 1,856.11 | 250,000.00 | 251,856.11 | 0.0 | 0 |
| 99 | ga_relocate | 3 | 1,856.74 | 234,000.00 | 235,856.74 | 0.0 | 0 |
| 99 | ga_dissolve | 3 | 1,733.83 | 160,000.00 | 161,733.83 | 0.0 | 0 |
| 99 | ga_relocate_dissolve | 3 | 1,691.41 | 82,000.00 | 83,691.41 | 0.0 | 0 |
| 250 | random | 3 | 1,860.50 | 250,000.00 | 251,860.50 | 0.0 | 0 |
| 250 | ga | 3 | 1,860.50 | 250,000.00 | 251,860.50 | 0.0 | 0 |
| 250 | ga_relocate | 3 | 1,861.13 | 234,000.00 | 235,861.13 | 0.0 | 0 |
| 250 | ga_dissolve | 3 | 1,738.22 | 160,000.00 | 161,738.22 | 0.0 | 0 |
| 250 | ga_relocate_dissolve | 3 | 1,695.80 | 82,000.00 | 83,695.80 | 0.0 | 0 |

Atomic dissolution can cross a single-customer penalty barrier: it removes
a whole short trip and inserts all its customers elsewhere, accepting only
a complete, validated, strictly better plan. Four deterministic insertion
orders are tried. Failed constructions never replace the incumbent.
Insertion ranking is a penalty/time/distance surrogate, not an exact cost
optimizer. `insertion_positions` reports internal work separately.

GA candidate evaluations, single moves and entire construction trials have
different costs. Equal combined counts do not mean equal CPU or wall time.
Runtime is descriptive under parallel workers. All arms use the same code
snapshot and frozen instance hashes. This is exploratory, overlapping data,
not an independent held-out performance or significance claim. Case 099
seed 0 was used for an initial mechanism probe. Three seeds, when present,
are preliminary repeatability evidence, not a broad stability guarantee.
This is not a GA–PSO comparison. No certified optimum or gap is available.

Reproduce using a fresh output directory and the command arguments recorded
in `run_config.json`; use `--resume` with the same arguments to reuse verified
checkpoints. See `summary.csv`, `aggregates.csv`, `progress.json`, `failures.json`
and raw checkpoints under `cases/`.
