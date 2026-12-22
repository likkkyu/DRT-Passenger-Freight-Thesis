"""Second pass through the original search code. A dissimilar permutation is never assigned an archived score."""
from paths import *
def run(r,seq,temp=50.,price=575,orders=None):
    n=r['n'];v=[];scores=[]
    def cb(p):
        k=len(v)
        if k==len(seq) or (orders is not None and p!=orders[k]):return None
        v.append(p.copy())
        value=seq[k][1]+(price-575)*(n-seq[k][2])
        scores.append(value)
        return value
    ex.pilot.T0=temp
    try:
        stat=ex.pilot.search(r['method'],n,random.Random(r['seed']),r['init_seed'],cb)
    finally:ex.pilot.T0=50.
    return v,stat,scores.index(min(scores))
def main(out):
    b={(int(z['n']),int(z['i']),int(z['repeat'])):z for z in rows(D/'path_a/paths.csv')}
    a={(int(z['n']),int(z['i']),int(z['repeat'])):z for z in rows(F/'sa.csv')}
    report=[]
    for r in source():
        seq=eligible(r);n=r['n'];m=r['method']
        ref,stat,pos=run(r,seq)
        assert stat==r['stats'] and pos==seq.index(min(seq,key=lambda q:q[1]))
        assert digest(ref[0])==r['init_sha']
        p,ps,pi=run(r,seq,price=500,orders=ref)
        assert pi==min(range(len(p)),key=lambda j:seq[j][1])
        if m=='GA':
            assert ps==stat and p==ref and pi==pos
            report.append(dict(**header(r),count=len(seq),prefix=len(p),control=pos,price500=pi,unknown=0))
            continue
        key=n,r['i'],r['repeat']
        u=b.pop(key);orig=a.pop(key)
        for k,l in zip('loss a_loss gain up a_up down tie'.split(),'fewer accept_fewer more costlier accept_costlier cheaper equal'.split()):
            assert u[k]==orig[l]
        for field in ('P_500','T_small','T_large'):
            if field=='P_500':v,s,j=p,ps,pi
            else:v,s,j=run(r,seq,temp=grid[field[2:]],orders=ref)
            d=int(u[field])
            assert len(v)==(d+1 if d else len(ref))
            if not d:assert s==stat and j==pos
            else:
                # Last proposal can change the final state without affecting submitted solutions.
                _,sub,_=run(r,seq[:d+1])
                assert abs(s['accepted']-sub['accepted'])==1
                assert abs(s['changed']-sub['changed'])==1
        report.append(dict(**header(r),count=len(seq),prefix=len(p),control=pos,price500=pi if len(p)==len(ref)else '',unknown=int(len(p)<len(ref))))
    assert not a and not b and len(report)==8000
    table(out/'replay.csv',report)
    files=[F/k for k in ['sa.csv','inputs.json','runs.csv']]+[D/'path_a'/k for k in ['paths.csv','bound.csv','deterioration.csv.gz']]
    (out/'dependencies.json').write_text(json.dumps({str(f.relative_to(ROOT)):sha(f)for f in files},indent=2))
    print('verified',len(report),[r for r in report if r['unknown']])
if __name__=='__main__':main(fresh())
