from pathlib import Path
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from copy import deepcopy as cp
from docx.shared import Pt,Cm
from docx.oxml.ns import qn
import csv,hashlib
g=Path(__file__).resolve().parent;d=g.parents[1]/'deliverables/学位论文_20261209'
w=Path('/tmp/ky_thesis13');w.mkdir(exist_ok=True)
src=next(d.glob('李*跨日*docx'))
assert hashlib.sha256(src.read_bytes()).hexdigest()=='0f856e99ac48bad1a17be4f9d8a3e29b3383f8fa867a0d5c065ea09733a38527'
doc=Document(src);p=doc.paragraphs
def change(i,t):
 assert len(p[i].runs)==1 and not p[i]._p.xpath('.//w:instrText|.//m:oMath|.//w:drawing'),i
 p[i].runs[0].text=t
def insert(i,t,style=273):
 a=cp(p[style]._p);p[i]._p.addprevious(a)
 assert not a.xpath('.//w:instrText|.//m:oMath|.//w:drawing|.//w:sectPr|.//w:bookmarkStart')
 q=Paragraph(a,doc._body);assert len(q.runs)==1;q.runs[0].text=t
 q.paragraph_format.widow_control=True
 return q
def title(i,t):
 q=insert(i,t,274);q.paragraph_format.keep_with_next=True
 return q
def cap(i,t):
 q=insert(i,t);q.alignment=1;m=q.paragraph_format
 m.first_line_indent=Pt(0);m.line_spacing=Pt(21)
 q.runs[0].font.size=Pt(10.5);q.runs[0].bold=True
 return q
change(38,'平峰时段保留发车机会有助于满足预约出行需求。需求响应式公交若利用这些车次配送货物，绕行和装卸可能延误乘客出行或占用下一趟车的周转时间。本文考察客运服务约束下车辆能承运多少货物、发车后调整路线能增加多少服务，以及交通波动下的履约风险与经营收支。')
change(39,'建立客货分舱、带时间窗的取送模型。在深圳路网半合成场景中，固定已接客单及其所属车次，逐步收紧上车、在途及出入场时间限制。在合成场景中固定初始路线和请求流，按订单编号比较整趟锁定、保序插入与有界重排的全天服务结果。以出租车行程标定行驶时间，在相同交通扰动下配对评价客运计划和承货规则。')

change(41,'标定路时后，在确认预约前重编客运计划，纯客车次超时率由 22.20% 降至 6.49%。在重编计划中保序承货，预留 10 分钟返场时间使超时率从 12.59% 降至 6.94%，每次回放的取送双窗达标货量从 1.701 笔降至 0.903 笔，客运综合达标率仍比仅载客低 0.93 个百分点。按每笔 8 元计，相对仅载客，闭场前交付即付费和双窗达标才付费的平均增量收支分别为 0.668 元和 −0.465 元。运营者应先核定客运承诺与车辆周转所需时间，再按配送验收条件判断承货能否增收。')




