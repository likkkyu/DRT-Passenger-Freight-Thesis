"""Post-hoc robustness: both arms may choose every archived output cargo route.
Independently indexed set-cover recursion. Reuse passenger-chain enumeration."""
from cover import *
from functools import lru_cache

class Indexed:
    def __init__(self,bank):
        self.bank=bank
        self.rows=list(bank)
        self.calls=0
        self.solve=lru_cache(None)(self.exact)
        self.pivot={}
        self.sizes={}
        self.maxn=max(m.bit_count() for m in self.rows)
        self.all=0
        for j,m in enumerate(self.rows):
            self.all|=m
            size=m.bit_count()
            self.sizes[size]=self.sizes.get(size,0)|(1<<j)
            for b in bits(m):
                self.pivot[b]=self.pivot.get(b,0)|(1<<j)
        self.limits={(a,b):sum(x for n,x in self.sizes.items() if a<=n<=b)
                     for a in range(4,self.maxn+1) for b in range(a,self.maxn+1)}

    def exact(self,m,k):
        self.calls+=1
        n=m.bit_count()
        if not k:return (0.,()) if not m else None
        if n<4*k or n>k*self.maxn or m&~self.all:return None
        if k==1:
            return (self.bank[m][0],(m,)) if m in self.bank else None
        lo=max(4,n-(k-1)*self.maxn)
        hi=min(self.maxn,n-4*(k-1))
        allowed=self.limits[lo,hi]
        for b in bits(self.all^m):
            allowed&=~self.pivot[b]
            if not allowed:return None
        members=allowed
        best_count=len(self.rows)+1
        for b in bits(m):
            poss=self.pivot[b]&allowed
            count=poss.bit_count()
            if not count:return None
            if count<best_count:
                members=poss
                best_count=count
        best=None
        for bit in bits(members):
            z=self.rows[bit.bit_length()-1]
            if k==2 and m^z not in self.bank:continue
            res=self.solve(m^z,k-1)
            if res is not None:
                v=self.bank[z][0]+res[0],(z,)+res[1]
                if best is None or v<best:best=v
        return best

    minimum=Cover.minimum

def outcomes():
    for j in SEEDS:
        yield read(L/f'result_{j}.json')

def additions(s,files,diagnostics,mode):
    bag=set()
    if mode in ('delivered','expanded'):
        for archive in files:
            for r in archive[s.i].values():
                bag.update(tuple(z) for z in r['routes'][s.k:])
    if mode=='expanded':
        for w in diagnostics:
            if w['i']==s.i and w['strict']=='ok':
                bag.update(tuple(z) for z in w['routes'][s.k:])
    return sorted(bag-set(map(tuple,s.b['extra'])))

def normalize(s,w):
    # Keep every service timestamp. Wait at depot up to original departure
    # where possible. Never move beyond the latest departure to reach stop 1.
    for j,(path,t) in enumerate(zip(w['original'],w['times'])):
        latest=t[1]-s.e.distance[0][path[0]]*2.4
        t[0]=max(t[0],min(latest,s.pure[j][6]*60))
    w['advance']=max(0.,max(s.pure[j][6]*60-t[0] for j,t in enumerate(w['times'])))
    return w

def solve_scene(s,r,limits,add,groups=None):
    bank=subroutes(s,r,limits,add)
    c=Indexed(bank)
    pure=tuple(map(tuple,s.original))
    empty={0:(sum(distance(s.e,z) for z in pure),pure)}
    rows=[record(s,limits,'raw',True,0,pure,r['cargo'],empty)]
    k,_,_,_,paths,extra=choose(s,limits,empty,c,len(r['cargo']))
    rows.append(record(s,limits,'separate',True,0,paths,extra,empty))
    for fixed in (True,False):
        for shift in (0,3,5,10):
            states=passengers(s,limits,fixed,shift,groups=groups)
            rank=choose(s,limits,states,c,k)
            rows.append(normalize(s,record(s,limits,'shared',fixed,shift,*rank[-2:],states)))
    return rows,dict(i=s.i,extra_sources=len(add),banks=len(bank),calls=c.calls)

def run_indexed(out,mode):
    check(mode in ('archived','delivered','expanded'),'mode')
    files=list(outcomes())
    diagnostics=read(OLD/'sensitivity_a/plans.json')
    summary=[]
    stats=[]
    with (out/'paths.jsonl').open('x') as f:
        for s,r,limits in inputs():
            add=additions(s,files,diagnostics,mode)
            rows,log=solve_scene(s,r,limits,add)
            stats.append(log)
            for w in rows:
                print(json.dumps(w,allow_nan=False,separators=(',',':')),file=f)
                summary.append({k:v for k,v in w.items() if k not in ('original','cargo','times')})
            if s.i%8==7:print(s.i,log,flush=True)
            f.flush()
            time.sleep(.18)
    table(out/'metrics.csv',summary)
    table(out/'complexity.csv',stats)
    write(out/'source.json',dict(mode=mode))
if __name__=='__main__':
    run_indexed(outdir(sys.argv[1]),sys.argv[2])
