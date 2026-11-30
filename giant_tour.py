"""Fixed-fleet road-cost GA. A chromosome contains customer IDs only."""
from collections import deque
from functools import lru_cache
from itertools import accumulate, chain, pairwise
from math import atan2, inf
from operator import itemgetter
import random
import time

import solver as base

SPLIT_OT_WEIGHT = 0.35


class Decoder:
    def __init__(self, inst, buf):
        self.inst = inst
        self.buffer = buf
        self.fleet = inst['vehicles']
        model = inst['model']
        self.horizon = base.time_horizon(inst)
        self.shift = model.get('shift_hours', 8) * 60
        self.premium = model.get('overtime_multiplier', 2) - 1
        self.min_stops = model.get('min_stops_per_trip', 10)
        self.max_stops = base.stop_limits(inst)[1]
        self.vol = [c['volume_m3'] for c in inst['customers']]
        self.kg = [c['weight_kg'] for c in inst['customers']]
        self.service = [c['service_minutes'] for c in inst['customers']]
        self.km = [[d / 1000 for d in row] for row in inst['distance_matrix_m']]
        self.minutes = [[t / 60 for t in row] for row in inst['duration_matrix_s']]
        self.neighbors = [sorted(range(1, len(row)), key=row.__getitem__) for row in self.minutes]
        self.types = base.fixed_type_indices(inst)
        self.km_rate = []
        self.wage = []
        self.capacity = []
        self.metric = []
        self.metric_col = []
        self.split_metric = []
        ot_mult = 1 + self.premium
        split_mult = 1 + SPLIT_OT_WEIGHT * self.premium
        for v in inst['vehicle_types']:
            rate = (v['fuel_l_per_100km'] * model.get('fuel_price_eur_per_l', 1.65) / 100
                    + v.get('maintenance_eur_per_1000km', base.DEFAULT_COST['maint'].get(v['id'], 80)) / 1000)
            wage = v.get('wage_eur_per_h', 20) / 60
            pwage = wage * ot_mult
            swage = wage * split_mult
            self.km_rate.append(rate)
            self.wage.append(wage)
            self.capacity.append((v['volume_m3'] * (1 - buf) + base.EPS, v['payload_kg'] + base.EPS))
            mat = [[rate * d + pwage * t for d, t in zip(dr, tr)]
                   for dr, tr in zip(self.km, self.minutes)]
            self.metric.append(mat)
            self.metric_col.append([[row[j] for row in mat] for j in range(len(mat))])
            self.split_metric.append([[rate * d + swage * t for d, t in zip(dr, tr)]
                                      for dr, tr in zip(self.km, self.minutes)])
        self.available = sorted(set(self.types))
        self.vehicle_wages = [self.wage[t] for t in self.types]
        self.vehicle_rates = [self.km_rate[t] for t in self.types]
        # Per-run caches: scattered random trips age out; successful trips remain hot.
        self.polish = lru_cache(maxsize=65536)(self._polish)
        self.or_opt = lru_cache(maxsize=65536)(self._or_opt)
        self.stats = lru_cache(maxsize=65536)(self._stats)
        self.cached_split = lru_cache(maxsize=512)(self.split)
        self.assign = lru_cache(maxsize=512)(self._assign)
        self.prepared_routes = lru_cache(maxsize=512)(self._prepare_routes)

    def _stats(self, route):
        edges = (0, *route, 0)
        km = sum(self.km[a][b] for a, b in pairwise(edges))
        minutes = sum(self.minutes[a][b] for a, b in pairwise(edges)) + sum(map(self.service.__getitem__, route))
        vol = sum(map(self.vol.__getitem__, route))
        kg = sum(map(self.kg.__getitem__, route))
        fits = tuple(k for k, t in enumerate(self.types)
                     if vol <= self.capacity[t][0] and kg <= self.capacity[t][1])
        return vol, minutes, km, fits

    def _or_opt(self, route, kind):
        m = len(route)
        if m < 3:
            return route
        d = self.metric[kind]
        col = self.metric_col[kind]
        r = list(route)
        changed = False
        for _ in range(3):
            p = [0, *r, 0]
            ec = [d[p[j]][p[j + 1]] for j in range(m + 1)]
            arcs = list(zip(range(m + 1), p, p[1:], ec))
            best = -base.EPS
            move = None
            for k in (1, 2):
                if m <= k:
                    continue
                for i in range(m - k + 1):
                    col_u = col[p[i + 1]]
                    row_v = d[p[i + k]]
                    rem = d[p[i]][p[i + k + 1]] - ec[i] - ec[i + k]
                    for j, a, b, edge in chain(arcs[:i], arcs[i + k + 1:]):
                        delta = rem + col_u[a] + row_v[b] - edge
                        if delta < best:
                            best = delta
                            move = (k, i, j)
            if move is None:
                break
            changed = True
            k, i, j = move
            seg = r[i:i + k]
            del r[i:i + k]
            ins = j - k if j > i else j
            r[ins:ins] = seg
        if changed:
            r = base.two_opt(r, d, passes=6)
        return tuple(r)

    def _polish(self, route, kind):
        r2 = tuple(base.two_opt(list(route), self.metric[kind], passes=24))
        return self.or_opt(r2, kind)

    def split(self, order):
        n = len(order)
        volume = list(accumulate(map(self.vol.__getitem__, order), initial=0.0))
        weight = list(accumulate(map(self.kg.__getitem__, order), initial=0.0))
        # Segment i:j costs entry[i] + exit[j]. Both include the appropriate
        # directed depot leg; their prefix difference includes service wages.
        costs = []
        for t in self.available:
            matrix = self.split_metric[t]
            wage = self.wage[t]
            prefix = 0.0
            entry = []
            finish = [0.0]
            prev = 0
            for node in order:
                prefix += matrix[prev][node]
                entry.append(matrix[0][node] - prefix)
                prefix += wage * self.service[node]
                finish.append(prefix + matrix[node][0])
                prev = node
            costs.append((entry, finish, *self.capacity[t], deque()))
        dp = [inf] * (n + 1)
        dp[0] = 0.0
        parent = [0] * (n + 1)
        minimum, maximum = self.min_stops, self.max_stops
        for j in range(minimum, n + 1):
            i = j - minimum
            lower = j - maximum
            best = inf
            for entry, finish, cap, payload, window in costs:
                # With nonnegative loads, admissible starts form a sliding window.
                # A later start with lower entry cost dominates an earlier one.
                if dp[i] < inf:
                    value = dp[i] + entry[i]
                    while window and window[-1][1] >= value:
                        window.pop()
                    window.append((i, value))
                vmin, wmin = volume[j] - cap, weight[j] - payload
                while window:
                    idx, value = window[0]
                    if idx >= lower and volume[idx] >= vmin and weight[idx] >= wmin:
                        break
                    window.popleft()
                if window and value + finish[j] < best:
                    best, parent[j] = value + finish[j], idx
            dp[j] = best
        if dp[n] == inf:
            # No zero-shortfall partition. Minimise (missing customers, EUR) exactly.
            ranks = [(inf, inf)] * (n + 1)
            ranks[0] = (0, 0.0)
            for j in range(1, n + 1):
                for i in range(max(0, j - maximum), j):
                    short = ranks[i][0] + max(0, minimum - (j - i))
                    if short > ranks[j][0]:
                        continue
                    for entry, finish, cap, payload, _ in costs:
                        if volume[j] - volume[i] <= cap and weight[j] - weight[i] <= payload:
                            rank = (short, ranks[i][1] + entry[i] + finish[j])
                            if rank < ranks[j]:
                                ranks[j], parent[j] = rank, i
            if ranks[n][0] == inf:
                raise base.InfeasiblePartition('No capacity-feasible giant-tour partition')
        routes = []
        j = n
        while j:
            i = parent[j]
            routes.append(tuple(order[i:j]))
            j = i
        return tuple(reversed(routes))

    def _assign(self, routes):
        stats = [self.stats(r) for r in routes]
        horizon, shift, premium = self.horizon, self.shift, self.premium
        wage, rate = self.vehicle_wages, self.vehicle_rates
        clocks = [0.0] * len(self.fleet)
        owners = [0] * len(routes)

        def delta(k, minutes, km):
            old = clocks[k]
            new = old + minutes
            excess = max(0., new - horizon) - max(0., old - horizon)
            overtime = max(0., new - shift) - max(0., old - shift)
            return excess, wage[k] * (minutes + premium * overtime) + rate[k] * km

        for i in sorted(range(len(routes)), key=lambda i: -stats[i][0]):
            _, minutes, km, fits = stats[i]
            k = min(fits, key=lambda k: (*delta(k, minutes, km), clocks[k], k))
            clocks[k] += minutes
            owners[i] = k

        def move_improves(a, b, minutes, km):
            ea, ca = delta(a, -minutes, -km)
            eb, cb = delta(b, minutes, km)
            excess = ea + eb
            return excess < -base.EPS or (abs(excess) <= base.EPS and ca + cb < -base.EPS)

        for exchange in (False, True):
            for _ in range(3):
                changed = False
                for i, (_, minutes, km, fits) in enumerate(stats):
                    a = owners[i]
                    if exchange:
                        for j in range(i):
                            b = owners[j]
                            if a == b or b not in fits or a not in stats[j][3]:
                                continue
                            dm, dk = minutes - stats[j][1], km - stats[j][2]
                            if move_improves(a, b, dm, dk):
                                owners[i], owners[j] = b, a
                                clocks[a] -= dm
                                clocks[b] += dm
                                changed = True
                                break
                    else:
                        for b in fits:
                            if a != b and move_improves(a, b, minutes, km):
                                owners[i] = b
                                clocks[a] -= minutes
                                clocks[b] += minutes
                                changed = True
                                break
                if not changed:
                    break
        return tuple(owners)

    def candidate(self, routes, owners):
        groups = [[] for _ in self.fleet]
        for r, k in zip(routes, owners):
            groups[k].append(list(r))
        trips = base.schedule(groups, self.inst, self.fleet)
        excess = base.horizon_excess(trips, len(groups), self.horizon)
        # Validate and price feasible candidates in the same decode. The winning
        # validation is returned directly without an additional full-plan pricing.
        validation = None if excess else base.validate_solution(self.inst, trips, self.fleet, volume_buffer=self.buffer)
        cost = validation['cost'] if validation else base.evaluate_costs(trips, self.fleet, self.inst)
        return dict(genome=list(chain.from_iterable(routes)), routes=routes, fleet=self.fleet,
                    transports=trips, cost=cost, total_eur=cost['total_eur'],
                    distance_km=sum(t['distance_km'] for t in trips), fuel_litres=sum(t['fuel_litres'] for t in trips),
                    horizon_excess_minutes=excess, validation=validation)

    def consolidate(self, routes, owners):
        routes = list(routes)
        owners = list(owners)
        min_pen = self.inst['model'].get('min_stops_penalty_eur_per_customer', 0.0)
        any_merged = False
        for k in range(len(self.fleet)):
            t = self.types[k]
            cap_v, cap_w = self.capacity[t]
            mat = self.metric[t]
            wk, rk = self.wage[t], self.km_rate[t]
            while True:
                idxs = [i for i, owner in enumerate(owners) if owner == k]
                if len(idxs) < 2:
                    break
                st = [self.stats(routes[i]) for i in idxs]
                ws = [sum(map(self.kg.__getitem__, routes[i])) for i in idxs]
                clock = sum(s[1] for s in st)
                old_ex = max(0., clock - self.horizon)
                old_ot = max(0., clock - self.shift)
                best_key = None
                best_pair = None
                for a in range(len(idxs) - 1):
                    ra = routes[idxs[a]]
                    for b in range(a + 1, len(idxs)):
                        rb = routes[idxs[b]]
                        if len(ra) + len(rb) > self.max_stops:
                            continue
                        if st[a][0] + st[b][0] > cap_v or ws[a] + ws[b] > cap_w:
                            continue
                        cat = ra + rb if mat[ra[-1]][rb[0]] <= mat[rb[-1]][ra[0]] else rb + ra
                        merged = self.polish(cat, t)
                        _, mm, mkm, mfits = self.stats(merged)
                        if k not in mfits:
                            continue
                        new_clock = clock - st[a][1] - st[b][1] + mm
                        if new_clock > self.horizon:
                            continue
                        dm = mm - st[a][1] - st[b][1]
                        dk = mkm - st[a][2] - st[b][2]
                        dot = max(0., new_clock - self.shift) - old_ot
                        psave = min_pen * (max(0, self.min_stops - len(ra)) + max(0, self.min_stops - len(rb))
                                           - max(0, self.min_stops - len(merged)))
                        deur = wk * (dm + self.premium * dot) + rk * dk - psave
                        dex = -old_ex
                        if dex < -base.EPS or deur < -base.EPS:
                            key = (dex, deur)
                            if best_key is None or key < best_key:
                                best_key = key
                                best_pair = (idxs[a], idxs[b], merged)
                if best_pair is None:
                    break
                ia, ib, merged = best_pair
                routes[ia] = merged
                del routes[ib]
                del owners[ib]
                any_merged = True
        if any_merged:
            owners = self.assign(tuple(routes))
            repol = [self.polish(r, self.types[k]) for r, k in zip(routes, owners)]
            if repol != routes:
                routes = repol
                owners = self.assign(tuple(routes))
        return routes, owners

    def _prepare_routes(self, routes):
        owners = self.assign(routes)
        polished = tuple(self.polish(r, self.types[k]) for r, k in zip(routes, owners))
        if polished != routes:
            owners = self.assign(polished)
        polished, owners = self.consolidate(polished, owners)
        return tuple(polished), tuple(owners)

    def decode(self, order):
        polished, owners = self.prepared_routes(self.cached_split(tuple(order)))
        return self.candidate(polished, owners)


