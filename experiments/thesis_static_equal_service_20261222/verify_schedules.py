"""Independent time/load accounting from raw coordinates and saved schedules.
Reads only the locked sample and original routes, no path generation calls."""
from common import *

def leg(x,a,b):
    loc=x['loc']
    p=loc[a-1] if a else x['depot']
    q=loc[b-1] if b else x['depot']
    return math.hypot(p[0]-q[0],p[1]-q[1])*10

def close(a,b):
    check(abs(a-b)<1e-5,a,b)

def earliest(x,r):
    t=max(600,x['time_windows'][r[0]-1][0]*60-leg(x,0,r[0])*2.4)
    arr=[t]
    a=0
    for b in r:
        t=max(t+leg(x,a,b)*2.4,x['time_windows'][b-1][0]*60)
        arr.append(t)
        t+=3
        a=b
    return arr+[t+leg(x,a,0)*2.4]

def connections(times):
    import heapq
    pairs=[]
    pool=[]
    for i in sorted(range(len(times)),key=lambda j:(times[j][0],j)):
        if pool and pool[0][0]<=times[i][0]:
            _,bus,prev=heapq.heappop(pool)
            pairs.append((prev,i))
        else:
            bus=len(pool)
        heapq.heappush(pool,(times[i][-1]+5,bus,i))
    return pairs

def validate(s,base,w,sources=(),groups=None):
    x=s.e.s
    tol=1e-7
    orig,extra=w['original'],w['cargo']
    original=base['original']
    full=orig+extra
    check(len(orig)==len(original)==len(w['times']) and len(full)<=9,'count')
    limits={int(k):v for k,v in base['limits'].items()}
    expected={k for r in original for k in r if k<=50}|set(limits)
    check(sorted(a for r in full for a in r)==sorted(expected|{k+50 for k in expected}),'ids')
    pure=[earliest(x,r) for r in original]
    more=[earliest(x,r) for r in extra]
    ptime=w['times']
    for a,b in connections(pure):
        check(ptime[a][-1]+5<=ptime[b][0]+tol,'connection')
    for r in extra:
        check(any([a for a in z if a in set(r)]==r for z in s.b['extra']+base['cargo']+list(sources)),'extra provenance')
    shared=set()
    load=co=work=0.
    origkm=extra_km=0.
    late=[]
    dist=[]
    changes=[]
    advance=0.
    duration=0.
    for j,(r,t) in enumerate(zip(full,ptime+more)):
        old=j<len(orig)
        check(len(r)>=8 and len(t)==len(r)+2 and 600-tol<=t[0] and t[-1]<=960+tol
              and t[-1]-t[0]<=180+tol,'hours')
        if old:
            check(r in (groups or s.b['groups'])[j],'group')
            check([a for a in r if x['node_type'][a-1]]==original[j],'original trip')
            if w['fixed']: close(t[0],pure[j][0])
            advance=max(advance,pure[j][0]-t[0])
        duration+=t[-1]-t[0]
        active={}
        h=f=0
        a=0
        for q,b in enumerate(r+[0],1):
            d=leg(x,a,b)
            if old:
                origkm+=d
                load+=f*d
                co+=f*d*(h>0)
            else:
                extra_km+=d
            check(t[q]>=t[q-1]+(3 if a else 0)+2.4*d-tol,'movement')
            if not b:break
            k=(b-1)%50+1
            p=bool(x['node_type'][b-1])
            left,right=x['time_windows'][b-1]
            check(t[q]>=60*left-tol,'early')
            if p or b<=50 or old:
                check(t[q]<=60*right+tol,'window')
            if b<=50:
                active[k]=t[q]
                if not p and old:
                    shared.add(k)
                    work+=round(20*x['demand_cargo'][k-1])*leg(x,k,k+50)
            else:
                start=active.pop(k)
                if p:
                    check(old,'passenger on extra')
                    ride=t[q]-start-3
                    check(ride<=min(70,2.4*leg(x,k,b)+30)+tol,'ride')
                    op=pure[j][1+original[j].index(k)]
                    od=pure[j][1+original[j].index(b)]
                    check(start>=op-tol,'early pick')
                    changes.extend([start-op,t[q]-od,ride-(od-op-3)])
                else:
                    delay=max(t[q]-60*right,0.)
                    check(delay<=limits[k]+tol,'cargo')
                    late.append(delay)
            h+=round(x['demand_passenger'][b-1]*15)
            f+=round(x['demand_cargo'][b-1]*20)
            check(0<=h<=15 and 0<=f<=20 and len(active)<=6,'load')
            a=b
        check(not active and not h and not f,'unclosed')
    check(len(late)==len(limits) and max(changes)<=w['limit']+tol,'service')
    calc=dict(advance=advance,delay=max(0.,max(changes)),served=len(limits),extra=len(more),shared=len(shared),
        work=work,ontime=sum(d<=1e-8 for d in late),late_min=sum(late),
        orig_km=origkm,extra_km=extra_km,km=origkm+extra_km,util=5*load/origkm,co=5*co/origkm,
        peak=max((sum(q[0]<=t[0]<q[-1]+5 for q in more) for t in more),default=0))
    for key,v in calc.items():close(v,w[key])
    return dict(i=s.i,mode=w['mode'],fixed=w['fixed'],limit=w['limit'],vehicle_min=duration,
        total_h=sum(t[-1]-t[0] for t in ptime)/60,
        original_km=origkm,extra_km=extra_km,loadkm=load,co_km=co,direct_work=work,
        direct_util=5*work/origkm,advanced=sum(t[0]<p[0]-tol for t,p in zip(ptime,pure)),
        earlier_min=sum(max(0.,p[0]-t[0]) for t,p in zip(ptime,pure)),
        shifted=sum(d>tol for d in changes[0::3]))

