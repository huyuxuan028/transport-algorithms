"""Learning-off control: deterministic local search from the same supplied plan.

Run after the refinement experiment. This distinguishes the neighborhood's
contribution from that of evolutionary search without claiming equal wall time.
"""
import argparse
import csv
import json
import time
from pathlib import Path

from scripts.build_workday_suite import HORIZON_MINUTES, SOURCE_SHA256
from cross_trip_search import CrossTripSearch
from scripts.run_workday_refinement import save_csv
from scripts.run_workday_shared_baseline import atomic_write, json_bytes, load_instance
from scripts.run_workday_shared_pilot import sha
from solver import candidate_metrics, validate_solution


def run(results, instances):
    config = json.loads((results/'run_config.json').read_bytes())
    for file, expected in config['source_files'].items():
        if sha(Path(file).read_bytes()) != expected:
            raise ValueError('Control requires the same frozen refinement code')
    manifest = json.loads(Path('data/shared_workday_16h_manifest.json').read_bytes())
    output = results/'local_control'
    output.mkdir(exist_ok=True)
    rows = []
    for case in config['cases']:
        if case == 250:
            raw = Path('data/shared_pso_250_road.json').read_bytes()
            if sha(raw) != SOURCE_SHA256:
                raise ValueError('Parent attachment checksum differs')
            instance = json.loads(raw)
            instance['model']['time_horizon_minutes'] = HORIZON_MINUTES
        else:
            entry = manifest['instances'][case]
            instance = load_instance(instances/entry['file'],entry)
        source = results/'cases'/f'{case:03d}_ga_seed_{config["seeds"][0]}.json'
        payload = json.loads(source.read_bytes())
        initial = payload['result']['baseline_decoded']
        validation = validate_solution(instance,initial['transports'],initial['fleet'])
        if validation['cost'] != initial['cost']:
            raise ValueError('Initial score differs')
        candidate = initial
        search = CrossTripSearch(instance,None,None,['dissolve','relocate'])
        history = [dict(combined_evaluations=1,**candidate_metrics(candidate,HORIZON_MINUTES))]
        start = time.perf_counter()
        while search.trials+1 < config['evaluation_budget']:
            before = search.trials
            candidate = search.improve(candidate,min(40,config['evaluation_budget']-1-search.trials))
            history.append(dict(combined_evaluations=search.trials+1,
                                **candidate_metrics(candidate,HORIZON_MINUTES)))
            if search.trials == before:
                break
        elapsed = time.perf_counter()-start
        final = validate_solution(instance,candidate['transports'],candidate['fleet'])
        if final['cost']['total_eur'] > validation['cost']['total_eur']:
            raise ValueError('Control worsened the supplied plan')
        row = dict(case=case,customers=len(instance['customers'])-1,method='local_only',
                   feasible=True,**{k:final['cost'][k] for k in ('real_cost_eur','penalty_eur','total_eur')},
                   combined_evaluations=search.trials+1,local_trials=search.trials,
                   insertion_positions=search.elimination_work['insertion_positions'],
                   runtime_seconds=elapsed,exhausted_neighborhood=search.trials+1 < config['evaluation_budget'],
                   initial_plan_sha256=payload['record']['initial_plan_sha256'])
        atomic_write(output/f'{case:03d}.json',json_bytes(dict(record=row,best=candidate,
            validation=final,history=history,source_checkpoint_sha256=sha(source.read_bytes()),
            source_run_config_sha256=sha((results/'run_config.json').read_bytes()),
            local_control_sha256=sha(Path(__file__).read_bytes()),counts=search.counts)))
        rows.append(row)
        save_csv(output/'summary.csv',rows)
        print(f'case {case}: local only total={row["total_eur"]}, counts={row["combined_evaluations"]}',flush=True)
    atomic_write(output/'README.md',b'''# Learning-off control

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
''')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results',type=Path,required=True)
    parser.add_argument('--instances',type=Path,default=Path('generated/shared_workday_16h_pilot_local'))
    args = parser.parse_args()
    run(args.results,args.instances)
