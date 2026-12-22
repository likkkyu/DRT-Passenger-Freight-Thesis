from pathlib import Path
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from copy import deepcopy as cp
from docx.shared import Pt,Cm
from docx.oxml.ns import qn
import csv,hashlib
g=Path(__file__).resolve().parent;d=g.parents[1]/'deliverables/学位论文_20261209'
w=Path('/tmp/ky_budget13');w.mkdir(exist_ok=True)
src=next(d.glob('李*承货履约与模型复核稿*docx'))
assert hashlib.sha256(src.read_bytes()).hexdigest()=='a7ca498a0f0154945147d907a99556cc1bd2aaf3c063cb88dc202b61f537d8e1'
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
template_tables=list(doc.tables)
def table(i,template,rows,widths):
 t=Table(cp(template_tables[template]._tbl),doc._body);p[i]._p.addprevious(t._tbl)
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
def section(s):
 q=title(687,s);q.paragraph_format.page_break_before=True
def paragraph(t):
 return insert(687,t)
change(41,'标定路时后，在确认预约前重编客运计划，纯客车次超时率由 22.20% 降至 6.49%。重编后不预留返场时间，每轮试插上限从 500 次增至 6 000 次，重排由每次回放比保序少完成 0.175 笔达标货单转为多完成 0.099 笔。每轮限 1 500 次时，保序承货预留 10 分钟使超时率从 12.59% 降至 6.94%，每次达标货量从 1.701 笔减至 0.903 笔，客运综合达标率仍比仅载客低 0.93 个百分点。按每笔 8 元计，相对仅载客，按交付和双窗达标结算的平均增量收支分别为 0.668 元和 −0.465 元。')
change(47,'Replanning before confirmation cuts passenger-only trip overruns from 22.20% to 6.49%. Without a return buffer, resequencing yields 0.175 fewer timely deliveries per run than fixed stop order at 500 trials per decision, but 0.099 more at 6,000 trials. At 1,500 trials, a ten-minute buffer with fixed stop order cuts overruns from 12.59% to 6.94% and timely deliveries from 1.701 to 0.903. Passenger compliance remains 0.93 percentage points below passenger-only service. At 8 yuan per order, the mean incremental balance is 0.668 yuan per run for delivery before closing and −0.465 yuan if both windows must be met.')
change(647,p[647].text.replace('两组完成的任务有差别，尚不能确定哪种策略的平均达标量更高。','在每轮 1 500 次的限制下，尚不能确定哪种策略的平均达标量更高。'))
change(649,'B3 有 399 次接单改变站序，其中 347 次涉及乘客站序。每次回放用尽试插预算的轮数，B3 平均为 57.4 轮，B2 为 1.6 轮。第6.5.13节进一步检验预算的影响。第五章允许返场后重新组批，本节仅衡量固定车次的途中承货量。')
section('6.5.13　试插次数与候选检查顺序对达标货量的影响')
paragraph('调度程序逐车检查保序与重排位置，前车用尽预算时，后车可能失去接单机会。固定表6-19的客运计划、发布时间和交通随机场，改变每轮试插上限。')
paragraph('四个承货组均设无预留档，B2、B3 另设 10 和 20 分钟预留。每组每档在 32 个场景各回放 30 次。四档预算共 30 720 次，含原结果复核 7 680 次。计数和截止规则见第5.5.5节，配对区间见第6.5.5节。最高档每轮实际最多试插 62 880 次。')
cap(687,'表6-25a　重编后不预留时间时的达标货量与试插上限')
table(687,27,[
['每轮上限\n（次）','B2 达标量\n（笔／次）','B3 达标量\n（笔／次）','B3 减 B2\n（笔／次）','差值的 95% 区间\n（笔／次）','B3 用尽上限\n（轮／次）'],
['500','1.689','1.514','−0.175','［−0.315，−0.049］','75.0'],
['1 500','1.701','1.676','−0.025','［−0.111，0.064］','57.4'],
['6 000','1.701','1.800','0.099','［0.031，0.178］','28.5'],
['250 000','1.701','1.823','0.122','［0.049，0.203］','0.0']],[1.95,2.35,2.35,2.3,4.15,2.9])
paragraph('从 1 500 次档到最高档，重编后的重排增益扩大 0.147 笔，区间为［0.074，0.225］笔。原计划下的增益由 0.068 笔升至 0.086 笔。最高档查完了现有规则产生的候选，不能据此推断全局最优货量或实时调度耗时。')
paragraph('观察到低预算差异后，另做 5 760 次检验。每笔货单先查各车保序位置，再用剩余预算重排。B3 无预留时检验四档，预留 10 和 20 分钟时只检验 1 500 次档。无预留且上限为 500 次时，调整顺序后每次多完成 0.158 笔达标货单，区间为［0.061，0.268］笔。与 B2 的差缩至 −0.017 笔，区间为［−0.093，0.069］笔。最高档两种顺序的 960 次回放逐次一致。')
paragraph('例如，场景 16 的第 4 号复制中，开场后第 77.56 分钟处理货单 45。原顺序在 0 号和 3 号车上用完 500 次试插。先查保序位置时，累计试插 159 次已在 4 号车找到候选。该车按窗取送，却由原来运行 154.03 分钟增至 182.82 分钟，超过单趟时限。')
section('6.5.14　扩大搜索范围后的客运履约与承货收支')
paragraph('表6-25b列出 B3 按原顺序逐车检查的结果。收支相对 B1 计算，单价见表6-22。每行对应 5 130 次车次观测和 28 740 次客单观测。')
cap(687,'表6-25b　重编重排组不同试插上限下的服务与平均增量收支')
table(687,43,[
['预留\n（分钟）','每轮上限\n（次）','达标货量\n（笔／次）','单趟超时率\n（%）','客运达标率\n（%）','交付结算\n（元／次）','双窗结算\n（元／次）'],
['0','500','1.514','10.86','83.78','−3.298','−4.156'],
['0','1 500','1.676','12.05','83.46','−3.108','−4.717'],
['0','6 000','1.800','12.90','82.96','−2.744','−5.069'],
['0','250 000','1.823','13.27','82.85','−2.819','−5.561'],
['10','1 500','0.891','6.78','84.26','0.108','−0.542'],
['10','250 000','1.074','7.10','84.04','1.048','−0.202'],
['20','1 500','0.416','6.49','84.86','0.740','0.406'],
['20','250 000','0.426','6.49','84.78','0.798','0.456']],[1.98,2.02,2.3,2.5,2.5,2.35,2.35])
paragraph('不预留时间时，从 1 500 次增至最高档，960 次回放共多交付 277 笔，达标货量净增 141 笔。同期超时车次增加 63 趟，单趟超时率上升 1.23 个百分点，区间为［0.33，2.20］个百分点。达标客单净减 174 次，客运综合达标率下降 0.61 个百分点，区间为［0.28，0.99］个百分点。')
paragraph('最高档比 1 500 次档每次多行驶 1.140 车公里。按交付结算，多收的运费扣除增程和超时损失后，收支改善 0.289 元。交付未达标量净增 136 笔，按双窗结算时收支减少 0.844 元。两项差值区间均跨零。无预留的四档平均增量收支均为负。')
paragraph('预留 20 分钟时，四档超时率均为 6.49%，客运综合达标率仍比 B1 低 0.30 至 0.49 个百分点。交付结算的均值均为正，500 和 6 000 次档的区间跨零。双窗结算的四档区间均跨零。增加试插次数有助于找到可接货单，能否增收仍取决于履约和结算条件。')
change(731,'每轮限 1 500 次试插时，重排组从仅限上车延后改为同时限制提前与额外在途，少完成 16 笔动态客单和 3 笔动态货单，达标动态货单总量不变。第六章固定客运任务、仅动态发布货单。重编后不预留时间，重排相对保序的平均达标货量差在每轮 500、1 500、6 000 次试插上限下依次为 −0.175、−0.025 和 0.099 笔。重排的作用取决于当轮有多少候选能得到检查。')
change(739,'不预留时间时，重编重排组从每轮 1 500 次增至 250 000 次，达标货量每次增加 0.147 笔，客运综合达标率下降 0.61 个百分点。预留 20 分钟后，四档单趟超时率均与仅载客相同，客运综合达标率仍有下降。每轮 1 500 次时，按交付结算的结余仅够抵偿每车小时 4.99 元的额外时间成本。')
change(722,'重编后在途保序承货，每轮限 1 500 次试插时，预留 10 分钟使超时率从 12.59% 降至 6.94%，达标货量从每次 1.701 笔降至 0.903 笔，客运综合达标率仍比仅载客低 0.93 个百分点。按交付和双窗结算分别增收 0.668 元和减收 0.465 元，两项区间均跨零。要求客运达标率不下降时，逐场景留出检验均选中仅载客。')
insert(722,'在固定车次的重编计划中，重排带来的货量变化受试插预算和检查顺序影响。不预留时间时，重排组从每轮 1 500 次提高至最高档，22 个场景的达标货量增加，6 个减少，4 个不变。车次超时率随之上升，按双窗结算的平均缺口扩大。跨日检验也表明，纯客计划已大范围超时时，单靠收紧承货条件难以恢复客运履约。')
doc.save(w/'作者硕士学位论文_调度预算与履约代价复核稿_20261213.docx')
