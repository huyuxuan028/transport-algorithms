# Transport algorithms

Genetic-algorithm vehicle-routing solver for Budapest delivery days, with
benchmarks against the PSO team's solver.

**Team report (results and conclusions): [TEAM_REPORT.md](TEAM_REPORT.md)**

## Repository layout

| Path | Contents |
| --- | --- |
| `solver.py`, `giant_tour.py`, `cross_trip_search.py`, `trip_elimination.py` | Solver and search operators |
| `road_network.py`, `budapest_osm.py` | Road distances and OSM graph |
| `import_pso_dataset.py`, `import_pso_osm_days.py`, `cross_evaluate_pso.py` | PSO dataset import and cross-evaluation |
| `scripts/` | Experiment runners, analysis, plots and maps |
| `tests/` | Unit tests |
| `docs/design/`, `docs/benchmark/`, `docs/workday-16h/` | Design notes, benchmark protocols, 16-hour workday studies |
| `data/`, `results/`, `figures/` | Inputs, recorded runs, charts |

Run everything from the repository root: scripts as
`python -m scripts.<name>`, tests with `python -m unittest discover -s tests`.

# Shared PSO comparison: identify the exact test100 input

The newly supplied PSO `comparison/test100/plans` link identifies the OSM
road set **day_5001..day_5100**, not straight-line test_3001..3100 or our
older road subsets. Start with [shared input provenance and manifest](docs/benchmark/SHARED_PSO_TEST100.md).
The distance identity of that linked comparison is established; shared
source manifest has been confirmed identical to Usama's for all 100 days.
The requested GA run uses EUR 500 shortfall, hard 90% usable volume and a
hard 50-stop maximum; remaining differences from PSO are documented. The road studies
below retain their original scope and do not establish GA–PSO superiority.
The explicit-source,
five-seed/666-generation ranking comparison is documented in
[BENCHMARK_COMPARISON_PROTOCOL.md](docs/benchmark/BENCHMARK_COMPARISON_PROTOCOL.md).
It supports both Dorina's straight-line PR12 imports and the verified PSO
OSM-day manifest, as well as explicit extension inputs.

# Road extension: 100-case, 16-hour benchmark

## Refinement: atomic trip elimination and repeated-search baselines

The optional `dissolve` operator reconstructs a short trip as an atomic move,
accepting only a complete, validated improvement. Default GA behavior stays
unchanged. The new multi-seed study compares random search, GA, relocate,
dissolve, and both operators, on four subset sizes and the full 250-address
parent. Every arm uses the same supplied feasible start within a case.

```powershell
python -m scripts.run_workday_refinement --output results/workday_16h_refinement_v1 --jobs 8
python -m scripts.run_workday_local_control --results results/workday_16h_refinement_v1
python -m scripts.analyze_workday_refinement --results results/workday_16h_refinement_v1
python -m scripts.plot_workday_refinement --results results/workday_16h_refinement_v1
python -m scripts.build_workday_presentation --refinement results/workday_16h_refinement_v1
```

Use a fresh output directory, or `--resume` with the same settings and source
files. Defaults plan 75 runs (5 cases × 3 search seeds × 5 configurations).
Construction trials examine multiple insertions; their work is reported
separately. This is not an equal-wall-time or GA–PSO comparison. Read the
generated report before choosing a configuration.

The local-only control runs both neighborhoods without genetic offspring,
using the same supplied plan and operation ceiling. It is deterministic,
and can stop early when its enumerated neighborhood is exhausted. Compare
it against every hybrid seed to assess whether evolution actually helps.

## Completed 100-case paired study

The current workday study uses 100 frozen Budapest road instances (150–249
addresses), a fixed five-vehicle fleet and a hard 960-minute return limit.
Start with [requirements and repository index](docs/design/REQUIREMENTS_AND_READINESS.md),
[benchmark protocol](docs/workday-16h/WORKDAY_16H_BENCHMARK.md), and
[presentation](docs/design/PRESENTATION.md). Earlier unlimited-horizon experiments below
are historical and use a different problem definition.

Full paired results and their independent audit are generated with:

```powershell
python -m scripts.run_workday_large_seed0 --instances generated/shared_workday_16h_pilot_local --output results/workday_16h_full_paired_seed0 --previous results/workday_16h_large_seed0 --cases (0..99) --jobs 8
python -m scripts.analyze_workday_paired --instances generated/shared_workday_16h_pilot_local --results results/workday_16h_full_paired_seed0 --figures
```

