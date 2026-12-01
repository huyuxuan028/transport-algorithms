# GA ranking comparison — completed run records

1000 searches recorded over 500 case/seed pairs.
Both arms use GA. PSO is the external comparison method, not the solver executed here.

| Arm | Runs | Feasible | No feasible result | Errors | Zero penalty | Mean feasible total EUR |
|---|---:|---:|---:|---:|---:|---:|
| feasibility_first | 500 | 500 | 0 | 0 | 500 | 1305.4828 |
| horizon_penalty_5 | 500 | 500 | 0 | 0 | 500 | 1305.3639 |

Means and SDs condition on feasible results; failed searches remain in the denominator above.
See aggregates.csv and paired_differences.csv. Raw checkpoints are excluded from the code PR.
With population 32 and 666 generations, nominal evaluations are 20,012. Any extra initialization feasibility-repair evaluations are counted and reported, not hidden.
This is approximately, not exactly, PSO's 20,000 evaluations. Different machines/evaluation costs preclude equal-runtime claims.
For the shared OSM test100 set, input manifest parity has been confirmed by the team for all 100 days. GA retains hard reserve/max-stop limits while PSO uses soft penalties; this policy difference must remain visible.
No certified optimum, same-feasible-set or automatic GA–PSO superiority claim is made.
