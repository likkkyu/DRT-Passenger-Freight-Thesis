"""Use original cost, candidate and tie-breaking rules but reject tolerances above 1e-12 hours."""
import anchor as old
from anchor import *
def bounds(x,n,path):
    import math
    a=[x['depot']]+x['loc'];windows=x['time_windows']
    def drive(u,v):return math.dist(a[u],a[v])*10/25
    t=dep=max(10.,windows[path[0]-1][0]-drive(0,path[0]));prev=0;s={}
    for z in path:
        l,h=windows[z-1]
        t=max(l,t+drive(prev,z));s[z]=t
        if z<=n:yield 'pickup',z,t-h
        elif x['node_type'][z-1]:
            yield 'pax_window',z,t-h
            yield 'ride',z,t-s[z-n]-.05-70/60
            yield 'excess',z,t-s[z-n]-.05-drive(z-n,z)-.5
        t+=.05;prev=z
    t+=drive(prev,0)
    yield 'close',0,t-16
    yield 'duration',0,t-dep-3
class Strict(RouteEngine):
    def _route(self,r):
        v=super()._route(r)
        if not r or v is None:return v
        if any(err>1e-12 for _,_,err in bounds(self.s,self.n,r)):return None
        return v
def setup(n,x,vehicles=None):
    base=engine(n,x,vehicles)
    return Strict(x,base.c,base.profile,vehicles)
def main2(out):
    old.engine=setup
    main(out)
    old.engine=engine
    assert sha(out/'prior.csv')==sha(D/'anchor_a/prior.csv')
    audit=[];diff=[]
    for n,i,key,x,_ in pairs():
        anchor=read(out/f'{n}_{i:02d}.json')
        p=build(engine(n,x));g=build(engine(n,x,(n+5)//6-len(p)),False)
        for label,z in [('pax',p),('cargo',g)]:
            valid=True
            for j,r in enumerate(z):
                for reason,b,err in bounds(x,n,r):
                    if err>1e-12:
                        valid=False
                        audit.append(dict(n=n,i=i,unit=label,trip=j,node=b,reason=reason,excess_s=err*3600,route=' '.join(map(str,r))))
            s=anchor['original' if label=='pax'else 'extra']
            diff.append(dict(n=n,i=i,unit=label,strict_ok=int(valid),equal=int([list(r)for r in z]==s),
                count=sum(len(r)for r in z)//2,new_count=sum(len(r)for r in s)//2,old=len(z),new=len(s)))
    table(out/'tolerance.csv',audit);table(out/'equal.csv',diff)
    print('old boundaries',len(audit),'changes',sum(not b['equal']for b in diff))
if __name__=='__main__':main2(new())
