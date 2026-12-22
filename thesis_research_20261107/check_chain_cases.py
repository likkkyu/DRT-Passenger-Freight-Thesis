"""Hand-derived cases for route sequence timing and single-vehicle turnaround."""

import json
from dataclasses import replace

from chain_timing import Stop, Trip, schedule_chain


def four_pair_trip(departure_window, first_pickup_latest=None):
    stops = tuple(
        Stop(travel=1, earliest=0, latest=first_pickup_latest if i == 0 else None, service=1)
        for i in range(8)
    )
    return Trip(stops, back=4, departure_window=departure_window,
                max_duration=20, rides=tuple((i, i + 1, 1) for i in range(0, 8, 2)))


def main():
    first = four_pair_trip((0, 0))
    next_trip = four_pair_trip((20, 30))
    feasible = schedule_chain((first, next_trip), turnaround=5, closing=100)
    assert feasible is not None and feasible[0][2] == 20 and feasible[1][0] == 25

    overlap = replace(next_trip, departure_window=(20, 24))
    assert schedule_chain((overlap,), 5, 100) is not None
    assert schedule_chain((first, overlap), 5, 100) is None

    hard_pickup = four_pair_trip((20, 30), first_pickup_latest=25)
    assert schedule_chain((hard_pickup,), 5, 100) is not None
    assert schedule_chain((first, hard_pickup), 5, 100) is None

    # Adjacent pairs can each work with different times for the middle trip.
    # They cannot share a single middle-trip time when assembled into a chain.
    final = four_pair_trip((45, 45))
    assert schedule_chain((next_trip, final), 5, 100) is not None
    assert schedule_chain((first, next_trip, final), 5, 100) is None

    print(json.dumps({
        "turnaround_minutes": 5,
        "feasible_chain_depart_return": [[d, r] for d, _, r in feasible],
        "overlap_without_enough_turnaround": "infeasible",
        "late_pickup_after_delaying_departure": "infeasible",
        "pairwise_feasible_but_full_chain_infeasible": True,
    }, indent=2))


if __name__ == "__main__":
    main()
