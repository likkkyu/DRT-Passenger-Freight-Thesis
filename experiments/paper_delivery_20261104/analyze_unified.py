"""Aggregate independent training seeds without pooling instances as repeats."""
import csv,hashlib,json,statistics
from pathlib import Path
P=Path(__file__).resolve().parent;Q=P/'unified_models_500'
r=json.loads((Q/'status.json').read_text());assert r['status']=='completed' and len(r['rows'])==6
rows=[]
for x in r['rows']:
 policy,seed=x['model'].rsplit('_',1);a=x['aggregate'];audit=x['audit']
 assert audit['samples']==audit['hard_valid']==500 and audit['unfulfilled_total']==0
 rows.append(dict(policy=policy,training_seed=int(seed),service_pct=100*a['service_rate_mean'],raw_cost=a['total_cost_raw_mean'],normalized_objective=a['train_cost_mean'],distance_km=a['distance_mean'],dispatch_target_shortfall_pct=100*audit['dispatch_target_shortfalls']/500,hard_valid=audit['hard_valid'],samples=500))
means={}
for policy in ('learned','service_first'):
 selected=[x for x in rows if x['policy']==policy]
 means[policy]={metric:dict(mean=statistics.mean(x[metric] for x in selected),sd=statistics.stdev(x[metric] for x in selected)) for metric in ('service_pct','raw_cost','normalized_objective','distance_km','dispatch_target_shortfall_pct')}
paired=[]
for seed in (1234,4321,8765):
 left=next(x for x in rows if x['training_seed']==seed and x['policy']=='learned');right=next(x for x in rows if x['training_seed']==seed and x['policy']=='service_first')
 paired.append(dict(seed=seed,service_difference_pp=left['service_pct']-right['service_pct'],raw_cost_difference=left['raw_cost']-right['raw_cost']))
summary=dict(scope=r['scope'],training_repeats=3,common_test_instances=500,model_instance_evaluations=3000,rows=rows,means=means,paired=paired,paired_service_difference=dict(mean=statistics.mean(x['service_difference_pp'] for x in paired),sd=statistics.stdev(x['service_difference_pp'] for x in paired)),hard_invalid=0,unfulfilled=0,source_status_sha256=hashlib.sha256((Q/'status.json').read_bytes()).hexdigest())
(Q/'analysis.json').write_text(json.dumps(summary,indent=2))
with (Q/'training_seed_results.csv').open('w') as f:
 writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
lines=['# 六模型统一重评（2026-11-04）','','所有6模型在共同seed917531的500例N50上使用cost v4、guard1、checkpoint保存的归一化。6个所选模型保持不变，不依据测试结果挑选。3000模型—实例评价均通过物理约束审计，无残留；独立训练单位为每组3个种子，而非3000。该基准曾被评价过，独立确认另用新seed。','','|训练种子|学习拒单服务率/%|规则服务率/%|差/百分点|','|---|---:|---:|---:|']
for x in paired:
 a=next(z for z in rows if z['training_seed']==x['seed'] and z['policy']=='learned');b=next(z for z in rows if z['training_seed']==x['seed'] and z['policy']=='service_first')
 lines.append(f"|{x['seed']}|{a['service_pct']:.3f}|{b['service_pct']:.3f}|{x['service_difference_pp']:+.3f}|")
lines+=['',f"均值配对差为{summary['paired_service_difference']['mean']:.3f}个百分点，跨种子样本SD为{summary['paired_service_difference']['sd']:.3f}个百分点；差值方向随种子变化。不宣称稳定显著收益或等效。",'','每趟4单仅为构造目标，未全部达到；各模型不足比例已在CSV逐项记录。不能把物理硬约束100%通过写成全部构造目标100%满足。原旧版未统一guard的结果保留，本目录单独构成统一协议结果，不能混算。']
(Q/'REVIEW.md').write_text('\n'.join(lines)+'\n')
print(summary['paired_service_difference'])
