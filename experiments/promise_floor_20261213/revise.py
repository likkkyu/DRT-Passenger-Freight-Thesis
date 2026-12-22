from pathlib import Path
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from copy import deepcopy as cp
from docx.shared import Pt,Cm
from docx.oxml.ns import qn
import csv,hashlib
g=Path(__file__).resolve().parent;d=g.parents[1]/'deliverables/学位论文_20261209'
w=Path('/tmp/ky_floor13');w.mkdir(exist_ok=True)
src=next(d.glob('李*引文证据与模型校核稿*docx'))
assert hashlib.sha256(src.read_bytes()).hexdigest()=='4dba27a3089e32ebbdaa26fe7828edb6ad6ee0e42dacf96a0d0281101d3ccc04'
doc=Document(src);p=doc.paragraphs
def change(i,t):
 assert len(p[i].runs)==1 and not p[i]._p.xpath('.//w:instrText|.//m:oMath|.//w:drawing'),i
 p[i].runs[0].text=t
def insert(i,t,style=698):
 a=cp(p[style]._p);p[i]._p.addprevious(a)
 assert not a.xpath('.//w:instrText|.//m:oMath|.//w:drawing|.//w:sectPr|.//w:bookmarkStart')
 q=Paragraph(a,doc._body);assert len(q.runs)==1;q.runs[0].text=t
 q.paragraph_format.widow_control=True
 return q
def title(i,t):
 q=insert(i,t,697);q.paragraph_format.keep_with_next=True
 return q
def cap(i,t):
 q=insert(i,t);q.alignment=1;m=q.paragraph_format
 m.first_line_indent=Pt(0);m.line_spacing=Pt(21)
 q.runs[0].font.size=Pt(10.5);q.runs[0].bold=True
 return q
template_tables=list(doc.tables)
def table(i,template,rows,widths):
 t=Table(cp(template_tables[template]._tbl),doc._body);p[i]._p.addprevious(t._tbl)
 while len(t.rows)>len(rows):t._tbl.remove(t.rows[-2]._tr)
 while len(t.rows)<len(rows):t.rows[-1]._tr.addprevious(cp(t.rows[-2]._tr))
 assert len(t.rows)==len(rows)
 for c,z in zip(t.columns,widths):
  c.width=Cm(z)
  for cell in c.cells:cell.width=c.width
 for j,row in enumerate(rows):
  for cell,s in zip(t.rows[j].cells,row,strict=True):
   q=cell.paragraphs[0];q.runs[0].text=str(s);q.runs[0].font.size=Pt(10)
   q.paragraph_format.keep_with_next=j<len(rows)-1
   q.paragraph_format.first_line_indent=Pt(0);q.alignment=1
def para(text):return insert(703,text)
def sec(s):title(703,s)
vals={x['group']:x for x in csv.DictReader((g/'levels.csv').open())}
def num(x,k,d=2):return ('%.*f'%(d,float(x[k]))).replace('-','−')
labels={-1:'原窗',5:'提前5分钟',0:'按通知'}
sec('6.5.15　乘客到站时刻对客运履约的影响')
para('原窗条件假定乘客自预约窗开启即可上车。另设提前 5 分钟到站和按首次通知到站两种情形，均不早于原窗下界。乘客到站后持续等候。试插与执行均在车辆和乘客都到站后才开始上车。')
para('沿用表6-19的 32 个场景、首次通知、发布时间、交通随机场和每轮 1 500 次试插上限。六组之外，B2、B3 各加 10、20 分钟两档预留。每组每场景复制 30 次，三种条件共回放 28 800 次，含原窗复核 9 600 次。区间计算同第6.5.5节。')
cap(703,'表6-25c　仅载客车次在三种乘客到站条件下的履约结果')
rows=[['计划','到站条件','等候接客\n比例（%）','单趟\n超时率（%）','延后超过\n5分钟（%）','在途\n超限率（%）','客运\n达标率（%）']]
for a in ['A1','B1']:
 for b in (-1,5,0):
  x=vals[f'{a}r0b{b}']
  rows.append([a,labels[b]]+[num(x,k) for k in ['heldPct','tripPct','over5Pct','ridePct','okPct']])
