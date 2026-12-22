"""Independent replay of every new candidate, and matched comparison with pure option."""
from scan import *
from statistics import fmean
def check_route(x,path,contract):
    # Time from raw coordinates, with no reference to the searcher's distance matrix.
    loc=[x['depot']]+x['loc']
    check(len(path)>=8 and len(set(path))==len(path),'size')
    open_={}
    km=cargo_km=0.
    p=0
    late={}
    for k in path+[0]:
        leg=10*math.dist(loc[p],loc[k])
        km+=leg
        cargo_km+=leg*sum(open_.values())
        if not p:depart=t=max(600.,x['time_windows'][k-1][0]*60-2.4*leg)
        t+=2.4*leg
        if k==0:
            check(not open_ and t<=960+1e-7 and t<=depart+180+1e-7,'return')
            break
        l,h=x['time_windows'][k-1]
        t=max(t,60*l)
        if k<=50:
            check(k in contract and t<=60*h+1e-7 and not x['node_type'][k-1],'pickup')
            open_[k]=round(20*x['demand_cargo'][k-1])
            check(len(open_)<=6 and sum(open_.values())<=20,'capacity')
        else:
            a=k-50
            check(a in open_,'pair')
            open_.pop(a)
            late[a]=max(0,t-60*h)
            check(late[a]<=contract[a]+1e-7,'delay')
        p=k
        t+=3
    check(len(late)*2==len(path),'exhausted')
    return km,late,depart,t,cargo_km
def verify(s,b,paths,orders):
    times=[]
    total=0.
    late={}
    for path in paths:
        km,delays,start,end,_=check_route(s.e.s,path,b['limits'])
        check(not delays.keys()&late.keys(),'duplicate')
        total+=km
        times.append((start,end))
        late.update(delays)
    check(set(late)==set(orders),'list')
    return total,times
def compact(w):return {k:v for k,v in w.items() if k not in ('cargo','original','times')}
def readruns(sources):
    d=defaultdict(list)
    for f in sources:
        meta=read(D/f/'run.json')
        check(meta['source']==sha(EQ/'SHA256SUMS') and meta['algorithm']==sha(D/'witness.cpp'),'engine')
        runs=list(map(json.loads,(D/f/'trial.jsonl').read_text().splitlines()))
        check(meta['jobs']==len(runs),'count')
        for a in runs:d[a['i']].append((f,a))
    return d
def main(out,*sources):
    queue=readruns(sources)
    results=[]
    paired=[]
    summary=[]
    scans=[]
    audit=[]
    for s,b,plans in data():
        ref=plans[0]
        pure=needed(ref)
        options=defaultdict(list)
        expected={(needed(p),k) for p in plans for k in range(1,min(ref['extra'],len(needed(p))//4)+1)}
        seen=set()
        for f,a in queue.pop(s.i):
            o=tuple(a['orders'])
            check((o,a['k']) in expected and (o,a['k'],f) not in seen,'job')
            seen.add((o,a['k'],f))
            if not a['routes']:continue
            check(len(a['routes'])==a['k'],'k')
            km,times=verify(s,b,a['routes'],o)
            check(abs(km-a['km'])<1e-7,'dist')
            options[o].append((km,a['routes'],f))
            scans.append(dict(i=s.i,source=f,all_freight=int(o==pure),orders=len(o),k=a['k'],km=km,
                max_minutes=max(t-d for d,t in times),max_return=max(t for d,t in times),first_depart=min(d for d,t in times)))
        check({(o,k) for o,k,f in seen if f==sources[0]}==expected,'coverage')
        for p in plans:options[needed(p)].append((p['extra_km'],p['cargo'],'archive'))
        for j,p in enumerate(plans):
            o=needed(p)
            choices=[(len(r),km+q['orig_km'],-q['shared'],f,r,q,idx)
                   for idx,q in enumerate([p] if not j else [p,ref])
                   for km,r,f in options[needed(q)] if km+q['orig_km']<=ref['km']+1e-8]
            # Tie-break by shared count first to match stored preference for use of original trips.
            def key(v):return v[0],v[2],v[1],v[3],v[4]
            own=min((v for v in choices if not v[-1]),key=key)
            z=min(choices,key=key)
            k,km,_,f,r,q,idx=z
            w=normalize(s,record(s,b['limits'],p['mode'],bool(p['fixed']),p['limit'],q['original'],r,{mask(set(b['limits'])-set(needed(q))):0}))
            # Re-use frozen original passenger service times verbatim.
            w.update(times=q['times'],advance=q['advance'],delay=q['delay'],sets=p['sets'],max_shared=p['max_shared'])
            check(abs(km-w['km'])<1e-6 and w['ontime']>=ref['ontime'],'guard')
            val=validate(s,b,w,sources=r)
            audit.append(val)
            if j==0:pure_found=w
            w.update(source=f,fallback=idx,prev_k=p['extra'],unchanged_manifest_k=own[0],ref_k=ref['extra'],ref_km=ref['km'],
                independent=pure_found['extra'],independent_km=pure_found['km'],shared_gain=pure_found['extra']-k,
                km_diff=km-pure_found['km'],candidate_delta=ref['extra']-pure_found['extra'],
                old_gain=ref['extra']-p['extra'],previous_covered=int(ref['extra']>p['extra']>=pure_found['extra']),
                orig_kgkm=val['loadkm'],passengers_later=val['shifted'])
            results.append(w)
            if j:paired.append(compact(w))
    check(not queue and len(results)==576,'scenes')
    for j in range(9):
        z=results[j::9]
        sample=z[0]
        total=lambda k:sum(a[k] for a in z)
        summary.append(dict(mode=sample['mode'],fixed=sample['fixed'],limit=sample['limit'],scenes=len(z),
            **{k:total(k) for k in 'ref_k prev_k old_gain previous_covered candidate_delta independent unchanged_manifest_k extra shared_gain fallback shared served ontime late_min orig_kgkm passengers_later km km_diff'.split()},
            over_new_distance=sum(a['km_diff']>1e-7 for a in z),
            gain_scenes=sum(a['shared_gain']>0 for a in z),
            gain_longer=sum(a['shared_gain']>0 and a['km_diff']>1e-7 for a in z),
            gain_id=' '.join(str(a['i']) for a in z if a['shared_gain']>0)))
    table(out/'totals.csv',summary)
    table(out/'pairs.csv',paired)
    table(out/'checked.csv',scans)
    table(out/'passenger.csv',audit)
    write(out/'witness.json',results)
    print('checked',len(scans),'paired',len(paired),'plans',len(results))
if __name__=='__main__':main(outdir(sys.argv[1]),*sys.argv[2:])
