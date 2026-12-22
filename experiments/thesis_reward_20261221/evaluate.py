from policy import *

seeds = [241, 523, 809]


def actor(k, seed):
    if k == "count":
        return None
    m = network(seed)
    if k == "uniform":
        for v in m.parameters():
            v.data.zero_()
    if k in ("old", "new"):
        m.load_state_dict(torch.load(R / "fits" / f"{k}_{seed}.pt", weights_only=True))
    return m.eval()


def key(r):
    return (r["added"], -r["shared"], -r["ontime"], -r["total"], r["km"])


@torch.no_grad()
def evaluate(split, seed):
    ss = scenes(split)
    models = {k: actor(k, seed) for k in ["old", "new", "zero", "uniform", "count"]}
    out = []
    for i, s in enumerate(ss):
        ref = s.ref
        case = {"deadline": ref}
        for k, m in models.items():
            torch.manual_seed(seed * 1000 + i)
            raw = s.play(m)[0]
            safe = acceptable(raw, ref)
            bank = [raw] + [s.play(m, True)[0] for _ in range(15)] if m else [raw]
            valid = [
                r
                for r in bank
                if acceptable(r, ref)
                and r["shared"] >= ref["shared"]
                and r["added"] <= ref["added"]
            ]
            case[k] = dict(
                raw=raw,
                guarded=raw if safe else ref,
                strict=min([ref] + valid, key=key),
                fallback=int(not safe),
                valid=len(valid),
            )
        out.append(case)
    dump(R / f"{split}_{seed}.json", out)


if __name__ == "__main__":
    if sys.argv[1] == "test":
        for rel, h in read(R / "lock.json").items():
            assert sha(R.parent.parent / rel) == h
    evaluate(sys.argv[1], int(sys.argv[2]))
