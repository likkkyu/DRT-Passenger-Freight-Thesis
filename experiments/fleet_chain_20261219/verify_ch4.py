"""独立回放第4章固定路线，校验表4-1、4-2、4-6至4-8及H-1，形成新增表4-2a与4-7a的数据。
在原项目根目录运行 python -B 路径/verify_ch4.py --out 新的空目录。
依赖 numpy 和 torch，不调用优化器或项目自带路线评价函数。单位为分、公里、订单。
"""

import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
from statistics import median

import numpy as np
import torch

EPS = 0.006
LIMITS = [
    (0, 999),
    (3, 999),
    (5, 999),
    (10, 999),
    (999, 0),
    (999, 5),
    (999, 10),
    (999, 15),
]
ARMS = [(0, 0), (0, 1), (1, 0), (1, 1)]


def name(limit):
    b, h = limit
    return f"上车{b}" if h == 999 else f"在途{h}"


def checked_table(rows, keys):
    m = {tuple(r[k] for k in keys): r for r in rows}
    assert len(m) == len(rows)
    return m


def array(raw, field):
    return raw[field].detach().cpu().numpy().astype(float)


def inputs(sample):
    tw = np.vstack(([10, 16], array(sample, "time_windows"))) * 60 - 600
    km = array(sample, "road_distance_matrix_km")
    minutes = array(sample, "road_travel_time_matrix_hours") * 60
    assert np.allclose(km * 2.4, minutes)
    p = np.r_[0, array(sample, "demand_passenger") * 15]
    f = np.r_[0, array(sample, "demand_cargo") * 20]
    assert np.allclose(p, np.rint(p)) and np.allclose(f, np.rint(f))
    p, f = np.rint(p).astype(int), np.rint(f).astype(int)
    assert (p[1:51] == -p[51:]).all() and (f[1:51] == -f[51:]).all()
    assert ((p[1:51] > 0) ^ (f[1:51] > 0)).all()
    assert np.array_equal(p[1:] != 0, array(sample, "node_type") == 1)
    return tw, km, minutes, p, f


def replay(a, routes, reference=None):
    """以第3章公式复算既定站序。送点按到达计，取点按服务开始计。"""
    tw, km, tm, p, f = a
    assert 0 < len(routes) <= 9
    visited = set()
    times = {}
    freight = set()
    timely = set()
    mixed = set()
    together = set()
    stats = []
    for route in routes:
        assert len(route) >= 8 and len(route) % 2 == 0
        start = max(0.0, tw[route[0], 0] - tm[0, route[0]])
        t = start
        prev = 0
        distance = shared_km = 0.0
        onboard = {}
        L = G = 0
        goods = {v for v in route if f[v] > 0}
        if any(p[v] > 0 for v in route):
            mixed.update(goods)
        for v in route:
            assert 1 <= v <= 100 and v not in visited
            visited.add(v)
            dist = km[prev, v]
            if dist > 0 and L > 0 and G > 0:
                shared_km += dist
                together.update(goods.intersection(onboard))
            distance += dist
            arrival = t + tm[prev, v]
            service = max(arrival, tw[v, 0])
            if v <= 50:
                assert service <= tw[v, 1] + EPS
                onboard[v] = service
            else:
                i = v - 50
                pickup = onboard.pop(i)
                if p[i]:
                    ride = service - pickup - 3
                    assert ride <= min(70, tm[i, v] + 30) + EPS
                    times[i] = (pickup, ride)
                else:
                    freight.add(i)
                    if arrival <= tw[v, 1] + EPS:
                        timely.add(i)
            L += p[v]
            G += f[v]
            assert 0 <= L <= 15 and 0 <= G <= 20 and len(onboard) <= 6
            prev = v
            t = service + 3
        end = t + tm[prev, 0]
        distance += km[prev, 0]
        assert not onboard and L == G == 0 and end <= min(start + 180, 360) + EPS
        stats.append((start, end, distance, goods, shared_km))
    assert len(visited) == 2 * (len(freight) + len(times))
    fleet = max(sum(x <= t < y + 5 for x, y, *_ in stats) for t, *_ in stats)
    if reference is None:
        assert not freight
        return times, stats, fleet
    assert times.keys() == reference.keys()
    delta = np.array(
        [[times[i][j] - reference[i][j] for j in (0, 1)] for i in sorted(reference)]
    )
    result = dict(
        n=len(freight),
        ok=len(timely),
        mixed=len(mixed),
        trips=len(routes),
        fleet=fleet,
        max_late=max(0.0, delta[:, 0].max()),
        max_ride=max(0.0, delta[:, 1].max()),
        early=int((delta[:, 0] < -EPS).sum()),
        early5=int((delta[:, 0] < -5 - EPS).sum()),
        max_early=max(0.0, -delta[:, 0].min()),
        ride5=int((delta[:, 1] > 5 + EPS).sum()),
        ride10=int((delta[:, 1] > 10 + EPS).sum()),
        together=len(together),
        shared_km=sum(row[4] for row in stats),
    )
    return result, stats, delta, timely


