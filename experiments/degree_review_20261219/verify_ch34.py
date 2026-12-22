"""在原项目根目录运行 python -B verify_ch34.py 。仅读取归档、复算，不运行优化。"""

import sys

sys.dont_write_bytecode = True
sys.path.insert(0, "experiments/model_audit_20261212")
from audit_static import *

torch.set_num_threads(1)
print("第三章 | 取送时间窗、成本、乘客时间与道路配对")

S = exp / "action_ranking_20261202/formal/cases.pt"
ps = [load(S), load(exp / "p0_20261207/road.pt")[1:], load(road)]
A, B, C = [[arrays(z) for z in grp] for grp in ps]
for g in [A, B, C]:
    a1 = []
    a2 = []
    w = []
    p = 0
    for a in g:
        t = a[1]
        d = a[2]
        i = np.arange(1, 51)
        dx = t[i, i + 50]
        a1.extend(np.minimum(360, d[i, 0] + 3 + dx) - d[i + 50, 0])
        a2.extend(np.minimum(360, d[i, 1] + 3 + dx + 60) - d[i + 50, 1])
        w.extend(d[i, 1] - d[i, 0])
        p += sum(a[3] > 0)
    print(
        p,
        len(a1),
        abs(np.array(a1)).max() * 60,
        abs(np.array(a2)).max() * 60,
        min(w),
        max(w),
    )
r = []
for x in read(next(exp.parent.glob("deliverables/学位*/第三章复核/共同场景结果.json")))[
    "rows"
]:
    for k in ["initial", "final"]:
        y = replay(A[x["scene"]], x[k + "_routes"])[0]
        check(y, x[k])
        r.append(dict(arm=x["arm"].split("_")[0], stage=k, **y))
print(
    pd.DataFrame(r)
    .groupby(["arm", "stage"])[["completed", "objective", "passenger_delay_cost"]]
    .mean()
)
r = []
w = []
for i in range(32):
    s = read(exp / f"p0_20261207/road_results/scene_{i+1:03}.json")
    y = {}
    for k, x in s.items():
        check(replay(B[i], x["initial"]["routes"])[0], x["initial"]["cost"])
        g, p, *_ = replay(B[i], x["final"]["routes"])
        check(g, x["final"]["cost"])
        y[k] = p
        d = np.asarray([u - B[i][2][j, 0] for j, (u, v) in p.items()])
        r.append(
            dict(
                arm="nn" if k.isdigit() else k,
                wall=x["wall"],
                n=g["completed"],
                delay=d.mean(),
                p90=np.percentile(d, 90),
                ride=np.mean([v for u, v in p.values()]),
            )
        )
    w.append([y["passenger"][j][0] - y["slack"][j][0] for j in y["passenger"]])
z = pd.DataFrame(r)
print(z.groupby("arm").mean(), z.wall.max())
d = np.concatenate(w)
print(
    len(d),
    (d < -0.006).sum(),
    (d > 0.006).sum(),
    (d > 5).sum(),
    (d > 5.006).sum(),
    np.mean([np.mean(t) for t in w]),
)
r = []
for path in road.parent.glob("road_native_formal_test_v1*lns3*/instance*.json"):
    x = read(path)
    a, b = ("insertion", "lns") if "insertion" in x else ("neural", "neural_lns")
    r.append(
        dict(
            arm=a,
            scene=x["test_index"],
            initial=x[a]["cost"]["completed"] * 2,
            final=x[b]["cost"]["completed"] * 2,
            window=x[b]["search_seconds"],
        )
    )
z = pd.DataFrame(r)
print(z.groupby("arm").mean(), z.groupby("arm").size())
q = z.pivot_table(index="scene", columns="arm", values="final")
q["d"] = q.neural - q.insertion
print(
    q.d.value_counts(),
    q.d.mean(),
    np.quantile(
        np.random.default_rng(42).choice(q.d, (20000, 128)).mean(1), [0.025, 0.975]
    ),
)

print(
    "第四章 | 原趟/增开、重排/保序。e5为上车提前超5分，over5和over10为在途延长，容差0.006分。ok0和ok1为原趟和增开达标数。"
)
fac = read(exp / "ch4_factorial_20261211/runs.json")
roads = [arrays(s) for s in load(road)]
z = []
for x in fac:
    i = x["scene"]
    rs = x["routes"]
    k = len(x["ref"])
    a = roads[i]
    dt, p, f = a[2:]
    y, b, g, *_ = replay(a, rs)
    _, u, *_ = replay(a, x["ref"])
    d = np.array([[b[j][0] - u[j][0], b[j][1] - u[j][1]] for j in sorted(u)])
    assert np.allclose(np.maximum(d, 0), x["delta"])
    # Primary replay: pickup and arrival deadline, no tolerance over 0.006min
    stats = {"ok0": 0, "ok1": 0, "on0": 0, "on1": 0}
    for h, r in enumerate(rs):
        t = max(0, dt[r[0], 0] - a[1][0, r[0]])
        old = 0
        ok = set()
        for v in r:
            t += a[1][old, v]
            old = v
            if v in g and t <= dt[v, 1] + 0.006:
                ok.add(v)
            if v - 50 in ok and t <= dt[v, 1] + 0.006:
                stats["ok" + str(int(h >= k))] += 1
            if v - 50 in u and t <= dt[v, 1] + 0.006:
                stats["on" + str(int(h >= k))] += 1
            t = max(t, dt[v, 0]) + 3
    r = {
        "arm": str(x["add"]) + str(x["reorder"]),
        "old": x["old"][0],
        "new": x["new"][0],
        "km": y["distance"],
        "dd": np.maximum(0, d[:, 0]).mean(),
        "dt": np.maximum(0, d[:, 1]).mean(),
        "e5": sum(d[:, 0] < -5.006),
        "over5": sum(d[:, 1] > 5.006),
        "over10": sum(d[:, 1] > 10.006),
        "mx": d[:, 1].max(),
        "me": -d[:, 0].min(),
        **stats,
    }
    z.append(r)
