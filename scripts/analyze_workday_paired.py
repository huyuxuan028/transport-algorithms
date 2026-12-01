"""Revalidate every paired checkpoint and regenerate presentation figures/tables."""

import argparse
import csv
import json
import math
import statistics
from pathlib import Path

from scripts.build_workday_suite import filtered_schedule
from scripts.run_workday_large_paired import SEED_PLAN, validate_record
from scripts.run_workday_shared_baseline import atomic_write, json_bytes, load_instance
from scripts.run_workday_shared_pilot import sha

ARMS = ('original', 'relocate_only')


def audit_history(result):
    """Check actual incumbent progress; flat traces do not establish optimality."""
    history = result['history']
    if not history or history[0]['generation'] != 0:
        raise ValueError('Missing initialization history')
    previous = math.inf
    last_count = -1
    last_improvement = 0
    values, counts = [], []
    for generation, point in enumerate(history):
        metrics = point['best_decoded']
        value = metrics['total_eur']
        count = point['combined_evaluations']
        if point['generation'] != generation or not metrics['feasible']:
            raise ValueError('Invalid generation or infeasible incumbent')
        if not math.isfinite(value) or value > previous + 1e-6 or count < last_count:
            raise ValueError('Nonfinite, increasing objective or decreasing evaluation count')
        if generation and value < previous - 1e-6:
            last_improvement = generation
        previous, last_count = value, count
        values.append(value)
        counts.append(count)
    if abs(values[-1] - result['validation']['cost']['total_eur']) > 1e-6:
        raise ValueError('Final trace and validation disagree')
    if counts[-1] != result['combined_evaluations']:
        raise ValueError('Final trace and evaluation count disagree')
    return values, counts, last_improvement


def save_csv(path, rows):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def analyze(args):
    manifest = json.loads(Path('data/shared_workday_16h_manifest.json').read_bytes())
    starting = json.loads(SEED_PLAN.read_bytes())['best']['transports']
    rows, histories = [], {}
    for entry in manifest['instances']:
        case = entry['seed']
        instance = load_instance(args.instances / entry['file'], entry)
        plan = filtered_schedule(starting, instance['source_customer_ids'], instance)
        witness = (json.dumps(plan, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
        for arm in ARMS:
            path = args.results / f'{case:03d}_{arm}_seed_0.json'
            raw = path.read_bytes()
            payload = json.loads(raw)
            record, result = payload['record'], payload['result']
            if record['instance_sha256'] != entry['sha256'] or record['initial_plan_sha256'] != sha(witness):
                raise ValueError(f'Input identity mismatch: {path}')
            final = validate_record(instance, plan, result, 0, arm == 'relocate_only')
            for metric in ('real_cost_eur', 'penalty_eur', 'total_eur'):
                if record[metric] != final['cost'][metric]:
                    raise ValueError(f'Record cost mismatch: {path}')
            values, counts, last = audit_history(result)
            histories[case, arm] = values, counts
            rows.append(dict(case=case, customers=entry['customers'], arm=arm,
                             checkpoint_sha256=sha(raw), feasible=True,
                             **{k:final['cost'][k] for k in ('real_cost_eur', 'penalty_eur', 'total_eur')},
                             initial_total_eur=record['initial_total_eur'],
                             generation0_total_eur=values[0], last_improvement_generation=last,
                             flat_since_initialization=last == 0,
                             final_generation=len(values)-1,
                             combined_evaluations=counts[-1],
                             max_vehicle_minutes=max(final['finish_minutes_by_vehicle'])))
    output = args.results / 'analysis'
    output.mkdir(exist_ok=True)
    save_csv(output / 'audit.csv', rows)
    groups = []
    for low in (150, 175, 200, 225):
        selected = [r for r in rows if low <= r['customers'] < low+25]
        originals = [r for r in selected if r['arm'] == 'original']
        relocated = [r for r in selected if r['arm'] == 'relocate_only']
        differences = [a['total_eur']-b['total_eur'] for a,b in zip(originals, relocated)]
        groups.append(dict(customers=f'{low}-{low+24}', pairs=len(differences),
                           relocate_wins=sum(d > 1e-6 for d in differences),
                           ties=sum(abs(d) <= 1e-6 for d in differences),
                           relocate_losses=sum(d < -1e-6 for d in differences),
                           median_objective_reduction_eur=statistics.median(differences),
                           original_zero_penalty=sum(r['penalty_eur'] == 0 for r in originals),
                           relocate_zero_penalty=sum(r['penalty_eur'] == 0 for r in relocated)))
    save_csv(output / 'size_groups.csv', groups)
    atomic_write(output / 'audit_totals.json', json_bytes(dict(
        instances=100, schedules=len(rows), feasible=len(rows),
        original_flat=sum(r['flat_since_initialization'] for r in rows if r['arm']=='original'),
        relocate_flat=sum(r['flat_since_initialization'] for r in rows if r['arm']=='relocate_only'),
        max_vehicle_minutes=max(r['max_vehicle_minutes'] for r in rows))))
    if args.figures:
        plot(output, rows, histories)
    print(json.dumps(groups), flush=True)


def plot(output, rows, histories):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from bisect import bisect_right
    plt.rcParams.update({'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False})
    colors = ('#475569', '#0284c7')
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), constrained_layout=True)
    for ax, low in zip(axes.flat, (150, 175, 200, 225)):
        # Same combined-count grid for both arms; carry the incumbent forward.
        # No interpolation of unevaluated improvements.
        for arm, color in zip(ARMS, colors):
            grid = range(32, 6033, 30)
            traces = []
            for case in range(low-150, low-125):
                values, counts = histories[case, arm]
                traces.append([100*(values[0]-values[max(0,bisect_right(counts,c)-1)])/values[0]
                               for c in grid])
            medians = [statistics.median(v) for v in zip(*traces)]
            ax.plot(list(grid), medians, label=arm.replace('_', ' '), color=color, linewidth=2)
        ax.set_title(f'{low}-{low+24} addresses (25 paired cases)')
        ax.set_xlabel('Combined counted operations')
        ax.set_ylabel('Median improvement from own start (%)')
        ax.grid(alpha=.2)
        ax.legend()
    fig.suptitle('Incumbent progress by scale | seed 0 | different operation costs')
    fig.savefig(output / 'convergence.png', dpi=170)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(12, 5), constrained_layout=True)
    for arm, color in zip(ARMS, colors):
        selected = [r for r in rows if r['arm'] == arm]
        ax.plot([r['customers'] for r in selected], [r['total_eur'] for r in selected],
                label=arm.replace('_', ' '), color=color, linewidth=1.6)
    ax.set(xlabel='Addresses', ylabel='Final total objective (EUR, logarithmic)', yscale='log',
           title='All 100 cases: operating cost + soft stop penalty')
    ax.legend()
    ax.grid(alpha=.2)
    fig.savefig(output / 'objectives.png', dpi=170)
    plt.close(fig)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--instances', type=Path, required=True)
    parser.add_argument('--results', type=Path, required=True)
    parser.add_argument('--figures', action='store_true', help='Requires matplotlib')
    analyze(parser.parse_args())
