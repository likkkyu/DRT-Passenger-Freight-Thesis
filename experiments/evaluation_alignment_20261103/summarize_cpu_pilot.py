"""Summarize all pilot rows; do not select favorable seeds or instances."""
import csv,hashlib,json,statistics
from pathlib import Path
P=Path(__file__).resolve().parent
R=P/'cpu_search_pilot_results_v3'
r=json.loads((R/'report.json').read_text());n=json.loads((P/'normalized_models/report.json').read_text())
assert r['status']=='completed' and len(r['rows'])==12 and n['status']=='passed' and len(n['rows'])==6
summary=dict(scope=r['scope'],methods={},normalization_replay=r['model_cost_replay'],candidate_evaluations=0,hard_failures=0,residual_cases=0,minimum_dispatch_shortfall_candidate_cases=0)
csv_rows=[]
for row in r['rows']:
 label=f"{row['instance']}_{row['search_seed']}_{row['method']}"
 trace=[json.loads(line) for line in (R/(label+'.jsonl')).read_text().splitlines()]
 assert len(trace)==100
 summary['candidate_evaluations']+=len(trace)
 summary['hard_failures']+=sum(not x['audit']['hard_valid'] for x in trace)
 summary['residual_cases']+=sum(x['unfulfilled']>0 for x in trace)
 summary['minimum_dispatch_shortfall_candidate_cases']+=sum(any(v['kind']=='min_dispatch' for v in x['audit']['violations']) for x in trace)
 flat=dict(instance=row['instance'],search_seed=row['search_seed'],method=row['method'],completed=row['audit']['completed'],service_rate=row['audit']['completed']/50,objective=row['objective'],raw_cost=row['raw_cost'],seconds=row['seconds'],unique_proposals=row['unique_proposals'],unique_actions=row['unique_actions'])
 for limit in (25,50,75,100):flat[f'min_objective_at_{limit}']=min(x['objective'] for x in trace[:limit])
 csv_rows.append(flat)
for method in sorted({row['method'] for row in r['rows']}):
 rows=[x for x in csv_rows if x['method']==method]
 summary['methods'][method]=dict(runs=len(rows),service_rate_mean=statistics.mean(x['service_rate'] for x in rows),objective_mean=statistics.mean(x['objective'] for x in rows),raw_cost_mean=statistics.mean(x['raw_cost'] for x in rows),median_seconds=statistics.median(x['seconds'] for x in rows),min_seconds=min(x['seconds'] for x in rows),max_seconds=max(x['seconds'] for x in rows),mean_unique_action_traces=statistics.mean(x['unique_actions'] for x in rows),improved_after_50_evaluations=sum(x['min_objective_at_100']<x['min_objective_at_50'] for x in rows))
assert summary['candidate_evaluations']==1200 and summary['hard_failures']==summary['residual_cases']==0
with (P/'CPU_PILOT_RESULTS.csv').open('w') as f:
 writer=csv.DictWriter(f,fieldnames=list(csv_rows[0]));writer.writeheader();writer.writerows(csv_rows)
