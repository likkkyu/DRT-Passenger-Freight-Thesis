from common import *
from insert import chargetime
import pandas as pd
k=read(out/'plans.json')
assert len(k)==160
records=[]
for x in scenes:
    d,tt,o,a=setup(x)
    for pr in [r for r in k if r['scene']==x['scene']]:
        m=tt if pr['arm'] in ['fit','buffer'] else o
        assert len(pr['ref'])==len(pr['routes'])==len(x['ref'])
        assert sorted(sum(pr['ref'],[]))==sorted(sum(x['ref'],[]))
        seq=sum(pr['routes'],[]);assert len(seq)==len(set(seq))
        for s,r in zip(pr['ref'],pr['routes']):
            assert len(s)>=8 and [j for j in r if a[j,2]]==s
            res=chargetime(r,m,d,a);bas=chargetime(s,m,d,a)
            assert res and bas and max(res[1][v]-bas[1][v] for v in bas[1])<=5.006
        assert {v for v in seq if v<=50 and a[v,3]}.issubset(set(x['cargo']))
        assert len([v for v in seq if v<=50 and a[v,3]])==pr['n']
    raw=[r for r in read(out/'seedplans.json') if r[0]==3 and r[2]==x['scene']]
    original={v:t for r in x['ref'] for v,t in chargetime(r,o,d,a)[1].items()}
    for _,seed,i,err,ref in raw:
        ok=all(chargetime(r,tt,d,a) and all(t-original[v]<=5.006 for v,t in chargetime(r,tt,d,a)[1].items()) for r in ref)
        assert sorted(sum(ref,[]))==sorted(sum(x['ref'],[]))
        assert ok==(err==0.)
        records.append([seed,i,ok])
pd.DataFrame(records,columns=['seed','scene','ok']).to_csv(out/'strict.csv',index=False)
z=pd.read_csv(out/'runs.csv.gz').query("scenario=='affine' and arm=='buffer'").set_index(['mode','scene','rep']).sort_index()
z['km_add']=z.km-z.loc['P'].km.reindex(z.index.droplevel(0)).to_numpy()
z['ot_add']=z.overtime-z.loc['P'].overtime.reindex(z.index.droplevel(0)).to_numpy()
z['full']=8*z.cargo-z.km_add-13.4*z.ot_add
z['timely']=8*z.both-z.km_add-13.4*z.ot_add
z['offered_runs']=z.cargo>0
z['service_loss']=(z.full< -1e-6)&z.offered_runs
y=z.groupby(level=0).mean(numeric_only=True)
y['loss_cond']=y.service_loss/y.offered_runs
y['breakeven']=(y.km_add+13.4*y.ot_add)/y.cargo
y.to_csv(out/'settlement.csv')
print(y[['km_add','ot_add','full','timely','offered_runs','loss_cond','breakeven']].round(3))
assert np.allclose(y.full,pd.read_csv(out/'summary.csv').query('scenario=="affine" and arm=="buffer"').set_index('mode').sort_index().income)
