"""Independent bound by enumerating all paired permutations. Re-evaluate departure-only witnesses."""
from run import *
import numpy as np,itertools
out,inp,flex=map(Path,sys.argv[1:]);out.mkdir()
pat='clock = departure = max(10., tw[a-1][0] - length/25)'
assert src.count(pat)==1
alt=vars(model).copy()
exec(src.replace(pat,pat+"""
            if trips==last:
                require(new_time >= departure-1e-12, 'early dispatch')
                clock = departure = new_time"""),alt)
perm=np.asarray([p for p in itertools.permutations(range(8))if all(p.index(i)<p.index(i+4) for i in range(4))])
assert perm.shape==(2520,8)
def bound(s,pool,required):
    # Necessary conditions only. Ignore rides, load and service close except return time.
    n=len(s['loc'])//2
    xy=np.array([s['depot']]+s['loc'])
    km=np.linalg.norm(xy[:,None,:]-xy[None,:,:],axis=2)*10
    tw=np.array([[10,16]]+s['time_windows']);tw[n+1:,1]=16
    alive=0;total=0
    for extra in itertools.combinations(sorted(pool-required),4-len(required)):
        v=sorted(required)+list(extra)
        R=np.asarray(v+[j+n for j in v])[perm]
        t=10+km[0,R[:,0]]/25
        upper=tw[R[:,0],1]-km[0,R[:,0]]/25
        good=np.ones(len(R),bool)
        for j in range(8):
            if j:t=t+.05+km[R[:,j-1],R[:,j]]/25
            t=np.maximum(t,tw[R[:,j],0]);good&=t<=tw[R[:,j],1]+1e-10
        good&=(t+.05+km[R[:,-1],0]/25<=np.minimum(16.,upper+3)+1e-10)
        alive+=int(good.sum());total+=len(good)
    return total,alive
def travel(s,r,depart=None):
    n=len(s['loc'])//2;xy=[s['depot']]+s['loc'];w=s['time_windows'];a=0;times={}
    leg=lambda u,v:math.dist(xy[u],xy[v])*.4
    first=max(10,w[r[0]-1][0]-leg(0,r[0]));t=depart if depart is not None else first
    for v in r:
        t=max(t+leg(a,v),w[v-1][0]);times[v]=t
        t+=.05;a=v
    return first,t+leg(a,0),times
rows=[];neg=[]
with (flex/'retimed.csv').open(encoding='utf-8-sig')as f:q=list(csv.DictReader(f))
for n in [100,200]:
    xs=load(inp/f'x{n}.json');data=load(inp/f'a{n}.json')
    for v in q:
        if int(v['n'])!=n:continue
        tag={k:int(v[k])for k in ('n','e','i','draw')}
        z,=[z for z in data if all(z[k]==a for k,a in tag.items())]
        trips,_=parse(z);s=xs[z['i']]
        req=set(json.loads(v['required']));pax={j for j in trips[-1]if j<=n and s['node_type'][j-1]}
        assert pax<=req
        if v['status']=='no':
            pool=set(range(1,n+1))-{j for r in trips[:-1] for j in r if j<=n}
            count,left=bound(s,pool,req)
            neg.append(dict(**tag,count=count,left=left));continue
        nodes,start=json.loads(v['proof']);r=nodes[1:];assert req<=set(r)
        first,back,t=travel(s,r,start[0])
        assert max(abs(t[j]-b)for j,b in zip(r,start[1:]))<1e-9
        alt.update(last=len(trips),new_time=start[0])
        verdict,result=check(s,trips[:-1]+[r],alt['evaluate'],pax)
        assert verdict=='pass' and abs(back-result['returns'][-1])<1e-9
        old=travel(s,trips[-1])[2]
        shift=[60*(t[j]-old[j])for j in pax]
        default=check(s,trips[:-1]+[r])[0]
        assert default!='pass'
        rows.append(dict(**tag,field=v['field'],fixed_error=default,delta_min=60*(start[0]-first),minutes=60*(back-start[0]),
            pax=len(pax),moved=sum(abs(x)>1e-8 for x in shift),advance=max([0]+[-x for x in shift]),delay=max([0]+shift),km=result['km']))
table(out,'confirmed',rows);table(out,'negative',neg)
