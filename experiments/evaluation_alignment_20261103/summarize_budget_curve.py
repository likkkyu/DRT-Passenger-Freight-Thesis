"""Preserve all development runs, nested units, and unsmoothed trajectories."""
import csv,hashlib,json,statistics
from pathlib import Path
P=Path(__file__).resolve().parent;OUT=P/'budget_curve_v1'

def main():
 status=json.loads((OUT/'status.json').read_text());plan=json.loads((OUT/'plan.json').read_text())
 assert status['status']=='completed' and len(status['completed'])==8 and not status['failed']
 rows=[];runs=[];curves={};counts=dict(candidate_evaluations=0,hard_failures=0,residual_cases=0,dispatch_shortfall_cases=0,final_dispatch_shortfall_runs=0)
 for task in plan['tasks']:
  label=f"{task['instance']}_{task['seed']}_{task['method']}";folder=OUT/label
  result=json.loads((folder/'result.json').read_text());trace=[json.loads(line) for line in (folder/'candidates.jsonl').read_text().splitlines()]
  assert result['status']=='completed' and result['prefix_100_reproduced'] and len(trace)==1000
  assert result['scenario_sha256']==plan['scenario_sha256']
  assert result['guard_stats']['failed_recoveries']==0
  counts['final_dispatch_shortfall_runs']+=any(v['kind']=='min_dispatch' for v in result['final_audit']['violations'])
  best=None;curve=[];last_improvement=0
  for index,row in enumerate(trace,1):
   assert row['evaluation']==index
   counts['candidate_evaluations']+=1
   counts['hard_failures']+=not row['audit']['hard_valid']
   counts['residual_cases']+=row['audit']['unfulfilled']>0
   counts['dispatch_shortfall_cases']+=any(v['kind']=='min_dispatch' for v in row['audit']['violations'])
   if best is None or row['search_score']<best['search_score']:best=row;last_improvement=index
   curve.append(dict(evaluation=index,objective=best['objective'],completed=best['completed']))
  curves[label]=curve
  assert abs(best['objective']-result['budget_points'][-1]['best_objective'])<.02
  points={b['evaluations']:b for b in result['budget_points']}
  for budget in (100,300,1000):
   point=points[budget]
   assert abs(curve[budget-1]['objective']-point['best_objective'])<.02
   rows.append(dict(instance=task['instance'],search_seed=task['seed'],method=task['method'],budget=budget,objective=point['best_objective'],raw_cost=point['best_raw_cost'],completed=point['completed'],service_rate=point['completed']/50,elapsed_seconds=point['seconds'],incumbent_evaluation=point['best_evaluation']))
  runs.append(dict(instance=task['instance'],search_seed=task['seed'],method=task['method'],last_objective_improvement_evaluation=last_improvement,improvement_100_to_300=points[100]['best_objective']-points[300]['best_objective'],improvement_300_to_1000=points[300]['best_objective']-points[1000]['best_objective'],completed_gain_100_to_1000=points[1000]['completed']-points[100]['completed'],elapsed_seconds=result['elapsed_seconds'],unique_actions=result['unique_actions']))
 assert counts['candidate_evaluations']==8000 and counts['hard_failures']==counts['residual_cases']==0
 summary=dict(scope=plan['scope'],counts=counts,runs=runs,method_summaries={},total_wall_seconds=status['elapsed_seconds'])
 for method in ('sa_fixed_objective','ga_objective'):
  method_rows=[r for r in runs if r['method']==method]
  budgets={str(b):dict(mean_service_rate=statistics.mean(r['service_rate'] for r in rows if r['method']==method and r['budget']==b),mean_objective=statistics.mean(r['objective'] for r in rows if r['method']==method and r['budget']==b)) for b in (100,300,1000)}
  summary['method_summaries'][method]=dict(budgets=budgets,runs_improving_after_300_by_more_than_002=sum(r['improvement_300_to_1000']>.02 for r in method_rows),runs_with_final_improvement_after_900=sum(r['last_objective_improvement_evaluation']>900 for r in method_rows),median_seconds_per_1000=statistics.median(r['elapsed_seconds'] for r in method_rows))
 with (OUT/'budget_points.csv').open('w') as stream:
  writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
 (OUT/'summary.json').write_text(json.dumps(summary,indent=2))
 # Step curves show observed cost-selected incumbents, without smoothing or CIs.
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 with plt.rc_context({'font.size':9,'pdf.fonttype':42,'svg.fonttype':'none'}):
  fig,axes=plt.subplots(2,2,figsize=(10,6),layout='constrained',sharex=True,sharey='row')
  for instance in (0,1):
   for method,color,short in [('sa_fixed_objective','#0072B2','SA'),('ga_objective','#D55E00','GA')]:
    for seed,style in [(1234,'-'),(4321,'--')]:
     curve=curves[f'{instance}_{seed}_{method}'][99:]
     x=[r['evaluation'] for r in curve]
     marker='o' if short=='SA' else 's'
     axes[0,instance].step(x,[r['objective'] for r in curve],where='post',color=color,linestyle=style,marker=marker,markevery=[0,200,500,900],markersize=3.5,markerfacecolor='white',label=f'{short}, seed {seed}',linewidth=1.2)
     axes[1,instance].step(x,[r['completed']*2 for r in curve],where='post',color=color,linestyle=style,marker=marker,markevery=[0,200,500,900],markersize=3.5,markerfacecolor='white',linewidth=1.2)
   axes[0,instance].set_title(f'Development instance {instance+1} (N=50)')
   axes[1,instance].set_xlabel('Cumulative candidate evaluations')
   for ax in axes[:,instance]:
    ax.set_xlim(100,1000);ax.set_xticks([100,300,600,1000]);ax.grid(alpha=.18)
   axes[1,instance].set_ylim(0,100)
  axes[0,0].set_ylabel('Best normalized objective (lower is better)')
  axes[1,0].set_ylabel('Service rate of incumbent (%)')
  axes[0,0].legend(fontsize=7,loc='upper right')
  fig.suptitle('Development budget diagnosis: cost-selected incumbents; two instances, two search seeds')
  for ext in ('png','pdf','svg'):fig.savefig(OUT/f'budget_curves.{ext}',dpi=200,facecolor='white')
  plt.close(fig)
 caption='Development diagnostic only. Each line is one complete search on a development instance, not a population mean. SA/GA use cost v4, guard v1 and explicit common checkpoint normalization. Lines show the lowest-objective incumbent at each observed evaluation, without smoothing; service rate belongs to that same incumbent. Two instances and two nested search seeds are not four independent traffic scenarios. All 8 runs are shown. X-axis begins at evaluation 100; incumbents include evaluations 1–100. Evaluation counts do not imply equal runtime or optimal hyperparameters. These samples must be excluded from the final holdout.'
 (OUT/'figure_caption.txt').write_text(caption+'\n')
 (OUT/'figure_manifest.json').write_text(json.dumps(dict(destination='development review; provisional, not journal submission',source='eight candidates.jsonl traces and plan.json',transformation='running minimum by search_score; no smoothing, exclusions, aggregation, confidence intervals, or hypothesis tests',replication='two development instances, two nested search seeds per method',matplotlib_version=matplotlib.__version__,size_inches=[10,6],dpi=200,caption=caption,source_sha256={str(f.relative_to(OUT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in OUT.glob('*/candidates.jsonl')}),indent=2))
 lines=['# 搜索预算诊断结果（2026-11-03）','','## 设计与有效性','','同一两例开发 N50、搜索种子1234/4321、修复版SA objective及原GA objective；每次1000次候选评价，读取100/300/1000次的前缀最优解。SA温度50、降温0.995；GA种群10、变异0.2、精英2，均未在本轮调参。前100次轨迹与上轮逐候选复现。每个候选真实动作均独立审计，成本v4、guard v1、显式恢复共同checkpoint归一化。','',f"8次搜索全部完成，共8000候选，真实硬约束违规{counts['hard_failures']}，残留{counts['residual_cases']}；4单派遣目标不足候选{counts['dispatch_shortfall_cases']}，单列而不视为物理硬约束。总墙钟时间{status['elapsed_seconds']/60:.2f}分钟，最多4个单线程进程。并行计时包含本地资源竞争，不当作单线程独占性能。",'','| 方法 | 次数预算 | 开发样本服务率均值 | 归一化目标均值 |','|---|---:|---:|---:|']
 lines.insert(6,f"最终选定的8个解中，{counts['final_dispatch_shortfall_runs']}个包含少于4单的车次。4单是构造目标；物理硬约束通过不代表所有车次均达到该目标。")
 for method,s in summary['method_summaries'].items():
  for budget,b in s['budgets'].items():lines.append(f"| {method} | {budget} | {b['mean_service_rate']*100:.2f}% | {b['mean_objective']:.3f} |")
 lines+=['','## 收敛检查','']
 for method,s in summary['method_summaries'].items():lines.append(f"- {method}：4次运行中，{s['runs_improving_after_300_by_more_than_002']}次在300→1000次评价仍有超过0.02的目标改善；{s['runs_with_final_improvement_after_900']}次最后目标改善发生在第900次之后。")
 lines+=['','不能以有限预算中不再改善证明算法收敛；也不能用这两例选择对模型最有利的基线预算。相同评价次数并非相同计算开销。种群10和固定SA温度是现有试跑配置，不代表已获得充分调参的SA/GA。','','## 对论文的意义与下一步','','本轮用于排除100次试跑不足的替代解释，并提供成本预算证据，不写作正式性能表。正式基线方案仍需先冻结搜索配置和停止规则，再用未参与修复/调参的测试集评价。所有搜索种子均保留，不能把测试实例或重复搜索当作独立模型训练种子。','', '建议先在新增独立开发样本复核预算稳定性，同时检查SA温度与GA种群的合理范围；任何调参必须在开发集内完成。未重新训练、未使用GPU，后续优先CPU评价现有模型。完整数据见budget_points.csv，逐候选数据保存在各任务目录。']
 (OUT/'REVIEW.md').write_text('\n'.join(lines)+'\n')
 print(json.dumps(summary['method_summaries'],indent=2))

if __name__=='__main__':main()
