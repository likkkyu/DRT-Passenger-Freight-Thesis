"""Exact N<=8 perfect-information completion oracle for finite fleets.

All feasible single-trip pickup/delivery sequences are enumerated.  With a
hard minimum of four completed orders and at most eight orders in total, an
optimal solution contains at most two trips, so trip selection and vehicle
chaining can then be solved exhaustively by order subset.
"""
from dynamic_travel import minutes as travel_minutes

from dataclasses import dataclass
from itertools import combinations

from fleet_timing import departure_envelope, minimum_fleet
from threshold_model import (ThresholdEngine, enumerate_small, trip_spec)


@dataclass(frozen=True)
class TripCandidate:
    route: tuple[int, ...]
    trip: object
    orders: tuple[int, ...]
    mask: int
    earliest_return: float
    latest_departure: float


def release_adjusted_sample(sample, releases, config):
    """Make pickup earliest times enforce request release explicitly."""
    adjusted = {
        key: value.clone() if hasattr(value, "clone") else value
        for key, value in sample.items()}
    n = int(adjusted["n_orders"])
    if set(releases) != set(range(1, n + 1)):
        raise ValueError("expected one release time per order")
    windows = adjusted["time_windows"].clone()
    for order, release in releases.items():
        earliest = config["OPERATION_START"] + float(release) / 60.0
        windows[order - 1, 0] = max(float(windows[order - 1, 0]), earliest)
        if windows[order - 1, 0] > windows[order - 1, 1] + 1e-9:
            raise ValueError("release occurs after the hard pickup deadline")
    adjusted["time_windows"] = windows
    return adjusted


def enumerate_trip_candidates(sample, releases, config, profile,
                              minimum_orders=4):
    adjusted = release_adjusted_sample(sample, releases, config)
    engine = ThresholdEngine(
        adjusted, config, profile, minimum_orders, vehicles=2)
    closing = ((config["OPERATION_END"] - config["OPERATION_START"]) * 60
               + 60e-4)
    raw, explored = enumerate_small(engine, closing)
    candidates = []
    for route, trip, orders in raw:
        if len(orders) < minimum_orders:
            continue
        envelope = departure_envelope(trip, closing)
        if envelope is None:
            raise AssertionError("enumerate_small returned an infeasible trip")
        mask = sum(1 << (order - 1) for order in orders)
        earliest_return = max(
            envelope.earliest + envelope.return_offset,
            envelope.return_floor)
        candidates.append(TripCandidate(
            tuple(route), trip, tuple(orders), mask,
            earliest_return, envelope.latest))
    return adjusted, engine, candidates, explored, closing


def _compressed(candidates):
    groups = {}
    for candidate in candidates:
        group = groups.setdefault(candidate.mask, dict(
            any=candidate, earliest=candidate, latest=candidate,
            routes=0))
        group["routes"] += 1
        if candidate.earliest_return < group["earliest"].earliest_return:
            group["earliest"] = candidate
        if candidate.latest_departure > group["latest"].latest_departure:
            group["latest"] = candidate
    return groups


def _chain_witness(left, right, turnaround):
    if left["earliest"].earliest_return + turnaround <= \
            right["latest"].latest_departure + 1e-8:
        return left["earliest"], right["latest"]
    if right["earliest"].earliest_return + turnaround <= \
            left["latest"].latest_departure + 1e-8:
        return right["earliest"], left["latest"]
    return None


def select_exact(candidates, n_orders, cap, turnaround, closing):
    """Select an exact completion-maximizing plan from all feasible trips."""
    if not 1 <= n_orders <= 8 or cap not in {1, 2}:
        raise ValueError("oracle supports N<=8 and one or two vehicles")
    groups = _compressed(candidates)
    best_score = (0, 0, 0)
    best_routes = ()
    for group in groups.values():
        candidate = group["any"]
        score = (candidate.mask.bit_count(), -1, -1)
        if score > best_score:
            best_score, best_routes = score, (candidate,)
    for left_mask, right_mask in combinations(sorted(groups), 2):
        if left_mask & right_mask:
            continue
        left, right = groups[left_mask], groups[right_mask]
        chain = _chain_witness(left, right, turnaround)
        if chain is not None:
            routes, vehicles = chain, 1
        elif cap >= 2:
            routes = (left["any"], right["any"])
            vehicles = 2
        else:
            continue
        score = ((left_mask | right_mask).bit_count(), -vehicles, -2)
        if score > best_score:
            best_score, best_routes = score, routes
    if not best_routes:
        return dict(
            status="optimal", completed=0, vehicles=0, trips=0,
            orders=[], routes=[], chains=[], subsets=len(groups))
    trips = tuple(candidate.trip for candidate in best_routes)
    chains = minimum_fleet(trips, turnaround, closing)
    if chains is None or len(chains) > cap:
        raise AssertionError("compressed selector produced an infeasible plan")
    positions = {id(candidate.trip): index
                 for index, candidate in enumerate(best_routes)}
    # minimum_fleet preserves the supplied trip objects but reports indices.
    del positions
    orders = sorted(order for candidate in best_routes
                    for order in candidate.orders)
    if len(orders) != len(set(orders)) or len(orders) != best_score[0]:
        raise AssertionError("duplicate or missing selected order")
    return dict(
        status="optimal", completed=len(orders), vehicles=len(chains),
        trips=len(best_routes), orders=orders,
        routes=[list(candidate.route) for candidate in best_routes],
        chains=chains, subsets=len(groups),
        feasible_trip_routes=len(candidates),
        score=list(best_score))