def seed_tours(d, rng):
    nodes = list(range(1, len(d.vol)))
    coords = d.inst['coordinates_km']
    x0, y0 = coords[0]
    sweep = sorted(nodes, key=lambda i: atan2(coords[i][1] - y0, coords[i][0] - x0))

    def nearest(group, randomized=False):
        left = set(group)
        last = 0
        while left:
            near = (i for i in d.neighbors[last] if i in left)
            last = next(near)
            if randomized and rng.random() < .2:
                last = next(near, last)
            left.remove(last)
            yield last

    yield 'nearest', list(nearest(nodes))
    for step in range(6):
        cut = len(nodes) * (step // 2) // 3
        order = sweep[cut:] + sweep[:cut]
        yield 'sweep', order if step % 2 == 0 else order[::-1]
    for threshold in (.279, .24, .32, .22, .35):
        small = [i for i in sweep if d.vol[i] <= threshold]
        large = [i for i in sweep if d.vol[i] > threshold]
        yield 'small-first', small + list(nearest(large))
        yield 'small-first', small[::-1] + large[::-1]
        yield 'randomized', list(nearest(small, True)) + list(nearest(large, True))
        yield 'randomized', small + list(nearest(large, True))
    while True:
        yield 'random', rng.sample(nodes, len(nodes))


def trip_cross(parent, donor, rng):
    routes = parent['routes']
    blocks = rng.sample(donor['routes'], rng.randint(1, min(4, len(donor['routes']))))
    positions = {node: i for i, node in enumerate(parent['genome'])}
    bounds = list(accumulate(map(len, routes), initial=0))
    insertions = [[] for _ in bounds]
    removed = set()
    for block in blocks:
        middle = sum(positions[i] for i in block) / len(block)
        boundary = min(range(len(bounds)), key=lambda i: abs(bounds[i] - middle))
        insertions[boundary].extend(block)
        removed.update(block)
    result = []
    for block, route in zip(insertions, [*routes, ()]):
        result.extend(block)
        result.extend(i for i in route if i not in removed)
    return result


def mutate(order, rng, neighbors):
    if len(order) < 2:
        return
    i, j = rng.sample(range(len(order)), 2)
    if rng.random() < .8:
        near = neighbors[order[i]][:min(12, len(order))]
        j = order.index(rng.choice(near))
    op = rng.randrange(3)
    if op == 0:
        order[i], order[j] = order[j], order[i]
    elif op == 1:
        order.insert(j, order.pop(i))
    else:
        i, j = sorted((i, j))
        order[i:j + 1] = reversed(order[i:j + 1])


def search(inst, seed, population, generations, rate, buf, audit, crossover_rate, budget):
    start = time.perf_counter()
    if population > 20013:
        raise ValueError('Population exceeds the 20,013 evaluation budget')
    d = Decoder(inst, buf)
    rng = random.Random(seed)
    used = 0
    best = None

    def register(plan):
        nonlocal used, best
        used += 1
        excess = plan['horizon_excess_minutes']
        plan['score'] = ((excess, plan['total_eur']) if rate is None else plan['total_eur'] + rate * excess)
        # Trips on identical physical vehicles are interchangeable; route order on a day is free.
        groups = [[] for _ in d.fleet]
        for trip in plan['transports']:
            groups[trip['vehicle']].append(tuple(trip['customers']))
        plan['signature'] = tuple(sorted((kind, tuple(sorted(g))) for kind, g in zip(d.types, groups)))
        if plan['validation'] and (best is None or plan['total_eur'] < best['total_eur']):
            best = plan
        return plan

    seeds = seed_tours(d, rng)
    pool = []
    random_audit = []
    for _ in range(population):
        kind, order = next(seeds)
        plan = register(d.decode(order))
        pool.append(plan)
        if audit and kind in ('randomized', 'random'):
            random_audit.append(dict(seed_kind=kind, after_decode=base.candidate_metrics(plan, d.horizon)))
    limit = min(20013, budget if budget is not None else 20013)
    if best is None and used < limit:
        # Rebuild the neutral seed from shared inputs, including the adapter's
        # nearest-metre tie breaking. Only the repaired plan is priced.
        from import_pso_dataset import neutral_groups
        metres = [list(map(round, row)) for row in inst['distance_matrix_m']]
        neutral = neutral_groups(inst, metres, buf, base.EPS)
        witness = dict(fleet=d.fleet, transports=base.schedule(neutral, inst, d.fleet))
        groups = base.rebalance_workday(witness, inst, buf, d.horizon)
        routes = [tuple(r) for g in groups for r in g]
        fallback = register(d.candidate(routes, [k for k, g in enumerate(groups) for r in g]))
        pool[-1] = fallback
    initial = best
    score = itemgetter('score')

    def diagnostic(g):
        feasible = [p for p in pool if p['horizon_excess_minutes'] == 0]
        return dict(generation=g, objective=best['total_eur'] if best else None, evaluations=used,
                    unique_decoded_plans=len(feasible), feasible_population=len(feasible), population_size=len(pool),
                    best_decoded=base.candidate_metrics(best, d.horizon) if best else None,
                    local_trials=0, combined_evaluations=used)

    pool = distinct_generation([], pool, population)
    history = [diagnostic(0)]
    for g in range(1, generations + 1):
        if used >= limit:
            break
        children = []
        for _ in range(min(population - 2, limit - used)):
            a = min(rng.choices(pool, k=3), key=score)
            order = a['genome'][:]
            if rng.random() < crossover_rate:
                b = min(rng.choices(pool, k=3), key=score)
                if rng.random() < .12:
                    order = base.ox(order, b['genome'], rng)
                else:
                    order = trip_cross(a, b, rng)
            if order == a['genome'] or rng.random() < .85:
                mutate(order, rng, d.neighbors)
            children.append(register(d.decode(order)))
        # Prefer children after the two elites, backfill duplicate slots from parents.
        pool = distinct_generation(pool, children, population)
        history.append(diagnostic(g))
    if best is None and not audit:
        raise base.InfeasiblePartition('No horizon-feasible giant-tour candidate within the budget')
    def public(p):
        return {k: v for k, v in p.items() if k not in ('signature', 'routes', 'score', 'validation')} if p else None

    return dict(instance=inst['name'], seed=seed, method='ga', objective='cost', population=population,
                heuristic_seed=True, local_search=True, crossover_rate=crossover_rate, generations=generations,
                evaluations=used, combined_evaluations=used, runtime_seconds=time.perf_counter() - start,
                best=public(best), baseline_decoded=public(initial), generated_witness=None,
                validation=best['validation'] if best else {'feasible': False},
                local_trials=0, cross_trip_counts={}, elimination_work={}, relocate_rejections={}, relocate_screened_route_pairs={},
                horizon_penalty_eur_per_minute=rate, history=history, stop_count_mode='soft', optimality_gap=None,
                warning='No certified optimum.', **({'initial_random_audit': random_audit} if audit else {}))


def distinct_generation(pool, children, capacity):
    seen = set()
    selected = []
    for p in chain(pool[:2], sorted(children, key=itemgetter('score')), pool[2:]):
        if p['signature'] not in seen:
            selected.append(p)
            seen.add(p['signature'])
            if len(selected) == capacity:
                break
    return sorted(selected, key=itemgetter('score'))
