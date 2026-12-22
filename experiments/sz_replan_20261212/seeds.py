"""Four additional independent search seeds. Hold passenger slots, freight seed and road draws fixed."""
import subprocess as sp,os
from multiprocessing import Pool
from insert import make
from execute import process
from common import *
import pandas as pd
def run(job):
    arm,seed=job
    prog=os.environ['REPLAN_BIN']
    with open(out/'input.txt','r') as f:
        raw=sp.check_output([prog,'24000',str(arm),str(seed)],stdin=f,text=True).splitlines()
    assert len(raw)==32
    rows=[]
    for x,line in zip(scenes,raw):
        parts=line.split();assert int(parts[0])==x['scene']
        seq=iter(map(int,parts[3:]));ref=[[next(seq) for j in range(n)] for n in seq]
        rows.append([arm,seed,x['scene'],float(parts[1]),ref])
    return rows
def actions(job):
    flag,seed,scene,err,ref=job
    arm=['old','fit','buffer','strict','oldbuf'][flag]
    x=next(k for k in scenes if k['scene']==scene)
    plan=make((x,arm,ref))
    data=process(('affine',json.loads(json.dumps(plan))))[0]
    return [[seed,*r] for r in data if r[4] in ('P','M0','M10')]
if __name__=='__main__':
    with Pool(3) as proc:
        raw=read(out/'seedplans.json') if os.getenv('REUSE') else [r for rs in proc.map(run,[(arm,seed) for seed in range(5) for arm in range(5)],chunksize=1) for r in rs]
        (out/'seedplans.json').write_text(json.dumps(raw))
        print(pd.DataFrame([r[:4] for r in raw],columns=['arm','seed','scene','error']).groupby(['arm','seed']).error.agg(lambda v:(v>0).sum()),flush=True)
        for flag,seed,scene,err,ref in raw:
            if seed==0 and flag!=3:assert ref==next(r['ref'] for r in read(out/'plans.json') if r['scene']==scene and r['arm']==['old','fit','buffer','strict','oldbuf'][flag])
        jobs=[r for r in raw if r[0]!=3 and r[1]>0 and r[3]==0]
        extra=[r for z in proc.map(actions,jobs,chunksize=6) for r in z]
    base=pd.read_csv(out/'runs.csv.gz').query('scenario=="affine" and arm!="frozen" and mode in ["P","M0","M10"]')
    add=pd.DataFrame(extra,columns=['seed',*base.columns])
    base['seed']=0
    z=pd.concat([base,add],ignore_index=True)
    z.to_csv(out/'seedruns.csv.gz',index=False)
    z['value']=8*z.cargo-z.km-13.4*z.overtime
    z['income']=z.value-z.groupby(['arm','scene','rep','seed']).value.transform('first')
    assert z[z['mode']=='P'].income.abs().max()<1e-8
    common=z.groupby('scene').size();z=z[z.scene.isin(common[common==4*5*30*3].index)]
    print("common scenes",z.scene.nunique())
    m=z.groupby(['arm','seed','mode']).mean(numeric_only=True)
    for k,d in [('overtime','trips'),('ride','pax'),('either','pax')]:m[k]=m[k]/m[d]*100
    m.to_csv(out/'seedsummary.csv')
    print(m[['planned','both','overtime','ride','either','income']].round(3))
