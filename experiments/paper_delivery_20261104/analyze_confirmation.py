"""Require all frozen cases/seeds; paired instance inference conditional on them."""
import csv,hashlib,json,statistics,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2];P=Path(__file__).resolve().parent;A=ROOT/'experiments/evaluation_alignment_20261103';Q=P/'confirmation_v1'
def main():
 status=json.loads((Q/'status.json').read_text());plan=json.loads((Q/'plan.json').read_text())
 if status['status']=='failed' and (Q/'continuation_1/status.json').exists():status=json.loads((Q/'continuation_1/status.json').read_text())
 assert status['status']=='completed' and len(status['completed'])==192 and len(status['model_rows'])==6
 sys.path.insert(0,str(A))
 from cpu_search_pilot import Config,SNAP,audit_config
 from problem_mcvrptw_v2 import MCVRPPDTW
 from baseline_utils import sample_to_batch
 from route_audit import audit
 import torch
 bundle=torch.load(P/'confirmation_n50_seed803219.pt',map_location='cpu',weights_only=False)
 assert hashlib.sha256((P/'confirmation_n50_seed803219.pt').read_bytes()).hexdigest()==plan['scenario_sha256']
 Config.set_normalization_profile(50,json.loads((SNAP/'outputs/normalization_profiles/normalization_n50.json').read_text()))
 Config.PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES=bundle['meta']['excess_minutes']
 rows=[]
 def add(method,seed,instance,actions,objective,raw,seconds,cache_hits=0,cache_misses=0):
  sample=bundle['data'][instance];a=audit(sample,actions,audit_config());assert not any(v['kind']!='min_dispatch' for v in a['violations']) and a['unfulfilled']==0
  passenger_total=int((sample['node_type'][:50]==1).sum().item());delivered={node-51 for node in actions if 51<=node<=100};passenger_completed=sum(int(sample['node_type'][i].item())==1 for i in delivered)
  assert len(delivered)==a['completed']
  rows.append(dict(method=method,seed=seed,seed_kind='training' if method in ('learned','service_first') else 'search',instance=instance,service_rate=a['completed']/50,completed=a['completed'],rejected=a['rejected'],unfulfilled=a['unfulfilled'],normalized_objective=objective,raw_cost=raw,dispatch_target_shortfall=any(v['kind']=='min_dispatch' for v in a['violations']),passenger_total=passenger_total,passenger_completed=passenger_completed,cargo_total=50-passenger_total,cargo_completed=a['completed']-passenger_completed,seconds=seconds,cache_hits=cache_hits,cache_misses=cache_misses))
 for model in plan['models']:
  label=f"{model['policy']}_{model['seed']}";folder=Q/'models'/label;costs=[];raws=[]
  with (folder/'routes.jsonl').open() as stream:
   for i,line in enumerate(stream):
    row=json.loads(line);sample=bundle['data'][i]
    assert sample['loc'].tolist()==row['sample']['loc'] and sample['node_type'].tolist()==row['sample']['node_type']
    with torch.no_grad():cost,details=MCVRPPDTW.get_costs(sample_to_batch(sample),torch.tensor([row['actions']],dtype=torch.long),return_details=True)
    objective=float(cost.item());raw=float(details['total_cost_raw'].item());costs.append(objective);raws.append(raw)
    add(model['policy'],model['seed'],i,row['actions'],objective,raw,None)
  expected=json.loads((folder/'eval.json').read_text())['aggregate'];assert len(costs)==32 and abs(statistics.mean(costs)-expected['train_cost_mean'])<.02 and abs(statistics.mean(raws)-expected['total_cost_raw_mean'])<.02
 for task in plan['tasks']:
  label=f"{task['instance']}_{task['seed']}_{task['method']}";path=Path(status.get('resolved_result_paths',{}).get(label,str(Q/'baselines'/label/'result.json')));result=json.loads(path.read_text());assert result['status']=='completed' and result['evaluations']==960
  info=result['solution'];add(task['method'],task['seed'],task['instance'],info['action_trace'],info['objective_cost'],info['raw_total_cost'],result['seconds'],result['cache_hits'],result['cache_misses'])
 assert len(rows)==384 and len({(r['method'],r['seed'],r['instance']) for r in rows})==384
 with (Q/'instance_seed_results.csv').open('w') as stream:
  writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
 methods=['learned','service_first','SA','GA'];metrics=['service_rate','normalized_objective','raw_cost','dispatch_target_shortfall'];instance_means={};summary={}
 rng=np.random.default_rng(20261104);indices=rng.integers(0,32,size=(10000,32))
 for method in methods:
  selected=[r for r in rows if r['method']==method]
  arrays={metric:np.array([statistics.mean(r[metric] for r in selected if r['instance']==i) for i in range(32)]) for metric in metrics}
  assert all(sum(r['instance']==i for r in selected)==3 for i in range(32))
  instance_means[method]=arrays
  summary[method]={metric:dict(mean=float(values.mean()),conditional_instance_ci95=np.quantile(values[indices].mean(axis=1),[.025,.975]).tolist()) for metric,values in arrays.items()}
  summary[method].update(passenger_service_rate=sum(r['passenger_completed'] for r in selected)/sum(r['passenger_total'] for r in selected),cargo_service_rate=sum(r['cargo_completed'] for r in selected)/sum(r['cargo_total'] for r in selected))
 contrasts={}
 for right in ('service_first','SA','GA'):
  values=(instance_means['learned']['service_rate']-instance_means[right]['service_rate'])*100
  contrasts['learned_minus_'+right]=dict(mean_pp=float(values.mean()),conditional_instance_ci95=np.quantile(values[indices].mean(axis=1),[.025,.975]).tolist())
 result=dict(status='passed',instances=32,seed_repeats_per_method=3,final_solutions=384,logical_candidate_evaluations=192*960,hard_invalid=0,unfulfilled=0,selected=plan['selected'],methods=summary,paired_service_contrasts=contrasts,uncertainty='common instance-ID bootstrap; first average fixed training/search seeds within instance; conditional on this frozen model/seed set, not a confidence interval for future training seeds; no multiplicity correction or hypothesis tests',bootstrap_seed=20261104,bootstrap_repeats=10000,unique_baseline_evaluations=sum(r['cache_misses'] for r in rows if r['method'] in ('SA','GA')),cache_hits=sum(r['cache_hits'] for r in rows if r['method'] in ('SA','GA')))
 (Q/'analysis.json').write_text(json.dumps(result,indent=2));np.savez(Q/'instance_method_arrays.npz',**{m+'_'+k:v for m,a in instance_means.items() for k,v in a.items()})
 lines=['# 独立共同确认结果（2026-11-04）','','32个在选参冻结后生成的N50实例，三训练种子或三搜索种子。六个已训练模型、SA和GA全部保留；传统基线每次960逻辑候选评价，不宣称最优调参或与神经方法等计算时间。全部384个最终方案通过物理硬约束回放，残留0；4单派遣目标不足单列。','', '|方法|服务率/%|综合成本C|归一化目标J|派遣目标不足/%|','|---|---:|---:|---:|---:|']
 for method,x in summary.items():lines.append(f"|{method}|{100*x['service_rate']['mean']:.3f}|{x['raw_cost']['mean']:.3f}|{x['normalized_objective']['mean']:.3f}|{100*x['dispatch_target_shortfall']['mean']:.3f}|")
 lines+=['','## 配对实例差值（条件于冻结模型与种子）','']
 for name,x in contrasts.items():lines.append(f"- {name}: {x['mean_pp']:.3f}pp, 95%条件区间[{x['conditional_instance_ci95'][0]:.3f}, {x['conditional_instance_ci95'][1]:.3f}]pp。")
 lines+=['','先在同一实例内对三个已固定种子取均值，再对32实例ID成组重采样10000次。不能把96行当96个独立实例，也不外推所有未来训练种子的表现。所有比较未做多重校正，不报告p值，不据此作普遍SOTA或理论最优性结论。','', '模型端日志耗时包含加载、推理和审计；基线包含候选审计与缓存。不同边界下的耗时仅作为运行记录，不用来推导公平加速倍数。']
 (Q/'REVIEW.md').write_text('\n'.join(lines)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
