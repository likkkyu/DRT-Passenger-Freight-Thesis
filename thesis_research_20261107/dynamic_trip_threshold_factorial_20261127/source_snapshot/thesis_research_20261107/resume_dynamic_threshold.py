"""Resume the unbudgeted grid without loading PyTorch in workers."""

import argparse
import ast
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import random
import subprocess
import sys
from tempfile import TemporaryDirectory

from run_dynamic_budget_threshold import ROOT, run_case, save, sha


RUNNER = "thesis_research_20261107/run_dynamic_budget_threshold.py"
SCALAR = "experiments/hard4_lns_20261106/route_engine.py"


def scalar_engine():
    sys.path.insert(0, str((ROOT / SCALAR).parent))
    from route_engine import RouteEngine
    return RouteEngine


def evaluate(path, output):
    work = json.loads(path.read_text())
    index, config, profile = work["instance"], work["config"], work["profile"]
    sample = work["sample"]
    releases = {int(i): value for i, value in work["releases"].items()}
    deadlines = {int(i): value for i, value in work["deadlines"].items()}
    engine_type = scalar_engine()
    results = []
    for cap, minimum, label, budget in work["grid"]:
        engine = engine_type(sample, config, profile, vehicles=9)
        results.append(run_case(sample, engine, cap, minimum, releases, deadlines, label, budget))
    target = output / f"synthetic_{index:03d}.json"
    pending = target.with_suffix(".pending")
    save(pending, dict(dataset="synthetic", instance=index, releases=releases,
                       deadlines=deadlines, reservation=work["reservation"], results=results))
    pending.replace(target)


def run_worker(path, output):
    subprocess.run([sys.executable, str(Path(__file__).resolve()), str(output),
                    "--work", str(path)], check=True)
    return int(path.stem)


def case_semantics(path):
    """Extract the frozen arm definitions, outcome replay and case constants."""
    names = {"run_case", "ARMS", "ANSWER", "TURNAROUND"}
    result = {}
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            result[node.name] = ast.dump(node)
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in names:
                result[node.targets[0].id] = ast.dump(node)
    if result.keys() != names:
        raise ValueError("missing frozen case definition")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--work", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    output = args.directory.resolve()
    if args.work is not None:
        evaluate(args.work, output)
        return

    import torch
    from analyze_dynamic_budget_threshold import analyze, verify_row
    from dynamic_pilot import release_protocol
    from threshold_model import ThresholdEngine

    protocol = json.loads((output / "protocol.json").read_text())
    if (protocol["mode"] != "threshold"
            or any(arm[-1] is not None for arm in protocol["threshold_grid"])
            or args.workers < 1):
        raise ValueError("parallel resume is reserved for the unbudgeted threshold grid")
    case_path = output / "cases.pt"
    if sha(case_path) != protocol["paired_case_sha256"]:
        raise ValueError("case file drift")
    for path, expected in protocol["sources_sha256"].items():
        if sha(output / "source_snapshot" / path) != expected:
            raise ValueError(f"frozen source drift: {path}")
        if path != RUNNER and sha(ROOT / path) != expected:
            raise ValueError(f"resume source drift: {path}")
    if case_semantics(ROOT / RUNNER) != case_semantics(output / "source_snapshot" / RUNNER):
        raise ValueError("resume case semantics differ from the frozen run")
    n = protocol["n_by_dataset"]["synthetic"]
    config, profile = protocol["config"], protocol["profile"]
    expected = {tuple(arm) for arm in protocol["threshold_grid"]}
    torch.set_num_threads(1)
    samples = torch.load(case_path, map_location="cpu", weights_only=True)["data"]
    scalar = scalar_engine()
    reused = []
    with TemporaryDirectory(prefix="vrp_threshold_") as tmp:
        missing = []
        for index, sample in enumerate(samples):
            releases, latest, reserved = release_protocol(
                sample, protocol["case_seed"] + index, protocol["dynamic_share"],
                1., *protocol["lead_minutes"])
            deadlines = {i: min(latest[i], release + protocol["answer_minutes"])
                         for i, release in releases.items()}
            plain = {key: val.tolist() if hasattr(val, "tolist") else val
                     for key, val in sample.items()}
            original = ThresholdEngine(sample, config, profile, 4, vehicles=9)
            exported = scalar(plain, config, profile, vehicles=9)
            if original.s != exported.s or original.distance != exported.distance:
                raise ValueError(f"worker numeric input differs for case {index}")
            path = output / f"synthetic_{index:03d}.json"
            if path.exists():
                data = json.loads(path.read_text())
                observed = {(row["cap"], row["minimum"], row["label"], row["budget_seconds"])
                            for row in data["results"]}
                if (data["instance"] != index or len(data["results"]) != len(expected)
                        or observed != expected or data["reservation"] != reserved
                        or data["releases"] != {str(i): value for i, value in releases.items()}
                        or data["deadlines"] != {str(i): value for i, value in deadlines.items()}):
                    raise ValueError(f"invalid reused case {index}")
                for row in data["results"]:
                    verify_row(row, data)
                reused.append(index)
                continue
            grid = list(protocol["threshold_grid"])
            random.Random(protocol["seed_order"] + index).shuffle(grid)
            work = Path(tmp) / f"{index:03d}.json"
            save(work, dict(instance=index, sample=plain, config=config, profile=profile,
                            releases=releases, deadlines=deadlines, reservation=reserved, grid=grid))
            missing.append(work)
        print(f"verified {len(reused)} completed cases, queued {len(missing)}", flush=True)
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            tasks = [pool.submit(run_worker, work, output) for work in missing]
            for done, task in enumerate(as_completed(tasks), 1):
                print(f"validated case {task.result():03d} ({len(reused) + done}/{n})", flush=True)
    save(output / "execution_resume.json", dict(
        resumed_workers=args.workers, inherited_cases=reused,
        resumed_cases=[int(path.stem) for path in missing],
        source_sha256=sha(Path(__file__).resolve()),
        note="Worker inputs match frozen scalar engine inputs and matrices. Wall times are excluded."))
    save(output / "status.json", dict(status="complete", scenarios=n,
                                      trajectories=n * len(expected)))
    save(output / "analysis.json", analyze(output))


if __name__ == "__main__":
    main()
