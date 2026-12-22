from policy import *

paths = list(R.glob("*.py")) + [R / "protocol.md"] + list((R / "fits").glob("*.pt"))
assert len(list((R / "fits").glob("*.pt"))) == 6
seen = set()
for k, n in [("dev", 4), ("train", 256), ("validation", 32), ("test", 64)]:
    for i in range(n):
        f = R / k / f"{i:03d}.json"
        h = read(f)["id"]
        assert h not in seen
        seen.add(h)
        paths.append(f)
for mod in list(sys.modules.values()):
    f = getattr(mod, "__file__", None)
    if f and f.endswith(".py") and Path(f).resolve().is_relative_to(E):
        paths.append(Path(f).resolve())
paths.extend([D / "data/profile.json", D / "data/manifest.json", D / "data/train.pt"])
paths.append(
    E.parent
    / next(
        r["path"]
        for r in read(E / "thesis_static_audit_20261221/verified.json")["models"]
        if r["args"]["seed"] == 1234
    )
)
dump(
    R / "lock.json",
    {str(path.relative_to(E.parent)): sha(path) for path in sorted(set(paths))},
)
print(len(seen), "distinct scenes")