(P/'CPU_PILOT_SUMMARY.json').write_text(json.dumps(summary,indent=2))
paths=['cpu_search_pilot.py','evaluate_normalized.py','verify_normalized_models.py','sa_isolated.py','SOURCE_MANIFEST.json','MODEL_MANIFEST.json','scenarios/preflight_n50_seed617503.pt']
(P/'CPU_PILOT_EVIDENCE_MANIFEST.json').write_text(json.dumps({x:hashlib.sha256((P/x).read_bytes()).hexdigest() for x in paths},indent=2))
lines=['# 统一评价与 CPU 搜索试跑（2026-11-03）','','## 已完成的核查','','- 冻结源清单全部校验通过；SA、GA 和根目录成本/状态实现未修改。未使用 GPU、未训练、未创建定时任务。','- 显式恢复 checkpoint 归一化的隔离入口为 `evaluate_normalized.py`。冻结 N50 配置已与六个 checkpoint 逐项核对。','- 六模型 × 共同两例重新前向评价通过；与原路线逐动作一致，独立硬约束全部通过，无残留。归一化目标与保存动作的单独成本重放相符。','','## 归一化评价发现','','N50 已在 Config.NORMALIZATION_PROFILES 中预置单位常数。get_normalization_profile 仅在键不存在时加载磁盘文件，而原 evaluate_model 未显式恢复 checkpoint 配置；因此文件与 checkpoint 相同不代表评价进程已使用该配置。训练入口会显式加载配置，不能据此推断训练本身错误。','', '| 模型 | 原单位归一化目标均值 | 恢复 checkpoint 后目标均值 | 人民币成本重放误差 |','|---|---:|---:|---:|']
for x in r['model_cost_replay']:lines.append(f"| {x['model']} | {x['reported_unit_profile_objective_mean']:.4f} | {x['canonical_objective_mean']:.4f} | {x['raw_cost_mean_error']:.6f} |")
lines+=['','以上数值仅来自两例开发预检，不替代历史正式表。原始评价文件保留。后续统一评价必须记录实际生效的归一化参数；历史 train_cost/objective 字段应先检查配置与路线，再决定重算范围。当前结果不要求重新训练模型。','','## 有界搜索试跑','','共同两例 N50 × 两个搜索种子 1234/4321 × 三条件。SA 固定修复算子，分别采用 objective 和 pax_lex；GA 使用现有 objective。每次严格 100 次候选评价：SA 99 次邻域迭代加初始评价，GA 10 种群 × 10 代；不宣称这构成公平的最终计算预算或充分调参。每候选记录真实动作并独立审计，共 1200 次；硬约束违规 0，未完成残留 0。4 单派遣构造目标单独统计，不混入物理硬约束。','', '| 条件 | 开发样本服务率均值 | 归一化目标均值 | 每次100评价耗时范围（秒） |','|---|---:|---:|---:|']
for method,x in summary['methods'].items():lines.append(f"| {method} | {100*x['service_rate_mean']:.2f}% | {x['objective_mean']:.3f} | {x['min_seconds']:.1f}–{x['max_seconds']:.1f} |")
lines+=['','所有条件和种子均保留。两例实例重复不同搜索种子属于嵌套重复，不是四个独立交通场景。不得从本表推出模型/SA/GA的总体排名、显著优势或充分收敛。逐运行在25/50/75/100次评价的最低目标值见 CSV；pax_lex 的历史最低 objective 不等同于该条件按自身评分选出的最终解。','','## 下一阶段建议（尚未执行）','','1. 先冻结论文共同目标：归一化加权目标用于优化，人民币成本、服务率、分项成本用于解释，完整硬约束和未完成残留用于有效性门槛。保留 pax_lex 为目标差异辅助对照。','2. 在独立开发集做小规模预算曲线（例如 100/300/1000 次评价），SA/GA各保留多个搜索种子。温度等参数只在开发集确定并披露；不能拿测试结果调参。','3. 冻结算法与计算预算后，生成未参与修复或调参的共同测试集。六个现有神经模型与 SA/GA 使用相同实例、成本、约束、硬件记录和审计；明确模型训练种子、搜索种子、测试实例三种重复层级。','4. 先用 CPU 完成评价即可；神经模型重训与租 GPU 均不是当前必需步骤。正式规模和预算需在开发预算曲线后确定。按本次单线程计时线性外推仅用于估价，需保留实例差异及审计开销，不作为最终运行时间承诺。','','## 证据位置','','- `cpu_search_pilot_results_v3/report.json` 与全部逐候选 JSONL','- `normalized_models/report.json` 与六模型新评价、原始动作及审计','- `CPU_PILOT_RESULTS.csv`、`CPU_PILOT_SUMMARY.json`、`CPU_PILOT_EVIDENCE_MANIFEST.json`','- 两个失败的前置检查目录/日志原样保留：首次为导入错误，第二次为归一化不一致的真实检查失败；均未启动搜索，不并入正式结果。']
(P/'CPU_PILOT_REVIEW.md').write_text('\n'.join(lines)+'\n')
print(json.dumps(summary['methods'],indent=2))
