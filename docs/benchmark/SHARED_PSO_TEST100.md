# Match the PSO test100 inputs before comparing algorithms

The supplied [PSO plans directory](https://github.com/xsilentkiller/industrial-transport/tree/main/comparison/test100/plans)
contains result plans, not input datasets. For example,
`T_trips_c2_i0.2_s80__day_5001__s1.json` identifies
`cache/osm_days/test100/day_5001` as its input.

## Identified source

- Repository: `xsilentkiller/industrial-transport`.
- Frozen revision checked: `5d9bdb59e65de6d88393ac187c991cc6313a40c6`.
- Generator: `experiments.make_osm_days`, unchanged upstream code.
- Source set: `cache/osm_days/test100/day_5001..day_5100`.
- Data: 250 source OSM-road addresses per day, permuted in the source order,
  with fresh source-generator orders for each instance seed 5001–5100.
- Metric: the PSO team's `data/osm` directed road distances and durations.
  This differs from both `test_3001..3100` (haversine × 1.3) and our previous
  150–249-address road subsets. Equal seed numbers alone are not enough.
- Source road day: 08:00–24:00, 960 minutes; no separate last-delivery cutoff
  in these road parameters. This resolves the day-window identity for this
  linked input set, not every historical PSO dataset.

The pinned commit contains 619 plan files covering 62 day identifiers. Do
not present that snapshot as a completed 100-day, all-method/all-seed result
table. The generator defines all 100 input days independently of how many
results have been uploaded.

## Shared manifest, not a new dataset generator

[Source manifest](../../data/pso_osm_test100_source_manifest.json) is the manifest
produced locally by that unchanged upstream generator. It lists seven
source-file SHA-256 hashes per day, exactly in upstream's format. The
[provenance record](../../data/pso_osm_test100_provenance.json) pins the commit and
generator fingerprints. The team has confirmed that the manifest is identical
to Usama's across all 100 source days. This confirmation concerns the source
CSVs. Updating the GA shortfall coefficient changes converted GA JSON hashes,
not those confirmed source files.

No new PSO generator code was written. On an unchanged checkout of that
revision, run from the PSO repository:

```powershell
python -m experiments.make_osm_days
```

It also creates the separate tuning set; those cases are not part of this
test comparison. Do not tune the algorithm on final-test results.

## GA adapter and exact road matrices

`import_pso_osm_days.py` reuses Dorina's PR12 converter for orders, furniture,
coordinates and vehicles. PR12 is an explicit unmerged dependency; its code
is not re-authored here. The adapter adds road-matrix handling and preserves
the source kilometre/minute values by unit conversion only. It reschedules
the neutral reference tours using road times, preserves source checksums,
and never initializes from a published PSO result plan.

To obtain the importer without merging a teammate's PR:

```powershell
git fetch origin pull/12/head:refs/remotes/origin/pr12-importer
git worktree add --detach generated/pr12-importer origin/pr12-importer
python import_pso_osm_days.py --source <pso-repository>/cache/osm_days/test100 --base-importer generated/pr12-importer/import_pso_dataset.py --source-commit 5d9bdb59e65de6d88393ac187c991cc6313a40c6 --output generated/shared_pso_osm_test100_p500
python -m scripts.run_benchmark_comparison --manifest generated/shared_pso_osm_test100_p500/manifest.json --seeds 1 2 3 4 5 --generations 666 --output generated/pso_test100_p500_g666 --jobs 8
```

This runs **1,000 searches: 100 days × 5 search seeds × 2 ranking arms**,
666 generations per search, population 32. Nominal evaluations are
`32 + 666 * (32 - 2) = 20,012`, approximately PSO's 20,000 (0.06% more),
not exactly equal. Any initialization fallback/repair evaluations are also
counted and reported. No old 6,032-count cap truncates the run. Use a fresh
output directory to avoid reusing old EUR 2,000-coefficient results; the
runner rejects stale road imports and checks all source/configuration hashes.
Raw input copies and result JSON remain under ignored paths.
The two committed JSONs above are input manifests/provenance, not results.

## Measured parity check and remaining model mismatch

The pinned PSO day-5001, seed-1, tuned-trip plan reports operating cost
EUR 1,337.0238 and penalty EUR 0.08. GA recomputation on the rebuilt road
input reproduces operating cost **EUR 1,337.0238** exactly at reported
precision. This verifies a concrete plan/data/cost match, not algorithm
superiority or proof about every instance.

The same plan fails GA's strict reserved-volume rule. A separate audit using
physical capacity only (zero reserve) passed; that relaxation was used only
to diagnose cost parity, never in a GA experiment. Thus the reported money
can match while the feasible set and objective do not:

| Rule | Current GA | PSO defaults checked at the pinned revision |
|---|---|---|
| Minimum 10 stops | EUR 500 per missing stop | EUR 500 per missing stop |
| Maximum 50 stops | Hard | EUR 100 per extra stop |
| 10% volume reserve | Hard | EUR 100 per m³ above reserved-volume line |

The requested run deliberately retains GA's hard reserve and max-stop rules.
These remaining feasible-set/objective differences must stay visible in the
comparison; equal input data and a matched shortfall coefficient do not remove
them. The five search seeds match PSO's 1–5, with approximately the same
candidate-evaluation count. Different per-evaluation work and machines prevent
equal-runtime claims. Do not relabel older EUR 2,000-coefficient results.

## Suggested reply for the group (not sent)

> I checked the linked plans: they use OSM `day_5001..5100`, not the straight-line
> `test_3001..3100` set. I rebuilt the inputs with your unchanged
> `make_osm_days` generator at commit `5d9bdb5`; the team confirmed all 100
> source manifests match Usama's. The GA import now uses EUR 500 per missing
> stop and retains hard 90% volume / 50-stop limits. The requested full run is
> 100 days, both ranking arms, seeds 1–5, 666 generations. We will report actual
> evaluation counts and the remaining hard/soft-policy differences explicitly.
