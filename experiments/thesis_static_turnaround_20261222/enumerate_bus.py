"""Enumerate complete stop sequences, preserving the passenger clock. Hours unless noted."""
import sys
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent/'thesis_static_repack_20261222'
sys.path.insert(0,str(BASE))
from conclude import final_data,locked,read,sha,manifest,write,table,replay,math,collections,time
from keep import schedule
from access import blocks
from residual import metrics
HERE=Path(__file__).resolve().parent
def cases():
    for path,hash_ in manifest(BASE).items():assert sha(BASE/path)==hash_,path
    for n,i,x,b in locked():
        a,q=final_data(n,i,'final')
        assert a['id']==q['id']==b['id']
        yield n,i,x,b,a,q
def fresh():
    z=HERE/sys.argv[1];assert z.parent==HERE;z.mkdir();return z
def enumerate_host(x,n,b,j,limit,firm,dist):
    r=b['original'][j]
    dep,ret,clock=schedule(x,n,r)
    w=x['time_windows'];counts=[0]
    for v in r: counts.append(counts[-1]+(1 if v<=n else -1))
    old=metrics(x,n,r,dep,clock)
    path=[];active=set();unseen=set(firm)
    size=[0]
    def dfs(pos,t,u,kg):
        size[0]+=1
        if size[0]>10000000:raise RuntimeError('incomplete enumeration')
        v=r[pos] if pos<len(r) else 0
        deadline=clock[v] if v else limit
        if t+dist[u][v]>deadline+1e-12:return
        if any(t+dist[u][k+n]>w[k+n-1][1]+1e-12 for k in active):return
        if not v and not active and len(path)>len(r):
            z=metrics(x,n,path,dep,clock)
            ids=sorted(firm-unseen)
            assert z[5]<=limit+1e-10 and abs(z[5]-t-dist[u][0])<=1e-10
            yield dict(source='complete_bus',path=path.copy(),host=j,ids=ids,dep=dep,ret=z[5],
                       km=z[0]-old[0],energy=z[1]-old[1],kgkm=z[2],co=z[4],late={str(k):0. for k in ids})
        if v and counts[pos+1]+len(active)<=6:
            path.append(v)
            yield from dfs(pos+1,deadline+.05,v,kg)
            path.pop()
        if counts[pos] or deadline-t<.05-1e-12:return
        for k in sorted(active|unseen):
            take=k in unseen
            if take and len(active)>=6:continue
            a=k if take else k+n
            load=kg+round(20*x['demand_cargo'][a-1])
            if load>20:continue
            lo,hi=w[a-1]
            now=max(t+dist[u][a],lo)
            if now>hi+1e-12 or now+.05+dist[a][v]>deadline+1e-12:continue
            path.append(a)
            if take:unseen.remove(k);active.add(k)
            else:active.remove(k)
            yield from dfs(pos,now+.05,a,load)
            if take:unseen.add(k);active.remove(k)
            else:active.add(k)
            path.pop()
    result=list(dfs(0,dep,0,0))
    assert not active and not path and unseen==firm
    return result,size[0]
def main(out):
    log=[];t=time.monotonic()
    for n,i,x,b,a,q in cases():
        coords=[x['depot']]+x['loc']
        dist=[[math.dist(u,v)*10/25 for v in coords]for u in coords]
        firm={k for r in b['extra'] for k in r if k<=n}
        lim,_=blocks(b)
        old={(z['host'],tuple(z['ids'])):z for z in a['pool'] if z['host']>=0}
        fresh_paths=[]
        for j,r in enumerate(b['original']):
            allr,nodes=enumerate_host(x,n,b,j,lim[j],firm,dist)
            assert len(allr)==len({tuple(z['path'])for z in allr})
            groups=collections.defaultdict(list)
            for z in allr:groups[j,tuple(z['ids'])].append(z)
            assert set(groups)=={k for k in old if k[0]==j}
            faster=lower=post=0
            for key,rows in groups.items():
                prev=old[key]
                assert abs(min(z['km']for z in rows)-prev['km'])<1e-7
                eq,=[z for z in rows if z['path']==prev['path']]
                assert all(abs(prev[k]-eq[k])<1e-7 for k in ['km','energy','ret','kgkm','co'])
                faster+=min(z['ret']for z in rows)<prev['ret']-1e-9
                lower+=min(z['energy']for z in rows)<prev['energy']-1e-9
                post+=max(z['co']for z in rows)>prev['co']
                fresh_paths.extend(z for z in rows if z!=eq)
            log.append(dict(n=n,i=i,host=j,old=len(groups),all=len(allr),faster=faster,lower_energy=lower,more_joint=post,nodes=nodes))
        write(out/f'{n}_{i:02d}.json',dict(id=a['id'],extra=fresh_paths))
        if i%8==0 or i==31:print(n,i,len(old),len(fresh_paths),round(time.monotonic()-t,2),flush=True)
    table(out/'services.csv',log)
if __name__=='__main__':main(fresh())
