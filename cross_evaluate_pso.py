"""Bidirectional cross-evaluator for GA and PSO solutions.

Evaluates:
  1. Single PSO plans (legacy best_solution.json or comparison/test100/plans/*.json) using GA's evaluator.
  2. Batches of PSO plans in comparison/test100/plans, reporting per plan whether GA cost matches PSO's reported cost and whether any GA hard limit is broken.
  3. GA plans using PSO's evaluator (src.cost.trip_metrics, day_metrics, decoder.check_solution).

All instance, solution, and repository paths are explicitly supplied via function
arguments or CLI parameters without implicit discovery or search heuristics.
"""
from __future__ import annotations

import argparse, csv, inspect, json, math, shutil, sys, tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))

import import_pso_dataset, solver

AUDIT_CSV_FIELDS = ['plan_file','method','instance','seed','pso_reported_real_cost_eur','ga_real_cost_eur','cost_difference_eur','cost_matches','pso_reported_penalty','pso_reported_objective','pso_reported_feasible','ga_penalty_eur','ga_total_eur','breaks_ga_hard_limits','hard_limit_violations','within_coverage','within_payload','within_physical_volume','within_volume_buffer','volume_overflow_m3','volume_overflow_trips','volume_overflow_penalty_eur','within_max_stops','max_trip_stops','within_horizon','max_vehicle_minutes','trips','distance_km','fuel_litres']


def import_pso_modules(pso_repo_dir: str | Path):
    """Explicitly import PSO packages from the specified pso_repo_dir."""
    repo = Path(pso_repo_dir).resolve()
    if not (repo / 'src' / 'data_loader.py').is_file(): raise FileNotFoundError(f"Specified pso_repo_dir '{pso_repo_dir}' does not contain 'src/data_loader.py'.")
    repo_str = str(repo)
    if repo_str not in sys.path: sys.path.insert(0, repo_str)


def _read_square_matrix(path: Path, scale: float) -> list[list[float]]:
    with path.open(encoding='utf-8-sig', newline='') as f: rows = list(csv.reader(f))
    n = len(rows) - 1
    expected_ids = [str(i) for i in range(n)]
    if rows[0][1:] != expected_ids or [r[0] for r in rows[1:]] != expected_ids: raise ValueError(f'Matrix IDs must be consecutive 0..{n - 1} in {path}')
    if any(len(r) != n + 1 for r in rows): raise ValueError(f'Matrix is not square in {path}')
    return [[float(v) * scale for v in r[1:]] for r in rows[1:]]


def _day_horizon_minutes(params: dict[str, Any]) -> float | None:
    start, end = params.get('day_start'), params.get('hard_day_end')
    if not start or not end: return None
    sh, sm = map(int, start.split(':')); eh, em = map(int, end.split(':'))
    mins = (eh * 60 + em) - (sh * 60 + sm)
    return float(mins if mins > 0 else mins + 1440)


def load_pso_osm_day_as_ga_instance(day_dir: str | Path, min_stops_penalty: float = 500.0) -> dict[str, Any]:
    """Load a PSO OSM road day folder into a validated GA road instance using import_pso_dataset.convert."""
    src = Path(day_dir)
    params = json.loads((src / 'params.json').read_text(encoding='utf-8'))
    if params.get('distance_source') != 'road': raise ValueError(f'Expected road dataset in {src}, got {params.get("distance_source")!r}')
    name = params.get('instance', {}).get('name', src.name)
    seed = params.get('instance', {}).get('seed')
    horizon = _day_horizon_minutes(params)
    with tempfile.TemporaryDirectory() as tmp:
        adapter = Path(tmp)
        for fname in ('locations.csv','orders.csv','vehicles.csv','params.json','furniture_clean.csv'):
            if (src / fname).exists(): shutil.copyfile(src / fname, adapter / fname)
        shutil.copyfile(src / 'road_distance_km.csv', adapter / 'distances.csv')
        inst, _, _ = import_pso_dataset.convert(adapter, solver_dir=ROOT, name=name, seed=seed, time_horizon_minutes=None)
    inst['distance_matrix_m'] = _read_square_matrix(src / 'road_distance_km.csv', 1000.0)
    inst['duration_matrix_s'] = _read_square_matrix(src / 'road_duration_min.csv', 60.0)
    model = inst['model']
    model['time_horizon_minutes'] = horizon
    model['min_stops_penalty_eur_per_customer'] = float(min_stops_penalty)
    model['day_start'] = params.get('day_start'); model['hard_day_end'] = params.get('hard_day_end'); model['last_delivery_by'] = params.get('last_delivery_by')
    model['not_implemented'] = [x for x in model.get('not_implemented', []) if x != 'road network']
    road_meta = json.loads((src / 'road_meta.json').read_text(encoding='utf-8')) if (src / 'road_meta.json').exists() else {}
    inst['road_network'] = {'provider': 'pso_osm_matrix_import', **road_meta}
    groups = [[] for _ in inst['vehicles']]
    for t in inst['reference_transports']: groups[t['vehicle']].append(t['customers'])
    inst['reference_transports'] = solver.schedule(groups, inst, inst['vehicles'])
    solver.validate_instance(inst)
    return inst


