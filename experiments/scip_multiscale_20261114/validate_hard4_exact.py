"""Exact N4 oracle for the formal q-based hard-minimum SCIP formulation."""
from common import *
import itertools,json,time
P=Path(__file__).resolve().parent;OUT=P/'hard4_exact_validation_v1'

def toy(impossible=False,tight_passenger=False):
 n=4;loc=[];tw=[];types=[];dp=[];dc=[]
 for i in range(n):
  loc.append([.08+.04*i,.05]);tw.append([10.,9. if impossible and i==3 else 12.]);types.append(1 if tight_passenger and i==0 else 0);dp.append(.2 if types[-1] else 0.);dc.append(0. if types[-1] else .2)
 for i in range(n):
  loc.append([.35+.04*i,.05]);tw.append([10.,15.]);types.append(types[i]);dp.append(-dp[i]);dc.append(-dc[i])
 return {k:torch.tensor(v,dtype=torch.long if k=='node_type' else torch.float32) for k,v in dict(loc=loc,time_windows=tw,node_type=types,demand_passenger=dp,demand_cargo=dc).items()}|{'depot':torch.tensor([0.,0.]),'n_orders':torch.tensor(n)}

def oracle(sample,c,p):
 n=4;best=None;feasible=0
 reject=[2*n+1]*n;best=dict(actions=reject,**scalar_cost(sample,reject,c,p))
 for perm in itertools.permutations(range(1,2*n+1)):
  pos={x:i for i,x in enumerate(perm)}
  if any(pos[i]>pos[i+n] for i in range(1,n+1)):continue
  actions=list(perm)+[0];a=audit(sample,actions,audit_config(c,n,1))
  if a['violations'] or a['unfulfilled']:continue
  feasible+=1;score=scalar_cost(sample,actions,c,p)
  if score['objective']<best['objective']:best=dict(actions=actions,**score)
 return best,feasible

def main():
 if OUT.exists():raise FileExistsError(OUT)
 OUT.mkdir();install_deployment_patches();p=profile(50)|{'graph_size':4,'num_vehicles':1};Config.set_normalization_profile(4,p);c=parameters(Config);report={'status':'running','scope':'exact N4 hard-minimum formulation validation','rows':[]}
 for label,sample in [('four_feasible',toy()),('one_impossible',toy(impossible=True)),('mixed_passenger',toy(tight_passenger=True))]:
  begin=time.monotonic();best,count=oracle(sample,c,p);oracle_seconds=time.monotonic()-begin
  solver=SelectiveSCIP(c,p,vehicles=1,time_limit=60,gap=0,threads=1,seed=1234,verbose=False,min_completed_per_dispatch=4,feasibility_tolerance=1e-4);result=solver.solve(sample)
  if result['status']!='optimal':raise RuntimeError((label,result))
  checked=verify_actions(sample,result['actions'],4,c,p);error=abs(result['replayed']['objective']-best['objective'])
  if error>.02:raise RuntimeError((label,error,best,result))
  row=dict(label=label,oracle_feasible_routes=count,oracle_seconds=oracle_seconds,oracle=best,SCIP=result,audit=checked,objective_error=error);report['rows'].append(row);(OUT/'report.json').write_text(json.dumps(report,indent=2));print('PASS',label,'routes',count,'completed',checked['audit']['completed'],'error',error,flush=True)
 report['status']='passed';(OUT/'report.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main()
