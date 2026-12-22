"""Reconcile archived greedy routes only. No fitting, training or live queue access."""
import csv
import gzip
import hashlib
import json
import time
from pathlib import Path
from model import Scenario, evaluate, legacy, require

D = Path(__file__).resolve().parent
F = D.parent/'wtc_four_20261221/frozen'
O = D.parents[1]/'outputs'
P = O/'wtc_autodl_split_20261221/progress_2041/outputs'
SOURCE = {25: O/'wtc_shared_decoder_20261221/formal',
          50: P/'wtc_autodl2_20261221',
          100: O/'wtc_autodl_20261221/progress_1639/cloud_1639',
          200: P/'wtc_autodl_20261221'}


def run():
    results = []
    ref = D.parents[1]/'wtc2027_zh/核验_每档200例_20261221/audit800.csv'
    with ref.open(encoding='utf-8-sig') as f:
        plans = {(int(a['n']),int(a['i'])):a for a in csv.DictReader(f)}
    index = json.loads((F/'index.json').read_text())
    for n, base in SOURCE.items():
        spec = Scenario(n, (n+5)//6)
        p = json.loads((D.parents[1]/index['config'][str(n)]).read_text())['profile']
        errors = []
        with gzip.open(F/f'n{n}.jsonl.gz', 'rt') as stream:
            for line in stream:
                case = json.loads(line)
                i = case['i']
                file = base/f'raw/{n}/{i:03d}_DRL_0.json'
                if i < 0 or not file.is_file():
                    continue
                raw = json.loads(file.read_text())
                seq = raw['best']['actions']
                a = raw['best']['audit']
                require(raw['scenario']==case['scenario'] and case['n']==n, 'sample mismatch')
                require(hashlib.sha256(json.dumps(seq).encode()).hexdigest()==plans[n,i]['plan_sha'],
                        'unexpected sequence')
                r = evaluate(case['sample'], seq, spec)
                for key, other in [('pax','passenger'), ('cargo','cargo'), ('trips','trips'),
                                   ('rejected','unserved'),('km','km'),('energy_kwh','energy'),
                                   ('cargo_late_min','cargo_late_min'), ('cargo_ontime','ontime_cargo')]:
                    require(abs(r[key]-a[other]) < 1e-8, key)
                errors.append(abs(legacy(r,p)-a['objective']))
                time.sleep(.02)
        require(errors and max(errors)<1e-7, 'cost mismatch')
        results.append(dict(n=n, checked=len(errors), max_J_error=max(errors),
                            energy_bound=spec.limits()[0], delay_bound=spec.limits()[1], cap=spec.cap))
    return results


if __name__=='__main__':
    rows = run()
    print(rows)
    with (D/'reconciled.csv').open('x', newline='') as out:
        w = csv.DictWriter(out, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
