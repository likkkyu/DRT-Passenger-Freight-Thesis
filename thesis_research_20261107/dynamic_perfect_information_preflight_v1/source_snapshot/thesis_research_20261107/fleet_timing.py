"""Exact small fixed-route fleet sizing with deterministic earliest service."""

from dataclasses import dataclass, replace
from math import inf

from chain_timing import Trip, audit_chain


@dataclass(frozen=True)
class DepartureEnvelope:
    earliest: float
    latest: float
    return_offset: float
    return_floor: float


def departure_envelope(trip: Trip, closing: float, tol: float = 1e-8):
    """Service at stop j is max(departure + offset[j], floor[j]).

    Under deterministic travel and earliest service, pickup deadlines and
    closing give upper departure bounds. Trip duration and ride limits
    give lower bounds because an earlier departure can add waiting.
    """
    if not trip.stops:
        raise ValueError("Expected a nonempty route")
    lo, hi = trip.departure_window
    offset, floor = 0.0, -inf
    previous_service = 0.0
    offsets, floors = [], []
    for stop in trip.stops:
        advance = previous_service + stop.travel
        offset += advance
        floor = max(floor + advance, stop.earliest)
        offsets.append(offset)
        floors.append(floor)
        if stop.latest is not None:
            if floor > stop.latest + tol:
                return None
            hi = min(hi, stop.latest - offset)
        previous_service = stop.service
    offset += previous_service + trip.back
    floor += previous_service + trip.back
    if offset > trip.max_duration + tol or floor > closing + tol:
        return None
    hi = min(hi, closing - offset)
    lo = max(lo, floor - trip.max_duration)
    for pickup, delivery, limit in trip.rides:
        if not 0 <= pickup < delivery < len(trip.stops):
            raise ValueError("Invalid pickup/delivery indices")
        gap = limit + trip.stops[pickup].service
        if offsets[delivery] - offsets[pickup] > gap + tol:
            return None
        if floors[delivery] - floors[pickup] > gap + tol:
            lo = max(lo, floors[delivery] - offsets[pickup] - gap)
    if lo > hi + tol:
        return None
    return DepartureEnvelope(lo, max(hi, lo), offset, floor)


def replay_at(trip: Trip, departure: float):
    starts = []
    ready = departure
    for stop in trip.stops:
        start = max(stop.earliest, ready + stop.travel)
        starts.append(start)
        ready = start + stop.service
    return departure, tuple(starts), ready + trip.back


def minimum_fleet(trips: tuple[Trip, ...], turnaround: float, closing: float,
                  fixed_departures: tuple[float, ...] | None = None):
    """Find a minimum number of identical vehicles for all supplied trips."""
    return _allocate(trips, turnaround, closing, fixed_departures)


def select_trips(trips: tuple[Trip, ...], weights: tuple[int, ...], vehicle_limit: int,
                 turnaround: float, closing: float,
                 fixed_departures: tuple[float, ...] | None = None):
    """Maximize served requests among disjoint candidate trips under a fleet cap.

    Weights are counts of completed orders. The caller must check that
    orders are disjoint across trips. Ties prefer fewer vehicles and trips.
    """
    if len(trips) != len(weights) or any(w <= 0 for w in weights) or vehicle_limit < 0:
        raise ValueError("Expected one positive weight per trip and a nonnegative fleet cap")
    return _allocate(trips, turnaround, closing, fixed_departures, (weights, vehicle_limit))


def _allocate(trips, turnaround, closing, fixed_departures, selection=None):
    """Compute exact minimum fleets for all schedulable subsets.

    One-vehicle subset DP keeps the earliest return for each subset.
    The earliest possible next departure is sufficient by FIFO. A second
    subset DP partitions the trips into the fewest feasible chains.
    Complexity is exponential in the number of trips, not in request count.
    """
    n = len(trips)
    if n > 15 or turnaround < 0:
        raise ValueError("At most 15 trips and nonnegative turnaround required")
    if fixed_departures is not None:
        if len(fixed_departures) != n:
            raise ValueError("One fixed departure per trip required")
        if any(not t.departure_window[0] <= d <= t.departure_window[1] for t, d in zip(trips, fixed_departures)):
            raise ValueError("Fixed departure outside its window")
        trips = tuple(replace(t, departure_window=(d, d)) for t, d in zip(trips, fixed_departures))
    envelopes = [departure_envelope(trip, closing) for trip in trips]
    if selection is None and any(env is None for env in envelopes):
        return None
    size = 1 << n
    finish = [inf] * size
    last = [None] * size
    finish[0] = -inf
    for mask in range(size):
        if finish[mask] == inf:
            continue
        for i, env in enumerate(envelopes):
            bit = 1 << i
            if env is None or mask & bit:
                continue
            departure = max(env.earliest, finish[mask] + turnaround)
            if departure > env.latest + 1e-8:
                continue
            returned = max(departure + env.return_offset, env.return_floor)
            if returned < finish[mask | bit]:
                finish[mask | bit] = returned
                last[mask | bit] = (i, departure)

    fleet = [n + 1] * size
    selected = [0] * size
    fleet[0] = 0
    for mask in range(1, size):
        anchor = mask & -mask
        sub = mask
        while sub:
            if sub & anchor and finish[sub] < inf and fleet[mask ^ sub] + 1 < fleet[mask]:
                fleet[mask] = fleet[mask ^ sub] + 1
                selected[mask] = sub
            sub = (sub - 1) & mask
    chains = []
    if selection is None:
        mask = size - 1
    else:
        weights, vehicle_limit = selection
        weight = [0] * size
        for sub in range(1, size):
            bit = sub & -sub
            weight[sub] = weight[sub ^ bit] + weights[bit.bit_length() - 1]
        mask = max((sub for sub in range(size) if fleet[sub] <= min(n, vehicle_limit)),
                   key=lambda sub: (weight[sub], -fleet[sub], -sub.bit_count()))
    target = mask
    while mask:
        sub = selected[mask]
        if not sub:
            raise RuntimeError("Singleton feasibility should guarantee a partition")
        mask ^= sub
        chain = []
        while sub:
            i, departure = last[sub]
            chain.append((i, replay_at(trips[i], departure)))
            sub ^= 1 << i
        chain.reverse()
        audit_chain([trips[i] for i, _ in chain], [times for _, times in chain], turnaround, closing)
        chains.append(chain)
    if sorted(i for chain in chains for i, _ in chain) != [i for i in range(n) if target & (1 << i)]:
        raise RuntimeError("Missing or duplicate trip")
    return chains
