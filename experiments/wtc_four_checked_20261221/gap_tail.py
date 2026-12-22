"""Diagnostic on fixed N25 prefixes. Never use these solutions as official DRL."""
import math
from collections import Counter
from gap_check import DEST, OUT, table
from protocol import ROOT, config, dataset, read, record_path, write, replay, sha, sys
sys.path.insert(0,str(ROOT/'experiments/hard4_lns_20261106'))
from route_engine import RouteEngine, split_actions


def spare_trip(sample, remaining, rows, p):
    """Exact existence test for one new trip serving at least 4 of at most 6 remaining requests."""
    assert 4<=len(remaining)<=6 and len(rows)<5
    xy=[sample['depot']]+sample['loc']
    windows=sample['time_windows']
    passenger=sample['node_type']
    h=[round(v*15) for v in sample['demand_passenger']]
    f=[round(v*20) for v in sample['demand_cargo']]
    def travel(a,b):
        return math.dist(xy[a],xy[b])*10/25
    def walk(route,waiting,onboard,t,start,ph,pf,done):
        prev=route[-1] if route else 0
        if done>=4 and not onboard:
            seq=[v for r in rows+[route] for v in (*r,0)]+[51]*(len(remaining)-done)
            try:
                replay(sample,seq,25,p)
            except AssertionError:
                pass
            else:
                return seq
        for v in [j+25 for j in onboard]+list(waiting):
            ride=travel(prev,v)
            dep=start if prev else max(10,windows[v-1][0]-ride)
            arr=(t if prev else dep)+ride
            service=max(arr,windows[v-1][0])
            finish=service+.05
            # Optimistic lower bound on return, since distances are Euclidean.
            if finish+travel(v,0)>min(16.,dep+3)+1e-10:
                continue
            a,b=ph+h[v-1],pf+f[v-1]
            if a>15 or b>20:
                continue
            active=onboard.copy()
            if v<=25:
                if service>windows[v-1][1]+1e-10 or len(active)>=6:
                    continue
                active[v]=finish
            else:
                pickup=active.pop(v-25)
                if passenger[v-1] and service-pickup>min(70/60,travel(v-25,v)+.5)+1e-10:
                    continue
            proof=walk(route+(v,),tuple(k for k in waiting if k!=v),active,
                       finish,dep,a,b,done+int(v>25))
            if proof:
                return proof
        return None
    return walk((),tuple(remaining),{},10,10,0,0,0)


def insert_one(engine, routes, order, p):
    winner=None
    for k,route in enumerate(routes):
        for i in range(len(route)+1):
            for j in range(i,len(route)+1):
                trial=route[:i]+(order,)+route[i:j]+(order+25,)+route[j:]
                if not engine.route(trial):
                    continue
                full=routes[:k]+[trial]+routes[k+1:]
                seq=engine.actions(full)
                try:
                    a=replay(engine.s,seq,25,p)
                except AssertionError:
                    continue
                if winner is None or a['objective']<winner[0]:
                    winner=(a['objective'],full)
    return winner


def main():
    cfg=config(25)
    p,c=cfg['profile'],cfg['config']
    data=[]
    details=[]
    counts=Counter()
    for row in dataset(25)[:-1]:
        i=row['i']
        s=row['sample']
        rec=read(record_path(DEST,25,i,'DRL',0))
        tr=read(OUT/'traces'/f'{i:03d}.json')
        assert tr['plan']==rec['audit']['plan_sha'] and tr['run_id']==sha(DEST/'manifest.json')
        seq=rec['actions']
        routes=split_actions(seq,25)
        reject=[e for e in tr['events'] if e['action']==51]
        returns=[e for e in tr['events'] if e['action']==0]
        unserved=sorted(set(range(1,26))-set(seq),key=lambda j:(s['time_windows'][j-1][1],j))
        n=len(unserved)
        assert len(reject)==n==rec['audit']['unserved'] and len(returns)==len(routes)
        assert not n or seq[-n:]==[51]*n
        reason=('full' if not n else 'max_trips_and_lt4' if len(routes)==5 and n<4
                else 'max_trips' if len(routes)==5 else 'lt4' if n<4 else 'no_certified_trip')
        first=reject[0] if n else None
        extra=None
        if reason=='no_certified_trip':
            extra=spare_trip(s,unserved,routes,p)
        engine=RouteEngine(s,c,p)
        updated=routes[:]
        for order in unserved:
            choice=insert_one(engine,updated,order,p)
            if choice:
                updated=choice[1]
        new=engine.actions(updated)
        post=replay(s,new,25,p)
        assert post['trips']==len(routes) and post['objective']<=rec['audit']['objective']+1e-7
        recovered=post['total']-rec['audit']['total']
        for old,after in zip(routes,updated):
            assert tuple(a for a in after if (a-1)%25+1 not in unserved)==old
        details.append(dict(i=i,missed=unserved,trip_sizes=[len(t)//2 for t in routes],
                            spare_trip_witness=extra,after_actions=new))
        data.append(dict(i=i,reason=reason,trips=len(routes),missed=n,missed_pax=sum(s['node_type'][j-1] for j in unserved),
                         rejects_with_certified=sum(bool(e['certified']) for e in reject),
                         returns_with_certified=sum(bool(e['certified']) for e in returns),
                         first_reject_base=first['base'] if first else '',
                         first_reject_certified=len(first['certified']) if first else '',
                         extra_trip_found=int(bool(extra)),recovered=recovered,post_total=post['total'],
                         post_objective=post['objective'],post_km=post['km'],post_ontime=post['ontime'],
                         search_calls=tr['stats']['search_nodes'],failed_proposals=tr['stats']['uncertified']))
        counts.update({reason:1,reason+'_missed':n,reason+'_recovered':recovered})
    table('tails_25.csv',data)
    write(OUT/'tail_witness_25.json',details)
    summary=dict(counts=counts,total={k:sum(x[k] for x in data) for k in
             ['trips','missed','missed_pax','rejects_with_certified','returns_with_certified',
              'extra_trip_found','recovered','post_total','post_ontime']},
             any_repaired=sum(x['recovered']>0 for x in data),max_search=max(x['search_calls'] for x in data),
             all_repaired=sum(x['post_total']==25 for x in data))
    write(OUT/'tail_summary_25.json',summary)
    print(summary)


if __name__=='__main__':
    main()