change(109,'即使同一趟车按时接送了全部乘客，提前出场也可能占用上一趟车的周转时间，推迟返场则可能影响下一趟预约。因此，本文将乘客实际经历的时间变化与车辆占用时间的变化分别计量，为排班和接单提供依据。')
change(111,'出车前，既有客运车次还能承运多少货物？以仅载客路线为参照，分别限制上车延后、在途增加及车辆出入场时刻，辨认原排班内可以完成的配送。再放开车次和站序限制，追踪新增车次接替的任务。评价共享与分运的里程和用电差异时，两种运输方式承担相同的客货任务。')
change(131,'在同一趟车内完成取送，可能需要司机提前出场，也可能只用到车辆原有的等候时间。即使两种方案服务的客单、货单完全相同，下一趟可以发车的时刻仍可能不同。为识别这些差异，本文先按车次编号分解货量，再核对承货前后的出场时刻、途中等候和返场时刻。')
change(145,'Li 等研究给定乘客分配和站序下的插单，He 等将车次组织也纳入联合决策。两类研究对可调整资源的界定不同。评价平峰公交的既有运力，还需在车次数量相同的情况下区分两种来源，即利用途中等候和延长车辆占用时间。第四章据此分别固定客运任务、车次归属和出入场时限，核对各项限制下能够完成的货单。')
change(146,'Fehn 等关注途中办理包裹业务的机会，Bosse 等考虑为后续客运预留运力。第五章逐单核对在途接入的请求原本能否在返场后获得服务，区分服务时点转移和全天服务净增。Bomboi 等区分单站与整条路线的可靠性。第六章进一步以同一客运计划为参照，逐项检验首次上车承诺、货物取送时间窗和车辆返场，将履约结果与运费结算相联系。')
change(152,'静态批次中的一条活动路线占用一个车次名额。固定名额仍允许改变出入场时刻。若车辆已有其他排班，还须固定本趟出场时刻并限制最迟返场时刻。全天动态运行则按实体车辆记账，车辆返场并完成周转后才可再次派遣。因此，静态活动路线数与全天所需车辆数应分别统计。')
change(245,'固定车次实验保留乘客归属与站序，选择新增牵引用电最少的可行位置。表4-9另将上车延后和额外在途限额同时设为 0 或 5 分钟。固定出场时，以原车次离场时刻代替式（3-4）的计算值，其余时刻按式（3-5）递推。限制返场时，增加原计划返场时刻这一上界。联合编排则允许改派乘客和增开车次。')
p[310].runs[1].text='保持原车次时，保序与重排分别得到 124 和 123 笔货单。保序路线仍属于允许重排的可行集合，两组相差一单反映给定搜索预算下找到的路线质量。'
title(325,'4.5.5　乘客时间与车辆排班的联合约束').paragraph_format.page_break_before=False
def add(t):return insert(325,t)
add('表4-1中，上车延后限额为 5 分钟时，32 个场景共完成 128 笔货单。但在 958 笔客单中，37 笔的在途时间较仅载客增加超过 5 分钟，最大增幅为 28.68 分钟。若同时将上车延后和额外在途时间限制在 5 分钟内，108 笔货单仍可承运，20 笔退出，另有 12 笔获得服务，合计完成 120 笔。')
add('为检验原排班内的承货能力，沿用表4-1的取件期限顺序与最低增量用电规则。两项客运限额均取 0 或均取 5 分钟。各档依次比较按首站时间窗安排出场、固定原出场时刻、固定原出场且不晚于原计划返场。每组均从同一仅载客计划重新插单，保留全部 171 趟车、客单归属与站序。')
add('表4-9中，完成量按闭场前送达统计。达标货单还须按时开始取件，并在送件时间窗上界前到达，核验容差为 0.006 分钟。同行货单按表4-8的标准另计。提前出场和推迟返场可能发生在同一趟车。各组独立插单，收紧限额后保留的货单可能发生替换。')
cap(325,'表4-9　两项客运限额及车辆出入场约束下的配送结果（32 个场景合计）').paragraph_format.keep_with_next=True
v={(int(a['lim']),a['mode']):a for a in csv.DictReader((g/'totals.csv').open())}
rows=[['两项限额\n（分钟）','出入场条件','完成／达标\n（笔）','同行货单\n（笔）','提前出场\n（趟）','推迟返场\n（趟）']]
for j in [0,5]:
 for k,name in [('free','按首站定出场'),('start','固定出场'),('both','固定出场、返场不延后')]:
  z=v[j,k]
  rows.append([str(j),name,z['cargo']+'／'+z['ontime']]+[z[m] for m in ['overlap','early','late']])
tbl=Table(cp(doc.tables[41]._tbl),doc._body);p[325]._p.addprevious(tbl._tbl)
while len(tbl.rows)<len(rows):tbl.rows[-1]._tr.addprevious(cp(tbl.rows[-2]._tr))
for col,width in zip(tbl.columns,[2.0,4.7,2.8,2.1,2.2,2.2]):
 col.width=Cm(width)
 for c in col.cells:c.width=col.width
for j,row in enumerate(rows):
 for cell,s in zip(tbl.rows[j].cells,row):
  a=cell.paragraphs[0];a.runs[0].text=s;a.paragraph_format.keep_with_next=j!=6
  a.runs[0].font.size=Pt(10)