table(703,70,rows,[1.15,2.35,2.3,2.3,2.35,2.25,2.3])
para('等候接客指车辆到达且已开窗后仍须等候超过 0.006 分钟。乘客按通知到站时，B1 的 28 740 次客单观测中有 7 319 次需要等候。单趟超时率比原窗条件高 1.68 个百分点，但仍比相同到站条件下的 A1 低 16.96 个百分点，95% 区间为［12.74，21.26］个百分点。')
para('B1 的在途超限率从 1.53% 降至 1.41%，仍有 39 次客单观测由合规转为超限。例如场景 6、复制 6 的 3 号车，客单 31 在第 130.29 分钟完成上车。车辆第 149.46 分钟到达客单 41 的上车点，等到第 151.02 分钟才开始接人。车上客单 31 的在途时间由 53.42 分钟增至 54.98 分钟，超过个人上限 53.61 分钟。')
sec('6.5.16　接客等候对途中承货量与结算收支的影响')
para('表6-25d列出重编后无预留组及第6.5.9、6.5.10节讨论的两种预留方案。各组与相同到站条件下的 B1 配对，计价沿用表6-22。')
cap(703,'表6-25d　不同到站条件下重编车次的达标货量与平均增量收支')
rows=[['策略','预留\n（分钟）','到站条件','达标货量\n（笔／次）','客运\n达标率（%）','交付结算\n（元／次）','双窗结算\n（元／次）']]
for a,r in [('B2',0),('B3',0),('B2',10),('B3',20)]:
 for b in (-1,5,0):
  x=vals[f'{a}r{r}b{b}']
  rows.append([a,str(r),labels[b],num(x,'both',3),num(x,'okPct'),num(x,'full',3),num(x,'timely',3)])
