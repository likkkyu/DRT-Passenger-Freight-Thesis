from create import *

files = read(R / "lock.json")
for f, h in files.items():
    assert sha(E.parent / f) == h
assert len(list(L.glob("*.pt"))) == 3 and len(list((L / "cases").glob("*.json"))) == 64
for path in [
    *L.glob("*.pt"),
    *L.glob("*.py"),
    L / "design.md",
    *(L / "cases").glob("*.json"),
]:
    files[str(path.relative_to(E.parent))] = sha(path)
dump(L / "lock.json", files)
