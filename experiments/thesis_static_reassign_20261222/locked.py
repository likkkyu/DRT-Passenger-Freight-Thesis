from pathlib import Path
import sys, itertools, functools, collections, math, json, gzip, time
D=Path(__file__).resolve().parent
PREV=D.parent/'thesis_static_cargo_order_20261222'
sys.path.insert(0,str(PREV))
from source import Source, trace, verify_both, split, sha, table, rows, digest, ROOT, SRC, PAIR
from overlap import joint, encounters
if not __debug__:raise SystemExit('enable assertions')
EPS=1e-12
def fresh():
    out=D/sys.argv[1];assert out.parent==D;out.mkdir();return out
def dis(x):
    xy=[x['depot']]+x['loc']
    @functools.lru_cache(None)
    def d(a,b):return math.dist(xy[a],xy[b])*10/25
    return d
class Route:
    def __init__(self,x,n,r,d):
        self.x,self.n,self.r,self.d=x,n,r,d
        self.dep,self.ret,self.km,self.e,self.t,self.l=trace(x,n,r)
        self.mixed=any(x['node_type'][a-1]for a in r)
        self.units={v:round(x['demand_cargo'][v-1]*20)for v in r}
        self.gaps=[];self.count=[];self.kg=[];self.pax=[]
        load=f=h=0
        for j,(a,b) in enumerate(zip((0,*r),(*r,0))):
            if a:
                load+=1 if a<=n else -1
                f+=self.units[a]
                h+=round(x['demand_passenger'][a-1]*15)
            lo=self.t[a]+.05 if a else self.dep;hi=self.t[b] if b else self.ret
            wait=hi-lo-d(a,b)
            assert wait>=-EPS
            if wait>=.05-EPS:self.gaps.append((j,a,b,lo,hi))
            self.count.append(load);self.kg.append(f);self.pax.append(h)
        assert all(j and j<len(r) for j,*_ in self.gaps)
        self.count=tuple(self.count);self.kg=tuple(self.kg)
    def insert(self,k):
        # A gap index j denotes immediately before original stop j (zero based).
        x,n,d=self.x,self.n,self.d
        w=x['time_windows'];g=k+n;size=round(x['demand_cargo'][k-1]*20)
        starts=w[k-1];end=w[g-1]
        for a,u,v,beg,limit in self.gaps:
            if self.count[a]>=6 or self.kg[a]+size>20:continue
            p=max(starts[0],beg+d(u,k))
            if p>starts[1]+EPS or p+.05+d(k,v)>limit+EPS:continue
            for b,i,j,lo,hi in self.gaps:
                if b<a:continue
                if max(self.count[a:b+1])>=6 or max(self.kg[a:b+1])+size>20:break
                q=max(end[0],(p+.05+d(k,g) if a==b else lo+d(i,g)))
                if q+.05+d(g,j)>hi+EPS:continue
                # positive on-board distance with passengers, for this shipment
                shared=(self.pax[a]>0 and d(k,g)>0) if a==b else (
                         self.pax[a]>0 and d(k,v)>0 or self.pax[b]>0 and d(i,g)>0 or
                         any(self.pax[z]>0 and d(self.r[z-1],self.r[z])>0 for z in range(a+1,b)))
                yield a,b,p,q,bool(self.pax[a] or self.pax[b]),bool(shared)
    def build(self,k,a,b):
        return self.r[:a]+(k,)+self.r[a:b]+(k+self.n,)+self.r[b:]
    def remove(self,k):
        return tuple(a for a in self.r if a!=k and a!=k+self.n)

def qualify(row,k,option,kind):
    a,b,p,q,op,co=option
    if kind.startswith('empty') and op:return False
    if kind.endswith('early'):return p<=row.t[k]+EPS and q<=row.t[k+row.n]+EPS
    if kind.endswith('pick') and p>row.t[k]+EPS:return False
    if kind.endswith('drop') and q>row.t[k+row.n]+EPS:return False
    if kind.endswith(('punctual','pick','drop')):
        deadline=row.x['time_windows'][k+row.n-1][1]
        return q<=max(deadline,row.t[k+row.n])+EPS
    raise ValueError(kind)
MODES=['allow_punctual','empty_punctual','allow_early','empty_early']
def scenarios(s):
    for batch,n,i,x,plans in s.cases():
        d=dis(x);cache={}
        for (m,j),b in plans.items():
            parts=[p for p in split(b['actions'],n)if p]
            for p in parts:
                if p not in cache:cache[p]=Route(x,n,p,d)
            rs=[cache[p] for p in parts]
            meta=dict(batch=batch,n=n,i=i,m=m,j=j)
            yield meta,b,rs
        d.cache_clear()
def main(out):
    s=Source();data=[];groups=[];found=[];t=time.monotonic()
    for meta,b,rs in scenarios(s):
        rec=[(j,v)for j,v in enumerate(rs) if v.mixed]
        pure=[(j,v)for j,v in enumerate(rs) if not v.mixed]
        n=meta['n']
        groups.append(dict(**meta,pure=len(pure),receivers=len(rec),gaps=sum(len(v.gaps)for j,v in rec),
                           usable=sum(bool(v.gaps)for j,v in rec),goods=sum(len(v.l)for j,v in pure)))
        for j,r in pure:
            ks=[a-n for a in r.l]
            cand={k:[(l,o) for l,v in rec for o in v.insert(k)] for k in ks}
            row=dict(**meta,trip=j+1,goods=len(ks),late=sum(v>0 for v in r.l.values()),any_time=sum(bool(cand[k])for k in ks))
            for mode in MODES:
                edges={k:[(l,o)for l,o in cand[k] if qualify(r,k,o,mode)]for k in ks}
                row[mode]=sum(bool(y)for y in edges.values())
                if all(edges.values()):
                    found.append(dict(**meta,trip=j+1,mode=mode,possible={k:len(y) for k,y in edges.items()}))
            data.append(row)
    table(out/'trips.csv',data);table(out/'plans.csv',groups)
    (out/'potential.json').write_text(json.dumps(found,indent=1))
    print('elapsed',time.monotonic()-t,len(groups),len(data),len(found))
if __name__=='__main__':main(fresh())
