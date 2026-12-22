"""Run from project root with Python and CPU PyTorch."""
import hashlib
import json
import sys
import time
from pathlib import Path
import torch

root = Path(__file__).resolve().parents[3]
for path in ["experiments/hard4_lns_20261106", "experiments/shenzhen_real_road_20261112"]:
    sys.path.insert(0, str(root / path))
from route_engine import RouteEngine, split_actions
from search import solve
from greedy_hard4 import make_start

base = root / "experiments/action_ranking_20261202/formal"
protocol = json.loads((base / "protocol.json").read_text())
source = base / "cases.pt"
cases = torch.load(source, weights_only=False, map_location="cpu")
torch.set_num_threads(1)
rows = []
for index, case in enumerate(cases):
    archive = json.loads((base / f"scene_{index:03}.json").read_text())
    def engine():
        return RouteEngine(case, protocol["config"], protocol["profile"])
    for arm in ["nearest_1234", "insertion", "trained_1234", "trained_4321", "trained_8765"]:
        if arm == "insertion":
            start = time.perf_counter()
            routes = make_start(engine())
            seconds = time.perf_counter() - start
        else:
            routes = split_actions(archive[arm]["initial"]["actions"], 50)
            seconds = archive[arm]["seconds"]
        initial = engine().cost(routes)
        assert initial is not None
        if arm != "insertion":
            assert abs(initial["objective"] - archive[arm]["initial"]["objective"]) < 1e-6
        run = solve(engine(), routes, seed=1234, seconds=0.5, max_iterations=1000)
        final = engine().cost(run["routes"])
        assert final is not None and final["objective"] <= initial["objective"] + 1e-8
        rows.append(dict(scene=index, arm=arm, initial=initial, final=final, initial_routes=routes,
                         final_routes=run["routes"], construction_seconds=seconds, search_seconds=run["seconds"]))
out = Path(__file__).with_name("共同场景结果.json")
out.write_text(json.dumps(dict(case_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
    protocol="experiments/action_ranking_20261202/formal/protocol.json", seed=1234, seconds=0.5,
    samples=len(cases), rows=rows), ensure_ascii=False))