Use a fresh output directory for a new run; add `--resume` to resume one.
The audit fails if a checkpoint is missing or its schedule, costs, input
hashes or incumbent history do not agree. Matplotlib is optional for solving
and required for `--figures`. Generated instances require the frozen road
attachment; see [WORKDAY_16H.md](docs/workday-16h/WORKDAY_16H.md).

# Shared road benchmark update (earlier stage)

The active collaboration target is the PSO-team input `data/shared_pso_250.json`,
with 250 Budapest customers and the fixed 2 Caddy / 2 Sprinter / 1 MAN fleet.
Generate directed road distances/times as `data/shared_pso_250_road.json`.
See [SHARED_ROAD_WORKFLOW.md](docs/benchmark/SHARED_ROAD_WORKFLOW.md) for source dependencies,
commands, tests, map generation and explicit limitations. Generated data are
shared separately from this code PR and ignored by git.

The legacy instructions below refer to earlier synthetic fixtures and pilots,
not the new shared-road performance study. Cost, overtime and capacities come
from the selected instance; do not reuse old pilot costs for a new matrix.

---

# Heterogeneous Multi-Trip Genetic Algorithm

Initial implementation for a simplified furniture routing problem. Python 3.10+
and standard library only for solving, validation and repeated experiments.

## Run

```powershell
python solver.py
python solver.py --objective distance --output results/distance_solution.json
python -m unittest discover -s tests -v
python -m scripts.run_experiments
```

`data/example.json` is a frozen copy of the generator's development case. Keep
its checksum with experiments. No relative sibling-repository import is needed.
It is retained as a schema-v2 baseline. The shared schema-v3 development and
fixed-fleet benchmark copies are `data/development.json` and
`data/benchmark_250.json` from `transport-generator` (seed 42). The latter has
exactly five given physical vehicles: one Caddy, two Sprinters, two MAN trucks.
The generated-witness routes are used for a feasible initial candidate, never
as a purported optimum. Output contains all transports, physical vehicle IDs,
trip schedules, chromosome, distance, fuel estimate, settings and validation.

Optional figures and benchmark table:

```powershell
python -m pip install matplotlib
python -m scripts.plot_results
python -m scripts.plot_results --results results/solution.json --pilot results/pilot.json --instance data/benchmark_250.json --out figures --shift-hours 8
python -m unittest discover -s tests -v
```

`scripts/plot_results.py` writes to `figures/`: `dataset.png` (customer map and order
weight/volume/service-time histograms), `routes.png` (generated witness plan
next to the GA plan, one colour per physical vehicle), `gantt.png` (trips per
vehicle on a time axis with the shift line, so overtime is visible),
`utilisation.png` (payload/volume use and stops per trip against the 10-50
brief), `convergence.png` (GA vs random per objective) and `BENCHMARK.md`
(per-run table from `results/pilot.json`). The shift length and volume buffer
default to `model.shift_hours` / `model.volume_buffer` in the instance when
present; the optional `cost` block of a solution is shown when present.

To run the shared schema-v3 development case and regenerate comparable figures:

```powershell
python -m unittest discover -s tests -v
python -m scripts.run_experiments --instance data/development.json --pilot-output results/pilot_v3.json --solution-output results/solution_v3.json --best-objective cost
python -m scripts.plot_results --instance data/development.json --pilot results/pilot_v3.json --results results/solution_v3.json --out figures/schema_v3
```

The generated `results/pilot_v3.json` records three seeds, 32 individuals and
80 generations for each method and objective. `figures/schema_v3/BENCHMARK.md`
has the matched-evaluation GA versus random baseline. Runtimes are not matched.
For a fixed-fleet 250-customer demonstration, use:

```powershell
python solver.py --instance data/benchmark_250.json --objective cost --population 32 --generations 80 --output results/benchmark_250_cost.json
python -m scripts.plot_results --instance data/benchmark_250.json --results results/benchmark_250_cost.json --pilot results/no_pilot_for_250.json --out figures/benchmark_250
```

The latter produces dataset, route, Gantt and utilisation figures, but no
convergence comparison or multi-seed benchmark until a separate 250-customer
pilot is run. `results/benchmark_250_cost.json` is one GA seed, not a certified
optimum or a gap measurement.

## Problem variant

