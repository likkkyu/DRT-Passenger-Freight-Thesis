from pathlib import Path
import csv,json,hashlib
import matplotlib
from decimal import Decimal, ROUND_HALF_UP
import numpy
HERE=Path(__file__).resolve().parent
with (HERE/'cell_summary.csv').open(encoding='utf-8-sig') as f:summ=list(csv.DictReader(f))
with (HERE/'paired_contrasts.csv').open(encoding='utf-8-sig') as f:contrasts=list(csv.DictReader(f))
with (HERE/'lns_gain_contrasts.csv').open(encoding='utf-8-sig') as f:gains=list(csv.DictReader(f))
def cell(ratio,cap,method,phase,metric):
 return float(next(r['estimate'] for r in summ if int(r['ratio'])==ratio and int(r['cap'])==cap and r['method']==method and r['phase']==phase and r['metric']==metric))
def fmt(x):return str(Decimal(str(round(float(x),9))).quantize(Decimal('0.001'), rounding=ROUND_HALF_UP))
lines=['# N50静态敏感性补充分析','',
'2026年12月2日。根据已归档逐方案结果完成三项补充分析，统计对象为固定检查点及固定搜索配置下的场景响应。',
'', '**实验条件与统计单位**','',
'每场景50个客货订单，每趟至少完成4单。13个参数组合，每档使用32个共同实例种子。三个冻结神经模型各给出一份初解，严格插入提供传统初解，每份初解追加0.5秒LNS。原归档共3328份初解及改进后方案。本次读取这些结果计算统计量、区间并绘图。',
'', '| 因素 | 水平 | 保持的条件 |', '|---|---|---|',
'| 派遣上限 | 6、7、8、9、10、11、12趟 | 乘客生成概率60%，各档订单文件逐字节相同 |',
'| 乘客生成概率 | 30%、40%、50%、60%、70%、80%、90% | 派遣上限9趟，复用种子和取件位置；其余类型相关字段随生成规则变化 |',
'', '派遣上限指独立场站出发—返场路线数。9趟来自原始ceil(50/6)设置；12趟也是50单、每趟至少4单下能够实际启用的最大整数趟数。两个切片共享60%/9趟基准。',
'', '**1. 初解与改进后结果对照**','',
'神经组先在每个场景内对三个固定检查点的完成量求均值，再跨32个场景平均。总服务率为完成订单数除以50。客货分类服务率分别以该类总请求数为分母，采用各场景计数之和的比值。',
'', '| 参数设置 | 神经初解总服务率 | 神经＋0.5秒LNS | 插入＋0.5秒LNS |', '|---|---:|---:|---:|']
for ratio,cap,label in [(60,6,'60% / 6趟'),(60,9,'60% / 9趟'),(60,12,'60% / 12趟'),(30,9,'30% / 9趟'),(90,9,'90% / 9趟')]:
 vals=[cell(ratio,cap,m,p,'service_rate') for m,p in [('neural','raw'),('neural','hybrid'),('insertion','hybrid')]]
 lines.append('| '+label+' | '+' | '.join(fmt(v)+'%' for v in vals)+' |')
lines += ['', '乘客生成概率由30%增至90%时，神经初解服务率下降3.750个百分点，追加LNS后下降1.146个百分点。LNS增益在两个端点间相差+2.604个百分点，95%配对区间[1.750, 3.438]，该交互为探索性点态分析。结果支持在这批固定模型与场景中，改进阶段缓解了需求构成变化的影响。',
'', '在6趟紧预算下，神经组合总服务率为77.063%，插入组合为90.188%。构造方法在资源紧张条件下的差距，应与改进带来的收益一并呈现。',
'',
'0.5秒是追加搜索预算。神经与插入的初解构造耗时不同，各管线总耗时随之变化，质量—总时间比较应结合独立的同CPU等总预算实验。',
'', '![初解与限时改进](figures/01_construction_and_improvement.png)',
'', '**2. 实际派遣量与预算触顶率**','',
'触顶指归档方案的实际派遣趟数恰好等于允许上限。神经组先在场景内对三个检查点的0/1触顶值平均，再跨场景汇总。因此它等于96个检查点—场景方案的总体触顶比例，独立重采样单位仍为32个场景。',
'', '| 神经＋0.5秒LNS | 实际平均派遣 | 预算触顶率 | 总服务率 |', '|---|---:|---:|---:|']
for cap in [6,9,12]:
 vals=[cell(60,cap,'neural','hybrid',m) for m in ['dispatches','cap_hit','service_rate']]
 lines.append(f'| 上限{cap}趟 | {fmt(vals[0])}趟 | {fmt(vals[1])}% | {fmt(vals[2])}% |')
