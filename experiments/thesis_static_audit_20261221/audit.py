"""Run from repository root with /opt/anaconda3/bin/python3 -B."""

import sys, json, hashlib
from pathlib import Path
import torch
import numpy as np
import pandas as pd

E = Path("experiments")
S = E / "evaluation_alignment_20261103/snapshot"
sys.path[:0] = [str(S), str(E / "model_audit_20261212")]
from problem_mcvrptw_v2 import MCVRPPDTWDataset
from audit_static import arrays, load, replay, check

torch.set_num_threads(1)


def read(p):
    return json.loads(p.read_text())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


A = E / "action_ranking_20261202/formal"
records = []
for n, hashes in [
    (50, read(A / "protocol.json")["models"]),
    (
        100,
        read(E / "lazy_v4_same_machine_timing_20261116/PROTOCOL.json")[
            "checkpoint_sha256"
        ],
    ),
]:
    for seed, h in hashes.items():
        (path,) = Path(".").glob(
            (
                f"artifacts/ablation_final*/raw/*/formal_learned_{seed}"
                if n == 50
                else f"experiments/drl_canonical_audit_20261115/remote_evidence/lazy_transfer_formal*/drl*/seed_{seed}"
            )
            + "/outputs/*/model_best.pt"
        )
        assert sha(path) == h
        c = torch.load(path, map_location="cpu", weights_only=False)
        a = c["args"]
        assert a["seed"] == int(seed) and a["graph_size"] == n
        assert all(torch.isfinite(t).all() for t in c["model_state_dict"].values())
        log = read(path.with_name("training_log.json"))
        v = log["val"]
        assert len(v) == len(log["train"]) == a["n_epochs"]
        assert c["selection_rule"] == "business_first"
        best = max(
            v,
            key=lambda r: (r["business_clean"], r["service_rate"], -r["avg_objective"]),
        )
        assert (
            best["epoch"] == c["epoch"]
            and best["service_rate"] == c["results"]["service_rate"]
        )
        if n == 50:
            hashes50 = read(path.parents[2] / "manifest.json")["sha256"]
            assert all(sha(S / k) == val for k, val in hashes50.items())
        records.append(
            dict(
                path=str(path),
                sha256=h,
                epoch=c["epoch"],
                val_rates=[r["service_rate"] for r in v],
                clean=[r["business_clean"] for r in v],
                profile=c["normalization_profile"],
                args={
                    k: t
                    for k, t in a.items()
                    if k.startswith("alpha_")
                    or k
                    in "seed lr batch_size pomo_size baseline_mode epoch_size val_size graph_size canonical_validation_seed transfer_source_checkpoint_sha256 cost_semantics_version reject_init_bias reject_warmup_epochs".split()
                },
            )
        )
        print(
            n,
            seed,
            c["epoch"],
            best["service_rate"],
            v[-1]["service_rate"],
            a["lr"],
            best["business_clean"],
        )

road = read(E / "shenzhen_real_road_20261112/road_native_model_lock_v1.json")["models"]
for model in road:
    assert sha(Path(model["checkpoint"])) == model["checkpoint_sha256"]
    proto = Path(model["training_protocol"])
    assert sha(proto) == model["training_protocol_sha256"]
    cfg = read(proto)
    assert (
        cfg["initial_checkpoint_sha256"]
        == read(A / "protocol.json")["models"][str(model["initial_model_seed"])]
    )
    assert not set(cfg["training_indices"]) & set(cfg["validation_indices"])
    print(
        "road",
        model["initial_model_seed"],
        len(cfg["training_indices"]),
        len(cfg["validation_indices"]),
        model["checkpoint_epoch"],
    )
source = read(E / "drl_canonical_audit_20261115/FORMAL_LAZY_V4_TRANSFER_PROTOCOL.json")[
    "fixed_source"
]
assert sha(Path(source["path"])) == source["sha256"]
assert all(
    m["args"]["transfer_source_checkpoint_sha256"] == source["sha256"]
    for m in records[3:]
)


def fingerprints(m):
    return {
        hashlib.sha256(
            b"".join(x[k].numpy().tobytes() for k in sorted(x) if torch.is_tensor(x[k]))
        ).hexdigest()
        for x in MCVRPPDTWDataset(num_samples=m, graph_size=50, seed=1234).data
    }


overlap = len(fingerprints(256) & fingerprints(500))
print("default regeneration overlap", overlap)
(p,) = Path("deliverables").glob("学位*/第三章复核/共同场景结果.json")
z = read(p)
assert z["case_sha256"] == sha(A / "cases.pt")
cases = list(map(arrays, load(A / "cases.pt")))
rows = []
for x in z["rows"]:
    scene = x["scene"]
    for stage in ("initial", "final"):
        y, pax, goods, *_ = replay(cases[scene], x[stage + "_routes"])
        check(y, x[stage])
        rows.append(
            dict(
                scene=scene,
                arm=x["arm"].split("_")[0],
                stage=stage,
                passenger=len(pax),
                cargo=len(goods),
                G=y["objective"] - y["reject_penalty"],
                **y,
            )
        )
df = pd.DataFrame(rows)
assert len(df) == 320
rng = np.random.default_rng(261221)
idx = rng.integers(32, size=(20000, 32))
pairs = {}
metrics = [
    "passenger",
    "cargo",
    "completed",
    "G",
    "objective",
    "vehicles",
    "energy",
    "cargo_delay_cost",
]
for stage, g in df.groupby("stage"):
    m = g.groupby(["arm", "scene"])[metrics].mean()
    print(stage, m.groupby(level=0).mean().to_string())
    for arm in ["nearest", "insertion"]:
        delta = m.loc["trained"] - m.loc[arm]
        assert len(delta) == 32 and not delta.isna().any().any()
        ci = np.quantile(delta.to_numpy()[idx].mean(axis=1), [0.025, 0.975], axis=0)
        result = pd.DataFrame(
            dict(
                mean=delta.mean(), low=ci[0], high=ci[1], negative=(delta < -1e-8).sum()
            )
        )
        pairs[stage + "_" + arm] = result.to_dict("index")
        print(arm, result.iloc[:3].to_string())
payload = json.dumps(
    dict(
        road=road,
        source100=source,
        models=records,
        overlap=overlap,
        source=str(p),
        sha256=sha(p),
        case_sha256=z["case_sha256"],
        means=df.groupby(["stage", "arm"])[metrics]
        .mean()
        .reset_index()
        .to_dict("records"),
        pairs=pairs,
    ),
    indent=2,
)
if len(sys.argv) > 1:
    with open(sys.argv[1], "x") as out:
        print(payload, file=out)
else:
    print(payload)
