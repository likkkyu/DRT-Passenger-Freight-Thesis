"""Brute-force regression for the N<=8 perfect-information selector."""

import json
import random

from chain_timing import Stop, Trip
from dynamic_perfect_information import TripCandidate, select_exact
from fleet_timing import departure_envelope, minimum_fleet


def make_candidate(index, orders, rng, closing):
    earliest = rng.randrange(0, 16)
    latest = rng.randrange(earliest, 21)
    travel = rng.randrange(0, 4)
    service = rng.randrange(1, 4)
    back = rng.randrange(0, 4)
    trip = Trip(
        (Stop(travel, earliest, latest, service),), back,
        (0, 20), 30)
    envelope = departure_envelope(trip, closing)
    if envelope is None:
        return None
    returned = max(envelope.earliest + envelope.return_offset,
                   envelope.return_floor)
    mask = sum(1 << (order - 1) for order in orders)
    return TripCandidate(
        (index + 1,), trip, tuple(sorted(orders)), mask,
        returned, envelope.latest)


def brute(candidates, cap, turnaround, closing):
    best = (0, 0, 0)
    for i, left in enumerate(candidates):
        chains = minimum_fleet((left.trip,), turnaround, closing)
        if chains is not None and len(chains) <= cap:
            best = max(best, (len(left.orders), -len(chains), -1))
        for right in candidates[i + 1:]:
            if left.mask & right.mask:
                continue
            chains = minimum_fleet(
                (left.trip, right.trip), turnaround, closing)
            if chains is None or len(chains) > cap:
                continue
            best = max(best, (
                (left.mask | right.mask).bit_count(), -len(chains), -2))
    return best


def main():
    rng = random.Random(20261110)
    comparisons = 0
    closing = 30
    for case in range(80):
        candidates = []
        for index in range(24):
            size = rng.randrange(4, 9)
            orders = rng.sample(range(1, 9), size)
            candidate = make_candidate(index, orders, rng, closing)
            if candidate is not None:
                candidates.append(candidate)
        for cap in (1, 2):
            expected = brute(candidates, cap, 2, closing)
            actual = select_exact(candidates, 8, cap, 2, closing)
            observed = (actual["completed"], -actual["vehicles"],
                        -actual["trips"])
            if observed != expected:
                raise AssertionError((case, cap, expected, observed))
            comparisons += 1
    result = dict(
        status="passed", random_seed=20261110, pools=80,
        cap_settings=[1, 2], comparisons=comparisons,
        exact_score_matches_route_pair_bruteforce=True)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
