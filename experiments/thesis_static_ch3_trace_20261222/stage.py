from recompute import *
sys.path.insert(0,str(E/'thesis_static_ch4_trace_20261222'))
import replay as ck
from types import SimpleNamespace as NS
import numpy as np
import pandas as pd
def matrix(x,road=True):
    a=lambda k:x[k].double().numpy()
    if road:
        km=a('road_distance_matrix_km');tm=a('road_travel_time_matrix_hours')*60
    else:
        xy=np.vstack([a('depot'),a('loc')])
        km=np.linalg.norm(xy[:,None,:]-xy[None,:,:],axis=2)*10
        tm=km*2.4
    return NS(i=-1,k=km,t=tm,w=np.vstack([[10,16],a('time_windows')])*60-600,
        p=np.rint(np.r_[0,a('demand_passenger')*15]).astype(int),g=np.rint(np.r_[0,a('demand_cargo')*20]).astype(int))
def audit(s,rs,source=None):
    q=ck.replay(s,rs)
    if source:
        assert q.done==source['completed'] and q.trips==source['vehicles']
        assert abs(q.energy-source['energy'])<1.e-5 and abs(q.dist-source['distance'])<1.e-6
    a=ck.metrics(q);a.pop('i')
    waits=[v[0]-s.w[k,0]for k,v in q.p.items()]
    late=0.
    for r,t in zip(rs,q.rows):
        u=0;d=t.start
        for v in r:
            arr=d+s.t[u,v]
            if s.p[v]<0:late+=max(0.,arr-s.w[v,1])
            d=max(arr,s.w[v,0])+3;u=v
    cf=.06*q.late+.12*max(0,q.late-30)+.18*max(0,q.late-60)
    J=q.energy/profile['energy_cost_raw']+2.5*(late*.6/profile['passenger_delivery_delay_cost_raw']+cf/profile['cargo_delay_cost_raw'])+q.trips/3+575*(50-q.done)
    if source:assert abs(J-source['objective'])<1.e-5,(J,source['objective'])
    a.update(J=J,served=q.done,rate=2*q.done,wait=np.mean(waits) if waits else None,
             p90=np.quantile(waits,.9) if waits else None,ride=np.mean([v[1]for v in q.p.values()]) if q.p else None)
    return q,a
def ci(d,seed=26120787):
    a=np.array(d);ix=np.random.default_rng(seed).integers(0,len(a),(20000,len(a)))
    return [a.mean(),*np.quantile(a[ix].mean(1),[.025,.975])]
def main(out):
    rd=data()
    bas=read(H/'共同场景结果.json')
    assert sha(A/'cases.pt')==bas['case_sha256']
    flat=torch.load(A/'cases.pt',map_location='cpu',weights_only=True)
    assert len(flat)==32 and len(rd)==33 and len(bas['rows'])==160
    allrows=[];flows=[];seen=set();ledger={}
    def append(dataset,i,s,arm,rs,cost,t1,t2):
        assert (dataset,i,arm) not in seen;seen.add((dataset,i,arm))
        fam='neural' if arm.startswith('trained') or arm.isdigit() else arm.split('_')[0]
        for j,tag in enumerate(['initial','final']):
            q,m=audit(s,rs[j],cost[j])
            allrows.append(dict(pool=dataset,i=i,arm=arm,family=fam,stage=tag,**m,construction=t1,search=t2,elapsed=t1+t2))
            if j==0:a=q
        assert q.done>=a.done
        same=a.p.keys()&q.p.keys()
        flows.append(dict(pool=dataset,i=i,arm=arm,family=fam,gain=q.done-a.done,newp=len(q.p.keys()-a.p.keys()),lostp=len(a.p.keys()-q.p.keys()),
            newg=len(q.g.keys()-a.g.keys()),lostg=len(a.g.keys()-q.g.keys()),ok_gain=len(q.ok-a.ok),ok_lost=len(a.ok-q.ok),common=len(same),
            pick_later5=sum(q.p[k][0]-a.p[k][0]>5+ck.T for k in same),ride_longer5=sum(q.p[k][1]-a.p[k][1]>5+ck.T for k in same),
            unchanged=int(q.rs==a.rs),fleet=q.fleet-a.fleet,trips=q.trips-a.trips,dist=q.dist-a.dist))
        return q
    for x in bas['rows']:
        i=x['scene']
        append('flat',i,matrix(flat[i],False),x['arm'],[x['initial_routes'],x['final_routes']],[x['initial'],x['final']],x['construction_seconds'],x['search_seconds'])
    contrast=[]
    for i in range(1,33):
        s=matrix(rd[i]);f=P/f'road_results/scene_{i:03}.json'
        y=read(f);ledger[str(f.relative_to(E.parent))]=sha(f)
        plans={}
        for arm,x in y.items():
            stages=[x[k]for k in ['initial','final']]
            plans[arm]=append('road',i,s,arm,[z['routes']for z in stages],[z['cost']for z in stages],x['seconds'],x['wall']-x['seconds'])
        def compare(l,r):
            b=plans[l];a=plans[r]
            return [b.p[k][0]-a.p[k][0]for k in b.p.keys()&a.p.keys()]
        d=compare('passenger','slack')
        contrast.append(dict(i=i,pax=len(d),p_minus_s=np.mean(d),earlier=sum(v<-.006 for v in d),later=sum(v>.006 for v in d),
             later5=sum(v>5+.006 for v in d),net_minus_deadline=np.mean([np.mean(compare(k,'deadline'))for k in plans if k.isdigit()])))
    assert len(allrows)==704 and len(seen)==352
    table(out/'routes.csv',allrows);table(out/'changes.csv',flows);table(out/'pickup.csv',contrast)
    df=pd.DataFrame(allrows)
    by=df.groupby(['pool','stage','family','i']).mean(numeric_only=True)
    summary=by.groupby(level=[0,1,2]).mean()
    summary.to_csv(out/'means.csv')
    z=read(HERE/'word.json')['tables'];cells=[]
    for j,(pool,arms,columns) in enumerate([('flat',['nearest','insertion','neural'],[('initial','rate'),('initial','J'),('final','rate'),('final','J')]),('road',['neural','deadline','passenger','slack'],[('final',k)for k in ['served','wait','p90','ride']])]):
        for k,key in enumerate(arms):
            for (stage,col),word in zip(columns,z[j][1+k][1:],strict=True):
                v=summary.loc[(pool,stage,key),col]
                assert abs(v-float(word))<=.5*10**(-len(word.split('.')[1]))+1.e-7,(pool,key,col,v,word)
                cells.append(dict(table=2+j,family=key,stage=stage,col=col,word=word,actual=v))
    table(out/'cells.csv',cells)
    for path in [H/'共同场景结果.json',H/'共同场景对照.py',A/'cases.pt',P/'road_results/protocol.json',HERE/'word.json',Path(ck.__file__)]:
        ledger[str(path.relative_to(E.parent))]=sha(path)
    write(out/'inputs.json',ledger)
    print('Word',len(cells))
    print(summary.loc['road'][['served','pax','goods','timely','trips','km','wait','ride','J']].round(3))
    print({k:ci([r[k]for r in contrast])for k in ['p_minus_s','net_minus_deadline']})
if __name__=='__main__':main(start())
