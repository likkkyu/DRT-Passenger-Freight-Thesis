"""Semantic witnesses for the bounded conditional-scenario guard."""

import json
import math

from audit_dynamic_events import audit_dynamic_log
from check_dynamic_suffix_cases import tiny_engine
from dynamic_events import DynamicSimulator
from stochastic_scenario_guard import (ConditionalScenarioGuard,
                                       ScenarioGuardConfig)
from stochastic_travel import LognormalTravelField


def main():
    config = ScenarioGuardConfig()
    guard = ConditionalScenarioGuard(.10, .50, 30., 123, 7, config)
    assert guard.posterior(0) == (0.0, 1.0)

    # One observation with standardized log multiplier x=1 gives the closed
    # form posterior mean sqrt(.5) and variance .5 when rho=.5.
    multiplier = math.exp(guard.sigma - .5 * guard.sigma ** 2)
    guard.observe(0, multiplier)
    mean, variance = guard.posterior(0)
    assert abs(mean - math.sqrt(.5)) < 1e-12
    assert abs(variance - .5) < 1e-12
    first = guard.travel_multiplier(4, 2, 0, 1, 6, 0)
    repeated = guard.travel_multiplier(4, 2, 0, 1, 6, 0)
    assert first == repeated and first > 0

    # Risk and execution namespaces use different seeds and hashes.  The risk
    # sampler cannot recover or consume the execution field's latent draw.
    execution = LognormalTravelField(123, 7, .10, .50, 30.)
    actual = execution.draw(1., 1., 0, 1, 0, 0, 0)
    assert first != actual.multiplier

    engine = tiny_engine()
    releases = {1: 0., 2: 0., 3: 0., 4: 0., 5: 1.5}
    initial = [(1, 6, 2, 7, 3, 8, 4, 9)]
    execution = LognormalTravelField(123, 0, .10, .50, 30.)
    guard = ConditionalScenarioGuard(.10, .50, 30., 123, 0, config)
    simulator = DynamicSimulator(
        engine, releases, initial, "resequence", minimum_orders=4,
        turnaround=5., answer_deadlines=releases, plan_pool_size=4,
        commitment_diagnostics=True, commitment_guard=True,
        commitment_budget=10., traffic_field=execution,
        scenario_guard=guard)
    log = simulator.run()
    audit = audit_dynamic_log(
        engine, releases, log, 1, minimum_orders=4, turnaround=5.,
        answer_deadlines=releases, allow_realized_time_violations=True)
    stats = simulator.scenario_guard_stats
    assert stats["active_decisions"] == 1
    assert 1 <= stats["active_candidates_checked"] <= 8
    assert stats["active_candidates_passed"] <= 4
    assert stats["background_candidates_checked"] <= 4 * stats[
        "background_decisions"]
    assert stats["active_timeouts"] == stats["background_timeouts"] == 0
    assert stats["maximum_screen_seconds"] < 5.
    assert audit["delivered"] == [1, 2, 3, 4, 5]

    # A zero time limit is rejected at configuration time, establishing that
    # fail-closed timing always has a positive explicit budget.
    try:
        ScenarioGuardConfig(time_limit_seconds=0.)
    except ValueError:
        invalid_limit_rejected = True
    else:
        raise AssertionError("zero scenario time limit was accepted")

    result = {
        "status": "passed", "witnesses": 8,
        "prior_without_observations": [0.0, 1.0],
        "one_observation_posterior": [mean, variance],
        "stable_risk_key": first == repeated,
        "execution_risk_streams_separated": first != actual.multiplier,
        "candidate_limits_respected": True,
        "scenario_stats": stats,
        "audit": audit,
        "invalid_time_limit_rejected": invalid_limit_rejected,
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
