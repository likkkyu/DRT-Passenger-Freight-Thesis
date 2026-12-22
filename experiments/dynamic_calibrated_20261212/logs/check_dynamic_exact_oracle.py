"""Hand and cross-operator checks for the tiny two-vehicle exact oracle."""

import json
from pathlib import Path

from check_dynamic_suffix_cases import tiny_engine
from dynamic_exact_oracle import exact_two_vehicle_options
from dynamic_suffix import (OnboardOrder, SuffixPlan, VehicleState,
                            cross_vehicle_reassign_options)


HERE = Path(__file__).resolve().parent


def main():
    engine = tiny_engine(order_count=9)
    # Each vehicle has already completed three orders.  Orders 4 and 8 are
    # accepted but unpicked; order 9 is the newly released request.
    state_a = VehicleState(
        vehicle_id=0, node=0, ready_time=0., trip_departure=0.,
        completed=(1, 2, 3), required=(1, 2, 3, 4))
    state_b = VehicleState(
        vehicle_id=1, node=0, ready_time=0., trip_departure=0.,
        completed=(5, 6, 7), required=(5, 6, 7, 8))
    plan_a = SuffixPlan(None, None, (4, 13))
    plan_b = SuffixPlan(None, None, (8, 17))
    exact = exact_two_vehicle_options(
        engine, state_a, plan_a, state_b, plan_b, 9,
        minimum_orders=4, max_total_nodes=6)
    assert exact
    assert all(option.new_vehicle_id in {0, 1} for option in exact)
    assert all(len(option.vehicle_a_certificate.completed) >= 4
               and len(option.vehicle_b_certificate.completed) >= 4
               for option in exact)

    # The bounded D3 operator is a feasible subset of the exact assignment and
    # sequencing space in this tiny state.
    bounded = cross_vehicle_reassign_options(
        engine, state_a, plan_a, state_b, plan_b, 9,
        minimum_orders=4, stage_limit=2)
    exact_keys = {(option.new_vehicle_id,
                   option.vehicle_a_suffix, option.vehicle_b_suffix)
                  for option in exact}
    assert bounded
    assert all((option.new_vehicle_id,
                option.source_suffix, option.target_suffix) in exact_keys
               for option in bounded)

    # An onboard order remains tied to its vehicle in every exact option.
    onboard_a = VehicleState(
        vehicle_id=0, node=4, ready_time=8., trip_departure=0.,
        cargo_load=0.2, onboard=(OnboardOrder(4, 8.),),
        completed=(1, 2, 3), required=(1, 2, 3, 4))
    onboard_plan_a = SuffixPlan(None, None, (13,))
    exact_onboard = exact_two_vehicle_options(
        engine, onboard_a, onboard_plan_a, state_b, plan_b, 9,
        minimum_orders=4, max_total_nodes=6)
    assert exact_onboard
    assert all(13 in option.vehicle_a_suffix
               and 13 not in option.vehicle_b_suffix
               for option in exact_onboard)

    report = dict(
        status="passed", cases=3,
        exact_options=len(exact), bounded_options=len(bounded),
        best_exact=dict(
            new_vehicle=exact[0].new_vehicle_id,
            vehicle_a_orders=exact[0].vehicle_a_orders,
            vehicle_b_orders=exact[0].vehicle_b_orders,
            vehicle_a_suffix=exact[0].vehicle_a_suffix,
            vehicle_b_suffix=exact[0].vehicle_b_suffix),
        bounded_subset_of_exact=True,
        onboard_original_vehicle=True,
        max_total_nodes=6)
    path = HERE / "dynamic_exact_oracle_cases_v1.json"
    (Path('/Users/researcher/Downloads/project-vrp-v6-4-main/experiments/dynamic_calibrated_20261212/logs')/Path(path).name).write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
