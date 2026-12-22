"""Reproduce the fixed-cap comparison, paired uncertainty, and previous schedule reconciliation."""
from pathlib import Path
import pandas as pd,numpy as np
H=Path(__file__).resolve().parent
E=H.parent/'fleet_chain_20261219';U=H.parent/'trip_supply_20261213'
read=lambda f:pd.read_csv(f,encoding='utf-8-sig')
ix=['scene','rep']
a=read(H/'audit.csv.gz').sort_values(ix+['label']);p=read(H/'pairs.csv.gz').set_index(ix).sort_index()
assert len(a)==3840 and len(p)==960 and p.index.is_unique and list(p.index)==[(i,j)for i in sorted(a.scene.unique()) for j in range(30)]
by={k:g.set_index(ix).sort_index() for k,g in a.groupby('label')}
assert all(z.index.equals(p.index) for z in by.values())
for x in by.values():
    assert x.early.sum()==0 and (x.accepted==x.cargo).all()
s=a.groupby('label').sum(numeric_only=True)
for nm,k,den in [('coverage','paxok','base_n'),('served_pct','paxok','pax'),('late5_pct','own5','pax'),('over_pct','overtime','trip'),('late_pct','late_return','trip'),('conn_pct','depart_late','connections')]:
    s[nm]=s[k]*100/s[den]
for k in ['km','cost','pay','duration','dual','pay10','full','timely','full10']:
    s[k+'_mean']=s[k]/960
s.to_csv(H/'levels.csv')
print(s[['paxok','own5','ride','pickup','depart_5','caps','coverage','served_pct','late5_pct','over_pct','late_pct','conn_pct','km_mean','duration_mean','pay_mean']].round(5).to_string())
print('event count',s.events.sum(),'legs',s.legs.sum())
for k in ['BA','DC','AC','BD','BC']:
    for col in ('cargo','both','duration','km','overtime','pay','paxok','dual','pay10'):
        assert np.allclose(p[k+'_'+col],by[k[0]][col]-by[k[1]][col])
    print(k,'total / mean')
    for col in ['km','duration','overtime','cargo','both','paxok']:
        v=p[k+'_'+col];print(col,round(v.sum(),6),round(v.mean(),6))
z=p.groupby(level=0).mean()
z.to_csv(H/'scene_mean.csv')
for col in ['comp_pay','comp_dual','comp_pay10','cost_shared_pay','BD_paxok','BA_pay','DC_pay']:
    v=z[col];loo=(v.sum()-v)/31
    print(col,'scene +/0/-',sum(v>1e-6),sum(abs(v)<=1e-6),sum(v< -1e-6),'median',v.median(),'omit one',loo.min(),loo.max(),'range',v.min(),v.max())
print('compensation components',[(p['BA_'+k]-p['DC_'+k]).mean() for k in ['cargo','both','km','duration','overtime']])
print('all-cost threshold per delivered assuming constant behavior', (p.BD_km+13.4*p.BD_overtime).sum()/p.BD_cargo.sum())
print('shared gap <=0',sum(p.cost_shared_pay<=0),'net pax <=0',sum(p.BD_paxok<=0))
# same sequence of random draws as paired.py, scene then replicate with replacement
rng=np.random.default_rng(261212);ns=10000;ii=rng.integers(32,size=(ns,32,1))
mat=pd.concat([p]+[by[g][['pax','paxok','trip','overtime','late_return','own5','pay']].add_prefix(g+'_')for g in by],axis=1)
assert mat.columns.is_unique
m=mat.to_numpy(dtype=float)
q=np.zeros((10001,m.shape[1]));q[0]=m.sum(axis=0)
for i in range(0,ns,100):
    indices=ii[i:i+100]*30+rng.integers(30,size=(100,32,30))
    weights=np.array([np.bincount(j,minlength=960) for j in indices.reshape(100,-1)])
    q[i+1:i+101]=weights@m
q=pd.DataFrame(q,columns=mat.columns)
res=[]
def report(key,v):
    assert np.isfinite(v).all(),key
    l,r=np.percentile(v[1:],[2.5,97.5])
    res.append([key,v[0],l,r])
for suf in ['pay','dual','pay10']:
    for key in ['cost_pure','cost_shared','cost_one_side','comp','BA','DC']:
        k=key+'_'+suf;report(k,q[k]/960)
    report('ratio_'+suf,100*q['comp_'+suf]/q['cost_pure_'+suf])
    for key,g in [('pure','AC'),('shared','BD'),('one_side','BC')]:
        report('unit_'+key+'_'+suf,q['cost_'+key+'_'+suf]/q[g+'_paxok'])
    report('unit_diff_'+suf,q['cost_shared_'+suf]/q.BD_paxok-q['cost_pure_'+suf]/q.AC_paxok)
for tag in ['AC','BD','BC','BA','DC']:
    for name in ['km','duration','paxok','cargo','both','overtime']:
        report(tag+'_'+name,q[tag+'_'+name]/960)
    report(tag+'_coverage',100*q[tag+'_paxok']/q.base_n)
    for num,den in [('paxok','pax'),('overtime','trip'),('late_return','trip'),('own5','pax')]:
        rat=lambda b:q[b+'_'+num]/q[b+'_'+den]
        report(tag+'_rate_'+num,100*(rat(tag[0])-rat(tag[1])))
report('change_paxok',q.paxok_change/960)
report('change_coverage',100*q.paxok_change/q.base_n)
out=pd.DataFrame(res,columns=['metric','mean','lower95','upper95']).set_index('metric')
out.to_csv(H/'intervals.csv')
print(out.round(6).to_string())
ind=read(U/'runs.csv.gz');ind=ind[ind.supply=='full']
def ch6(a,name):
    pure=a[a.arm=='B1'].set_index(ix).sort_index()
    for g,d in a[a.arm=='B3'].groupby('guard'):
        d=d.set_index(ix).sort_index()
        assert d.index.equals(pure.index) and (d.reserve==20).all()
        delta=d[['km','overtime','paxok','late_return']]-pure[['km','overtime','paxok','late_return']]
        net=8*d.cargo-delta.km-13.4*delta.overtime
        print(name,g,len(d),'delivered/both',d.cargo.sum(),d.both.sum(),'delta totals',delta.sum().to_dict(),'net',net.mean(),'break-even with 1.001872/km',(1.001872*delta.km+13.4*delta.overtime).sum()/d.cargo.sum())
        if g:
            assert np.allclose(net,d.full)
            pos=net>1e-6
            print('positive with losses',sum(pos & (d.lost>0)),sum(pos),d.loc[pos,'lost'].gt(0).mean())
ch6(ind.assign(guard=False),'independent')
for name in ['audit','audit94']:ch6(read(E/(name+'.csv.gz')),name)
for g in 'BD':
    v=by[g];pos=v.full>1e-6
    print(g,'positive with losses',sum(pos&(v.lost>0)),sum(pos),v.loc[pos,'lost'].gt(0).mean())
