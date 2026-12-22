from policy import *

sys.path.insert(0, str(E / "audit_v2_20261126"))
from validated_audit import audit
from scipy.spatial.distance import cdist


def replay(x, rs):
    points = np.vstack([x["depot"], x["loc"]]).astype("d")
    d = cdist(points, points) * 24
    w = x["time_windows"].numpy().astype(float) * 60
    times = {}
    cargo = set()
    late = set()
    km = 0
    concurrent = set()
    for r in rs:
        u = 0
        t = max(600, w[r[0] - 1, 0] - d[0, r[0]])
        start = {}
        customers = set()
        goods = set()
        for v in r:
            if customers:
                concurrent.update(goods)
            arr = t + d[u, v]
            km += d[u, v] / 2.4
            t = max(arr, w[v - 1, 0])
            if v <= 50:
                start[v] = t
                if x["node_type"][v - 1] == 1:
                    customers.add(v)
                else:
                    goods.add(v)
            elif x["node_type"][v - 1] == 1:
                customers.remove(v - 50)
                times[v - 50] = np.array([start[v - 50], t - start[v - 50] - 3, t])
            else:
                goods.remove(v - 50)
                cargo.add(v - 50)
                if arr > w[v - 1, 1] + 0.006:
                    late.add(v - 50)
            t += 3
            u = v
        assert not customers and not goods
        km += d[u, 0] / 2.4
    return times, cargo, late, km, len(concurrent)


def check(split):
    rows = fresh(
        261221912 if split == "test" else 261221911, 64 if split == "test" else 32
    )
    cfg = ac.audit_config(c, 50, 9)
    records = []
    n = 0
    for seed in (241, 523, 809):
        cases = read(R / f"{split}_{seed}.json")
        assert len(cases) == len(rows)
        for i, (case, x) in enumerate(zip(cases, rows)):
            b = read(R / split / f"{i:03d}.json")
            orig = b["original"]
            k = len(orig)
            base, empty, _, _, _ = replay(x, orig)
            assert not empty
            engine = RouteEngine(x, c, p)
            for method in case:
                for mode in ("raw", "guarded", "strict"):
                    ref = case["deadline"]
                    r = ref if method == "deadline" else case[method][mode]
                    rs = r["routes"]
                    assert k <= len(rs) <= 9 and all(len(z) >= 8 for z in rs)
                    assert [
                        [a for a in z if (a - 1) % 50 + 1 in base] for z in rs[:k]
                    ] == orig
                    v = audit(x, engine.actions(rs), cfg)
                    assert not v["violations"] and not v["unfulfilled"]
                    assert abs(engine.cost(rs)["objective"] - r["J"]) < 1e-6
                    times, goods, late, km, together = replay(x, rs[:k])
                    other, extra, delayed, extra_km, _ = replay(x, rs[k:])
                    assert not other and not late and base.keys() == times.keys()
                    changes = [times[j] - base[j] for j in base]
                    assert all(t[0] >= -0.006 and max(t) <= 5.006 for t in changes)
                    assert len(goods) == r["shared"] and len(extra) + len(goods) == r[
                        "total"
                    ] == r["ontime"] + len(delayed)
                    assert (
                        abs(km + extra_km - r["km"]) < 1e-5
                        and r["added"] == len(rs) - k
                    )
                    if mode != "raw":
                        assert acceptable(r, ref)
                    if mode == "strict":
                        assert (
                            r["added"] <= ref["added"] and r["shared"] >= ref["shared"]
                        )
                    records.append(
                        dict(
                            scene=i,
                            seed=seed,
                            method=method,
                            mode=mode,
                            accepted=len(base),
                            unplanned=int((x["node_type"][:50] == 1).sum()) - len(base),
                            original=k,
                            shared=len(goods),
                            together=together,
                            extra=len(extra),
                            added=len(rs) - k,
                            extra_late=len(delayed),
                            max_pick=max([0] + [t[0] for t in changes]),
                            km=km,
                            extra_km=extra_km,
                        )
                    )
                    n += 1
    import pandas as pd

    df = pd.DataFrame(records)
    df.to_csv(R / f"{split}_audit.csv", index=False)
    print("PASS", n)
    print(
        df.groupby(["mode", "method"])
        .mean(numeric_only=True)
        .drop(columns=["scene", "seed"])
        .round(4)
        .to_string()
    )


if __name__ == "__main__":
    check(sys.argv[1])
