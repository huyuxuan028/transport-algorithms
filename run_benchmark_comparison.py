"""Compare feasibility-first ranking with main's EUR 5/min horizon search.

Dataset selection is explicit: Dorina's manifest or one extension instance.
No distance metric or day-rule agreement is inferred from a folder name.
Raw results are written outside the code PR (default location: generated/).
"""
import argparse
import csv
import hashlib
import io
import json
import math
import platform
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from run_workday_shared_baseline import atomic_write, json_bytes
from solver import solve, validate_instance, validate_solution

ARMS = {'feasibility_first':None,'horizon_penalty_5':5.0}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load_cases(manifest=None, instance=None, selected=None, horizon=None):
    if (manifest is None)==(instance is None):
        raise ValueError('Select exactly one manifest or extension instance')
    if horizon is not None and (not math.isfinite(horizon) or horizon<=0):
        raise ValueError('Explicit horizon must be positive and finite')
    if manifest is not None:
        meta = json.loads(manifest.read_bytes())
        entries = meta['instances']
        road_days = meta.get('dataset_id')=='pso_osm_test100_day_5001_5100' and meta.get('distance_metric')=='road'
        names = {Path(e['file']).stem for e in entries}
        expected_names = {f'day_{s}' for s in range(5001,5101)} if road_days else {f'test_{s}' for s in range(3001,3101)}
        if len(entries)!=100 or names!=expected_names:
            raise ValueError('Expected a verified day_5001..5100 road suite or Dorina PR12 test_3001..test_3100 manifest')
        sources = [(manifest.parent/e['file'],e['sha256']) for e in entries]
    else:
        sources = [(instance,None)]
    available = {path.stem for path,_ in sources}
    if selected and not set(selected)<=available:
        raise ValueError('Selected case is absent from the source')
    cases = {}
    for path,expected in sources:
        if manifest is not None and path.parent.resolve()!=manifest.parent.resolve():
            raise ValueError('Instance filename escapes manifest directory')
        raw = path.read_bytes()
        if expected is not None and digest(raw)!=expected:
            raise ValueError(f'Input checksum mismatch: {path.name}')
        data = json.loads(raw)
        validate_instance(data)
        metric = 'road' if 'duration_matrix_s' in data else 'haversine_x_1.3' if manifest is not None else 'distance_matrix_only'
        if manifest is not None and metric=='road' and not road_days:
            raise ValueError('Road duration matrix supplied as a PR12 straight-line case')
        if manifest is not None and road_days and metric!='road':
            raise ValueError('Missing road duration matrix in a PSO OSM day')
        if manifest is not None and (len(data['customers'])!=251 or data['name']!=path.stem):
            raise ValueError('Expected the named, full 250-customer PR12 instance')
        if horizon is not None:
            data['model']['time_horizon_minutes'] = horizon
        effective_horizon = data['model'].get('time_horizon_minutes')
        if effective_horizon is None or not math.isfinite(effective_horizon) or effective_horizon<=0:
            raise ValueError('A finite agreed horizon is required; import with a horizon or pass --horizon-minutes')
        if selected and path.stem not in selected:
            continue
        cases[path.stem] = dict(instance=data,source_sha256=digest(raw),metric=metric,
            effective_sha256=digest(json_bytes(data)),horizon_minutes=effective_horizon,
            source_day_window={k:data['model'].get(k) for k in ('day_start','last_delivery_by','hard_day_end')})
    return cases


def run_one(instance,seed,arm,population,generations):
    # No old 6,032-count cap: that would stop a 600-generation arm early.
    return solve(instance,seed=seed,objective='cost',population=population,generations=generations,
                 audit=True,horizon_penalty_eur_per_minute=ARMS[arm])


def verify_result(instance,result,seed,arm,population,generations):
    expected = dict(seed=seed,method='ga',objective='cost',population=population,
                    generations=generations,horizon_penalty_eur_per_minute=ARMS[arm])
    if any(result.get(k)!=v for k,v in expected.items()):
        raise ValueError('Recorded search settings differ')
    if result['cross_trip_counts'] or result['local_trials']:
        raise ValueError('Ranking comparison must not enable cross-trip operators')
    history = result['history']
    if len(history)!=generations+1 or [p['generation'] for p in history]!=list(range(generations+1)):
        raise ValueError('The requested generations were not completed')
    previous = math.inf
    found = False
    for point in history:
        metrics = point.get('best_decoded')
        if metrics and metrics['feasible']:
            value = metrics['total_eur']
            if not math.isfinite(value) or value>previous+1e-6:
                raise ValueError('Feasible incumbent got worse')
            previous,found = value,True
        elif found:
            raise ValueError('Lost a feasible incumbent')
    if result['best'] is None:
        if result['validation'].get('feasible') or found:
            raise ValueError('Missing best plan despite a feasible incumbent')
        return None
    checked = validate_solution(instance,result['best']['transports'],result['best']['fleet'])
    if checked!=result['validation'] or abs(checked['cost']['total_eur']-previous)>1e-6:
        raise ValueError('Final schedule, trace and validation disagree')
    return checked