table(703,70,rows,[1.35,1.85,2.25,2.35,2.25,2.45,2.5])
para('从原窗改为按通知到站，B2 预留 10 分钟时，960 次回放的达标货量由 867 笔降至 697 笔。交付结算的平均增量减少 0.763 元，95% 区间为［0.269，1.269］元。按通知到站时，承货相对 B1 的增量为 −0.095 元，区间为［−1.560，1.260］元，尚不能确认承货会造成净损失。')
para('B3 预留 20 分钟时，交付量由 439 笔降至 345 笔，每次少收运费 0.783 元，少支出里程成本 0.260 元。平均结余减少 0.523 元，区间为［0.212，0.875］元。按通知到站时，结余为 0.217 元，区间为［−0.364，0.923］元。B3 与 B1 的超时率均为 8.17%，但有 63 次客单观测由达标转为未达标，另有 7 次反向变化。')
change(41,'标定路时后，确认预约前重编计划使纯客车次超时率从 22.20% 降至 6.49%。重编后不预留返场时间，将每轮试插上限从 500 次提高到 6 000 次，重排相对保序的达标货量差由每次回放 −0.175 笔变为 0.099 笔。每轮限 1 500 次，保序承货预留 10 分钟，若乘客在预约窗内随时可上车，每次平均完成 0.903 笔达标货单。若乘客按首次通知到站，达标货量降至 0.726 笔。按每笔 8 元交付结算，相对各自仅载客计划的平均增量收支由 0.668 元降至 −0.095 元。两种到站条件下重编均能减少车次超时，承货能否增收仍取决于接载和结算条件。')
change(47,'Replanning before confirmation cuts passenger-only overruns from 22.20% to 6.49%. Without a return buffer, the gain from resequencing rises from −0.175 to 0.099 timely deliveries per run as the trial limit rises from 500 to 6,000. At 1,500 trials, fixed stop order and a ten-minute buffer yield 0.903 timely deliveries per run if passengers are ready when their windows open, but 0.726 if they arrive at the notified time. At 8 yuan per delivery, the mean balance relative to passenger-only service falls from 0.668 to −0.095 yuan per run. Replanning still improves reliability, but freight earnings remain uncertain.')
change(44,'Off-peak buses can carry freight, but detours and handling may delay passengers and subsequent trips. We assess feasible freight volumes, gains from en-route dispatch and operating risks under uncertain travel times.')
change(45,'We model paired pickups and deliveries with separate passenger and cargo compartments. We vary time constraints in semi-synthetic Shenzhen scenarios, compare three dispatch policies on common request streams and test reliability using taxi-calibrated travel times.')
change(151,'服务区域内设一个场站，车辆由场站发出并在完成任务后返回。客单给出上下车点、时间窗和同行人数，货单给出取送点、时间窗和装载量。两舱容量固定，不能互相借用。每单在同一车次内完成，不设换乘或转运。同一地点的不同订单分别计作业时间。基础模型假定乘客从上车窗开启起即可上车，车辆早到须等待。第6.5.15节再按首次通知设置乘客到站时刻。')
change(754,'在原窗条件下，重编后途中保序接货，预留 10 分钟使超时率由 12.59% 降至 6.94%，达标货量由每次 1.701 笔降至 0.903 笔。客运达标率仍比重编仅载客低 0.93 个百分点。每笔 8 元时，交付和双窗结算的平均增量分别为 0.668 元和 −0.465 元，两项 95% 区间均跨零。')
change(757,'乘客按通知到站时，重编使纯客超时率降低 16.96 个百分点。重排预留 20 分钟时，32 个场景中有 23 个在全部 30 次回放中均未承货。按交付结算，5 个场景平均增收，4 个减收，总体平均增量为 0.217 元，区间跨零。另在原窗条件下，罗湖跨日路速的两种参照期均显示重编减少各留出日的纯客超时，交付结算平均增量分别为 −0.063 元和 0.725 元。')
change(738,'重排组不预留时间时，从每轮 1 500 次提高至最高档，22 个场景的达标货量增加，6 个减少，4 个不变。车次超时率随之上升，按双窗结算的缺口扩大。若乘客按首次通知到站，重编纯客车次超时率仍低于原计划。重编重排预留 20 分钟时，交付结算的平均增量则由 0.740 元降至 0.217 元，后者区间跨零。')
change(739,'在原预约窗内随时可上车时，重编保序组每轮限 1 500 次试插，预留 10 分钟使超时率从 12.59% 降至 6.94%，达标货量从每次 1.701 笔降至 0.903 笔。相对仅载客，按交付和双窗结算分别增收 0.668 元和减收 0.465 元，两项区间均跨零。要求客运达标率不下降时，逐场景留出检验均选中仅载客。')
change(766,'途中接单应核对乘客最早到站时刻。乘客按首次通知到站时，重排预留 20 分钟并未增加超时总趟数，达标客单观测却净减 56 次。即使在原窗条件下，表6-25中要求客运达标率不降时，32 轮均选中仅载客。放宽至 0.5 个百分点，仍有 9 个留出场景超出限额。')
change(769,p[769].text+' 到站检验假定调度员事先知道乘客何时到站，且乘客到站后持续等候。实际到站时间、取消和爽约行为仍需现场数据验证。')
change(834,'若把提前超过 5 分钟也计入偏差，原窗条件下 B1、保序预留 10 分钟、重排预留 20 分钟的上车偏差超限率为 18.46%、18.79%、18.62%。表6-25c、表6-25d另模拟到站后接人，见 experiments/promise_floor_20261213 中的 run.py、crosscheck.py 和 analyze.py。')
doc.save(w/'作者硕士学位论文_乘客到站与履约风险修订稿_20261213.docx')
