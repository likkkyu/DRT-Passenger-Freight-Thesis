from pathlib import Path
import json,tarfile,hashlib
d=Path(__file__).resolve().parent
s=d.parent/'thesis_stage1_20261221'
root=d.parents[1]
files=list(map(Path,json.loads((s/'frozen.json').read_text())))
files+=[(s/f).relative_to(root) for f in ['engine.py','protocol.py','model.py','paired.py','stage1.py','frozen.json']]
files+=[(d/'compare_idle.py').relative_to(root),Path('experiments/evaluation_alignment_20261103/snapshot/nets/__init__.py')]
with tarfile.open(d/'code.tgz','x:gz') as tar:
    for p in files:
        tar.add(root/p,arcname=str(p),recursive=False)
print(hashlib.sha256((d/'code.tgz').read_bytes()).hexdigest(),len(files))
