"""Recalculate the scenario/replicate estimands on the common physical schedule."""

from pathlib import Path
import numpy as np, pandas as pd, sys, gzip, json, hashlib
from schedule import HERE, duties

O = HERE.parent / "promise_floor_20261213"
sys.path.insert(0, str(O))
from crosscheck import inputs

duty = duties()
baseline = (
    pd.read_csv(O / "runs.csv.gz")
    .query(
        "lead==0 and ((arm=='B1' and reserve==0) or (arm=='B2' and reserve==10) or (arm=='B3' and reserve==20))"
    )
    .set_index(["scene", "rep", "arm"])
)
assert len(baseline) == 2880
allrows = []
details = []
links = []
idem = 0
for path in sorted((HERE / "raw").glob("*.json.gz")):
    data = json.load(gzip.open(path))
    i, j = data[0]["i"], data[0]["rep"]
    plan = duty[i]
    km, direct, m, w, p, f, rel, target, dep, ref = inputs(i, "B")
    P = {}
    for x in data:
        a = x["arm"]
        g = x["guard"]
        arm = a + ("G" if g else "")
        assert (a, x["reserve"]) in [("B1", 0), ("B2", 10), ("B3", 20)]
        yy = baseline.loc[i, j, a]
        logs = x["log"]
        starts, returns = [
            {e["trip"]: e["time"] for e in logs if e["event"] == ev}
            for ev in ("trip_start", "return")
        ]
        serv = {e["node"]: e for e in logs if e["event"] == "service"}
        goods = {v for v in serv if v <= 50 and f[v]}
        assert len(serv) == 2 * (len(goods) + len(target))
        P[arm] = {}
        delayed = []
        sub = 0
        for k, r in enumerate(ref):
            delay = starts[k] - dep[k]
            pre = plan["prev"][k]
            assert delay > -1e-6
            if pre == -1:
                assert abs(delay) < 1e-6
            else:
                assert abs(starts[k] - max(returns[pre] + 5, dep[k])) < 1e-6
                delayed.append(delay)
                links.append(
                    dict(
                        scene=i,
                        rep=j,
                        rule=arm,
                        first=pre,
                        second=k,
                        scheduled=dep[k],
                        planned_back=plan["finish"][pre],
                        back=returns[pre],
                        depart=starts[k],
                        delay=delay,
                    )
                )
        if not g and max(delayed + [0]) < 1e-7:
            payload = {
                key: z
                for key, z in x.items()
                if key not in ("unit", "prev", "lead", "guard")
            }
            digest = hashlib.sha256(
                json.dumps(
                    payload, sort_keys=True, separators=(",", ":"), allow_nan=False
                ).encode()
            ).hexdigest()
            assert digest == yy.run_hash
            idem += 1

        def ok(v):
            return (
                serv[v]["start"] <= w[v, 1] + 0.006
                and serv[v + 50]["arrival"] <= w[v + 50, 1] + 0.006
                and serv[v + 50]["finish"] <= 360.006
            )

        for v in target:
            k = serv[v]["trip"]
            ride = serv[v + 50]["start"] - serv[v]["finish"]
            assert abs(target[v] - x["promises"][str(v)]["pickup_start"]) < 1e-6
            assert serv[v]["start"] >= target[v] - 1e-6
            P[arm][v] = int(
                ok(v)
                and ride <= min(70, direct[v, v + 50] + 30) + 0.006
                and serv[v]["start"] <= target[v] + 5.006
            )
            if plan["prev"][k] != -1:
                sub += P[arm][v]
        distance = sum(
            km[e["source"], e.get("target", 0)]
            for e in logs
            if e["event"] in ("leg_start", "return_leg_start")
        )
        dt = [returns[k] - starts[k] for k in starts]
        allrows.append(
            dict(
                scene=i,
                rep=j,
                rule=arm,
                arm=a,
                reserve=x["reserve"],
                guard=g,
                fleet=plan["fleet"],
                connections=len(delayed),
                trip=len(starts),
                pax=len(target),
                paxok=sum(P[arm].values()),
                subok=sub,
                lost=sum(P["B1"][v] > P[arm][v] for v in target),
                recovered=sum(P["B1"][v] < P[arm][v] for v in target),
                accepted=len(goods),
                cargo=sum(serv[v + 50]["finish"] <= 360.006 for v in goods),
                both=sum(ok(v) for v in goods),
                km=distance,
                duration=sum(dt),
                overtime=sum(z > 180.006 for z in dt),
                late_return=sum(z > 360.006 for z in returns.values()),
                depart_late=sum(z > 0.006 for z in delayed),
                depart_5=sum(z > 5.006 for z in delayed),
                depart_delay=sum(delayed),
                tries=sum(x["counts"]),
            )
        )
    for a, b in [("B2G", "B2"), ("B3G", "B3")]:
        details.append(
            dict(
                scene=i,
                rep=j,
                pair=a + "-" + b,
                lost=sum(P[b][v] > P[a][v] for v in target),
                gain=sum(P[b][v] < P[a][v] for v in target),
            )
        )
