"""Event-order and D0/D1 policy cases for the dynamic prototype."""

import json
import math
from pathlib import Path

from audit_dynamic_events import audit_dynamic_log
from check_dynamic_suffix_cases import tiny_engine
from dynamic_events import DynamicSimulator


HERE = Path(__file__).resolve().parent


def run(policy, dynamic_release=1.5, service_hours=0.0):
    engine = tiny_engine()
    engine.c["SERVICE_TIME"] = service_hours
    releases = {1: 0., 2: 0., 3: 0., 4: 0., 5: dynamic_release}
    initial = [(1, 6, 2, 7, 3, 8, 4, 9)]
    simulator = DynamicSimulator(engine, releases, initial, policy,
                                 minimum_orders=4, turnaround=5.)
    log = simulator.run()
    audit = audit_dynamic_log(engine, releases, log, vehicle_count=1,
                              minimum_orders=4, turnaround=5.,
                              answer_deadlines=releases)
    return log, audit


def must_reject_tampering(engine, releases, log, mutate, label):
    altered = [dict(row) for row in log]
    mutate(altered)
    try:
        audit_dynamic_log(engine, releases, altered, vehicle_count=1,
                          minimum_orders=4, turnaround=5.,
                          answer_deadlines=releases)
    except ValueError:
        return label
    raise AssertionError(f"Auditor accepted tampering: {label}")


