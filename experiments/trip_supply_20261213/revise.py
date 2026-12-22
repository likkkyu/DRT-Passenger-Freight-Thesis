from pathlib import Path
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from copy import deepcopy as cp
from docx.shared import Pt,Cm
from docx.oxml.ns import qn
import csv,hashlib
g=Path(__file__).resolve().parent;d=g.parents[1]/'deliverables/学位论文_20261209'
w=Path('/tmp/ky_supply13');w.mkdir(exist_ok=True)
src=next(d.glob('李*研究评述与运营主线修订稿*docx'))
assert hashlib.sha256(src.read_bytes()).hexdigest()=='0f23b2775afe8fed3dec92d90aa56b1fe4804f4fa0f97a7f605740827f649fb3'
doc=Document(src);p=doc.paragraphs
def change(i,t):
 assert len(p[i].runs)==1 and not p[i]._p.xpath('.//w:instrText|.//m:oMath|.//w:drawing'),i
 p[i].runs[0].text=t
def insert(i,t,style=687):
 a=cp(p[style]._p);p[i]._p.addprevious(a)
 assert not a.xpath('.//w:instrText|.//m:oMath|.//w:drawing|.//w:sectPr|.//w:bookmarkStart')
 q=Paragraph(a,doc._body);assert len(q.runs)==1;q.runs[0].text=t
 q.paragraph_format.widow_control=True
 return q
