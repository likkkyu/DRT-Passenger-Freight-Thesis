"""Exact original-service load in the specified timetable, without promising residual pure freight trips."""
from access import *
def schedules(x,n,b,j,options,limit):
    # Each node advances a passenger prefix or one loading/unloading event.
    r=b['original'][j];dep,ret,clock=schedule(x,n,r)
    xy=[x['depot']]+x['loc'];w=x['time_windows']
    dd=[[math.dist(a,c)*10/25 for c in xy] for a in xy]
    goods=sorted(set(z['order']for z in options))
    mass={k:round(x['demand_cargo'][k-1]*20)for k in goods}
    pickup=collections.defaultdict(set);drop=collections.defaultdict(set)
    for z in options:pickup[z['p']].add(z['order']);drop[z['q']].add(z['order'])
    free=[0]
    for v in r:free.append(free[-1]+(1 if v<=n else -1))
    masks={k:1<<k for k in goods}
    paths={};count=0
    layer={(0,0,0,0):(dep,())}
    while layer:
        count+=len(layer);nxt={}
        def put(key,end,path):
            if key not in nxt or end<nxt[key][0]:nxt[key]=end,path
        for (p,taken,done,last),(t,path) in layer.items():
            final=p==len(r);v=0 if final else r[p];hi=limit if final else clock[v]
            if t+dd[last][v]>hi+TOL:continue
            opened=taken^done
            active=[k for k in goods if opened&masks[k]]
            if any(t+dd[last][k+n]>w[k+n-1][1]+TOL for k in active):continue
            if final:
                if not opened:
                    finish=t+dd[last][0]
                    if done not in paths or finish<paths[done][0]:paths[done]=(finish,path)
            elif free[p+1]+len(active)<=6:
                put((p+1,taken,done,v),hi+.05,path+(v,))
            if free[p]+len(active)<6:
                load=sum(mass[k]for k in active)
                for k in sorted(pickup[p]):
                    m=masks[k]
                    if m&taken or load+mass[k]>20:continue
                    lo,cap=w[k-1];s=max(lo,t+dd[last][k])
                    if s<=cap+TOL and s+.05+dd[k][v]<=hi+TOL:
                        put((p,taken|m,done,k),s+.05,path+(k,))
            for k in active:
                if k not in drop[p]:continue
                a=n+k;lo,cap=w[a-1];s=max(lo,t+dd[last][a])
                if s<=cap+TOL and s+.05+dd[a][v]<=hi+TOL:
                    put((p,taken,done|masks[k],a),s+.05,path+(a,))
        layer=nxt
    assert 0 in paths and all(m in paths for m in masks.values())
    assert all((bit^m)in paths for m in paths for bit in masks.values()if bit&m)
    return {k:v[1]for k,v in paths.items()},count
def combine(hosts):
    # Each feasible label is a set of freight served exactly once.
    combos={0:{}}
    for j,d in sorted(hosts.items(),key=lambda t:len(t[1])):
        updated=combos.copy()
        for m,path in d.items():
            if not m:continue
            for y,prev in combos.items():
                if y&m or (y|m)in updated:continue
                updated[y|m]=prev|{j:path}
        combos=updated
    return combos
def main(out):
    options=collections.defaultdict(list)
    for v in read(D/'access_a/options.json'):options[v['n'],v['i']].append(v)
    log=[];save=[];tot=0;t=time.monotonic()
    for n,i,key,x,plans in pairs():
        b=read(B/f'{n}_{i:02d}.json');assert key==b['id'];until,_=blocks(b)
        goods=[sum(1<<k for k in r if k<=n)for r in b['extra']];booked=sum(goods)
        cache={}
        for tail,handle in itertools.product(range(2),repeat=2):
            opt=collections.defaultdict(list)
            for v in options[n,i]:
                if v['tail']<=tail and v['handle']<=handle:opt[v['trip']].append(v)
            hosts={}
            for j,values in opt.items():
                limit=until[j] if tail else b['pax']['returns'][j]
                tag=(j,limit,tuple((v['p'],v['q'],v['order'])for v in values))
                if tag not in cache:
                    cache[tag],count=schedules(x,n,b,j,values,limit);tot+=count
                hosts[j]=cache[tag]
            combos=combine(hosts)
            full=[j for j,m in enumerate(goods)if m in combos]
            poss=0
            for m in combos:poss|=m
            for kind,f in [('booked',booked),('input',poss)]:
                best=max((m for m in combos if m&f==m),key=lambda m:(m.bit_count(),-m))
                m=dict(n=n,i=i,tail=tail,handle=handle,kind=kind)
                log.append(dict(**m,possible=(poss&f).bit_count(),best=best.bit_count(),whole=len(full),sets=len(combos)))
                save.append(dict(**m,witness=combos[best],served=best.bit_count(),withdraw={j:combos[goods[j]]for j in full}))
        if i%8==0 or i==31:print(n,i,tot,round(time.monotonic()-t,1),flush=True)
    table(out/'packed.csv',log);write(out/'solutions.json',save);print('ok',tot)
if __name__=='__main__':main(new())
