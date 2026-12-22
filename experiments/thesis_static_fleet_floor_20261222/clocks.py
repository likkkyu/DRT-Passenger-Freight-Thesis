"""Hold route orders and assigned vehicle sequences fixed. Solve earliest-service timing at 0 and 0.006 min."""
from paired import *
import functools
@functools.lru_cache(None)
def compile_route(i,q,tol):
    x=X[i];xy=[x['depot']]+x['loc'];t={(k+1):tuple((w-10)*60 for w in u) for k,u in enumerate(x['time_windows'])}
    lo=0.;hi=360.;c=0.;fl=-math.inf;prev=0;tm={};rides=[]
    for u in q:
        c+=24*math.dist(xy[prev],xy[u])
        fl=max(t[u][0],fl+24*math.dist(xy[prev],xy[u]))
        tm[u]=(c,fl)
        if u<=50:
            hi=min(hi,t[u][1]+tol-c)
            if fl>t[u][1]+tol+1e-8:return None
        elif x['node_type'][u-1]:
            p=u-50;pc,pf=tm[p]
            gap=3+min(70.,30+24*math.dist(xy[p],xy[u]))+tol
            if c-pc>gap+1e-8:return None
            if fl-pf>gap+1e-8:lo=max(lo,fl-pc-gap)
        c+=3;fl+=3;prev=u
    c+=24*math.dist(xy[prev],xy[0]);fl+=24*math.dist(xy[prev],xy[0])
    lo=max(lo,fl-180-tol);hi=min(hi,360+tol-c)
    if c>180+tol+1e-8 or fl>360+tol+1e-8 or lo>hi+1e-8:return None
    return (lo,hi,c,fl,tm)
def journey(spec,ready=0.):
    if spec is None:return
    lo,hi,c,fl,tm=spec
    dep=max(lo,ready)
    if dep>hi+1e-8:return
    return (dep,[max(dep+a,b) for a,b in tm.values()],max(dep+c,fl))
def assign(i,routes,chains,tol):
    out=[]
    for chain in chains:
        ready=0.;seq=[]
        for rid in chain:
            cert=journey(compile_route(i,tuple(routes[rid]),tol),ready)
            if cert is None:return
            seq.append([rid,cert]);ready=cert[2]+5
        out.append(seq)
    return dict(routes=routes,chains=out)
def audit_clock(i,f,m,v):
    routes=v['routes'];chains=[[j for j,_ in seq] for seq in v['chains']]
    old=assign(i,routes,chains,.006);new=assign(i,routes,chains,0.)
    check(old is not None)
    orig=extract(i,v,f,m)
    def stamp(a):
        return {j:[dep,*times,back] for seq in a['chains'] for j,(dep,times,back) in seq}
    a=stamp(v);b=stamp(old)
    check(max(abs(t-u) for j in a for t,u in zip(a[j],b[j]))<EPS,'old reproduction')
    row=dict(done=len(orig['served']),trips=len(routes),late=orig['late'],long_trips=sum(w[-1]-w[0]>180+EPS for w in a.values()),
             ride=int(orig['err'].get('ride',0)>EPS),strict=int(new is not None))
    if new is None:return row,None
    y=extract(i,new,f,m,0.)
    z=stamp(new)
    check(orig['served']==y['served'],'ids')
    delays=[(t-u)*60 for j in a for t,u in zip(z[j],a[j])]
    check(min(delays)>-EPS)
    pdelta=[max(abs(y['p'][k][j]-p[j]) for j in [0,1])*60 for k,p in orig['p'].items()]
    row.update(max_sec=max(delays),dep_changes=sum(z[j][0]-a[j][0]>EPS for j in a),any_stop_change=int(any(max(v-u for v,u in zip(z[j][1:-1],a[j][1:-1]))>EPS for j in a)),
        changed_pax=sum(k>60*EPS for k in pdelta),max_pax_sec=max(pdelta,default=0.),timely_lost=len(orig['timely']-y['timely']),delay_added=y['late']-orig['late'])
    return row,new
def main(out):
    allrows=[];cert=[]
    for k in ('pool_only','plan'):
        for (i,f,m),r in sorted(R.items()):
            v,plan=audit_clock(i,f,m,r[k])
            meta=dict(kind=k,i=i,cap=f,m=m)
            allrows.append({**meta,**v})
            if plan:cert.append(dict(**meta,chains=plan['chains']))
    keys=list(dict.fromkeys(k for r in allrows for k in r))
    table(out/'audit.csv',[{k:r.get(k) for k in keys} for r in allrows])
    with (out/'times.jsonl').open('x') as f:
        for r in cert:print(json.dumps(r,separators=(',',':')),file=f)
    for k in ('pool_only','plan'):
        g=[r for r in allrows if r['kind']==k];ok=[r for r in g if r['strict']]
        print(k,'count/trips/long/ride/ok',len(g),sum(r['trips'] for r in g),sum(r['long_trips'] for r in g),sum(r['ride'] for r in g),len(ok),
            'strict changes',sum(r['dep_changes'] for r in ok),sum(r['any_stop_change'] for r in ok),sum(r['changed_pax']>0 for r in ok),sum(r['changed_pax'] for r in ok),max(r['max_pax_sec'] for r in ok),sum(r['timely_lost'] for r in ok),sum(r['delay_added'] for r in ok))
if __name__=='__main__':main(fresh(sys.argv[1]))
