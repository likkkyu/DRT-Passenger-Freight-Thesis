"""Deterministic semantic cases for event-survival admission (D2-CS)."""

import json
import math
from pathlib import Path

from audit_dynamic_events import audit_dynamic_log
from check_dynamic_suffix_cases import tiny_engine
from dynamic_events import DynamicSimulator, EPS


HERE = Path(__file__).resolve().parent


def verify_decision_evidence(rows):
    """Check that every recorded action follows its stated local evidence."""
    for row in rows:
        candidates = row["candidate_count"]
        surviving = row["surviving_count"]
        at_deadline = row["time"] >= row["deadline"] - EPS
        action = row["action"]
        if action == "accept_last_chance":
            valid = candidates > 0 and surviving == 0 and not at_deadline
        elif action == "accept_deadline":
            valid = candidates > 0 and at_deadline
        elif action == "deadline_no_candidate":
            valid = candidates == 0 and at_deadline
        elif action == "pending":
            valid = not at_deadline and (candidates == 0 or surviving > 0)
        else:
            valid = False
        if not valid:
            raise ValueError(f"invalid commitment evidence: {row}")
    return True


def simulate(engine, releases, deadlines, initial, policy="resequence",
             scheduling="earliest"):
    simulator = DynamicSimulator(
        engine, releases, initial, policy,
        minimum_orders=4, turnaround=5.0,
        answer_deadlines=deadlines, admission="critical_survival",
        plan_pool_size=1, scheduling=scheduling)
    log = simulator.run()
    audit = audit_dynamic_log(
        engine, releases, log, vehicle_count=len(initial),
        minimum_orders=4, turnaround=5.0,
        answer_deadlines=deadlines)
    verify_decision_evidence(simulator.commitment_decisions)
    return simulator, log, audit


