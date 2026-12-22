"""Read decisions, identify forced rejections, and check surviving trips in the project's independent scalar evaluator."""
import json,csv,sys
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'thesis_stage1_20261221'))
from model import Scenario,evaluate,Invalid
def read(f):return json.loads(f.read_text())
def check(b,*msg):
    if not b:raise ValueError(msg)
def table(f,rows):
    with f.open('x',encoding='utf-8-sig',newline='') as stream:
        w=csv.DictWriter(stream,list(rows[0]));w.writeheader();w.writerows(rows)
def dataset(n):return read(D/'primary'/f'n{n}.json')
def verify(r,x,n):
    check(x['sha']==r['sha'],'sha')
    seq=r['pi'];h=r['hist']
    check(seq[:len(h)]==[a['action'] for a in h] and not any(seq[len(h):]) and r['end']==len(h)-1,'padding')
    picked=set();done=set();rej=set();routes=[];cur=[];prev=0;forced=depot_r=other=0
    pending=set(range(1,n+1))
    events=[]
    for j,q in enumerate(h):
        a=q['action']
        check(prev==q['prev'],'prev')
        if a==2*n+1:
            k=min(pending,key=lambda k:(x['time_windows'][k-1][1],k))
            check(q['rej']==[k-1] and q['reject']==1,'rej',j,k,q)
            pending.remove(k);rej.add(k)
            if prev:
                check(0<len(cur)<8 and not len(cur)%2 and picked==done and not q['pickups'] and not q['drop'],'inroute',q)
                forced+=1
            elif not q['pickups'] and not q['drop']:depot_r+=1
            else:other+=1
            continue
        check(not q['rej'],'rej')
        if not a:
            if cur:
                check(picked==done,'return')
                routes.append(cur);cur=[]
            elif q['pickups']+q['drop']+q['reject']>0:events.append(j)
        else:
            if a<=n:
                check(a in pending,'picked')
                picked.add(a);pending.remove(a)
            else:
                k=a-n;check(k in picked-done,'delivery');done.add(k)
            cur.append(a)
        prev=a
    check(not cur and not prev and not picked-done,'open')
    check(len(done)==r['completed_orders'] and len(rej)==r['rejected_orders'] and len(pending)==r['unfulfilled_orders'] and events==r['events'],'totals')
    check(len(routes)==h[-1]['used'],'trips')
    level='ok'
    try:evaluate(x,seq,Scenario(n,(n+5)//6))
    except Invalid as ex:level=str(ex)
    short=[q for q in routes if len(q)<8];kept=[q for q in routes if len(q)>=8]
    shortids={k for r0 in short for k in r0 if k<=n}
    pax={i+1 for i,tp in enumerate(x['node_type'][:n]) if tp}
    # Diagnostic accounting only: process all remaining orders at depot after the retained routes.
    replacement=[a for route in kept for a in route+[0]]+[2*n+1]*(n-len(done-shortids))
    replay='ok';km=late=ontime=None
    try:
        v=evaluate(x,replacement,Scenario(n,(n+5)//6))
        check(set(v['rejected_ids'])==rej|pending|shortids,'reject identity')
        km=v['km'];late=v['cargo_late_min'];ontime=v['cargo_ontime']
    except Invalid as ex:replay=str(ex)
    return dict(done=len(done),pax=len(done&pax),cargo=len(done-pax),trips=len(routes),rej=len(rej),missing=len(pending),missing_pax=len(pending&pax),
        inroute=forced,at_depot_no_pickup=depot_r,with_service_option=other,stays=len(events),dead=h[-1]['dead'],
        short=len(short),withdraw=len(shortids),withdraw_pax=len(shortids&pax),retained=len(done-shortids),retained_pax=len((done-shortids)&pax),
        strict=level,after=replay,km=km,late=late,ontime=ontime,score=r['J']),routes
def pairs(n,e,test=False):
    X=dataset(n)
    for start in range(0,18,3):
        base=D/('pilot' if (n,e,start)==(200,6,0) else f'n{n}e{e}')
        f=base/f'raw_{start}.json';g=base/f'guard_{start}.json'
        if test and (not f.exists() or (start==0 and not g.exists())):continue
        rr=read(f)
        if any(v['events'] for v in rr) and not g.exists() and test:continue
        check(len(rr)==3 and g.exists()==(start==0 or any(r['events'] for r in rr)),'guard',f)
        gg=read(g) if g.exists() else rr
        for j,(a,b) in enumerate(zip(rr,gg,strict=True)):
            i=start+j
            ar,ra=verify(a,X[i],n);br,rb=verify(b,X[i],n)
            if a['events']:
                step=a['events'][0]
                check(a['pi'][:step]==b['pi'][:step] and b['pi'][step]==a['hist'][step]['next_action'],'branch',n,e,i)
            else:check(ra==rb,'nontrigger changed',n,e,i)
            check(ra==rb[:len(ra)] and not b['events'],'old trips',n,e,i)
            yield dict(n=n,epoch=e,i=i,sha=X[i]['sha'],rerun=int(g.exists()),**{'raw_'+k:v for k,v in ar.items()},**{'guard_'+k:v for k,v in br.items()})
def summarize(rows):
    import collections
    for skip in (0,3):
        for n,e in [(100,9),(100,10),(200,6),(200,7)]:
            rs=[r for r in rows if r['n']==n and r['epoch']==e and r['i']>=skip]
            if not rs:continue
            for code in ('raw','guard'):
                def col(k):return [r[code+'_'+k] for r in rs]
                v=dict(n=n,epoch=e,skip=skip,cases=len(rs),mode=code,strict_ok=col('strict').count('ok'),after_ok=col('after').count('ok'),
                    missing_cases=sum(t>0 for t in col('missing')),repeat_cases=sum(t>0 for t in col('stays')),short_cases=sum(t>0 for t in col('short')),
                    **{k:sum(col(k)) for k in ('done','pax','cargo','trips','rej','missing','missing_pax','inroute','at_depot_no_pickup','with_service_option','stays','short','withdraw','withdraw_pax','retained','retained_pax')})
                print(*v.values(),dict(collections.Counter(col('after'))))
                yield v
def main(out=None):
    data=[r for n,e in ((200,6),(200,7),(100,10),(100,9)) for r in pairs(n,e,out is None) if r]
    totals=list(summarize(data))
    if out:
        check(len(data)==72)
        p=D/out;check(p.parent==D);p.mkdir()
        table(p/'cases.csv',data);table(p/'summary.csv',totals)
if __name__=='__main__':main(*sys.argv[1:])
