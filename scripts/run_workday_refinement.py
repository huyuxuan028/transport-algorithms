"""Multi-seed, same-model baselines and atomic-elimination ablations.

The 250 entry is the full parent instance, not suite case 250. Checkpoints
are independently revalidated on resume. Different trial types have different
work costs; this experiment does not claim equal runtime budgets.
"""
import argparse
import csv
import io
import json
import platform
import statistics
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from scripts.analyze_workday_paired import audit_history
from scripts.build_workday_suite import HORIZON_MINUTES, SOURCE_SHA256, filtered_schedule
from scripts.run_workday_shared_baseline import atomic_write, json_bytes, load_instance
from scripts.run_workday_shared_pilot import BUDGET, sha
from solver import solve, validate_solution

ARMS = {
    'random': dict(method='random'),
    'ga': {},
    'ga_relocate': dict(relocate=True),
    'ga_dissolve': dict(dissolve=True),
    'ga_relocate_dissolve': dict(relocate=True, dissolve=True),
}


def identity(plan):
    return sha((json.dumps(plan, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode())


def run_one(instance, plan, seed, arm):
    return solve(instance, seed=seed, objective='cost', population=32, generations=200,
                 evaluation_budget=BUDGET, initial_transports=plan, audit=True, **ARMS[arm])


def check_result(instance, plan, seed, arm, result):
    settings = dict(seed=seed, method=ARMS[arm].get('method','ga'), objective='cost', population=32,
                    generations=200, heuristic_seed=True, local_search=True, crossover_rate=.9)
    if any(result.get(k) != v for k,v in settings.items()):
        raise ValueError('Mismatching solver settings')
    expected = {op for op in ('relocate','dissolve') if ARMS[arm].get(op)}
    if set(result['cross_trip_counts']) != expected:
        raise ValueError('Mismatching operator configuration')
    if result['baseline_decoded']['transports'] != plan:
        raise ValueError('Mismatching initial schedule')
    if result['evaluations']+result['local_trials'] != result['combined_evaluations'] or result['combined_evaluations'] > BUDGET:
        raise ValueError('Invalid operation accounting')
    if sum(c['attempted'] for c in result['cross_trip_counts'].values()) != result['local_trials']:
        raise ValueError('Local trial counters disagree')
    final = validate_solution(instance,result['best']['transports'],result['best']['fleet'])
    if final != result['validation']:
        raise ValueError('Saved validation differs from recomputed schedule')
    _,_,last = audit_history(result)
    return final, last


def save_csv(path, rows):
    if not rows:
        return
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    atomic_write(path, stream.getvalue().encode())


def summarize(output, records, planned, failures):
    rows = [records[key] for key in sorted(records)]
    save_csv(output/'summary.csv', rows)
    totals = dict(planned=planned, completed=len(rows), failed=len(failures), pending=planned-len(rows)-len(failures))
    atomic_write(output/'progress.json', json_bytes(totals))
    if len(rows) != planned:
        return
    aggregates = []
    for case in sorted({r['case'] for r in rows}):
        for arm in ARMS:
            group = [r for r in rows if r['case']==case and r['arm']==arm]
            if not group:
                continue
            scores = [r['total_eur'] for r in group]
            aggregates.append(dict(case=case,customers=group[0]['customers'],arm=arm,runs=len(group),
                feasible=len(group),zero_penalty=sum(r['penalty_eur']==0 for r in group),
                mean_real_cost_eur=statistics.mean(r['real_cost_eur'] for r in group),
                mean_penalty_eur=statistics.mean(r['penalty_eur'] for r in group),
                mean_total_eur=statistics.mean(scores),
                sample_sd_total_eur=statistics.stdev(scores) if len(scores)>1 else None,
                mean_runtime_seconds=statistics.mean(r['runtime_seconds'] for r in group)))
    save_csv(output/'aggregates.csv', aggregates)
    table = '\n'.join(f"| {r['case']} | {r['arm']} | {r['runs']} | {r['mean_real_cost_eur']:,.2f} | "
                      f"{r['mean_penalty_eur']:,.2f} | {r['mean_total_eur']:,.2f} | "
                      f"{r['sample_sd_total_eur'] if r['sample_sd_total_eur'] is not None else 'n/a'} | {r['zero_penalty']} |"
                      for r in aggregates)
    report = f'''# Workday refinement: baselines and elimination ablation

All {planned} final schedules revalidated. Every run uses the same supplied
schedule within a case, population 32, up to 200 generations, search seeds
recorded in the CSV, cost objective, and a cap of {BUDGET} combined counts.
Case 250 denotes the full 250-address parent; other case IDs denote frozen
suite subsets. Random search uses the same decoder, local 2-opt/short-trip
repair and supplied feasible seed, with independent random genomes instead
of evolutionary offspring. It is not pure random routing.

| Case | Method | Runs | Mean operating EUR | Mean penalty EUR | Mean total EUR | Sample SD total EUR | Zero penalty |
|---|---|---:|---:|---:|---:|---:|---:|
{table}

Atomic dissolution can cross a single-customer penalty barrier: it removes
a whole short trip and inserts all its customers elsewhere, accepting only
a complete, validated, strictly better plan. Four deterministic insertion
orders are tried. Failed constructions never replace the incumbent.
Insertion ranking is a penalty/time/distance surrogate, not an exact cost
optimizer. `insertion_positions` reports internal work separately.

GA candidate evaluations, single moves and entire construction trials have
different costs. Equal combined counts do not mean equal CPU or wall time.
Runtime is descriptive under parallel workers. All arms use the same code
snapshot and frozen instance hashes. This is exploratory, overlapping data,
not an independent held-out performance or significance claim. Case 099
seed 0 was used for an initial mechanism probe. Three seeds, when present,
are preliminary repeatability evidence, not a broad stability guarantee.
This is not a GA–PSO comparison. No certified optimum or gap is available.

Reproduce using a fresh output directory and the command arguments recorded
in `run_config.json`; use `--resume` with the same arguments to reuse verified
checkpoints. See `summary.csv`, `aggregates.csv`, `progress.json`, `failures.json`
and raw checkpoints under `cases/`.
'''
    atomic_write(output/'REPORT.md', report.encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--instances', type=Path, default=Path('generated/shared_workday_16h_pilot_local'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cases', type=int, nargs='+', default=[0,49,74,99,250])
    parser.add_argument('--seeds', type=int, nargs='+', default=[0,1,2])
    parser.add_argument('--arms', choices=list(ARMS), nargs='+', default=list(ARMS))
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    if args.jobs < 1 or len(set(args.cases)) != len(args.cases) or len(set(args.seeds)) != len(args.seeds) or len(set(args.arms)) != len(args.arms):
        parser.error('Positive workers and distinct cases, seeds and methods required')
    if any(c not in range(100) and c != 250 for c in args.cases):
        parser.error('Cases must be 0-99 or 250 for the parent instance')
    manifest_raw = Path('data/shared_workday_16h_manifest.json').read_bytes()
    manifest = json.loads(manifest_raw)
    if json.loads((args.instances/'manifest.json').read_bytes()) != manifest:
        raise ValueError('Frozen manifest mismatch')
    seed_raw = Path('results/workday_16h_seed_comparison/seeded.json').read_bytes()
    starting = json.loads(seed_raw)['best']['transports']
    config = dict(cases=args.cases,seeds=args.seeds,arms=args.arms,population=32,generations=200,
                  evaluation_budget=BUDGET,python=platform.python_version(),
                  seed_plan_sha256=sha(seed_raw),manifest_sha256=sha(manifest_raw),
                  source_files={f:sha(Path(f).read_bytes()) for f in
                      ('solver.py','cross_trip_search.py','trip_elimination.py','scripts/run_workday_refinement.py')})
    instances, plans, identities = {}, {}, {}
    for case in args.cases:
        if case == 250:
            raw = Path('data/shared_pso_250_road.json').read_bytes()
            if sha(raw) != SOURCE_SHA256:
                raise ValueError('Wrong full parent road attachment')
            instance = json.loads(raw)
            instance['model']['time_horizon_minutes'] = HORIZON_MINUTES
            plan = filtered_schedule(starting,list(range(251)),instance)
            instance_hash = sha(json_bytes(instance))
        else:
            entry = manifest['instances'][case]
            instance = load_instance(args.instances/entry['file'],entry)
            instance_hash = entry['sha256']
            plan = filtered_schedule(starting,instance['source_customer_ids'],instance)
        validate_solution(instance,plan)
        instances[case],plans[case] = instance,plan
        identities[case] = dict(instance_sha256=instance_hash,initial_plan_sha256=identity(plan))
    output = args.output
    if args.resume:
        if json.loads((output/'run_config.json').read_bytes()) != config:
            raise ValueError('Configuration or code changed; use a fresh output directory')
    else:
        output.mkdir(parents=True)
        (output/'cases').mkdir()
        atomic_write(output/'run_config.json',json_bytes(config))
    records, failures, pending = {}, [], []
    def checkpoint(key):
        case,seed,arm = key
        return output/'cases'/f'{case:03d}_{arm}_seed_{seed}.json'
    def save(key,result,existing=None):
        case,seed,arm = key
        final,last = check_result(instances[case],plans[case],seed,arm,result)
        record = dict(case=case,customers=len(instances[case]['customers'])-1,seed=seed,arm=arm,
            **identities[case],feasible=True,**{k:final['cost'][k] for k in ('real_cost_eur','penalty_eur','total_eur')},
            max_vehicle_minutes=max(final['finish_minutes_by_vehicle']),last_improvement_generation=last,
            ga_evaluations=result['evaluations'],local_trials=result['local_trials'],
            combined_evaluations=result['combined_evaluations'],
            insertion_positions=result.get('elimination_work',{}).get('insertion_positions',0),
            runtime_seconds=result['runtime_seconds'])
        if existing is not None and record != existing:
            raise ValueError('Checkpoint summary disagrees with revalidation')
        if existing is None:
            atomic_write(checkpoint(key),json_bytes(dict(record=record,result=result)))
        records[key] = record
    for case in args.cases:
        for seed in args.seeds:
            for arm in args.arms:
                key = case,seed,arm
                if checkpoint(key).exists():
                    payload = json.loads(checkpoint(key).read_bytes())
                    save(key,payload['result'],payload['record'])
                else:
                    pending.append(key)
    planned = len(records)+len(pending)
    print(f'{len(records)}/{planned} verified; {len(pending)} pending',flush=True)
    summarize(output,records,planned,failures)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        futures = {pool.submit(run_one,instances[c],plans[c],s,a):(c,s,a) for c,s,a in pending}
        for future in as_completed(futures):
            key = futures[future]
            try:
                save(key,future.result())
            except Exception as error:
                failures.append(dict(case=key[0],seed=key[1],arm=key[2],error=f'{type(error).__name__}: {error}'))
                print(f'{key} FAILED: {error}',flush=True)
            else:
                print(f'{len(records)}/{planned} {key}: {records[key]["total_eur"]}',flush=True)
            atomic_write(output/'failures.json',json_bytes(failures))
            summarize(output,records,planned,failures)
    atomic_write(output/'failures.json',json_bytes(failures))
    return int(bool(failures))


if __name__ == '__main__':
    raise SystemExit(main())
