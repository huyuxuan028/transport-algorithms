"""Regenerate multi-seed refinement figures from completed checkpoints."""
import argparse
import csv
import json
import statistics
from bisect import bisect_right
from pathlib import Path

from scripts.analyze_workday_paired import audit_history


def plot(results):
    progress = json.loads((results/'progress.json').read_bytes())
    if progress['pending'] or progress['failed'] or progress['completed'] != progress['planned']:
        raise ValueError('Complete and validate the experiment before plotting')
    config = json.loads((results/'run_config.json').read_bytes())
    cases, arms, seeds = config['cases'], config['arms'], config['seeds']
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    colors = dict(random='#a1a1aa',ga='#475569',ga_relocate='#0284c7',
                  ga_dissolve='#d97706',ga_relocate_dissolve='#059669')
    labels = dict(random='Random + decoder',ga='GA',ga_relocate='GA + relocate',
                  ga_dissolve='GA + dissolve',ga_relocate_dissolve='GA + both')
    plt.rcParams.update({'font.size':10, 'axes.spines.top':False, 'axes.spines.right':False})
    output = results/'figures'
    output.mkdir(exist_ok=True)
    fig, axes = plt.subplots(2,3,figsize=(15,8),constrained_layout=True)
    traces = {}
    for case in cases:
        for arm in arms:
            traces[case,arm] = []
            for seed in seeds:
                result = json.loads((results/'cases'/f'{case:03d}_{arm}_seed_{seed}.json').read_bytes())['result']
                values,counts,_ = audit_history(result)
                traces[case,arm].append((values,counts))
    for ax,case in zip(axes.flat,cases):
        grid = list(range(32,6033,60))+[6032]
        for arm in arms:
            trajectories = [[values[max(0,bisect_right(counts,count)-1)] for count in grid]
                            for values,counts in traces[case,arm]]
            means = [statistics.mean(column) for column in zip(*trajectories)]
            lower = [min(column) for column in zip(*trajectories)]
            upper = [max(column) for column in zip(*trajectories)]
            ax.plot(grid,means,label=labels[arm],color=colors[arm],linewidth=1.7)
            ax.fill_between(grid,lower,upper,color=colors[arm],alpha=.10)
        ax.set(title=f'{250 if case==250 else 150+case} addresses (case {case:03d})',
               xlabel='Combined counts',ylabel='Total objective EUR (log)',yscale='log')
        ax.grid(alpha=.2)
    for ax in list(axes.flat)[len(cases):]:
        ax.axis('off')
    handles,legend_labels = axes.flat[0].get_legend_handles_labels()
    fig.legend(handles,legend_labels,loc='lower right',bbox_to_anchor=(.98,.09),fontsize=11)
    fig.suptitle(f'Search-seed means and min–max bands ({len(seeds)} seeds); different trial costs')
    fig.savefig(output/'convergence.png',dpi=160)
    plt.close(fig)
    with (results/'aggregates.csv').open(encoding='utf-8',newline='') as stream:
        rows = list(csv.DictReader(stream))
    fig,axes = plt.subplots(1,2,figsize=(12,5),constrained_layout=True)
    parent = [r for r in rows if r['case']=='250']
    if parent:
        for ax,field,title in zip(axes,('mean_penalty_eur','mean_real_cost_eur'),
                                ('Full 250: mean soft penalty','Full 250: mean operating cost')):
            ax.bar(range(len(parent)),[float(r[field]) for r in parent],color=[colors[r['arm']] for r in parent])
            ax.set_xticks(range(len(parent)),[labels[r['arm']] for r in parent],rotation=25,ha='right')
            ax.set(title=title,ylabel='EUR')
            ax.grid(axis='y',alpha=.2)
        fig.savefig(output/'full250_costs.png',dpi=160)
    plt.close(fig)
    if 250 in cases:
        # A declared representative seed, not a best-seed selection.
        from scripts.build_workday_suite import SOURCE_SHA256
        from scripts.run_workday_shared_pilot import sha
        from scripts.plot_results import draw_gantt, draw_plan, plot_dataset
        raw = Path('data/shared_pso_250_road.json').read_bytes()
        if sha(raw) != SOURCE_SHA256:
            raise ValueError('Wrong parent attachment for visualizations')
        instance = json.loads(raw)
        seed = seeds[0]
        method = 'ga_relocate_dissolve'
        result = json.loads((results/'cases'/f'250_{method}_seed_{seed}.json').read_bytes())['result']
        initial, best = result['baseline_decoded'], result['best']
        plot_dataset(instance,output)
        fig,axes = plt.subplots(2,1,figsize=(12,6),constrained_layout=True,sharex=True)
        draw_gantt(axes[0],initial['transports'],initial['fleet'],480,'Supplied feasible schedule')
        draw_gantt(axes[1],best['transports'],best['fleet'],480,f'GA + both, seed {seed}')
        for ax in axes:
            ax.axvline(960,color='#059669',linewidth=1.5,label='Hard return limit: 960 min')
            ax.legend(fontsize=8,loc='upper left',bbox_to_anchor=(1.005,1))
        fig.suptitle('Full 250: current schedules (bar labels = stops); no rest model')
        fig.savefig(output/'full250_gantt.png',dpi=160)
        plt.close(fig)
        fig,axes = plt.subplots(1,2,figsize=(12,5),constrained_layout=True)
        draw_plan(axes[0],instance,initial['transports'],initial['fleet'],'Supplied feasible schedule')
        draw_plan(axes[1],instance,best['transports'],best['fleet'],f'GA + both, seed {seed}')
        fig.suptitle('Schematic stop order; lines are not road geometry. Costs use directed road matrices.',fontsize=11)
        fig.savefig(output/'full250_routes_schematic.png',dpi=160)
        plt.close(fig)
        trip_rows = []
        for index,trip in enumerate(best['transports']):
            vehicle = best['fleet'][trip['vehicle']]
            nodes = [instance['customers'][i] for i in trip['customers']]
            trip_rows.append(dict(trip=index,vehicle=vehicle['id'],stops=len(nodes),
                soft_shortfall=max(0,10-len(nodes)),
                payload_percent=100*sum(c['weight_kg'] for c in nodes)/vehicle['payload_kg'],
                usable_volume_percent=100*sum(c['volume_m3'] for c in nodes)/(vehicle['volume_m3']*.9),
                start_minutes=trip['start_minutes'],finish_minutes=trip['finish_minutes']))
        from scripts.run_workday_refinement import save_csv
        save_csv(output/'full250_trips.csv',trip_rows)
        fig,axes = plt.subplots(1,2,figsize=(12,4),constrained_layout=True)
        x = list(range(len(trip_rows)))
        axes[0].bar([i-.2 for i in x],[r['payload_percent'] for r in trip_rows],width=.4,label='Payload')
        axes[0].bar([i+.2 for i in x],[r['usable_volume_percent'] for r in trip_rows],width=.4,label='Usable volume')
        axes[0].axhline(100,color='red',linestyle='--')
        axes[0].set(title='Capacity use; volume includes 10% reserve',xlabel='Trip',ylabel='% of permitted capacity')
        axes[0].legend()
        axes[1].bar(x,[r['stops'] for r in trip_rows],color='#0284c7')
        axes[1].axhline(10,color='#d97706',linestyle='--',label='Soft minimum 10')
        axes[1].axhline(50,color='red',linestyle='--',label='Hard maximum 50')
        axes[1].set(title='Residual short trips remain visible',xlabel='Trip',ylabel='Customers')
        axes[1].legend()
        fig.savefig(output/'full250_capacity.png',dpi=160)
        plt.close(fig)
    print(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results',type=Path,required=True)
    plot(parser.parse_args().results)
