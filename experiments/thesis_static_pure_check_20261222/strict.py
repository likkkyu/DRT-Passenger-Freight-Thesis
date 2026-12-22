"""Retain the same proven passenger plans under looser guards. Recheck every returned route."""
from review import *
def main(out,prior,*sources):
    base=read(D/prior/'witness.json')
    runs=readruns(sources)
    saved=[]
    stats=[]
    for s,b,plans in data():
        ref=plans[0]
        better=base[s.i*9]
        check(better['mode']=='separate' and better['i']==s.i,'reference')
        tighter=commitments(s,better['cargo'])
        check(tighter.keys()==b['limits'].keys() and all(t<=b['limits'][o]+1.e-7 for o,t in tighter.items()),'deadlines')
        options=defaultdict(list)
        for p in plans:options[needed(p)].append((p['cargo'],'archive'))
        for tag,a in runs[s.i]:
            if a['routes']:options[tuple(a['orders'])].append((a['routes'],tag))
        for rule in ('original','new_deadlines','new_km','both'):
            guard=tighter if rule in ('both','new_deadlines') else b['limits']
            kmmax=better['km'] if rule in ('both','new_km') else ref['km']
            catalog=[]
            for p in plans:
                for r,tag in options[needed(p)]:
                    tot=p['orig_km']+sum(distance(s.e,z) for z in r)
                    if tot>kmmax+1e-8:continue
                    tim=commitments(s,r)
                    if any(v>guard[o]+1e-8 for o,v in tim.items()):continue
                    score=(len(r),-p['shared'],-p['work'],tot,p['delay'],p['advance'],r)
                    catalog.append((score,p,r,tag))
            for fixed in (1,0):
                for tol in (0,3,5,10):
                    good=[z for z in catalog if (not fixed or z[1]['fixed'] or z[1]['advance']<=1e-8 and
                          all(abs(t[0]-a[6]*60)<=1e-8 for t,a in zip(z[1]['times'],s.pure)))
                          and z[1]['delay']<=tol+1e-8]
                    score,p,r,tag=min(good,key=lambda z:z[0])
                    w=normalize(s,record(s,guard,'shared',bool(fixed),tol,p['original'],r,{mask(set(guard)-set(needed(p))):0}))
                    w.update(times=p['times'],advance=p['advance'],delay=p['delay'])
                    val=validate(s,{**b,'limits':guard},w,sources=r)
                    check(w['extra']<=better['extra'] and w['km']<=kmmax+1e-7,'guard')
                    gains=better['extra']-w['extra']
                    changed=commitments(s,r)
                    late_count=sum(v>tighter[o]+1e-7 for o,v in changed.items())
                    wk={k:v for k,v in w.items() if k not in ('sets','max_shared')}
                    wk.update(rule=rule,source=tag,src_fixed=p['fixed'],src_limit=p['limit'],
                             base=better['extra'],gain=gains,distance_delta=w['km']-better['km'],
                             later=late_count,punctual_delta=w['ontime']-better['ontime'],kgkm=val['loadkm'],
                             co_kgkm=val['co_km'],shifted=val['shifted'],peak_delta=w['peak']-better['peak'])
                    saved.append(wk)
    for j in range(32):
        a=saved[j::32]
        check(len(a)==64,'length')
        r=a[0]
        fixed=r['fixed'];tol=r['limit']
        get=lambda k:sum(z[k] for z in a)
        ids=[z['i'] for z in a if z['gain']>0]
        stats.append(dict(rule=r['rule'],fixed=fixed,limit=tol,
            **{k:get(k) for k in ('base','extra','gain','served','shared','ontime','later','shifted','kgkm','co_kgkm','distance_delta','peak_delta')},
            pct=100*get('kgkm')/(20*get('orig_km')),longer=sum(z['distance_delta']>1e-7 for z in a),
            peak_down=sum(z['peak_delta']<0 for z in a),peak_up=sum(z['peak_delta']>0 for z in a),
            scenes=len(ids),id=' '.join(map(str,ids))))
    table(out/'totals.csv',stats)
    table(out/'details.csv',[compact(w) for w in saved])
    write(out/'routes.json',saved)
if __name__=='__main__':main(outdir(sys.argv[1]),*sys.argv[2:])
