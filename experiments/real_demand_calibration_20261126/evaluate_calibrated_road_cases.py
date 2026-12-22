"""Static and dynamic frozen-policy validation on aggregate-calibrated road scenarios."""
import argparse,hashlib,json,signal,sys,time
from pathlib import Path
import torch
from torch.utils.data import default_collate

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];ROAD=ROOT/'experiments/shenzhen_real_road_20261112';THESIS=ROOT/'thesis_research_20261107'
for d in (ROOT,ROAD,ROOT/'experiments/hard4_lns_20261106',ROOT/'experiments/audit_v2_20261126',THESIS):sys.path.insert(0,str(d))
from problem_mcvrptw_v2 import Config,MCVRPPDTW
from smoke_matrix_aware_decode import MODEL_KEYS,build_model,split_actions
from train_matrix_aware_finetune import STATE_KWARGS
from road_route_engine import RoadRouteEngine
from greedy_hard4 import make_start
from search import solve
from validated_audit import audit_routes,validate_sample
from dynamic_pilot import release_protocol,describe
from dynamic_events import DynamicSimulator
from audit_dynamic_events import audit_dynamic_log

class RoadThresholdEngine(RoadRouteEngine):minimum_orders=4

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def run(a):
    torch.set_num_threads(1)
    m=json.loads((a.cases/'manifest.json').read_text());assert m['case_sha256']==sha(a.cases/'cases.pt')
    data=torch.load(a.cases/'cases.pt',map_location='cpu',weights_only=True)['data'];assert len(data)==m['n']
    plan=json.loads((ROAD/'formal_p1_v1/plan.json').read_text());cfg=plan['physical_config'];profile=plan['normalization_profile'];Config.set_normalization_profile(50,profile)
    lock=ROAD/'road_native_model_lock_v1.json';assert sha(lock)==m['model_lock_sha256'];specs=json.loads(lock.read_text())['models'];models={}
    for spec in specs:
        path=ROOT/spec['checkpoint'];assert sha(path)==spec['checkpoint_sha256'];ckpt=torch.load(path,map_location='cpu',weights_only=False);model=build_model(ckpt);model.load_state_dict(ckpt['model_state_dict']);model.eval();model.set_decode_type('greedy');models[str(spec['initial_model_seed'])]=model
    # warm-up on prior development case, outside timing and new data.
    prior=torch.load(ROAD/'road_native_formal_test_v1_seed2026111401_n128.pt',map_location='cpu',weights_only=True)['data'][127]
    def neural(model,sample):
        with torch.no_grad():
            cost,ll,actions=model(default_collate([{k:sample[k] for k in MODEL_KEYS}]),return_pi=True,state_kwargs=STATE_KWARGS)
        assert torch.isfinite(cost).all() and torch.isfinite(ll).all()
        executable,forced=MCVRPPDTW._sanitize_underfilled_dispatches(actions,50)
        return split_actions(executable[0].tolist(),50),int(forced[0])
    for model in models.values():neural(model,prior)
    make_start(RoadRouteEngine(prior,cfg,profile))
    a.output.mkdir(parents=True,exist_ok=False);budget=a.budget
    source_paths=[Path(__file__),ROAD/'road_route_engine.py',ROAD/'greedy_hard4.py',ROAD/'smoke_matrix_aware_decode.py',ROAD/'train_matrix_aware_finetune.py',ROOT/'nets/attention_model.py',ROOT/'problem_mcvrptw_v2.py',ROOT/'state_mcvrptw_v2.py',ROOT/'experiments/hard4_lns_20261106/search.py',ROOT/'experiments/audit_v2_20261126/validated_audit.py',THESIS/'dynamic_events.py',THESIS/'dynamic_suffix.py',THESIS/'dynamic_pilot.py',THESIS/'audit_dynamic_events.py']
    p={'scope':'aggregate-calibrated semi-synthetic transfer; not real request replay','pilot':m['pilot'],'cases_sha256':m['case_sha256'],'n':len(data),'static_total_seconds':budget,'static_model_hashes':{str(s['initial_model_seed']):s['checkpoint_sha256'] for s in specs},'dynamic_cap':5,'dynamic_share':.5,'answer_window_minutes':45,'release_lead_minutes':[60,150],'turnaround_minutes':5,'source_sha256':{str(x.relative_to(ROOT)):sha(x) for x in source_paths}}
    (a.output/'protocol.json').write_text(json.dumps(p,indent=2));count=0;signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('calibrated evaluation timeout')));signal.alarm(a.timeout)
    try:
        for i,sample in enumerate(data):
            validate_sample(sample,road=True);row={'instance':i,'static':{},'dynamic':{}}
            for label in ['insertion',*models]:
                begin=time.monotonic();engine=RoadRouteEngine(sample,cfg,profile);raw,forced=(make_start(engine),0) if label=='insertion' else neural(models[label],sample);raw_sec=time.monotonic()-begin
                raw_audit=audit_routes(sample,raw,cfg);raw_cost=engine.cost(raw);assert raw_audit['valid'] and raw_cost is not None,(i,label,raw_audit)
                evaluation=time.monotonic()-begin-raw_sec;begin+=evaluation; remaining=budget-(time.monotonic()-begin)
                final=raw if raw_sec<=budget else None;elapsed=raw_sec if final is not None else None;iterations=0
                if final is not None and remaining>.03:
                    result=solve(engine,raw,seed=1234,seconds=remaining-.015,max_iterations=1000);t=time.monotonic()-begin;iterations=result['iterations']
                    if t<=budget:final=result['routes'];elapsed=t
                record={'raw_routes':raw,'raw_audit':raw_audit,'raw_cost':raw_cost,'raw_seconds':raw_sec,'forced_underfilled_declines':forced,'available':final is not None,'iterations':iterations}
                if final is not None:
                    checked=audit_routes(sample,final,cfg);cost=engine.cost(final);assert checked['valid'] and cost is not None and cost['objective']<=raw_cost['objective']+1e-8
                    record.update(final_routes=final,final_audit=checked,final_cost=cost,chosen_seconds=elapsed)
                row['static'][label]=record
            releases,latest,_=release_protocol(sample,2026112613+i,.5,1.,60.,150.);deadlines={order:min(latest[order],release+45.) for order,release in releases.items()}
            assert float((sample['road_distance_matrix_km']/cfg['VEHICLE_SPEED']-sample['road_travel_time_matrix_hours']).abs().max())<1e-6
            for label,policy,pool in [('D0','locked',1),('D1-SP','insertion',1),('D2-MP','resequence',4)]:
                engine=RoadThresholdEngine(sample,cfg,profile,vehicles=9);start=time.monotonic();sim=DynamicSimulator(engine,releases,[() for _ in range(5)],policy,minimum_orders=4,turnaround=5.,answer_deadlines=deadlines,admission='hold_50',plan_pool_size=pool,scheduling='earliest');log=sim.run();elapsed=time.monotonic()-start
                checked=audit_dynamic_log(engine,releases,log,5,minimum_orders=4,turnaround=5.,answer_deadlines=deadlines);r=describe(sample,policy,'hold_50',None,pool,5,45.,releases,deadlines,log,elapsed,checked,sim.decision_timings,sim.cross_reassign_timings,sum(v.intentional_wait for v in sim.vehicles.values()),'earliest');r['dynamic_completed']=sum(releases[o]>0 for o in checked['delivered']);row['dynamic'][label]=r
            (a.output/f'instance_{i:03d}.json').write_text(json.dumps(row,indent=2,allow_nan=False));count+=1;print('calibrated evaluation',count,'/',len(data),flush=True)
    except BaseException as exc:
        (a.output/'status.json').write_text(json.dumps({'status':'failed','cases':count,'error':repr(exc)}));raise
    else:(a.output/'status.json').write_text(json.dumps({'status':'completed','cases':count}))
    finally:signal.alarm(0)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--cases',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--budget',type=float,default=3.);p.add_argument('--timeout',type=int,default=1800);run(p.parse_args())
