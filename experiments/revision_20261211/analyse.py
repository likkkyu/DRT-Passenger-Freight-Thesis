from pathlib import Path
import sys,json,numpy as np
out=Path(__file__).resolve().parent
sys.path.insert(0,str(out.parents[1]/'thesis_research_20261107'))
from run_dynamic_stochastic_epoch import fingerprints,ThresholdEngine,C,PROFILE
from audit_dynamic_events import EPS
samples,_=fingerprints(out.parents[1]/'thesis_research_20261107'/'dynamic_stochastic_epoch_formal_20261128/cases.pt')
def read(f):return json.loads(f.read_text())
for mode,n,m in [('synthetic',32,1),('scenario',16,30)]:
    arms=['D1-SP','D2-SP']
    if m==1:arms+=['D1-SP-5','D2-SP-5']
    data=[]; delays={k:[] for k in arms}; times={k:[] for k in arms}; cargo={k:set() for k in arms}
    for i in range(n):
        if m>1:
            s=samples[i]
            engine=ThresholdEngine(s,C,PROFILE,4,vehicles=9)
        for j in range(m):
            d=read(out/f'{mode}_{i}_{j}.json')
            row=[]
            if j==0:initial=d['initial']
            assert d['initial']==initial
            for k in arms:
                r=d['results'][k]
                sv={e['node']:e for e in r['log'] if e['event']=='service'}
                pax=freight=bad=joint=total=0
                for v in sv:
                    if v>50:continue
                    a,b=sv[v],sv[v+50]
                    passenger=d['types'][v-1]==1
                    total+=passenger
                    closed=b['finish']<=360+EPS
                    if closed and d['rel'][str(v)]>EPS:
                        pax+=passenger
                        freight+=not passenger
                        if not passenger:cargo[k].add((i,j,v))
                    if m>1:
                        direct=engine.distance[v][v+50]*60/engine.c['VEHICLE_SPEED']
                        violation=passenger and b['start']-a['finish']>min(70,direct+30)+.006
                        bad+=violation
                        joint+=closed and not violation and a['start']<=(float(s['time_windows'][v-1,1])-10)*60+.006 and b['arrival']<=(float(s['time_windows'][v+49,1])-10)*60+.006
                row.append([pax,freight,pax+freight,total,bad,r['completed'],joint])
                delays[k].extend(r.get('shifts',{}).values())
                times[k].extend(e['elapsed_seconds']*1000 for e in r['epochs'])
            data.append(row)
    x=np.array(data)
    print(mode,x.sum(0))
    for k in arms:
        a=np.array(delays[k]);b=np.array(times[k])
        print(k,len(a),sum(a>.006),sum(a>5.006),max(a,default=0),len(b),sum(b>50),b.max())
    rng=np.random.default_rng(261211)
    si=rng.integers(n,size=(10000,n,1));ri=rng.integers(m,size=(10000,n,m))
    for a,b in ([(0,1),(2,3),(0,2),(1,3)] if m==1 else [(0,1)]):
        z=(x[:,b,:3]-x[:,a,:3]).reshape(n,m,3)
        print(a,b,z.mean((0,1)),np.percentile(z[si,ri].mean((1,2)),[2.5,97.5],axis=0),'lost/gained cargo',len(cargo[arms[a]]-cargo[arms[b]]),len(cargo[arms[b]]-cargo[arms[a]]))
        if m==1:print('negative',[(u,v.tolist()) for u,v in enumerate(z[:,0]) if v[2]<0][:3])
for name in ('ch4_factorial_20261211','revision_20261211'):
    runs=read(out.parent/name/'runs.json')
    print(name,[[sum(v[h][0] for v in runs[j::4]) for h in ('old','new')] for j in range(4)])
a=np.loadtxt(out.parent/'ch6_20261211/margins.csv',delimiter=',',skiprows=1)
b=np.loadtxt(out.parent/'ch6_20261211/paired.csv',delimiter=',',skiprows=1)
b=b[b[:,1]==.2]
for h in [0,5,10]:
    v=a[a[:,2]==h]
    assert np.array_equal(v[:,:2],b[:,[0,2]])
    print(h,'ride%',100*v[:,8].sum()/v[:,3].sum(),'income',[(v[:,5]*8-v[:,6]-l*(v[:,9]-b[:,10])).mean() for l in [0,13.4,20]])