def main():
    locked_log, locked = run("locked")
    insertion_log, insertion = run("insertion")
    assert locked["delivered"] == [1, 2, 3, 4] and locked["rejected"] == [5]
    assert insertion["delivered"] == [1, 2, 3, 4, 5] and not insertion["rejected"]

    release_index = next(i for i, row in enumerate(insertion_log)
                         if row["event"] == "release" and row["order"] == 5)
    active_leg = [row for row in insertion_log[:release_index]
                  if row["event"] == "leg_start"][-1]
    accepted = insertion_log[release_index + 1]
    assert active_leg["target"] == 6 and accepted["event"] == "accept"
    later_services = [row["node"] for row in insertion_log[release_index + 1:]
                      if row["event"] == "service"]
    assert later_services[0] == 6

    simultaneous_log, simultaneous = run("insertion", dynamic_release=2.0)
    at_two = [row["event"] for row in simultaneous_log if abs(row["time"] - 2.0) < 1e-9]
    assert at_two[:3] == ["service", "release", "accept"]

    during_service_log, during_service = run(
        "insertion", dynamic_release=2.0, service_hours=0.05)
    release_position = next(i for i, row in enumerate(during_service_log)
                            if row["event"] == "release" and row["order"] == 5)
    first_completed_after_release = next(
        row for row in during_service_log[release_position + 1:]
        if row["event"] == "service")
    assert first_completed_after_release["node"] == 1
    assert abs(first_completed_after_release["finish"] - 4.0) < 1e-9

    engine = tiny_engine()
    releases = {1: 0., 2: 0., 3: 0., 4: 0., 5: 1.5}
    try:
        DynamicSimulator(engine, releases, [(6, 1, 2, 7, 3, 8, 4, 9)], "locked")
    except ValueError as exc:
        assert "delivery without an onboard order" in str(exc)
    else:
        raise AssertionError("Initial delivery before pickup passed certification")

    invalid_clocks = (
        ({**releases, 5: math.nan}, None),
        (releases, {5: math.inf}),
    )
    for release_input, deadline_input in invalid_clocks:
        try:
            DynamicSimulator(engine, release_input, [()], "locked",
                             answer_deadlines=deadline_input)
        except ValueError as exc:
            assert "must be finite" in str(exc)
        else:
            raise AssertionError("A nonfinite request clock reached the event queue")

    tamper_checks = [
        must_reject_tampering(
            engine, releases, insertion_log,
            lambda rows: next(row for row in rows if row["event"] == "service").update(node=7),
            "changed locked service node"),
        must_reject_tampering(
            engine, releases, insertion_log,
            lambda rows: next(row for row in rows if row["event"] == "turnaround_complete").update(time=999.),
            "changed turnaround completion"),
        must_reject_tampering(
            engine, releases, insertion_log,
            lambda rows: rows.pop(next(i for i, row in enumerate(rows)
                                  if row["event"] == "service" and row["node"] == 10)),
            "removed dynamic-order delivery"),
        must_reject_tampering(
            engine, releases, insertion_log,
            lambda rows: next(row for row in rows
                              if row["event"] == "accept" and row["order"] == 5).update(time=1.6),
            "accepted after answer deadline"),
    ]
    for event, field in (("release", "time"), ("leg_start", "arrival"),
                         ("service", "start"), ("return_leg_start", "returned")):
        for value in (math.nan, math.inf, -math.inf):
            def corrupt_time(rows):
                next(row for row in rows if row["event"] == event)[field] = value

            tamper_checks.append(must_reject_tampering(
                engine, releases, insertion_log, corrupt_time,
                f"nonfinite {event}.{field}: {value}"))

    # Four orders wait while the only vehicle turns around.  They can be
    # accepted as one new legal trip only after minute 21.
    multi_engine = tiny_engine(order_count=8)
    multi_releases = {1: 0., 2: 0., 3: 0., 4: 0.,
                      5: 20., 6: 20., 7: 20., 8: 20.}
    multi_initial = [(1, 9, 2, 10, 3, 11, 4, 12)]
    deadlines = {order: 22. for order in range(5, 9)}
    multi_simulator = DynamicSimulator(
        multi_engine, multi_releases, multi_initial, "locked",
        minimum_orders=4, turnaround=5., answer_deadlines=deadlines)
    multi_log = multi_simulator.run()
    multi_audit = audit_dynamic_log(
        multi_engine, multi_releases, multi_log, vehicle_count=1,
        minimum_orders=4, turnaround=5.,
        answer_deadlines={**multi_releases, **deadlines})
    trip_starts = [row["time"] for row in multi_log
                   if row["event"] == "trip_start"]
    assert multi_audit["delivered"] == list(range(1, 9))
    assert trip_starts == [0., 21.]

    # Admission control is separate from suffix feasibility.  With one active
    # vehicle and one idle vehicle, immediate admission inserts the four new
    # orders into the active suffix; batch-first admission instead forms a new
    # legal four-order trip at the depot.
    admission_engine = tiny_engine(order_count=8)
    admission_releases = {1: 0., 2: 0., 3: 0., 4: 0.,
                          5: 1.5, 6: 1.5, 7: 1.5, 8: 1.5}
    admission_deadlines = {order: (0. if order <= 4 else 10.)
                           for order in range(1, 9)}
    admission_initial = [(1, 9, 2, 10, 3, 11, 4, 12), ()]
    admission_assignments = {}
    for admission in ("immediate", "batch_first", "deadline_hold"):
        simulator = DynamicSimulator(
            admission_engine, admission_releases, admission_initial,
            "insertion", minimum_orders=4, turnaround=5.,
            answer_deadlines=admission_deadlines, admission=admission)
        log = simulator.run()
        audit = audit_dynamic_log(
            admission_engine, admission_releases, log, vehicle_count=2,
            minimum_orders=4, turnaround=5.,
            answer_deadlines=admission_deadlines)
        assert audit["delivered"] == list(range(1, 9))
        admission_assignments[admission] = {
            row["order"]: row["vehicle"] for row in log
            if row["event"] == "accept" and row["order"] >= 5}
    assert set(admission_assignments["immediate"].values()) == {0}
    assert set(admission_assignments["batch_first"].values()) == {1}
    assert set(admission_assignments["deadline_hold"].values()) == {1}

    # Fractional hold gates are real decision epochs, not incidental retries at
    # the next vehicle event.
    gate_accept_times = {}
    gate_releases = {1: 0., 2: 0., 3: 0., 4: 0., 5: 1.5}
    gate_deadlines = {1: 0., 2: 0., 3: 0., 4: 0., 5: 5.5}
    for admission in ("immediate", "hold_50", "deadline_hold"):
        simulator = DynamicSimulator(
            tiny_engine(), gate_releases,
            [(1, 6, 2, 7, 3, 8, 4, 9)], "insertion",
            minimum_orders=4, turnaround=5.,
            answer_deadlines=gate_deadlines, admission=admission)
        log = simulator.run()
        audit_dynamic_log(
            tiny_engine(), gate_releases, log, vehicle_count=1,
            minimum_orders=4, turnaround=5.,
            answer_deadlines=gate_deadlines)
        gate_accept_times[admission] = next(
            row["time"] for row in log
            if row["event"] == "accept" and row["order"] == 5)
    assert gate_accept_times == {
        "immediate": 1.5, "hold_50": 3.5, "deadline_hold": 5.5}

    pool_simulator = DynamicSimulator(
        tiny_engine(), releases, [(1, 6, 2, 7, 3, 8, 4, 9)],
        "insertion", minimum_orders=4, turnaround=5.,
        answer_deadlines=releases, plan_pool_size=4)
    pool_log = pool_simulator.run()
    pool_audit = audit_dynamic_log(
        tiny_engine(), releases, pool_log, vehicle_count=1,
        minimum_orders=4, turnaround=5., answer_deadlines=releases)
    pool_accept = next(row for row in pool_log
                       if row["event"] == "accept" and row["order"] == 5)
    assert pool_accept["plan_pool"] == 4
    assert pool_audit["delivered"] == [1, 2, 3, 4, 5]

    # Modified dynamic wait keeps the vehicle at its current node while the
    # same next-stop service start remains attainable.  A request released
    # during that wait may therefore become the actual next stop; under the
    # earliest strategy the original next stop is already committed.
    wait_engine = tiny_engine(order_count=5)
    wait_engine.s["time_windows"][0] = [1., 2.]
    wait_engine.s["loc"][4] = (0.2, 0.)
    wait_engine.s["loc"][9] = (0.4, 0.)
    wait_xy = [wait_engine.s["depot"], *wait_engine.s["loc"]]
    wait_engine.distance = [[math.dist(a, b) for b in wait_xy]
                            for a in wait_xy]
    wait_releases = {1: 0., 2: 0., 3: 0., 4: 0., 5: 30.}
    wait_initial = [(1, 6, 2, 7, 3, 8, 4, 9)]
    wait_results = {}
    for scheduling in ("earliest", "mdw"):
        simulator = DynamicSimulator(
            wait_engine, wait_releases, wait_initial, "insertion",
            minimum_orders=4, turnaround=5.,
            answer_deadlines=wait_releases, scheduling=scheduling)
        log = simulator.run()
        audited = audit_dynamic_log(
            wait_engine, wait_releases, log, vehicle_count=1,
            minimum_orders=4, turnaround=5.,
            answer_deadlines=wait_releases)
        first_service_after_release = next(
            row["node"] for row in log
            if row["event"] == "service" and row["time"] >= 30. - 1e-9)
        wait_results[scheduling] = dict(
            first_leg=next(row["target"] for row in log
                           if row["event"] == "leg_start"),
            first_service_after_release=first_service_after_release,
            intentional_wait=sum(vehicle.intentional_wait
                                 for vehicle in simulator.vehicles.values()),
            audit=audited)
    assert wait_results["earliest"]["first_leg"] == 1
    assert wait_results["earliest"]["first_service_after_release"] == 1
    assert wait_results["mdw"]["first_leg"] == 5
    assert wait_results["mdw"]["first_service_after_release"] == 5
    assert abs(wait_results["mdw"]["intentional_wait"] - 59.0) < 1e-7

    result = dict(
        status="passed", scenario="One legal four-order trip; order 5 releases mid-arc at minute 1.5.",
        event_order="Operational completions, releases, decisions, then departures at equal timestamps.",
        locked=dict(audit=locked, events=locked_log),
        insertion=dict(audit=insertion, frozen_target_at_release=active_leg["target"],
                       first_service_after_release=later_services[0],
                       events=insertion_log),
        simultaneous_event_case=dict(audit=simultaneous, events_at_minute_2=at_two),
        release_during_service=dict(
            audit=during_service,
            release_time=2.0,
            locked_service_node=first_completed_after_release["node"],
            locked_service_finish=first_completed_after_release["finish"]),
        depot_batch_and_second_trip=dict(
            audit=multi_audit, release_time=20., answer_deadline=22.,
            trip_starts=trip_starts, events=multi_log),
        admission_layer_assignments=admission_assignments,
        fractional_hold_accept_times=gate_accept_times,
        multiple_plan_case=dict(
            retained_at_acceptance=pool_accept["plan_pool"],
            audit=pool_audit),
        modified_dynamic_wait=wait_results,
        tamper_checks=tamper_checks)
    path = HERE / "dynamic_event_cases_v1.json"
    (Path('/Users/researcher/Downloads/project-vrp-v6-4-main/experiments/dynamic_calibrated_20261212/logs')/Path(path).name).write_text(json.dumps(result, indent=2))
    print(json.dumps({
        "status": result["status"],
        "locked": locked,
        "insertion": insertion,
        "frozen_target_at_release": active_leg["target"],
        "first_service_after_release": later_services[0],
        "simultaneous_events_at_minute_2": at_two,
        "release_during_service": result["release_during_service"],
        "depot_batch_and_second_trip": {
            "audit": multi_audit, "trip_starts": trip_starts},
        "admission_layer_assignments": admission_assignments,
        "fractional_hold_accept_times": gate_accept_times,
        "multiple_plan_case": result["multiple_plan_case"],
        "modified_dynamic_wait": wait_results,
        "tamper_checks": tamper_checks,
        "certificate": str(path),
    }, indent=2))


if __name__ == "__main__":
    main()
