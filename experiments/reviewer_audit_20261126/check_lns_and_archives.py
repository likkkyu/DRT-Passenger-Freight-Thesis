"""Recompute archived results and exercise LNS boundary conditions without Torch."""
import hashlib
import json
import random
import statistics
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
EX = ROOT / "experiments"
STATIC = EX / "audit_v2_20261126"
sys.path[:0] = [str(STATIC), str(EX / "hard4_lns_20261106"), str(EX / "shenzhen_real_road_20261112")]
from road_route_engine import RoadRouteEngine
from route_engine import RouteEngine, split_actions
from search import SearchTimeout, solve
from test_validated_audit import fixture
from validated_audit import audit_routes


def read(p):
    return json.loads(p.read_text())


def rows(d):
    return [read(p) for p in sorted(d.glob("instance_*.json"))]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ci(values):
    rng = random.Random(20261126)
    means = sorted(statistics.mean(rng.choices(values, k=len(values))) for _ in range(20_000))
    return [means[500], means[19499]]


def equal_budget(n):
    folder = STATIC / f"equal_budget_formal_n{n}"
    run = rows(folder)
    p = read(folder / "protocol.json")
    assert sorted(r["instance"] for r in run) == sorted(p["indices"])
    assert not p["pilot"]
    assert all(set(r["methods"]) == {"insertion", *p["model_sha256"]} for r in run)
    all_methods = [m for r in run for m in r["methods"].values()]
    assert all(m["timely"] and 0 <= m["chosen_seconds"] <= p["deadline_seconds"] for m in all_methods)
    assert all(not m[key]["violations"] and not m[key]["unfulfilled"] and
               m[key]["completed"] + m[key]["rejected"] == n
               for m in all_methods for key in ("raw_audit", "audit"))
    assert all(m["cost"]["completed"] == m["audit"]["completed"] for m in all_methods)
    output = {"instances": len(run), "budget_s": p["deadline_seconds"],
              "audited_archive_records": len(all_methods) * 2, "groups": {}}
    for label in ("insertion", "neural"):
        group = [m for r in run for k, m in r["methods"].items() if (k == "insertion") == (label == "insertion")]
        delta = [m["audit"]["completed"] - m["raw_audit"]["completed"] for m in group]
        output["groups"][label] = {
            "model_instance_rows": len(group),
            "raw_service_pct": statistics.mean(m["raw_audit"]["completed"] * 100 / n for m in group),
            "final_service_pct": statistics.mean(m["audit"]["completed"] * 100 / n for m in group),
            "mean_raw_s": statistics.mean(m["raw_seconds"] for m in group),
            "mean_chosen_s": statistics.mean(m["chosen_seconds"] for m in group),
            "mean_completed_search_iterations": statistics.mean(m["iterations"] for m in group),
            "improved_tied_declined_service_rows": [sum(d > 0 for d in delta), sum(d == 0 for d in delta), sum(d < 0 for d in delta)],
            "mean_final_J": statistics.mean(m["cost"]["objective"] for m in group),
        }
    diff = [statistics.mean(m["audit"]["completed"] for k, m in r["methods"].items() if k != "insertion")
            - r["methods"]["insertion"]["audit"]["completed"] for r in run]
    jdiff = [statistics.mean(m["cost"]["objective"] for k, m in r["methods"].items() if k != "insertion")
             - r["methods"]["insertion"]["cost"]["objective"] for r in run]
    scale = [x * 100 / n for x in diff]
    output["paired_neural_minus_insertion_service_pp"] = [statistics.mean(scale), ci(scale)]
    output["paired_neural_minus_insertion_J"] = [statistics.mean(jdiff), ci(jdiff)]
    output["paired_neural_J_win_tie_loss"] = [sum(x < -1e-8 for x in jdiff), sum(abs(x) <= 1e-8 for x in jdiff),
                                              sum(x > 1e-8 for x in jdiff)]
    output["protocol_sha256"] = digest(folder / "protocol.json")
    output["source_files_mismatching_current_worktree"] = [name for name, value in p["source_sha256"].items()
                                                          if not (ROOT / name).exists() or digest(ROOT / name) != value]
    return output


