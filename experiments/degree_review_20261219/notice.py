from pathlib import Path
import os, sys, runpy, csv, gzip, collections, hashlib, json

folder = Path(__file__).resolve().parent
os.chdir("experiments/promise_floor_20261213")
sys.path.insert(0, str(Path.cwd()))
rw = runpy.run_path("run.py", run_name="audit_entry")


def count(d, r):
    return max(sum(d[k] <= t < r[k] + 5 for k in d) for t in d.values())


f = folder
rows = {}
with gzip.open("runs.csv.gz", "rt") as g:
    for v in csv.DictReader(g):
        if v["lead"] == "0" and (v["arm"], int(v["reserve"])) in [
            ("B1", 0),
            ("B2", 10),
            ("B3", 20),
        ]:
            rows[int(v["scene"]), int(v["rep"]), v["arm"], int(v["reserve"])] = v
print("n", len(rows), flush=True)
assert len(rows) == 2880
ans = {}
bad = 0
for (i, j, a, r), row in sorted(rows.items()):
    x = rw["trial"](i, j, a, r, 0)
    h = hashlib.sha256(
        json.dumps(x, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    bad += h != row["run_hash"]
    u = rw["record"](x, 0)[0]
    for v in ("km", "duration", "paxok", "trip", "overtime", "cargo", "both"):
        assert abs(float(row[v]) - u[v]) < 1e-7
    d, ret = [
        {e["trip"]: e["time"] for e in x["log"] if e["event"] == ev}
        for ev in ["trip_start", "return"]
    ]
    assert len(d) == len(ret) == int(row["trip"])
    ans.setdefault((i, j), {})[a] = count(d, ret)
print("hash diff", bad, flush=True)
for a in ["B2", "B3"]:
    print(
        a,
        collections.Counter(z[a] - z["B1"] for z in ans.values()),
        len({i for (i, j), z in ans.items() if z[a] > z["B1"]}),
    )
assert not bad
with (f / "notice.csv").open() as g:
    expected = {
        (int(v["scene"]), int(v["rep"])): [int(v[k]) for k in ("B1", "B2R10", "B3R20")]
        for v in csv.DictReader(g)
    }
assert expected == {p: [z[a] for a in ("B1", "B2", "B3")] for p, z in ans.items()}