z = pd.DataFrame(z)
print(
    z.groupby("arm")
    .agg(
        {
            c: (
                "mean"
                if c in ["dd", "dt", "km"]
                else "max" if c in ["mx", "me"] else "sum"
            )
            for c in z.columns[1:]
        }
    )
    .to_string()
)
z = pd.read_csv(exp / "model_audit_20261212/factorial10.csv")
print(z.groupby(["add", "reorder"])[["old", "new", "n"]].mean())
p = exp / "fleet_demand_20261213"
z = pd.read_csv(p / "matched.csv")
print(z.groupby("policy").mean().to_string())
print(z.groupby("policy").sum().to_string())
print(z.groupby("policy").mean().pct_change().to_string())
x = pd.read_csv(p / "matched_pax.csv")
print(x.describe(), (x.delta_ride > 5).sum(), (x.delta_pickup > 5).sum())
z = pd.read_csv(p / "runs/results.csv")
print(
    z.query("level==100 & rep==0")
    .groupby(["key", "fixed"])[["done", "ok", "extra"]]
    .sum()
)

print(
    "第四章 | 每行依次为限额、候选数（8份联合组或再含4份权限组）、货量合计、均量、混载均量、车次均数、提前人数（按单）、提前5分和10分、在途多5分、最早偏移。"
)
r = {x["scene"]: x["ref"] for x in fac}
J = read(exp / "ch4_20261210/joint.json")
L = [(x["b"], x["h"]) for x in J[:8]]


def metric(i, x):
    a = roads[i]
    _, u, *_ = replay(a, r[i])
    y, b, g, *_ = replay(a, x["routes"])
    assert b.keys() == u.keys()
    d = np.array([[b[j][0] - u[j][0], b[j][1] - u[j][1]] for j in sorted(u)])
    return {
        "n": len(g),
        "mixed": sum(len(set(v) & g) for v in x["routes"] if set(v) & set(b)),
        "early": sum(d[:, 0] < -0.006),
        "early5": sum(d[:, 0] < -5.006),
        "early10": sum(d[:, 0] < -10.006),
        "long5": sum(d[:, 1] > 5.006),
        "min": min(d[:, 0]),
        "b": max(d[:, 0]),
        "h": max(d[:, 1]),
        "t": len(x["routes"]),
    }


m = {i: [metric(i, x) for x in J + fac if x["scene"] == i] for i in r}
for b, h in L:
    for k in [8, 12]:
        best = [
            max(
                (q for q in t[:k] if q["b"] <= b + 0.006 and q["h"] <= h + 0.006),
                key=lambda q: q["n"],
            )
            for t in m.values()
        ]
        z = pd.DataFrame(best)
        print(
            (b, h),
            k,
            z.n.sum(),
            z.n.mean(),
            z.mixed.mean(),
            z.t.mean(),
            z.early.sum(),
            z.early5.sum(),
            z.early10.sum(),
            z.long5.sum(),
            z["min"].min(),
        )
df = pd.DataFrame(J)
print(
    "迭代轮数", df.groupby(["b", "h"]).iterations.agg(["min", "median", "max", "mean"])
)
print(
    "独立搜索货单",
    df.groupby(["b", "h"]).cargo.agg(["median", "mean", lambda t: (t == 0).sum()]),
)
print(
    "more permissive",
    sum(t[10]["n"] > max(q["n"] for q in t[:8] if q["b"] <= 5.006) for t in m.values()),
)

print(
    "补充敏感性诊断，非原稿实验。固定表4-2出场时刻与原选路线，晚于或等于原参照上车时刻才可接人。ok为全案通过的场景数，末尾为通过的方案货量和。"
)


