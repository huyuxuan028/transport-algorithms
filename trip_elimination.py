"""Atomic short-trip elimination using bounded capacity/time-aware insertion.

One construction is one local trial, not one insertion-position examination.
The latter is reported separately because construction trials cost more than
single-customer trials. No partial construction ever replaces an incumbent.
"""
from solver import EPS, schedule, soft_min_stops, stop_limits, time_horizon


def elimination_moves(groups, instance):
    minimum = soft_min_stops(instance)
    short = [(k, t) for k, trips in enumerate(groups) for t, route in enumerate(trips)
             if len(route) < minimum]
    short.sort(key=lambda key: (len(groups[key[0]][key[1]]), key))
    for variant in range(4):
        for key in short:
            yield key, variant


def construct_elimination(groups, source, variant, instance, vehicles, buffer, overrides, counters):
    """Return a complete proposed schedule, or None when insertion fails."""
    updated = [[route[:] for route in trips] for trips in groups]
    k, t = source
    pending = updated[k].pop(t)
    customers = instance['customers']
    # Multiple deterministic orders expose different capacity combinations.
    if variant == 0:
        pending.sort(key=lambda i: (-customers[i]['volume_m3'], -customers[i]['weight_kg'], i))
    elif variant == 1:
        pending.sort(key=lambda i: (-customers[i]['weight_kg'], -customers[i]['volume_m3'], i))
    elif variant == 2:
        pending.sort(key=lambda i: (-customers[i]['service_minutes'], i))
    else:
        pending.reverse()
    routes = [(a, b) for a, trips in enumerate(updated) for b in range(len(trips))]
    if not routes:
        return None
    distance = instance['distance_matrix_m']
    duration = instance.get('duration_matrix_s')
    minimum, maximum = stop_limits(instance)
    soft_minimum = soft_min_stops(instance)
    horizon = time_horizon(instance)
    model = instance['model']
    settings = overrides or {}
    penalty = settings.get('min_stops_penalty_eur_per_customer', model.get('min_stops_penalty_eur_per_customer', 0.))
    initial = schedule(updated, instance, vehicles)
    work = [0.] * len(vehicles)
    for trip in initial:
        work[trip['vehicle']] = trip['finish_minutes']
    loads = {(a,b): [sum(customers[i]['weight_kg'] for i in updated[a][b]),
                     sum(customers[i]['volume_m3'] for i in updated[a][b])] for a,b in routes}
    for node in pending:
        customer = customers[node]
        best = None
        for a,b in routes:
            route = updated[a][b]
            vehicle = vehicles[a]
            weight, volume = loads[a,b]
            if (len(route) >= maximum or weight+customer['weight_kg'] > vehicle['payload_kg']+EPS
                    or volume+customer['volume_m3'] > vehicle['volume_m3']*(1-buffer)+EPS):
                continue
            for position in range(len(route)+1):
                counters['insertion_positions'] += 1
                left = route[position-1] if position else 0
                right = route[position] if position < len(route) else 0
                delta_m = distance[left][node]+distance[node][right]-distance[left][right]
                delta_travel = ((duration[left][node]+duration[node][right]-duration[left][right])/60
                                if duration is not None else delta_m/1000/vehicle.get('speed_kmh', model['schedule_average_speed_kmh'])*60)
                extra = delta_travel+customer['service_minutes']
                if work[a]+extra > horizon+EPS:
                    continue
                # Final acceptance uses the shared full cost evaluator. This
                # surrogate ranks insertions by penalty, then time/distance;
                # it is not an exact monetary or global insertion optimizer.
                penalty_delta = -penalty if len(route) < soft_minimum else 0.
                score = (penalty_delta, extra if variant != 3 else delta_m, delta_m, a, b, position)
                if best is None or score < best[0]:
                    best = score, a, b, position, extra
        if best is None:
            return None
        _, a,b,position,extra = best
        updated[a][b].insert(position, node)
        loads[a,b][0] += customer['weight_kg']
        loads[a,b][1] += customer['volume_m3']
        work[a] += extra
    if any(len(route) < minimum for trips in updated for route in trips):
        return None
    return schedule(updated, instance, vehicles)
