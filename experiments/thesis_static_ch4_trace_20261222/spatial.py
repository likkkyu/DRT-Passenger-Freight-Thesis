"""Verify the one-at-a-time placement test against raw directed road matrix."""
from replay import *
out=fresh()
orig=E/'model_audit_20261212/spatial.csv';digest(orig)
with orig.open() as f:archive={(int(z['scene']),int(z['order'])):z for z in csv.DictReader(f)}
assert len(archive)==629
results=[]
for i in ix:
    s=sample(i);a=base(s)
    cargos=sorted(np.flatnonzero(s.g>0),key=lambda x:(s.w[x,1],x))
    rows=[]
    for k in cargos:
        best=float('inf');positions=guarded=feasible=0
        for t,r in enumerate(a.rs):
            for u,v in itertools.combinations(range(len(r)+2),2):
                z=r.copy();z.insert(u,k);z.insert(v,k+50)
                positions+=1
                extra=sum(s.k[l,h] for l,h in zip([0]+z,z+[0]))-a.rows[t].km
                best=min(best,extra)
                try:q=replay(s,[z])
                except AssertionError:continue
                feasible+=1
                if all(v[0]<=a.p[j][0]+5+T+Z for j,v in q.p.items()):guarded+=1
        x=archive[i,k]
        assert abs(float(x['extra'])-best)<Z and (positions,feasible,guarded)==tuple(int(x[j])for j in ['positions','base','guarded'])
        rows.append(dict(i=i,v=k,extra=best,positions=positions,ok=int(guarded>0)))
    for j,r in enumerate(sorted(rows,key=lambda y:y['extra'])):
        r['near']=int(j<len(cargos)//2)
        assert r['near']==int(archive[i,r['v']]['near']=='True')
        results.append(r)
write(out,'spatial.csv',results)
save(out,'inputs.json',files)
print(len(results),sum(z['positions'] for z in results))
