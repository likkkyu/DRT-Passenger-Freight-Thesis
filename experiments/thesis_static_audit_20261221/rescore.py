"""Frozen-route sensitivity only. No decoding or training."""

from pathlib import Path
import json
import pandas as pd

D = Path(__file__).parent
v = json.loads((D / "verified.json").read_text())
old, new = [
    json.loads(line)["profile"]
    for line in (D / "calibration.jsonl").read_text().splitlines()
]
assert old == v["models"][0]["profile"]
assert (
    __import__("hashlib").sha256(Path(v["source"]).read_bytes()).hexdigest()
    == v["sha256"]
)
rows = []
for r in json.loads(Path(v["source"]).read_text())["rows"]:
    for stage in ["initial", "final"]:
        x = r[stage]
        g = x["objective"] - x["reject_penalty"]
        alt = (
            g
            + x["energy"] * (1 / new["energy_cost_raw"] - 1 / old["energy_cost_raw"])
            + 2.5
            * x["cargo_delay_cost"]
            * (1 / new["cargo_delay_cost_raw"] - 1 / old["cargo_delay_cost_raw"])
        )
        rows.append(
            dict(
                stage=stage,
                scene=r["scene"],
                arm=r["arm"].split("_")[0],
                G=g,
                updated=alt,
                rejections=50 - x["completed"],
            )
        )
df = pd.DataFrame(rows)
for stage, group in df.groupby("stage"):
    m = group.groupby(["arm", "scene"]).mean(numeric_only=True)
    print(stage, m.groupby(level=0).mean().to_string())
    for arm in ["nearest", "insertion"]:
        d = m.loc["trained"] - m.loc[arm]
        for a in [0, 50, 500, 575, 620]:
            x = d.G + a * d.rejections
            y = d.updated + a * d.rejections
            print(
                stage,
                arm,
                a,
                round(x.mean(), 5),
                round(y.mean(), 5),
                int((x * y < 0).sum()),
            )
