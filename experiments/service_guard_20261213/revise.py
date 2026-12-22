from pathlib import Path
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from copy import deepcopy as cp
from docx.shared import Pt,Cm
from docx.oxml.ns import qn
import csv,hashlib
g=Path(__file__).resolve().parent;d=g.parents[1]/'deliverables/学位论文_20261209'
w=Path('/tmp/ky_service13');w.mkdir(exist_ok=True)
src=next(d.glob('李*运力边界与履约核验稿*docx'))
assert hashlib.sha256(src.read_bytes()).hexdigest()=='2dd2e878278edc8325fc1bb9eb669f9fec56590167677e04c7e72416854185d6'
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
change(112,'车辆驶离场站后，新请求既可以插入在途路线，也可能等到下一趟出车。本文逐笔匹配三种策略下的订单去向，区分货物与乘客同行、同趟分段承运和纯货车次配送，核对全天净增服务量及既有乘客的上车和在途时间变化。')
change(146,'Fehn 等关注途中办理包裹业务的机会，Bosse 等考虑为后续客运预留运力。第五章既核对在途接入的货单原本能否由场站安排，也检查货物是否与乘客同行，以及接单后乘客比最初预计多坐多久。Bomboi 等区分单站与整条路线的可靠性。第六章以同一客运计划为参照，分别检验首次上车承诺、货物取送时间窗和车辆返场，并将履约结果与运费结算相联系。')
change(409,'早期试验分别在 32 个确定性场景和另 16 个单计划场景中得到 3.375 单和 0.625 单的增量。两批请求不同，本章采用表5-1的同场景配对结果追踪全天服务量。')
p[442].style=p[429].style
def sub(i,t,new=False):
 q=title(i,t);q.paragraph_format.page_break_before=new
def add(t):return insert(411,t)
sub(411,'5.4.5　动态货单的承运车次与客货同行里程',True)
add('途中接入说明车辆在何时接单，客货同行说明车辆在行驶中如何利用两个舱位。对表5-1的 96 条运行轨迹，按每站作业后的载荷划分路段。沿用表4-8的同行标准。若车次服务过乘客，但某笔货单从取到送均无与乘客同时在车的正里程路段，则该单计为分段承运。纯货车次承担的货单单列。')
cap(411,'表5-3a　动态货单的承运方式及全天车辆行驶里程（32 个场景合计）').paragraph_format.keep_with_next=True
v=list(csv.DictReader((g/'runs.csv').open()))
rows=[['调度规则','同行货单\n（笔）','分段承运\n（笔）','纯货车次\n承运（笔）','同行里程\n（车公里）','全部里程\n（车公里）']]
for arm,label in [('D0','整趟锁定'),('D1-SP','保序插入'),('D2-SP','有界重排')]:
 group=[q for q in v if q['arm']==arm and q['rep']=='0'];assert len(group)==32
 total=lambda k:sum(float(q[k]) for q in group)
 rows.append([label,*[int(total(k)) for k in ['joint','separate','freight']],*[f'{total(k):.2f}' for k in ['mixed','km']]])
table(411,43,rows,[2.5,2.2,2.2,2.6,3.2,3.3])
add('表中货量仅计动态货单，里程覆盖开场预约和动态请求，含出场及返场。同一路段有多笔货单时，同行里程只计一次。各场景均使用 5 辆车。车辆首次出场后，返场周转再发车的次数分别为 22、15 和 17 次。')
add('由锁定改为保序，同行货单增加 57 笔，分段承运增加 7 笔，纯货车次承运减少 8 笔，合计净增 56 笔。保序组的 68 笔途中接入货单中有 45 笔与乘客同行，另有 67 笔在场站组批时接纳的动态货单也与乘客同行。')
add('保序组少发 7 趟车，空载里程合计少 170.79 车公里，但服务任务增加，全天多行驶 494.71 车公里。按场景配对，平均增加 15.46 车公里，95% 区间为［9.71，20.81］。车次与空驶减少并不意味着车队总里程下降。')
add('重排较保序多完成 5 笔动态货单，分段承运和纯货车次承运分别净增 1 笔和 4 笔。两组各有 112 笔同行货单，只有 92 笔相同。同行货量在 8 个场景增加、9 个减少、15 个持平。按表5-7的五次重复另行核对，原预约窗下同行货量的平均差为每场景 −0.038 笔，区间为［−0.369，0.294］笔。')
p[411].paragraph_format.page_break_before=True
def more(t):return insert(451,t)
sub(451,'5.5.6　同时保护上车时刻与在途时间的服务代价')
more('表5-10的保护重排组共有 3 085 次客单观测。相对接单时首次预计的在途时间，304 次增加超过 5 分钟，另按上车时刻统计，40 次提前超过 5 分钟。两类观测可能重叠。若乘客按首次通知的时刻到站，车辆提前到达也可能需要等候。')
more('沿用表5-11的逐车检查顺序，每轮上限为 1 500 次试插，32 个场景各运行两种路线规则和三档保护条件。第一档限制上车延后，第二档再限制额外在途，第三档还限制提前上车，限额均为 5 分钟，容差 0.006 分钟。各档共用首趟站序、车队和请求流，保留原时间窗与式（3-7）的个人上限。')
more('首次预计在途时间由接单时的下车作业开始时刻减去上车作业结束时刻得到，后续不重置。对尚未上车的既有客单，用候选路线计算两端时刻。若上车操作已冻结，沿用冻结时刻。乘客已在车上时，从实际上车作业结束时刻算起。超过限额时放弃该插法，不撤销原客单。')
cap(451,'表5-12　保护条件对客运时间和动态服务量的影响（32 个场景合计，笔）').paragraph_format.keep_with_next=True
obs=list(csv.DictReader((g/'guard_runs.csv').open()))
rows=[['路线规则','保护条件','提前超限','在途增加\n超限','动态客单','动态货单','其中双窗\n达标货单']]
for arm,label in [('insertion','保序'),('resequence','重排')]:
 for j,name in enumerate(['限延后','再限在途','再限提前'],1):
  group=[q for q in obs if q['arm']==arm and int(q['level'])==j];assert len(group)==32
  rows.append([label,name,*[int(total(k)) for k in ['early','long','dynP','dynF','dynOK']]])
