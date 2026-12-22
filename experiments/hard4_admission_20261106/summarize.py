"""Descriptive hard-feasible prototype results; no final inference or timing claim."""
from pathlib import Path
import csv,hashlib,json,statistics
P=Path(__file__).resolve().parent;ROOT=P.parents[1]
def main():
 reports=[json.loads((P/d/'report.json').read_text()) for d in ['dev4_v1','followup_dev4_v1']]
 assert all(r['status']=='completed' and len(r['models'])==6 for r in reports)
 plan=json.loads((P/'FOLLOWUP_PLAN.json').read_text());assert all(hashlib.sha256((P/k).read_bytes()).hexdigest()==v for k,v in plan['source_sha256'].items())
 rows=[];trip_counts=[]
 for label,report in zip(['development_614729','development_660611_first4'],reports):
  folder=P/('dev4_v1' if label=='development_614729' else 'followup_dev4_v1')
  for m in report['models']:
   traces=json.loads((folder/(m['model']+'.json')).read_text())['rows'];assert len(traces)==4
   for trace in traces:
    a=trace['audit'];assert not a['violations'] and a['unfulfilled']==0
    active=False;completed=0;counts=[]
    for node in trace['actions']:
     if 1<=node<=100:
      active=True;completed+=int(node>50)
     elif node==0 and active:counts.append(completed);active=False;completed=0
    assert not active and all(x>=4 for x in counts) and len(counts)==a['vehicles']
    trip_counts.extend(counts)
   rows.append(dict(development_set=label,model=m['model'],policy=m['policy'],training_seed=m['seed'],service_pct=m['service_rate']*100,objective=m['objective'],raw_cost=m['raw_cost'],seconds=m['seconds'],samples=m['samples'],hard_invalid=m['hard_invalid'],unfulfilled=m['unfulfilled'],search_nodes=m['admission_stats']['search_nodes'],verification_failures=m['admission_stats']['verification_failures']))
 with (P/'development_results.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 groups=[]
 for policy in ['learned','service_first']:
  means=[statistics.mean(x['service_pct'] for x in rows if x['policy']==policy and x['training_seed']==seed) for seed in [1234,4321,8765]]
  groups.append(dict(policy=policy,mean_service_pct=statistics.mean(means),training_seed_means_pct=means,training_seed_sample_sd_pp=statistics.stdev(means)))
 summary=dict(status='prototype_development_validation_passed',independent_base_instances=8,frozen_checkpoints=6,model_instance_evaluations=48,all_dispatched_trips_minimum_four=True,dispatched_trip_count=len(trip_counts),minimum_observed_completed_per_trip=min(trip_counts),hard_invalid=0,unfulfilled=0,groups=groups,total_six_model_evaluation_wall_seconds=sum(r['seconds'] for r in reports),median_model_seconds_per_instance=statistics.median(x['seconds']/4 for x in rows),verification_failures=sum(x['verification_failures'] for x in rows),weights_updated=False,production_source_changed=False,formal_comparison_complete=False,interpretation='bounded development evidence only; common admission heuristic added, not a clock-only patch; search non-completeness and CPU overhead remain')
 (P/'SUMMARY.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
 baseline=json.loads((P/'baseline_entry_v1/report.json').read_text());assert baseline['status']=='passed'
 lines=['# 每趟至少4单：前置可完成性原型与旧权重复评','', '## 版本与本轮完成范围','', '新增隔离admission v1：不修改原状态文件或权重，在计时修复和完成安全规则之后，为节点动作查找同车次完成至少4单并交付全部已取订单的可行后续序列。每个找到的证据须用实际float32状态、共同基础掩码及更新过程回放通过，不能只凭标量估计放行动作。后续状态缓存证据用于维持进度。已出车时不允许拒单逃逸，不足4单不可返场，末趟无例外。','', '这是新增的构造启发式，不应称作仅修复计时，也不等于原DRL网络独立取得这些结果。模型网络/权重均未改变。三个方法接入相同检查器。','', '## 设计与结果','', '先完成基础单元验证，再在已有4例开发集复评全部六checkpoint；随后预先固定另一开发seed660611的前4例补测，未按新方法的表现选实例。两组均已用于开发诊断，不是最终未查看确认集。','', '|模型|开发614729服务率/%|开发660611前4例/%|','|---|---:|---:|']
 for m in reports[0]['models']:
  right=next(x for x in reports[1]['models'] if x['model']==m['model']);lines.append(f"|{m['model']}|{m['service_rate']*100:.3f}|{right['service_rate']*100:.3f}|")
 lines+=['', f"48个模型—实例方案全部通过完整独立审计，残留0；共{len(trip_counts)}个实际派遣车次，最少完成{min(trip_counts)}单。两策略在8例上的三训练种子均值分别为{groups[0]['mean_service_pct']:.3f}%和{groups[1]['mean_service_pct']:.3f}%。这48个方案不是48个独立训练重复，不报告显著优越或泛化保证。",'', '基础测试包括：紧时间窗4单需先取后送交叉执行、晚时窗4单、少于4单只拒单不出车、两组不兼容2单不能出车、8单分为4+4、容量超限不出车、混合行的初始派遣检查。所有测试通过。','', 'SA和GA各实际评分一个固定候选，均经过相同admission入口和完整独立硬审计，完成23/50和25/50单；它们是功能接入探针，没有运行种群/邻域的正式搜索预算，绝不能与完整神经结果直接作算法排名。','', '## 如何理解证据与限制','', '1. 已证明这些输出方案遵守当前全部硬约束，并说明旧权重可继续用于扩大CPU评价；不能由此推断永远不需要重训。','2. 后续序列使用最多2000个DFS节点的有限搜索；未找到证据只标为uncertified，不等于数学不可行。因此检查器可能保守排除真实可行的动作，未证明对任意输入的完备性。','3. 缓存保存实际回放通过的后续序列，并保留静态张量引用防止对象ID复用。当前已测物理参数在单次运行内固定；改变参数须清空缓存并重新验证。未验证任意在线参数突变。','4. 构造原型的CPU开销较大。单个模型每实例耗时见CSV，包含独立成本/约束重评；不能套用旧神经网络推理耗时宣称加速。GPU也不能自动加速Python搜索与状态验证。','5. 以上是开发小样本。计时修复、4单前置检查、旧权重应分开归因；不得混入旧“4单只是构造目标”的结果表或旧单种子敏感性曲线。','6. 缓存/搜索失败时不得退回无检查返场或清空订单。没有证据的活跃车次应失败封闭；方案须经过独立完整审计后才可称有效。','', '## 下一步优先级','', '先优化证据搜索与重复状态回放开销，保留相同硬约束和独立审计；然后用有限的CPU开发预算复核SA/GA完整搜索，再冻结全部方法与公平计时边界，在独立共同确认集对比严格插入/SCIP等强基线。旧权重目前可用作起点，不立即租GPU或启动全量重训。仅当统一协议后的较大开发结果显示学习不足时，再设计对称训练预算。','', '正式实验未完成，论文尚不能根据本原型宣称优于强基线；当前工作解决的是合法构造与旧权重复用的开发验证。','', '## 文件','', '- admission.py：有限后续搜索、真实状态验证、缓存与硬动作过滤。','- validate_admission.py、validation_v1/：基础验证。','- eval_admission.py、dev4_v1/、followup_dev4_v1/：六权重完整逐例结果。','- FOLLOWUP_PLAN.json、followup_dev4_seed660611.pt：开发补测冻结记录。','- check_baselines.py、baseline_entry_v1/：SA/GA入口实测。','- development_results.csv、SUMMARY.json：描述统计与耗时。']
 (P/'REVIEW.md').write_text('\n'.join(lines)+'\n')
 status_path=ROOT/'experiments/min_dispatch_hard_20261106/ACTIVE_STATUS.json';status=json.loads(status_path.read_text());status.update(status='hard4_admission_prototype_validated_on_8_development_instances',shared_admission_complete='bounded prototype implemented and tested; not universal completeness proof',formal_comparison_complete=False,latest_evidence='../hard4_admission_20261106/REVIEW.md',next_required='optimize CPU overhead, then bounded full baseline searches and frozen independent comparison; no immediate GPU training')
 status_path.write_text(json.dumps(status,indent=2))
if __name__=='__main__':main()
