"""One scored candidate per method, checking the shared certified entry only."""
import json,sys,signal,time
from pathlib import Path
P=Path(__file__).resolve().parent;ROOT=P.parents[1]
sys.path.insert(0,str(ROOT/'experiments/dispatch_clock_fix_20261106'))
from bootstrap import *
P=Path(__file__).resolve().parent
from clock_patch import install as clock
clock();sys.path.insert(0,str(ALIGN))
from cpu_search_pilot import FixedTwoOptSA,source,ga,Config,STATS as COMPLETION_STATS
from admission import install,clear,STATS
install()
from route_audit import audit

def main():
 out=P/'baseline_entry_v1';out.mkdir(exist_ok=False);signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('180s baseline entry budget')));signal.alarm(180)
 s=torch.load(P/'followup_dev4_seed660611.pt',map_location='cpu',weights_only=False)['data'][0];Config.set_normalization_profile(50,json.loads((SNAP/'outputs/normalization_profiles/normalization_n50.json').read_text()))
 common=dict(num_vehicles=9,seed=1234,eval_protocol=source.ALIGNED_PROTOCOL,hard_constraint_mode='strict',semantic_mode='drl_aligned',state_kwargs=KW,allow_reject=True,fill_missing_orders=False)
 rows=[]
 for method in ['SA','GA']:
  clear();COMPLETION_STATS['recoveries']=COMPLETION_STATS['failed_recoveries']=0;begin=time.monotonic()
  if method=='SA':
   solver=FixedTwoOptSA(iterations=1,initial_temperature=50,cooling_rate=.995,scoring_mode='objective',**common);score,info,_=solver.evaluate_cost(s,[list(range(i,min(i+6,50))) for i in range(0,50,6)]);actions=info['action_trace']
  else:
   solver=ga.GeneticAlgorithmSolver(population_size=48,generations=1,mutation_rate=.2,elite_size=4,**common);original=ga.evaluate_order_routes;capture={}
   def traced(*a,**kw):
    result=original(*a,**kw);capture['actions']=result[2][0].tolist();return result
   ga.evaluate_order_routes=traced
   try:score,info=solver.evaluate_chromosome(s,list(range(50)))
   finally:ga.evaluate_order_routes=original
   actions=capture['actions']
  cfg=dict(start=10.,end=16.,area=10.,speed=25.,trip=3.,service=.05,min_dispatch=4,hard_cargo=True,ride=70/60,excess=.5,max_open=6,vehicles=9)
  a=audit(s,actions,cfg);assert not a['violations'] and not a['unfulfilled'],(method,a)
  rows.append(dict(method=method,audit=a,actions=actions,objective=score,stats=dict(STATS),seconds=time.monotonic()-begin));print('PASS certified',method,a['completed'],'/50',flush=True)
  (out/'report.json').write_text(json.dumps(dict(status='running',rows=rows),indent=2))
 (out/'report.json').write_text(json.dumps(dict(status='passed',scope='single-candidate integration per method, not a search benchmark',rows=rows),indent=2));signal.alarm(0)
if __name__=='__main__':main()
