"""Frozen individual delivery promises, matched timing and distance sensitivity."""
from compare import *
def summarize(out,first,free,near):
    jobs=get_runs(first,free)
    ex=additions()
    probes=defaultdict(list)
    for f in sorted((HERE/near).glob('*.json')):
        a=read(f)
        if a['details']:probes[a['i']].append((f.stem,[d['orders'] for d in a['details']]))
    rows=[];lookup={};pool_stats=[]
    for s,b,g,p,t in dataset():
        i=s.i
        info=[passenger(s,b,w) for w in g]
        opts=defaultdict(list)
        for w in g:opts[needed(w)].append(('archive',w['cargo']))
        for label,a in jobs[i]:
            if a['details']:opts[tuple(a['orders'])].append((label,[d['orders'] for d in a['details']]))
        for label,r in ex[i]+probes[i]:opts[needed({'cargo':r})].append((label,r))
        cap={'km':p['km'],'late':t}
        pool=[]
        for j,w in enumerate(g):
            for label,r in opts[needed(w)]:
                if len(r)+len(w['original'])>9:continue
                a=opt(s,b,w,info[j],label,r,True)
                if not compliant(a,cap):continue
                ix=str(len(lookup))
                lookup[ix]=dict(i=i,j=j,plan=a)
                pool.append((ix,a,j,label in {q[0] for q in probes[i]}))
        for trial in (0,1) if i in (12,26) else (0,):
            for flex in (0,1):
                allowed=[(ix,a,j) for ix,a,j,longer in pool if (trial or not longer) and (flex or not a['changed'])]
                bidx,pure,_=min((z for z in allowed if z[2]==0),key=lambda z:pure_key(z[1]))
                check(pure['extra']<=p['extra'] and pure['km']<=p['km']+1e-7,'pure fallback')
                pool_stats.append(dict(i=i,trial=trial,flex=flex,reference=p['extra'],ref_km=p['km'],base_id=bidx,base=pure['extra'],
                    km=pure['km'],ontime=pure['ontime'],extra_km=pure['km']-pure['orig_km'],moved=pure['changed'],eligible=len(allowed)))
                for guard in ('same','late','km','both'):
                    constraints=dict(km=pure['km'] if guard in ('km','both') else p['km'],
                                    late=pure['late'] if guard in ('late','both') else t)
                    ok=[z for z in allowed if compliant(z[1],constraints)]
                    for fixed in (1,0):
                        for tol in (0,3,5,10):
                            usable=[z for z in ok if (not fixed or z[1]['locked']) and z[1]['delay']<=tol+1.e-8]
                            for pref in ('A','C'):
                                def choose(z):
                                    a=z[1]
                                    if pref=='A':return key(a)
                                    return (a['extra'],-a['ontime'],round(a['delay'],7),a['shifted'],round(a['advance'],7),key(a))
                                ix,w,j=min(usable,key=choose)
                                check(w['extra']<=pure['extra'] and w['ontime']>=p['ontime'],'coverage')
                                rows.append(dict(i=i,trial=trial,flex=flex,guard=guard,fixed=fixed,limit=tol,pref=pref,
                                     base_id=bidx,chosen=ix,source=w['source'],offer=j,
                                     base=pure['extra'],extra=w['extra'],gain=pure['extra']-w['extra'],
                                     base_km=pure['km'],km=w['km'],delta=w['km']-pure['km'],base_on=pure['ontime'],ontime=w['ontime'],
                                     orig=w['shared'],co=w['co'],shifted=w['shifted'],kgkm=w['kgkm'],orig_km=w['orig_km'],
                                     base_moved=pure['changed'],moved=w['changed'],
                                     longer=int(w['km']>pure['km']+1e-7),later=sum(v>pure['late'][o]+1e-7 for o,v in w['late'].items()),
                                     peak_down=int(w['peak']<pure['peak']),peak_up=int(w['peak']>pure['peak'])))
    groups=defaultdict(list)
    for row in rows:
        if not row['trial']:groups[tuple(list(row.values())[2:7])].append(row)
    stats=[]
    for key0,z in groups.items():
        check(len(z)==64,'size')
        sums={k:sum(a[k] for a in z) for k in list(z[0])[11:]}
        stats.append(dict(zip(list(z[0])[2:7],key0),**sums,pct=5*sums['kgkm']/sums['orig_km'],
            ids=' '.join(str(a['i']) for a in z if a['gain'])))
    write(out/'options.json',lookup)
    table(out/'pure.csv',pool_stats)
    table(out/'details.csv',rows)
    table(out/'summary.csv',stats)
if __name__=='__main__':summarize(fresh(sys.argv[1]),*sys.argv[2:])
