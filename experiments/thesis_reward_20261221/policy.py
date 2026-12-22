from env import *
from functools import lru_cache
from torch import nn


class Scene:
    def __init__(self, x, b, h):
        self.x = x
        self.b = b
        self.e = e = RouteEngine(x, c, p)
        self.clock = schedule(e)
        self.g = set(b["goods"])
        self.pax = [tuple(z) for z in b["original"]]
        self.groups = [[tuple(z) for z in group] for group in b["groups"]]
        self.ext = [tuple(z) for z in b["extra"]]
        self.h = h
        self.ref = self.measure(
            [tuple(r) for r in b["ref"]["shared"]],
            [tuple(r) for r in b["ref"]["extra"]],
        )
        self.cache = {}
        self.feats = {}

    def measure(self, shared, extra):
        cost = self.e.cost(shared + extra)
        assert cost is not None
        q = sum(len(self.g.intersection(r)) for r in shared)
        count = q + sum(len(r) // 2 for r in extra)
        on = count - sum(len(self.clock(r)[1]) for r in shared + extra)
        return dict(
            shared=q,
            added=len(extra),
            total=count,
            ontime=on,
            km=cost["distance"],
            energy=cost["energy"],
            J=cost["objective"],
            routes=shared + extra,
        )

    def feature(self, r, orig):
        if (r, orig) not in self.feats:
            e = self.e
            g = sorted(self.g.intersection(r))
            late = len(self.clock(r)[1])
            km = e.route(r)["distance"] - (e.route(orig)["distance"] if orig else 0)
            # Mean of pickup/delivery encoder features of the inserted orders
            h = (
                self.h[[i for o in g for i in (o, o + 50)]].mean(0)
                if g
                else torch.zeros(8)
            )
            self.feats[r, orig] = torch.cat(
                [
                    torch.tensor(
                        [
                            float(bool(orig)),
                            len(g) / 3,
                            late,
                            km / 30,
                            (len(g) - late) / 3,
                            len(r) / 16,
                        ]
                    ),
                    h,
                ]
            )
        return self.feats[r, orig]

    def finish(self, shared, extra):
        key = (tuple(shared), tuple(extra))
        if key not in self.cache:
            rem = [
                i for i in self.b["goods"] if not any(i in z for z in shared + extra)
            ]
            for o in rem:
                trial = best_insertion(self.e, extra, o, existing_only=True)
                if trial is not None:
                    extra = trial
            self.cache[key] = self.measure(shared, extra)
        return self.cache[key]

    def play(self, actor, sample=False):
        log = []
        used = set()
        shared = []
        extra = []

        def choose(options, orig):
            if len(options) == 1:
                return options[0]
            feats = torch.stack([self.feature(r, orig) for r in options])
            if actor is None:
                return options[
                    min(
                        range(len(options)),
                        key=lambda j: (
                            -len(self.g.intersection(options[j])),
                            len(self.clock(options[j])[1]),
                            self.e.route(options[j])["distance"],
                        ),
                    )
                ]
            context = torch.tensor(
                [
                    len(used) / 20,
                    len(shared) / 6,
                    len(extra) / 4,
                    (9 - len(self.pax) - len(extra)) / 5,
                ]
            ).expand(len(options), -1)
            inputs = torch.cat([feats, context], 1)
            logits = actor(inputs).flatten()
            if sample:
                lp = logits.log_softmax(0)
                j = int(torch.multinomial(lp.detach().exp(), 1))
                log.append(lp[j])
            else:
                j = int(logits.argmax())
            return options[j]

        for orig, group in zip(self.pax, self.groups):
            options = [r for r in group if used.isdisjoint(r)]
            z = choose(options, orig)
            shared.append(z)
            used.update(self.g.intersection(z))
        while len(extra) + len(shared) < 9:
            choices = {}
            for r in self.ext:
                z = tuple(v for v in r if (v - 1) % 50 + 1 not in used)
                if len(z) >= 8 and self.e.route(z) is not None:
                    choices[z] = 1
            if not choices:
                break
            z = choose(list(choices), ())
            extra.append(z)
            used.update(self.g.intersection(z))
        return self.finish(shared, extra), sum(log) if log else None


def reward(r, b, arm):
    if arm == "old":
        return (b["J"] - r["J"]) / 575
    return (
        (r["shared"] - b["shared"]) / 4
        + b["added"]
        - r["added"]
        + min(0, r["total"] - b["total"])
        + min(0, r["ontime"] - b["ontime"])
    )


def acceptable(r, b):
    return r["total"] >= b["total"] and r["ontime"] >= b["ontime"]


def network(seed):
    torch.manual_seed(seed)
    return nn.Sequential(
        nn.Linear(18, 48), nn.Tanh(), nn.Linear(48, 24), nn.Tanh(), nn.Linear(24, 1)
    )


def scenes(name):
    rows = (
        dataset("train")
        if name == "train"
        else fresh(
            dict(validation=261221911, test=261221912, dev=261221903)[name],
            dict(validation=32, test=64, dev=4)[name],
        )
    )
    # Fixed original encoder. Shared projection, no gradients or model selection.
    m = model_for(1234).eval()
    project = (
        torch.randn(256, 8, generator=torch.Generator().manual_seed(261221940)) / 16
    )
    out = []
    with torch.no_grad():
        for start in range(0, len(rows), 16):
            batch = default_collate(rows[start : start + 16])
            h = (
                m.embedder(
                    m._init_embed(batch), pd_pair_mask=m._build_pd_pair_mask(batch)
                )[0]
                @ project
            )
            for j, code in enumerate(h):
                i = start + j
                b = read(R / name / f"{i:03d}.json")
                assert fp(rows[i]) == b["id"]
                out.append(Scene(rows[i], b, code))
    return out


if __name__ == "__main__":
    ss = scenes("dev")
    m = network(1)
    for s in ss:
        a = time.monotonic()
        for j in range(4):
            r, l = s.play(m, True)
            print(reward(r, s.ref, "new"), r["shared"], r["added"], r["total"])
        print("elapsed", time.monotonic() - a)
