"""Necessary bound: allow waiting until the permitted early limit at the inserted pickup.
The depot times and all host starts stay fixed. Ignore competition between shipments."""
from locked import *
from complete import Last
def bounds(src,k,host,empty):
    n=host.n;d=host.d;w=host.x['time_windows'];g=k+n
    best=math.inf;possible_joint=False
    for a,b,p,q,op,co in host.insert(k):
        if op and empty:continue
        possible_joint|=co
        if p>src.t[k]+EPS or q>src.t[g]+EPS:continue
        # Latest pick that still allows a no-later drop and a feasible next original event.
        if a==b:
            latest_drop=min(src.t[g],host.t[host.r[b]]-d(g,host.r[b])-.05)
            latest=latest_drop-d(k,g)-.05
        else:
            latest=host.t[host.r[a]]-d(k,host.r[a])-.05
        assert latest>=p-2*EPS
        best=min(best,max(0.,60*(src.t[k]-latest)))
    return best,possible_joint
def main(out):
    targets=collections.defaultdict(set)
    for f in ['cover_a/covers.csv','split_a/covers.csv']:
        for z in rows(D/f):
            if z['m']=='DRL' and z['resource']=='1'and z['mode'] in ['empty_punctual','allow_punctual','empty_early','allow_early']:
                targets[int(z['i']),z['mode']].update(int(q)-1 for q in z['deleted'].split())
    checks=[];examples=[]
    for tag,n,i,x,plans in Source().cases():
        if tag!='formal' or n!=200:continue
        if not any(i==v[0]for v in targets):continue
        d=dis(x);rs=[Route(x,n,p,d)for p in split(plans['DRL',0]['actions'],n)if p]
        for pre in ['empty','allow']:
            for j in sorted(targets[i,pre+'_punctual']):
                r=rs[j];values=[];joint_count=0
                for a in r.l:
                    opts=[bounds(r,a-n,h,pre=='empty')for h in rs if h.mixed]
                    t=min(z[0]for z in opts)
                    values.append(t);joint_count+=any(z[1]for z in opts)
                    examples.append(dict(i=i,trip=j+1,k=a-n,policy=pre,min_advance=t,can_share=int(any(z[1]for z in opts))))
                protected=j in targets[i,pre+'_early']
                if protected:assert math.isfinite(max(values))
                checks.append(dict(i=i,trip=j+1,policy=pre,protected=int(protected),min_advance=max(values),possible_joint=joint_count))
    table(out/'necessary.csv',checks);table(out/'shipment.csv',examples)
    for row in checks:
        if row['protected']:print(row)
if __name__=='__main__':main(fresh())