def good(i, rs, beta):
    a = roads[i]
    _, u, *_ = replay(a, r[i])
    km, tm, w, p, f = a
    y, b, g, *_ = replay(a, rs)
    out = {"late": 0, "long": 0, "turn": 0, "total": len(g), "ontime": 0}
    for seq in rs:
        t = dep = max(0, w[seq[0], 0] - tm[0, seq[0]])
        old = 0
        z = {}
        for v in seq:
            arr = t + tm[old, v]
            old = v
            t = max(arr, w[v, 0])
            if v <= 50:
                if v in u:
                    t = max(t, u[v][0])
                    out["late"] += int(
                        t - u[v][0] > beta + 0.006 and u[v][0] + beta < w[v, 1]
                    )
                out["late"] += int(t > w[v, 1] + 0.006)
                z[v] = t + 3
            else:
                j = v - 50
                if j in u:
                    out["long"] += int(t - z[j] > min(70, tm[j, v] + 30) + 0.006)
                else:
                    out["ontime"] += int(
                        arr <= w[v, 1] + 0.006 and z[j] - 3 <= w[j, 1] + 0.006
                    )
            t += 3
        t += tm[old, 0]
        out["turn"] += int(t > min(360, dep + 180) + 0.006)
    out["ok"] = int(out["late"] + out["long"] + out["turn"] == 0)
    return out


for beta in [0, 5]:
    allsets = []
    for i in r:
        ts = m[i][:8]
        k = max(
            (k for k, q in enumerate(ts) if q["b"] <= beta + 0.006),
            key=lambda j: ts[j]["n"],
        )
        rs = [x["routes"] for x in J if x["scene"] == i]
        g = good(i, rs[k], beta)
        g["best"] = max(
            [a["total"] for a in [good(i, v, beta) for v in rs] if a["ok"]] + [0]
        )
        allsets.append(g)
    t = pd.DataFrame(allsets)
    print(beta, t.sum(), t[t.ok == 1].total.sum())

print(
    "独立复核。允许按首站重算出场时刻。在表4-2与表4-1允许增车的保序解中分别加入原上车时刻下界，打印原完成量、通过数、通过方案货量、未附加下界时两池取优量、保序更强的场景数、表4-2零货场景数。"
)
raw = read(exp / "ch4_20261210/results.json")
for b in (0, 5):
    cs = [
        x
        for x in raw
        if x["b"] == b and x["h"] == 999 and x["cap"] == 20 and x["f"] == 1
    ]
    assert len(cs) == 32
    passed = []
    for i in r:
        ts = m[i][:8]
        k = max(
            (k for k, q in enumerate(ts) if q["b"] <= b + 0.006),
            key=lambda j: ts[j]["n"],
        )
        _, u, *_ = replay(roads[i], r[i])
        other = [x for x in J if x["scene"] == i][k]
        base = [x for x in cs if x["scene"] == i][0]
        res = []
        for x in [other, base]:
            km, a, w, p, f = roads[i]
            w = w.copy()
            for v, (t, _) in u.items():
                w[v, 0] = t
                w[v, 1] = min(w[v, 1], t + b)
            # hold original departure explicitly by retaining original window at first node where required
            # shifts allowed if first pickup earlier than reference. Then reduce departure duration, keep same starting service.
            y, _, g, v, *_ = replay((km, a, w, p, f), x["routes"], bound=True)
            res.append([len(g), v < 1e-6])
        passed.append(res)
    x = np.array(passed)
    print(
        b,
        x[:, :, 0].sum(0),
        x[:, :, 1].sum(0),
        (x[:, :, 1] * x[:, :, 0]).sum(0),
        x[:, :, 0].max(axis=1).sum(),
        (x[:, 0, 0] < x[:, 1, 0]).sum(),
        (x[:, 0, 0] == 0).sum(),
    )

print("表4-1、4-3a/b、4-9、4-10及附录J复核")
import pandas as pd, numpy as np
from pathlib import Path

p = Path("experiments/fleet_demand_20261213")
a = pd.read_csv(p / "fleet/results/results.csv")
print(
    a.groupby(["key", "fixed"])
    .agg({"done": "sum", "ok": "sum", "delay": "mean", "ride": "mean"})
    .round(3)
)
b = pd.read_csv(p / "runs/checked.csv")
print(
    b.groupby(["policy", "level"])
    .agg({"done": "mean", "ok": "mean", "km": "mean"})
    .mul({"done": 32, "ok": 32, "km": 1})
    .round(2)
)
s = pd.read_csv(p.parent / "model_audit_20261212/spatial.csv")
print(
    s.groupby("near").agg(
        {"extra": "mean", "order": "count", "feas": "sum", "selected": "sum"}
    )
)
m = pd.read_csv(p.parent / "model_consistency_20261213/results.csv")
print(
    m.groupby(["lim", "tol"]).agg(
        {"base": "sum", "baseok": "sum", "maximum": "sum", "timely_at_max": "sum"}
    )
)
print(m.query("tol>0 and maximum>base")[["lim", "scene", "base", "maximum"]])
v = pd.read_csv(p.parent / "thesis_review_20261213/trips.csv")
v["km"] = v.km1 - v.km0
v["dt"] = v.wait0 - v.wait1
print(v.groupby(["lim", "mode"])[["goods", "overlap", "km", "dt"]].sum())
