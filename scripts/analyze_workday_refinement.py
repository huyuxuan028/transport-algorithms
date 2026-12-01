"""Audit completed refinement checkpoints and report paired, per-seed outcomes."""
import argparse
import csv
import json
from pathlib import Path

from scripts.build_workday_suite import HORIZON_MINUTES, SOURCE_SHA256, filtered_schedule
from scripts.run_workday_refinement import check_result, identity, save_csv
from scripts.run_workday_shared_baseline import atomic_write, json_bytes, load_instance
from scripts.run_workday_shared_pilot import sha


def analyze(results, instances):
    config = json.loads((results/'run_config.json').read_bytes())
    for path, expected in config['source_files'].items():
        if sha(Path(path).read_bytes()) != expected:
            raise ValueError('Frozen source differs; use the recorded source snapshot')
    manifest_raw = Path('data/shared_workday_16h_manifest.json').read_bytes()
    seed_raw = Path('results/workday_16h_seed_comparison/seeded.json').read_bytes()
    if sha(manifest_raw) != config['manifest_sha256'] or sha(seed_raw) != config['seed_plan_sha256']:
        raise ValueError('Frozen inputs differ')
    manifest = json.loads(manifest_raw)
    starting = json.loads(seed_raw)['best']['transports']
    records, sources = {}, []
    for case in config['cases']:
        if case == 250:
            raw = Path('data/shared_pso_250_road.json').read_bytes()
            if sha(raw) != SOURCE_SHA256:
                raise ValueError('Full parent checksum differs')
            instance = json.loads(raw)
            instance['model']['time_horizon_minutes'] = HORIZON_MINUTES
            instance_hash = sha(json_bytes(instance))
            source_ids = list(range(251))
        else:
            entry = manifest['instances'][case]
            instance = load_instance(instances/entry['file'],entry)
            instance_hash = entry['sha256']
            source_ids = instance['source_customer_ids']
        plan = filtered_schedule(starting,source_ids,instance)
        for seed in config['seeds']:
            for arm in config['arms']:
                path = results/'cases'/f'{case:03d}_{arm}_seed_{seed}.json'
                raw = path.read_bytes()
                payload = json.loads(raw)
                record, result = payload['record'],payload['result']
                if record['instance_sha256'] != instance_hash or record['initial_plan_sha256'] != identity(plan):
                    raise ValueError(f'Input hashes differ: {path}')
                final,last = check_result(instance,plan,seed,arm,result)
                if any(record[k] != final['cost'][k] for k in ('real_cost_eur','penalty_eur','total_eur')):
                    raise ValueError(f'Record costs differ: {path}')
                if record['last_improvement_generation'] != last:
                    raise ValueError('Stored improvement generation differs')
                records[case,seed,arm] = record
                sources.append(dict(case=case,seed=seed,arm=arm,checkpoint_sha256=sha(raw),
                                    feasible=True,last_improvement_generation=last,
                                    **{k:final['cost'][k] for k in ('real_cost_eur','penalty_eur','total_eur')}))
    output = results/'analysis'
    output.mkdir(exist_ok=True)
    save_csv(output/'audit.csv',sources)
    refined = 'ga_relocate_dissolve'
    comparisons, counts = [], {}
    for reference in (a for a in config['arms'] if a != refined):
        outcomes = dict(wins=0,ties=0,losses=0)
        for case in config['cases']:
            for seed in config['seeds']:
                a,b = records[case,seed,reference],records[case,seed,refined]
                delta = a['total_eur']-b['total_eur']
                outcome = 'wins' if delta > 1e-6 else 'losses' if delta < -1e-6 else 'ties'
                outcomes[outcome] += 1
                comparisons.append(dict(case=case,seed=seed,reference=reference,challenger=refined,
                    outcome=outcome,reference_minus_challenger_total_eur=round(delta,4),
                    reference_minus_challenger_real_cost_eur=round(a['real_cost_eur']-b['real_cost_eur'],4),
                    reference_minus_challenger_penalty_eur=a['penalty_eur']-b['penalty_eur']))
        counts[reference] = outcomes
    save_csv(output/'paired_differences.csv',comparisons)
    summary = dict(validated=len(sources),cases=len(config['cases']),seeds=len(config['seeds']),
        all_hard_feasible=True,hybrid_vs_references=counts,
        zero_penalty_by_arm={arm:sum(r['penalty_eur']==0 for key,r in records.items() if key[2]==arm)
                             for arm in config['arms']})
    control_path = results/'local_control/summary.csv'
    if control_path.exists():
        with control_path.open(encoding='utf-8',newline='') as stream:
            controls = {int(r['case']):r for r in csv.DictReader(stream)}
        if set(controls) != set(config['cases']):
            raise ValueError('Incomplete local-only control')
        control_counts = dict(wins=0,ties=0,losses=0)
        for case in config['cases']:
            for seed in config['seeds']:
                delta = float(controls[case]['total_eur'])-records[case,seed,refined]['total_eur']
                outcome = 'wins' if delta > 1e-6 else 'losses' if delta < -1e-6 else 'ties'
                control_counts[outcome] += 1
        summary['hybrid_vs_local_only'] = control_counts
    atomic_write(output/'audit_totals.json',json_bytes(summary))
    lines = ['# Refinement findings', '',
        f"All {len(sources)} searched final schedules revalidated on {len(config['cases'])} selected cases and {len(config['seeds'])} search seeds.",
        '', '| Hybrid versus | Wins | Ties | Losses |', '|---|---:|---:|---:|']
    for method,outcome in counts.items():
        lines.append(f"| {method} | {outcome['wins']} | {outcome['ties']} | {outcome['losses']} |")
    if 'hybrid_vs_local_only' in summary:
        outcome = summary['hybrid_vs_local_only']
        lines += ['', f"Against the deterministic local-only control: {outcome['wins']} wins, {outcome['ties']} ties, {outcome['losses']} losses over the same case/search-seed comparisons.",
            'Repeating one control value against several seeds does not create independent control runs.']
    lines += ['', 'Paired outcomes use the penalty-inclusive objective; operating costs and penalties are recorded separately.',
        'Selected cases overlap and share a parent dataset. Case 099 seed 0 was used during development. No p-value, independent held-out reliability, optimum, or GA–PSO claim.',
        'Three seeds are preliminary repeated-search evidence. Identical large-case results can arise from deterministic initialization and neighborhood moves, not necessarily genetic learning.',
        'Internal insertion work and different per-trial costs prevent an equal-work interpretation of the combined-count ceiling.',
        '', 'Next decisions: retain the new operator as optional; investigate GA/local budget allocation, residual penalties and backtracking insertion before a wider frozen validation.']
    atomic_write(output/'FINDINGS.md',('\n'.join(lines)+'\n').encode())
    print(json.dumps(summary),flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results',type=Path,required=True)
    parser.add_argument('--instances',type=Path,default=Path('generated/shared_workday_16h_pilot_local'))
    args = parser.parse_args()
    analyze(args.results,args.instances)
