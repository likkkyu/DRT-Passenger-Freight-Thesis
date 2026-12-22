"""One intervention per checkpoint and scene, with nearest-feasible continuation."""
import json
import argparse
from run import HERE, setup, sha, audit, audit_config, RouteEngine, split_actions, default_collate, torch


@torch.no_grad()
def decode(model, sample, kwargs, intervene, conflict=False):
    from completion_guard import STATS
    coords = torch.cat([sample["depot"].reshape(1, 2), sample["loc"]])
    distances = torch.cdist(coords, coords)
    original = model._select_node
    selected = []
    pivot = None
    current = 0

    types = sample["node_type"].flatten().tolist()
    opportunities = []

    def choose(scores, mask):
        nonlocal current, pivot
        valid = (~mask[0]).nonzero().flatten().tolist()
        service = [j for j in valid if 0 < j < len(coords)]
        action = min(service, key=lambda j: (float(distances[current, j]), j)) if service else min(valid)
        if conflict and not opportunities:
            has_drop = any(j > 50 and types[j-51] == 1 for j in service)
            has_pick = any(j <= 50 and types[j-1] != 1 for j in service)
            if has_drop and has_pick:
                opportunities.append((len(selected), service))
        eligible = not conflict or (opportunities and opportunities[0][0] == len(selected))
        if intervene and pivot is None and eligible:
            learned = original(scores, mask).item()
            if learned != action:
                pivot = len(selected)
                action = learned
        selected.append(action)
        if action < len(coords):
            current = action
        return torch.tensor([action])

    model._select_node = choose
    try:
        for key in STATS:
            STATS[key] = 0
        cost, ll, pi = model(default_collate([sample]), return_pi=True, state_kwargs=kwargs)
        assert torch.isfinite(cost).all() and torch.isfinite(ll).all()
        assert not STATS["failed_recoveries"] and selected == pi[0].tolist()
        return selected, pivot, opportunities
    finally:
        model._select_node = original


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--conflict", action="store_true")
    conflict = parser.parse_args().conflict
    torch.set_num_threads(1)
    _, config, profile, specs, clear, kwargs, _ = setup(50)
    from problem_mcvrptw_v2 import MCVRPPDTWDataset
    from evaluate_model import build_model_from_checkpoint
    models = {}
    for seed, path, digest in specs:
        assert sha(path) == digest
        ck = torch.load(path, weights_only=False, map_location="cpu")
        model = build_model_from_checkpoint(ck, torch.device("cpu"))
        model.load_state_dict(ck["model_state_dict"])
        model.eval()
        model.set_decode_type("greedy")
        models[str(seed)] = model
    out = HERE / ("conflict" if conflict else "first_choice")
    out.mkdir(exist_ok=True)
    plan = dict(seed=261207651 if conflict else 261207641, cases=32, primary="paired mean J difference including ties",
                continuation="nearest feasible", models={str(s):h for s,_,h in specs},
                source=sha(HERE/"first_choice.py"), config=config, kwargs=kwargs, profile=profile)
    if conflict:
        plan["state"] = "first simultaneous passenger drop and cargo pickup eligibility, ties retained"
    protocol = out/"protocol.json"
    payload = json.dumps(plan, indent=2)
    if protocol.exists():
        saved = json.loads(protocol.read_text())
        if not conflict and saved["source"] == sha(out/"source.py.txt"):
            plan["source"] = saved["source"]
        assert json.loads(json.dumps(plan)) == saved
    else:
        protocol.write_text(payload)
    data = MCVRPPDTWDataset(num_samples=32, graph_size=50, seed=plan["seed"])
    for i, sample in enumerate(data):
        target = out/f"scene_{i:03}.json"
        if target.exists():
            continue
        engine = RouteEngine(sample, config, profile)
        rows = {}
        for label, model in [("nearest", next(iter(models.values()))), *models.items()]:
            clear()
            actions, pivot, opportunities = decode(model, sample, kwargs, label != "nearest", conflict)
            if label != "nearest":
                base = rows["nearest"]["actions"]
                assert (actions == base if pivot is None else
                        actions[:pivot] == base[:pivot] and actions[pivot] != base[pivot])
            check = audit(sample, actions, audit_config(config, 50))
            assert not check["violations"] and not check["unfulfilled"]
            metrics = engine.cost(split_actions(actions, 50))
            assert metrics["completed"] == check["completed"]
            rows[label] = dict(actions=actions, pivot=pivot, **metrics)
            if conflict:
                rows[label]["opportunities"] = opportunities
                assert opportunities == rows["nearest"]["opportunities"]
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows, allow_nan=False))
        tmp.replace(target)
        print(i, flush=True)


if __name__ == "__main__":
    main()
