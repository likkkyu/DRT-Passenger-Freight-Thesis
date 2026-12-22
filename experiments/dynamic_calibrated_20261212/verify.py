"""Independent reconstruction of releases, traffic, service, constraints and frozen bookings."""
import sys,json,gzip,random
from pathlib import Path
from multiprocessing import Pool
from functools import lru_cache
import numpy as np,pandas as pd
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'model_audit_20261212'))
from audit_dynamic import arrays,load,road,calibrated,read,timefactor,near
src=D.parent/'sz_replan_20261212'
RELEASE=0
samples=load(road)
refs={(x['scene'],x['arm']):x['ref'] for x in read(src/'plans.json')}
@lru_cache(40)
def inputs(i,base):
    km,h,w,p,f=arrays(samples[i]);m=calibrated(km)
    routes=refs[i,'frozen' if base=='A' else 'buffer']
    planned=h if base=='A' else m
    rel={};target={};dep={}
    for k,r in enumerate(routes):
        t=dep[k]=max(0.,w[r[0],0]-planned[0,r[0]]);u=0
        for v in r:
            t=max(t+planned[u,v],w[v,0])
            if v<=50:
                assert p[v] and v not in target
                target[v]=t;rel[v]=0.
            u=v;t+=3
    rng=random.Random(26121200+i+7731+1000*RELEASE)
    for group in (p,f):
        ids=[j for j in range(1,51) if group[j]]
        rng.shuffle(ids)
    for v in range(1,51):
        z=rng.random()
        if not f[v]:continue
        hi=min(150.,w[v,1]-.001);lo=min(60.,hi)
        rel[v]=max(.001,w[v,1]-(lo+(hi-lo)*z))
    return km,h,m,w,p,f,rel,target,dep,routes

def verify(x):
    i,j,cv,arm,res=[x[k] for k in ('i','rep','cv','arm','reserve')]
    km,h,m,w,p,f,rel,target,dep,ref=inputs(i,arm[0])
    counts=x['counts'];assert max(counts)<=1500 and x['limit']==1500
    accepted={};rejected=set();released=set();tours={};serv={};picks={};moves=0;changed=0
    choice={c[1]:c for c in x['choices']}
    assert len(choice)==len(x['choices'])
    leg=0;distance=minutes=long=late=0
    for s,e in enumerate(x['log']):
        assert s==e['sequence']
        act=e['event'];t=e['time'];v=e.get('order');k=e.get('vehicle')
        if k is not None:assert k==e['trip']
        if act=='release':
            near(t,rel[v]);assert v not in released;released.add(v)
        elif act in ['accept','reject']:
            assert v in released and v not in accepted and v not in rejected
            deadline=min(w[v,1],rel[v]+45) if f[v] else 0
            assert rel[v]-1e-7<=t<=deadline+1e-7
            if act=='reject':
                assert f[v];rejected.add(v);near(t,deadline);continue
            accepted[v]=k
            if p[v]:
                assert e['initial'] and v in ref[k]
                near(target[v],x['promises'][str(v)]['pickup_start'])
            else:
                assert arm[1]!='1' and t>0 and t>=(rel[v]+deadline)/2-1e-7
                a,_,b,before,suffix,starts,rt=choice[v]
                near(t,a);assert b==k
                z=tours[k]
                assert z['remain']==before and sorted(before+[v,v+50])==sorted(suffix)
                rest=[u for u in suffix if u not in (v,v+50)]
                if rest!=before:
                    assert arm[1]=='3'
                    options=[u for u in before if u<=50 and [a for a in rest if a not in (u,u+50)]==[a for a in before if a not in (u,u+50)]]
                    assert options
                    moves+=1
                    changed+=int([u for u in before if p[u]]!=[u for u in rest if p[u]])
                z['remain']=suffix[:]
                # Project the locked operation, then reconstruct all flexible stops.
                u=z['u'];clock=max(z['next'],t)
                board=dict(z['board'])
                if z['locked']:
                    if u<=50:board[u]=clock
                    else:board.pop(u-50)
                assert len(starts)==len(suffix)
                for a,at in zip(suffix,starts):
                    clock=max(clock+m[u,a],w[a,0]);near(clock,at)
                    if a<=50:
                        assert clock<=w[a,1]+.0060002 and a not in board
                        if p[a]:assert clock<=target[a]+5.0060002
                        board[a]=clock+3.
                    else:
                        start=board.pop(a-50)
                        if p[a]:assert clock-start<=min(70,h[a-50,a]+30)+.0060002
                    assert len(board)<=6 and sum(p[o] for o in board)<=15.0001 and sum(f[o] for o in board)<=20.0001
                    u=a;clock+=3
                near(rt,clock+m[u,0]);assert not board and rt<=min(dep[k]+180,360)-res+.0060002
        elif act=='trip_start':
            near(t,dep[k]);assert k not in tours
            tours[k]=dict(remain=ref[k][:],u=0,next=t,locked=False,board={},num=0)
        elif act in ('leg_start','return_leg_start'):
            z=tours[k];u=z['u'];v=e.get('target',0)
            assert not z['locked'] and e['source']==u
            near(t,z['next'])
            if v:
                assert z['remain'].pop(0)==v and accepted[(v-1)%50+1]==k
            else:assert not z['remain'] and not z['board']
            dt=m[u,v]*timefactor(26121100+i,j,cv,t,u,v,k,k,z['num'])
            near(t+dt,e['arrival' if v else 'returned'])
            z.update(locked=True,u=v,next=max(t+dt,w[v,0])+3 if v else t+dt,num=z['num']+1)
            distance+=km[u,v];leg+=1
        elif act=='service':
            z=tours[k];v=e['node'];near(z['next'],t);near(t,e['start']+3)
            assert z['locked'] and z['u']==v and v not in serv
            z['locked']=False;serv[v]=e
            if v<=50:z['board'][v]=t
            else:z['board'].pop(v-50)
        elif act=='return':
            near(t,tours[k]['next']);assert tours[k]['u']==0
            minutes+=t-dep[k];long+=t-dep[k]>180.006;late+=t>360.006
        else:assert act=='turnaround_complete'
    assert released==set(rel)==set(accepted)|rejected and set(accepted)==set(target)|set(choice)
    assert len(serv)==2*len(accepted) and len(tours)==len(ref)
    pax=len(target);ride=[];pu=ex=over=early=either=passok=done=ok=0
    for v,k in accepted.items():
        a,b=serv[v],serv[v+50]
        pickup=a['start']>w[v,1]+.006
        close=b['finish']<=360.006
        valid=not pickup and b['arrival']<=w[v+50,1]+.006 and close
        if p[v]:
            dt=b['start']-a['finish'];ride.append(dt)
            excess=dt>min(70.,h[v,v+50]+30)+.006
            shift=a['start']-target[v]
            pu+=pickup;ex+=excess;either+=pickup or excess
            over+=shift>5.006;early+=shift< -5.006
            passok+=valid and not excess and shift<=5.006
        else:done+=close;ok+=valid
    return dict(scene=i,rep=j,cv=cv,arm=arm,reserve=res,pax=pax,trip=len(tours),demand=len(rel)-pax,
                accepted=len(choice),cargo=done,both=ok,pickup=pu,ride=ex,either=either,own5=over,
                early=early,paxok=passok,km=distance,duration=minutes,overtime=long,late_return=late,
                moves=moves,passmoves=changed,events=len(x['log']),legs=leg,tries=sum(counts),caps=counts.count(1500)),ride
