import csv,sys,json,inspect,math
from pathlib import Path
from suffix import Search
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P.parent/'thesis_stage1_20261221'))
import model
from model import Scenario,evaluate,Invalid
def table(out,name,rows):
    with (out/(name+'.csv')).open('x',encoding='utf-8-sig',newline='')as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def load(p):return json.loads(p.read_text())
def parse(z):
    n=z['n'];events=iter(z['events']);trips=[];r=[];rej=set();freeze=False
    for v in z['actions']:
        if v==2*n+1:
            j,u=next(events);assert u==(r[-1] if r else 0) and j not in rej
            rej.add(j);freeze=True
        elif v:
            assert not freeze
            r.append(v)
        elif r:trips.append(r);r=[]
    assert not r and next(events,None) is None
    return trips,rej
def finish(n,trips):
    return [v for t in trips for v in t+[0]]+[2*n+1]*(n-sum(len(t)//2 for t in trips))
# In-memory independent validator, varying exactly one constraint for the last pure cargo trip.
src=inspect.getsource(evaluate)
pat='require(count >= 4,'
assert src.count(pat)==1
env=vars(model).copy()
exec(src.replace(pat,"require(count >= 4 or (count>0 and not (pax & set(actions[last_start:idx])) and idx==last_end),").replace('for a in actions:',"""last_end=max(i for i,v in enumerate(actions) if v==0)
    last_start=1+max([-1]+[i for i,v in enumerate(actions[:last_end]) if v==0])
    for idx,a in enumerate(actions):"""),env)
relaxed=env['evaluate']
def check(s,trips,fn=evaluate,protect=()):
    n=len(s['loc'])//2
    try:z=fn(s,finish(n,trips),Scenario(n,(n+5)//6),protect)
    except Invalid as e:return str(e),None
    assert set(z['rejected_ids'])==set(range(1,n+1))-{j for r in trips for j in r if j<=n}
    return 'pass',z
def run(s,z,queries):
    n=z['n'];prior=z['prior'];trips,rej=parse(z);last=trips[-1]
    assert all(len(t)>=8 for t in trips[:-1]) and len(trips)<=(n+5)//6
    before={j for r in trips[:-1] for j in r if j<=n}
    pool=set(range(1,n+1))-before
    taken={v for v in last if v<=n}
    assert taken|rej<=pool and not taken&rej and len(pool-taken-rej)==int(prior['pending'])
    short=len(taken)<4;assert short==bool(int(prior['short']))
    if not short:return
    base=trips[:-1]
    status,root=check(s,base)
    assert status==prior['after']
    q=Search(s,pool);pax=taken&q.pax
    old=check(s,trips,relaxed)[0]
    assert not pax or old!='pass'
    tag={k:z[k] for k in ('n','e','i','draw')}
    row=dict(**tag,pool=len(pool),original=json.dumps(last),original_orders=len(taken),old_pax=len(pax),
             prior=status,relaxed=old,rejects=len(rej),first_reject_prev=z['events'][0][1] if rej else -1)
    assert all(v==last[-1] for _,v in z['events'])
    cache={}
    for goal,req in [('pax',pax),('any',set()),('all',taken)]:
        state='no';longest=-1;path=None;lookup=[];result=None;valid='none'
        for j in range(len(last),-1,-1):
            key=(j,tuple(sorted(req)))
            reuse=key in cache
            if not reuse:cache[key]=q.query(last[:j],req)
            verdict,r,count=cache[key];lookup.append(verdict)
            queries.append(dict(**tag,goal=goal,required=json.dumps(sorted(req)),k=j,status=verdict,nodes=count,reused=int(reuse),witness=json.dumps(r)))
            if verdict=='yes':
                longest=j;path=r
                assert r[:j]==last[:j] and req<=set(r)
                valid,result=check(s,base+[r],protect=req&q.pax)
                assert valid==status and check(s,[r],protect=req&q.pax)[0]=='pass'
                break
        if 'unknown' in lookup:state='unknown'
        elif path:
            state='still_feasible' if longest==len(last) else ('first' if longest==0 else 'later')
        pref=lambda f:goal+'_'+f
        new=set() if path is None else {v for v in path if v<=n}
        for k,v in dict(state=state,k=longest,bad_action=last[longest] if state in ('first','later') else None,
            valid=valid,orders=len(new),pax=len(new&q.pax),lost_pax=len(pax-new),lost_old=len(taken-new),
            ontime=result['cargo_ontime']-root['cargo_ontime'] if result else None,km=result['km']-root['km'] if result else None,
            duration=60*(result['returns'][-1]-result['departures'][-1])if result else None,
            route=json.dumps(path)).items():row[pref(k)]=v
    return row
def main(out,inp):
    out.mkdir();rows=[];queries=[]
    for n in (100,200):
        xs=load(inp/f'x{n}.json')
        for z in load(inp/f'a{n}.json'):
            r=run(xs[z['i']],z,queries)
            if r:rows.append(r)
            if len(rows)%20==0:print(len(rows),len(queries),flush=True)
    table(out,'cases',rows);table(out,'queries',queries)
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
