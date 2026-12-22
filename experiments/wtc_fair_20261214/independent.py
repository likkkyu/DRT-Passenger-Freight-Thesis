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
    if half_mode:m=(m+h)/2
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
    w=w.copy()
    if x['lead']>=0:
        for v in target:w[v,0]=max(w[v,0],target[v]-x['lead'])
    counts=x['counts'];assert max(counts)<=x['limit']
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
                if scheme!='T':
                    def margins(nodes):
                        prev=u;now=clock;live=dict(board);out={}
                        for j2 in nodes:
                            arr=now+m[prev,j2];begin=max(arr,w[j2,0]);now=begin+3
                            if j2<=50:
                                live[j2]=now
                                if p[j2]:out[j2]=min(w[j2,1],target[j2]+tol)-begin
                            elif p[j2-50]:
                                out[j2]=min(70,h[j2-50,j2]+30)-begin+live[j2-50]
                                out[-j2]=w[j2,1]-arr
                            prev=j2
                        return out
                    old,new=margins(before),margins(suffix)
                    assert old.keys()==new.keys()
                    if scheme=='M':
                        if old:assert min(new.values())+.0060002>=min(eta,min(old.values()))
                    elif scheme=='F':assert all(t2>=eta-.0060002 for t2 in new.values())
                    else:
                        assert scheme=='J'
                        for z2,d2 in old.items():assert new[z2]>=min(eta,d2)-.0060002
                assert len(starts)==len(suffix)
                for a,at in zip(suffix,starts):
                    clock=max(clock+m[u,a],w[a,0]);near(clock,at)
                    if a<=50:
                        assert clock<=w[a,1]+.0060002 and a not in board
                        if p[a]:assert clock<=target[a]+tol+.0060002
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
            over+=shift>tol+.006;early+=shift< -5.006
            passok+=valid and not excess and shift<=tol+.006
        else:done+=close;ok+=valid
    return dict(scene=i,rep=j,cv=cv,arm=arm,reserve=res,pax=pax,trip=len(tours),demand=len(rel)-pax,
                accepted=len(choice),cargo=done,both=ok,pickup=pu,ride=ex,either=either,own5=over,
                early=early,paxok=passok,km=distance,duration=minutes,overtime=long,late_return=late,
                moves=moves,passmoves=changed,events=len(x['log']),legs=leg,tries=sum(counts),caps=counts.count(1500)),ride
