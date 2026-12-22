"""Disjoint donor-host pairs after previous within-trip repairs."""
from cover import *
import networkx as nx

def prior(s):
    prefix=PREV/'more_a'
    with gzip.open(prefix/'guarded.jsonl.gz','rt') as f:
        edits={tuple(r['ref']):r for r in map(json.loads,f) if r['flag']==3 and r['ref'][-1]=='early'}
    for meta,b,base in scenarios(s):
        key=tuple(map(str,meta.values()))+('early',)
        patch=edits.pop(key,{})
        if not patch:
            yield meta,b,base,b['audit']['ontime_cargo'];continue
        n=meta['n'];x=base[0].x
        rs=list(base);extra=0
        for j,path,g in patch['mods']:
            rs[j-1]=Route(x,n,tuple(path),rs[j-1].d);extra+=g
        seq=[];j=0
        for r in split(b['actions'],n):
            if not r:seq.append(2*n+1)
            else:seq.extend((*rs[j].r,0));j+=1
        assert digest(seq)==patch['sha']
        audit=verify_both(x,n,seq,s.profiles[n])[0]
        assert audit['ontime_cargo']==b['audit']['ontime_cargo']+extra
        yield meta,dict(actions=seq,audit=audit),rs,b['audit']['ontime_cargo']
    assert not edits

def trial(rs,profile,name,b):
    x=rs[0].x;n=rs[0].n
    base=b['audit'];edges={}
    cnt=collections.Counter()
    for j,r in enumerate(rs):
        for a,late in r.l.items():
            if not late:continue
            cnt['late']+=1
            if len(r.r)==8:continue
            cnt['can_lose']+=1;k=a-n
            path=r.remove(k)
            d,t,km,e,st,l=trace(x,n,path)
            if d!=r.dep or t>r.ret+EPS:continue
            if any(st[v]!=r.t[v]for v in st if x['node_type'][v-1]):continue
            if any(st[v]>r.t[v]+EPS for v in st):continue
            cnt['donor_ok']+=1
            good=empty=balanced=False
            for h,z in enumerate(rs):
                if h==j or not z.mixed:continue
                for o in z.insert(k):
                    u,v,p,q,op,co=o
                    if p>r.t[k]+EPS or q>x['time_windows'][a-1][1]:continue
                    good=True
                    if op:continue
                    empty=True
                    new=z.build(k,u,v)
                    dep2,t2,k2,e2,s2,l2=trace(x,n,new)
                    assert all(s2[w]==z.t[w]for w in z.r) and dep2==z.dep and t2<=z.ret+EPS
                    assert not l2[a] and s2[k]<=r.t[k]+EPS and s2[a]<=r.t[a]+EPS
                    assert encounters(x,n,new)==encounters(x,n,z.r)
                    dk=km+k2-r.km-z.km;de=e+e2-r.e-z.e
                    if dk>1e-9 or de>1e-9:continue
                    balanced=True
                    gain=sum(v>0 for v in r.l.values())-sum(v>0 for v in l.values())
                    assert gain>=1
                    pair=tuple(sorted([h,j]))
                    saved=sum(r.l.values())-sum(l.values())
                    rank=(gain,saved,-dk,-de)
                    if pair not in edges or rank>edges[pair][0]:
                        edges[pair]=rank,dict(src=j+1,dst=h+1,k=k,pure=not r.mixed,joint=co,dk=dk,gain=gain),{h:new,j:path}
            cnt['any_receiver']+=good;cnt['empty']+=empty;cnt['balanced']+=balanced
    graph=nx.Graph()
    for (a,h),(rank,_,_) in sorted(edges.items()):
        # Primary gain in timely orders, then saved delay (micro-minutes).
        graph.add_edge(a,h,weight=rank[0]*10**12+round(rank[1]*1e6))
    pairs=sorted(tuple(sorted(e))for e in nx.max_weight_matching(graph))
    edit={};events=[];inc=0
    for pair in pairs:
        rank,info,changes=edges[pair]
        assert not edit.keys()&changes.keys()
        inc+=rank[0];events.append(info);edit.update(changes)
    assert cnt['late']==base['cargo']-base['ontime_cargo']
    revised=base;proof=None
    if inc:
        actions=build(rs,set(),edit,b['actions'])
        old=verify_both(x,n,b['actions'],profile)[1]
        revised,new=verify_both(x,n,actions,profile)
        assert all(old[k]==new[k] for k in ['rejected_ids','trips','departures','ride_minutes','pax','cargo'])
        assert all(a<=b+EPS for a,b in zip(new['returns'],old['returns']))
        assert revised['ontime_cargo']==base['ontime_cargo']+inc
        assert revised['km']<=base['km']+1e-7 and revised['energy']<=base['energy']+1e-7
        proof=dict(**name,base=base['plan_sha'],plan=revised['plan_sha'],actions=actions,events=events)
    row=dict(**name,**{k:cnt[k] for k in ['late','can_lose','donor_ok','any_receiver','empty','balanced']},
             edges=len(edges),moved=len(events),extra=inc,from_pure=sum(q['pure']for q in events),
             positive_joint=sum(q['joint']for q in events),after=revised['ontime_cargo'],
             minutes=base['cargo_late_min']-revised['cargo_late_min'],km=base['km']-revised['km'],energy=base['energy']-revised['energy'])
    return row,proof

def main(out):
    s=Source();results=[];t=time.monotonic()
    with gzip.open(out/'moves.jsonl.gz','xt')as f:
        for meta,b,rs,raw in prior(s):
            z,w=trial(rs,s.profiles[meta['n']],dict(**meta,raw=raw,prior=b['audit']['ontime_cargo']),b)
            results.append(z)
            if w:print(json.dumps(w,separators=(',',':')),file=f)
            if len(results)%1000==0:print(len(results),round(time.monotonic()-t,2),flush=True)
    table(out/'summary.csv',results);print(len(results),time.monotonic()-t)
if __name__=='__main__':main(fresh())
