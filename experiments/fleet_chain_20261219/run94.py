"""Transfer the five locked duty-chain rules to other archived feasible road scenarios."""

import chain as c
from schedule import HERE
import gzip, json, time, sys
from multiprocessing import Pool

items = json.loads((HERE.parent / "wtc_guard_20261214/fixed.json").read_text())
assert len(items) == 128 and sorted(x["scene"] for x in items if x["bad"]) == [44, 119]
ok = [x for x in items if not x["bad"] and x["group"] == "check"]
assert len(ok) == 94 and set(x["scene"] for x in ok).isdisjoint(c.plan)
c.sim.scenes = ok
for x in ok:
    c.sim.plans[x["scene"], "buffer"] = x["buffer"]


def derive(x):
    dep = []
    ret = []
    _, tt, _, w = c.sim.setup(x)
    for route in x["buffer"]:
        t = float(max(0.0, w[route[0], 0] - tt[0, route[0]]))
        dep.append(t)
        old = 0
        for v in route:
            t = max(w[v, 0], t + tt[old, v]) + 3
            old = v
        ret.append(float(t + tt[old, 0]))
    n = len(dep)
    prev = [-1] * n
    unit = [-1] * n
    limits = [None] * n
    chains = []
    for k in sorted(range(n), key=lambda j: (dep[j], j)):
        candidates = [
            (ret[rs[-1]] + 5, j)
            for j, rs in enumerate(chains)
            if ret[rs[-1]] + 5 <= dep[k]
        ]
        if candidates:
            _, u = min(candidates)
            prev[k] = chains[u][-1]
            limits[prev[k]] = dep[k]
        else:
            u = len(chains)
            chains.append([])
        unit[k] = u
        chains[u].append(k)
    return dict(
        unit=unit,
        prev=prev,
        planned=dep,
        finish=ret,
        chains=chains,
        limits=limits,
        fleet=len(chains),
    )


if "prepare" in sys.argv and __name__ == "__main__":
    mapped = {x["scene"]: derive(x) for x in ok}
    for x in items:
        if x["group"] == "dev":
            ref = c.plan[x["scene"]]
            q = derive(x)
            for k in ["prev", "unit", "chains", "fleet"]:
                assert ref[k] == q[k]
            assert max(abs(a - b) for a, b in zip(q["finish"], ref["finish"])) < 1e-6
    print(
        len(mapped),
        sum(v["fleet"] for v in mapped.values()),
        sum(v["fleet"] < len(v["prev"]) for v in mapped.values()),
        sum(len(v["prev"]) for v in mapped.values()),
    )
    (HERE / "duties94.json").write_text(json.dumps(mapped, indent=2))
    sys.exit(0)
c.plan = {
    int(k): v for k, v in json.loads((HERE / "duties94.json").read_text()).items()
}


def run(job):
    i, j = job
    path = HERE / "raw94" / f"{i:03}_{j:02}.json.gz"
    if path.exists():
        a = json.load(gzip.open(path))
        assert len(a) == 5 and all((x["i"], x["rep"]) == job for x in a)
        return "existing"
    a = [c.run_one(i, j, *z) for z in c.ARMS]
    tmp = path.with_suffix(".partial")
    with gzip.open(tmp, "wt", compresslevel=5) as f:
        json.dump(a, f, separators=(",", ":"), allow_nan=False)
    tmp.replace(path)
    return "new"


if __name__ == "__main__":
    todo = [
        (i, j)
        for i in sorted(
            c.plan, key=lambda u: c.plan[u]["fleet"] - len(c.plan[u]["unit"])
        )
        for j in range(30)
    ]
    if "test" in sys.argv:
        for i, j in [todo[0], todo[35], todo[-1]]:
            for z in c.ARMS:
                assert c.run_one(i, j, *z) == c.run_one(i, j, *z, False)
            print(i, j, "ok")
    else:
        t = time.monotonic()
        with Pool(4) as pool:
            for n, v in enumerate(pool.imap_unordered(run, todo), 1):
                if n == 1 or n % 200 == 0 or n == len(todo):
                    print(n, v, round(time.monotonic() - t, 2), flush=True)