def title(i,t):
 q=insert(i,t,686);q.paragraph_format.keep_with_next=True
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
import json
rows1,rows2=json.loads((g/'tables.json').read_text())
change(41,'乘客从开窗起即可上车时，按标定路时重编并预留时间使纯客车次超时率从 22.20% 降至 6.49%。乘客改按通知到站后，保序承货预留 10 分钟时，每次平均完成 0.726 笔按窗货单。每笔交付计 8 元，相对仅载客的增量为 −0.095 元，95% 区间跨零。在此到站条件下，各场景少开一趟，保留其余车次首站与站序，958 笔原客单中有 143 笔无法安排。维持车次使纯客方案的达标覆盖率由 70.87% 提高至 84.03%，每次平均多支出 45.32 元。两种车次规模均允许途中重排接货并预留 20 分钟时，支出差仍为 45.24 元。保留车次有助于保障预约出行，承货收入难以覆盖维持服务的全部增量支出。')
change(47,'When riders are ready at window opening, replanning with time buffers cuts passenger-only trip overruns from 22.20% to 6.49%. When passengers arrive at the notified time, fixed-order insertion with a ten-minute return buffer yields 0.726 on-time deliveries per run. At 8 yuan per delivery, the mean net gain over passenger-only service is −0.095 yuan per run, with a 95% interval spanning zero. With the same arrival rule, removing one trip per scenario leaves 143 of 958 bookings unassigned when the first stop and existing stop order of each remaining trip are fixed. Retaining the trips raises the share of all bookings served in compliance from 70.87% to 84.03% at an additional cost of 45.32 yuan per run. With bounded resequencing and a twenty-minute return buffer under both schedules, the gap remains 45.24 yuan. Maintaining service improves passenger coverage, but freight revenue falls short of covering the additional cost.')
change(106,'运营者面临两个相互关联的选择。确认预约前，少开一趟车能节省多少费用，又有多少乘客无法获得服务？决定保留车次后，沿途取送货物能否补偿这部分支出？本文先固定既有客运任务评估承货条件，再在相同需求下改变出场车次数。每趟至少服务 4 单限制组批规模，不能保证发车频率。')
change(113,'交通波动下，客运计划能否履约，接货又增加多少风险？在配对路况下核算乘客延后、超时及增程，分别按交付和取送均按窗的条件结算。再比较维持车次与少开一趟的客运覆盖和净支出，判断承货能够补偿多少费用。')
change(477,'一趟车可能送完全部货物却超过 180 分钟的运行时限，也可能按时返场却让乘客错过约定的上车时间。本章先在客货请求陆续发布的条件下检验预留时间的服务代价，再用深圳出租车行程标定路时，固定已接客单和车次数，分别考察预约确认前的排班与发车后的接货决策。最后改变车次数、里程成本和跨日路速，考察承货收入能否覆盖新增支出。')
def add(t):return insert(696,t)
title(696,'6.5.8　平峰车次供给、客运覆盖与承货补偿')
add('若确认预约前每个场景少开一趟，其他车次能否接回受影响的乘客？取表6-19重编计划的 958 笔客单。乘客按该计划到站，计划上车须在原窗内且不晚于到站后 5 分钟。')
add('每个场景从原出场时刻中少选一个，总车次由 171 趟减至 139 趟。先固定其余车次首站与站序，逐一试停各趟并转移客单。再放开全部客单归属、首站与站序，分别重编两种规模的计划。优先多接客单，数量相同时取最短总里程（附录 G）。')
cap(696,'表6-25c　两种车次供给下仅载客计划的预约覆盖与履约')
table(696,69,rows1,[2.85,1.45,1.85,1.75,2.4,2.45,2.1])
add('车次和客单数按计划合计。已排达标率以已安排客单观测数为分母，达标覆盖率以全部 958 笔各复制 30 次的 28 740 次观测为分母。两者均要求取送按窗、在途合规、闭场前完成且上车延后不超过 5 分钟。未获安排不计作接单后违约。')
add('保留站序时，停开车次原有 157 笔客单，其他车次接回 14 笔。减班后的已排达标率仍有 83.30%，但计入未安排的 143 笔后，达标覆盖率仅为 70.87%，比维持车次低 13.16 个百分点，95% 配对区间为［12.31，14.05］个百分点。')
add('逐单配对后，维持车次多接的 143 笔客单中有 3 610 次观测达标。双方均服务的客单中，192 次由未达标转为达标，20 次反向变化。合计净增 3 782 次，平均每次回放增加 3.940 笔。全车调整后，减班方案多安排 9 笔，达标覆盖率仅为 70.58%。')
a=add('维持与减班均设仅载客、保序预留 10 分钟、重排预留 20 分钟三组。按表6-19回放 11 520 次，含基准复核 2 880 次，区间计算同第6.5.3节。')
a.paragraph_format.page_break_before=True
add('净支出按每车公里 1 元、超时每趟 13.4 元合计，扣除每笔可结算货单 8 元。表6-25d按同一规则计算维持车次减去减班的平均差。单位增支为交付计费时的净支出差除以达标客单数之差，不计客票、补贴、固定费用和额外工时。')
cap(696,'表6-25d　维持车次相对每场景少开一趟的客运增量与净支出差')
table(696,69,rows2,[2.05,2.15,2.35,1.8,2.05,2.05,2.45])
add('保留站序、仅载客时，维持车次多支出 45.317 元，95% 区间［40.643，49.818］元。单位增支为 11.50 元，区间为［10.50，12.51］元。按附录 C 另计每车小时 10 元，新增 148.62 车分钟需 24.77 元，单位增支升至 17.79 元，区间为［16.56，19.06］元。')
add('保留站序编排客运、途中允许重排并预留 20 分钟时，维持与减班按交付计费的货运结余分别为 0.217 元和 0.138 元。相较双方均仅载客，支出差缩小 0.079 元，95% 区间为［−0.308，0.606］元。按双窗计费，支出差扩大 0.146 元，区间为［−0.439，0.629］元。')
add('双方均可承货时，维持车次仍平均多支出 42 元以上。是否保留车次还需考虑客票收入、服务要求与司机工时。')
change(732,'乘客按通知到站时，重编仍降低纯客车次超时率，但重排预留 20 分钟的交付结算增量由 0.740 元降至 0.217 元，后者区间跨零。在减班对照中，若保留其余车次站序，维持车次使纯客达标覆盖率提高 13.16 个百分点。双方均重排接货并预留 20 分钟，相比均仅载客，维持车次的平均支出差只缩小 0.079 元，区间跨零。')
change(756,'第三，分别核算已安排客单的履约和全部预约的达标覆盖。比较承货与仅载客可以估计货运结余，比较维持车次与减班则能估计保留服务的支出。两种供给均可接货时，只有两者货运结余的差额能够抵减维持车次的额外费用。')
change(758,'确认预约前应核对减班后仍能服务的客单数。每个场景少开一趟，保留其余车次站序时有 143 笔原客单无法安排，允许全车调整仍有 134 笔。保留站序、仅载客时，维持车次平均每多完成一笔达标客单需多支出 11.50 元。若乘客已获通知，改排还须考虑重新确认的代价。')
change(763,'减班对照固定现有出场时刻与乘客到站条件，只在原先获得服务的 958 笔预约内比较。未获安排的客单可能转乘其他班次、改用其他方式或放弃出行。后续需结合未满足预约、替代出行与分时票款记录，估计需求变化，并计入实际排班、司机工时和车辆固定成本。')
insert(856,'附录 G　车次供给对照的选线与收支复核',842)
def note(t):return insert(856,t,687)
note('第6.5.8节为补充情景分析。首站改变时仍按原时刻出场，各站取最早允许作业时刻。每趟至少 4 单，同时在车不超过 6 单、15 人，仍检查个人在途上限、180 分钟单趟时限和闭场时间。')
note('保留站序时，逐车枚举受影响客单在首站后的取送位置，按接回集合保留最短路线，再合并互不重复的集合。若只停开客单数最少的一趟，并列时择优，有 144 笔无法安排。若允许任选停开车次，放宽上车延后至 15 分钟，仍有 138 笔无法安排。')
note('全车调整时，按出场时刻枚举客单取送次序，每种客单集合保留最短路线，共得 265 755 条。关闭最短路剪枝后结果相同。以是否选用路线为二元变量，每个出场名额及每笔客单至多使用一次，选中路线数等于规定车次数。先最大化客单数，再固定该数量最小化总里程。维持车次时已知可覆盖全部客单，直接求解第二步。')
note('采用 GLOP 求解线性松弛并对分数变量分支。SCIP 核对减班最大客单数及两种供给的最短里程，96 项最优目标值一致。最优范围限于给定出场时刻、到站条件与服务规则。等里程路线的风险可能不同。')
note('全车调整下，32 个场景减班后各有 2 至 6 笔无法安排。维持车次后，只有场景 96 的纯客净支出下降。该场景多安排 2 笔客单，里程由 267.343 降至 266.354 车公里。30 次回放平均少超时 0.4 趟，每次平均少支出 6.349 元，但多占用 98.99 车分钟。')
last=note('复核目录为 experiments/trip_supply_20261213。路线核验见 reassign.py、reopt.py 和 certify.py。回放保留原车次编号，种子见附录 B。stats.py 与 tables.py 复算区间与两表，trace.py 复核客单变化。')
last._p.get_or_add_pPr().append(p[855]._p.xpath('.//w:sectPr')[0])
doc.save(w/'作者硕士学位论文_平峰车次供给与客运覆盖修订稿_20261213.docx')
