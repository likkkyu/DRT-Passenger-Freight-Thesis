import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from policy import *

L = R / "load"
if __name__ == "__main__":
    rows = fresh(261221913, 64)
    seen = {
        read(q)["id"]
        for k in ["dev", "train", "validation", "test"]
        for q in (R / k).glob("*.json")
    }
    (L / "cases").mkdir()
    for i, x in enumerate(rows):
        assert fp(x) not in seen
        seen.add(fp(x))
        dump(L / "cases" / f"{i:03d}.json", dict(id=fp(x), **pool(x, 91330 + i)))
