"""Adapt PSO's frozen OSM test100 CSVs to GA JSON using Dorina's PR12 importer.

The PSO generator and raw input files are never modified. Road matrices are
read without metre rounding, then scheduled using their actual travel times.
The resulting GA model still has different soft/hard rules from PSO.
"""
import argparse
import csv
import hashlib
import importlib.util
import json
import shutil
import tempfile
from pathlib import Path

from solver import schedule, validate_instance, validate_solution

FILES = ('locations.csv','orders.csv','road_distance_km.csv','road_duration_min.csv',
         'vehicles.csv','params.json','road_meta.json','furniture_clean.csv')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def matrix(path,factor):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        rows = list(csv.reader(stream))
    n = len(rows)-1
    if rows[0][1:] != list(map(str,range(n))) or [r[0] for r in rows[1:]] != list(map(str,range(n))):
        raise ValueError('Matrix IDs must be consecutive and in the source order')
    if any(len(r)!=n+1 for r in rows):
        raise ValueError('Matrix is not square')
    return [[float(value)*factor for value in row[1:]] for row in rows[1:]]


def day_minutes(start,end):
    def minute(value):
        h,m = map(int,value.split(':'))
        return h*60+m
    result = minute(end)-minute(start)
    return result if result>0 else result+1440


def convert_day(source,base_convert,source_commit):
    params = json.loads((source/'params.json').read_bytes())
    if params.get('distance_source')!='road':
        raise ValueError('Expected the PSO road dataset')
    name = params['instance']['name']
    seed = params['instance']['seed']
    horizon = day_minutes(params['day_start'],params['hard_day_end'])
    fingerprints = {name:sha((source/name).read_bytes()) for name in FILES}
    with tempfile.TemporaryDirectory() as temporary:
        adapter = Path(temporary)
        for file in ('locations.csv','orders.csv','vehicles.csv','params.json','furniture_clean.csv'):
            shutil.copyfile(source/file,adapter/file)
        # PR12 expects a distances.csv. This copy is only used for its neutral
        # order construction; the solver matrices below retain all road digits.
        shutil.copyfile(source/'road_distance_km.csv',adapter/'distances.csv')
        instance,_,_ = base_convert(adapter,solver_dir=Path(__file__).resolve().parent,
                                   name=name,seed=seed,time_horizon_minutes=None)
    instance['distance_matrix_m'] = matrix(source/'road_distance_km.csv',1000.)
    instance['duration_matrix_s'] = matrix(source/'road_duration_min.csv',60.)
    model = instance['model']
    model['time_horizon_minutes'] = horizon
    model['min_stops_penalty_eur_per_customer'] = 500.0
    model['day_start'] = params['day_start']
    model['hard_day_end'] = params['hard_day_end']
    model['last_delivery_by'] = params.get('last_delivery_by')
    model['not_implemented'] = [x for x in model.get('not_implemented',[]) if x!='road network']
    instance['road_network'] = dict(provider='pso_osm_matrix_import',source_commit=source_commit,
                                   source_files_sha256=fingerprints)
    instance['provenance'].update(
        source=f'https://github.com/xsilentkiller/industrial-transport/tree/{source_commit}/cache/osm_days/test100/{name}',
        distances='PSO road_distance_km.csv multiplied by 1000, no additional rounding',
        schedule_speed='PSO road_duration_min.csv multiplied by 60; no constant-speed road-time estimate',
        day_window={k:params.get(k) for k in ('day_start','hard_day_end','last_delivery_by')})
    instance['comparison_rule_alignment'] = dict(same_input_data=True,same_search_objective=False,
        same_feasible_set=False,note='GA uses EUR 500 minimum-stop shortfall, hard 10% reserve and hard max 50. PSO reserve/max-stop policies remain soft, so feasible sets still differ.')
    groups = [[] for _ in instance['vehicles']]
    for trip in instance['reference_transports']:
        groups[trip['vehicle']].append(trip['customers'])
    instance['reference_transports'] = schedule(groups,instance,instance['vehicles'])
    validate_instance(instance)
    validate_solution(dict(instance,model=dict(model,time_horizon_minutes=None)),instance['reference_transports'])
    if fingerprints != {name:sha((source/name).read_bytes()) for name in FILES}:
        raise ValueError('Raw source files changed during conversion')
    return instance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True,help='PSO cache/osm_days/test100')
    parser.add_argument('--base-importer',type=Path,required=True,help='Dorina PR12 import_pso_dataset.py')
    parser.add_argument('--source-commit',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    raw_manifest = (args.source/'manifest.json').read_bytes()
    expected = json.loads(raw_manifest)
    if set(expected)!={f'day_{seed}' for seed in range(5001,5101)}:
        raise ValueError('Expected the full day_5001..day_5100 set')
    spec = importlib.util.spec_from_file_location('dorina_shared_importer',args.base_importer)
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    args.output.mkdir(parents=True)
    entries = []
    for name,files in expected.items():
        source = args.source/name
        if any(sha((source/file).read_bytes())!=value for file,value in files.items()):
            raise ValueError(f'Source manifest mismatch: {name}')
        instance = convert_day(source,base.convert,args.source_commit)
        raw = (json.dumps(instance,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
        (args.output/f'{name}.json').write_bytes(raw)
        entries.append(dict(name=name,file=f'{name}.json',seed=instance['seed'],customers=len(instance['customers'])-1,sha256=sha(raw)))
    manifest = dict(dataset_id='pso_osm_test100_day_5001_5100',distance_metric='road',count=len(entries),
        source_commit=args.source_commit,source_manifest_sha256=sha(raw_manifest),
        base_importer_sha256=sha(args.base_importer.read_bytes()),
        adapter_sha256=sha(Path(__file__).read_bytes()),instances=entries)
    (args.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(f'Imported and validated {len(entries)} road days; source data unchanged',flush=True)


if __name__=='__main__':
    main()
