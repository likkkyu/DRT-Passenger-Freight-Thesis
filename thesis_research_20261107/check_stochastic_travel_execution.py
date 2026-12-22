"""Semantic witnesses for stochastic travel in the dynamic simulator."""

import json
import math

from audit_dynamic_events import audit_dynamic_log
from check_dynamic_suffix_cases import tiny_engine
from dynamic_events import DynamicSimulator
from stochastic_travel import LognormalTravelField


def simulate(field=None, policy="insertion", guard=False):
    engine = tiny_engine()
    releases = {1: 0., 2: 0., 3: 0., 4: 0., 5: 1.5}
    initial = [(1, 6, 2, 7, 3, 8, 4, 9)]
    simulator = DynamicSimulator(
        engine, releases, initial, policy, minimum_orders=4,
        turnaround=5., answer_deadlines=releases,
        plan_pool_size=4 if policy == "resequence" else 1,
        commitment_diagnostics=True, commitment_guard=guard,
        commitment_budget=0., traffic_field=field)
    log = simulator.run()
    audited = audit_dynamic_log(
        engine, releases, log, vehicle_count=1, minimum_orders=4,
        turnaround=5., answer_deadlines=releases,
        allow_realized_time_violations=bool(field and field.enabled))
    return simulator, log, audited


def reject_tampering(engine, releases, log, mutate):
    altered = [dict(row) for row in log]
    mutate(altered)
    try:
        audit_dynamic_log(
            engine, releases, altered, vehicle_count=1, minimum_orders=4,
            turnaround=5., answer_deadlines=releases,
            allow_realized_time_violations=True)
    except ValueError:
        return True
    raise AssertionError("stochastic auditor accepted altered travel evidence")


def main():
    field = LognormalTravelField(
        case_seed=123, replication=7, coefficient_of_variation=0.10,
        correlation=0.50, block_minutes=30.)
    first = field.draw(10., 12., 0, 1, 0, 0, 0)
    repeated = field.draw(10., 12., 0, 1, 0, 0, 0)
    other_vehicle = field.draw(10., 12., 0, 1, 1, 0, 0)
    assert first == repeated
    assert first.actual > 0 and other_vehicle.actual > 0
    assert first.common_normal == other_vehicle.common_normal
    assert first.leg_normal != other_vehicle.leg_normal

    # The analytic correction makes the marginal multiplier mean one.  A
    # deterministic grid of independent semantic keys checks the implementation
    # without relying on draw order or a mutable RNG.
    multipliers = [
        field.draw(1., 30. * index, 0, 1, 0, 0, index).multiplier
        for index in range(5000)]
    assert abs(sum(multipliers) / len(multipliers) - 1.) < 0.01

    baseline_sim, baseline_log, baseline_audit = simulate()
    zero_field = LognormalTravelField(123, 7, 0., .5, 30.)
    _, zero_log, zero_audit = simulate(zero_field)
    assert json.dumps(baseline_log, sort_keys=True) == json.dumps(
        zero_log, sort_keys=True)
    assert baseline_audit == zero_audit

    stochastic_sim, stochastic_log, stochastic_audit = simulate(field)
    release_index = next(
        index for index, row in enumerate(stochastic_log)
        if row["event"] == "release" and row["order"] == 5)
    locked_leg = [
        row for row in stochastic_log[:release_index]
        if row["event"] == "leg_start"][-1]
    next_service = next(
        row for row in stochastic_log[release_index + 1:]
        if row["event"] == "service")
    assert locked_leg["target"] == next_service["node"]
    assert any(row["event"] == "accept" and row["order"] == 5
               for row in stochastic_log[release_index + 1:])

    travel_rows = [row for row in stochastic_log
                   if row["event"] in {"leg_start", "return_leg_start"}]
    assert len(travel_rows) == stochastic_sim.stochastic_stats["travel_draws"]
    assert all(row["actual_travel"] > 0 for row in travel_rows)
    zero_draw = field.draw(0.0, 10.0, 3, 7, 1, 2, 4)
    assert (zero_draw.nominal == 0.0 and zero_draw.actual == 0.0
            and zero_draw.multiplier == 1.0)
    assert any(abs(row["actual_travel"] - row["nominal_travel"]) > 1e-9
               for row in travel_rows)
    returned = next(row for row in stochastic_log if row["event"] == "return")
    turnaround = next(
        row for row in stochastic_log if row["event"] == "turnaround_complete")
    assert abs(turnaround["time"] - returned["time"] - 5.) < 1e-9

    guard_field = LognormalTravelField(2, 0, .30, .50, 30.)
    guard_sim, guard_log, guard_audit = simulate(
        guard_field, policy="resequence", guard=True)
    assert guard_sim.stochastic_stats["realized_commitment_violations"] > 0
    assert guard_sim.stochastic_stats["guard_exhaustions"] > 0
    realized = [row for row in guard_sim.commitment_trace
                if row["event"] == "service_realized"]
    assert realized and any(row["over_budget"] for row in realized)
    assert max(abs(row["decomposition_error"]) for row in realized) < 1e-12
    assert guard_audit["delivered"] == [1, 2, 3, 4]
    assert guard_audit["rejected"] == [5]

    engine = tiny_engine()
    releases = {1: 0., 2: 0., 3: 0., 4: 0., 5: 1.5}
    tamper_actual = reject_tampering(
        engine, releases, stochastic_log,
        lambda rows: next(row for row in rows
                          if row["event"] == "leg_start").update(
                              actual_travel=999.))
    tamper_arrival = reject_tampering(
        engine, releases, stochastic_log,
        lambda rows: next(row for row in rows
                          if row["event"] == "leg_start").update(
                              arrival=999.))

    result = {
        "status": "passed",
        "witnesses": 10,
        "stable_semantic_key": first == repeated,
        "positive_multiplier": first.multiplier > 0,
        "zero_distance_arc_preserved": True,
        "shared_block_shock": first.common_normal == other_vehicle.common_normal,
        "empirical_multiplier_mean": sum(multipliers) / len(multipliers),
        "zero_noise_byte_identical": True,
        "frozen_target_during_release": locked_leg["target"],
        "stochastic_audit": stochastic_audit,
        "return_turnaround_minutes": turnaround["time"] - returned["time"],
        "guard_stats": guard_sim.stochastic_stats,
        "maximum_decomposition_error": max(
            abs(row["decomposition_error"]) for row in realized),
        "tamper_checks": {
            "actual_travel": tamper_actual,
            "arrival": tamper_arrival,
        },
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