add('两项限额均为零时，958 笔客单的上车时刻与在途时长均未改变。按首站安排出场可承运 78 笔，其中 64 笔取送达标。此时 19 趟提前出场，40 趟推迟返场，最大改变量分别为 64.19 和 79.28 分钟。固定出场后仍可承运 71 笔，再要求返场不延后，货量减至 14 笔。各组仍满足 180 分钟单趟上限。')
add('固定出场后再限制返场时刻，两项客运限额均为零和均为 5 分钟时，每场景货量分别减少 1.781 和 2.906 笔，95% 配对区间分别为［1.313，2.281］和［2.313，3.500］笔。分别有 28 和 29 个场景货量下降。两档中，限制返场对货量的影响均大于单独固定出场。')
title(325,'4.5.6　利用原计划等候时间完成取送').paragraph_format.page_break_before=False
add('两项限额均为零且出场固定、返场不延后时，32 个场景中有 10 个可以承货。14 笔货单中，12 笔与乘客分段承运，2 笔在行驶中与乘客同行。车辆合计多行驶 124.69 公里，按每小时 25 公里折算为 299.26 分钟。取送作业共需 84 分钟，二者之和与全程减少的 383.26 分钟等候时间相等。')
add('图4-2取场景 71 的第 5 趟车。车辆在客单 24 上车后取货单 35，在客单 40 下车后送达该货单。两次作业分别利用了原路线中等待客单 40 和客单 3 上车的时间。图中两组横轴各从前一客运站作业结束起算，虚线标记下一位乘客的原定上车时刻。')
q=add('');q.alignment=1;q.paragraph_format.first_line_indent=Pt(0);q.paragraph_format.keep_with_next=True;q.paragraph_format.line_spacing=1.0
q.add_run().add_picture(str(g/'wait.png'),width=Cm(15.35))
cap(325,'图4-2　场景 71 中货单 35 对两段客运等候时间的利用')
add('取件前后，等候时间由 22.75 分钟缩短至 3.96 分钟。送件前后，等候时间由 13.65 分钟缩短至 8.18 分钟。两段合计少等 24.26 分钟，正好容纳新增的 18.26 分钟行驶和 6 分钟作业。全趟里程从 31.39 增至 39.00 公里，出场和返场时刻均未改变。')
add('乘客在车时仍经历了绕行。时长相同并不意味着体验相同，取件后的等候缩短也使车辆更难吸收后续延误。')
change(326,'仅限制上车不推迟，平均在途时间仍增加 0.734 分钟。两项时间均不得增加时，按首站安排出场可完成 78 笔，其中 64 笔取送达标。固定出场且返场不延后时，完成的 14 笔均达标。')
change(327,'等预算保序试验中，原车次承运的 124 笔中有 98 笔与乘客同行。允许增开后，新增车次承担 542 笔。另在固定任务下，相比分运，里程和估算牵引用电分别减少 5.99% 和 5.94%，客单平均在途增加 0.858 分钟。')
change(328,'以上货单在出场前已知。第五章考察货单和客单陆续到达后，车辆还能接纳多少新任务。')
change(431,'保序插入较整趟锁定多完成 133 笔动态订单，其中 56 笔为货单。重排再增 24 笔，货单仅净增 5 笔。若将首次上车延后上限设为 5 分钟，五次重复中重排较保序每场景平均多完成 0.613 笔，其中货单 0.275 笔。保护重排约四分之一的决策轮次耗时超过 50 毫秒。按试插次数设限时，增量还受车辆检查次序影响。')
change(683,p[683].text.replace('仅载客。 外部','仅载客。外部'))
change(40,'在 32 个道路场景中，保留 171 趟客运车次和乘客站序，按取件期限依次插单。要求上车不得推迟、在途时间不得增加时，允许调整出入场时刻可完成 78 笔货单。固定出场且返场不得延后时完成 14 笔，利用原有等候时间完成取送，里程仍增加 124.69 公里。在 32 个合成动态场景中，保序插入较整趟锁定净增 133 笔动态订单，其中货单 56 笔。重排再增 24 笔，其中货单仅 5 笔。')
change(687,'在 32 个深圳道路场景中，仅载客计划服务 958 笔客单。保留车次和站序，按取件期限插单，仅限制上车延后不超过 5 分钟时，完成 128 笔货单。再将额外在途时间限制在 5 分钟内，完成 120 笔。若同时固定出场且不推迟返场，完成 23 笔，其中 22 笔取送达标。两项客运时间均不得增加、固定出场且返场不延后时，仍可利用原有等候完成 14 笔，全部取送达标，代价是多行驶 124.69 公里。')
change(688,'允许增开车次会改变运力来源。等预算保序搜索中，原车次共承运 124 笔，其中 98 笔与乘客同行。允许增开后，584 笔货单中有 542 笔由新增车次承担，原车次的同行货单降至 35 笔。另在 128 个场景中固定客货任务，共享较分运平均节约里程 5.99%、估算牵引用电 5.94%，每笔客单在途时间平均增加 0.858 分钟。前一试验解释增开车次后货量来自哪里，后一试验衡量固定任务下的资源节约。')
change(690,'在 32 个合成场景中，保序插入使动态完成量从 290 笔增加到 423 笔。途中接入 163 笔的同时，场站组批完成量从 290 笔降到 260 笔，全天净增 133 笔，其中客单 77 笔、货单 56 笔。按同一请求编号核对，167 笔新获服务，另有 34 笔只在整趟锁定时完成。')
change(691,'进一步重排净增 19 笔客单、5 笔货单。货单每场景净增 0.156 笔，95% 配对区间为［−0.156，0.470］笔。仅遵守预约窗时，重排组首趟 298 笔客单中有 37 笔被推迟上车，最长达 29.945 分钟。将延后限制在首次确认后 5 分钟内，五次限时重复中，重排较保序每次仍多完成 19 至 20 笔动态请求。')
change(692,'在另一组固定客运任务且只有货单动态发布的道路场景中，采用重编计划后，重排较保序每次少完成 0.025 笔双窗达标货单，95% 配对区间为［−0.111，0.064］笔。重排有助于增加客货混合请求的服务总量，但上述两组证据都不足以确认其能稳定增加准时配送量。')
change(694,'行程时间波动会使乘客、货物和车辆在不同环节失约。在原车速设定的高扰动道路场景中，原车次承货使单趟超时率从 12.75% 升至 21.77%。保留 5 分钟返场时间后，超时率降至 14.70%。再增加 5 分钟，超时率进一步下降 1.44 个百分点，每次少完成 0.657 笔货单。')
change(695,'以同一交通复制中的仅载客车次为参照，预留 5 分钟时有 2.27% 的客单因承货额外延后超过 5 分钟。若以混载计划通知乘客的上车时刻为参照，延后超过 5 分钟的比例为 13.50%。前者衡量承货的增量影响，后者反映乘客依约出行面对的实际风险。')
change(696,'标定行程时间后，原计划不预留时间承货的超时率升至 41.91%，每次承货增量收支由增加 2.72 元转为减少 4.92 元。即使预留 5 分钟，超时率仍达 29.06%。在这一条件下，应先检验客运计划能否履约。')
change(697,'在确认预约前重编计划，仅载客车次的超时率从 22.20% 降至 6.49%。在出车前决定承货并预留 10 分钟时，重编承货方案比原计划仅载客每次平均改善收支 19.69 元。其中重编本身节省 18.50 元，按未取整值计算，承货增量为 1.18 元。')
change(698,'若货单在行车途中才发布，重编后的保序方案预留 10 分钟可将超时率从 12.59% 降到 6.94%，但每次双窗达标货量也从 1.701 笔减少到 0.903 笔。客运综合达标率仍比重编仅载客低 0.93 个百分点。示例运价为每笔 8 元时，按闭场前交付结算平均增加 0.668 元，按取送双窗达标结算平均减少 0.465 元。')
change(699,'当客货请求均动态到达时，保留时间还会减少后续乘客获得服务的机会。在高扰动合成场景中，将预计剩余行驶时间放大 5% 进行试插检查后，单趟超时率下降 5.85 个百分点，但每次少完成 0.694 笔客单和 0.302 笔达标货单。应同时考察已接订单的履约率和全部需求中实际获得服务的数量。')
change(700,'重编重排并预留 20 分钟时，超时率与重编仅载客相同，客运综合达标率仍低 0.41 个百分点。按交付结算，每次平均增加的 0.740 元只够抵偿约 4.99 元／车小时的额外时间成本。采用双窗结算时，增量收支的区间跨零。')
change(701,'在罗湖跨日路速压力检验中，采用两种参照期时，重编在各留出样本日均降低了纯客车次超时率。上述预留 20 分钟方案的平均交付增量收支分别为 −0.063 元和 0.725 元。重编对客运履约的改善方向较为一致，承货能否增收还受路时参照、验收条件和计时成本影响。')
title(703,'7.2.1　从客运承诺到实际交付的运力核算')
p[703].runs[0].text='第一，区分原车次承货、原排班内承货与新增车次配送。既有研究分别考察在给定客运安排中插入包裹以及联合编排车队任务。'
insert(704,'本文在保留乘客归属与站序的基础上进一步核对出入场时刻。逐段匹配在车乘客和货单，可以识别车辆分段利用和客货同行。复算原有等候时间，则能说明同一车次在何种条件下可吸收新增作业。')
change(704,'第二，按订单编号跟踪在途接入、场站组批和全天完成集合。对照两种调度权限，既记录新增服务和退出服务的请求，也记录同一请求在车次间的转移。这种核算能解释途中接单量为何高于全天服务净增量，以及重排带来的服务增量主要由哪类需求获得。')
insert(705,'第三，分别估计交通扰动下的客运履约损失和承货增量收支。对同一乘客保留首次上车承诺，核对其在承货和仅载客两种情况下的履约状态。再按实际交付及取送时窗核算可结算货量，分离客运重编节约和配送收入。')
title(705,'7.2.2　平峰公交承货的运营条件')
change(705,'编制计划时，应先根据已有预约和车辆接续任务确定可以动用的时间。若司机排班和下一趟发车时刻已锁定，宜从不提前出场、不推迟返场的车次中选择候选路线。若允许调整客运计划，应在确认预约前完成。重编方案有 163 笔计划上车时刻比原计划推迟超过 5 分钟，已通知的乘客可能需要另行协商。')
change(706,'途中接单时，应同时检查首次上车承诺、在途上限和最迟返场时刻。表6-25中，以训练场景合并客运达标率不得下降为条件，32 轮都选中仅载客。若允许下降 0.5 个百分点，仍有 9 个留出场景超出限额。上述限额仅供情景比较。平台可按线路、时段及预约记录复核受影响的乘客，并保留拒绝新增货单的选择。')
insert(707,'洽谈配送合同时，应先确认按件还是按取送任务计费、超窗能否结算，以及额外工时由谁承担。以重排预留 20 分钟为例，按表6-26四年平均费用折算，交付保本单价为 6.39 元／笔。若每新增车小时另付 10 元，门槛升至 9.64 元／笔。同样的示例运价 8 元在两种成本条件下会产生相反的接单判断。')
change(709,'本文在既有客运服务集合内评估共享效果，未估计减少班次后会流失多少乘客。若要判断承货能否支持平峰班次，应取得发车时刻、候车人数、未满足预约和分时运营成本，在同一需求下比较减班、维持纯客服务与维持班次并承货三种安排。还需调查乘客对途中绕行和原地等待的不同感受。')
change(756,p[756].text+' 表4-9与图4-2的程序位于 experiments/thesis_review_20261213。joint.py 复现表4-1并增加联合限额，shift.py 固定出入场条件，times.py 逐站复算。按场景配对重采样 20 000 次，种子 261213。')
change(756,p[756].text.replace('。 表4-9','。表4-9'))
change(44,'Off-peak demand-responsive buses can deliver freight, but detours and handling may delay passengers or the next departure. We examine freight capacity under passenger commitments, the net gains from en-route dispatch and the effects of traffic uncertainty on reliability and operating margins.')
change(45,'We model pickups and deliveries with separate passenger and freight compartments. In semi-synthetic scenarios on the Shenzhen road network, we fix passenger assignments and vary time constraints. For dynamic requests, we compare three policies under identical initial routes and request streams. We calibrate travel times using taxi trips and evaluate schedules under paired traffic disturbances.')

