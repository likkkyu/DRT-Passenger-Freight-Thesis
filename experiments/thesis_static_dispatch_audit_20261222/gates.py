"""Order-level checks for the historical 50-request experiment with prior commitments."""
from archive import *
from model import Invalid
import math
EPS=.006

def timeline(e,r):
    at=0
    loads=both=dist=0.
    h=f=0.
    starts={}
    late=set()
    times={}
    direct=0.
    for a in (*r,0):
        km=e.distance[at][a]
        dt=km/25
        dist+=km
        loads+=f*km
        if h>0.5:
            both+=f*km
        if not a:
            break
        lo,hi=e.s['time_windows'][a-1]
        if not at:
            t=max(10.,lo-dt)
            depart=t
        arr=t+dt
        start=max(lo,arr)
        if a<=50:
            starts[a]=start
            if not e.s['node_type'][a-1]:
                direct+=e.s['demand_cargo'][a-1]*20*e.distance[a][a+50]
        else:
            k=a-50
            pickup=starts.pop(k)
            if e.s['node_type'][a-1]:
                times[k]=(pickup*60,(start-pickup-.05)*60,start*60)
            elif arr>hi+1e-4:
                late.add(k)
        t=start+.05
        h+=round(e.s['demand_passenger'][a-1]*15)
        f+=e.s['demand_cargo'][a-1]*20
        at=a
    check(not starts and abs(f)<1e-4 and h==0,'load')
    return times,late,dist,loads,both,direct,depart

class Case:
    def __init__(self,i,b,e):
        self.i,self.b,self.e=i,b,e
        self.goods=frozenset(b['goods'])
        self.original=b['original']
        self.k=len(self.original)
        self.pure=[timeline(e,r) for r in self.original]
        self.pax={k for t in self.pure for k in t[0]}
        check(len(self.pax)==b['ref']['accepted'] and self.original==b['ref']['original'],'pure')
        check(self.goods=={k for k in range(1,51) if e.s['node_type'][k-1]==0},'goods')
        self.K=len(b['ref']['extra'])
        self.H=b['ref']['cargo_shared']
        self.ref=b['ref']['shared']+b['ref']['extra']
        self.base=self.scoring(self.ref)
        self.must=self.base['ids']
        self.due=self.base['due']
        check(len(self.must)==self.H+b['ref']['cargo_extra'] and len(self.due)==self.H+b['ref']['extra_ontime'],'coverage')

    def profile(self,r,j):
        e=self.e
        check(e.route(r) and len(r)>=8,'original trip physical')
        times,late,km,load,co,direct,departure=timeline(e,r)
        check([a for a in r if (a-1)%50+1 in self.pax]==self.original[j],'trip identity/order')
        check(times.keys()==self.pure[j][0].keys() and not late,'pax membership or cargo late')
        gaps=[tuple(x-y for x,y in zip(v,self.pure[j][0][k])) for k,v in times.items()]
        check(min(d[0] for d in gaps)>=-EPS and max(max(d) for d in gaps)<=5+EPS,'service')
        return dict(km=km,load=load,co=co,direct=direct,
            early_depart=(self.pure[j][6]-departure)*60,delay=max(max(d) for d in gaps))

    def scoring(self,rs):
        e=self.e
        c=e.cost(rs)
        check(c is not None and self.k<=len(rs)<=9 and min(map(len,rs))>=8,'plan')
        metrics=[self.profile(r,j) for j,r in enumerate(rs[:self.k])]
        check(all(set((a-1)%50+1 for a in r)<=self.goods for r in rs[self.k:]),'non-cargo')
        on_orig=frozenset(k for r in rs[:self.k] for k in r if k in self.goods)
        ids=frozenset(k for r in rs for k in r if k in self.goods)
        late=set().union(*(timeline(e,r)[1] for r in rs[self.k:]))
        total=lambda key:sum(s[key] for s in metrics)
        return dict(ids=ids,due=ids-late,orig_ids=on_orig,shared=len(on_orig),added=len(rs)-self.k,
            total=len(ids),ontime=len(ids-late),km=c['distance'],J=c['objective'],energy=c['energy'],
            original_km=total('km'),util=100*total('load')/(20*total('km')),co=100*total('co')/(20*total('km')),
            work=total('direct'),max_delay=max(d['delay'] for d in metrics),early_depart=max(d['early_depart'] for d in metrics),
            direct_util=100*total('direct')/(20*total('km')),pure_km=sum(z[2] for z in self.pure))

    def verify(self,rs,record_exception=False):
        z=self.scoring(rs)
        check(self.must<=z['ids'] and self.due<=z['due'] and z['added']<=self.K and z['shared']>=self.H,'guarantee')
        z['strict']='ok'
        try:
            v=evaluate(self.e.s,self.e.actions(rs),Scenario(50,9),self.pax)
        except Invalid as exc:
            if not record_exception:
                raise
            z['strict']=str(exc)
            return z
        check(len(self.pax)==v['pax'] and v['cargo']==z['total'] and v['cargo_ontime']==z['ontime'] and
              abs(v['km']-z['km'])<1e-7 and abs(v['energy_kwh']-z['energy'])<1e-6,'independent physical')
        return z

def main(out):
    results={seed:read(L/f'result_{seed}.json') for seed in SEEDS}
    details=[]
    for i,b,e in load():
        s=Case(i,b,e)
        for seed in SEEDS:
            cases=results[seed][i]
            check(cases['deadline']['routes']==s.ref,'deadline')
            for m,r in cases.items():
                z=s.verify(r['routes'],record_exception=True)
                for k in z.keys()&r.keys():
                    check(abs(z[k]-r[k])<1e-5,'metric',i,k,r[k],z[k])
                details.append(dict(i=i,seed=seed,method=m,original=s.k,accepted=len(s.pax),
                    unplanned=50-len(s.goods)-len(s.pax),saved=s.K-z['added'],moved_off=len(s.base['orig_ids']-z['orig_ids']),
                    moved_on=len(z['orig_ids']-s.base['orig_ids']),ref=r['ref'],valid=r['valid'],
                    **{k:v for k,v in z.items() if type(v)!=frozenset}))
    check(len(details)==1344,'records')
    table(out/'delivered.csv',details)
    for m in sorted({r['method'] for r in details}):
        group=[r for r in details if r['method']==m]
        print(m,len(group),sum(r['saved'] for r in group),sum(r['ref'] for r in group),
              sum(r['moved_off']>0 for r in group),sum(r['early_depart']>.006 for r in group),
              sum(r['max_delay']>.006 for r in group))

if __name__=='__main__':
    main(folder(sys.argv[1]))
