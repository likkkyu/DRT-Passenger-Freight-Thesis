from local import *
cap=int(sys.argv[3]) if len(sys.argv)>3 else 100000000
flags=int(sys.argv[4]) if len(sys.argv)>4 else 0
import time
def encounters(x,n,path):
    at={a:j for j,a in enumerate(path)}
    return {a:sum(not x['node_type'][v-1] for v in path[j+1:at[a+n]])for a,j in at.items()if a<=n and x['node_type'][a-1]}
def main(out,lib):
    s=Source();f=library(lib)
    total=collections.Counter();runs=[];per=[];bests=[]
    start=time.monotonic()
    with gzip.open(out/'changed.jsonl.gz','xt',compresslevel=3) as dest:
        for batch,n,i,x,plans in s.cases():
            header=dict(batch=batch,n=n,i=i)
            cache={}
            obs={m:clock(n,x,b)for m,b in plans.items()}
            if batch=='formal':
                for method in ('GA','SA'):
                    a=average([compare(obs['DRL',0],obs[method,j])for j in range(5)])
                    per.append(dict(**header,first='DRL',other=method,**a))
            else:
                m1,m2=('e10','e9') if n==100 else ('e7','e6')
                per.append(dict(**header,first=m1,other=m2,**compare(obs[m1,0],obs[m2,0])))
            for (m,j),b in plans.items():
                name=dict(**header,model=m,rep=j)
                seq=b['actions']
                orig,orig2=verify_both(x,n,seq,s.profiles[n])
                assert orig==b['audit']
                parts=list(split(seq,n))
                late=pure=0
                for path in parts:
                    if not path:continue
                    if path not in cache:
                        tr=trace(x,n,path)
                        bad=sum(v>0 for v in tr[-1].values())
                        mix=any(x['node_type'][v-1]for v in path)
                        if bad:
                            nodes,q=examine(f,x,n,path,tr,cap,flags)
                            total['examined']+=1;total['nodes']+=nodes
                            total['cap']+=nodes>=cap
                            total['peak']=max(total['peak'],nodes)
                        else:nodes,q=0,[(path,0,0)]*3
                        cache[path]=(bad,mix,tr,q)
                    bad,mix,_,_=cache[path]
                    late+=bad;pure+=bad*int(not mix)
                assert late==orig['cargo']-orig['ontime_cargo']
                memo={tuple(seq):orig}
                for r,mode in enumerate(modes):
                    new=[];edits=[];gain=ub=mixed=0
                    more=less=exposed=loaded=0
                    later=laterpick=earlierpick=0;lag=0.;trip=0
                    for p in parts:
                        if p is None:new.append(2*n+1);continue
                        trip+=1
                        bad,mix,tr,res=cache[p];path,g,u=res[r]
                        ub+=u;gain+=g;mixed+=g*int(mix)
                        new.extend((*path,0))
                        base=encounters(x,n,p)
                        exposed+=sum(v>0 for v in base.values());loaded+=sum(base.values())
                        if g:
                            alt=encounters(x,n,path)
                            more+=sum(alt[k]>v for k,v in base.items());less+=sum(alt[k]<v for k,v in base.items())
                            nt=trace(x,n,path)
                            drops=[60*(nt[4][a]-tr[4][a]) for a in tr[5]]
                            picks=[60*(nt[4][a-n]-tr[4][a-n]) for a in tr[5]]
                            later+=sum(v>1.e-8 for v in drops);lag=max(lag,*drops)
                            laterpick+=sum(v>1.e-8 for v in picks);earlierpick+=sum(v< -1.e-8 for v in picks)
                            edits.append(dict(trip=trip,before=p,after=path,gain=g,mixed=bool(mix)))
                    if tuple(new) not in memo:
                        a,a2=verify_both(x,n,new,s.profiles[n])
                        assert all(a2[k]==orig2[k] for k in ('departures','trips','pax','cargo','ride_minutes','rejected_ids'))
                        assert all(t<=v+1e-12 for t,v in zip(a2['returns'],orig2['returns']))
                        memo[tuple(new)]=a
                    a=memo[tuple(new)]
                    assert a['ontime_cargo']==orig['ontime_cargo']+gain
                    assert a['cargo_late_min']<=orig['cargo_late_min']+1e-7
                    if mode=='early':assert later==0
                    if flags&1:assert not more
                    if flags&2:assert not laterpick
                    if r<2:assert a['km']<=orig['km']+1e-7 and a['energy']<=orig['energy']+1e-7
                    if edits:
                        print(json.dumps(dict(**name,mode=mode,original=orig['plan_sha'],revised=a['plan_sha'],edits=edits),separators=(',',':')),file=dest)
                    runs.append(dict(**name,mode=mode,pax=orig["passenger"],exposed=exposed,operations=loaded,more=more,less=less,late=late,pure_late=pure,prior=orig['ontime_cargo'],gain=gain,mixed_gain=mixed,
                        unresolved=ub,after=a['ontime_cargo'],late_min_saved=orig['cargo_late_min']-a['cargo_late_min'],
                        km_saved=orig['km']-a['km'],energy_saved=orig['energy']-a['energy'],changed=len(edits),later_delivery=later,
                        max_lag=lag,earlier_pick=earlierpick,later_pick=laterpick,co_delta=a['co_count']-orig['co_count'],
                        co_km_delta=a['co_km']-orig['co_km']))
            if i%50==0:print(batch,n,i,dict(total),round(time.monotonic()-start,1),flush=True)
    table(out/'runs.csv',runs);table(out/'per.csv',per)
    total['seconds']=time.monotonic()-start
    print(total)
    (out/'counts.json').write_text(json.dumps(total,indent=1))
    used=[SRC/'inputs.json',SRC/'runs.csv',PAIR/'snapshot_final.tar.gz',PAIR/'final/audit.json',PAIR/'n100_samples.pt',PAIR/'n200_samples.pt',M/'dataio.py',M/'delay.py',M/'slack.py',E/'thesis_static_evidence_20261222/verify.py',E/'thesis_stage1_20261221/model.py',PAIR/'audit_pairs.py',ROOT/'wtc2027_zh/版本A_取送排序与客货履约_20261220/核验/timing/replay.py']
    (out/'sources.json').write_text(json.dumps({str(p.relative_to(ROOT)):sha(p)for p in used},indent=1,ensure_ascii=False))
if __name__=='__main__':main(fresh(),sys.argv[2])
