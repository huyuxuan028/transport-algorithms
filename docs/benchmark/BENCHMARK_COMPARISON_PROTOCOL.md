# Ranking comparison: explicit data and pending shared rules

The latest supplied PSO plans link has now been identified as the OSM-road
`day_5001..day_5100` set. Use that exact input family for comparisons with
those plans; preserve other datasets' labels and existing results. See
[SHARED_PSO_TEST100.md](SHARED_PSO_TEST100.md) and its source manifest.
This identifies a concrete comparison input, not an approval of all shared
constraints or a new universal interpretation of the course specification.

`run_benchmark_comparison.py` requires an explicit source:

- `--manifest`: Dorina PR12's 100 imported `test_3001..test_3100` instances,
  250 customers each, PSO's haversine distance multiplied by 1.3. This is not
  an unscaled Euclidean distance matrix.
- `--instance`: one explicitly selected instance, such as the road-250
  extension. Road times are used only when a duration matrix is present.
- `--manifest` also accepts the verified adapter's
  `pso_osm_test100_day_5001_5100` road-day set. It requires all 100 named
  cases with actual duration matrices, instead of treating them as straight
  lines. `import_pso_osm_days.py` provides this adapter using Dorina's
  existing order/fleet import code, without modifying the source generator.

The two arms are the original feasibility-first ranking and
`horizon_penalty_eur_per_minute=5` from Subhan's merged PR11. No relocate,
dissolve or swap operator is enabled in either arm. That isolates the
ranking change. Requested defaults: population 32, 666 generations, search seeds
1, 2, 3, 4 and 5. The full 100-instance comparison therefore plans 1,000 runs.
The CLI rejects fewer than 600 generations or fewer than three distinct
seeds. Source-instance seeds and search seeds are different quantities.

There is no old 6,032-operation cap: keeping it would truncate the requested
666 generations. Nominal evaluations are 20,012 per run, versus PSO's 20,000.
Actual initialization/fallback evaluations and timings are reported rather
than forcing the nominal count by truncating a generation. Generation-matched
search is not equal CPU or wall-clock work.
The priced overrun guides population selection; returned plans still pass
the original hard horizon validator. Its search penalty is not money and
does not relax the returned plan's feasibility requirements.

## Data preparation and dependency

The team has confirmed source-manifest parity with Usama for all 100 OSM days.
The current road adapter overrides the inherited shortfall coefficient to
EUR 500, retaining hard 90% usable volume and a hard 50-stop limit. These
are the requested GA settings; the remaining PSO soft-rule differences are
intentional disclosures, not a reason to silently relax GA's hard limits.
Regenerate converted JSONs into a new directory because their hashes change.

Dorina's PR12 is still open at the time of this check. Its importer was read
at commit `caaadfeff06861e238cc21b5cee0043f38ff4d90`; its work is not copied into
this code PR. Local generated inputs use that importer and the PSO team's
original `experiments.make_instances --set test` generator. All 100 inputs
passed instance validation. They are generated artifacts, not committed
benchmark results or newly sampled substitutes for the PSO test seeds.

After PR12 is available, the import command is:

```powershell
python import_pso_dataset.py --batch-source <pso-repository>/instances/test --batch-output generated/dorina_pso_test
```

## Historical straight-line imports have separate day rules

The importer preserves PSO's day-window metadata, but its default
`time_horizon_minutes` is null. A null horizon would make the horizon-penalty
comparison meaningless, so the runner rejects it. Supply an agreed finite
horizon during import or with `--horizon-minutes`.

PSO source metadata currently describes a 900-minute return and a separate
840-minute last-delivery cutoff. The GA solver currently enforces only its
single `time_horizon_minutes` bound, not that separate cutoff. Do not claim
full GA–PSO day-rule parity simply by specifying 900 or 960. The PR12 review
also identifies different stop penalties and hard/soft capacity policies.
Those historical straight-line rules must not be confused with the current
OSM set's 960-minute horizon and absent last-delivery cutoff.

Once those choices are explicit, a command can be configured as follows:

```powershell
python -m scripts.run_benchmark_comparison --manifest generated/dorina_pso_test/manifest.json --horizon-minutes <agreed-minutes> --output generated/headline_comparison --jobs 8
python -m scripts.run_benchmark_comparison --instance data/shared_pso_250_road.json --horizon-minutes 960 --output generated/road_extension_comparison --jobs 4
```

The requested full shared-road comparison is:

```powershell
python -m scripts.run_benchmark_comparison --manifest generated/shared_pso_osm_test100_p500/manifest.json --seeds 1 2 3 4 5 --generations 666 --output generated/pso_test100_p500_g666 --jobs 8
```

Use `--dry-run` to validate inputs and create a reviewable configuration and
planned-run count without solving; use `--resume` with the same code, inputs
and settings. Raw JSON checkpoints, source/effective input hashes and CSV
summaries are written to the selected output directory. `generated/` and
new `results/` files are ignored. Previously tracked main-branch artifacts
are not deleted. PR13's newly added raw result JSONs are removed from its
final code diff while retained locally.

The earlier road EUR 83,696 result used a different search configuration and
200-generation/count protocol. It is historical extension evidence, not a
matched-budget baseline for this 600-generation ranking comparison. The
teammate's EUR 1,500 claim has not been independently reproduced in this
pass; do not present it as a fresh measured result.
