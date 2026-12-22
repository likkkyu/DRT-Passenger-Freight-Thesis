"""Check all original and recompiled plans without writing to the archived result."""
from pathlib import Path
import sys, json
from multiprocessing import Pool
root=Path(__file__).resolve().parents[1]/'sz_replan_20261212'
sys.path.insert(0,str(root))
from insert import make,plans
if __name__=='__main__':
    jobs=plans()
    with Pool(3) as pool:
        rows=json.loads(json.dumps(pool.map(make,jobs,chunksize=4)))
    assert len(rows)==160 and rows==json.loads((root/'plans.json').read_text())
    for arm in ['frozen','old','fit','buffer','oldbuf']:
        xs=[r for r in rows if r['arm']==arm]
        print(arm,len(xs),sum(r['n'] for r in xs))
    print('matched all 160 plans')
