"""Hand-checkable cases for the en-route flexible-suffix semantics."""

import json
import math
from pathlib import Path
from types import SimpleNamespace

from dynamic_suffix import (InfeasibleSuffix, OnboardOrder, SuffixPlan,
                            VehicleState, depot_available_time,
                            cross_vehicle_reassign_options,
                            insertion_options, replay_suffix,
                            relocate_one_pair_options,
                            resequence_options_small)


HERE = Path(__file__).resolve().parent


def tiny_engine(order_count=5):
    # At 60 km/h, one coordinate kilometre is one travel minute.
    pickup = [(float(2 * i + 1), 0.) for i in range(order_count)]
    delivery = [(float(2 * i + 2), 0.) for i in range(order_count)]
    locations = pickup + delivery
    all_windows = [[0., 6.] for _ in locations]
    passenger = [0 for _ in locations]
    cargo = [0.2] * order_count + [-0.2] * order_count
    sample = dict(loc=locations, depot=(0., 0.), time_windows=all_windows,
                  node_type=[0] * (2 * order_count), demand_passenger=passenger,
                  demand_cargo=cargo)
    config = dict(OPERATION_START=0., OPERATION_END=6., SERVICE_TIME=0.,
                  VEHICLE_SPEED=60., HARD_CARGO_PICKUP_TIMEWINDOW=True,
                  PASSENGER_MAX_RIDE_TIME_MINUTES=30.,
                  PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES=20.,
                  MAX_TRIP_TIME=6.)
    xy = [sample["depot"], *locations]
    distance = [[math.dist(a, b) for b in xy] for a in xy]
    return SimpleNamespace(n=order_count, s=sample, c=config, distance=distance)


def must_fail(call, label):
    try:
        call()
    except InfeasibleSuffix:
        return label
    raise AssertionError(f"Expected infeasibility: {label}")


