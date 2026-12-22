"""Post-hoc positive SCIP witnesses for unresolved one-vehicle N=8 layers."""

import hashlib
import json
import signal
import sys
import time
from pathlib import Path

import torch

from audit_joint import audit as audit_offline
from fleet_timing import minimum_fleet
from paired_fleet_study import C, PROFILE, ROOT
from run_dynamic_perfect_information_preflight import (release_protocol,
                                                       serializable_chains)
from threshold_model import ThresholdEngine, trip_spec


HERE = Path(__file__).resolve().parent
VALIDATION = HERE / "dynamic_perfect_information_validation_v1"
OUT = HERE / "dynamic_perfect_information_cap1_resolution_v1"
PROTOCOL = HERE / "dynamic_perfect_information_cap1_resolution_protocol_20261110.md"
UNRESOLVED = (0, 5, 7, 8, 9, 10, 14, 15)

sys.path.insert(0, str(ROOT / "experiments/hard4_confirmation_20261106"))
from common import Config
from scip_boundary_v2 import BoundarySafeSCIP

from dynamic_perfect_information import release_adjusted_sample


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    OUT.mkdir()
    cases = VALIDATION / "cases.pt"
    exact_rows_path = VALIDATION / "exact_rows.jsonl"
    exact_rows = [json.loads(line) for line in
                  exact_rows_path.read_text().splitlines()]
    observed = tuple(sorted(
        row["instance"] for row in exact_rows
        if row["cap"] == 1 and row["status"] == "unresolved"))
    if observed != UNRESOLVED:
        raise ValueError(f"frozen unresolved set changed: {observed}")
    sources = [Path(__file__), PROTOCOL,
               HERE / "dynamic_perfect_information.py",
               HERE / "threshold_model.py", HERE / "fleet_timing.py",
               HERE / "audit_joint.py",
               ROOT / "experiments/hard4_confirmation_20261106/scip_boundary_v2.py",
               ROOT / "experiments/min_dispatch_hard_20261106/strict_scip.py",
               ROOT / "experiments/mip_scip_20261106/scip_selective.py"]
    run_protocol = dict(
        scope="post-hoc positive single-trip witnesses",
        validation_cases_sha256=sha(cases),
        validation_exact_rows_sha256=sha(exact_rows_path),
        unresolved_instances=list(UNRESOLVED), cap=1, n=8,
        scip_seconds=10, threads=1, seed=1234,
        success=("completed=8 plus original solver audit, reconstructed "
                 "single-trip chain, and independent joint audit"),
        failure_interpretation="unresolved, never infeasible",
        source_sha256={str(path.relative_to(ROOT)): sha(path)
                       for path in sources})
    (OUT / "protocol.json").write_text(json.dumps(run_protocol, indent=2))
    snapshot = OUT / "source_snapshot"
    for path in sources:
        target = snapshot / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
    (OUT / "cases.pt").write_bytes(cases.read_bytes())
    bundle = torch.load(cases, map_location="cpu", weights_only=True)
    Config.set_normalization_profile(8, dict(PROFILE, graph_size=8))
    torch.set_num_threads(1)
    signal.signal(
        signal.SIGALRM,
        lambda *_: (_ for _ in ()).throw(TimeoutError("120-second total cap")))
    signal.alarm(120)
    rows = []
    try:
        for instance in UNRESOLVED:
            sample = bundle["data"][instance]
            releases, latest, reservation = release_protocol(sample, instance)
            adjusted = release_adjusted_sample(sample, releases, C)
            started = time.monotonic()
            solver = BoundarySafeSCIP(
                C, PROFILE, vehicles=1, time_limit=10,
                threads=1, seed=1234, verbose=False)
            solved = solver.solve(adjusted)
            elapsed = time.monotonic() - started
            certified = (solved.get("completed") == 8
                         and solved.get("actions") is not None
                         and solved.get("original_instance_audit", {}).get(
                             "completed") == 8)
            row = dict(
                instance=instance, solver_status=solved["status"],
                solver_completed=solved.get("completed"),
                solve_pipeline_seconds=elapsed,
                primal_bound=solved.get("primal_bound"),
                dual_bound=solved.get("dual_bound"), gap=solved.get("gap"),
                status=("optimal_ceiling_certified" if certified
                        else "unresolved"),
                releases=releases, reservation_orders=reservation)
            if certified:
                routes = [tuple(route) for route in solved["routes"]]
                if len(routes) != 1:
                    raise AssertionError("one-slot SCIP returned multiple trips")
                engine = ThresholdEngine(
                    adjusted, C, PROFILE, 4, vehicles=1)
                spec = trip_spec(engine, routes[0])
                closing = ((C["OPERATION_END"] - C["OPERATION_START"]) * 60
                           + 60e-4)
                chains = minimum_fleet((spec,), 5.0, closing)
                if chains is None or len(chains) != 1:
                    raise AssertionError("SCIP witness lacks a one-vehicle chain")
                orders, delays = audit_offline(
                    adjusted, C, routes, chains, 1, 5.0, 4)
                if orders != list(range(1, 9)):
                    raise AssertionError("single-trip witness misses an order")
                row.update(
                    completed=8, routes=[list(routes[0])], orders=orders,
                    chains=serializable_chains(chains),
                    lateness_minutes=delays,
                    solver_original_audit=solved["original_instance_audit"])
            rows.append(row)
            print(json.dumps(dict(
                instance=instance, status=row["status"],
                solver_status=row["solver_status"],
                completed=row["solver_completed"], seconds=elapsed)),
                  flush=True)
    except BaseException as exc:
        (OUT / "failure.json").write_text(json.dumps(dict(
            status="failed", error=repr(exc), completed_rows=len(rows)),
            indent=2))
        raise
    finally:
        signal.alarm(0)
    with (OUT / "rows.jsonl").open("x") as handle:
        for row in rows:
            handle.write(json.dumps(row, separators=(",", ":")) + "\n")
    summary = dict(
        status="completed", attempted=len(rows),
        certified=sum(row["status"] == "optimal_ceiling_certified"
                      for row in rows),
        unresolved=sum(row["status"] == "unresolved" for row in rows),
        post_hoc=True, preregistered_validation_recovered=False,
        cases_sha256=sha(OUT / "cases.pt"),
        rows_sha256=sha(OUT / "rows.jsonl"),
        protocol_sha256=sha(OUT / "protocol.json"))
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
