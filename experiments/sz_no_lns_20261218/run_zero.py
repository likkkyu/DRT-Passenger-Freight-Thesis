"""Ablate the initial LNS only. Reuse the archived constructors and replay engine."""
from pathlib import Path
import hashlib
import io
import json
from multiprocessing import Pool
import subprocess
import sys
import time
import numpy as np

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent / 'sz_confirm_20261218'
sys.path.insert(0, str(SOURCE))
import stage1
sys.path.insert(0, str(SOURCE))
import stage2
assert Path(stage1.__file__).parent == Path(stage2.__file__).parent == SOURCE

def verify_sources():
    for manifest in ['locked.sha256', 'replay.sha256', 'archive.sha256']:
        for line in (SOURCE / manifest).read_text().splitlines():
            expected, file = line.split(maxsplit=1)
            assert hashlib.sha256((SOURCE / file).read_bytes()).hexdigest() == expected, file

def initialize():
    stage2.init()
    assert stage1.c is stage2.c
    stage2.D = ROOT
    assert stage2.D != SOURCE

def replan(scene, routes, data, steps):
    payload = io.StringIO()
    print(scene, len(routes), file=payload)
    for route in routes:
        print(len(route), *route, file=payload)
    for matrix in data:
        np.savetxt(payload, matrix, fmt='%.15g')
    result = subprocess.check_output([str(SOURCE / 'plan'), str(steps), '2'],
                                     input=payload.getvalue(), text=True, timeout=45).split()
    assert int(result[0]) == scene
    sequence = iter(map(int, result[3:]))
    revised = [[next(sequence) for _ in range(count)] for count in sequence]
    assert len(revised) == len(routes) and min(map(len, revised)) >= 8
    assert sorted(sum(revised, [])) == sorted(sum(routes, []))
    return revised, float(result[1]), float(result[2])

def build_plan(source):
    scene = source['scene']
    routes = source['raw']
    plan = {k: source[k] for k in ('scene','key','passengers','cargo','forced','initial')}
    plan.update(ref=routes, after=source['initial'], steps=0)
    audit = stage1.audit_routes(stage1.c.pool[scene], routes, stage1.c.p['config'], vehicles=9)
    assert audit['valid'] and audit['completed'] == plan['after']['completed']
    assert len(routes) <= 9 and all(len(r) >= 8 for r in routes)
    if routes:
        data = stage1.c.setup(plan)
        raw, violation, _ = replan(scene, routes, data, 0)
        assert raw == routes
        stage1.audit(scene, dict(plan, buffer=raw, bad=violation))
        plan['raw_bad'] = violation
    else:
        plan['raw_bad'] = None
    if len(routes) < 2:
        return dict(plan, bad=1, reason='too_few_trips')
    revised, violation, score = replan(scene, routes, data, 24000)
    plan.update(buffer=revised, bad=violation, soft=score)
    stage1.audit(scene, plan)
    return plan

def run_scene(scene):
    path = Path('dev' if stage2.dev else 'plans') / f'{scene}.json'
    jobs = json.loads((SOURCE / path).read_text())
    assert set(jobs) == set(stage1.ARMS)
    if stage2.dev:
        for old in jobs.values():
            if len(old['ref']) >= 2:
                check, violation, _ = replan(scene, old['ref'], stage1.c.setup(old), 24000)
                assert check == old['buffer'] and violation == old['bad']
    plans = {key: build_plan(old) for key, old in jobs.items()}
    with (ROOT / path).open('x') as f:
        json.dump(plans, f, allow_nan=False)
    return stage2.run(scene)

if __name__ == '__main__':
    verify_sources()
    for folder in (('dev','pilot_replay') if stage2.dev else ('plans','results')):
        (ROOT / folder).mkdir(exist_ok=True)
    start = time.monotonic()
    if stage2.dev:
        initialize()
        for index in [6,12,13]:
            print('pilot', run_scene(index), flush=True)
    else:
        assert all((ROOT / 'pilot_replay' / f'{i}.gz').exists() for i in [6,12,13])
        with Pool(4, initializer=initialize) as pool:
            for count, item in enumerate(pool.imap_unordered(run_scene, range(288,352)), 1):
                print(count, item, round(time.monotonic()-start, 1), flush=True)
