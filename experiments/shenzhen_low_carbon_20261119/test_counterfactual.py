from __future__ import annotations

import sys
from pathlib import Path

import torch


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ROAD_DIR = ROOT / "experiments" / "shenzhen_real_road_20261112"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROAD_DIR))

from road_route_engine import RoadRouteEngine
from run_counterfactual import DEFAULT_PLAN, DEFAULT_POOL, split_by_type


def main() -> None:
    import json

    frozen = torch.load(DEFAULT_POOL, map_location="cpu", weights_only=True)
    plan = json.loads(DEFAULT_PLAN.read_text())
    sample = frozen["data"][0]
    passenger, cargo, counts = split_by_type(sample)
    assert counts["passenger_orders"] + counts["cargo_orders"] == 50
    for subset, expected_type in ((passenger, 1.0), (cargo, 0.0)):
        n = int(subset["n_orders"].item())
        assert subset["loc"].shape == (2 * n, 2)
        assert subset["road_distance_matrix_km"].shape == (2 * n + 1, 2 * n + 1)
        assert all(float(value) == expected_type for value in subset["node_type"][:n])
        engine = RoadRouteEngine(subset, plan["physical_config"], plan["normalization_profile"])
        assert engine.n == n
    print({"status": "passed", **counts})


if __name__ == "__main__":
    main()

