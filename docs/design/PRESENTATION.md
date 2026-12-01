# Current presentation — refinement and 100-case evidence

Latest: [extended offline slide deck](../../results/workday_16h_refinement_v1/PRESENTATION.html),
with the completed 75-run repeated-search study, five local-only controls,
current full-250 dataset/schedule/capacity figures and Chinese speaker notes.
Use it for the current findings. The earlier nine-slide deck below is the
preserved 100-case study snapshot. Rehearse the extended deck for about
12–15 minutes, or select a shorter path and retain the figures as backup.

The refinement extension adds an optional short-trip elimination operator,
same-model random/GA baselines and three-seed ablations on four subsets and
the full 250-address parent. Generate the extended deck after all runs finish:

```powershell
python -m scripts.run_workday_local_control --results results/workday_16h_refinement_v1
python -m scripts.analyze_workday_refinement --results results/workday_16h_refinement_v1
python -m scripts.plot_workday_refinement --results results/workday_16h_refinement_v1
python -m scripts.build_workday_presentation --refinement results/workday_16h_refinement_v1
```

This writes a separate `results/workday_16h_refinement_v1/PRESENTATION.html`,
preserving the earlier 100-case snapshot. Show mean and spread, residual
penalties and failed improvement claims, alongside the new mechanism.
See [Chinese explanation prompts](STUDY_GUIDE_ZH.md). Human understanding
and collaboration still need demonstration by the team.

The extended deck also includes a learning-off control when its outputs
are present. Explain whether genetic offspring actually improve on the
same neighborhoods alone. A local-only win is a finding to discuss, not
a result to omit. The control has one deterministic run per case, not
three independent runs.

Use the generated [offline slide deck](../../results/workday_16h_full_paired_seed0/PRESENTATION.html)
for the current talk. It has nine slides, embedded figures, keyboard navigation,
Chinese speaker notes (`N`) and a browser print layout for PDF export. It needs
no server or network to display the slides; repository links need internet.

Regenerate only after the full experiment and audit complete:

```powershell
python -m scripts.analyze_workday_paired --instances generated/shared_workday_16h_pilot_local --results results/workday_16h_full_paired_seed0 --figures
python -m scripts.build_workday_presentation
```

## Suggested 8-minute talk

1. **Problem and scale (40 seconds).** Fixed five-vehicle fleet, multiple trips,
   150–249 addresses across 100 frozen cases. Search seed 0 is used throughout.
2. **Repositories and collaboration (50 seconds).** Open the four links in
   [the review checklist](REQUIREMENTS_AND_READINESS.md); show actual commits
   and documented contributions. Peer review is a real remaining task.
3. **Constraints (60 seconds).** Explain capacity reserve, exact coverage,
   maximum 50, soft minimum 10, 960-minute return limit, and wages after 480.
   Separate operating money from penalties.
4. **Design and research (70 seconds).** Trace permutation/allocation through
   Split, repair and cost. Explain relocation and two elites. Cite the research
   audit and its reading-status limits; do not claim HGS reproduction.
5. **Protocol (50 seconds).** Same instance, initial schedule and seed within
   pairs; population 32; up to 200 generations; 6,032 combined counts. Counts
   differ in runtime cost. Reuse is verified artifact reuse, not a new execution.
6. **Results (60 seconds).** Show full-suite costs, wins/losses by size and
   zero-penalty counts from the generated table. All 200 final schedules are
   required to pass validation before the deck can be generated.
7. **Convergence (60 seconds).** Use the count-aligned curves. A monotone
   incumbent comes from elitism; a flat curve can be stagnation. Single-seed
   evidence does not establish general stability or optimality.
8. **Cross-team next steps (50 seconds).** Unify the documented GA/PSO reserve,
   stop rules and penalty settings; revalidate matched outputs. Repeat search
   seeds and rehearse. No current direct GA–PSO superiority claim.

Evidence: [paired report](../../results/workday_16h_full_paired_seed0/REPORT.md),
[independent audit](../../results/workday_16h_full_paired_seed0/analysis/audit_totals.json),
[size groups](../../results/workday_16h_full_paired_seed0/analysis/size_groups.csv),
[research](RESEARCH_AND_ALGORITHM.md), [decisions](DESIGN_DECISIONS.md).

## Historical talk — before the finite workday study

We now share the PSO team's 250 Budapest customer records, five fixed vehicles,
and operating parameters. My work focused on the OSM road integration, interactive
route map, reference-plan audit and documentation. Dorina implemented the cost
separation, and Subhan developed the soft-stop repair and ran the new experiments.

Our chromosome represents customer order and physical-vehicle allocation. Split
creates capacity-feasible depot trips. The revised soft-mode decoder prioritizes
fewer missing customers, then distance, and enforces a hard maximum of fifty.
Short trips are repaired by cheapest insertion, and spatial group mutation
moves nearby compatible customers. This is a simplified educational GA, not HGS.

The agreed rule allows trips below ten customers with a two-thousand-euro penalty
per missing customer. Real operating cost is reported separately from the total
optimization score. Subhan ran five cost-GA seeds with 32 individuals and 200
generations, using 6,032 candidate evaluations per run. I checked the stored plans:
mean real cost is approximately 1,473.39euros, best 1,461.07, with zero penalties.

I also corrected the embedded PSO-team reference plan by rescheduling the same
routes on the road matrices. Its real cost is 1,472.06euros and overtime 28.47
vehicle-hours. This is a fixed reference-plan re-evaluation, not a new PSO run.
The revised JSON changes only this audit block; the road matrices remain identical.

The best new GA plan uses all five vehicles, but its longest work span is still
about 18.69hours. Road times are estimates and truck/turn restrictions are incomplete.
Our next steps are broader comparisons, cost-aware decoding and realistic horizon
modeling. The old 80-generation hard-stop results are historical, not the new study.

Show: current result artifact and per-seed table; Split and repair implementation;
convergence; road-route visualization; shared rules and individual contributions.
The old three-vehicle map remains an old-result map until regenerated from the new
solution. Do not display its EUR 1,926.69/51-hour figures as current results.
