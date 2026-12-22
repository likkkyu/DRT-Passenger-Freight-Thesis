"""Paired-instance confirmation, preserving independent training seed identity."""
import csv,hashlib,json,statistics
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent;Q=P/'sensitivity_confirmation_v1'
r=json.loads((Q/'status.json').read_text());assert r['status']=='completed' and len(r['rows'])==6
rows=[];effects=[];vectors=[]
for seed in (1234,4321,8765):
 low=Q/f'learned_{seed}_tw0.5';high=Q/f'learned_{seed}_tw1.5'
 la=json.loads((low/'audit.json').read_text());ha=json.loads((high/'audit.json').read_text())
 assert la['hard_valid']==ha['hard_valid']==la['samples']==ha['samples']==200
 assert la['unfulfilled_total']==ha['unfulfilled_total']==0
 diffs=[]
 with (low/'routes.jsonl').open() as lf,(high/'routes.jsonl').open() as hf:
  for i,(left,right) in enumerate(zip(lf,hf)):
   l=json.loads(left);h=json.loads(right);a=l['sample'];b=h['sample'];n=a['n_orders'];assert n==b['n_orders']==50
   for key in a:
    if key!='time_windows':assert a[key]==b[key],(seed,i,key)
   for node,(tw1,tw2) in enumerate(zip(a['time_windows'],b['time_windows'])):
    assert tw1[0]==tw2[0]
    if node>=n or a['node_type'][node]!=1:assert tw1==tw2
    else:assert tw1[1]<=tw2[1]
   lc=la['rows'][i]['completed'];hc=ha['rows'][i]['completed'];delta=100*(hc-lc)/n;diffs.append(delta)
   rows.append(dict(training_seed=seed,instance=i,low_completed=lc,high_completed=hc,difference_pp=delta,base_order_sha256=hashlib.sha256(json.dumps({k:a[k] for k in ('loc','depot','node_type','demand_passenger','demand_cargo')},sort_keys=True).encode()).hexdigest()))
 assert len(diffs)==200
 vector=np.array(diffs);vectors.append(vector)
 rng=np.random.default_rng(20261104);boot=vector[rng.integers(0,200,size=(10000,200))].mean(axis=1)
 effects.append(dict(training_seed=seed,mean_difference_pp=float(vector.mean()),conditional_instance_ci95=np.quantile(boot,[.025,.975]).tolist(),samples=200))
combined=np.mean(vectors,axis=0);rng=np.random.default_rng(20261104);boot=combined[rng.integers(0,200,size=(10000,200))].mean(axis=1)
summary=dict(status='passed',scope='three frozen policies on new paired instances; no retraining or data-dependent parameter selection',independent_training_seeds=3,paired_instances=200,model_scenario_instance_evaluations=1200,bootstrap_repeats=10000,bootstrap_seed=20261104,seed_effects=effects,mean_difference_pp=statistics.mean(x['mean_difference_pp'] for x in effects),training_seed_effect_sd=statistics.stdev(x['mean_difference_pp'] for x in effects),conditional_on_three_frozen_models_ci95=np.quantile(boot,[.025,.975]).tolist(),interval_scope='resample common instance IDs, average three fixed-model effects within each instance; not an interval over future training seeds; no multiplicity correction',all_base_orders_paired=True,hard_invalid=0,unfulfilled=0)
(Q/'analysis.json').write_text(json.dumps(summary,indent=2))
with (Q/'paired_instances.csv').open('w') as f:
 writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
lines=['# 新时间窗配对确认（2026-11-04）','','在模型和规则冻结后，用新seed991843生成200个N50基础实例，固定底层订单，比较乘客取件窗口0.5/1.5倍。三个已训练learned模型全部评价，无重新训练、换种子或调参；总1200模型—场景—实例评价。每个配对的坐标、类型、需求及窗口起点均核对一致，仅允许乘客取件截止时间扩大；货物和送达窗口保持不变。','', '|训练种子|服务率差/百分点|条件实例bootstrap 95%区间|','|---|---:|---|']
for x in effects:lines.append(f"|{x['training_seed']}|{x['mean_difference_pp']:.3f}|[{x['conditional_instance_ci95'][0]:.3f}, {x['conditional_instance_ci95'][1]:.3f}]|")
lines+=['',f"三训练种子差值均值为{summary['mean_difference_pp']:.3f}个百分点，样本SD为{summary['training_seed_effect_sd']:.3f}个百分点。条件于这三个已冻结模型，对共同实例ID重采样的平均差区间为[{summary['conditional_on_three_frozen_models_ci95'][0]:.3f}, {summary['conditional_on_three_frozen_models_ci95'][1]:.3f}]个百分点。",'','区间仅刻画实例不确定性，不把600对模型—实例当600个独立训练重复；不外推全部未来训练种子的总体效应，不把窗口倍率称为最优选择。全部已测路线通过物理硬约束审计，无未完成残留。原17场景8500评价仍属于探索性材料，不能用新确认结果改写其开发历史。']
(Q/'REVIEW.md').write_text('\n'.join(lines)+'\n');print(json.dumps(summary,indent=2))
