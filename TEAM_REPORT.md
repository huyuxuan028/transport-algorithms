# Team Evolutionary: genetic algorithm for daily furniture delivery

**Team:** Subhan Hagverdiyev, Horváth Dorina Éva, HU Yuxuan.
**Repositories:** [transport-algorithms](https://github.com/huyuxuan028/transport-algorithms) (this report, solver, experiments), [transport-generator](https://github.com/huyuxuan028/transport-generator), [transport-findings](https://github.com/huyuxuan028/transport-findings), PSO team: [industrial-transport](https://github.com/xsilentkiller/industrial-transport).

## 1. Result in one table

100 shared test days, 5 search seeds per day, about 20,000 plan evaluations per run, 16-hour day from 08:00.

| Algorithm | Runs | Mean cost (EUR/day) | Runs with a penalty | Against PSO |
|---|---:|---:|---:|---:|
| Our GA before this work | 500 | 1,506.86 on the 436 clean runs | 64 (EUR 34,000 to 64,000 each) | 6.0% worse |
| PSO team, tuned variant | 500 | 1,421.01 | 148 (at most EUR 7.31) | reference |
| **Our GA now (giant-tour GA)** | 500 | **1,305.36** | **0** | **8.14% cheaper** |

- Every plan passes our unchanged evaluator with the stricter hard rules of section 2.
- Our previous GA failed on 64 runs and lost to PSO. We found the cause, replaced the decoder and the crossover, and measured the gain step by step (sections 4 to 6).

## 2. Task and rules

Each day 250 customers in Budapest receive furniture from one depot. The fleet is fixed and each vehicle may make several depot trips.

| Vehicle | Count | Payload (kg) | Volume (m³) | Wage (EUR/h) |
|---|---:|---:|---:|---:|
| VW Caddy | 2 | 680 | 3.1 | 12 |
| Mercedes Sprinter | 2 | 1,231 | 10.5 | 13 |
| MAN TGL truck | 1 | 5,480 | 42.7 | 16 |

- **Cost:** fuel (EUR 1.60/l) + maintenance per km + wages. The first 8 hours of each vehicle are paid at the regular wage and later hours at double wage. Each customer missing below 10 on a trip costs EUR 500.
- **Hard rules in our evaluator:** every order delivered once, payload, at most 90% of the cargo volume, at most 50 stops per trip, every vehicle back within 960 minutes.
- **PSO's rules differ in two points:** the 90% volume line and the 50-stop cap are soft there (EUR 100 per m³ and per stop). Ours is the stricter set, so our plans carry no volume or stop penalty under PSO's rules either (by rule comparison; we did not run PSO's evaluator on our plans). PSO's plans are not always valid under ours (section 3.2).
- **Data:** PSO's OSM road days `day_5001` to `day_5100`, with directed distance and duration matrices. We rebuilt them with PSO's unchanged generator and both teams confirmed identical file hashes for all 100 days ([SHARED_PSO_TEST100.md](docs/benchmark/SHARED_PSO_TEST100.md)).
- **Budget:** population 32 and 666 generations give 32 + 666 × 30 = 20,012 evaluations. One evaluation is one full decode of a customer order into a priced plan, for both teams.
- **PSO numbers** come from their published run table on branch `final-test-100`, commit `5abaf86`, tuned trips variant, 5 seeds per day.

## 3. Team, task distribution and collaboration

### 3.1 Who did what (figure 1)

```mermaid
flowchart LR
  subgraph HU[HU Yuxuan]
    H1[OSM road integration, PR 5]
    H2[16 h workday model and suite, PR 10]
    H3[PSO day import and benchmark runner, PR 13]
    H4[Research notes and design decisions, PR 6]
  end
  subgraph DO[Horváth Dorina Éva]
    D1[Cost evaluator with overtime, PR 2]
    D2[Minimum-stop penalty, PR 8]
    D3[PSO 100-instance import, PR 12]
    D4[Audit of PSO plans, PR 14]
  end
  subgraph SU[Subhan Hagverdiyev]
    S1[Figures, PR 1]
    S2[PSO dataset import, PR 7]
    S3[Soft stop policy, PR 9]
    S4[Workday penalty arm, PR 11]
    S5[Failure diagnosis and giant-tour GA]
  end
  PSO[(PSO team: instances, cost table, plans)]
  PSO --> H3
  PSO --> D3
  H3 --> S5
  D4 --> S5
  D1 --> S5
```

### 3.2 Collaboration that changed the work

- **With the PSO team.** We dropped our own dataset and adopted their instances, fleet and cost table. Both teams run the same 100 days and seeds 1 to 5. We aligned our short-trip penalty to their EUR 500.
- **Evaluator check (Dorina, [PR 14](https://github.com/huyuxuan028/transport-algorithms/pull/14), [PSO_TEST100_AUDIT.md](docs/benchmark/PSO_TEST100_AUDIT.md)).** Our evaluator reprices all 619 PSO plans published at that time with a maximum difference of EUR 0.00. So the two teams' costs are comparable. Only 429 of those 619 plans (69.3%) pass our hard rules. All 190 remaining plans exceed the 90% volume line, which PSO prices softly.

## 4. Starting point and its weaknesses

The previous GA used three arrays: a customer order, a vehicle for every customer, and vehicle types. A Split procedure [R13] then cut each vehicle's customers into trips, followed by one 2-opt pass and repair steps.

### 4.1 What we measured

| Weakness | Evidence (1,000 runs of the old GA on the same 100 days) |
|---|---|
| Fails to find a 16-hour plan | 64 of 500 runs in the penalty arm, on 34 different days. 488 of 500 in the feasibility-first arm. |
| Slow to become feasible | On our 225 penalty-arm runs (45 days), 24 never found a penalty-free plan; the others needed a median of 246 of 666 generations. |
| Expensive when it works | Clean runs average EUR 1,506.86, 6.0% above PSO. |
| Too many small trips | 16.1 trips and 836 km per day; Caddy trips carry 10.5 stops on average (201 clean runs). |

### 4.2 Root cause

1. **The vehicle is chosen per customer before trips exist.** Uniform crossover of that array mixes two parents' loads, so a child's Caddy and Sprinter loads rarely fit. Split then produces many short trips.
2. **Repair makes it worse.** The short-trip repair moves orders to the truck, which ends with days of 22 to 33 hours. The workday repair then cuts these into many tiny van trips, each paying the EUR 500 penalty. That plan is the fallback a failed run returns.
3. **Local search is too weak.** One 2-opt pass on distance does not optimise a cost in which wages are 84% of the total.


## 5. The improved algorithm

### 5.1 Architecture (figure 2)

```mermaid
flowchart TD
  A[Seeds: nearest neighbour, sweeps,<br/>small orders first, random] --> P[Population: 32 customer orders]
  P --> T[Tournament selection, 2 elites kept]
  T --> X[Crossover: 88% trip-preserving, 12% order crossover]
  X --> M[Mutation: swap, insert, reversal<br/>towards road neighbours]
  M --> D
  subgraph D[Decode = one evaluation]
    D1[Fleet-wide Split: cut the order into trips,<br/>each priced on its cheapest fitting vehicle type] --> D2[Polish each trip: directed 2-opt and Or-opt<br/>on cost, not distance]
    D2 --> D3[Assign whole trips to the 5 vehicles<br/>by marginal day cost incl. overtime]
    D3 --> D4[Merge two trips of one vehicle if cheaper]
  end
  D --> E[Unchanged evaluator: hard rules, EUR]
  E --> W[Write the improved order back into the chromosome]
  W --> F[Drop duplicate plans, keep best 32]
  F --> P
```

Code: [giant_tour.py](giant_tour.py) (504 lines), called from [solver.py](solver.py) for the shared road days, tested in [test_giant_tour.py](tests/test_giant_tour.py).

### 5.2 How each part answers a weakness

- **Order-only chromosome with fleet-wide Split.** The chromosome is one customer order, as in Prins [R13]. Split is a shortest-path computation over all cut positions. It first minimises missing stops, then cost, and prices every candidate trip on the cheapest vehicle type that can carry it. Trips therefore fit vehicles by construction. This removes root cause 1.
- **Whole-trip assignment.** Trips are assigned largest first to the vehicle with the lowest added day cost, including the step to double wage after 8 hours, then improved by moving and swapping whole trips. No customer is moved to another vehicle by a repair step. This removes root cause 2. The multi-trip assignment after Split follows the idea of Cattaruzza et al. [R15].
- **Local search on money.** 2-opt on directed road costs runs to convergence, and Or-opt moves chains of one or two customers. Both use time and distance priced in EUR. The improved order is written back to the chromosome, as in memetic algorithms [R13, R14]. This removes root cause 3.
- **Overtime-aware Split.** Sprinters work 947 of the 960 minutes on average, so most of their extra driving is paid double. Split therefore prices driving minutes 35% of the way towards the overtime rate. This single parameter was tuned (section 9).
- **Trip-preserving crossover.** A child keeps one to four complete trips of the second parent and the first parent's order for the rest. Good trips survive crossover, which order crossover does not guarantee.
- **Feasibility.** Search ranks plans by cost plus EUR 5 per minute beyond 960 minutes, and returns only plans inside the day. 490 of 500 runs already have a valid plan in the first population, and all have one by generation 31.

## 6. Measured gain

### 6.1 Step by step

40 runs on 20 test days that were not used during development (same days and seeds in every row).

| Step | Mean (EUR) | Failed runs | Seconds per run |
|---|---:|---:|---:|
| Old GA | 1,493.40 on 33 clean runs | 7 of 40 | not measured here |
| PSO tuned, same 20 days (5 seeds) | 1,420.11 | 0 | not compared |
| + giant-tour decode and trip-preserving crossover | 1,330.61 | 0 | 30 |
| + overtime-aware Split, Or-opt, trip merging (final) | 1,308.09 | 0 | 63 |

- A second branch built on dissolving whole trips reached 1,312.34 on the same runs. Combining it with the final variant gave no further gain, so we kept the simpler one.
- Tried and rejected because they did not lower the mean: population 16, 48, 64 and 100 at equal evaluations; customer moves between trips inside offspring; a higher workday penalty rate.

### 6.2 Full benchmark

| 500 runs, penalty arm | Our GA | PSO tuned |
|---|---:|---:|
| Mean | 1,305.36 | 1,421.01 |
| Median | 1,305.70 | 1,419.64 |
| Best run | 1,197.72 | 1,305.81 |
| Worst run | 1,419.32 | 1,559.73 |
| Standard deviation between seeds, mean over days | 12.44 | 18.04 |
| Gain per day | 4.3% to 12.5% cheaper | |

- The second arm (feasibility first) gives 1,305.48, so the ranking rule no longer matters.
- Without the 8 days used in development: 1,304.33 against 1,419.88, again 8.14% (460 runs).
- Evaluations per run: 20,012, or 20,013 when one start plan was repaired.

### 6.3 Where the money is saved

| Per day, mean | Old GA (201 clean runs, 45 days) | New GA (500 runs, 100 days) |
|---|---:|---:|
| Trips | 16.1 | 13.6 |
| Distance (km) | 836 | 658 |
| Overtime (vehicle hours) | 27.3 | 22.1 |
| Wages / fuel / maintenance (EUR) | 1,272 / 131 / 107 | 1,126 / 98 / 81 |
| Stops per Caddy trip | 10.5 | 16.8 |

Fewer and fuller van trips remove depot round trips. That cuts driving time, and through it overtime, which is the largest cost item.

## 7. Convergence study

Mean best cost of the 500 runs of the penalty arm, from each run's saved generation history.

| Generation | 0 | 25 | 50 | 100 | 200 | 300 | 400 | 500 | 600 | 666 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Mean best (EUR) | 1,395.41 | 1,366.77 | 1,354.71 | 1,340.28 | 1,326.24 | 1,318.48 | 1,313.40 | 1,309.72 | 1,306.85 | 1,305.36 |
| Above final | 6.90% | 4.70% | 3.78% | 2.68% | 1.60% | 1.00% | 0.62% | 0.33% | 0.11% | 0 |

```mermaid
xychart-beta
  title "Mean best cost over 500 runs (generation axis not to scale)"
  x-axis "Generation" [0, 25, 50, 100, 200, 300, 400, 500, 600, 666]
  y-axis "EUR per day" 1290 --> 1430
  line [1395, 1367, 1355, 1340, 1326, 1318, 1313, 1310, 1307, 1305]
  line [1421, 1421, 1421, 1421, 1421, 1421, 1421, 1421, 1421, 1421]
```


- **Seeds plus decoder already beat PSO's final mean.** Before any evolution, the best of the 32 decoded seed tours averages EUR 1,395. Evolution then removes a further EUR 90 (6.5%).
- **Diminishing returns.** 61% of that gain is reached by generation 100, 85% by generation 300 and 95% by generation 500. The last 66 generations add EUR 1.49 (0.11%).
- **Not fully converged, and we say so.** 83% of runs still improved after generation 600. The population keeps 22 distinct plans of 32 at the end, so the search has not collapsed.
- **Beyond the budget.** Four runs with 25 times the budget (500,000 evaluations, days 5001 and 5056, two seeds, an intermediate variant of the algorithm) improved a further 2.7% to 4.3%. Three of the four gained less than 0.5% after 10 times the budget.
- **Conclusion.** At 20,012 evaluations the algorithm is within about 3 to 4% of what it reaches with 25 times the budget.

## 8. How close to optimal, and a possible improvement

Measured on the 8 development days; not part of the benchmark claim.

| 8-day mean | EUR |
|---|---:|
| Computed lower bound: no valid plan can cost less | 1,148.88 |
| Best plans found (price-and-dive, about 25 min per day) | 1,270.17 |
| Giant-tour GA at the benchmark budget | 1,317.30 |
| PSO tuned | 1,434.01 |

- **Lower bound.** A Lagrangian bound: customer coverage is priced, and route continuity and the load rules are relaxed, so every valid plan costs at least this much. The optimum on these days lies between EUR 1,148.88 and 1,270.17, so our benchmark plans are at most 14.7% above the optimum on these days, and probably much closer. The bound was produced and self-checked with an AI research assistant and has not been independently reviewed.
- **Possible improvement.** Column generation over a pool of trips, a set-partitioning model solved with HiGHS, and a final GA polish, in the spirit of route-pool methods [R19]. One run per day is 3.6% cheaper on average than the benchmark GA and beats our best benchmark seed on all 8 days. It needs about 25 minutes per day and an external solver. It is a research prototype outside this repository.

## 9. Limitations and disclosures

- **Development days.** Days 5001, 5019, 5024, 5056, 5057, 5065, 5075 and 5096 guided design choices, and the Split overtime weight (0.35) was tuned on two of them. The gain is identical without these days (section 6.2).
- **Scope.** The new decoder is switched on only for the shared road days with this exact fleet. Other instances still use the old GA.
- **Runtime.** About 40 to 60 s per run on a free core of an Apple M1 in pure Python. The 122 s recorded in the benchmark was measured while other jobs shared the CPU. We make no runtime comparison with PSO.
- **Model.** No 3D packing, no time windows, no driver rest rules. Cost parameters are the PSO team's assumptions.
- **No optimality claim.** Section 8 brackets the optimum on 8 days only.
- **Older documents** in this repository describe the previous GA and earlier experiments. Where they differ, this report is current.

## 10. Reproduce

```bash
python3 -m unittest discover -s tests
python3 -m scripts.run_benchmark_comparison --manifest generated/shared_pso_osm_test100_p500/manifest.json --output generated/run_giant_tour --jobs 8
```

The inputs are built from the PSO repository as described in [SHARED_PSO_TEST100.md](docs/benchmark/SHARED_PSO_TEST100.md). The full run takes about 4 hours on 8 cores. Result tables: `results/giant_tour_test100/` (per-run summary, by-day comparison with PSO, convergence table).

## References

Full list with notes: [REFERENCES.md](docs/design/REFERENCES.md).

- **[R13]** Prins, C. (2004). A simple and effective evolutionary algorithm for the vehicle routing problem. *Computers & Operations Research* 31(12). https://doi.org/10.1016/S0305-0548(03)00158-8
- **[R14]** Vidal, T., Crainic, T. G., Gendreau, M., Prins, C. (2014). A unified solution framework for multi-attribute vehicle routing problems. *EJOR* 234(3). https://doi.org/10.1016/j.ejor.2013.09.045
- **[R15]** Cattaruzza, D., Absi, N., Feillet, D., Vidal, T. (2014). A memetic algorithm for the multi trip vehicle routing problem. *EJOR* 236(3). https://doi.org/10.1016/j.ejor.2013.06.012
- **[R19]** Subramanian, A., Penna, P. H. V., Uchoa, E., Ochi, L. S. (2012). A hybrid algorithm for the heterogeneous fleet vehicle routing problem. *EJOR* 221(2). https://doi.org/10.1016/j.ejor.2012.03.016
