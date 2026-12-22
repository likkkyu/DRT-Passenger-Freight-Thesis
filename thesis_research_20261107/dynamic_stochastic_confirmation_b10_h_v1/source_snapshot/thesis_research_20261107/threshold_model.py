"""Route construction and timing with a configurable minimum completed load."""

import random
import time

from chain_timing import Stop, Trip
from fleet_timing import departure_envelope, select_trips
from paired_fleet_study import RouteEngine, TIME_TOLERANCE_MINUTES
from search import SearchTimeout, insertion_options


class ThresholdEngine(RouteEngine):
    def __init__(self, sample, config, profile, minimum_orders, vehicles=None):
        super().__init__(sample, config, profile, vehicles)
        self.minimum_orders = minimum_orders

    def cost(self, routes, strict=True):
        if strict and any(0 < len(route) < 2 * self.minimum_orders for route in routes):
            return None
        return super().cost(routes, strict=False)


def trip_spec(engine, route, tolerance=TIME_TOLERANCE_MINUTES):
    """Compile times for a pickup/delivery sequence whose load was checked."""
    c, s, n = engine.c, engine.s, engine.n
    operation_start = c["OPERATION_START"]
    closing = 60 * (c["OPERATION_END"] - operation_start)
    service = 60 * c["SERVICE_TIME"]
    scale = 60 / c["VEHICLE_SPEED"]
    stops, rides, opened = [], [], {}
    previous = 0
    for i, node in enumerate(route):
        earliest, latest = ((t - operation_start) * 60 for t in s["time_windows"][node - 1])
        passenger = s["node_type"][node - 1] == 1
        deadline = None
        if node <= n:
            opened[node] = i
            if passenger or c["HARD_CARGO_PICKUP_TIMEWINDOW"]:
                deadline = latest + tolerance
        elif passenger:
            order = node - n
            direct = scale * engine.distance[order][node]
            limit = min(c["PASSENGER_MAX_RIDE_TIME_MINUTES"],
                        direct + c["PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES"])
            rides.append((opened[order], i, limit + tolerance))
        stops.append(Stop(scale * engine.distance[previous][node], earliest, deadline, service))
        previous = node
    return Trip(tuple(stops), scale * engine.distance[previous][0], (0., closing),
                60 * c["MAX_TRIP_TIME"] + tolerance, tuple(rides))