print("identical archived hashes if unblocked, without additional gate", idem)
s = pd.DataFrame(allrows)
assert len(s) == 4800 and not s.duplicated(["scene", "rep", "rule"]).any()
print("per group", s.groupby("rule").sum(numeric_only=True).T)
s.to_csv(HERE / "runs.csv.gz", index=False)
pd.DataFrame(links).to_csv(HERE / "links.csv.gz", index=False)
print(pd.DataFrame(details).groupby("pair")[["lost", "gain"]].sum())
cols = "paxok subok lost recovered cargo both km duration overtime late_return depart_late depart_5 depart_delay".split()
rng = np.random.default_rng(261212)
ii = rng.integers(32, size=(10000, 32, 1))
jj = rng.integers(30, size=(10000, 32, 30))
weights = np.zeros((10000, 960), dtype=float)
for row, ix in enumerate((ii * 30 + jj).reshape(-1, 960)):
    weights[row, :] = np.bincount(ix, minlength=960)


def C(t):
    return pd.DataFrame(
        dict(
            pay=8 * t.cargo - t.km - 13.4 * t.overtime,
            dual=8 * t.both - t.km - 13.4 * t.overtime,
            pay10=8 * t.cargo - t.km - 13.4 * t.overtime - t.duration / 6,
            dual10=8 * t.both - t.km - 13.4 * t.overtime - t.duration / 6,
        )
    )


samples = {a: t.set_index(["scene", "rep"]).sort_index() for a, t in s.groupby("rule")}
den = samples["B1"]
assert (
    den.pax.sum() == 28740 and den.connections.sum() == 300 and den.trip.sum() == 5130
)
for a in ["B1", "B2", "B3"]:
    samples[a + "free"] = baseline.xs(a, level="arm").sort_index()
allstats = []
scenes = []
for a, b in [
    ("B2", "B1"),
    ("B3", "B1"),
    ("B2G", "B1"),
    ("B3G", "B1"),
    ("B2G", "B2"),
    ("B3G", "B3"),
    ("B1", "B1free"),
    ("B2", "B2free"),
    ("B3", "B3free"),
]:
    left, right = samples[a], samples[b]
    assert left.index.equals(right.index)
    common = [k for k in cols if k in right]
    delta = pd.concat([left[common] - right[common], C(left) - C(right)], axis=1)
    draws = weights @ delta.to_numpy() / 960
    d = pd.DataFrame(draws, columns=delta.columns)
    scaled = {
        "paxok": "pax",
        "overtime": "trip",
        "depart_late": "connections",
        "depart_5": "connections",
        "depart_delay": "connections",
    }
    for k, j in scaled.items():
        if k not in d:
            continue
        mult = 1 if k == "depart_delay" else 100
        delta[k + "_rate"] = delta[k] * mult / den[j].mean()
        bot = weights @ den[j].to_numpy() / 960
        d[k + "_rate"] = np.divide(
            d[k].to_numpy() * mult, bot, out=np.full_like(bot, np.nan), where=bot > 0
        )
    print(a, b, "invalid conditional draws", d.isna().sum().max())
    by = delta.groupby(level="scene").mean()[list(common) + list(C(left).columns)]
    by["pair"] = a + "-" + b
    scenes.append(by.reset_index())
    for k, mean in delta.mean().items():
        ll, hh = np.nanpercentile(d[k], [2.5, 97.5])
        allstats.append([a + "-" + b, k, mean, ll, hh])
        if k in [
            "pay",
            "dual",
            "pay10",
            "both",
            "paxok_rate",
            "depart_5_rate",
            "depart_delay_rate",
            "depart_late_rate",
        ]:
            print(k, np.round([mean, ll, hh], 5))
pd.DataFrame(allstats, columns=["pair", "metric", "mean", "lo", "hi"]).to_csv(
    HERE / "intervals.csv", index=False
)
u = pd.concat(scenes)
u.to_csv(HERE / "scenes.csv", index=False)
print(
    u[u.pair.isin(["B2G-B2", "B3G-B3"]) & (u.depart_late != 0)][
        ["pair", "scene", "depart_late", "depart_5", "both", "paxok", "pay"]
    ]
    .round(4)
    .to_string(index=False)
)
