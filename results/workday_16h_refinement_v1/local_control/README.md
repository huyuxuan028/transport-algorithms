# Learning-off control

One deterministic local-only run per selected case, starting from the same
validated supplied plan. No evolutionary offspring, crossover or mutation.
Both dissolve and relocate are enabled, up to 6,032 combined counts including
one seed evaluation. Stops early when the enumerated neighborhood is exhausted.
This is not a proof of local optimality over all possible insertions. Internal
insertion positions and actual consumed counts are reported. Work costs and
runtime differ from GA evaluations; no equal-wall-time claim. Repeating this
deterministic control across search seeds would duplicate the same run.
Compare each row with the same case and each hybrid search seed, not just the
best seed. Stronger hybrid performance is evidence only on these selected
exploratory cases; equality exposes lack of measured evolutionary benefit.