def exact_pool_selection(engine, pool, cap, turnaround, specs):
    if engine.cost(pool) is None:
        raise ValueError("Candidate pool failed minimum-order or physical audit")
    closing = (engine.c["OPERATION_END"] - engine.c["OPERATION_START"]) * 60 + TIME_TOLERANCE_MINUTES
    for route in pool:
        if route not in specs:
            specs[route] = trip_spec(engine, route)
    chains = select_trips(tuple(specs[r] for r in pool), tuple(len(r) // 2 for r in pool),
                         cap, turnaround, closing)
    ids = sorted(i for chain in chains for i, _ in chain)
    position = {i: j for j, i in enumerate(ids)}
    return [pool[i] for i in ids], [[(position[i], times) for i, times in chain] for chain in chains]


def put(routes, rid, route):
    if rid == len(routes):
        routes.append(route)
    else:
        routes[rid] = route


def enforce_minimum(engine, provisional, deadline):
    short = [x for r in provisional if len(r) < 2 * engine.minimum_orders for x in r if x <= engine.n]
    pool = [r for r in provisional if len(r) >= 2 * engine.minimum_orders]
    for order in sorted(short):
        for _, rid, route in insertion_options(engine, pool, order, deadline):
            if rid < len(pool):
                put(pool, rid, route)
                break
    return pool


def rebuild(engine, routes, seed, deadline):
    """Repair using node-level insertion, with incomplete trips only provisional."""
    rng = random.Random(seed)
    pool = list(routes)
    assigned = {x for r in pool for x in r if x <= engine.n}
    pending = sorted(set(range(1, engine.n + 1)).difference(assigned))
    if seed % 2:
        rng.shuffle(pending)
    else:
        pending.sort(key=lambda x: (engine.s["time_windows"][x - 1][1], x))
    for order in pending:
        options = insertion_options(engine, pool, order, deadline)
        if options:
            _, rid, route = options[0]
            put(pool, rid, route)
    return enforce_minimum(engine, pool, deadline)


def search_threshold(engine, provisional, cap, turnaround, seconds, seed, steps):
    def rank(plan):
        routes, chains = plan
        return sum(len(r) // 2 for r in routes), -len(chains), -len(routes)

    start = time.monotonic()
    specs = {}
    eligible = [r for r in provisional if len(r) >= 2 * engine.minimum_orders]
    plan = exact_pool_selection(engine, eligible, cap, turnaround, specs)
    if len(eligible) < len(provisional):
        pool = enforce_minimum(engine, provisional, float("inf"))
        repaired = exact_pool_selection(engine, pool, cap, turnaround, specs)
        if rank(repaired) > rank(plan):
            plan = repaired
    initialization_seconds = time.monotonic() - start

    start = time.monotonic()
    deadline = start + seconds
    rng = random.Random(seed)
    completed_steps = 0
    try:
        for step in range(steps):
            if time.monotonic() >= deadline or rank(plan)[0] == engine.n:
                break
            incumbent, _ = plan
            base = incumbent.copy()
            if base and step % 3 == 1:
                base.pop(rng.randrange(len(base)))
            elif step % 3 == 2:
                base = []
            pool = rebuild(engine, base, seed + step, deadline)
            candidate = exact_pool_selection(engine, pool, cap, turnaround, specs)
            if rank(candidate) > rank(plan):
                plan = candidate
            completed_steps += 1
    except SearchTimeout:
        pass
    return plan, dict(initialization_seconds=initialization_seconds, search_seconds=time.monotonic() - start,
                      steps=completed_steps)


def enumerate_small(engine, closing):
    """Visit every pickup-before-delivery sequence, pruning necessary constraints."""
    n, c, s = engine.n, engine.c, engine.s
    if n > 8:
        raise ValueError("Enumeration is only for designed instances of at most eight orders")
    scale = 60 / c["VEHICLE_SPEED"]
    service = 60 * c["SERVICE_TIME"]
    masks = (1 << n) - 1
    tol = TIME_TOLERANCE_MINUTES
    result = []
    explored = 0

    def visit(route, picked, delivered, ready, lp, lc):
        nonlocal explored
        explored += 1
        previous = route[-1] if route else 0
        if picked == delivered and delivered:
            spec = trip_spec(engine, route)
            if departure_envelope(spec, closing) is not None:
                result.append((route, spec, tuple(i + 1 for i in range(n) if delivered & (1 << i))))
        choices = [i + 1 for i in range(n) if (masks ^ picked) & (1 << i)]
        choices.extend(n + i + 1 for i in range(n) if (picked ^ delivered) & (1 << i))
        for node in choices:
            j = node - 1
            next_lp, next_lc = lp + s["demand_passenger"][j], lc + s["demand_cargo"][j]
            if not (-1e-4 <= next_lp <= 1.0001 and -1e-4 <= next_lc <= 1.0001):
                continue
            start = max(ready + scale * engine.distance[previous][node],
                        60 * (s["time_windows"][j][0] - c["OPERATION_START"]))
            latest = 60 * (s["time_windows"][j][1] - c["OPERATION_START"])
            if node <= n and (s["node_type"][j] == 1 or c["HARD_CARGO_PICKUP_TIMEWINDOW"]) and start > latest + tol:
                continue
            if start + service > closing:
                continue
            bit = 1 << (j % n)
            next_picked = picked | bit if node <= n else picked
            next_delivered = delivered if node <= n else delivered | bit
            if (next_picked ^ next_delivered).bit_count() <= 6:
                visit((*route, node), next_picked, next_delivered, start + service, next_lp, next_lc)

    visit((), 0, 0, 0., 0., 0.)
    return result, explored