def solve_small_perfect_information(sample, releases, config, profile, cap,
                                    turnaround=5.0, minimum_orders=4):
    adjusted, engine, candidates, explored, closing = enumerate_trip_candidates(
        sample, releases, config, profile, minimum_orders)
    result = select_exact(
        candidates, engine.n, cap, turnaround, closing)
    result.update(explored_search_nodes=explored, adjusted_sample=adjusted,
                  engine=engine, closing=closing)
    return result


def enumerate_fixed_four(engine, orders, closing):
    """Enumerate every precedence-valid route for one fixed four-order set."""
    orders = tuple(sorted(orders))
    if len(orders) != 4 or len(set(orders)) != 4:
        raise ValueError("expected four distinct orders")
    n, c, s = engine.n, engine.c, engine.s
    if any(not 1 <= order <= n for order in orders):
        raise ValueError("order outside instance")
    service = 60 * c["SERVICE_TIME"]
    tolerance = 60e-4
    target = sum(1 << (order - 1) for order in orders)
    candidates = []
    explored = 0

    def visit(route, picked, delivered, ready, passenger_load, cargo_load):
        nonlocal explored
        explored += 1
        if delivered == target:
            spec = trip_spec(engine, route)
            envelope = departure_envelope(spec, closing)
            if envelope is not None:
                returned = max(
                    envelope.earliest + envelope.return_offset,
                    envelope.return_floor)
                candidates.append(TripCandidate(
                    tuple(route), spec, orders, target, returned,
                    envelope.latest))
            return
        previous = route[-1] if route else 0
        choices = [order for order in orders
                   if not picked & (1 << (order - 1))]
        choices.extend(n + order for order in orders
                       if (picked & (1 << (order - 1)))
                       and not delivered & (1 << (order - 1)))
        for node in choices:
            index = node - 1
            next_passenger = passenger_load + s["demand_passenger"][index]
            next_cargo = cargo_load + s["demand_cargo"][index]
            if not (-1e-4 <= next_passenger <= 1.0001
                    and -1e-4 <= next_cargo <= 1.0001):
                continue
            start = max(
                ready + travel_minutes(engine, previous, node),
                60 * (s["time_windows"][index][0]
                      - c["OPERATION_START"]))
            latest = 60 * (s["time_windows"][index][1]
                           - c["OPERATION_START"])
            passenger = s["node_type"][index] == 1
            if (node <= n and (passenger or c["HARD_CARGO_PICKUP_TIMEWINDOW"])
                    and start > latest + tolerance):
                continue
            if start + service > closing:
                continue
            bit = 1 << ((node - 1) % n)
            next_picked = picked | bit if node <= n else picked
            next_delivered = delivered if node <= n else delivered | bit
            visit((*route, node), next_picked, next_delivered,
                  start + service, next_passenger, next_cargo)

    visit((), 0, 0, 0.0, 0.0, 0.0)
    return candidates, explored


def certify_full_coverage_four_plus_four(sample, releases, config, profile,
                                         cap, turnaround=5.0):
    """Certify the absolute N=8 completion ceiling via two four-order trips."""
    adjusted = release_adjusted_sample(sample, releases, config)
    engine = ThresholdEngine(adjusted, config, profile, 4, vehicles=2)
    if engine.n != 8 or cap not in {1, 2}:
        raise ValueError("ceiling certificate requires N=8 and F in {1,2}")
    closing = ((config["OPERATION_END"] - config["OPERATION_START"]) * 60
               + 60e-4)
    groups = {}
    explored = feasible_routes = 0
    for orders in combinations(range(1, 9), 4):
        candidates, nodes = enumerate_fixed_four(engine, orders, closing)
        explored += nodes
        feasible_routes += len(candidates)
        if candidates:
            groups[candidates[0].mask] = _compressed(candidates)[
                candidates[0].mask]
    full_mask = (1 << 8) - 1
    witness = None
    for left_mask in sorted(groups):
        right_mask = full_mask ^ left_mask
        if right_mask not in groups or left_mask >= right_mask:
            continue
        left, right = groups[left_mask], groups[right_mask]
        chain = _chain_witness(left, right, turnaround)
        if chain is not None:
            witness = chain
            break
        if cap == 2:
            witness = left["any"], right["any"]
            break
    if witness is None:
        return dict(
            status="unresolved", completed=None, routes=[], chains=[],
            explored_search_nodes=explored,
            feasible_trip_routes=feasible_routes,
            feasible_four_order_subsets=len(groups),
            adjusted_sample=adjusted, engine=engine, closing=closing)
    chains = minimum_fleet(
        tuple(candidate.trip for candidate in witness),
        turnaround, closing)
    if chains is None or len(chains) > cap:
        raise AssertionError("ceiling witness cannot be scheduled")
    orders = sorted(order for candidate in witness
                    for order in candidate.orders)
    if orders != list(range(1, 9)):
        raise AssertionError("ceiling witness does not cover all orders")
    return dict(
        status="optimal_ceiling_certified", completed=8,
        vehicles=len(chains), trips=2, orders=orders,
        routes=[list(candidate.route) for candidate in witness],
        chains=chains, explored_search_nodes=explored,
        feasible_trip_routes=feasible_routes,
        feasible_four_order_subsets=len(groups),
        adjusted_sample=adjusted, engine=engine, closing=closing)
