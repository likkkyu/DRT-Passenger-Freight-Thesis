"""Recompute route clocks, then score already validated metrics using the frozen scalar cost code."""
from choose import *
from anchor import engine,ROOT,F
import ast,functools,inspect,copy
def reward_definition():
    parent=HERE.parent/'thesis_reward_20261221';p=parent/'policy.py'
    assert sha(p)==manifest(parent)['policy.py']
    src=p.read_text()
    fun,=[f for f in ast.parse(src).body if isinstance(f,ast.FunctionDef) and f.name=='reward']
    env={};exec(compile(ast.get_source_segment(src,fun),str(p),'exec'),env)
    return env['reward']
def postpone(x,n,r):
    assert r['host']==-1
    xy=[x['depot']]+x['loc'];w=x['time_windows']
    def travel(u,v):return math.dist(xy[u],xy[v])*10/25
    end=r['ret'];z=end;v=0
    for a in reversed(r['path']):
        lo,hi=w[a-1]
        if a>n:hi+=r['late'][str(a-n)]/60
        z=min(hi,z-.05-travel(a,v));assert z+1.e-9>=lo
        v=a
    dep=z-travel(0,v)
    assert dep>=r['dep']-1e-9
    t=dep;u=0;slack=float('inf')
    for a in r['path']:
        lo,hi=w[a-1];t=max(lo,t+travel(u,a))
        if a>n:
            assert abs(60*max(0.,t-hi)-r['late'][str(a-n)])<1e-7
            hi+=r['late'][str(a-n)]/60
        assert t<=hi+1e-9
        slack=min(slack,hi-t)
        u=a;t+=.05
    assert abs(t+travel(u,0)-end)<1e-9
    return dict(r,dep=dep,duration=60*(end-dep))
def costs(e,n,b,x,a,setup):
    # Keep the audited departure times. Only call RouteEngine.cost on cached stop metrics.
    src=Path(inspect.getsourcefile(type(e)))
    assert sha(src)==read(F/'index.json')['inputs'][str(src.relative_to(ROOT))]
    setup[n]=dict(code=sha(src),path=str(src.relative_to(ROOT)),config=e.c,profile=e.profile)
    dep=b['pax']['departures'];pax=[]
    for j,r in enumerate(b['original']):
        orig=metrics(x,n,r,dep[j],schedule(x,n,r)[2]);pax.append(orig)
        e.cache[tuple(r)]=dict(orders=tuple(k for k in r if k<=n),energy=orig[1],distance=orig[0],passenger_minutes=0,cargo_minutes=0)
    for z in a['pool']:
        j=z['host'];km,energy=(pax[j][:2] if j>=0 else (0.,0.))
        r=z['path'];e.cache[tuple(r)]=dict(orders=tuple(k for k in r if k<=n),energy=energy+z['energy'],
             distance=km+z['km'],passenger_minutes=0,cargo_minutes=sum(z['late'].values()))
    def compute(idx,row):
        lines=b['original'].copy()
        for v in idx:
            z=a['pool'][v]
            if z['host']<0:lines.append(z['path'])
            else:lines[z['host']]=z['path']
        res=e.cost(lines)
        assert res is not None and abs(res['energy']-row['energy'])<1.e-7 and abs(res['distance']-row['km'])<1.e-7
        assert e.evaluations==0
        return dict(J=res['objective'],raw=res['raw_cost'],reject=res['reject_penalty'],shared=row['moved'],added=row['trips'],
                    total=len(row['late']),ontime=row['timely'],late_fee=res['cargo_delay_cost'])
    return compute
def main(out):
    reward=reward_definition()
    setup={};data=[];ref=[];clocks=[];start=time.monotonic()
    replay.read=functools.lru_cache(maxsize=1)(read)
    for n,i,x,b,a,q in cases():
        enrich(a,b,n,i)
        cache=costs(engine(n,x),n,b,x,a,setup)
        record=read(HERE/'all_a'/f'{n}_{i:02d}.json');assert record['id']==a['id']
        idx=q['groups']['pure']['idx']
        assert idx in record['ids']
        active=set(k for ids in record['ids']for k in ids)
        new=dict(a,pool=a['pool'].copy())
        for j in sorted(active):
            r=a['pool'][j]
            if r['host']>=0:continue
            v=postpone(x,n,r)
            new['pool'][j]=v
            clocks.append(dict(n=n,i=i,j=j,start=r['dep'],later=v['dep'],returned=r['ret'],adjust=(v['dep']-r['dep'])*60))
        base=assess(a,idx);refcost=cache(idx,base);shift=assess(new,idx)
        d=duration(a,idx);adj=duration(new,idx)
        ref.append(dict(n=n,i=i,count=len(record['ids']),base=record['ids'].index(idx),duration=d,adjusted=adj,peak=base['peak'],peak2=shift['peak'],**refcost))
        for k,ids in enumerate(record['ids']):
            row=assess(a,ids);after=assess(new,ids);assert valid(row,base)
            assert after['peak']<=row['peak']
            z=dict(row,late={str(h):v for h,v in row['late'].items()})
            measured,_=replay.check(n,i,x,b,a['pool'],z)
            again,_=replay.check(n,i,x,b,new['pool'],dict(z,peak=after['peak']))
            assert measured==again
            res=cache(ids,row);assert res['reject']==refcost['reject']
            saving=base['trips']-row['trips'];dkm=base['km']-row['km'];de=base['energy']-row['energy']
            df=refcost['late_fee']-res['late_fee']
            assert abs(refcost['raw']-res['raw']-de-df-20*saving)<1e-7
            old=reward(res,refcost,'old');cnt=reward(res,refcost,'count')
            assert abs(cnt-row['moved']/4-saving)<1e-7
            bus=sum(a['pool'][v]['delay']for v in ids)
            net=duration(a,ids)-d;net2=duration(new,ids)-adj
            data.append(dict(n=n,i=i,k=k,saved=saving,moved=row['moved'],co=row['co'],post=measured['post'],km=dkm,energy=de,
                timely=row['timely']-base['timely'],late=base['minutes']-row['minutes'],fee=df,peak=base['peak']-row['peak'],
                peak2=shift['peak']-after['peak'],max_min=max(0.,measured['peak_shift']),bus_min=bus,net=net,net2=net2,
                wait=net+2.4*dkm,wait2=net2+2.4*dkm,J=old*575,raw=refcost['raw']-res['raw'],old=old,count=cnt))
        if i%8==0 or i==31:print(n,i,len(data),round(time.monotonic()-start,2),flush=True)
    table(out/'plans.csv',data);table(out/'references.csv',ref);table(out/'departures.csv',clocks);write(out/'parameters.json',setup)
if __name__=='__main__':main(fresh())
