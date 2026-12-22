"""Compare selection criteria on exactly the same archived routes."""
from attribution import *
def main(out):
    options=defaultdict(list)
    for w in read(D/'revised/routes.json'):
        if w['rule']=='both':options[w['i']].append(w)
    pure=read(D/'matched/witness.json')[::9]
    logs=[]
    pick=[]
    for s,b,p in data():
        z=pure[s.i]
        guards={**b,'limits':commitments(s,z['cargo'])}
        z=dict(z,shifted=0,kgkm=0.,co_kgkm=0.)
        for fixed in (1,0):
            for time in (0,3,5,10):
                allowed=[w for w in options[s.i] if w['fixed']>=fixed and w['limit']<=time]+[z]
                a=next(t for t in allowed if t['fixed']==fixed and t['limit']==time)
                all_options=[a,a if a['gain'] else z,min(allowed,key=lambda q:(q['extra'],-q['ontime'],
                      round(q['delay'],6),q['shifted'],round(q['advance'],6),-q['shared'],-q['work'],q['km']))]
                for name,w in zip('ABC',all_options):
                    check(w['extra']==a['extra'] and w['km']<=z['km']+1e-7,'policy')
                    verify(s,guards,w['cargo'],needed(w))
                    v=validate(s,guards,dict(w,fixed=fixed,limit=time),sources=w['cargo'])
                    p0=[earliest(s.e.s,r) for r in s.original]
                    delays=[]
                    for q,r,t,tt in zip(s.original,w['original'],w['times'],p0):
                        for k in q:
                            if k>50:continue
                            p1=t[r.index(k)+1]-tt[q.index(k)+1]
                            p2=t[r.index(k+50)+1]-tt[q.index(k+50)+1]
                            delays.append((p1,p2,p2-p1))
                    changed=sum(max(ds)>1.e-7 for ds in delays)
                    checked=sum(ds[0]>1.e-7 for ds in delays)
                    check(checked==v['shifted']==w['shifted'],'changed')
                    vals=Counter(t['kind'] for r in w['original'] for t in portions(s.e.s,r).values())
                    logs.append(dict(i=s.i,fixed=fixed,limit=time,choice=name,source_fixed=w['fixed'],source_guard=w['limit'],
                        pure_option=int(w is z),saved=z['extra']-w['extra'],shared=w['shared'],simultaneous=vals['concurrent'],
                        ontime=w['ontime'],later_pickup=checked,any_delay=changed,
                        pickup_min=sum(max(0.,ds[0]) for ds in delays),km_diff=w['km']-z['km'],
                        loadkm=w['kgkm'],origkm=w['orig_km'],earlier=v['advanced']))
    for j in range(24):
        v=logs[j::24]
        sums={k:sum(z[k] for z in v) for k in list(v[0])[7:]}
        pick.append(dict(fixed=v[0]['fixed'],limit=v[0]['limit'],choice=v[0]['choice'],**sums,
                         utilization_pct=5*sums['loadkm']/sums['origkm']))
    table(out/'plans.csv',logs);table(out/'summary.csv',pick)
if __name__=='__main__':main(outdir(sys.argv[1]))
