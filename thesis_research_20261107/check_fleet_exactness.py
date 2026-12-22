"""Independent integer-time brute-force oracle for the small fleet solver."""

from dataclasses import replace
from itertools import product
import json
from random import Random

from chain_timing import Stop, Trip
from fleet_timing import minimum_fleet, select_trips


def brute_force(trips, turnaround, closing):
    # Integer inputs make all earliest-return recurrences integral. Thus
    # enumerating every integer departure includes an optimal timetable.
    choices = []
    for trip in trips:
        valid = []
        first, last = trip.departure_window
        for departure in range(first, last + 1):
            clock = departure
            starts = []
            for stop in trip.stops:
                start = max(clock + stop.travel, stop.earliest)
                if stop.latest is not None and start > stop.latest:
                    break
                starts.append(start)
                clock = start + stop.service
            else:
                returned = clock + trip.back
                if returned > min(closing, departure + trip.max_duration):
                    continue
                if any(starts[j] - starts[i] - trip.stops[i].service > bound
                       for i, j, bound in trip.rides):
                    continue
                valid.append((departure, returned))
        choices.append(valid)
    best = None
    for timetable in product(*choices):
        events = [(d, 1) for d, r in timetable] + [(r + turnaround, -1) for d, r in timetable]
        active = peak = 0
        for _, change in sorted(events):
            active += change
            peak = max(peak, active)
        best = peak if best is None else min(best, peak)
    return best


def main():
    rng = Random(20261107)
    valid_cases = 0
    selection_checks = 0
    for case in range(40):
        trips = []
        for _ in range(4):
            opens = rng.randrange(0, 9)
            pickup = Stop(1, opens, opens + rng.randrange(2, 7), 1)
            delivery = Stop(rng.randrange(1, 4), opens + rng.randrange(1, 8), None, 1)
            duration = rng.randrange(4, 11) if case % 2 else 12
            ride = rng.randrange(1, 7) if case % 2 else 7
            trips.append(Trip((pickup, delivery), 1, (0, 12), duration, ((0, 1, ride),)))
        turnaround = case % 3
        expected = brute_force(trips, turnaround, 20)
        result = minimum_fleet(tuple(trips), turnaround, 20)
        assert (None if result is None else len(result)) == expected, case
        valid_cases += expected is not None
        weights = (4, 7, 5, 6)
        for departures in (None, (2, 4, 6, 8)):
            if departures is None:
                oracle_trips = trips
            else:
                oracle_trips = [replace(t, departure_window=(d, d)) for t, d in zip(trips, departures)]
            subsets = [(0, 0, 0)]
            for mask in range(1, 1 << len(trips)):
                indices = [i for i in range(len(trips)) if mask & (1 << i)]
                fleet = brute_force([oracle_trips[i] for i in indices], turnaround, 20)
                if fleet is not None:
                    subsets.append((sum(weights[i] for i in indices), -fleet, -len(indices)))
            for cap in range(4):
                expected = max(score for score in subsets if -score[1] <= cap)
                chains = select_trips(tuple(trips), weights, cap, turnaround, 20, departures)
                ids = [i for chain in chains for i, _ in chain]
                assert (sum(weights[i] for i in ids), -len(chains), -len(ids)) == expected, (case, departures, cap)
                selection_checks += 1
    assert 0 < valid_cases < 40
    print(json.dumps(dict(cases=40, feasible=valid_cases, infeasible=40 - valid_cases,
                          selection_checks=selection_checks, seed=20261107, all_match=True), indent=2))


if __name__ == "__main__":
    main()
