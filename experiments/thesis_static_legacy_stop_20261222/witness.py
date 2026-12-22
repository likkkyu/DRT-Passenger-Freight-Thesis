"""Check a rescued schedule with the historical masks and measure the original policy distribution at action 4."""
from legacy import *
import legacy
def main(out,tag):
    folder,_=init(tag,out)
    data=legacy.ds(num_samples=3,graph_size=200,seed=1234)
    w=read(D/'insert/witness.json')
    r=read(D/'n200e7/raw_0.json')[0]
    check(identity(data[0])==r['sha'])
    m,kw,h=model(200,7)
    get=legacy.AM._get_log_p
    prefix=[]
    class Reached(Exception):pass
    def intercept(self,fixed,state,*a,**k):
        p,mask,d=get(self,fixed,state,*a,**k)
        prob=p[0,0].exp()
        prefix.append(dict(chosen=int(prob.argmax()),proba={str(i):float(u) for i,u in enumerate(prob) if u>0}))
        if len(prefix)==4:raise Reached
        return p,mask,d
    legacy.AM._get_log_p=intercept
    try:
        with torch.no_grad():m(batch_of(list(data)),return_pi=True,state_kwargs=kw)
    except Reached:pass
    finally:legacy.AM._get_log_p=get
    check([row['chosen'] for row in prefix[:3]]==w['actions'][:3],'different prefix')
    save(out/'prefix.json',prefix)
    k=w['actions'][3];p=prefix[3]['proba']
    print(tag,[(i,p.get(str(i))) for i in (k,17)],len(p),flush=True)
    kw.pop('benchmark_timing')
    state=legacy.Problem.make_state(batch_of([data[0]]),**kw)
    decisions=[]
    for j,action in enumerate(w['actions']):
        mask=state.get_mask()
        ok=not bool(mask[0,0,action])
        decisions.append(dict(t=j,k=action,allowed=int(ok),available=int((~mask).sum()),used=int(state.used_vehicles.item()),time=float(state.current_time.item())))
        if not ok:break
        state=state.update(torch.tensor([action]),current_mask=mask)
    table(out/'actions.csv',decisions)
    result=dict(steps=len(decisions),total=len(w['actions']),mask_allowed=all(a['allowed'] for a in decisions),
        finished=bool(state.get_finished().item()),used=int(state.used_vehicles.item()),rejected=int(state.rejected_.sum()),
        first_choice=prefix[3]['chosen'],other=k,rank=1+sum(y>p[str(k)] for y in p.values()) if str(k) in p else None,
        p_first=p[str(prefix[3]['chosen'])],p_insert=p.get(str(k),0))
    print(result);save(out/'result.json',result)
if __name__=='__main__':main(fresh(sys.argv[1]),sys.argv[2])
