"""Probe real current and historical code in isolated modules, using real archived n100 inputs."""
from probe import *
from contextlib import redirect_stdout
import io
def main(out):
    import torch
    torch.set_num_threads(1)
    p=verify_inputs()[100]
    mods=sources()
    n,i,x,g=next(t for t in cases('dev') if t[0]==100 and t[1]==0)
    seq=g['e10',0]['actions']
    tr=list(trips(n,seq))
    a=[201]*n
    path=tr[0]
    one=path+[0]+[201]*(100-len(path)//2)
    short=[path[0],path[0]+n,0]+[201]*99
    probes={'original':seq,'prefix':[0]+seq,'padding':seq+[0]*11,'empty':a,'valid_one_trip':one,
            'underfilled':short,'no_final_return':path+[201]*(100-len(path)//2)}
    results=[]
    for name,m in zip(['July','root'],mods):
        c=m.Config
        for setting,folder,manual in [('missing',out/'absent',False),('frozen',ROOT/'outputs/normalization_profiles',False),('explicit',out/'absent',True)]:
            c.NORMALIZATION_PROFILES={}
            c.NORMALIZATION_OUTPUT_DIR=str(folder)
            check(not (out/'absent').exists(),'missing comparator')
            if manual:c.set_normalization_profile(n,p)
            with redirect_stdout(io.StringIO()) as messages:
                sel=c.get_normalization_profile(n)
            if setting=='missing':
                check(sel==c._default_normalization_profile(n),'missing')
                check('not found' in messages.getvalue(),'warning')
            else:check(p==sel,'expected frozen')
            # Independently test implicit lookup as well as explicit checkpoint restoration.
            for label,actions in probes.items():
                c.NORMALIZATION_PROFILES={}
                if manual:c.set_normalization_profile(n,p)
                batch={k:torch.tensor([v],dtype=torch.float32) for k,v in x.items()}
                with torch.inference_mode(),redirect_stdout(io.StringIO()):
                    cost,d=m.MCVRPPDTW.get_costs(batch,torch.tensor([actions]),return_details=True)
                info={k:d[k].item() for k in ['completed_orders','active_rejected_orders','unfulfilled_orders','used_vehicles',
                   'total_distance','energy_cost_raw','trip_overtime_penalty','cargo_delay_minutes']}
                results.append(dict(version=name,setting=setting,case=label,J=cost.item(),**info))
    table(out/'edges.csv',results)
if __name__=='__main__':main(outdir(sys.argv[1]))
