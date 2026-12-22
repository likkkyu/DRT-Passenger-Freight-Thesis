"""Read-only integrity check of historical experiment files and principal documents."""

from pathlib import Path
import csv, hashlib, json, gzip


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


e = Path("experiments/dynamic_calibrated_20261212")
a = []
for m in ["SHA256SUMS", "input_files.sha256"]:
    for s in (e / m).read_text().splitlines():
        h, n = s.split("  ", 1)
        if (
            n.startswith("deliverables/")
            or not n.endswith((".py", ".json.gz", ".csv", ".cpp", ".pt", ".json"))
            or "/before/" in n
        ):
            continue
        r = sha(Path(n))
        if r != h:
            print("mismatch", n, h, r)
        a.append((n, h, r))
print("checked", len(a), "different", sum(h != r for n, h, r in a))
rows = json.loads(Path("experiments/ch4_factorial_20261211/runs.json").read_text())
sel = [{k: v[k] for k in ["scene", "ref", "cargo"]} for v in rows[::4]]
assert len(sel) == 32
for f in ["ch6_budget_20261213", "promise_floor_20261213"]:
    assert json.loads((e.parent / f / "scene_inputs.json").read_text()) == sel
print("32 scenario/route/cargo snapshots match both archives")
for f in [
    "promise_floor_20261213/runs.csv.gz",
    "trip_supply_20261213/runs.csv.gz",
    "trip_supply_20261213/flexible.csv.gz",
    "dynamic_calibrated_20261212/runs.csv",
    "ch4_factorial_20261211/summary.json",
    "ch4_20261210/joint.json",
]:
    print(f, sha(e.parent / f))
for d in Path("deliverables").glob("学位*/李*文献增补与Word复核稿_20261214.docx"):
    print("reviewed thesis", sha(d))
# Later, separate paper experiment. It does not form part of the thesis results.
import pandas as pd

s = pd.read_csv(e.parent / "wtc_guard_20261214/runs.csv.gz")
v = s[s["mode"] == "check"]
print("Optional, separate follow-up, n=", v.scene.nunique())
print(v.groupby("policy")[["loss", "gain", "both", "cargo"]].sum())
