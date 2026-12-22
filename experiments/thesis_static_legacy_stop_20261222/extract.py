"""Extract small summaries for strict independent route check. Prove or disprove the forced 197-rejection sequence in an independent state replay."""
from legacy import *
import legacy
def run(out,tag):
    ref,rule_hash=init(tag,out)
    for n in (200,100):
        data=legacy.ds(num_samples=18,graph_size=n,seed=1234)
        samples=[dict(sha=identity(x),**{k:x[k].tolist() for k in ('depot','node_type','loc','time_windows','demand_passenger','demand_cargo')}) for x in data]
        save(out/f'n{n}.json',samples)
        if n==100:continue
        obs=read(D/'n200e7/raw_0.json')[0]
        check(samples[0]['sha']==obs['sha'],'input')
        source=read(D/'n200e7/inputs.json')
        b=batch_of([data[0]])
        opts=dict(source['kw']);check(opts.pop('benchmark_timing')==False);state=legacy.Problem.make_state(b,**opts)
        audit=[]
        for step,h in enumerate(obs['hist']):
            mask=state.get_mask()
            available=torch.nonzero(~mask[0,0].bool()).flatten().tolist()
            a=h['action']
            if step==6:
                record=dict(prev=int(state.prev_a.item()),served=int(state.served_orders_since_dispatch.item()),
                    used=int(state.used_vehicles.item()),current=float(state.current_time.item()),start=float(state.trip_start_time.item()))
                alt=state._replace(min_orders_per_dispatch=1)
                record['available_if_min1']=torch.nonzero(~alt.get_mask()[0,0].bool()).flatten().tolist()
            audit.append(dict(step=step,available=available,selected=a,previous=int(state.prev_a.item()),current=float(state.current_time.item()),rejected=int(state.rejected_.sum().item())))
            if a not in available:break
            state=state.update(torch.tensor([a]),current_mask=mask)
        record.update(steps=len(audit),sole_reject=sum(v['available']==[401] for v in audit),
            all_legal=all(v['selected'] in v['available'] for v in audit),finished=bool(state.get_finished().item()))
        save(out/'masks.json',audit);save(out/'state.json',record);print(record,flush=True)
if __name__=='__main__':run(fresh(sys.argv[1]),sys.argv[2])