def summaries(output,records,planned):
    rows = [records[k] for k in sorted(records)]
    if rows:
        stream = io.StringIO(newline='')
        writer = csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)
        atomic_write(output/'summary.csv',stream.getvalue().encode())
    progress = dict(planned=planned,recorded=len(rows),pending=planned-len(rows),
        feasible=sum(r['status']=='feasible' for r in rows),
        no_feasible_solution=sum(r['status']=='no_feasible_solution' for r in rows),
        errors=sum(r['status']=='error' for r in rows))
    atomic_write(output/'progress.json',json_bytes(progress))
    return progress


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--manifest',type=Path)
    source.add_argument('--instance',type=Path)
    parser.add_argument('--cases',nargs='+')
    parser.add_argument('--seeds',type=int,nargs='+',default=[0,1,2])
    parser.add_argument('--generations',type=int,default=600)
    parser.add_argument('--population',type=int,default=32)
    parser.add_argument('--horizon-minutes',type=float)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--jobs',type=int,default=4)
    parser.add_argument('--resume',action='store_true')
    parser.add_argument('--dry-run',action='store_true')
    args = parser.parse_args()
    if args.generations<600 or args.population<4 or args.jobs<1 or len(args.seeds)<3 or len(set(args.seeds))!=len(args.seeds):
        parser.error('Require >=600 generations, population >=4, positive workers and >=3 distinct seeds')
    cases = load_cases(args.manifest,args.instance,args.cases,args.horizon_minutes)
    config = dict(generations=args.generations,population=args.population,seeds=args.seeds,arms=ARMS,
        python=platform.python_version(),
        inputs={name:{k:v for k,v in item.items() if k!='instance'} for name,item in cases.items()},
        source_files={file:digest(Path(file).read_bytes()) for file in
                      ('solver.py','cross_trip_search.py','trip_elimination.py','run_benchmark_comparison.py')},
        day_rule_note='Only time_horizon_minutes is enforced; source last-delivery metadata is not a modeled customer cutoff. Confirm common rules before claiming GA-PSO parity.',
        stopping_note='Same population and generations, no evaluation cap. Actual initialization/fallback evaluations are reported; equal runtime is not claimed.')
    output = args.output
    if args.resume:
        if json.loads((output/'run_config.json').read_bytes())!=config:
            raise ValueError('Inputs/settings/code differ; use a fresh output directory')
    else:
        output.mkdir(parents=True)
        (output/'cases').mkdir()
        atomic_write(output/'run_config.json',json_bytes(config))
    records,pending = {},[]
    def checkpoint(key):
        name,seed,arm = key
        return output/'cases'/f'{name}_{arm}_seed_{seed}.json'
    def save(key,result,error=''):
        name,seed,arm = key
        item = cases[name]
        checked = None if error else verify_result(item['instance'],result,seed,arm,args.population,args.generations)
        row = dict(case=name,seed=seed,arm=arm,metric=item['metric'],source_sha256=item['source_sha256'],
                   effective_sha256=item['effective_sha256'],horizon_minutes=item['horizon_minutes'],
                   status='error' if error else 'feasible' if checked else 'no_feasible_solution',
                   real_cost_eur=checked['cost']['real_cost_eur'] if checked else None,
                   penalty_eur=checked['cost']['penalty_eur'] if checked else None,
                   total_eur=checked['cost']['total_eur'] if checked else None,
                   evaluations=result['evaluations'] if result else 0,
                   runtime_seconds=result['runtime_seconds'] if result else 0,error=error)
        records[key] = row
        return dict(record=row,result=result)
    for name in cases:
        for seed in args.seeds:
            for arm in ARMS:
                key = name,seed,arm
                path = checkpoint(key)
                if path.exists():
                    old = json.loads(path.read_bytes())
                    updated = save(key,old['result'],old['record']['error'])
                    if old['record']!=updated['record']:
                        raise ValueError(f'Checkpoint record differs: {path}')
                else:
                    pending.append(key)
    planned = len(cases)*len(args.seeds)*len(ARMS)
    summaries(output,records,planned)
    print(f'{len(cases)} cases; {planned} runs; {len(records)} verified; {len(pending)} pending',flush=True)
    if args.dry_run:
        return 0
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        futures = {pool.submit(run_one,cases[n]['instance'],s,a,args.population,args.generations):(n,s,a)
                   for n,s,a in pending}
        for future in as_completed(futures):
            key = futures[future]
            result = None
            try:
                result = future.result()
                payload = save(key,result)
                raw = json_bytes(payload)
            except Exception as exc:
                payload = save(key,None,f'{type(exc).__name__}: {exc}')
                raw = json_bytes(payload)
            atomic_write(checkpoint(key),raw)
            progress = summaries(output,records,planned)
            print(f'{progress["recorded"]}/{planned} {key}: {payload["record"]["status"]}',flush=True)
    return int(summaries(output,records,planned)['errors']>0)


if __name__=='__main__':
    raise SystemExit(main())
