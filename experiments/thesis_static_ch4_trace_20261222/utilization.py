"""Observed freight load by segment. No allocation or optimization here."""
from replay import *
out=fresh()
F=read(E/'ch4_factorial_20261211/runs.json')
W=read(D/'co_a/witnesses.json')
rows=[];change=[]
def tally(a,s,group,rs,fixed=False):
    q=replay(s,rs,[r.start for r in a.rows] if fixed else None)
    freight=carried=joint=distance=0.;direct=0.;jobs=0;riders=0.
    for j,r in enumerate(rs[:a.trips]):
        assert set(q.rows[j].seq)==set(a.rows[j].seq)
        u=0;live=set();p=g=0;route=0.
        for v in r+[0]:
            km=s.k[u,v];distance+=km;route+=km
            if g>0:freight+=km
            if p>0 and g>0:joint+=km
            carried+=km*g;riders+=km*p
            if v and s.g[v]>0:
                direct+=s.g[v]*s.k[v,v+50];jobs+=1
            p+=s.p[v];g+=s.g[v];u=v
        assert abs(route-q.rows[j].km)<Z
    assert abs(joint-q.joint)<Z and abs(direct-q.kgkm)<Z and jobs==len(q.mixed)
    assert direct<=carried+1e-4 and carried<=20*distance and freight<=distance and joint<=freight+Z
    rows.append(dict(i=s.i,group=group,freight=jobs,co=len(q.co),ok=len(q.ok&q.mixed),km=distance,ref_km=a.dist,
        with_freight=freight,co_km=joint,kgkm=carried,direct=direct,personkm=riders))
    return q
for i in ix:
    s=sample(i);a=base(s)
    for x in F:
        if x['scene']==i:tally(a,s,'factor_%s%s'%(x['add'],x['reorder']),x['routes'])
    z={}
    for x in W:
        if x['i']==i and x['b']==5 and x['mode']=='open':
            z[x['rule']]=tally(a,s,x['rule'],x['routes'],True)
    q=z['shortest'];b=z['most']
    change.append(dict(i=i,old=len(q.co),new=len(b.co),lost=len(q.g.keys()-b.g.keys()),lost_timely=len(q.ok-b.ok),
        km=b.dist-q.dist,late=b.late-q.late,added_ride=sum(delta(q,b)[:,1]>T),max_extra=max(delta(q,b)[:,1])))
write(out,'scene.csv',rows);write(out,'trade.csv',change);save(out,'inputs.json',files)
for name in sorted({x['group']for x in rows}):
    z={k:sum(x[k] for x in rows if x['group']==name)for k in list(rows[0])[2:]}
    print(name,*(round(x,4)for x in [z['freight'],z['co'],z['ok'],z['km'],z['direct'],z['kgkm'],5*z['kgkm']/z['km'],100*z['co_km']/z['km'],100*z['with_freight']/z['km']]))
print([(r['i'],r['old'],r['new'],r['lost'],r['km'])for r in change if r['old']!=r['new'] or r['lost']])
