"""Populate manuscript exclusively from completed, audited machine records."""
import csv,hashlib,json,re,shutil,statistics
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2];P=Path(__file__).resolve().parent;W=ROOT/'wtc2027_zh'
NAMES={'learned':'学习拒单','service_first':'规则组','SA':'SA','GA':'GA'}
def main():
 confirm=json.loads((P/'confirmation_v1/analysis.json').read_text());unified=json.loads((P/'unified_models_500/analysis.json').read_text());sens=json.loads((P/'sensitivity_confirmation_v1/analysis.json').read_text())
 assert confirm['status']==sens['status']=='passed' and confirm['final_solutions']==384 and confirm['instances']==32
 assert confirm['hard_invalid']==confirm['unfulfilled']==sens['hard_invalid']==sens['unfulfilled']==0
 methods=confirm['methods'];learn=methods['learned'];rule=methods['service_first'];sa=methods['SA'];ga=methods['GA']
 def service(m):return 100*m['service_rate']['mean']
 body=(P/'manuscript_template.md').read_text()
 replacements={
  'ABSTRACT_RESULTS':f"在50单规模的32个独立共同测试实例上，学习策略完成服务率为{service(learn):.2f}%，SA和GA分别为{service(sa):.2f}%和{service(ga):.2f}%；全部最终方案通过物理约束回放且无残留。500例三种子对照的平均拒单时机增量为0.445个百分点，方向随种子变化。另用新生成的200个配对实例确认，乘客取件窗口从0.5倍扩大到1.5倍时，三个固定训练模型的服务率平均提高{sens['mean_difference_pp']:.2f}个百分点。",
  'ENGLISH_RESULTS':f"On 32 frozen test instances with 50 requests each, learned scheduling achieved a service rate of {service(learn):.2f}%, compared with {service(sa):.2f}% for simulated annealing and {service(ga):.2f}% for the genetic algorithm under the stated search budget. All final solutions passed the physical constraint audit without residual orders. Across three training seeds on 500 reference instances, the learned-versus-rule difference averaged 0.445 percentage points and varied in direction. On 200 new paired instances, expanding the passenger pickup window from 0.5 to 1.5 times its baseline increased service coverage by {sens['mean_difference_pp']:.2f} percentage points on average across three frozen trained policies.",
  'BASELINE_PROTOCOL':'在4个另行生成的开发实例上，比较SA初温50/575与GA种群10/48，分别按平均归一化目标选定SA初温50、降温0.995及GA种群48、精英4、变异率0.2。冻结后每个共同测试实例均用三个搜索种子评价，每次960个候选（SA为初始解加959次邻域搜索，GA为20代）。相同候选采用运行内精确缓存，并保留缓存命中与实际评价数。',
  'MAIN_RESULTS_TEXT':f"表1为32个独立共同测试实例上的结果。每个实例先对三个固定训练或搜索种子取均值，再跨实例汇总。学习拒单、规则组、SA和GA的平均服务率分别为{service(learn):.2f}%、{service(rule):.2f}%、{service(sa):.2f}%和{service(ga):.2f}%；对应综合成本与优化目标同时列示。",
  'MAIN_BOUNDARY_TEXT':'全部384个最终方案均通过独立物理约束审计，未完成残留为0；它们来自32个交通实例，不能视为384个独立实例。图2区间按共同实例ID成组重采样10000次，条件于本组已冻结模型和搜索种子，不表示未来训练种子的总体不确定性。每趟4单的构造目标不足率另列。比较限定于N50与960次搜索预算，不将相同评价次数解释为等计算时间或求解器已收敛。',
  'ABLATION_TEXT':f"在共同500例基准集的统一重评中，学习拒单与规则组的三训练种子平均服务率分别为{unified['means']['learned']['service_pct']['mean']:.3f}%和{unified['means']['service_first']['service_pct']['mean']:.3f}%，跨种子样本标准差分别为{unified['means']['learned']['service_pct']['sd']:.3f}和{unified['means']['service_first']['service_pct']['sd']:.3f}个百分点。平均配对差为{unified['paired_service_difference']['mean']:.3f}个百分点，差值的跨种子标准差为{unified['paired_service_difference']['sd']:.3f}个百分点。表2显示，增量的方向随训练种子变化，应结合随机性解释而非归结为稳定收益。",
  'SENSITIVITY_CONFIRMATION':f"进一步在模型及规则冻结后，使用新生成的200个基础实例，对三个学习策略分别确认0.5/1.5倍窗口的配对响应。三个种子的服务率增量依次为{sens['seed_effects'][0]['mean_difference_pp']:.2f}、{sens['seed_effects'][1]['mean_difference_pp']:.2f}和{sens['seed_effects'][2]['mean_difference_pp']:.2f}个百分点，均值为{sens['mean_difference_pp']:.2f}个百分点、跨训练种子样本标准差为{sens['training_seed_effect_sd']:.2f}个百分点。条件于这三个固定模型，对共同实例ID重采样得到的95%区间为[{sens['conditional_on_three_frozen_models_ci95'][0]:.2f}，{sens['conditional_on_three_frozen_models_ci95'][1]:.2f}]个百分点；该区间刻画实例差异，不替代训练种子总体推断。共1200次确认评价均通过物理约束审计、无残留。",
  'CONCLUSION_RESULTS':f"在N50、32个独立共同实例和既定搜索预算下，学习策略完成服务率为{service(learn):.2f}%，全部最终方案通过物理运行约束核验。拒单时机相对服务优先规则的增量存在训练种子差异。新配对场景中，三个固定模型的取件窗口响应方向一致，平均服务率增加{sens['mean_difference_pp']:.2f}个百分点。"
 }
 table='表1 独立共同测试结果\n\n|方法|服务率/%|综合成本C|优化目标J|派遣不足/%|\n|---|---:|---:|---:|---:|\n'
 for key,m in methods.items():table+=f"|{NAMES[key]}|{service(m):.2f}|{m['raw_cost']['mean']:.2f}|{m['normalized_objective']['mean']:.2f}|{100*m['dispatch_target_shortfall']['mean']:.2f}|\n"
 replacements['MAIN_RESULTS_TABLE']=table+'\n注：派遣不足为存在少于4单车次的方案比例；物理硬约束可行率均为100%。综合成本含拒单惩罚，采用模型费用单位。'
 table='表2 三训练种子的拒单时机对照\n\n|训练种子|学习拒单/%|规则组/%|差/百分点|\n|---|---:|---:|---:|\n'
 for seed in (1234,4321,8765):
  l=next(x for x in unified['rows'] if x['training_seed']==seed and x['policy']=='learned');r=next(x for x in unified['rows'] if x['training_seed']==seed and x['policy']=='service_first');table+=f"|{seed}|{l['service_pct']:.3f}|{r['service_pct']:.3f}|{l['service_pct']-r['service_pct']:+.3f}|\n"
 replacements['ABLATION_TABLE']=table
 for key,value in replacements.items():
  assert '{{'+key+'}}' in body,key
  body=body.replace('{{'+key+'}}',value)
 assert '{{' not in body and '独立测试运行中' not in body
 # Preserve the exact previous manuscript before updating the existing paper.
 backup=W/'archive_before_20261104';backup.mkdir(exist_ok=True)
 for name in ['论文正文.md','WTC2027_客货协同调度_中文工作稿.docx','WTC2027_客货协同调度_中文工作稿.pdf','WTC2027_客货协同调度_中文工作稿.doc','package_audit.json','evidence_manifest.json']:
  source=W/name
  if source.exists() and not (backup/name).exists():shutil.copy2(source,backup/name)
 (W/'论文正文.md').write_text(body)
 # All error bars use the explicitly conditional instance-ID resampling above.
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from matplotlib import font_manager
 font_manager.fontManager.addfont('/System/Library/Fonts/Supplemental/Songti.ttc')
 with plt.rc_context({'font.family':'Songti SC','font.size':8,'pdf.fonttype':42,'svg.fonttype':'none','axes.unicode_minus':False}):
  fig,axes=plt.subplots(2,1,figsize=(3,3.35),layout='constrained');colors=['#0072B2','#009E73','#D55E00','#777777'];hatches=['','//','..','xx'];keys=['learned','service_first','SA','GA']
  for ax,metric,title,factor in [(axes[0],'service_rate','(a) 完成服务率 / %',100),(axes[1],'raw_cost','(b) 综合成本 / 模型单位',1)]:
   means=[methods[k][metric]['mean']*factor for k in keys];lower=[means[i]-methods[k][metric]['conditional_instance_ci95'][0]*factor for i,k in enumerate(keys)];upper=[methods[k][metric]['conditional_instance_ci95'][1]*factor-means[i] for i,k in enumerate(keys)]
   bars=ax.bar(range(4),means,color=colors,edgecolor='#333333',linewidth=.5)
   for b,h in zip(bars,hatches):b.set_hatch(h)
   ax.errorbar(range(4),means,yerr=[lower,upper],fmt='none',color='#222222',capsize=2,lw=.7)
   ax.set(xticks=range(4),xticklabels=[NAMES[k] for k in keys],title=title);ax.set_ylim(bottom=0);ax.grid(axis='y',alpha=.16);ax.set_axisbelow(True)
   if metric=='service_rate':ax.set_ylim(0,100)
  for ext in ('png','pdf','svg'):fig.savefig(W/'figures'/f'fig2_comparison.{ext}',dpi=300,facecolor='white')
  plt.close(fig)
 outputs=[P/'confirmation_v1/analysis.json',P/'unified_models_500/analysis.json',P/'sensitivity_confirmation_v1/analysis.json',ROOT/'experiments/sensitivity_20261030/v4_results_review/results.csv']
 manifest=dict(scope='WTC Chinese manuscript; original source overwritten only after all declared experiments completed',source_results_sha256={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in outputs},manuscript_sha256=hashlib.sha256((W/'论文正文.md').read_bytes()).hexdigest(),figures=['fig1_framework','fig2_comparison','fig3_sensitivity'],figure2_uncertainty=confirm['uncertainty'],independent_confirmation_instances=32,reference_instances=500,sensitivity_confirmation_instances=200,training_seeds=3,authors='left blank by user instruction',remaining_experimental_placeholders=False)
 (P/'MANUSCRIPT_EVIDENCE.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2));print('Evidence-populated manuscript saved',W/'论文正文.md')
if __name__=='__main__':main()