def one(path):
    rows=read(path);assert len(rows)==(4 if rows[0]['reserve'] else 6)
    return [verify(row) for row in rows]
if __name__=='__main__':
    files=sorted((D/'raw').glob('*.json.gz'))
    print('groups',len(files),flush=True)
    with Pool(4) as pool:rows=[x for result in pool.imap(one,files,chunksize=4) for x in result]
    t=pd.DataFrame([x[0] for x in rows])
    assert not t.duplicated(['scene','rep','arm','cv','reserve']).any()
    old=pd.read_csv(src/'runs.csv.gz').query('scenario=="affine" and mode=="P"')
    for arm,oldname in [('A1','frozen'),('B1','buffer')]:
        r=t[(t.arm==arm)&(t.cv==.2)].set_index(['scene','rep']).sort_index()
        q=old[old.arm==oldname].set_index(['scene','rep']).sort_index()
        assert r.index.equals(q.index)
        for col in set(q.columns)&set(r.columns)-{'arm'}:
            assert np.allclose(q[col],r[col],atol=1e-6,rtol=0),col
    assert len(files)==1952 and len(t)==9792 and t.groupby(['cv','arm','reserve']).scene.nunique().eq(32).all()
    t.to_csv(D/'runs.csv',index=False)
    rides={}
    for r,pts in rows:rides.setdefault((r['cv'],r['reserve'],r['arm']),[]).extend(pts)
    pd.DataFrame([dict(cv=k[0],reserve=k[1],arm=k[2],p95=np.percentile(v,95),mean=np.mean(v)) for k,v in rides.items()]).to_csv(D/'ride.csv',index=False)
    print('verified',len(t),t[['events','legs','tries','caps']].sum())
    print(t.groupby(['cv','reserve','arm'])[['accepted','cargo','both','moves','passmoves','either','overtime','own5','paxok','km']].mean().to_string())