def main(folder):
    baseline=read(P/'lock_b/baseline.json')
    path=P/folder/'paths.jsonl'
    extra_info=P/folder/'source.json'
    info=read(extra_info) if extra_info.exists() else dict(mode='archived')
    mode=info['mode']
    check(mode in ('archived','expanded','delivered'),'mode')
    models=[read(L/f'result_{seed}.json') for seed in SEEDS]
    diag=read(OLD/'sensitivity_a/plans.json')
    cases={}
    for r in map(json.loads,path.read_text().splitlines()):
        key=(r['i'],r['mode'],r['fixed'],r['limit'])
        check(key not in cases,'duplicate')
        cases[key]=r
    stats=[]
    for s in sealed():
        i=s.i
        tighter=None
        ref=cases[i,'separate',1,0]
        if info.get('guard')=='late+km':
            check(sha(P/'more_b/paths.jsonl')==info['source'],'reference')
            late={}
            for z in ref['cargo']:
                t=earliest(s.e.s,z)
                for h,a in enumerate(z,1):
                    if a>50:
                        late[str(a-50)]=max(0.,t[h]-s.e.s['time_windows'][a-1][1]*60)
            check(late.keys()==baseline[i]['limits'].keys(),'guard identity')
            tighter=dict(baseline[i],limits=late)
        sources=[]
        if mode!='archived':
            for file in models:
                for v in file[i].values():sources.extend(v['routes'][s.k:])
        if mode=='expanded':
            for v in diag:
                if v['i']==i and v['strict']=='ok':sources.extend(v['routes'][s.k:])
        for m,f,l in [('raw',1,0),('separate',1,0)]+[('shared',f,l) for f in (1,0) for l in (0,3,5,10)]:
            v=cases[i,m,f,l]
            if m=='shared' and tighter:
                check(v['km']<=ref['km']+1.e-7,'km guard')
                stats.append(validate(s,tighter,v,sources))
            else:
                stats.append(validate(s,baseline[i],v,sources))
            check(v['extra']<=cases[i,'raw',1,0]['extra'],'raw')
            if m=='shared':
                check(v['extra']<=cases[i,'separate',1,0]['extra'],'separate')
                for fixed in range(f,2):
                    for limit in (0,3,5,10):
                        if limit>l:continue
                        a=cases[i,'shared',fixed,limit]
                        check((v['extra'],-v['shared'],-v['work'],round(v['km'],6))<=
                              (a['extra'],-a['shared'],-a['work'],round(a['km'],6)),'nonmonotonic')
    check(len(cases)==len(stats)==640,'size')
    table(P/folder/'independent.csv',stats)
    print('verified',len(stats),sha(path))

if __name__=='__main__':
    main(sys.argv[1])