def boundaries():
    s, _, positive = fixture()
    policy = read(EX / "shenzhen_real_road_20261112/formal_p1_v1/plan.json")
    cfg, profile = policy["physical_config"], policy["normalization_profile"]
    routes = split_actions(positive, 4)
    engine = RouteEngine(s, cfg, profile)
    assert engine.cost(routes)["completed"] == 4
    end = solve(engine, [], seconds=1., max_iterations=1)
    assert end["iterations"] == 1 and end["cost"]["completed"] == 4
    with patch("search.repair", side_effect=SearchTimeout):
        expired = solve(engine, [], seconds=1., max_iterations=1)
    assert expired["cost"]["completed"] == expired["iterations"] == 0
    assert expired["partial_last_iteration_discarded"]
    road = dict(s, road_distance_matrix_km=[[0.]*9 for _ in range(9)],
                road_travel_time_matrix_hours=[[0.]*9 for _ in range(9)])
    euclidean_zero = RouteEngine(s, cfg, profile, vehicles=0)
    road_zero = RoadRouteEngine(road, cfg, profile, vehicles=0)
    assert all(engine.cost(routes) is None and engine.cost([])["completed"] == 0
               for engine in (euclidean_zero, road_zero))
    assert all(solve(engine, [], seconds=1., max_iterations=1)["iterations"] == 0
               for engine in (euclidean_zero, road_zero))
    assert audit_routes(road, [], cfg, vehicles=0)["valid"]
    caps = {"euclidean_solver_effective_cap": euclidean_zero.k,
            "road_solver_effective_cap": road_zero.k,
            "road_independent_audit_valid_for_one_route_at_zero_cap": audit_routes(road, routes, cfg, vehicles=0)["valid"]}
    assert caps == {"euclidean_solver_effective_cap": 0, "road_solver_effective_cap": 0,
                    "road_independent_audit_valid_for_one_route_at_zero_cap": False}
    return {"known_feasible_orders": 4, "completed_from_all_reject_initial": end["cost"]["completed"],
            "completed_iterations_from_all_reject_initial": end["iterations"], "zero_cap": caps}


def carbon():
    run = rows(EX / "shenzhen_low_carbon_20261119/matched_formal_20261126")
    assert len(run) == 128
    assert all(r["matched"]["separated"]["accepted"] == r["matched"]["shared"]["accepted"] for r in run)
    assert all(m["audit"]["valid"] for r in run for arm in ("all_requests", "matched") for m in r[arm].values())
    diffs = [r["matched"]["shared"]["cost"]["energy"] - r["matched"]["separated"]["cost"]["energy"] for r in run]
    return {"instances": len(run), "mean_energy_field_delta": statistics.mean(diffs),
            "lower_tied_higher": [sum(d < -1e-8 for d in diffs), sum(abs(d) <= 1e-8 for d in diffs),
                                  sum(d > 1e-8 for d in diffs)]}


def road():
    run = rows(EX / "real_demand_calibration_20261126/formal_static")
    neural = [v for r in run for k, v in r["static"].items() if k != "insertion"]
    n = len(neural)
    assert len(run) == 32 and n == 96
    assert all(v["available"] and v["raw_audit"]["valid"] and v["final_audit"]["valid"] for r in run for v in r["static"].values())
    return {"cases":len(run), "neural_model_instances":n,
            "neural_rows_with_sanitizer_declines":sum(v["forced_underfilled_declines"]>0 for v in neural),
            "total_sanitizer_declines":sum(v["forced_underfilled_declines"] for v in neural)}


if __name__ == "__main__":
    print(json.dumps({"git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                      "equal_budget": {n:equal_budget(n) for n in (50,100)}, "boundaries":boundaries(),
                      "matched_carbon":carbon(), "demand_proxy":road()}, indent=2, allow_nan=False))
