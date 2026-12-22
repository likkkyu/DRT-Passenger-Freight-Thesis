"""Focused witnesses for trip ledger integrity and deadline-safe truncation."""

from dataclasses import replace
from itertools import count

from audit_dynamic_events import audit_dynamic_log
from check_dynamic_suffix_cases import tiny_engine, must_fail
from dynamic_epoch_budget import BudgetedDynamicSimulator
from dynamic_suffix import OnboardOrder, SuffixPlan, VehicleState, replay_suffix
from stochastic_travel import LognormalTravelField
from verify_dynamic_trip_ledger import verify_trip_ledger


def check_ledger_inputs():
    engine = tiny_engine()
    state = VehicleState(0, 0, 0., 0., completed=(1, 2, 3, 4), required=(1, 2, 3, 4))
    empty = SuffixPlan(None, None, ())
    assert replay_suffix(engine, state, empty).completed == (1, 2, 3, 4)
    bad = (
        replace(state, completed=(97, 98, 99, 100)),
        replace(state, completed=(1, 2, 3, 5)),
        replace(state, required=(1, 2, 2, 3, 4)),
        replace(state, required=(1, 2, 3, 4, 5.0)),
        replace(state, ready_time=float("nan")),
        replace(state, onboard=(OnboardOrder(5, 0.),), cargo_load=.2),
        replace(state, onboard=(OnboardOrder(5, 1.),), required=(1, 2, 3, 4, 5),
                cargo_load=.2),
    )
    for index, invalid in enumerate(bad):
        must_fail(lambda: replay_suffix(engine, invalid, empty), f"invalid ledger {index}")


def budgeted_log(epoch_seconds, step, traffic_field=None):
    engine = tiny_engine()
    releases = {1: 0., 2: 0., 3: 0., 4: 0., 5: 1.5}
    clock = count()
    sim = BudgetedDynamicSimulator(
        engine, releases, [(1, 6, 2, 7, 3, 8, 4, 9)], "insertion",
        admission="hold_50", answer_deadlines=releases,
        epoch_seconds=epoch_seconds, clock=lambda: next(clock) * step,
        traffic_field=traffic_field)
    log = sim.run()
    audit = audit_dynamic_log(
        engine, releases, log, 1, answer_deadlines=releases,
        allow_realized_time_violations=traffic_field is not None)
    assert verify_trip_ledger(log, 5) == (1, len(audit["delivered"]))
    return engine, releases, log, audit, sim.epoch_timings


def check_tampering(engine, releases, log):
    def rejects(events, error):
        events = [dict(row, sequence=index) for index, row in enumerate(events)]
        try:
            audit_dynamic_log(engine, releases, events, 1, answer_deadlines=releases)
        except ValueError as exc:
            assert error in str(exc), str(exc)
        else:
            raise AssertionError(f"auditor accepted {error}")
    changed = list(log)
    index = next(i for i, row in enumerate(changed)
                 if row["event"] == "service" and row["node"] > 5)
    changed[index] = dict(changed[index], trip=999)
    rejects(changed, "locked leg")
    changed = list(log)
    index = next(i for i, row in enumerate(changed) if row["event"] == "accept")
    accepted = changed.pop(index)
    index = next(i for i, row in enumerate(changed) if row["event"] == "trip_start")
    changed.insert(index + 1, accepted)
    rejects(changed, "predeparture")


def main():
    check_ledger_inputs()
    engine, releases, log, audit, epochs = budgeted_log(.05, .00001)
    assert len(audit["delivered"]) == 5 and not any(e["search_truncated"] for e in epochs)
    check_tampering(engine, releases, log)
    _, _, _, audit, epochs = budgeted_log(.05, .02)
    assert audit["delivered"] == [1, 2, 3, 4] and audit["rejected"] == [5]
    assert any(e["search_truncated"] for e in epochs)
    field = LognormalTravelField(28, 0, coefficient_of_variation=.20)
    _, _, log, audit, epochs = budgeted_log(.05, .02, field)
    assert audit["delivered"] == [1, 2, 3, 4] and audit["rejected"] == [5]
    assert any(e["search_truncated"] for e in epochs)
    assert any(e["actual_travel"] != e["nominal_travel"]
               for e in log if e["event"] == "leg_start")
    print("invalid ledgers, auditor tampering and nominal/stochastic cutoff witnesses passed")


if __name__ == "__main__":
    main()