def parse_pso_plan(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize legacy best_solution.json and comparison/test100/plans/*.json schemas."""
    best = raw.get('best_solution', raw)
    reported = best.get('reported') if isinstance(best.get('reported'), dict) else {}
    trips: list[tuple[int, list[int]]] = []
    for t in best['trips']:
        if 'vehicle_index' in t: v_idx = int(t['vehicle_index'])
        elif 'vehicle_id' in t: v_idx = int(t['vehicle_id']) - 1
        else: raise ValueError(f'PSO trip missing vehicle_index/vehicle_id: {t}')
        trips.append((v_idx, [int(c) for c in t['customers']]))
    real_cost = reported.get('real_cost', best.get('true_cost_eur'))
    penalty = reported.get('penalty', best.get('penalty'))
    objective = reported.get('objective', best.get('objective'))
    feasible = reported.get('feasible', best.get('feasible'))
    return {
        'method': best.get('method', raw.get('method', 'pso')),
        'instance': best.get('instance', raw.get('instance')),
        'seed': best.get('seed', raw.get('seed')),
        'trips': trips,
        'reported_real_cost_eur': float(real_cost) if real_cost is not None else None,
        'reported_penalty': float(penalty) if penalty is not None else None,
        'reported_objective': float(objective) if objective is not None else None,
        'reported_feasible': bool(feasible) if feasible is not None else None,
    }


def evaluate_pso_with_ga(pso_solution_path: str | Path, ga_instance: dict[str, Any] | str | Path) -> dict[str, Any]:
    """Score a PSO solution file using GA's cost evaluator and check every GA hard limit."""
    if isinstance(ga_instance, (str, Path)): ga_instance = json.loads(Path(ga_instance).read_text(encoding='utf-8'))
    plan_path = Path(pso_solution_path)
    plan = parse_pso_plan(json.loads(plan_path.read_text(encoding='utf-8')))
    vehicles = ga_instance['vehicles']
    customers = ga_instance['customers']
    n_customers = len(customers) - 1
    model = dict(ga_instance.get('model', {}))
    buf = float(model.get('volume_buffer', 0.0))
    min_stops, max_stops = solver.stop_limits(ga_instance)
    horizon = solver.time_horizon(ga_instance)
    pso_groups: list[list[list[int]]] = [[] for _ in vehicles]
    for v_idx, custs in plan['trips']:
        if not 0 <= v_idx < len(vehicles): raise ValueError(f'PSO trip references invalid vehicle index {v_idx} for fleet size {len(vehicles)}')
        pso_groups[v_idx].append(custs)
    scheduled_trips = solver.schedule(pso_groups, ga_instance, vehicles)
    cost = solver.evaluate_costs(scheduled_trips, vehicles, ga_instance)
    visits: list[int] = []
    violations: list[str] = []
    within_coverage = within_payload = within_physical_volume = within_volume_buffer = within_max_stops = within_min_stops = within_horizon = True
    volume_overflow_m3 = 0.0
    volume_overflow_trips = 0
    max_trip_stops = 0
    max_vehicle_minutes = 0.0
    total_distance_km = 0.0
    total_fuel_litres = 0.0
    for trip in scheduled_trips:
        k = trip['vehicle']; v = vehicles[k]; route = trip['customers']
        if not route or any(not isinstance(i, int) or not 1 <= i <= n_customers for i in route): within_coverage = False
        visits.extend(route)
        max_trip_stops = max(max_trip_stops, len(route))
        if len(route) > max_stops: within_max_stops = False
        if len(route) < min_stops: within_min_stops = False
        w = sum(customers[i]['weight_kg'] for i in route if 1 <= i <= n_customers)
        vol = sum(customers[i]['volume_m3'] for i in route if 1 <= i <= n_customers)
        if w > v['payload_kg'] + solver.EPS: within_payload = False
        if vol > v['volume_m3'] + solver.EPS: within_physical_volume = False
        usable = v['volume_m3'] * (1.0 - buf)
        if vol > usable + solver.EPS:
            within_volume_buffer = False
            volume_overflow_trips += 1
            volume_overflow_m3 += vol - usable
        max_vehicle_minutes = max(max_vehicle_minutes, float(trip['finish_minutes']))
        if horizon != math.inf and trip['finish_minutes'] > horizon + solver.EPS: within_horizon = False
        total_distance_km += float(trip['distance_km']); total_fuel_litres += float(trip['fuel_litres'])
    if sorted(visits) != list(range(1, n_customers + 1)): within_coverage = False
    if not within_coverage: violations.append('coverage')
    if not within_payload: violations.append('payload')
    if not within_physical_volume: violations.append('physical_volume')
    if not within_volume_buffer: violations.append('usable_volume')
    if not within_max_stops: violations.append('max_stops')
    if not within_min_stops: violations.append('min_stops')
    if not within_horizon: violations.append('workday_horizon')
    try:
        solver.validate_solution(ga_instance, scheduled_trips)
        strict_feasible = True
    except solver.SolutionViolation as exc:
        strict_feasible = False
        if exc.reason not in violations: violations.append(exc.reason)
    except ValueError as exc:
        strict_feasible = False
        if 'validation_error' not in violations: violations.append(f'validation_error:{exc}')
    breaks_hard_limits = (not strict_feasible) or bool(violations)
    reported_cost = plan['reported_real_cost_eur']
    diff = round(abs(cost['real_cost_eur'] - reported_cost), 6) if reported_cost is not None else None
    cost_matches = diff < 0.01 if diff is not None else None
    return {
        'plan_file': plan_path.name,
        'method': plan['method'],
        'instance': plan['instance'] or ga_instance.get('name'),
        'seed': plan['seed'],
        'pso_reported_real_cost_eur': reported_cost,
        'pso_reported_true_cost_eur': reported_cost,
        'pso_reported_penalty': plan['reported_penalty'],
        'pso_reported_objective': plan['reported_objective'],
        'pso_reported_feasible': plan['reported_feasible'],
        'ga_real_cost_eur': cost['real_cost_eur'],
        'ga_penalty_eur': cost['penalty_eur'],
        'ga_total_eur': cost['total_eur'],
        'cost_difference': diff,
        'cost_difference_eur': diff,
        'agreement_within_1_cent': cost_matches,
        'cost_matches': cost_matches,
        'feasible': strict_feasible,
        'ga_strict_feasible': strict_feasible,
        'breaks_ga_hard_limits': breaks_hard_limits,
        'hard_limit_violations': violations,
        'within_coverage': within_coverage,
        'within_payload': within_payload,
        'within_physical_volume': within_physical_volume,
        'within_volume_buffer': within_volume_buffer,
        'volume_overflow_m3': round(volume_overflow_m3, 6),
        'volume_overflow_trips': volume_overflow_trips,
        'volume_overflow_penalty_eur': round(volume_overflow_m3 * 100.0, 4),
        'within_max_stops': within_max_stops,
        'max_trip_stops': max_trip_stops,
        'within_horizon': within_horizon,
        'max_vehicle_minutes': round(max_vehicle_minutes, 4),
        'trips': len(scheduled_trips),
        'distance_km': round(total_distance_km, 6),
        'fuel_litres': round(total_fuel_litres, 6),
    }


def audit_pso_plans(plans_dir: str | Path, instances_dir: str | Path | None = None, pso_days_dir: str | Path | None = None, min_stops_penalty: float = 500.0) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Audit every PSO plan JSON in plans_dir against GA cost and GA hard limits."""
    if (instances_dir is None) == (pso_days_dir is None): raise ValueError('Supply exactly one of instances_dir or pso_days_dir')
    pdir = Path(plans_dir)
    plan_files = sorted(pdir.glob('*.json'))
    if not plan_files: raise FileNotFoundError(f'No plan JSON files found in {pdir}')
    inst_cache: dict[str, dict[str, Any]] = {}
    rows: list[dict[str, Any]] = []
    for pf in plan_files:
        raw = json.loads(pf.read_text(encoding='utf-8'))
        inst_name = raw.get('instance')
        if not inst_name: raise ValueError(f'Plan file {pf.name} missing top-level instance name')
        if inst_name not in inst_cache:
            if instances_dir is not None:
                inst_path = Path(instances_dir) / f'{inst_name}.json'
                if not inst_path.is_file(): raise FileNotFoundError(f'Missing GA instance JSON for {inst_name}: {inst_path}')
                inst_cache[inst_name] = json.loads(inst_path.read_text(encoding='utf-8'))
            else:
                day_path = Path(pso_days_dir) / inst_name
                if not day_path.is_dir(): raise FileNotFoundError(f'Missing PSO day directory for {inst_name}: {day_path}')
                inst_cache[inst_name] = load_pso_osm_day_as_ga_instance(day_path, min_stops_penalty=min_stops_penalty)
        rows.append(evaluate_pso_with_ga(pf, inst_cache[inst_name]))
    violation_counts: dict[str, int] = {}
    by_method: dict[str, dict[str, Any]] = {}
    for r in rows:
        for v in r['hard_limit_violations']: violation_counts[v] = violation_counts.get(v, 0) + 1
        m = by_method.setdefault(r['method'], {'plans':0,'cost_matches':0,'breaks_hard_limits':0,'ga_strict_feasible':0,'max_cost_diff_eur':0.0,'sum_ga_real_cost_eur':0.0,'sum_pso_real_cost_eur':0.0,'violations':{}})
        m['plans'] += 1
        m['cost_matches'] += int(bool(r['cost_matches']))
        m['breaks_hard_limits'] += int(bool(r['breaks_ga_hard_limits']))
        m['ga_strict_feasible'] += int(bool(r['ga_strict_feasible']))
        if r['cost_difference_eur'] is not None: m['max_cost_diff_eur'] = max(m['max_cost_diff_eur'], r['cost_difference_eur'])
        m['sum_ga_real_cost_eur'] += r['ga_real_cost_eur']
        if r['pso_reported_real_cost_eur'] is not None: m['sum_pso_real_cost_eur'] += r['pso_reported_real_cost_eur']
        for v in r['hard_limit_violations']: m['violations'][v] = m['violations'].get(v, 0) + 1
    for m in by_method.values():
        m['mean_ga_real_cost_eur'] = round(m.pop('sum_ga_real_cost_eur') / m['plans'], 4)
        m['mean_pso_real_cost_eur'] = round(m.pop('sum_pso_real_cost_eur') / m['plans'], 4)
        m['max_cost_diff_eur'] = round(m['max_cost_diff_eur'], 6)
    summary = {
        'plans_audited': len(rows),
        'days_covered': len(inst_cache),
        'cost_matches': sum(1 for r in rows if r['cost_matches']),
        'cost_mismatches': sum(1 for r in rows if r['cost_matches'] is False),
        'max_cost_diff_eur': round(max((r['cost_difference_eur'] for r in rows if r['cost_difference_eur'] is not None), default=0.0), 6),
        'ga_strict_feasible': sum(1 for r in rows if r['ga_strict_feasible']),
        'breaks_ga_hard_limits': sum(1 for r in rows if r['breaks_ga_hard_limits']),
        'violation_counts': dict(sorted(violation_counts.items())),
        'max_vehicle_minutes': round(max(r['max_vehicle_minutes'] for r in rows), 4),
        'max_trip_stops': max(r['max_trip_stops'] for r in rows),
        'by_method': dict(sorted(by_method.items())),
    }
    return rows, summary


def write_audit_outputs(rows: list[dict[str, Any]], summary: dict[str, Any], output_csv: str | Path | None = None, output_md: str | Path | None = None):
    """Write per-plan CSV and Markdown summary of a PSO plan audit."""
    if output_csv is not None:
        csv_path = Path(output_csv); csv_path.parent.mkdir(parents=True, exist_ok=True)
        with csv_path.open('w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=AUDIT_CSV_FIELDS)
            writer.writeheader()
            for r in rows:
                row_out = {k: r.get(k) for k in AUDIT_CSV_FIELDS}
                row_out['hard_limit_violations'] = ';'.join(r['hard_limit_violations'])
                writer.writerow(row_out)
    if output_md is not None:
        md_path = Path(output_md); md_path.parent.mkdir(parents=True, exist_ok=True)
        viol_str = ', '.join(f'`{k}`: {v}' for k,v in summary['violation_counts'].items()) or 'none'
        lines = [
            '# PSO `test100` Plan Cross-Evaluation Audit',
            '',
            f"- **Plans audited**: {summary['plans_audited']} across {summary['days_covered']} days",
            f"- **Operating cost matches GA (`< 0.01 EUR`)**: {summary['cost_matches']}/{summary['plans_audited']} (max diff: `{summary['max_cost_diff_eur']:.6f}` EUR)",
            f"- **Passes all GA hard limits**: {summary['ga_strict_feasible']}/{summary['plans_audited']}",
            f"- **Breaks GA hard limits**: {summary['breaks_ga_hard_limits']}/{summary['plans_audited']} ({viol_str})",
            f"- **Max vehicle day duration**: {summary['max_vehicle_minutes']:.2f} min (limit: 960.0 min) | **Max stops/trip**: {summary['max_trip_stops']} (limit: 50)",
            '',
            '## Summary by PSO Method',
            '',
            '| PSO Method | Plans | Cost Matches GA | Max Cost Diff (EUR) | Passes GA Hard Limits | Breaks GA Hard Limits | Mean Real Cost (EUR) | Violation Breakdown |',
            '|---|---:|---:|---:|---:|---:|---:|---|',
        ]
        for method, m in summary['by_method'].items():
            mv = ', '.join(f'{k}: {v}' for k,v in sorted(m['violations'].items())) or 'none'
            lines.append(f"| `{method}` | {m['plans']} | {m['cost_matches']}/{m['plans']} | {m['max_cost_diff_eur']:.6f} | {m['ga_strict_feasible']}/{m['plans']} | {m['breaks_hard_limits']}/{m['plans']} | {m['mean_ga_real_cost_eur']:.2f} | {mv} |")
        lines.extend([
            '',
            '> **Policy note**: PSO treats the 10% volume reserve (`required_free_volume_ratio = 0.1`) as a soft penalty (`100 EUR/m³` above 90% usable volume, hard-infeasible only above 100% physical volume), whereas GA enforces 90% usable volume as a hard limit. Plans breaking only `usable_volume` therefore match GA operating cost while failing GA\'s strict hard-limit validator.',
            '',
            '## Per-Plan Breakdown (First 30 Plans Breaking GA Hard Limits)',
            '',
            '| Plan File | Method | Day | Seed | PSO Real Cost (EUR) | GA Real Cost (EUR) | Cost Match | Breaks GA Hard Limits | Violations | Overflow (m³) | Max Day (min) |',
            '|---|---|---|---:|---:|---:|---|---|---|---:|---:|',
        ])
        broken = [r for r in rows if r['breaks_ga_hard_limits']]
        for r in broken[:30]:
            vlist = ', '.join(r['hard_limit_violations']) or 'none'
            lines.append(f"| `{r['plan_file']}` | `{r['method']}` | `{r['instance']}` | {r['seed']} | {r['pso_reported_real_cost_eur']:.4f} | {r['ga_real_cost_eur']:.4f} | {'Yes' if r['cost_matches'] else 'No'} | Yes | `{vlist}` | {r['volume_overflow_m3']:.4f} | {r['max_vehicle_minutes']:.2f} |")
        if len(broken) > 30: lines.append(f"\n*Showing 30 of {len(broken)} plans breaking GA hard limits. See the full per-plan CSV for all {len(rows)} plans.*")
        md_path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def evaluate_ga_with_pso(ga_solution_path: str | Path, pso_dataset_dir: str | Path, pso_repo_dir: str | Path, preserve_trip_order: bool = True) -> dict[str, Any]:
    """Score a GA solution file using PSO's cost, day_metrics, and check_solution."""
    import_pso_modules(pso_repo_dir)
    import numpy as np
    from src.cost import DEFAULT_WEIGHTS, day_metrics, return_leg_min, trip_metrics
    from src.data_loader import load_problem
    from src.decoder import Solution, TripPlan, check_solution
    raw = json.loads(Path(ga_solution_path).read_text(encoding='utf-8'))
    data = load_problem(str(pso_dataset_dir))
    best = raw.get('best', raw)
    transports = best.get('transports', raw.get('transports', []))
    if not transports and 'reference_transports' in raw: transports = raw['reference_transports']
    trip_plans: list[TripPlan] = []
    for t in transports:
        k = t['vehicle']; custs = [int(c) for c in t['customers']]
        tm = trip_metrics(data, k, custs, DEFAULT_WEIGHTS)
        trip_plans.append(TripPlan(vehicle_index=k, vehicle_id=data.vehicles[k].vehicle_id, customers=custs, metrics=tm))
    V = data.n_vehicles
    v_times = np.zeros(V, dtype=np.float64); v_last_returns = np.zeros(V, dtype=np.float64)
    for tp in trip_plans:
        k = tp.vehicle_index; v_times[k] += tp.metrics.total_min; ret_min = return_leg_min(data, k, tp.customers[-1])
        v_last_returns[k] = ret_min if preserve_trip_order else max(v_last_returns[k], ret_min)
    days = [day_metrics(data, k, v_times[k], v_last_returns[k], DEFAULT_WEIGHTS) for k in range(V)]
    vehicle_overtime_min = np.array([d.beyond_shift_min for d in days])
    vehicle_overtime_cost = np.array([d.extra_cost for d in days])
    day_overtime_cost = float(vehicle_overtime_cost.sum())
    day_penalty = float(sum(d.penalty for d in days))
    base_cost = sum(t.metrics.base_cost_eur for t in trip_plans)
    true_cost = base_cost + day_overtime_cost
    trip_penalties = sum(t.metrics.penalty for t in trip_plans)
    total_penalty = trip_penalties + day_penalty
    hard_feasible = all(not getattr(t.metrics, 'hard_infeasible', False) for t in trip_plans) and all(not getattr(d, 'hard_infeasible', False) for d in days)
    sol_kwargs = dict(
        trips=trip_plans, true_cost_eur=float(true_cost), penalty=float(total_penalty), objective=float(true_cost + total_penalty),
        feasible=(hard_feasible if 'hard_feasible' in inspect.signature(Solution).parameters else total_penalty <= 1e-7),
        total_distance_km=float(sum(t.metrics.distance_km for t in trip_plans)), total_time_min=float(sum(t.metrics.total_min for t in trip_plans)),
        total_weight_kg=float(sum(t.metrics.weight_kg for t in trip_plans)), total_volume_m3=float(sum(t.metrics.volume_m3 for t in trip_plans)),
        vehicle_total_min=v_times, vehicle_overtime_min=vehicle_overtime_min, vehicle_overtime_cost=vehicle_overtime_cost,
        day_overtime_cost=day_overtime_cost, method=raw.get('method', 'ga'),
        vehicle_night_min=np.array([d.night_min for d in days]), vehicle_last_delivery_min=np.array([d.last_delivery_min for d in days]),
        vehicle_day_penalty=np.array([d.penalty for d in days]),
    )
    if 'hard_feasible' in inspect.signature(Solution).parameters: sol_kwargs['hard_feasible'] = hard_feasible
    pso_sol = Solution(**sol_kwargs)
    errors = check_solution(data, pso_sol)
    ga_cost = best.get('cost', {}).get('real_cost_eur') if isinstance(best.get('cost'), dict) else None
    if ga_cost is None and 'validation' in raw and 'cost' in raw['validation']: ga_cost = raw['validation']['cost'].get('real_cost_eur')
    diff = abs(true_cost - ga_cost) if ga_cost is not None else None
    return {
        'method': raw.get('method', 'ga'),
        'ga_reported_cost_eur': ga_cost,
        'pso_true_cost_eur': round(float(true_cost), 4),
        'pso_penalty': round(float(total_penalty), 4),
        'pso_day_penalty': round(float(day_penalty), 4),
        'pso_longest_day_h': round(float(pso_sol.longest_day_min) / 60.0, 2),
        'pso_overtime_h': round(float(vehicle_overtime_min.sum()) / 60.0, 2),
        'check_errors': errors,
        'cost_difference': diff,
        'agreement_within_1_cent': diff < 0.01 if diff is not None else None,
        'pso_feasible': pso_sol.feasible and len(errors) == 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    p1 = sub.add_parser('pso-to-ga', help='Evaluate one PSO plan with GA evaluator and hard-limit checker')
    p1.add_argument('--pso-solution', type=Path, required=True, help='Path to PSO plan JSON')
    p1.add_argument('--ga-instance', type=Path, required=True, help='Path to GA instance JSON')
    p2 = sub.add_parser('ga-to-pso', help='Evaluate GA plan with PSO validator')
    p2.add_argument('--ga-solution', type=Path, required=True, help='Path to GA solution JSON')
    p2.add_argument('--pso-dataset', type=Path, required=True, help='Path to PSO instance/dataset folder')
    p2.add_argument('--pso-repo', type=Path, required=True, help='Explicit path to industrial-transport repo')
    p2.add_argument('--reorder-last-trip', action='store_true', default=False, help='Reorder trips to put max return leg last (PSO convention) instead of preserving plan sequence')
    p3 = sub.add_parser('audit-plans', help='Audit all PSO plans in comparison/test100/plans for GA cost parity and hard-limit compliance')
    p3.add_argument('--plans-dir', type=Path, required=True, help='Directory containing PSO plan JSON files (e.g. comparison/test100/plans)')
    src_group = p3.add_mutually_exclusive_group(required=True)
    src_group.add_argument('--instances-dir', type=Path, help='Directory of pre-imported GA road JSONs (day_5001.json..)')
    src_group.add_argument('--pso-days-dir', type=Path, help='Directory of raw PSO OSM day folders (cache/osm_days/test100)')
    p3.add_argument('--min-stops-penalty', type=float, default=500.0, help='GA min-stops penalty EUR/missing customer when loading raw PSO days (default: 500.0)')
    p3.add_argument('--output-csv', type=Path, help='Optional output CSV path for per-plan results')
    p3.add_argument('--output-md', type=Path, help='Optional output Markdown report path')
    args = parser.parse_args()
    if args.command == 'pso-to-ga':
        print(json.dumps(evaluate_pso_with_ga(args.pso_solution, args.ga_instance), indent=2))
    elif args.command == 'ga-to-pso':
        print(json.dumps(evaluate_ga_with_pso(args.ga_solution, args.pso_dataset, pso_repo_dir=args.pso_repo, preserve_trip_order=not args.reorder_last_trip), indent=2))
    elif args.command == 'audit-plans':
        rows, summary = audit_pso_plans(args.plans_dir, instances_dir=args.instances_dir, pso_days_dir=args.pso_days_dir, min_stops_penalty=args.min_stops_penalty)
        write_audit_outputs(rows, summary, output_csv=args.output_csv, output_md=args.output_md)
        print(json.dumps(summary, indent=2))


if __name__ == '__main__': main()