lines += ['', '预算6→9趟时，实际派遣增加2.208趟，95%配对区间[2.094, 2.323]，服务率同步提高。预算9→12趟时，实际派遣减少0.146趟，区间[−0.219, −0.073]，服务率仍提高0.438个百分点。后者反映该限时算法在扩大可行域后重新组合路线的结果。',
'', '触顶率描述返回方案是否用满上限；触顶率为0本身不足以证明这一上限对算法搜索或全局最优解完全无影响。较宽预算下的实际少派车，也不构成经营最优预算的识别。',
'', '![派遣与预算触顶](figures/02_dispatch_and_cap_hit.png)',
'', '**3. 三个关键变化的配对差值区间**','',
'本轮在原始探索结果基础上指定以下三项重点比较。每次bootstrap共同抽取32个实例种子，保留各参数档、方法与阶段的配对关系；三个检查点始终作为固定模型在场景内汇总。使用100000次重采样，随机种子20261202。',
'', '除95%点态区间外，为神经组合总服务率的三项重点差值列出Bonferroni边际98.333%区间，即每项两侧尾概率为0.05/(2×3)。该校正针对本轮三项比较，bootstrap覆盖率为近似；历史探索中的参数选择不在此校正范围内。其他方法、资源指标及LNS增益差异为探索性95%点态区间。',
'', '| 神经＋0.5秒LNS比较 | 差值/百分点 | 95%配对区间 | 98.333%校正区间 | 场景正/零/负差值 |', '|---|---:|---|---|---|']
for r in contrasts:
 if r['primary_family']=='True':
  lines.append(f"| {r['label']} | {fmt(r['difference'])} | [{fmt(r['ci95_low'])}, {fmt(r['ci95_high'])}] | [{fmt(r['bonferroni_low'])}, {fmt(r['bonferroni_high'])}] | {r['positive_scenarios']}/{r['zero_scenarios']}/{r['negative_scenarios']} |")
lines += ['', '三项重点比较的点态区间和校正区间均未跨零。6→9趟的增量为22.000个百分点，9→12趟为0.438个百分点，显示较宽预算后的边际服务增益明显变小。30%→90%的需求构成变化仍伴随组合服务率下降。',
'', '![配对服务率差](figures/03_paired_effects.png)',
'', '**可用于论文或汇报的结果表述**','',
'> 在32个N50共同场景和三个冻结神经检查点下，神经构造追加0.5秒LNS后，派遣上限由6趟增至9趟使总服务率提高22.000个百分点（95%配对区间[20.938, 23.063]）；由9趟增至12趟仍提高0.438个百分点（[0.208, 0.708]），平均实际派遣减少0.146趟。固定最多9趟时，乘客生成概率由30%增至90%使组合服务率下降1.146个百分点（[−1.750, −0.500]），其降幅小于神经初解的3.750个百分点。三项组合服务率重点比较在本轮Bonferroni校正区间下保持相同方向。',
'', '**解释范围**','',
'- 结果刻画N50与这些固定检查点下的策略响应。区间主要反映场景抽样变化，训练总体和单次限时搜索的波动尚未全面纳入。',
'- 乘客比例轴改变类型相关载荷、送达位置和时间窗分布，因此估计需求构成的综合响应。',
'- 两个单因素切片分别固定另一因素；本次没有估计乘客比例与派遣预算的交互。',
'- 使用离散观测档位及直线连线，没有插值点或平滑拟合。',
'', '**数据、代码与复核**','',
'原始结果为../grid_formal_20261123/analysis/instance_results.csv。analyze.py核对原始SHA-256、3328行唯一性、订单计数守恒、派遣上限及各预算档订单文件一致性。全部重新计算的均值与原summary.csv逐项一致，容差1e−9。新增区间采用新的重采样次数和随机种子，端点精度可与旧图略有差异。',
'', '- [逐场景汇总](scenario_aggregates.csv)', '- [全部参数档统计](cell_summary.csv)', '- [全部配对比较](paired_contrasts.csv)', '- [逐场景配对差值](scenario_paired_differences.csv)', '- [LNS逐档增益](lns_improvements.csv)', '- [LNS增益差异](lns_gain_contrasts.csv)', '- [分析与验证清单](analysis_manifest.json)', '- [计算脚本](analyze.py)', '- [绘图脚本](plot.py)',
'', '运行环境与软件版本记录在analysis_manifest.json；全部图提供PNG、PDF和SVG。图形使用蓝色、橙色、灰色并辅以不同点型和线型。',
'', '统计报告和图形核查使用nature-statistics、scientific-visualization技能。工具流程来源记录为 Kassis T, Agarwal V, He Y, Patel D, Brueckner AM (2026). Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents. https://doi.org/10.48550/arXiv.2609.00065 。该引用记录工具使用，实验统计结论来自本项目归档数据。', '']
(HERE/'RESULTS.md').write_text('\n'.join(lines),encoding='utf-8')
manifest=json.loads((HERE/'analysis_manifest.json').read_text());manifest['software']['matplotlib']=matplotlib.__version__
manifest['output_sha256']={str(p.relative_to(HERE)):hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.glob('*.csv')}
manifest['script_sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [HERE/'analyze.py',HERE/'plot.py',HERE/'write_report.py']}
(HERE/'analysis_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
print('Wrote RESULTS.md')
