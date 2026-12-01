# Supervisor review: current workday study

Review date: 2026-11-29. The older sections below describe earlier experiments;
their unlimited-horizon and pending-integration statements are historical.
The current code enforces a 960-minute workday and includes cross-trip search.

**Refinement update:** added optional atomic short-trip elimination, completed
75 selected-case/seed/method runs plus five local-only controls, revalidated
all final schedules, and passed 59 regression tests. Full-parent hybrid mean
score is EUR 83,695.80 versus GA EUR 251,860.50, with residual EUR 82,000
penalty. The new method is not uniformly better: GA remains better on the
199-address case. Local-only also slightly beats hybrid on the larger
selected cases, limiting genetic-learning claims.
[Current evidence and attribution](../workday-16h/WORKDAY_16H_BENCHMARK.md#refinement-v1-completed-multi-seed-ablations).
There is now same-model random-search and operator-ablation evidence and
three-seed evidence on five selected cases, including all 250 addresses.
The entire 100-instance suite has not been repeated across seeds with the
new configuration. GA–PSO alignment, human review and presentation rehearsal
remain outstanding. No grade is certified by these results.

## Repository index

These four project repositories were accessible through GitHub on the review
date. This is the known project inventory, not a claim to enumerate every
repository belonging to every teammate.

| Repository | Role | Review entry |
|---|---|---|
| [transport-algorithms](https://github.com/huyuxuan028/transport-algorithms) | GA, evaluator, road integration, experiments | This README; `solver.py`; `cross_trip_search.py` |
| [transport-generator](https://github.com/huyuxuan028/transport-generator) | Original generator and shared schema | Generator README; current frozen suite is built here by `build_workday_suite.py` |
| [transport-findings](https://github.com/huyuxuan028/transport-findings) | Research and original formulation | Read alongside this repository's newer research and decisions |
| [industrial-transport](https://github.com/xsilentkiller/industrial-transport) | PSO team's code and shared source input | Same instance hashes, evaluator and budgets required for comparison |

## Acceptance evidence and remaining gaps

| Instructor requirement | Concrete evidence | Remaining acceptance gap |
|---|---|---|
| See all repositories | Linked inventory above | Team confirms no additional project repos and checks supervisor access |
| Collaboration within/between teams | Shared PSO input and frozen hashes; existing git commits; documented contributions below | Human peer review, PSO output handoff and rehearsal are still required |
| Complete constraints at scale | 100 original-GA schedules; full paired runner; independent schedule validation | Only the stated model is covered; no 3D packing, rests, truck restrictions or time windows |
| Stable convergence | Generation histories plus count-aligned size-group plots; report flat incumbents explicitly | A flat trace is stagnation evidence, not quality certification; full-suite repeated search seeds still needed |
| Research and decisions | [Research audit](RESEARCH_AND_ALGORITHM.md), [references](REFERENCES.md), [decisions](DESIGN_DECISIONS.md) | Full-paper reading and team understanding cannot be certified by code |
| Acceptable presentation | [Current talk](PRESENTATION.md), generated standalone slide deck and figures | Team rehearses timing and each member explains their work |

Current constraints: exact-once delivery, indivisible demand, fixed physical
fleet, payload and buffered volume, sequential depot trips, maximum 50 stops,
and final return by minute 960 are hard rules. Minimum 10 stops is soft at
EUR 2,000 per missing stop. Regular wages cover 480 minutes, then double pay.
A 16-hour cap is an experimental rule; this does not establish realistic
driver rest compliance. Soft penalties are search scores, not cash expenses.

## Collaboration evidence and handoff

Existing records credit HU Yuxuan with road integration, schedule audit,
workday suite and benchmark reporting; Subhan with soft-stop repair and GA
experiments; Dorina with cost separation. These are historical documented
contributions, not newly requested reviews or fabricated acknowledgments.
Show relevant commits and ask each author to explain their own change.

For the PSO handoff supply the manifest, all 100 case JSONs, the checksum of
the road attachment, the same validated initial routes, cost rules, and seed /
budget settings. Request per-run final routes, cost components, timings and
best-so-far histories. Validate PSO routes with `validate_solution` before
comparing. No new PSO runs or cross-team messages were performed in this pass.
GA evaluations and relocation trials have different costs; agree an additional
wall-time protocol before claiming a speed advantage.

The PSO team's [current README](https://github.com/xsilentkiller/industrial-transport/blob/main/README.md)
was inspected on 2026-11-29. It documents a soft 90–100% volume band,
EUR 500 per missing stop and a soft excess-stop penalty. Our study enforces
the 10% reserve and maximum 50 as hard constraints and uses EUR 2,000 per
missing stop. Their [road parameters](https://github.com/xsilentkiller/industrial-transport/blob/main/data/road_ga/params.json)
confirm 08:00–24:00 but do not alone resolve all penalty defaults. Their
100-day experiments also use different instance-generation protocols from
our 150–249-address subsets. Reusing a parent road input does not make these
experiments directly comparable. Freeze one agreed configuration before a
new joint benchmark; preserve existing results under their original labels.

## Earlier supervisor requirements and evidence

| Requirement | Evidence | Remaining work |
|---|---|---|
| Repositories and review | Separate code PR #5 and research PR #6 in transport-algorithms; generator and findings repositories retained | Teammates review changes; keep final findings synchronized after merge |
| Collaboration | Adopt PSO team's customers, vehicle fleet and parameters; reuse Subhan's updated importer | Agree checksum, stop policy, snapping and evaluation budget with PSO; do not build a second independent dataset |
| Road distances at intended scale | 251x251 directed matrices retained unchanged; stale embedded PSO-plan metrics rescheduled and validated | Local graph is simplified; ORS adapter exists but no live ORS run is claimed |
| Complete constraints | Revised branch uses soft minimum 10 with EUR 2,000 per missing customer and hard maximum 50, alongside capacity, reserve, coverage and overtime | Revised code needs separate review/merge; no realistic working-day/rest feasibility claim |
| Convergence | Subhan's 30-run pilot revalidated; five cost-GA seeds, population 32, 200 generations and 6,032 evaluations each | One instance and five cost-GA seeds do not establish broad reliability; historical hard-stop studies are distinct |
| Research/design | Explain permutation/allocation, distance-optimal contiguous Split, directed 2-opt, seeding and ablations | Each member must read sources and explain mechanism; integrate Subhan's forthcoming references |
| Presentation | New results and clear limitations, shared-city route map and reproducible commands | Team rehearsal and each member's understanding remain human tasks |

The old 1km² Keleti scenario is an early prototype, not the shared benchmark.
Old Keleti figures and costs are not relabeled as shared-data experiments.
PR #4 has already merged; its old conflict warning is obsolete. No grade is promised.

The old hard-stop run exposed unbounded work duration with a 51.17-hour vehicle
span. The new best cost-GA plan reduces the maximum to 18.69 hours, which still
does not establish a realistic working day.
Paying overtime makes that schedule costed, not a credible single working day.
Before claiming a realistic complete solution, agree whether the planning horizon
is multiple days and implement the corresponding day/rest constraints, or agree
a finite shift horizon. The instructor's overtime allowance alone specifies neither.


## Current acceptance evidence

The old 25-run,80-generation hard-stop evidence is historical. Subhan's revised
soft-stop pilot has 30 runs (three objectives, two methods, five seeds), with
32 individuals,200 generations and 6,032 evaluations per run. HU revalidated all
30 saved plans; the five cost-GA runs have mean real cost EUR 1,473.39, best
EUR 1,461.07, sample SD EUR 7.45 and zero penalties. This is artifact verification,
not a second independent GA execution. The soft-repair source branch requires
separate code review/merge; this documentation PR does not merge its code.

The fixed PSO-team plan was rescheduled on the road matrices: real cost
EUR 1,472.0597 and overtime 28.4723vehicle-hours. Its customer ordering and vehicle
assignments were not reoptimized. The corrected attachment changes the PSO audit
block only; a new whole-file hash and unchanged-matrix checks are supplied.

Before merge: review the six updated docs, verify the pilot source commit and
corrected-road checksum, and have a teammate review the reference audit.
Do not treat a fixed-plan reference comparison as a new multi-seed PSO benchmark.