def main():
    engine = tiny_engine()
    base_state = VehicleState(vehicle_id=0, node=0, ready_time=0., trip_departure=0.,
                              required=(1, 2, 3, 4))
    base_plan = SuffixPlan(next_node=1, next_arrival=1.,
                           flexible=(6, 2, 7, 3, 8, 4, 9))
    base = replay_suffix(engine, base_state, base_plan)
    assert base.nodes[0] == 1 and base.completed == (1, 2, 3, 4)

    choices = insertion_options(engine, base_state, base_plan, 5)
    assert choices and all(certificate.nodes[0] == 1 for *_, certificate in choices)
    best = choices[0][3]
    assert best.nodes[0] == 1 and best.completed == (1, 2, 3, 4, 5)

    onboard_state = VehicleState(
        vehicle_id=7, node=1, ready_time=1., trip_departure=0., cargo_load=0.2,
        onboard=(OnboardOrder(1, 1.),), required=(1, 2, 3, 4))
    onboard_plan = SuffixPlan(next_node=6, next_arrival=2.,
                              flexible=(2, 7, 3, 8, 4, 9))
    onboard = replay_suffix(engine, onboard_state, onboard_plan)
    assert onboard.vehicle_id == 7 and onboard.completed == (1, 2, 3, 4)

    wrong_vehicle = VehicleState(vehicle_id=8, node=1, ready_time=1., trip_departure=0.,
                                 required=(1, 2, 3, 4))
    original_vehicle = must_fail(
        lambda: replay_suffix(engine, wrong_vehicle, onboard_plan),
        "picked order cannot be delivered by a vehicle without that onboard ledger")

    only_three = SuffixPlan(next_node=1, next_arrival=1., flexible=(6, 2, 7, 3, 8))
    hard_four = must_fail(
        lambda: replay_suffix(engine,
                              VehicleState(0, 0, 0., 0., required=(1, 2, 3)),
                              only_three),
        "three completed orders do not satisfy the trip minimum")
    locked_arc = must_fail(
        lambda: replay_suffix(engine, VehicleState(0, 0, 2., 0.), base_plan),
        "the locked next-stop arrival cannot move backward in time")
    ready = depot_available_time(base.returned, 5.)
    assert abs(ready - base.returned - 5.) < 1e-9

    # Exact D2 witness: orders 4 and 5 are already completed.  Orders 1 and 2 have a
    # feasible old suffix, but order 3 cannot be pair-inserted without changing
    # their relative node order.  Full suffix resequencing finds a certificate.
    reorder_engine = tiny_engine(order_count=5)
    reorder_engine.s["loc"] = [
        (10., 9.), (13., 6.), (13., 14.), (0., 0.), (0., 0.),
        (2., 13.), (1., 10.), (15., 2.), (0., 0.), (0., 0.)]
    reorder_engine.s["time_windows"] = [
        [13 / 60, 25 / 60], [25 / 60, 39 / 60], [14 / 60, 23 / 60], [0., 2.], [0., 2.],
        [0., 2.], [0., 2.], [0., 2.], [0., 2.], [0., 2.]]
    xy = [reorder_engine.s["depot"], *reorder_engine.s["loc"]]
    reorder_engine.distance = [[math.dist(a, b) for b in xy] for a in xy]
    reorder_state = VehicleState(
        vehicle_id=0, node=10, ready_time=0., trip_departure=0.,
        completed=(4, 5), required=(1, 2, 4, 5))
    old_suffix = SuffixPlan(None, None, (1, 6, 2, 7))
    replay_suffix(reorder_engine, reorder_state, old_suffix, minimum_orders=4)
    assert not insertion_options(
        reorder_engine, reorder_state, old_suffix, 3, minimum_orders=4)
    reordered = resequence_options_small(
        reorder_engine, reorder_state, old_suffix, 3, minimum_orders=4)
    assert reordered and reordered[0][3].completed == (1, 2, 3, 4, 5)
    relocated = relocate_one_pair_options(
        reorder_engine, reorder_state, old_suffix, 3, minimum_orders=4)
    assert relocated and relocated[0][3].completed == (1, 2, 3, 4, 5)

    # Bounded D3 witness.  A five-order source may donate one accepted but
    # unpicked order and remain at the hard minimum; a four-order source may not.
    cross_engine = tiny_engine(order_count=10)
    source_state = VehicleState(
        vehicle_id=0, node=0, ready_time=0., trip_departure=0.,
        required=(1, 2, 3, 4, 5))
    target_state = VehicleState(
        vehicle_id=1, node=0, ready_time=0., trip_departure=0.,
        required=(6, 7, 8, 9))
    source_plan = SuffixPlan(
        None, None, (1, 11, 2, 12, 3, 13, 4, 14, 5, 15))
    target_plan = SuffixPlan(
        None, None, (6, 16, 7, 17, 8, 18, 9, 19))
    cross = cross_vehicle_reassign_options(
        cross_engine, source_state, source_plan,
        target_state, target_plan, 10, minimum_orders=4,
        stage_limit=2)
    assert cross
    best_cross = cross[0]
    assert best_cross.moved_order in source_state.required
    assert len(best_cross.source_certificate.completed) >= 4
    assert len(best_cross.target_certificate.completed) >= 4
    four_source = VehicleState(
        vehicle_id=0, node=0, ready_time=0., trip_departure=0.,
        required=(1, 2, 3, 4))
    four_cross = cross_vehicle_reassign_options(
        cross_engine, four_source,
        SuffixPlan(None, None, (1, 11, 2, 12, 3, 13, 4, 14)),
        target_state, target_plan, 10, minimum_orders=4,
        stage_limit=2)
    assert four_cross
    assert all(option.new_vehicle_id == four_source.vehicle_id
               for option in four_cross)

    report = dict(
        status="passed", cases=8,
        base=dict(nodes=base.nodes, returned=base.returned, completed=base.completed),
        insertion=dict(feasible_options=len(choices), best_nodes=best.nodes,
                       best_returned=best.returned),
        onboard_original_vehicle=dict(vehicle_id=onboard.vehicle_id,
                                      completed=onboard.completed),
        expected_failures=[original_vehicle, hard_four, locked_arc],
        turnaround=dict(returned=base.returned, minutes=5., next_available=ready),
        d2_exact_witness=dict(
            preserving_insertion_options=0,
            resequenced_options=len(reordered),
            best_nodes=reordered[0][2],
            returned=reordered[0][0],
            completed=reordered[0][3].completed,
            one_pair_relocation_options=len(relocated),
            one_pair_best_nodes=relocated[0][2]),
        d3_cross_vehicle_witness=dict(
            options=len(cross), moved_order=best_cross.moved_order,
            new_vehicle=best_cross.new_vehicle_id,
            source_completed=best_cross.source_certificate.completed,
            target_completed=best_cross.target_certificate.completed,
            hard_four_requires_source_replacement=True))
    path = HERE / "dynamic_suffix_cases_v1.json"
    (Path('/Users/researcher/Downloads/project-vrp-v6-4-main/experiments/dynamic_calibrated_20261212/logs')/Path(path).name).write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
