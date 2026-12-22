"""Independent event timeline check of saved deletion solutions and peak occupancy."""
from locked import *
from complete import Last
def peak(t,turn=5):
    events=sorted((d,1)for d,h in t)+[(h+turn/60,-1)for d,h in t]
    count=best=0
    for _,v in sorted(events):
        count+=v;best=max(best,count)
    assert count==0
    return best
def main(out):
    tasks=collections.defaultdict(list)
    for parent in [D,D/'add_a']:
        for f in ['cover_a','split_a']:
            with gzip.open(parent/f/'solutions.jsonl.gz','rt')as stream:
                for v in map(json.loads,stream):
                    tasks[tuple(v[k]for k in ['batch','n','i','m','j'])].append(v)
    def ident(v):return tuple(str(v[k])for k in ['batch','n','i','m','j','mode','deleted'])
    selected={ident(z)for z in rows(D/'stats_a/selected.csv')}
    rec=[];mappings=[]
    s=Source()
    for meta,b,rs in itertools.chain(scenarios(s),scenarios(Last())):
        for sol in tasks.pop(tuple(meta.values()),[]):
            n=meta['n'];x=rs[0].x
            actions=sol['actions'];gone={int(k)-1 for k in sol['deleted'].split()}
            assert all(not rs[j].mixed for j in gone)
            donor={k:j for j in gone for k in rs[j].r if k<=n}
            ref,now=verify_both(x,n,actions,s.profiles[n])
            orig,prev=verify_both(x,n,b['actions'],s.profiles[n])
            assert orig['plan_sha']==sol['orig'] and ref['plan_sha']==sol['plan']
            assert prev['rejected_ids']==now['rejected_ids'] and prev['ride_minutes']==now['ride_minutes']
            assert orig['trips']-ref['trips']==len(gone)
            paths=[p for p in split(actions,n)if p]
            indices=[j for j in range(len(rs))if j not in gone]
            assert len(paths)==len(indices)
            new={};movement=[];co=ok=inc=0;maxpick=maxdrop=0.
            for j,p in zip(indices,paths):
                r=rs[j]
                assert tuple(v for v in p if v in r.t)==r.r
                dep,ret,_,_,st,l=trace(x,n,p)
                new[j]=dep,ret
                assert dep==r.dep and ret<=r.ret+EPS and all(st[a]==r.t[a]for a in r.r)
                if p==r.r:continue
                assert r.mixed
                joint_ids=joint(x,n,p)
                for k in (v for v in p if v<=n and v not in r.t):
                    idx=donor.pop(k);src=rs[idx];drop=k+n
                    pk=(st[k]-src.t[k])*60;dl=(st[drop]-src.t[drop])*60
                    assert l[drop]<=src.l[drop]+1.e-8
                    if sol['mode'].endswith(('pick','early')):assert pk<=1e-8
                    if sol['mode'].endswith(('drop','early')):assert dl<=1e-8
                    maxpick=max(maxpick,pk);maxdrop=max(maxdrop,dl)
                    co+=k in joint_ids;ok+=l[drop]==0
                    for a in [k,drop]:
                        if sol['mode'].startswith('empty'):
                            assert sum(x['demand_passenger'][v-1] for v in p[:p.index(a)])<1e-6
                    movement.append(dict(**meta,mode=sol['mode'],deleted=sol['deleted'],src=idx+1,host=j+1,k=k,pick_delta=pk,drop_delta=dl,
                                         before_late=src.l[drop],after_late=l[drop],joint_km=joint_ids.get(k,0)))
            assert not donor and co==sol['joint'] and ok==sol['timely']
            if ident(sol)not in selected:continue
            selected.remove(ident(sol))
            assert ref['km']<=orig['km']+1.e-8 and ref['energy']<=orig['energy']+1.e-8
            t=[(z.dep,z.ret)for z in rs]
            old=peak(t);reduced=peak(list(new.values()))
            assert reduced<=old
            rec.append(dict(**meta,mode=sol['mode'],deleted=sol['deleted'],saved=len(gone),old=old,new=reduced,delta=old-reduced,
                       maxpick=maxpick,maxdrop=maxdrop,zero=peak(t,0)-peak(list(new.values()),0),ten=peak(t,10)-peak(list(new.values()),10)))
            mappings+=movement
    assert not selected and not tasks
    table(out/'vehicles.csv',rec);table(out/'moves.csv',mappings)
    print(len(rec),len(mappings))
if __name__=='__main__':main(fresh())
