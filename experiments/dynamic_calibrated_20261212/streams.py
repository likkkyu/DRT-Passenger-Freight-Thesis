"""Four further release schedules on the same 32 x 30 traffic draws, zero extra slack."""
import simulate as sim
from simulate import HERE,scenes,simulate,Pool
import gzip,json
import pandas as pd
from verify import verify,inputs
def check(job):
    seed,i=job
    sim.RELEASE=seed
    sim.case.cache_clear()
    import verify as v
    v.RELEASE=seed
    inputs.cache_clear()
    batch=[]
    for j in range(30):
        for a in ['A1','A2','A3','B1','B2','B3']:
            row=simulate(i,j,a,fast=True)
            data=json.loads(json.dumps(row))
            y,_=verify(data)
            batch.append(dict(stream=seed,**y))
    pd.DataFrame(batch).to_csv(HERE/f'streams/{seed}_{i}.csv',index=False)
    return seed,i
if __name__=='__main__':
    (HERE/'streams').mkdir(exist_ok=True)
    with Pool(4) as pool:
        for ans in pool.imap_unordered(check,[(k,x['scene']) for k in range(1,5) for x in scenes]):print(ans,flush=True)
