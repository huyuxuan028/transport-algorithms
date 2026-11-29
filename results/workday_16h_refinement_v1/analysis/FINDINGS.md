# Refinement findings

All 75 searched final schedules revalidated on 5 selected cases and 3 search seeds.

| Hybrid versus | Wins | Ties | Losses |
|---|---:|---:|---:|
| random | 15 | 0 | 0 |
| ga | 10 | 0 | 5 |
| ga_relocate | 14 | 0 | 1 |
| ga_dissolve | 13 | 0 | 2 |

Against the deterministic local-only control: 3 wins, 0 ties, 12 losses over the same case/search-seed comparisons.
Repeating one control value against several seeds does not create independent control runs.

Paired outcomes use the penalty-inclusive objective; operating costs and penalties are recorded separately.
Selected cases overlap and share a parent dataset. Case 099 seed 0 was used during development. No p-value, independent held-out reliability, optimum, or GA–PSO claim.
Three seeds are preliminary repeated-search evidence. Identical large-case results can arise from deterministic initialization and neighborhood moves, not necessarily genetic learning.
Internal insertion work and different per-trial costs prevent an equal-work interpretation of the combined-count ceiling.

Next decisions: retain the new operator as optional; investigate GA/local budget allocation, residual penalties and backtracking insertion before a wider frozen validation.
