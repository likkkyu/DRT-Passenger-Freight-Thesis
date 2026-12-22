"""Independent road confirmation. Scene zero is for warm-up only."""
from pathlib import Path
import json
import random
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "drt_energy_20261202"))
from equal_time import (DEFAULT_PLAN, DEFAULT_POOL, ROOT, Config, MODEL_KEYS, STATE_KWARGS,
                        build_model, default_collate, digest, make_start, read, solve,
                        split_actions, torch, MCVRPPDTW, RoadRouteEngine, audit_routes)


def construct(sample, engine, arm, models):
    if arm not in models:
        return make_start(engine, priority=arm)
    batch = default_collate([{key: sample[key] for key in MODEL_KEYS}])
    with torch.no_grad():
        _, _, seq = models[arm](batch, return_pi=True, state_kwargs=STATE_KWARGS)
    cleaned, _ = MCVRPPDTW._sanitize_underfilled_dispatches(seq, 50)
    return split_actions(cleaned[0].tolist(), 50)


def main():
    torch.set_num_threads(1)
    data = torch.load(HERE/"road.pt", weights_only=True)["data"]
    assert len(data) == 33 and digest(HERE/"road.pt") == read(HERE/"road.json")["sha256"]
    plan = read(DEFAULT_PLAN)
    cfg, profile = plan["physical_config"], plan["normalization_profile"]
    Config.set_normalization_profile(50, profile)
    lock = read(DEFAULT_POOL.parent/"road_native_model_lock_v1.json")
    models = {}
    for spec in lock["models"]:
        path = ROOT/spec["checkpoint"]
        assert digest(path) == spec["checkpoint_sha256"]
        ck = torch.load(path, map_location="cpu", weights_only=False)
        model = build_model(ck)
        model.load_state_dict(ck["model_state_dict"])
        model.eval()
        model.set_decode_type("greedy")
        models[str(spec["initial_model_seed"])] = model
    arms = [*models, "deadline", "passenger", "slack"]
    budget = 3.
    protocol = dict(arms=arms, budget=budget, source=digest(Path(__file__)), lock=lock,
                    priority_source=digest(DEFAULT_POOL.parent/"greedy_hard4.py"),
                    scenarios=digest(HERE/"road.pt"), cfg=cfg, profile=profile,
                    primary="mean pickup delay difference on common served passengers, three models averaged within scene vs deadline",
                    draws=20000, seed=26120787)
    out = HERE/"road_results"
    out.mkdir(exist_ok=True)
    specfile = out/"protocol.json"
    payload = json.dumps(protocol, indent=2)
    if specfile.exists():
        assert specfile.read_text() == payload
    else:
        specfile.write_text(payload)
    for arm in arms:
        construct(data[0], RoadRouteEngine(data[0], cfg, profile, vehicles=9), arm, models)
    for index, sample in enumerate(data[1:], 1):
        path = out/f"scene_{index:03}.json"
        if path.exists():
            continue
        order = arms.copy()
        random.Random(26120787+index).shuffle(order)
        rows = {}
        for arm in order:
            start = time.monotonic()
            engine = RoadRouteEngine(sample, cfg, profile, vehicles=9)
            initial = construct(sample, engine, arm, models)
            elapsed = time.monotonic()-start
            final = initial if elapsed <= budget else []
            if budget-elapsed > .05:
                candidate = solve(engine, initial, 1234, budget-elapsed-.025, 1000)
                if time.monotonic()-start <= budget:
                    final = candidate["routes"]
            wall = time.monotonic()-start
            record = dict(seconds=elapsed, wall=wall)
            for stage, routes in (("initial",initial), ("final",final)):
                audit = audit_routes(sample, routes, cfg, vehicles=9)
                cost = engine.cost(routes)
                assert audit["valid"] and audit["completed"] == cost["completed"]
                record[stage] = dict(routes=routes, cost=cost)
            rows[arm] = record
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows, allow_nan=False))
        tmp.replace(path)
        print(index, flush=True)


if __name__ == "__main__":
    main()
