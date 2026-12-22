from pathlib import Path
from docx import Document
from docx.shared import Pt,Cm
from docx.table import Table
from docx.oxml import OxmlElement as E
from docx.oxml.ns import qn
from copy import deepcopy as cp
from decimal import Decimal,ROUND_HALF_UP
import csv,re,json,sys
F=Path(__file__).resolve().parent;D=F.parents[1]/'deliverables/学位论文_20261209'
tmp=Path('/tmp/degreeKY12');tmp.mkdir(exist_ok=True)
src=next(D.glob('李*六组*docx'));ref=next(D.glob('第六章规则*/02*docx'))
dest=tmp/'作者硕士学位论文_全篇复核与服务约束验证稿_20261212.docx'
d=Document(src);p=d.paragraphs;proto=d.tables[59]
def read(k):return list(csv.DictReader((F/k).open()))
def fmt(x,n=3):
 return str(Decimal(str(x)).quantize(Decimal(1).scaleb(-n),rounding=ROUND_HALF_UP)).replace('-','−')
def setp(i,t):
 assert len(p[i].runs)==1 and not p[i]._p.xpath('.//w:instrText|.//m:oMath|.//w:drawing'),i
 p[i].runs[0].text=t
def add(i,t,heading=False):
 q=p[i].insert_paragraph_before(t,style='Heading 3' if heading else 'Normal')
 m=q.paragraph_format;m.widow_control=True
 if heading:m.keep_with_next=True;m.page_break_before=True;m.first_line_indent=Pt(0)
 else:m.first_line_indent=Pt(24);m.line_spacing=Pt(25)
 return q
def figure(i,num,caption,width):
 q=add(i,'');q.alignment=1
 m=q.paragraph_format;m.first_line_indent=Pt(0);m.line_spacing=1.0;m.keep_with_next=True
 q.add_run().add_picture(str(F/f'fig{num}.png'),width=Cm(width))
 t=add(i,caption);t.alignment=1;t.paragraph_format.first_line_indent=Pt(0)
 t.paragraph_format.line_spacing=Pt(20);t.runs[0].font.size=Pt(10.5);t.runs[0].bold=True
def table(i,title,rows,widths):
 q=add(i,title);q.alignment=1;q.runs[0].bold=True
 q.paragraph_format.keep_with_next=True;q.paragraph_format.first_line_indent=Pt(0)
 b=Table(cp(proto._tbl),d._body);p[i]._p.addprevious(b._tbl)
 while len(b.rows)<len(rows):b.rows[-1]._tr.addprevious(cp(b.rows[-2]._tr))
 assert len(b.rows)==len(rows)
 for col,x in zip(b.columns,widths):
  col.width=Cm(x)
  for c in col.cells:c.width=Cm(x)
 for j,row in enumerate(rows):
  assert len(row)==5
  for c,v in zip(b.rows[j].cells,row):
   a=c.paragraphs[0];a.paragraph_format.keep_with_next=j+1<len(rows)
   a.runs[0].text=str(v);a.runs[0].font.size=Pt(10)
   for r in a.runs[1:]:r.text=''
 return b