Five physical vehicles, chosen by the GA from VW Caddy, Sprinter and MAN when
`model.fleet_mix_is_decision=true`, with repeated
sequential depot tours. Each customer order is indivisible and served once.
Each trip has both a weight and aggregate-volume limit of its assigned vehicle.
All customers are available at time zero. There is no daily time horizon.
The generator's two-Caddy, two-Sprinter, one-MAN development mix is only a
feasible witness. With `fleet_mix_is_decision=false`, as in the 250-customer
case, the given five vehicles are fixed: crossover, mutation, repair and
validation preserve their types and physical identities. The solver uses
`vehicles[].speed_kmh` when present, falling back to the legacy model speed.

The default objective is **estimated fuel litres**, proposed because the brief
supplies different fuel-consumption rates. It is a constant-rate distance proxy,
not a physical fuel model. Pure total distance and financial cost (fuel,
driver wage including overtime, maintenance) are also implemented. Agree the
final objective and time-horizon rules with the supervisor before a competition.
With unrestricted reuse and distance alone, the largest vehicle can simulate
smaller vehicles' routes, so smaller vehicles have no distance advantage.
Five vehicles are available; idle slots are permitted. With no shift horizon or
fixed fleet cost, the mix need not be unique or operationally optimal. The GA
reports the best solution found under a limited search budget.

## Representation and operators

A genotype contains three arrays: (1) a permutation of customer IDs; (2) physical
vehicle assignment indexed by customer ID; (3) five vehicle-type choices. Filtering
the permutation by each vehicle gives that vehicle's visit order. A dynamic
programming Split procedure inserts capacity-feasible trip boundaries. Repeated
trips are scheduled sequentially for the same physical vehicle.

Order crossover operates on the permutation. Uniform inheritance operates on
the customer-indexed assignments and vehicle types. Mutation changes order,
assignment or type; incompatible assignments are repaired to a vehicle that can
carry the whole order. Permutation mutation swaps or reverses visits. Tournament
size is three, crossover probability is 0.9, and each of the three mutation
probabilities is 0.3. Two elite candidates survive.
Bounded within-trip 2-opt improves routes. Population and generation counts are
CLI parameters. This is an educational GA, not a reproduction of published HGS.

Split is exact for boundaries of a fixed order/allocation under the implemented
additive capacities and unlimited horizon. It is not globally exact over all
permutations and allocations. With fixed per-vehicle fuel rate, minimizing each
vehicle's trip distance also minimizes its estimated fuel. Changing time-window,
release-time, refuelling or shift-limit assumptions requires a different decoder.

## Evidence

Seventeen algorithm tests cover independent exhaustive Split comparison, correct
customer-indexed allocation, coverage and overload rejection, multi-trip overlap,
parcel aggregation, type-dependent capacity/fuel, financial cost, fixed fleet,
per-vehicle speed and elitism. The generator repository has six complementary
tests. The schema-v3 pilot has 18 runs: three objectives, two search methods,
three seeds, population 32 and 80 generations. Both methods use 2,432 candidate
evaluations and the same decoder/2-opt; runtimes are not budget-matched. This is
development evidence, not a held-out comparison with the swarm team. Exact gaps
are unavailable because there is no certified optimum for this new instance.

The generator's proxy-data warning is inherited. No 3D packing, time windows
or road network is established. Long schedules are allowed; overtime beyond
eight hours is priced rather than treated as infeasible. The 10–50 stops per
trip range is audited, not enforced as a hard constraint.

## Research basis

See the separate findings repository for complete references. Relevant works
include Prins (2009) on memetic heterogeneous-fleet routing, Vidal (2022) on HGS,
Zhao et al. (2024) on multi-trip splitting, and Hvattum (2025) on split starts.
Our explicit three-array representation is a simpler design choice, not a claim that
those papers implement exactly this chromosome or this prototype.


## Cost and Evaluation Engine Calibration Notes

Cost inputs are assumptions pending supervisor-approved values:
- Driver wage: €20.00/h is a generic fallback, not a measured driver wage; per-vehicle wage values in an instance take precedence. Overtime is paid at double rate after 8 hours per the project brief.
- Fuel price: €1.65/L diesel (European Commission DG ENER Weekly Oil Bulletin EU weighted pump average).
- Maintenance: €50 (Caddy), €80 (Sprinter), €120 (MAN) per 1,000 km based on commercial fleet servicing and wear benchmarks; instance values take precedence.
- Volume buffer: configurable (default 0.10) to support Course Option 1 reserve loading.

