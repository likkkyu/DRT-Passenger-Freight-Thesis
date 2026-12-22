"""Fixed semantic witnesses for the D2-MP first-promise guard."""

import json
from types import SimpleNamespace
from unittest.mock import patch

from audit_dynamic_events import audit_dynamic_log
from check_dynamic_suffix_cases import tiny_engine
from dynamic_events import DynamicSimulator, RequestRuntime, VehicleRuntime
from dynamic_suffix import SuffixCertificate


def certificate(nodes, arrivals, starts, returned=40.0):
    return SuffixCertificate(
        vehicle_id=0, nodes=tuple(nodes), arrivals=tuple(arrivals),
        starts=tuple(starts), returned=float(returned), completed=(),
        passenger_lateness=0.0, cargo_lateness=0.0,
        flexible_distance=float(returned), minimum_hard_slack=100.0,
        total_hard_slack=100.0)


def bare_simulator():
    sim = DynamicSimulator.__new__(DynamicSimulator)
    sim.engine = SimpleNamespace(n=3)
    sim.policy = "resequence"
    sim.commitment_guard = True
    sim.commitment_tolerance = 0.006
    sim.commitment_budget = 0.0
    sim.commitment_diagnostics = False
    sim.commitment_trace = []
    sim.service_promises = {
        1: {"accept_time": 0.0, "vehicle": 0, "trip": 0,
            "pickup_start": 10.0, "delivery_arrival": 20.0},
        2: {"accept_time": 0.0, "vehicle": 0, "trip": 0,
            "pickup_start": 5.0, "delivery_arrival": 30.0},
    }
    sim.commitment_guard_stats = {
        "candidates_checked": 0, "candidates_filtered": 0,
        "pickup_violations": 0, "delivery_violations": 0,
        "onboard_delivery_violations": 0,
        "active_candidates_filtered": 0,
        "postpromise_pool_filtered": 0,
        "background_pool_filtered": 0,
    }
    sim.requests = {
        1: RequestRuntime(1, 0.0, status="accepted", vehicle_id=0, trip_id=0),
        2: RequestRuntime(2, 0.0, status="onboard", vehicle_id=0, trip_id=0),
        3: RequestRuntime(3, 1.0, status="released"),
    }
    vehicle = VehicleRuntime(
        0, phase="ready", required={1, 2}, remaining=[1, 4, 5], trip_id=0,
        trip_departure=0.0)
    sim.vehicles = {0: vehicle}
    sim.plan_pool_size = 4
    sim.minimum_orders = 4
    sim.onboard_relocation_timings = []
    sim.log = []
    sim.sequence = 0
    return sim, vehicle


