"""Independent minute-based check of all flexible-time witnesses."""
from run import *
from collections import Counter
def records(path):
    with open(path,encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def tag(z):return tuple(int(z[k]) for k in ('n','e','i','draw'))
def key(z):return tag(z)+(z['mode'],int(z['reserve']))
def test(s,trips,u):
    n=len(s['loc'])//2;old=trips[-1];xy=[s['depot']]+s['loc'];w=s['time_windows']
    req={j for j in old if j<=n and s['node_type'][j-1]}
    leg=lambda a,b:24*math.dist(xy[a],xy[b])
    ref={};t=600;a=0
    for j in old:
        ref[j]=max(t+leg(a,j),60*w[j-1][0]);t=ref[j]+3;a=j
    r,tt=json.loads(u['proof']);tt=[60*x for x in tt]
    assert len(r)==len(tt)==9 and len(set(r))==9 and r[0]==0 and tt[0]>=600-1e-8
    assert req<=set(r) and not set(r)&{v for t in trips[:-1]for v in t}
    locked={'free':set(),'pickup':req,'both':req|{j+n for j in req}}[u['mode']]
    load={};h=f=0
    for a,j in enumerate(r[1:],1):
        t=tt[a];v=r[a-1]
        assert t+1e-8>=tt[a-1]+(3 if v else 0)+leg(v,j)
        if j in locked:assert abs(t-ref[j])<1e-8
        assert 60*w[j-1][0]-1e-8<=t<=957+1e-8
        if j<=n or s['node_type'][j-1]:assert t<=60*w[j-1][1]+1e-8
        h+=round(s['demand_passenger'][j-1]*15);f+=round(s['demand_cargo'][j-1]*20)
        assert 0<=h<=15 and 0<=f<=20
        if j<=n:load[j]=t+3
        else:
            ride=t-load.pop(j-n)
            if s['node_type'][j-1]:assert ride<=min(70,30+leg(j-n,j))+1e-8
    assert not load and h==f==0
    assert tt[-1]+3+leg(r[-1],0)<=min(tt[0]+180-int(u['reserve']),960)+1e-8
if __name__=='__main__':
    out,inp,exp,subset=map(Path,sys.argv[1:]);out.mkdir()
    data={key(z):z for z in records(exp/'locks.csv')}
    assert len(data)==927 and all(data[key(z)]==z for z in records(subset/'locks.csv'))
    cnt=Counter()
    for n in [100,200]:
        xs=load(inp/f'x{n}.json')
        for z in load(inp/f'a{n}.json'):
            if tag(z)+('free',0)not in data:continue
            routes,_=parse(z);s=xs[z['i']]
            assert check(s,routes[:-1])[0]=='pass'
            for mode in ('free','pickup','both'):
                for b in (0,1,5):
                    u=data[tag(z)+(mode,b)]
                    assert u['status'] in ('yes','no')
                    if u['status']=='yes':
                        test(s,routes,u)
                        assert all(data[tag(z)+(m,v)]['status']=='yes' for m in ('free','pickup','both')[:1+('free','pickup','both').index(mode)] for v in (0,1,5)if v<=b)
                    cnt[n,z['e'],mode,b,u['status']]+=1
    assert sum(cnt.values())==927
    table(out,'totals',[dict(n=n,e=e,mode=m,reserve=b,yes=cnt[n,e,m,b,'yes'],no=cnt[n,e,m,b,'no'])for n,e,m,b in sorted(set(k[:4]for k in cnt))])
    print(sum(c for k,c in cnt.items() if k[-1]=='yes'),sum(cnt.values()))