# Reuse the approved title and retain unsigned signature spaces.
eng=p[15].insert_paragraph_before(p[6].text);eng.alignment=1
eng.paragraph_format.first_line_indent=Pt(0);eng.paragraph_format.line_spacing=Pt(15);eng.runs[0].font.size=Pt(11)
setp(37,'需求响应式公交在平峰时段可利用既有车次承运包裹，但绕行和装卸可能推迟乘客上车并影响车辆周转。本文研究客运承诺约束下的承货能力、途中调度带来的全天服务增量及交通波动下的履约风险。')
setp(38,'建立客货分舱取送模型，在深圳路网半合成场景中追踪货单的承运车次和客货同行路段。在合成场景中固定初始路线和请求流，比较整趟锁定、保序插入与有界重排。利用出租车行程标定路时，按相同交通扰动配对检验客运计划与接单规则。')
setp(39,'在 32 个道路场景中，固定乘客站序、允许上车延后 5 分钟时，171 趟既有车次承运 629 笔候选货单中的 124 笔，其中 98 笔与乘客同行。允许增开后，584 笔已交付货单中有 542 笔由新增车次承担。在 32 个合成场景中，保序插入较锁定每场景多完成 4.156 笔动态订单，进一步重排净增 0.750 笔。')
setp(40,'标定路时下，确认预约前重编使仅载客车次超时率由 22.20% 降至 6.49%。途中保序承货后，预留 10 分钟使超时率由 12.59% 降至 6.94%，每次达标货量由 1.701 笔降至 0.903 笔，客运综合达标率仍比仅载客低 0.93 个百分点。按每笔 8 元计，交付结算和双窗达标结算的平均增量收支分别为 0.668 元和 −0.465 元。运营者应根据乘客履约要求和计费条件确定接单范围。')
setp(43,'Off-peak demand-responsive buses can deliver parcels, but detours and handling may delay pickups and vehicle returns. We examine how passenger commitments constrain freight capacity, how en-route dispatch changes daily service, and how travel time variability affects reliability.')
setp(44,'We model separate passenger and freight compartments in a pickup and delivery problem. In semi-synthetic scenarios on the Shenzhen road network, we track which trips carry parcels and whether passengers travel with them. With initial routes and request streams held fixed in synthetic scenarios, we compare locked trips, order-preserving insertion and bounded resequencing. We calibrate travel times using taxi trips and evaluate schedules and acceptance rules under paired traffic disturbances.')
setp(45,'Across 32 road scenarios, 171 scheduled trips carried 124 of 629 candidate parcels under a fixed passenger stop sequence and a five-minute pickup delay allowance. Of these parcels, 98 shared at least one travel segment with passengers. When extra trips were permitted, they accounted for 542 of 584 deliveries. Across 32 synthetic scenarios, insertion completed 4.156 more dynamic requests per scenario than locking trips. Resequencing added a further 0.750.')
setp(46,'With calibrated travel times, replanning before booking confirmation reduced the passenger-only trip overrun rate from 22.20% to 6.49%. For en-route insertion, a ten-minute return buffer reduced overruns from 12.59% to 6.94% and on-time deliveries from 1.701 to 0.903 per run. Passenger compliance remained 0.93 percentage points below the passenger-only baseline. At 8 yuan per parcel, the mean incremental balance was 0.668 yuan when all deliveries before closing qualified for payment and −0.465 yuan when both time windows also applied. Acceptance rules should account for passenger commitments and payment terms.')
setp(117,'三个研究问题对应三种比较基准。第四章固定乘客集合，按原车次、新增车次及客货同行路段追踪货物。第五章固定请求流，允许车辆周转，按订单编号比较全天服务去向。第六章在相同交通扰动下核对承诺与实际服务的偏差，再将客运计划重编的节约与承货带来的收支变化分开。各章的场景、发车权限和基准不同，完成量只在同一对照内比较。')
p[140].paragraph_format.page_break_before=True
add(141,'表2-1按调度员可以改变的运营环节归纳第 2.2 至 2.4 节的代表性研究。最后一列列出本文在相应条件下采用的检验指标。')
table(141,'表2-1　客货运输相关研究的决策条件与本文检验指标',[
['代表性研究','研究对象','运营环节','关注的问题','本文检验指标'],
['Li 等','同车取送','客运安排给定后插单','既有站序下能否承货','原车次完成货量'],
['He 等','农村公交与配送','联合安排车次与路线','分舱容量与运输成本','新增车次货量与车公里'],
['Fehn 等','乘客与包裹拼乘','载客途中停靠','办理包裹业务的机会','同行里程与在途接单量'],
['Gaul 等','预约客运','滚动调整接载计划','维持已通知的安排','相对首次承诺的上车延后'],
['Bosse 等','动态客货运输','为客运保留运力','当前接单与后续需求','全天客货订单的增减'],
['Bomboi 等','随机路时下的车辆路径','评价到达可靠性','单站与全路线的差异','客单达标率与车次超时率']],[3.1,2.6,3.2,3.45,3.65])
setp(141,'既有研究对“可用运力”的判断取决于运营者手中有哪些调整权限。在 Li 等考察的既定客运安排下插入包裹，关心原车次还能否到达取送点。按照 He 等的车队联合编排思路，增加一趟配送也可以改善系统表现。即使两种方案交付量相同，对车辆投入的要求也可能不同。第四章固定乘客归属，分别放开站序调整和增开车次，并进一步识别货物与乘客实际同行的路段。')
setp(142,'在动态环境中，Fehn 等关注载客途中能否办理包裹业务，Bosse 等考察对后续客运需求的运力保留。第五章据此考察未在途中接入的同一请求能否由场站随后派车完成。在执行阶段，Bomboi 等区分单站和整条路线的可靠性。第六章据此分别检验首次上车承诺、货物取送时窗和车辆返场，并以同计划仅载客为参照，衡量承货增加的风险和取得的收入。')
setp(193,'已完成订单保留在承诺记录内，已取订单仅保留送点，已接未取订单保留完整取送对。即使剩余节点为空，仍须检验回程。随机交通下，试插按当前已知路时检查可行性，执行按实际路时推进。货单在闭场前办完送达作业计为交付，另要求取点按时开始服务且送点按时到达才计为双窗达标。送点迟到可在静态目标中计罚，在履约统计中仍记作未达标。')
setp(247,'表3-2中，成对插入的初解服务率为 97.56%，最近可行规则在追加搜索后达到 99.63%。构造器负责产生候选，完整回放判定可行性，搜索预算限制实际找到的方案。第四章固定已接乘客，报告给定算法和预算下的可实现货量。第五章还须继承已执行操作，第六章再以实际到达和返场时刻核验计划。')
# Physical overlap on nonzero travel arcs, not package count times route distance.
add(312,'4.5.4　同趟承货与客货同行路段',True)
add(312,'原客运车次完成配送可能有两种情形。第一种是客货在部分路段同时在车，第二种是先送完乘客再取件，或先送完货物再接客。两种情形均利用了原车次，但只有前者在行驶中同时占用两个舱位。为区分两种方式，按表4-6的终解逐站更新在车订单。')
add(312,'对每一笔由原车次完成的货单，若从取件后至送件前至少有一段正里程同时载有乘客，则计为同行货单。其余计入分段承运。同行里程按路段累加，同一路段有多笔货单时只计一次。分母为各组全部原车次里程，含出场和返场。')
table(312,'表4-8　原车次承货的时空重叠情况（32 个场景合计）',[
['发车与站序权限','原车次承货\n（笔）','同行货单\n（笔）','分段承运\n（笔）','同行里程\n占比（%）'],
['原车次保序',124,98,26,'13.33'],['原车次重排',123,94,29,'13.10'],['可增开保序',42,35,7,'5.65'],['可增开重排',42,35,7,'5.71']],[4,3,3,3,3])
add(312,'固定车次并保序时，98 笔货单与乘客至少同行一段，占原车次承货量的 79.0%。原车次共行驶 9 100.32 车公里，其中同行 1 212.65 车公里。货单只要有一段与乘客同行即计入前项，而后项只累加实际重合的路段，因而两种占比反映的利用程度不同。')
add(312,'允许增开且保序后，原车次的同行货单从 98 笔降至 35 笔，同行里程降至 491.26 车公里。新增派车扩大了车队的配送规模，同时减少了实际共用客运路段的货量。若考核目标是利用既有车次，应将新增车次投入单列。若关注分舱车辆在途利用，则还应核对同行里程。')
setp(313,'按取件截止时刻顺序插单，要求乘客上车均不延后时，每场景仍能完成 3.094 笔货单，但客单在途时间平均增加 0.734 分钟。允许上车延后 5 分钟后，货运完成量升至每场景 4.000 笔。保障接驳时刻和控制绕行时间需要分别核验。')
setp(315,'本章假定货单在出车前已知。车辆出发后，已走路段、在车订单及已确认的上车时刻限制了路线调整。第五章考察此时保序插入和有界重排还能增加多少服务。')
setp(314,'货舱从 6 单位增至 20 单位时，32 个场景合计仅多完成 1 笔货单。固定车次并保序的等预算试验中，124 笔货单中有 98 笔与乘客同行。允许增开后，542 笔货单由新增车次承担。另在 128 个场景中固定运输任务，共享较分运平均节约里程 5.99%、估算牵引用电 5.94%，每笔客单平均在途时间增加 0.858 分钟。')
add(312,'图4-1按场景配对比较两种保序方案。允许增开后，原车次同行里程占比在 30 个场景下降，1 个场景持平，1 个场景上升。表4-8按里程加权。').paragraph_format.keep_with_next=True
figure(312,4,'图4-1　保留乘客站序时增开车次对原车次同行里程占比的影响',14.8)
setp(362,'从保序插入转为有界重排，动态完成量再增加 0.750 单，95% 配对区间为［0.250，1.313］单。13 例增加、15 例持平、4 例减少。在途和场站完成量分别净增 16 笔与 8 笔。表5-1b进一步按订单类型核对两种策略的完成集合。')
table(363,'表5-1b　动态请求完成集合的变化（32 个场景合计，笔）',[
['策略变化','类型','新获服务','退出服务','净增完成'],
['锁定至保序','客单',97,20,77],['锁定至保序','货单',70,14,56],['保序至重排','客单',29,10,19],['保序至重排','货单',17,12,5]],[4.2,2.5,3.1,3.1,3.1])
add(363,'在 486 笔动态客单和 314 笔动态货单中，保序较锁定新完成 167 笔，另有 34 笔仅在锁定组完成。重排较保序新完成 17 笔货单，但有 12 笔货单仅在保序组完成，每场景净增 0.156 笔，95% 配对区间为［−0.156，0.470］笔。退出服务指同一请求在另一策略下未进入完成集合，不能据此认定平台撤销了已经确认的订单。')
setp(363,'以原先完成的货单为分母，锁定组的 121 笔中有 107 笔在保序组仍获服务，保留比例为 88.43%。保序组的 177 笔中有 165 笔在重排组仍获服务，保留比例为 93.22%。两次调整均增加了总量，受益的货主却并非完全相同。')
setp(413,'保序插入较整趟锁定每场景多完成 4.156 笔动态订单。重排较保序合计多完成 24 笔，其中 19 笔为客单。货单净增 5 笔，来自新增 17 笔与减少 12 笔的抵消。增加上车延后 5 分钟保护后，五次重复中重排每场景平均净增 0.613 单，其中货单净增 0.275 单。保护重排约四分之一的决策轮次耗时超过 50 毫秒。按试插次数设限时，增量还受车辆检查次序影响。')
# Preserve matched original tables, existing styles and references.
revised=Document(ref);assert len(revised.paragraphs)==30
for i,q in enumerate(revised.paragraphs,581):
 setp(i,q.text)
 if len(q.text)>48:p[i].paragraph_format.line_spacing=Pt(26)
