"""Independent permutation check for fixed-four ceiling enumeration."""

from itertools import permutations
import json

from dynamic_perfect_information import enumerate_fixed_four
from fleet_timing import departure_envelope
from paired_fleet_study import C, PROFILE, scenarios
from threshold_model import ThresholdEngine, trip_spec


def load_feasible(engine, route, orders, closing):
    n = engine.n
    positions = {node: index for index, node in enumerate(route)}
    if any(positions[order] > positions[order + n] for order in orders):
        return False
    passenger = cargo = 0.0
    for node in route:
        passenger += engine.s["demand_passenger"][node - 1]
        cargo += engine.s["demand_cargo"][node - 1]
        if not (-1e-4 <= passenger <= 1.0001
                and -1e-4 <= cargo <= 1.0001):
            return False
    return departure_envelope(trip_spec(engine, route), closing) is not None


def main():
    sample = scenarios.make(n=8, samples=1, seed=73110821)["data"][0]
    engine = ThresholdEngine(sample, C, PROFILE, 4, vehicles=2)
    closing = (C["OPERATION_END"] - C["OPERATION_START"]) * 60 + 60e-4
    orders = (1, 2, 3, 4)
    observed, explored = enumerate_fixed_four(engine, orders, closing)
    observed_routes = {candidate.route for candidate in observed}
    nodes = (*orders, *(engine.n + order for order in orders))
    precedence_valid = 0
    expected_routes = set()
    for route in permutations(nodes):
        positions = {node: index for index, node in enumerate(route)}
        if any(positions[order] > positions[order + engine.n]
               for order in orders):
            continue
        precedence_valid += 1
        if load_feasible(engine, route, orders, closing):
            expected_routes.add(route)
    if precedence_valid != 2520 or observed_routes != expected_routes:
        raise AssertionError((
            precedence_valid, len(observed_routes), len(expected_routes),
            len(observed_routes - expected_routes),
            len(expected_routes - observed_routes)))
    result = dict(
        status="passed", subset=list(orders),
        precedence_valid_permutations=precedence_valid,
        feasible_routes=len(observed_routes), explored_states=explored,
        recursive_enumerator_matches_independent_permutations=True)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
