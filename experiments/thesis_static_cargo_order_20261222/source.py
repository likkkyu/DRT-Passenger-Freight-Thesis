import sys, gzip, json, tarfile, collections, math
from pathlib import Path
D=Path(__file__).resolve().parent
E=D.parent
M=E/'thesis_static_mechanisms_20261222'
sys.path.insert(0,str(M))
from dataio import Inputs, F, ROOT, digest, verify_both, rows, table, sha
from delay import clock,compare,average
from slack import PAIR,samples
SRC=E/'thesis_static_ch3_trace_20261222/progress_b'
if not __debug__: raise SystemExit("assertions required")

class Source:
    def __init__(self):
        self.inv=Inputs(SRC/'inputs.json')
        self.paths={}
        for f in self.inv.lock:
            p=ROOT/f
            if p.parent.parent.name=='raw' and p.parent.name in ('100','200') and len(p.stem.split('_'))==3:
                i,m,j=p.stem.split('_')
                key=int(p.parent.name),int(i),m,int(j)
                assert key not in self.paths
                self.paths[key]=p
        self.index=self.inv.read(F/'index.json')
        self.profiles={n:self.inv.read(ROOT/self.index['config'][str(n)])['profile']for n in (100,200)}
        self.ref={(int(r['n']),int(r['i']),r['method'],int(r['repeat'])):r for r in rows(SRC/'runs.csv') if int(r['n']) in self.profiles}
        assert len(self.ref)==4399 and set(self.ref)==set(self.paths)
    def cases(self):
        for n in self.profiles:
            f=F/f'n{n}.jsonl.gz';self.inv.verify(f)
            with gzip.open(f,'rt') as stream:
                seen=set()
                for r in map(json.loads,stream):
                    i=r['i'];assert i not in seen;seen.add(i)
                    if i==-1 or (n==200 and i==52):continue
                    x=r['sample'];h=digest(x);assert h==r['scenario']
                    plans={}
                    for m,k in [('DRL',1),('GA',5),('SA',5)]:
                        for j in range(k):
                            key=n,i,m,j
                            u=self.inv.read(self.paths[key])
                            best=u['best'];ref=self.ref[key]
                            assert u['scenario']==ref['scenario']==h
                            assert digest(best['actions'])==ref['plan_sha']==best['audit']['plan_sha']
                            plans[m,j]=best
                    yield 'formal',n,i,x,plans
                assert seen==set(range(-1,200))
        meta=json.loads((PAIR/'final/audit.json').read_text())
        path=PAIR/'snapshot_final.tar.gz'
        assert sha(path)==meta['snapshot_sha256']
        with tarfile.open(path) as z:
            members={m.name:m for m in z}
            for n,models in [(100,('e10','e9')),(200,('e6','e7'))]:
                data=PAIR/f'n{n}_samples.pt'
                assert sha(data)==meta['scales'][str(n)]['sample_sha256']
                for i,x in enumerate(samples(data)):
                    plans={}
                    for m in models:
                        r,=json.load(z.extractfile(members[f'pairs/n{n}/{m}_{i:02d}.json']))['rows']
                        plans[m,0]=dict(actions=r['actions'],audit=verify_both(x,n,r['actions'],self.profiles[n])[0])
                    yield 'dev',n,i,x,plans
                assert i==31

def split(seq,n):
    path=[]
    for a in seq:
        if a==2*n+1:
            assert not path
            yield None
        elif a:path.append(a)
        elif path:
            yield tuple(path)
            path=[]
        else: raise AssertionError('unexpected pad')
    assert not path

def trace(x,n,path):
    xy=[x['depot'],*x['loc']]
    t=dep=max(10.,x['time_windows'][path[0]-1][0]-math.dist(xy[0],xy[path[0]])*10/25)
    start={};late={};km=energy=0.;u=h=f=0
    for a in (*path,0):
        d=math.dist(xy[u],xy[a])*10
        km+=d;energy+=.18*d*(1+(65*h+f)/10000)
        arr=t+d/25
        if not a:break
        lo,hi=x['time_windows'][a-1]
        start[a]=max(arr,lo);t=start[a]+.05
        h+=round(x['demand_passenger'][a-1]*15);f+=round(x['demand_cargo'][a-1]*20)
        if a>n and not x['node_type'][a-1]:late[a]=max(0.,arr-hi)*60
        u=a
    return dep,arr,km,energy,start,late

def fresh():
    p=D/sys.argv[1]
    assert p.parent==D
    p.mkdir();return p
if __name__=='__main__':
    s=Source()
    cnt=collections.Counter()
    for batch,n,i,x,plans in s.cases():
        for path in {p for b in plans.values() for p in split(b['actions'],n)if p}:
            l=trace(x,n,path)[-1]
            if any(l.values()):cnt[len(path)//2,len(l)]+=1
    print(sum(cnt.values()),sorted(cnt.items()))
