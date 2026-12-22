"""Independent flexible scheduling bound. Hours, service START time variables."""
from run import *
def flex(s,pool,req):
    n=len(s['loc'])//2;xy=[s['depot']]+s['loc']
    ids=[0]+sorted(pool)+sorted(j+n for j in pool)
    d={a:{b:math.dist(xy[a],xy[b])*.4 for b in ids}for a in ids}
    tw=[(10,16)]+s['time_windows'];pax={j for j in pool if s['node_type'][j-1]}
    def solve(route):
        # Each edge (i,j,w) means start[j] >= start[i]+w.
        edges=[];lo=[10];hi=[16]
        for j,v in enumerate(route[1:],1):
            lo.append(tw[v][0]);hi.append(tw[v][1] if v<=n or v-n in pax else 16.)
            edges.append((j-1,j,d[route[j-1]][v]+(.05 if j>1 else 0)))
            if v-n in pax:
                edges.append((j,route.index(v-n),-.05-min(70/60,d[v-n][v]+.5)))
        back=d[route[-1]][0]+.05
        hi[-1]=min(hi[-1],16-back)
        edges.append((len(route)-1,0,back-3))
        for _ in route:
            change=False
            for a,b,w in edges:
                y=lo[a]+w
                if y>hi[b]+1e-12:return
                if y>lo[b]+1e-13:lo[b]=y;change=True
            if not change:return lo
        return None
    steps=0
    def dfs(route,clock,taken,on):
        nonlocal steps
        steps+=1
        if steps>200000:raise TimeoutError
        if len(route)==9:
            assert not on and req<=taken and len(taken)==4
            return route,clock
        left=4-len(taken)
        opts=sorted(n+j for j in on)
        if left:
            start=clock[-1]+(.05 if taken else 0)
            viable={j for j in pool-taken if start+d[route[-1]][j]<=tw[j][1]+1e-12}
            if not req-taken<=viable or len(viable)<left:return
            opts+=sorted(req-taken if left==len(req-taken) else viable,key=lambda a:(a not in req,tw[a][1],a))
        for v in opts:
            new_on=on|{v} if v<=n else on-{v-n}
            if sum(round(s['demand_passenger'][j-1]*15)for j in new_on)>15:continue
            # At most 4 requests, hence at most 12 kg, at most four open pairs.
            t=solve(route+[v])
            if t:
                r=dfs(route+[v],t,taken|new_on,new_on)
                if r:return r
    try:r=dfs([0],[10],set(),set())
    except TimeoutError:return 'unknown',steps,None
    if not r:return 'no',steps,None
    route,t=r
    assert t[0]>=10 and t[-1]+.05+d[route[-1]][0]<=min(16,t[0]+3)+1e-10
    for i,v in enumerate(route[1:],1):
        assert t[i]>=max(tw[v][0],t[i-1]+d[route[i-1]][v]+(.05 if i>1 else 0))-1e-10
        if v<=n or v-n in pax:assert t[i]<=tw[v][1]+1e-10
        if v-n in pax:assert t[i]-t[route.index(v-n)]-.05<=min(70/60,d[v-n][v]+.5)+1e-10
    return 'yes',steps,r
if __name__=='__main__':
    out,inp,res=map(Path,sys.argv[1:]);out.mkdir();rows=[]
    with (res/'cases.csv').open(encoding='utf-8-sig')as f:
        hist={(int(z['n']),int(z['e']),int(z['i']),int(z['draw'])):z for z in csv.DictReader(f)}
    for n in (100,200):
        xs=load(inp/f'x{n}.json')
        for z in load(inp/f'a{n}.json'):
            k=(n,z['e'],z['i'],z['draw'])
            if k not in hist:continue
            trips,_=parse(z);s=xs[z['i']]
            pool=set(range(1,n+1))-{j for r in trips[:-1] for j in r if j<=n}
            for field in ('pax','all'):
                if hist[k][field+'_state']!='no':continue
                req={j for j in trips[-1]if j<=n and (field=='all' or s['node_type'][j-1])}
                status,steps,proof=flex(s,pool,req)
                rows.append(dict(n=n,e=k[1],i=k[2],draw=k[3],field=field,required=json.dumps(sorted(req)),status=status,steps=steps,proof=json.dumps(proof)))
    table(out,'retimed',rows)
