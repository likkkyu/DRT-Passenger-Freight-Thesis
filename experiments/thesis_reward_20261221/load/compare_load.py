from fit import *
from evaluate import actor
from audit import replay, audit


def exercise(x, b, h, seed, models, idx):
    s = Scene(x, b, h)
    orig = s.pax
    base = replay(x, orig)[0]
    cfg = ac.audit_config(c, 50, 9)

    def derive(r):
        shared = r["routes"][: len(orig)]
        more = r["routes"][len(orig) :]
        cust, goods, late, km, both = replay(x, shared)
        other, extra, exlate, km2, _ = replay(x, more)
        assert not other and not late and cust.keys() == base.keys()
        assert all(
            (cust[j] - base[j])[0] >= -0.006 and max(cust[j] - base[j]) <= 5.006
            for j in base
        )
        assert [[v for v in z if (v - 1) % 50 + 1 in base] for z in shared] == b[
            "original"
        ]
        assert len(extra | goods) == r["total"] and len(goods) == r["shared"]
        delivered = goods | extra
        return delivered, delivered - exlate

    ref = s.ref
    ids, ontime = derive(ref)

    def metrics(r):
        a = r["routes"][: len(orig)]
        work = sum(unit(s, o) for z in a for o in z if o in s.g)
        km = 0
        loadkm = 0
        co = 0
        for z in a:
            u = 0
            load = 0
            passengers = 0
            for v in (*z, 0):
                d = s.e.distance[u][v]
                km += d
                loadkm += load * d
                if passengers > 1e-5:
                    co += load * d
                if v:
                    load += s.e.s["demand_cargo"][v - 1]
                    passengers += s.e.s["demand_passenger"][v - 1]
                u = v
        return dict(
            util=100 * loadkm / km,
            co=100 * co / km,
            work=work,
            original_km=km,
            accepted=len(base),
            unplanned=int((x["node_type"][:50] == 1).sum()) - len(base),
        )

    def pick(pool):
        keep = [ref]
        for r in pool:
            a, t = derive(r)
            if (
                ids <= a
                and ontime <= t
                and r["shared"] >= ref["shared"]
                and r["added"] <= ref["added"]
            ):
                keep.append(r)
        z = min(
            keep,
            key=lambda r: (
                r["added"],
                -metrics(r)["work"],
                -r["ontime"],
                -r["total"],
                r["km"],
            ),
        )
        v = audit(x, s.e.actions(z["routes"]), cfg)
        assert not v["violations"] and not v["unfulfilled"] and len(z["routes"]) <= 9
        return dict(**z, **metrics(z), valid=len(keep) - 1, ref=int(z is ref))

    result = {"deadline": pick([])}
    for k, m in models.items():
        torch.manual_seed(seed * 1000 + idx)
        options = [s.play(m)[0]]
        if m:
            options.extend(s.play(m, True)[0] for _ in range(15))
        result[k] = pick(options)
    return result


@torch.no_grad()
def main(seed):
    for f, h in read(L / "lock.json").items():
        assert sha(E.parent / f) == h
    models = {k: actor(k, seed) for k in ["old", "new", "zero", "uniform", "count"]}
    models["load"] = network(seed)
    models["load"].load_state_dict(torch.load(L / f"load_{seed}.pt", weights_only=True))
    rows = fresh(261221913, 64)
    m = model_for(1234).eval()
    project = (
        torch.randn(256, 8, generator=torch.Generator().manual_seed(261221940)) / 16
    )
    out = []
    for start in range(0, 64, 16):
        batch = default_collate(rows[start : start + 16])
        h = (
            m.embedder(m._init_embed(batch), pd_pair_mask=m._build_pd_pair_mask(batch))[
                0
            ]
            @ project
        )
        for j, code in enumerate(h):
            i = start + j
            b = read(L / "cases" / f"{i:03d}.json")
            assert fp(rows[i]) == b["id"]
            out.append(exercise(rows[i], b, code, seed, models, i))
    dump(L / f"result_{seed}.json", out)


if __name__ == "__main__":
    main(int(sys.argv[1]))
