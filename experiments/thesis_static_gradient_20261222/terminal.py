"""Account for short, unservable trips separately. Do not change any saved trajectory."""
from action_check import *
import math
from model import legacy as reconciled
from directions import historical,moments
def reconcile(n,x,v,event,p):
    spec=Scenario(n,(n+5)//6)
    r=[];trips=[];before=set();drop=set();reason='pass'
    try:evaluate(x,v['actions'],spec)
    except Invalid as err:reason=str(err)
    for a in v['actions']:
        if a==2*n+1:continue
        if not a:
            if r:trips.append(r);r=[]
        else:r.append(a)
    check(not r)
    keep=[];short=0
    xy=[x['depot']]+x['loc'];windows=x['time_windows'];longest=None;max_over=0.;penalty=0.;culprit=0;max_trip=0.
    def leg(u,v):return math.dist(xy[u],xy[v])*10*2.4
    for r in trips:
        t=start=max(600.,windows[r[0]-1][0]*60-leg(0,r[0]))
        u=0;boards={}
        for a in r:
            t=max(t+leg(u,a),windows[a-1][0]*60)
            if x['node_type'][a-1]:
                if a<=n:boards[a]=t+3
                else:
                    k=a-n;ride=t-boards.pop(k);direct=leg(k,a)
                    if ride-min(70,direct+30)>max_over:
                        culprit=k;max_over=ride-min(70,direct+30);longest=(ride,direct)
            u=a;t+=3
        back=t+leg(u,0)
        assert not boards
        max_trip=max(max_trip,back-start)
        penalty+=max(0.,back-start-180)*200/60
        accepted={j for j in r if j<=n}
        check(accepted=={j-n for j in r if j>n} and len(r)==2*len(accepted)and not accepted&before)
        before|=accepted
        if len(accepted)<4:drop|=accepted;short+=1
        else:keep.extend(r+[0])
    rej=set(event);pending=set(range(1,n+1))-before-rej
    check(not before&rej and len(before)==v['completed_orders'] and len(rej)==v['rejected_orders'] and len(pending)==v['unfulfilled_orders'])
    pax={i+1 for i,c in enumerate(x['node_type'][:n])if c}
    score=None;after='pass';timely=None
    try:
        z=evaluate(x,keep+[2*n+1]*(n-len(before)+len(drop)),spec)
        check(set(z['rejected_ids'])==rej|pending|drop,'identity')
        score=reconciled(z,p);timely=z['cargo_ontime']
    except Invalid as err:after=str(err)
    return dict(strict=reason,passenger=culprit,ride=longest[0] if longest else None,direct=longest[1] if longest else None,
        over_sec=max_over*60,trip_minutes=max_trip,observed_penalty=v['trip_overtime_penalty'],physical_penalty=penalty,old=v['J'],served=len(before),short=short,withdraw=len(drop),withdraw_pax=len(drop&pax),
        pending=len(pending),pending_pax=len(pending&pax),after=after,kept=len(before-drop),kept_pax=len((before-drop)&pax),timely=timely,accounted=score)
def main(out):
    ar,_=legacy.init(VERSION,out)
    results=[];pref=[];effect=[]
    for n in (100,200):
        home=HERE/f'check{n}';acts=HERE/f'act{n}';events={};status={}
        for f in ['events','cases']:
            with (acts/(f+'.csv')).open(encoding='utf-8-sig') as fp:
                for u in csv.DictReader(fp):
                    k=int(u['e']),int(u['i']),int(u['draw'])
                    if f=='events':events.setdefault(k,[]).append(int(u['order']))
                    else:status[k]=u['strict']
        xs=legacy.ds(num_samples=19,graph_size=n,seed=SEED)
        for e in ([10,9]if n==100 else [6,7]):
            p=read(home/f'info{e}.json')['profile']
            for b in range(6):
                obj=read(home/f'e{e}_{b}.json')
                pair=[]
                for draw,t in enumerate(obj['rolls']):
                    rows=[]
                    for h,v in enumerate(t['records']):
                        i=3*b+h;assert fingerprint(xs[i])==v['id']
                        x={k:q.tolist()for k,q in xs[i].items()if torch.is_tensor(q)}
                        row=reconcile(n,x,v,events.get((e,i,draw),[]),p)
                        assert status[e,i,draw]==row['strict']
                        results.append(dict(n=n,e=e,b=b,i=i,draw=draw,**row))
                        rows.append(row)
                    pair.append(rows)
                    if all(v['after']=='pass' for v in rows):
                        original=historical(np.array([v['old']for v in rows]))
                        corrected=historical(np.array([v['accounted']for v in rows]))
                        s=slice(3*draw,3*draw+3)
                        effect.append(dict(n=n,e=e,b=b,draw=draw,**moments(np.array(obj['gram'])[s,s],original,corrected)))
                for h,(u,v)in enumerate(zip(*pair)):
                    if u['after']!=v['after']or u['after']!='pass':continue
                    a=u['old']-v['old'];c=u['accounted']-v['accounted']
                    pref.append(dict(n=n,e=e,i=3*b+h,old_diff=a,new_diff=c,opposite=int(a*c<0),
                        served_diff=u['served']-v['served'],kept_diff=u['kept']-v['kept'],pax_diff=u['kept_pax']-v['kept_pax'],
                        old_favours_less=int(a*(u['kept']-v['kept'])>0)))
    table(out/'cases.csv',results);table(out/'choices.csv',pref);table(out/'direction.csv',effect)
    print(len(results),len(pref),len(effect))
if __name__=='__main__':main(new())