change(47,'Replanning before booking confirmation reduces passenger-only trip overruns from 22.20% to 6.49%. With order-preserving freight insertion, a ten-minute return buffer cuts overruns from 12.59% to 6.94%, but freight orders meeting both windows fall from 1.701 to 0.903 per run. Passenger service compliance remains 0.93 percentage points below the passenger-only baseline. At 8 yuan per order, the mean incremental balance per run is 0.668 yuan for delivery before closing and −0.465 yuan when both windows must be met. Freight acceptance should reflect passenger commitments, vehicle schedules and payment terms.')
change(40,p[40].text.replace('完成 78 笔货单。','完成 78 笔货单，其中 64 笔取送达标。').replace('完成 14 笔，利用原有等候时间完成取送，里程仍增加','利用原有等候完成 14 笔，全部达标，里程仍增加'))
change(46,'Across 32 road scenarios, we insert freight orders by pickup deadline on 171 trips without delaying passenger pickups or extending rides. Of 78 deliveries, 64 meet both freight time windows. With departures fixed and no later returns allowed, all 14 deliveries meet both windows. They use existing waiting time but add 124.69 km. Across 32 synthetic scenarios, order-preserving insertion serves 133 more requests than locking routes at departure, including 56 freight orders. Bounded resequencing adds 24 requests, only five of them freight orders.')
change(40,p[40].text.replace('固定出场且返场不得延后时利用原有等候完成','固定出场且返场不得延后时，利用原有等候完成'))
change(757,p[757].text.replace('利用同目录的 trip_audit.py','利用 revision_20261211 下的 trip_audit.py'))
file=w/'作者硕士学位论文_客运承诺与排班约束修订稿_20261213.docx'
doc.save(file)
print(len(doc.tables),len(doc.paragraphs))