def feasible(q, limit):
    return q["max_late"] <= limit[0] + EPS and q["max_ride"] <= limit[1] + EPS


def main():
    if not __debug__:
        raise RuntimeError("校验需启用断言，请移除 -O。")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--out", type=Path, required=True)
    opt = parser.parse_args()
    base = opt.root / "experiments"
    logs = {}

    def path(rel):
        p = base / rel
        logs[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
        return p

    def load(rel):
        p = path(rel)
        with gzip.open(p, "rt") if rel.endswith(".gz") else p.open() as s:
            return json.load(s)

    prot = load("drt_energy_20261202/formal/protocol.json")
    scenes = prot["indices"]
    assert len(set(scenes)) == len(scenes) == 32
    road = (
        "shenzhen_real_road_20261112/road_native_formal_test_v1_seed2026111401_n128.pt"
    )
    data = torch.load(path(road), map_location="cpu", weights_only=True)["data"]
    assert logs[road] == prot["pool"]
    J = checked_table(load("ch4_20261210/joint.json"), ["scene", "b", "h"])
    F = checked_table(
        load("ch4_factorial_20261211/runs.json"), ["scene", "add", "reorder"]
    )
    S = checked_table(
        [
            r
            for r in load("ch4_20261210/results.json")
            if r["f"] == 1 and r["cap"] == 20
        ],
        ["scene", "b", "h"],
    )
    B = checked_table(
        load("fleet_demand_20261213/fleet/results/routes.gz"), ["scene", "key", "fixed"]
    )
    with path("fleet_demand_20261213/fleet/results/results.csv").open(
        encoding="utf-8-sig"
    ) as f:
        control = checked_table(list(csv.DictReader(f)), ["scene", "key", "fixed"])
    assert len(J) == len(S) == 256 and len(F) == 128
    details = []
    profiles = []
    counts = []
    factors = []
    for i in scenes:
        a = inputs(data[i])
        pax = load(f"drt_energy_20261202/formal/scene_{i:03}.json")["pax"]
        keep = pax["keep"]
        n = len(keep)
        ref = [[keep[(v - 1) % n] + 1 + 50 * (v > n) for v in r] for r in pax["routes"]]
        clock, trips, cap = replay(a, ref)
        assert set(clock) == {int(k) + 1 for k in pax["passengers"]}
        cargo = set(np.where(a[4] > 0)[0])
        assert n + len(cargo) == 50
        counts.append([len(clock), len(ref), len(cargo)])
        jpool = []
        spool = []
        for b, h in LIMITS:
            label = f"{b}_{h}"
            for k, src in enumerate([J, S]):
                x = src[i, b, h]
                rs = x["routes"]
                q, stats, d, ok = replay(a, rs, clock)
                assert q["n"] == x["cargo"] and q["trips"] == x["trips"]
                assert feasible(q, (b, h)) and np.allclose(
                    np.maximum(d, 0).mean(axis=0), x["delay"]
                )
                if k == 0:
                    assert np.allclose(np.maximum(d, 0).max(axis=0), x["maxima"])
                    jpool.append(q)
                else:
                    assert x["passenger_routes"] == ref and set(x["orders"]) == cargo
                    assert len(rs) == len(ref) and all(
                        [v for v in row if a[3][v]] == r for row, r in zip(rs, ref)
                    )
                    assert rs == B[i, label, 0]["routes"]
                    c = control[str(i), label, "0"]
                    assert (q["n"], q["ok"], q["fleet"]) == tuple(
                        int(c[v]) for v in ("done", "ok", "need")
                    )
                    spool.append(q)
                profiles.append(
                    dict(
                        scene=i, option="保序" if k else "联合", level=name((b, h)), **q
                    )
                )
        for idx, lim in enumerate(LIMITS):
            valid = [k for k, q in enumerate(jpool) if feasible(q, lim)]
            winner = max(valid, key=lambda k: jpool[k]["n"])
            e = jpool[winner]
            ordered = spool[idx]
            # 最大完成货量相同则保留表4-2原选方案，避免改变相同完成量下的乘客分布。
            nine = ordered if ordered["n"] > e["n"] else e
            full = max(
                [q for q in jpool + spool if feasible(q, lim)], key=lambda q: q["n"]
            )
            details.append(
                dict(
                    scene=i,
                    level=name(lim),
                    iterations=J[(i, *lim)]["iterations"],
                    independent=jpool[idx]["n"],
                    winner8=name(LIMITS[winner]),
                    n8=e["n"],
                    ok8=e["ok"],
                    mixed8=e["mixed"],
                    trips8=e["trips"],
                    early8=e["early"],
                    early5_8=e["early5"],
                    max_early8=e["max_early"],
                    ride5_8=e["ride5"],
                    ordered=ordered["n"],
                    n9=nine["n"],
                    ok9=nine["ok"],
                    early5_9=nine["early5"],
                    ride5_9=nine["ride5"],
                    n16=full["n"],
                )
            )
        for add, reo in ARMS:
            x = F[i, add, reo]
            rs = x["routes"]
            k = len(ref)
            assert (
                x["ref"] == ref
                and set(x["cargo"]) == cargo
                and len(rs) - k == x["newtrips"]
            )
            assert x["pax"] == [v - 1 for v in sorted(clock)]
            for row, orig in zip(rs, ref):
                order = [v for v in row if a[3][v]]
                assert sorted(order) == sorted(orig) and (reo or order == orig)
            assert add or len(rs) == k
            q, stats, d, ok = replay(a, rs, clock)
            pos = np.maximum(d, 0)
            assert feasible(q, (5, 999)) and np.allclose(pos, x["delta"])
            rec = dict(
                scene=i,
                add=add,
                reorder=reo,
                **q,
                mean_pickup=pos[:, 0].mean(),
                mean_ride=pos[:, 1].mean(),
                p90_pickup=np.percentile(pos[:, 0], 90),
                p90_ride=np.percentile(pos[:, 1], 90),
            )
            for key, part in [("old", stats[:k]), ("new", stats[k:])]:
                g = set().union(*(row[3] for row in part))
                km = sum(row[2] for row in part)
                assert np.allclose([len(g), km], x[key])
                rec[key] = len(g)
                rec[key + "_ok"] = len(g & ok)
                rec[key + "_km"] = km
            assert rec["old_ok"] + rec["new_ok"] == q["ok"]
            factors.append(rec)
    assert np.array_equal(np.sum(counts, axis=0), [958, 171, 629])
    summary = []
    for lim in LIMITS:
        t = [r for r in details if r["level"] == name(lim)]
        assert len(t) == 32
        d = {
            k: sum(r[k] for r in t)
            for k in (
                "independent",
                "n8",
                "ok8",
                "mixed8",
                "trips8",
                "early8",
                "early5_8",
                "ride5_8",
                "ordered",
                "n9",
                "ok9",
                "early5_9",
                "ride5_9",
                "n16",
            )
        }
        zeros = {
            k + "_zero": sum(r[k] == 0 for r in t)
            for k in ("independent", "n8", "n9", "n16")
        }
        summary.append(
            dict(
                level=name(lim),
                iter_min=min(r["iterations"] for r in t),
                iter_median=median(r["iterations"] for r in t),
                iter_max=max(r["iterations"] for r in t),
                ind_median=median(r["independent"] for r in t),
                **zeros,
                **d,
                max_early8=max(r["max_early8"] for r in t),
                gain_scenes=sum(r["n9"] > r["n8"] for r in t),
            )
        )
    assert [r["n8"] for r in summary] == [340, 392, 434, 527, 346, 512, 567, 604]
    assert [r["ordered"] for r in summary] == [99, 118, 128, 142, 119, 139, 150, 152]
    assert [r["independent"] for r in summary] == [
        320,
        245,
        236,
        378,
        346,
        396,
        322,
        389,
    ]
    total = []
    for add, reo in ARMS:
        t = [r for r in factors if r["add"] == add and r["reorder"] == reo]
        assert len(t) == 32
        d = {
            k: sum(r[k] for r in t)
            for k in (
                "old",
                "new",
                "old_ok",
                "new_ok",
                "ok",
                "early",
                "early5",
                "ride5",
                "ride10",
                "together",
                "shared_km",
            )
        }
        m = {
            k: sum(r[k] for r in t) / 32
            for k in (
                "old_km",
                "new_km",
                "mean_pickup",
                "mean_ride",
                "p90_pickup",
                "p90_ride",
                "fleet",
            )
        }
        total.append(
            dict(
                add=add,
                reorder=reo,
                **d,
                **m,
                max_ride=max(r["max_ride"] for r in t),
                max_early=max(r["max_early"] for r in t),
            )
        )
    assert [q["old"] for q in total] == [124, 123, 42, 42] and [
        q["new"] for q in total
    ] == [0, 0, 542, 542]
    assert [q["together"] for q in total] == [98, 94, 35, 35]
    assert [q["old_ok"] for q in total] == [107, 107, 36, 37] and [
        q["new_ok"] for q in total
    ] == [0, 0, 509, 509]
    opt.out.mkdir(exist_ok=True, parents=True)
    for filename, rows in [
        ("表4-2a_汇总", summary),
        ("表4-2a_场景", details),
        ("各档候选", profiles),
        ("表4-7a_汇总", total),
        ("表4-7a_场景", factors),
    ]:
        with (opt.out / (filename + ".csv")).open(
            "x", encoding="utf-8-sig", newline=""
        ) as f:
            w = csv.DictWriter(f, fieldnames=rows[0])
            w.writeheader()
            w.writerows(rows)
    with (opt.out / "输入文件.sha256").open("x", encoding="utf-8") as f:
        for rel, sha in sorted(logs.items()):
            print(sha, " experiments/" + rel, file=f)
    print(
        "已复算32个场景的256份联合方案、256份保序方案、128份权限对照方案。原始结果未改动。"
    )


if __name__ == "__main__":
    main()