table(451,29,rows,[2.1,2.5,2.1,2.3,2.1,2.1,2.8])
more('前两项偏差均在全天已服务客单中统计，按 5 分钟统一判定。六组上车延后均未超限，已接订单均在闭场前完成。只限上车延后时，保序和重排组分别服务 606 笔和 617 笔客单。在六组共同的 298 笔开场客单中，两组分别有 7 笔和 17 笔在途增加超限。再限在途后，两组均降为零。')
more('以场景 7 的客单 46 为例。仅限延后的重排方案中，上车推迟 4.85 分钟，仍符合要求。但上车后车辆依次接客单 43、送客单 10、取货单 38 和 27，才将该乘客送达。在途时间由预计的 8.26 分钟增至 37.19 分钟。增加在途限制后，该车在客单 46 上车后直接送达，在途时间恢复至 8.26 分钟。')
more('场景 11 的客单 21 则在重排并限制在途后提前 37.26 分钟上车，乘车时长未变。增加提前限制后，上车时刻恢复至首次预计值。这里检验的是车辆安排的时刻变化，仿真未记录乘客提前到站的意愿。')
more('由第一档收紧至第三档，重排组动态完成量由 419 笔降为 400 笔，少完成 16 笔客单和 3 笔货单。平均每场景少完成 0.594 笔，95% 配对区间为［0.344，0.875］笔。两档达标动态货单均为 168 笔，6 个场景增加，6 个减少。从净减数量看，收紧限制主要影响动态客单。')
more('三档下重排比保序分别多完成 15、7 和 6 笔动态请求。第三档平均每场景多完成 0.188 笔，区间为［−0.125，0.531］笔。第三档相对第一档的重排增量每场景减少 0.281 笔，差值区间为［−0.625，0.000］笔。样本中的差距收窄，区间仍包含零。该试验控制试插次数，不能用于推断严格限时下的改善幅度。')
change(452,'保序插入较整趟锁定净增 133 笔动态订单，其中货单 56 笔。与乘客同行的动态货单由 55 笔增至 112 笔。重排再增 24 笔订单，同行货单总量未变。将上车延后限于首次承诺后 5 分钟内时，五次限时重复中重排较保序平均每场景多完成 0.613 笔，约四分之一的重排决策轮次超过 50 毫秒。')
change(453,'在固定试插次数的试验中，同时限制上车提前、延后和在途增加，能够减少已接乘客的时间偏差，也会减少新请求的服务机会。第六章进一步检验交通波动下客货订单能否按计划履约。')
change(711,'在 32 个合成场景中，保序插入途中接入 163 笔，场站组批量从 290 笔降至 260 笔，全天净增 133 笔动态订单，其中客单 77 笔、货单 56 笔。与乘客同行的动态货单由 55 笔增至 112 笔。车队少发 7 趟车，全天仍多行驶 494.71 车公里。')
change(713,'另在每轮 1 500 次试插下，重排组从仅限上车延后改为同时限制提前与额外在途，少完成 16 笔动态客单和 3 笔动态货单，达标动态货单总量不变。第六章固定客运任务、仅动态发布货单，重编后重排比保序每次少完成 0.025 笔达标货单，区间为［−0.111，0.064］笔。在该道路样本中，尚不能确认重排能增加准时配送量。')
change(727,'第二，按订单编号区分在途接纳、行驶中客货同行与全天净增服务。接单时点和实际同行路段分别核算，可以识别场站组批后仍能同车配送的货单。再以首次预计的上车时刻和在途时间为参照，量化保障已接乘客出行对后续接单的影响。')
change(731,'途中接单时，宜将调整后的上车时刻和乘车时长与首次通知逐项比较。若需提前接载，应先确认乘客能否到站。表6-25中，若要求训练场景合并客运达标率不降，32 轮均选中仅载客。放宽至 0.5 个百分点，仍有 9 个留出场景超出限额。因此还需按具体车次核对受影响客单和返场余量。')
change(783,'表6-2c见 revision_20261211/trip_audit.py。按场景、交通复制、策略、车次与订单编号匹配车辆及取送事件。')
change(784,'表5-7至表5-10见 experiments/ch5_stability_20261211。run.py 前四次用种子 26121100 加场景编号，第五次用 26121200 加场景编号。analyze.py 重采样种子为 261211。表5-3a与表5-12见 experiments/service_guard_20261213。replay.py 重建车载订单，guard.py 运行三档保护，check.py 以种子 26121305 按场景配对重采样 20 000 次。')
change(785,'experiments/ch6_joint_20261211 下的 run.py 与 reserve.py 分别运行四组策略和三档裕度。交通种子为 26121100 加场景编号，复制编号为 0 至 29。策略排序种子为 26121100 加复制编号的 32 倍再加场景编号。两批均采用五个单线程进程。')
change(791,'表5-6与表6-2b见 revision_20261211 的 paired.py、analyse.py。synthetic 和 scenario 分别对应确定与随机路时，initial 存首趟站序。区间种子 261211，五个单线程进程按场景与复制随机排列策略。')
change(792,p[792].text.replace('补充对照均以需求场景为配对单位','该目录内对照按需求场景配对'))
doc.save(w/'作者硕士学位论文_动态运力与乘客时间保障修订稿_20261213.docx')
