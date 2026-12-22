import sys,json,gzip,math
from pathlib import Path
from collections import Counter,defaultdict
sys.path.insert(0,str(Path("experiments/wtc_four_20261221").resolve()))
from protocol import *
import worker
import decoder as drl
from scip_selective import scalar_cost
torch=drl.torch
verify_inputs()
pre=ROOT/'outputs/wtc_four_20261221/preflight_mac'
warm=json.load(gzip.open(pre/'initial.json.gz'))
original=[json.loads(l) for l in (SUPP/'timed/series1/raw.jsonl').read_text().splitlines() if '"arm":"GA"' in l or '"arm":"SA"' in l]
for n in SIZES:
    cfg=config(n);p=cfg['profile'];c=cfg['config']
    drl.ac.Config.set_normalization_profile(n,p)
    rows=dataset(n)[:-1]
    x=[json.loads(l) for l in (TIMING/f'times{n}.jsonl').read_text().splitlines()]
    tasks = [(a['arm'],a['i'],a['actions']) for a in x if a['arm']=='DRL']
    tasks += [(a['arm'],a['i'],a['entries'][-1][1]) for a in original if a['n']==n]
    tasks += [('initial',a['i'],a['actions']) for a in warm['cases'][str(n)]]
    tasks += [(r['method'],r['i'],r['actions']) for r in map(read,(pre/'raw'/str(n)).glob('*.json'))]
    print(n,Counter(tag for tag,i,seq in tasks))
    counts=Counter(); maxerrs=defaultdict(float); examples=[]
    for start in range(0,len(tasks),48):
        part = tasks[start:start+48]
        pi=torch.nn.utils.rnn.pad_sequence([torch.tensor(seq) for tag,i,seq in part],batch_first=True,padding_value=0)
        batch=drl.default_collate([worker.tensors(rows[i]['sample']) for tag,i,seq in part])
        with torch.no_grad(): js,d=drl.MCVRPPDTW.get_costs(batch,pi,return_details=True)
        for j,(tag,i,seq) in enumerate(part):
            data=rows[i]['sample']
            au=replay(data,seq,n,p)
            for key,field in [('passenger_delivery_total','passenger'),('cargo_delivery_total','cargo'),('cargo_delivery_on_time','ontime_cargo'),('passenger_delivery_on_time','ontime_pax'),('used_vehicles','trips'),('completed_orders','total'),('rejected_orders','unserved'),('objective_total','objective'),('energy_cost_raw','energy'),('cargo_delay_minutes','cargo_late_min')]:
                if key not in d:
                    print(list(d.keys()));raise KeyError(key)
                diff=abs(float(d[key][j])-au[field])
                maxerrs[field]=max(maxerrs[field],diff)
                tol={'objective':.02,'energy':.02,'cargo_late_min':.02}.get(field,0)
                if diff>tol:
                    counts[field]+=1
                    examples.append((tag,i,field,diff))
            for key in ('passenger_pickup_hard_violations','passenger_total_ride_time_violations','passenger_excess_ride_time_violations','trip_overtime_penalty','unfulfilled_orders'):
                if float(d[key][j])>0:
                    counts[key]+=1; examples.append((tag,i,key,float(d[key][j])))
            if tag!='initial' or i<3:
                score=scalar_cost(data,seq,c,p)
                maxerrs['SCIP_obj']=max(maxerrs['SCIP_obj'],abs(score['objective']-au['objective']))
            if au['margin_secs']!='' and au['margin_secs']<.1:
                counts['under0.1s']+=1;examples.append((tag,i,'margin',au['margin_secs']))
    print('errors:',dict(maxerrs),'counts:',counts,examples[:20], flush=True)
