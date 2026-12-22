"""Compute nested restrictions only where a gain was possible. Else maximum remains zero."""
from review import *
def main(out,lib):
    f=library(lib)
    ledger=collections.defaultdict(list)
    names=('batch','n','i','model','rep','mode')
    key=lambda a:tuple(str(a[k])for k in names)
    with gzip.open(D/'run_b/changed.jsonl.gz','rt')as stream:
        for row in map(json.loads,stream):ledger[row['batch'],row['n'],row['i']].append(row)
    source=Source(); counters=collections.Counter()
    result={}
    with gzip.open(out/'guarded.jsonl.gz','xt',compresslevel=3)as dest:
        for batch,n,i,x,plans in source.cases():
            cache={};seen=set()
            for z in ledger.pop((batch,n,i),[]):
                orig=plans[z['model'],z['rep']]
                assert z['original']==digest(orig['actions'])
                paths=list(split(orig['actions'],n))
                idx=[j for j,v in enumerate(paths)if v]
                expected=sum(q['gain']for q in z['edits'])
                r=modes.index(z['mode']);vals=[expected]
                for flag in [1,2,3]:
                    new=list(paths);gain=0;mods=[]
                    for q in z['edits']:
                        p=tuple(q['before']);l=idx[q['trip']-1]
                        assert new[l]==p
                        if (p,flag)not in cache:
                            base=trace(x,n,p)
                            nodes,choices=examine(f,x,n,p,base,100000000,flag)
                            assert nodes<100000000
                            counters['peak']=max(counters['peak'],nodes)
                            counters['visited']+=nodes
                            counters['searches']+=1
                            cache[p,flag]=choices
                        a,g,u=cache[p,flag][r]
                        assert g<=q['gain'] and u==0
                        if not g:continue
                        if flag&1:
                            b,c=encounters(x,n,p),encounters(x,n,a)
                            assert all(c[k]<=v for k,v in b.items())
                        if flag&2:
                            b,c=trace(x,n,p)[4],trace(x,n,a)[4]
                            assert all(c[k]<=v+1e-12 for k,v in b.items()if k<=n)
                        new[l]=a;gain+=g
                        mods.append([q['trip'],a,g])
                    vals.append(gain)
                    if not gain:continue
                    seq=[v for a in new for v in ((2*n+1,) if not a else (*a,0))]
                    h=digest(seq)
                    if h not in seen:
                        check1,check2=verify_both(x,n,seq,source.profiles[n])
                        assert check1['ontime_cargo']==orig['audit']['ontime_cargo']+gain
                        seen.add(h)
                    print(json.dumps(dict(flag=flag,ref=key(z),mods=mods,sha=h),separators=(',',':')),file=dest)
                assert vals[3]<=min(vals[1:3])
                assert key(z) not in result
                result[key(z)]=vals
            if i%75==0:print(batch,n,i,counters,flush=True)
    assert not ledger
    a=[]
    for obs in rows(D/'run_b/runs.csv'):
        v=result.pop(key(obs),[0]*4)
        assert v[0]==int(obs['gain']) and int(obs['unresolved'])==0
        a.append({k:obs[k]for k in names}|dict(zip(['gain','no_more_stops','no_later_pick','both'],v)))
    assert not result
    table(out/'guarded.csv',a)
    (out/'counts.json').write_text(json.dumps(counters,indent=1))
if __name__=='__main__':main(fresh(),sys.argv[2])