add(412,'图5-1按原预约窗统计动态订单的增量分布。保序相对锁定在 31 个场景增加了完成量，中位数为 5 笔。重排相对保序的中位数为 0 笔，单个场景最多增加 7 笔。对多数场景而言，是否开放途中接单比是否进一步调整站序更能改变全天服务规模。')
figure(412,5,'图5-1　原预约窗下两次放宽调度权限的服务增量分布（各 32 个场景）',14.8)
setp(417,'一趟车即使完成全部交付，也可能超过 180 分钟的运行时限。车辆即使按时返场，乘客仍可能错过约定的上车时间。本章先在原路时设定下追踪交通扰动如何传递至乘客、货单和车次，再用深圳出租车行程检验路时假设。最后在固定客运任务下比较确认前重编和途中接货，核算预留返场时间能保住多少服务、放弃多少货量及其收支变化。')
add(611,'6.5.10　返场余量取值与结算条件的敏感性',True)
add(611,'为检验结果是否依赖于 10 分钟这一取值，在表6-19相同的 32 个场景和 30 次交通复制上，增加 5、15、20 分钟三档。四个承货组新增 11 520 次回放。每档均从各组对应的客运计划出发，重新逐单判断。原计划两组在五档下的超时率均超过 22%，以下集中讨论确认前已重编的车次。')
levels=[x for x in read('levels.csv') if x['arm'] in ('B2','B3')]
table(611,'表6-24　重编计划下的返场余量敏感性（每组每档 960 次）',[
['策略及余量\n（分钟）','达标货量\n（笔／次）','单趟超时率\n（%）','客运综合\n达标率（%）','增量收支（元／次）\n交付／双窗']]+[[r['arm']+'　'+r['reserve'],fmt(r['both']),fmt(r['over'],2),fmt(r['ok'],2),fmt(r['full'])+'／'+fmt(r['timely'])] for r in levels],[2.65,2.7,3,3.1,4.55])
add(611,'保序组由 10 分钟增至 20 分钟，平均再少兑现 0.520 笔达标货单，单趟超时率再降 0.41 个百分点。重排组预留 20 分钟时，车次超时率与 B1 同为 6.49%，客运综合达标率仍低 0.41 个百分点，95% 配对区间为［0.18，0.70］个百分点。车次按时返场并不能替代对乘客承诺的核验。')
add(611,'重排组预留 20 分钟时，按交付结算平均增加 0.740 元，区间为［0.098，1.530］元。按双窗结算增加 0.406 元，区间为［−0.304，1.199］元。按交付结算，20 分钟较 10 分钟增加 0.631 元，95% 配对区间为［−0.545，1.988］元。各区间未作多重比较校正，现有证据不足以判定 20 分钟更优。')
add(611,'6.5.11　货单发布时间与客运优先的规则选择',True)
add(611,'固定重编计划、时间窗与交通复制，将 10 和 20 分钟两档分别用于另四套发布时间，保序与重排合计追加 15 360 次回放。五套发布时间下，预留 10 分钟的保序组按交付结算每次平均变化为 −0.229 至 0.948 元。重排组预留 20 分钟时，相应均值为 0.509 至 0.740 元，双窗结算为 0.117 至 0.408 元。重复发布试验保留了相同需求场景。')
add(611,'另用主发布时间逐一留出需求场景。候选为 B1 和表6-24的十种承货方案。每轮用其余 31 个场景的达标客单总数除以客单观测总数，剔除较 B1 下降超过给定限额的方案。按相应结算方式选择平均增量收支最高者，固定该规则，在留出场景的 30 次交通复制上评价。三个限额仅用于考察决策敏感性。')
folds=read('folds.csv')
table(611,'表6-25　按客运达标率筛选承货规则的逐场景留出结果',[
['结算方式','允许下降\n（百分点）','达标货量\n（笔／次）','增量收支\n（元／次）','超出限额\n（场景数）']]+[['交付' if r['rule']=='full' else '双窗',r['tol'],fmt(r['qty']),fmt(r['paid']),r['violations']] for r in folds],[3,3.1,3.25,3.3,3.35])
add(611,'要求客运达标率不下降时，两种结算方式的 32 轮均选中仅载客。允许下降 0.5 个百分点时，按交付结算有 31 轮选择重排并预留 20 分钟，另 1 轮选择保序并预留 20 分钟。留出场景中，12 个增收、16 个持平、4 个减收。合并客运达标率为 84.87%，但有 9 个场景降幅超出限额，最大降幅为 2.84 个百分点。')
add(611,'限额放宽至 1 个百分点后，按交付结算有 4 轮选中保序并预留 10 分钟，留出平均增量转负。不同场景的绕行与超时成本不同，放宽筛选条件未必改善留出表现。上述结果是样本内部检验，不能保证新线路逐日达到服务要求。')
add(611,'6.5.12　不同场景下增量收支与履约风险的来源',True)
add(611,'图6-3对应表6-25中按交付结算且允许下降 0.5 个百分点的试验。每个点表示同一留出场景在 30 次交通复制下相对仅载客的变化。12 个增收场景中有 7 个落在虚线右侧，客运降幅超出限额。下文选取增收最多、减收最多及客运降幅最大的三个场景，解释其差异。')
figure(611,6,'图6-3　留出场景的客运综合达标率降幅与平均增量收支',14.5)
add(611,'场景 77 每次平均取得货款 24.267 元，新增 15.805 车公里，超时车次数不变，按未取整值计算增收 8.461 元。但在 870 次客单观测中，达标数净减 10 次，降幅为 1.15 个百分点。即使车次超时没有增加，增收最多的场景也突破了客运限额。')
add(611,'场景 45 的客运达标数不变，每次平均交付 1 笔货单，却多行驶 18.934 车公里。8 元货款不足以抵偿里程成本，另有 0.893 元超时损失，每次平均减收 11.827 元。场景 41 则同时出现两类损失，810 次客单观测中达标数净减 23 次，平均收支减少 2.482 元。')
add(611,'因此，运营者在检查返场余量后，还需核对受影响乘客的承诺时刻，并估算货款能否覆盖绕行和超时成本。这三个场景按结果选出，用于说明损失来源，不能据此推断各类情形在实际线路上的发生频率。')
add(611,'按附录 C 计入额外车辆时间成本后，收益空间进一步收窄。表6-24中重排预留 20 分钟的方案每次平均多用 8.895 车分钟。按交付结算时，只需每车小时再增加 4.99 元成本，就会耗尽 0.740 元的平均结余。按双窗结算时，这一临界值降至 2.74 元。')
setp(615,'在途保序承货时，预留 10 分钟使单趟超时率从 12.59% 降至 6.94%，达标货量从 1.701 笔降至 0.903 笔。相对仅载客，按交付结算每次增加 0.668 元，按双窗结算减少 0.465 元。预留 20 分钟的重排组在五套发布时间下交付结算均值均为正，但在主试验中客运综合达标率仍低于仅载客。若筛选要求该达标率不下降，逐场景留出检验均选中仅载客。')
setp(620,'上述等预算保序方案的 124 笔货单中，98 笔与乘客至少同行一段，26 笔在同趟车内分段承运。允许增开后，新增车次完成 542 笔，其中 96 笔从原车次转移，全部车次净增 460 笔。对另 128 个场景固定运输任务，共享较分运在 118 个场景缩短了里程，平均节约里程 5.99%、估算牵引用电 5.94%，每笔客单在途时间平均增加 0.858 分钟。')
setp(625,'7.1.3　返场余量、乘客履约与承货收益的权衡')
setp(633,'重编后，保序承货预留 10 分钟使新增上车延后超限由 498 次降至 195 次，达标货量减少约 46.9%。重排预留 20 分钟时，车次超时率回到仅载客水平，客运综合达标率仍低 0.41 个百分点。按交付结算每次增加 0.740 元，仅能覆盖约 4.99 元／车小时的额外时间成本。双窗结算增量的区间跨零。逐场景留出时，若要求选取规则所用样本的客运达标率不下降，32 轮均选中仅载客。')
setp(638,'车辆离场后，平台应先检查每位乘客的首次上车承诺与在途上限，再从闭场和接续任务倒推最迟返场时间。若接单规则只约束车队平均达标率，部分区域或时段仍可能承担较大的服务损失。表6-25中，允许下降 0.5 个百分点时有 9 个留出场景超过该限额。因此，平台还需逐场景跟踪受影响的预约，并保留不承货的选择。')
setp(643,'逐场景留出复用了同一批路网和需求生成机制，训练样本彼此重叠。应以新运营日和未参与规则制定的线路检验服务降幅及收支，同时记录历次改约、通知与确认时间，将延后与换乘失败、取消及投诉联系起来。')
add(695,p[695].text)
add(695,'附录 C　动态承货的时间成本与上车偏差复核',True)
add(695,'按表6-24的主发布时间，在每个场景、每次交通复制内与 B1 配对。对各车次从出场到实际返场的分钟数求和，再扣除 B1 的相应总量，得到新增车分钟。用表中平均增量收支减去额外时间成本，即每车小时单价乘以平均新增车分钟再除以 60。')
add(695,'表 C-1 取 10 元／车小时作敏感性检验。该单价仅表示尚未计入里程和超时损失的额外成本，不代表实际工资。如果相应时间已包含在排班成本中且无需额外支付，应保留表6-24的核算口径。')
costs=[v for v in read('time_cost.csv') if v['arm']!='B1' and int(v['r']) in (10,20)]
table(695,'表 C-1　计入额外车辆时间成本后的增量收支（每组 960 次）',[
['策略及余量\n（分钟）','新增车分钟\n（分钟／次）','交付结算\n（元／次）','双窗结算\n（元／次）','交付结算的 95%\n配对区间（元／次）']]+[[v['arm']+'　'+v['r'],fmt(v['duration']),fmt(v['full10']),fmt(v['paid10']),'［'+fmt(v['full10lo'])+'，'+fmt(v['full10hi'])+'］'] for v in costs],[2.6,3,2.8,2.8,4.8])
add(695,'在此单价下，四组的平均增量收支均为负。重排预留 20 分钟时，交付结算的区间跨零，双窗结算则为［−2.140，−0.124］元。正文中的临界单价为未计时间成本的平均结余除以平均新增车小时，按未取整量计算。')
add(695,'首次上车保护只限制延后。若把提前超过 5 分钟也计入偏差，则 B1、保序预留 10 分钟、重排预留 20 分钟三组的上车偏差超限率分别为 18.46%、18.79% 和 18.62%。该项只统计相对首次通知的偏差，不含在途超限等其他条件，也未模拟乘客尚未到站时车辆等待的影响。')
setp(695,'复核程序位于 experiments/degree_review_20261212。check45.py 复核表4-8和表5-1b，passenger_audit.py 配对客单。表6-24和表6-25由 extra.py 和 clock.py 追加回放，analysis.py 按场景配对并留出检验。绘图与时长成本分别见 figures.py 和 time_cost.py。第四章四组试验复核运行时重新写入了逐次耗时，原计时仅留汇总。128 组路线与归档逐站一致，非计时汇总一致，见 provenance.py。')
assert len(d.tables)==67 and len(d.element.xpath('.//m:oMath'))==158
print('abstract',sum(len(p[i].text) for i in range(37,41)))
d.save(dest)
