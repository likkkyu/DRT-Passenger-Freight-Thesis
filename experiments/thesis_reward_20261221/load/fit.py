from create import *


def unit(s, i):
    return s.e.s["demand_cargo"][i - 1] * 20 * s.e.distance[i][i + 50]


def load_reward(s, r, mean):
    def work(a):
        return sum(unit(s, i) for z in a["routes"][: len(s.pax)] for i in z if i in s.g)

    b = s.ref
    return (
        (work(r) - work(b)) / (4 * mean)
        + b["added"]
        - r["added"]
        + min(0, r["total"] - b["total"])
        + min(0, r["ontime"] - b["ontime"])
    )


def train(ss, seed, arm):
    mean = float(np.mean([unit(s, i) for s in ss for i in s.g]))
    print(mean)
    m = network(seed)
    optimizer = torch.optim.Adam(m.parameters(), lr=0.004)
    history = []
    for epoch in range(2):
        ids = list(range(len(ss)))
        random.Random(seed + epoch).shuffle(ids)
        for i in range(0, len(ids), 8):
            terms = []
            batch = []
            for idx in ids[i : i + 8]:
                s = ss[idx]
                torch.manual_seed(seed + 1000 * epoch + idx)
                trajectories = [s.play(m, True) for _ in range(4)]
                scores = [load_reward(s, r, mean) for r, l in trajectories]
                for (r, l), score in zip(trajectories, scores):
                    if l is not None:
                        terms.append(-l * (score - sum(scores) / 4) * 4 / 3)
                    batch.append(
                        [
                            idx,
                            score,
                            r["total"],
                            r["ontime"],
                            r["shared"],
                            r["added"],
                            int(acceptable(r, s.ref)),
                        ]
                    )
            optimizer.zero_grad()
            loss = sum(terms) / 32
            loss.backward()
            norm = float(
                nn.utils.clip_grad_norm_(m.parameters(), 1.0, error_if_nonfinite=True)
            )
            optimizer.step()
            history.append(dict(epoch=epoch, norm=norm, loss=loss.item(), sample=batch))
        print(
            seed,
            arm,
            epoch,
            np.mean(
                [s[1:] for z in history if z["epoch"] == epoch for s in z["sample"]],
                axis=0,
            ),
            flush=True,
        )
    path = L / f"{arm}_{seed}"
    dump(path.with_suffix(".json"), history)
    torch.save(m.state_dict(), path.with_suffix(".pt"))


if __name__ == "__main__":
    seed = int(sys.argv[1])
    ss = scenes("train")
    for arm in ["load"]:
        train(ss, seed, arm)
