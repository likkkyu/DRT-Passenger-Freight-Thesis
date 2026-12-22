"""Counterfactual frozen re-decode with identical seeds. Capture the final, effective action set."""
from lineage import *
sys.path.insert(0,str(HERE.parent/'thesis_stage1_20261221'))
from model import evaluate,Scenario,Invalid
def classify(m,kw,items,original,roll,rate):
    n=items[0]['n_orders']
    m.load_state_dict(original,strict=True);m.train();m.set_decode_type('sampling')
    torch.manual_seed(roll['seed'])
    logs=[[] for _ in items];g=legacy.AM._get_log_p;u=legacy.State.update
    status={}
    def act(self,fixed,state,*args,**kwargs):
        p,mask,debug=g(self,fixed,state,*args,**kwargs)
        status['p']=p[:,0]
        return p,mask,debug
    def update(self,selected,current_mask=None):
        z=u(self,selected,current_mask=current_mask)
        for i,a in enumerate(selected.tolist()):
            if a!=2*n+1:continue
            target=(z.rejected_[i].flatten()>self.rejected_[i].flatten()).nonzero().flatten().tolist()
            check(len(target)==1)
            lp=status['p'][i];legal=~current_mask[i,0].bool()
            check(bool(legal[-1]) and torch.equal(legal,torch.isfinite(lp)))
            q=int(legal[1:-1].sum());dep=int(legal[0]);prev=int(self.prev_a[i,0])
            if not (q or dep):check(float(lp[-1])==0)
            logs[i].append(dict(order=target[0]+1,prev=prev,stations=q,can_return=dep,logp=float(lp[-1])))
        return z
    check(legacy.config.ALPHA_REJECT==575)
    legacy.AM._get_log_p=act;legacy.State.update=update
    try:
        legacy.config.ALPHA_REJECT=rate
        with torch.no_grad():c,l,pi=m(batch_of(items),return_pi=True,state_kwargs=kw)
    finally:
        legacy.AM._get_log_p=g;legacy.State.update=u;legacy.config.ALPHA_REJECT=575.
    for j,(v,x)in enumerate(zip(roll['records'],items)):
        check(fingerprint(x)==v['id'] and v['actions']==pi[j].tolist(),'actions',j)
        check(float(l[j])==v['ll'],'log probability')
        check(len(logs[j])==v['rejected_orders'])
        check(abs(float(c[j])-v['J']-(rate-575)*len(logs[j]))<.04,'cost')
    return c.tolist(),logs
def main(out,n):
    ar,_=legacy.init(VERSION,out);raw=HERE/f'check{n}';records=[];events=[]
    data=legacy.ds(num_samples=19,graph_size=n,seed=SEED)
    start=time.monotonic()
    for e in ([int(sys.argv[3])] if len(sys.argv)>3 else ([10,9] if n==100 else [6,7])):
        a,h=checkpoint(n,e);m,kw,_=legacy.model(n,e)
        info=read(raw/f'info{e}.json');check(info['h']==h)
        for b in range(6):
            src=read(raw/f'e{e}_{b}.json')
            items=[data[i]for i in range(3*b,3*b+3)]
            for j,roll in enumerate(src['rolls']):
                rate=(500,620)[j]
                costs,logs=classify(m,kw,items,a['model_state_dict'],roll,rate)
                for pos,(x,v,log)in enumerate(zip(items,roll['records'],logs)):
                    ctx=dict(n=n,e=e,b=b,draw=j,i=3*b+pos)
                    loc={k:u.tolist()for k,u in x.items()if torch.is_tensor(u)}
                    reason='pass'
                    try:ev=evaluate(loc,v['actions'],Scenario(n,(n+5)//6))
                    except Invalid as err:reason=str(err)
                    else:check(ev['pax']+ev['cargo']==v['completed_orders'])
                    forced_depot=forced_way=alt=dep_alt=passengers=0
                    for q in log:
                        is_p=int(loc['node_type'][q['order']-1]);passengers+=is_p
                        if q['stations']:alt+=1
                        elif q['can_return']:dep_alt+=1
                        elif q['prev']:forced_way+=1
                        else:forced_depot+=1
                        events.append(dict(**ctx,**q,passenger=is_p))
                    records.append(dict(**ctx,rate=rate,J=v['J'],changed=costs[pos],strict=reason,done=v['completed_orders'],
                        pending=v['unfulfilled_orders'],rejected=len(log),passengers=passengers,forced_depot=forced_depot,
                        forced_way=forced_way,station_option=alt,depot_option=dep_alt))
            print(n,e,b,len(events),round(time.monotonic()-start,1),flush=True)
    table(out/'cases.csv',records);table(out/'events.csv',events)
if __name__=='__main__':main(new(),int(sys.argv[2]))
