from source import *
import ctypes as ct
from functools import lru_cache

modes=['early','punctual','resource_free']
def library(path):
    f=ct.CDLL(str(Path(path).resolve())).examine
    f.argtypes=[ct.c_int,ct.c_int,ct.POINTER(ct.c_int),ct.POINTER(ct.c_double),ct.POINTER(ct.c_double)]+[ct.c_double]*4+[ct.c_int]*2
    f.restype=ct.c_int
    return f

def check(x,n,path,orig,new,mode):
    dep,ret,km,e,st,l=orig
    assert sorted(new)==sorted(path)
    p=lambda a:bool(x['node_type'][a-1])
    assert [a for a in new if p(a)]==[a for a in path if p(a)]
    d,t,k,h,s,v=trace(x,n,new)
    assert d==dep and t<=ret+1e-12
    assert all(s[a]==st[a] for a in path if p(a))
    assert v.keys()==l.keys() and all(v[a]<=l[a]+1e-9 and (l[a] or not v[a]) for a in v)
    if mode==0:assert all(s[a]<=st[a]+1e-12 for a in v)
    if mode<2:assert k<=km+1e-10 and h<=e+1e-10
    return sum(a>0 for a in v.values())

def examine(f,x,n,path,orig,cap=100000000,flags=0):
    dep,ret,km,e,st,l=orig
    miss=sum(a>0 for a in l.values())
    length=len(path)
    xy=[x['depot']]+[x['loc'][a-1]for a in path]
    d=[math.dist(u,v)*10 for u in xy for v in xy]
    z=[];needs=[]
    for a in path:
        lo,hi=x['time_windows'][a-1]
        h=round(x['demand_passenger'][a-1]*15)
        g=round(x['demand_cargo'][a-1]*20)
        end=st[a] if h else hi if g>0 else max(hi,st[a])
        z.extend([lo,hi,h,g,st[a],l.get(a,0),end])
        needs.append(path.index(a-n)+1 if a>n else 0)
    z+=needs
    out=(ct.c_int*(length*3+3))()
    nodes=f(length,cap,out,(ct.c_double*len(d))(*d),(ct.c_double*len(z))(*z),dep,ret,km,e,miss,flags)
    assert 0<nodes<=cap
    results=[]
    for r in range(3):
        new=tuple(path[q-1] for q in out[length*r:length*(r+1)])
        lost=out[length*3+r]
        assert lost==check(x,n,path,orig,new,r)
        results.append((new,miss-lost,lost if nodes>=cap else 0))
    assert miss>=results[2][1]>=results[1][1]>=results[0][1]>=0
    return nodes,results
if __name__=='__main__':
    s=Source();f=library(sys.argv[1]);cnt=collections.Counter()
    for batch,n,i,x,plans in s.cases():
        if n==100:continue
        for path in {p for b in plans.values() for p in split(b['actions'],n)if p}:
            base=trace(x,n,path)
            if not any(base[-1].values()):continue
            nodes,r=examine(f,x,n,path,base)
            cnt['examined']+=1;cnt['nodes']+=nodes;cnt['peak']=max(nodes,cnt['peak'])
            for label,(a,g,u)in zip(modes,r):
                cnt[label]+=g;cnt['unresolved']+=int(u>0)
        if i==12:break
    print(cnt)
