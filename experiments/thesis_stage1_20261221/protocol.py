"""Shared gates for selection, source integrity and split isolation."""
import csv
import hashlib
import json
import math
from pathlib import Path
from model import require

D = Path(__file__).resolve().parent
ROOT = D.parents[1]
FROZEN = json.loads((D/'frozen.json').read_text())
TIMING = next(ROOT/path for path in FROZEN if path.endswith('/timing/decoder.py')).parent
PHASE = 'strict-planar-1'


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def save(path, value):
    data = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)
    with path.open('x') as f:
        f.write(data+'\n')


def verify():
    require(__debug__, 'frozen decoder requires assertions')
    require(Path.cwd()==ROOT, 'run from project root')
    for name, digest in FROZEN.items():
        require(sha(ROOT/name)==digest, f'input changed: {name}')


def historical(n, epoch):
    with (D.parent/'static_lineage_audit_20261221/checkpoints.csv').open(encoding='utf-8-sig') as f:
        rows = [r for r in csv.DictReader(f) if int(r['n'])==n and int(r['epoch'])==epoch
                and Path(r['file']).name in ('model_best.pt', 'model_best_service.pt')]
    require(len(rows)==1, 'unexpected checkpoint')
    return rows[0]


def batches(size, width):
    require(width >= 2 and size >= 2, 'at least two examples for leave-one-out')
    # Keep all samples. A one-element tail joins its predecessor.
    i = 0
    while i < size:
        stop = min(i+width, size)
        if stop == size-1:
            stop += 1
        yield slice(i, stop)
        i = stop


def seeds(epochs):
    require(1 <= epochs <= 10000, 'epochs')
    return dict(validation=713020001, test=713020002, development=713020003,
                **{f'train_{ep}':713030000+ep for ep in range(1, epochs+1)})


class Splits:
    def __init__(self, plan):
        require(len(set(plan.values()))==len(plan), 'seed overlap')
        self.plan, self.ids, self.seen = plan, {}, set()

    def add(self, key, cases):
        require(key in self.plan and key not in self.ids and len(cases)>0, 'split')
        fields = ('depot','loc','node_type','time_windows','demand_passenger','demand_cargo')
        ids = [hashlib.sha256(json.dumps([x[k] for k in fields],allow_nan=False,
                                        separators=(',',':')).encode()).hexdigest() for x in cases]
        require(len(set(ids))==len(ids) and self.seen.isdisjoint(ids), 'sample overlap')
        self.seen.update(ids)
        self.ids[key] = ids
        return ids


def selection(rows, expected, priority):
    """All rows must come from the strict replay path and match the validation manifest."""
    require(expected and len(set(expected))==len(expected), 'empty or duplicate validation')
    require([r['id'] for r in rows]==expected, 'partial or wrong validation set')
    for r in rows:
        require(r.get('verified') is True and math.isfinite(r['loss_cost']), 'failed replay')
        require(r['pax']+r['cargo']+r['rejected']==r['n'], 'unresolved')
    def total(k):
        return sum(r[k] for r in rows)
    primary = (total('pax_rejected'), total('cargo_rejected')) if priority=='passenger' else (total('rejected'),)
    return (*primary, total('loss_cost'))


def advantage(cost):
    # Center before multiplying by B/(B-1). Same as subtracting other-sample mean.
    b = cost.numel()
    require(cost.ndim==1 and b > 1, 'invalid policy batch')
    x = cost.detach().double()
    return ((x-x.mean())*(b/(b-1))).to(cost.dtype)


def preserves_coverage(anchor, result):
    return (result['pax'] >= anchor['pax'] and
            result['pax']+result['cargo'] >= anchor['pax']+anchor['cargo'] and
            result['cargo_ontime'] >= anchor['cargo_ontime'])