def main():
    # 1. No current candidate can preserve baseline node 1.  The request must
    # be accepted before the vehicle departs and freezes that node.
    last_engine = tiny_engine()
    last_engine.s["time_windows"][0] = [1.0, 2.0]
    last_engine.s["time_windows"][4] = [0.0, 0.2]
    last_releases = {order: 0.0 for order in range(1, 6)}
    last_deadlines = {order: (0.0 if order <= 4 else 30.0)
                      for order in range(1, 6)}
    last_sim, last_log, last_audit = simulate(
        last_engine, last_releases, last_deadlines,
        [(1, 6, 2, 7, 3, 8, 4, 9)])
    last_accept = next(row for row in last_log
                       if row["event"] == "accept" and row["order"] == 5)
    last_evidence = next(row for row in last_sim.commitment_decisions
                         if row["action"] == "accept_last_chance")
    assert last_accept["time"] == 0.0
    assert (last_evidence["candidate_count"] > 0
            and last_evidence["surviving_count"] == 0
            and last_evidence["imminent_next_nodes"] == {0: 1})

    # 2. Candidate routes preserve every imminent next node.  Commitment can
    # remain pending until the explicit answer deadline.
    survive_engine = tiny_engine()
    survive_releases = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0, 5: 1.5}
    survive_deadlines = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0, 5: 5.5}
    survive_sim, survive_log, survive_audit = simulate(
        survive_engine, survive_releases, survive_deadlines,
        [(1, 6, 2, 7, 3, 8, 4, 9)])
    survive_accept = next(row for row in survive_log
                          if row["event"] == "accept" and row["order"] == 5)
    survive_rows = [row for row in survive_sim.commitment_decisions
                    if row["order"] == 5]
    assert survive_accept["time"] == 5.5
    assert any(row["action"] == "pending"
               and row["surviving_count"] > 0 for row in survive_rows)
    assert survive_rows[-1]["action"] == "accept_deadline"

    # 3. Four requests are infeasible while the only vehicle turns around,
    # then form a legal depot batch at minute 21.  Zero active candidates must
    # not cause an early rejection.
    batch_engine = tiny_engine(order_count=8)
    batch_releases = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0,
                      5: 20.0, 6: 20.0, 7: 20.0, 8: 20.0}
    batch_deadlines = {order: (0.0 if order <= 4 else 22.0)
                       for order in range(1, 9)}
    batch_sim, batch_log, batch_audit = simulate(
        batch_engine, batch_releases, batch_deadlines,
        [(1, 9, 2, 10, 3, 11, 4, 12)], policy="locked")
    batch_accepts = [row for row in batch_log
                     if row["event"] == "accept" and row["order"] >= 5]
    assert {row["time"] for row in batch_accepts} == {21.0}
    assert batch_audit["delivered"] == list(range(1, 9))
    assert all(row["candidate_count"] == 0
               for row in batch_sim.commitment_decisions
               if row["time"] == 20.0)

    # 4. Two individually feasible tight requests compete for the same last
    # chance.  The frozen critical ordering commits one, then recomputes and
    # leaves the now-infeasible request pending until its deadline rejection.
    conflict_engine = tiny_engine(order_count=6)
    conflict_engine.s["time_windows"][0] = [1.0, 2.0]
    conflict_engine.s["loc"][4] = (5.0, 0.0)
    conflict_engine.s["loc"][10] = (6.0, 0.0)
    conflict_engine.s["loc"][5] = (-5.0, 0.0)
    conflict_engine.s["loc"][11] = (-6.0, 0.0)
    conflict_engine.s["time_windows"][4] = [0.0, 0.1]
    conflict_engine.s["time_windows"][5] = [0.0, 0.1]
    xy = [conflict_engine.s["depot"], *conflict_engine.s["loc"]]
    conflict_engine.distance = [[math.dist(a, b) for b in xy] for a in xy]
    conflict_releases = {order: 0.0 for order in range(1, 7)}
    conflict_deadlines = {order: (0.0 if order <= 4 else 30.0)
                          for order in range(1, 7)}
    conflict_sim, conflict_log, conflict_audit = simulate(
        conflict_engine, conflict_releases, conflict_deadlines,
        [(1, 7, 2, 8, 3, 9, 4, 10)])
    dynamic_accepted = [row["order"] for row in conflict_log
                        if row["event"] == "accept" and not row.get("initial")]
    dynamic_rejected = [row["order"] for row in conflict_log
                        if row["event"] == "reject"]
    first_conflict = conflict_sim.commitment_decisions[0]
    second_conflict = conflict_sim.commitment_decisions[1]
    assert len(dynamic_accepted) == len(dynamic_rejected) == 1
    assert set(dynamic_accepted + dynamic_rejected) == {5, 6}
    assert first_conflict["action"] == "accept_last_chance"
    assert second_conflict["round"] == 1
    assert second_conflict["candidate_count"] == 0

    # 5. A lone depot request can never satisfy hard four.  It remains pending
    # and is rejected exactly at its deadline.
    reject_engine = tiny_engine()
    reject_releases = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0, 5: 100.0}
    reject_deadlines = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0, 5: 101.0}
    reject_sim, reject_log, reject_audit = simulate(
        reject_engine, reject_releases, reject_deadlines,
        [(1, 6, 2, 7, 3, 8, 4, 9)])
    rejected = next(row for row in reject_log
                    if row["event"] == "reject" and row["order"] == 5)
    reject_evidence = [row for row in reject_sim.commitment_decisions
                       if row["order"] == 5][-1]
    assert rejected["time"] == 101.0
    assert reject_evidence["action"] == "deadline_no_candidate"

    # Independent physical and mechanism tamper checks.
    altered_log = [dict(row) for row in last_log]
    next(row for row in altered_log
         if row["event"] == "accept" and row["order"] == 5)["time"] = 31.0
    try:
        audit_dynamic_log(
            last_engine, last_releases, altered_log, vehicle_count=1,
            minimum_orders=4, turnaround=5.0,
            answer_deadlines=last_deadlines)
    except ValueError:
        physical_tamper_rejected = True
    else:
        raise AssertionError("physical auditor accepted late commitment")
    altered_evidence = [dict(row) for row in last_sim.commitment_decisions]
    altered_evidence[0]["surviving_count"] = 1
    try:
        verify_decision_evidence(altered_evidence)
    except ValueError:
        mechanism_tamper_rejected = True
    else:
        raise AssertionError("mechanism verifier accepted false last chance")

    report = dict(
        status="passed", cases=5,
        last_chance=dict(audit=last_audit, accept_time=last_accept["time"],
                         evidence=last_evidence),
        survives_to_deadline=dict(
            audit=survive_audit, accept_time=survive_accept["time"],
            assessments=len(survive_rows)),
        return_reappearance=dict(
            audit=batch_audit,
            accept_times=sorted({row["time"] for row in batch_accepts})),
        critical_conflict=dict(
            audit=conflict_audit, accepted=dynamic_accepted,
            rejected=dynamic_rejected, first=first_conflict,
            recomputed=second_conflict),
        deadline_rejection=dict(
            audit=reject_audit, reject_time=rejected["time"],
            evidence=reject_evidence),
        tamper_checks=dict(
            physical_late_acceptance=physical_tamper_rejected,
            false_survival_count=mechanism_tamper_rejected))
    path = HERE / "dynamic_commitment_survival_cases_v1.json"
    (Path('/Users/researcher/Downloads/project-vrp-v6-4-main/experiments/dynamic_calibrated_20261212/logs')/Path(path).name).write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
