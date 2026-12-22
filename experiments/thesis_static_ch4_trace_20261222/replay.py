"""Read archived Shenzhen routes. Time origin 10:00, minutes. Nodes use 1..50 and 51..100."""
import csv, json, hashlib, gzip, sys, random, itertools
from pathlib import Path
from types import SimpleNamespace as NS
from statistics import mean
from collections import Counter,defaultdict
import torch,numpy as np
if not __debug__: raise RuntimeError("Enable assertions")
torch.set_num_threads(1)
D=Path(__file__).resolve().parent
E=D.parent
ROAD=E/'shenzhen_real_road_20261112'
POOL=ROAD/'road_native_formal_test_v1_seed2026111401_n128.pt'
PAX=E/'drt_energy_20261202/formal'
MATCH=E/'shenzhen_low_carbon_20261119/matched_formal_20261126'
T=.006
Z=1e-7
files={}
def digest(p):
    h=hashlib.sha256(p.read_bytes()).hexdigest()
    files[str(p.relative_to(E))]=h
    return h
def read(p):
    digest(p)
    with (gzip.open(p) if p.suffix=='.gz' else p.open()) as f:return json.load(f)
def write(out,n,rows):
    with (out/n).open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def save(out,n,x):
    with (out/n).open('x') as f:json.dump(x,f,ensure_ascii=False,indent=1,default=lambda z:z.item())
def fresh():
    path=D/sys.argv[1];path.mkdir();return path
Q=read(PAX/'protocol.json')
M=read(MATCH/'protocol.json')
assert digest(POOL)==Q['pool']==M['test_pool_sha256']
pool=torch.load(POOL,map_location='cpu',weights_only=True)['data']
assert len(pool)==128
ix=Q['indices']
assert ix==sorted(random.Random(26120291).sample(range(128),32))
def sample(i):
    s=pool[i];a=lambda k:s[k].double().numpy()
    tw=np.vstack(([10.,16.],a('time_windows')))*60-600
    km=a('road_distance_matrix_km');tm=a('road_travel_time_matrix_hours')*60
    assert np.allclose(km*2.4,tm) and np.min(km)>=0
    p=np.r_[0,a('demand_passenger')*15];g=np.r_[0,a('demand_cargo')*20]
    assert np.allclose(p,np.rint(p)) and np.allclose(g,np.rint(g))
    assert np.array_equal(p[1:51],-p[51:]) and np.array_equal(g[1:51],-g[51:])
    assert np.all((p[1:51]>0)^(g[1:51]>0))
    assert np.array_equal(p[1:]!=0,a('node_type')==1)
    return NS(i=i,w=tw,k=km,t=tm,p=np.rint(p).astype(int),g=np.rint(g).astype(int))
def restore(rs,ids):
    n=len(ids);assert len(set(ids))==n and all(0<=j<50 for j in ids)
    assert all(1<=v<=2*n for r in rs for v in r)
    return [[ids[(v-1)%n]+1+50*(v>n) for v in r] for r in rs]
def replay(s,rs,depart=None,cap=20):
    assert 1<=len(rs)<=9
    seen=set();p={};g={};together=set();rows=[];mixed=set()
    excess=0.;energy=0.;dist=0.;joint=0.;wait=0.;late=0.
    for j,r in enumerate(rs):
        assert len(r)>=8 and len(r)%2==0
        d=max(0.,s.w[r[0],0]-s.t[0,r[0]]) if depart is None else depart[j]
        assert d>=-Z
        start=d;u=0;load=kg=0;active={};length=0.;goods=set();passengers=[]
        for v in r+[0]:
            ds=s.k[u,v];length+=ds
            if load and kg and ds>0:
                together.update(i for i in active if s.g[i]);joint+=ds
            energy+=ds*.18*(1+(65*load+kg)/10000)
            arr=d+s.t[u,v]
            if not v:break
            assert 1<=v<=100 and v not in seen
            seen.add(v)
            a=max(arr,s.w[v,0]);wait+=a-arr
            if s.p[v]:passengers.append(v)
            if v<=50:
                active[v]=a
                excess=max(excess,a-s.w[v,1])
            else:
                k=v-50;b=active.pop(k)
                if s.p[k]:
                    ride=a-b-3
                    excess=max(excess,ride-min(s.t[k,v]+30,70))
                    p[k]=(b,ride,a,j)
                else:
                    goods.add(k)
                    g[k]=(b,arr,j,max(0.,arr-s.w[v,1]),max(0.,b-s.w[k,1]))
                    late+=g[k][3]
            kg+=s.g[v];load+=s.p[v]
            assert 0<=kg<=cap and 0<=load<=15 and len(active)<=6
            d=a+3;u=v
        assert not active and load==kg==0
        excess=max(excess,arr-start-180,arr-360)
        dist+=length
        rows.append(NS(start=start,end=arr,km=length,g=goods,seq=passengers))
        if passengers:mixed.update(goods)
    assert excess<=T+Z,(s.i,excess)
    assert len(seen)==2*(len(p)+len(g))
    fleet=max(sum(x.start<=y.start<x.end+5 for x in rows) for y in rows)
    ok={k for k,v in g.items() if max(v[3:])<=T+Z}
    return NS(i=s.i,rs=rs,p=p,g=g,kgkm=sum(s.g[v]*s.k[v,v+50]for v in mixed),ok=ok,
              rows=rows,excess=excess,dist=dist,energy=energy,mixed=mixed,co=together,joint=joint,
              late=late,wait=wait,fleet=fleet,n=len(g),trips=len(rs),done=len(p)+len(g))
def base(s):
    x=read(PAX/f'scene_{s.i:03}.json')['pax']
    q=replay(s,restore(x['routes'],x['keep']))
    assert not q.g and set(q.p)=={int(k)+1 for k in x['passengers']}
    return q
def delta(a,b):
    assert a.p.keys()==b.p.keys()
    return np.array([[b.p[k][j]-v[j] for j in range(3)] for k,v in sorted(a.p.items())])
def diff(a,b):
    d=delta(a,b);z=np.maximum(0,d)
    return dict(up=z[:,0].mean(),ride=z[:,1].mean(),down=z[:,2].mean(),
        up90=np.percentile(z[:,0],90),ride90=np.percentile(z[:,1],90),
        early5=sum(d[:,0]<-5-T),ride5=sum(d[:,1]>5+T),ride10=sum(d[:,1]>10+T),
        down5=sum(d[:,2]>5+T),early=sum(d[:,0]<-T),later=sum(d[:,0]>T),
        any_worse=sum((np.abs(d[:,0])>T)|(d[:,1]>T)|(d[:,2]>T)),
        max_up=z[:,0].max(),max_ride=z[:,1].max(),max_down=z[:,2].max())
def metrics(q):
    return dict(i=q.i,pax=len(q.p),goods=q.n,timely=len(q.ok),late=q.late,
        mixed=len(q.mixed),co=len(q.co),kgkm=q.kgkm,share_km=q.joint,km=q.dist,
        energy=q.energy,trips=q.trips,fleet=q.fleet,over_s=60*q.excess)
def check(q,log):
    c=log['cost']
    assert (q.done,q.trips)==(c['completed'],c['vehicles'])
    assert abs(q.dist-c['distance'])<Z and abs(q.energy-c['energy'])<Z
    assert log['audit']['valid']
