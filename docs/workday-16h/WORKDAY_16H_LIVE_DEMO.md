# Budapest Delivery Scheduling — GA Project Demonstration

**Update, 2026-11-29:** the full 100-instance paired study is now complete.
Use the [current nine-slide deck](../../results/workday_16h_full_paired_seed0/PRESENTATION.html)
and [updated results](WORKDAY_16H_BENCHMARK.md) for presentation.
Both arms have 100/100 validated schedules; relocate wins 52 and loses 48.
The material below preserves the earlier 25-pair demonstration and its
then-current limitations.

```mermaid
flowchart TD
    A["Frozen road instance + validated supplied schedule"] --> B["Initialize 32: supplied plan + repaired randoms using the decoder below"]
    B --> F["Keep best; preserve 2 elites"]
    C["Decode offspring: DP Split per vehicle"]
    C --> D["2-opt + short-trip repair; schedule depot tours"]
    D --> E["Constraint handling: capacity / stop limits in decoding; rank by workday excess, then total objective"]
    F --> G{"200 generations or 6,032 combined counts reached?"}
    G -- No --> H["Tournament selection; order crossover; allocation crossover; mutation + compatibility repair"]
    H --> C
    E --> I{"After offspring generation: relocate enabled, feasible best and budget left?"}
    I -- Yes --> J["relocate trials: reschedule affected vehicles; full constraint check; accept only lower total objective; update population"]
    I -- No --> F
    J --> F
    G -- Yes --> K["Final full validation + saved result / history"]
```

The diagram shows the benchmark path in [solver.py](../../solver.py) and
[cross_trip_search.py](../../cross_trip_search.py). **DP Split** chooses contiguous trip
boundaries for a fixed order/allocation, prioritizing soft-stop shortfall and then
distance; it is not a global optimum certificate. **relocate** moves one customer
between trips and is enabled only in the comparison arm; swap is disabled.

**Problem and protocol.** Serve each customer exactly once with a fixed available
fleet, payload and usable-volume limits, at most 50 stops per trip, and depot return
within 960 minutes. Minimize **operating cost + soft penalty**: trips below 10 stops
incur EUR 2,000 per missing stop. Each pair uses the same supplied start and seed,
population 32, up to 200 generations and 6,032 combined counts.

| Demonstrated result | Existing evidence |
|---|---|
| **100 instances, 150–249 addresses, original GA, seed 0:** 100/100 hard-feasible; 53 improved over the supplied start; 52 ended at zero penalty. | [Run summary](../../results/workday_16h_shared_baseline_seed0/summary.csv), [initial-to-final analysis](../../results/workday_16h_shared_baseline_seed0/analysis/initial_vs_final.csv) |
| **25 paired large instances, 225–249 addresses, seed 0:** both arms 25/25 hard-feasible; relocate won 25/25 on total objective; median paired penalty reduction **EUR 124,000**. | [Paired differences](../../results/workday_16h_large_seed0/paired_deltas.csv), [report](../../results/workday_16h_large_seed0/REPORT.md) |
| **Mean operating / penalty / total (EUR), these 25 pairs:** original **1,778.96 / 252,240 / 254,018.96**; relocate **1,730.96 / 147,600 / 149,330.96**. Neither arm reached zero penalty. | [Per-run costs](../../results/workday_16h_large_seed0/summary.csv) |

**Best objective over the first 200 generations**

![Best objective over the first 200 generations](../../results/workday_16h_shared_baseline_seed0/analysis/convergence.svg)

The upper panel summarizes median percentage reductions in best objective relative
to generation 0 by instance size; the lower panel compares supplied-to-final
objectives. Generation 0 is initialization. Evidence: [size groups](../../results/workday_16h_shared_baseline_seed0/analysis/size_groups.csv)
and [trace summary](WORKDAY_16H_BENCHMARK_TRACE.csv).

**Interpretation and limits.** Original-GA progress was concentrated below 200
addresses; all 25 large originals retained their supplied routes. Relocate improved
all 25 under this protocol. This is a GA study, with no certified optimum or
algorithm-level GA–PSO comparison. The full 100-instance paired study is unfinished;
multi-seed checks cover five distinct instances. Penalty reduction is not cash
savings. GA evaluations and local trials have different costs; timings are
descriptive. [Full protocol and reproduction scope](WORKDAY_16H_BENCHMARK.md):
commands generate instances and run solvers; some analysis outputs are supplied
separately. Trace checkpoint paths identify original records omitted from the PR
for the three new result directories; existing pilot records remain tracked.

**Team contributions — to be completed by the team**

| Member | Contribution | Evidence / deliverable |
|---|---|---|
| __________________ | __________________ | __________________ |
| __________________ | __________________ | __________________ |
| __________________ | __________________ | __________________ |