def main():
    sim, vehicle = bare_simulator()
    compliant = certificate(
        (1, 4, 5), (9.0, 20.0, 30.0), (10.0, 20.0, 30.0))
    assert sim._commitment_violations(vehicle, compliant) == []

    pickup_late = certificate(
        (1, 4, 5), (9.0, 20.0, 30.0), (10.0062, 20.0, 30.0))
    pickup_violations = sim._commitment_violations(vehicle, pickup_late)
    assert [item["metric"] for item in pickup_violations] == ["pickup_start"]

    delivery_late = certificate(
        (1, 4, 5), (9.0, 20.0062, 30.0), (10.0, 20.0062, 30.0))
    delivery_violations = sim._commitment_violations(vehicle, delivery_late)
    assert [item["metric"] for item in delivery_violations] == ["delivery_arrival"]
    assert not delivery_violations[0]["onboard"]

    onboard_late = certificate(
        (1, 4, 5), (9.0, 20.0, 30.0062), (10.0, 20.0, 30.0062))
    onboard_violations = sim._commitment_violations(vehicle, onboard_late)
    assert [item["metric"] for item in onboard_violations] == ["delivery_arrival"]
    assert onboard_violations[0]["onboard"]

    boundary = certificate(
        (1, 4, 5), (9.0, 20.006, 30.006), (10.006, 20.006, 30.006))
    assert sim._commitment_violations(vehicle, boundary) == []

    sim.commitment_budget = 5.0
    within_budget = certificate(
        (1, 4, 5), (9.0, 25.006, 35.006), (15.006, 25.006, 35.006))
    assert sim._commitment_violations(vehicle, within_budget) == []
    beyond_budget = certificate(
        (1, 4, 5), (9.0, 25.0062, 35.0062),
        (15.0062, 25.0062, 35.0062))
    assert len(sim._commitment_violations(vehicle, beyond_budget)) == 3
    sim.commitment_budget = 0.0

    # A new order adopts the selected primary's first promise.  An alternative
    # that serves it later is removed immediately instead of remaining in pool.
    pool_sim, pool_vehicle = bare_simulator()
    pool_vehicle.required = {1}
    pool_sim.requests[2].status = "delivered"
    pool_sim.service_promises.pop(2)
    primary_suffix = (1, 4, 3, 6)
    alternate_suffix = (1, 3, 4, 6)
    primary = certificate(
        primary_suffix, (9.0, 20.0, 14.0, 25.0),
        (10.0, 20.0, 15.0, 25.0), returned=35.0)
    alternate = certificate(
        alternate_suffix, (9.0, 14.0, 20.0, 30.0),
        (10.0, 15.0, 20.0, 30.0), returned=36.0)
    candidates = [
        (35.0, 35.0, 0, primary_suffix, primary, False),
        (36.0, 36.0, 0, alternate_suffix, alternate, False),
    ]
    assert pool_sim._commit_candidate(1.0, 3, candidates)
    assert pool_vehicle.remaining == list(primary_suffix)
    assert pool_vehicle.alternatives == []
    accept = pool_sim.log[-1]
    assert accept["event"] == "accept" and accept["plan_pool"] == 1
    assert pool_sim.commitment_guard_stats["postpromise_pool_filtered"] == 1

    # A background alternative with a better return key cannot replace the
    # primary when it violates the same ledger.
    background_primary = primary
    background_bad = certificate(
        alternate_suffix, (9.0, 14.0, 20.0, 31.0),
        (10.0, 15.0, 20.0, 31.0), returned=30.0)
    pool_vehicle.remaining = list(primary_suffix)
    pool_vehicle.alternatives = [alternate_suffix]
    pool_sim._current_state = lambda _vehicle, _now: object()
    variants = [
        (30.0, 30.0, alternate_suffix, background_bad),
        (35.0, 35.0, primary_suffix, background_primary),
    ]
    with patch("dynamic_events.replay_suffix", return_value=background_primary), \
            patch("dynamic_events.relocate_existing_pair_options",
                  return_value=variants):
        pool_sim._refresh_plan_pools(2.0)
    assert pool_vehicle.remaining == list(primary_suffix)
    assert pool_sim.commitment_guard_stats["background_pool_filtered"] >= 1

    # If every otherwise supplied candidate is filtered, the admission action
    # is false and the new request remains pending; existing accepted work is
    # not cancelled or rewritten.
    blocked_sim, blocked_vehicle = bare_simulator()
    blocked = certificate(
        (1, 4, 5, 3, 6), (9.0, 21.0, 31.0, 14.0, 25.0),
        (10.0, 21.0, 31.0, 15.0, 25.0))
    survivors = [blocked] if blocked_sim._guard_candidate(
        1.0, blocked_vehicle, blocked, "active_candidates", blocked.nodes) else []
    assert not survivors
    blocked_sim._enumerate_candidates = lambda _now, _order: []
    assert not blocked_sim._decide(1.0, 3)
    assert blocked_sim.requests[3].status == "released"
    assert blocked_vehicle.required == {1, 2}

    # A later depot trip establishes a fresh set of promises; completed orders
    # from the first trip do not constrain it.
    multi_engine = tiny_engine(order_count=8)
    releases = {1: 0., 2: 0., 3: 0., 4: 0.,
                5: 20., 6: 20., 7: 20., 8: 20.}
    deadlines = {order: (0. if order <= 4 else 22.)
                 for order in range(1, 9)}
    initial = [(1, 9, 2, 10, 3, 11, 4, 12)]
    multi = DynamicSimulator(
        multi_engine, releases, initial, "resequence",
        minimum_orders=4, turnaround=5., answer_deadlines=deadlines,
        commitment_guard=True, plan_pool_size=1)
    multi_log = multi.run()
    audit = audit_dynamic_log(
        multi_engine, releases, multi_log, vehicle_count=1,
        minimum_orders=4, turnaround=5., answer_deadlines=deadlines)
    assert audit["delivered"] == list(range(1, 9))
    assert set(multi.service_promises) == set(range(1, 9))
    assert {promise["trip"] for promise in multi.service_promises.values()} == {0, 1}

    result = {
        "status": "passed",
        "witnesses": 9,
        "compliant_candidate": True,
        "unpicked_pickup_filtered": True,
        "unpicked_delivery_filtered": True,
        "onboard_delivery_filtered": True,
        "postpromise_alternative_filtered": True,
        "background_switch_blocked": True,
        "all_candidates_filtered_keeps_pending": True,
        "new_trip_promises": len(multi.service_promises),
        "tolerance_minutes": 0.006,
        "finite_budget_boundary": True,
        "multi_trip_audit": audit,
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
