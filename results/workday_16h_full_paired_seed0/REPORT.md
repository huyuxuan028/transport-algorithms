# Budapest shared cases 000-099: seed-0 GA comparison

All 200 final schedules passed revalidation. On the penalty-inclusive
objective, relocate-only recorded **52 wins, 0 ties,
and 48 losses** across 100 pairs. The median paired penalty
reduction (original minus relocate) was **EUR 0.00**.

| Arm | Mean operating cost (EUR) | Mean soft penalty (EUR) | Mean total objective (EUR) | Mean recorded runtime (s) | Zero penalty |
|---|---:|---:|---:|---:|---:|
| Original GA | 1,340.64 | 119,220.00 | 120,560.64 | 91.86 | 52/100 (52%) |
| Relocate only | 1,339.76 | 68,180.00 | 69,519.76 | 40.86 | 46/100 (46%) |

Cases have 150-249 addresses. Each pair shared the same verified initial
schedule, seed 0, population 32, a limit of 200 generations, and a cap of
6,032 counted operations. Swap was disabled. One GA candidate evaluation
and one cross-trip trial each debit one unit, with different computational
costs. The per-run CSV gives GA evaluations and local trials separately.

Reused 100 original and 25
relocate-only checkpoints after checking instance and initial-plan hashes,
solver fingerprints, and settings. Runtimes retain the original measurement
conditions for reused checkpoints. The means are descriptive because the
runs were recorded in different batches with parallel workers.

To reproduce from the repository root, use a fresh output directory:

```powershell
python run_workday_large_seed0.py --instances generated/shared_workday_16h_pilot_local --output generated/paired_repro --cases 0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31 32 33 34 35 36 37 38 39 40 41 42 43 44 45 46 47 48 49 50 51 52 53 54 55 56 57 58 59 60 61 62 63 64 65 66 67 68 69 70 71 72 73 74 75 76 77 78 79 80 81 82 83 84 85 86 87 88 89 90 91 92 93 94 95 96 97 98 99 --jobs 8
```

To resume, use the same command and output directory with `--resume`.

[Per-run summary](summary.csv) · [Paired differences](paired_deltas.csv) ·
[Aggregate statistics](totals.json)
