"""Evaluation-only boundary sensitivity. Model computation stays in its original dtype."""
from recompute import *
import state_mcvrptw_v2 as st
from nets.attention_model import AttentionModel
from inspect_prefix import check_prefix
def install(tol):
    st.FEASIBILITY_TOLERANCE=tol
    make=MCVRPPDTW.make_state
    clock_fields=('time_windows','current_time','trip_start_time','passenger_pickup_time',
               'travel_time_matrix_static','pickup_to_delivery_time_static','delivery_to_delivery_time_static')
    def make64(*args,**kw):
        s=make(*args,**kw)
        return s._replace(**{k:getattr(s,k).double() for k in clock_fields})
    MCVRPPDTW.make_state=staticmethod(make64)
    ctx=AttentionModel._get_parallel_step_context
    def context(self,embed,*args,**kw):return ctx(self,embed,*args,**kw).to(embed.dtype)
    AttentionModel._get_parallel_step_context=context
def main(out,mode):
    torch.manual_seed(26120787);src.verify_files();samples=data()
    if mode=='narrow':
        install(1e-7)
        sys.path.insert(0,str(E/'reject_ablation_20261029'))
        from depot_noop import install as protect
        protect()
    elif mode=='single64':install(.0001)
    else:raise ValueError(mode)
    with (out/'actions.jsonl').open('x')as dest:
        for seed in [1234,4321,8765]:
            for role in ['init','best']:
                model,epoch,h=src.load_model(f'road_native_formal_n512_seed{seed}_v1',role)
                take=range(1,33) if mode=='narrow' else [16]
                starttime=src.time.monotonic()
                for i in take:
                    try:
                        r,=src.decode(model,samples,[i],STATE_KWARGS)
                        r['reject']=r['act'].count(101)
                        r['done']=sum(len(t)//2 for t in r['paths'])
                        r['unhandled']=50-r['done']-r['force']-r['reject']
                        assert r['unhandled']>=0
                        assert src.audit_routes(samples[i],r['paths'],physical,vehicles=9)['valid']
                    except RuntimeError as e:
                        if 'all-masked state' not in str(e):raise
                        r=dict(i=i,error=str(e))
                    r.update(role=role,seed=seed,stage=mode,epoch=epoch,sha=h)
                    print(json.dumps(r,separators=(',',':')),file=dest,flush=True)
                print(mode,seed,role,round(src.time.monotonic()-starttime,2),flush=True)
if __name__=='__main__':main(start(),sys.argv[2])
