from pathlib import Path
from docx import Document
from docx.shared import Pt,Cm
from docx.table import Table
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from copy import deepcopy
from decimal import Decimal,ROUND_HALF_UP
import csv
root=Path(__file__).resolve().parent
folder=root.parents[1]/'deliverables/学位论文_20261209'
base=next(folder.glob('*模型核验与调度稳健性修订稿*.docx'))
d=Document(base);p=d.paragraphs
assert p[581].text.startswith('6.6') and p[662].text.startswith('作者')
proto=d.tables[54]
s={r['key']:r for r in csv.DictReader(open(root/'summary.csv'))}
c={(r['pair'],r['metric']):r for r in csv.DictReader(open(root/'contrasts.csv'))}
def fmt(x,n=3):
    return str(Decimal(str(x)).quantize(Decimal(1).scaleb(-n),rounding=ROUND_HALF_UP)).replace('-','−')
def ci(a,k,n=3):
    r=c[a,k];return '［'+fmt(r['low'],n)+'，'+fmt(r['high'],n)+'］'
def add(t,i=581,heading=False):
    q=p[i].insert_paragraph_before(t,style=p[576 if heading else 580].style)
    if heading:
        q.paragraph_format.keep_with_next=True;q.paragraph_format.page_break_before=True
    else:
        q.paragraph_format.first_line_indent=Pt(24);q.paragraph_format.widow_control=True
    return q
def head(t):add(t,heading=True)
def app(i,t):
    assert len(p[i].runs)==1 and not p[i]._p.xpath('.//w:instrText|.//m:oMath|.//w:drawing')
    p[i].runs[0].text+=t
def table(name,rows,widths):
    q=p[581].insert_paragraph_before(name);q.alignment=1;q.runs[0].bold=True
    q.paragraph_format.keep_with_next=True
    tb=Table(deepcopy(proto._tbl),d._body)
    p[581]._p.addprevious(tb._tbl)
    while len(tb.rows)<len(rows):tb.rows[-1]._tr.addprevious(deepcopy(tb.rows[-2]._tr))
    assert len(tb.rows)==len(rows)
    for col,w in zip(tb.columns,widths):
        col.width=Cm(w)
        for cell in col.cells:cell.width=Cm(w)
    for j,row in enumerate(rows):
        prop=tb.rows[j]._tr.get_or_add_trPr()
        if not prop.xpath('./w:cantSplit'):prop.append(OxmlElement('w:cantSplit'))
        if not j and not prop.xpath('./w:tblHeader'):prop.append(OxmlElement('w:tblHeader'))
        assert len(row)==5
        for cell,text in zip(tb.rows[j].cells,row):
            q=cell.paragraphs[0];q.paragraph_format.keep_with_next=j<len(rows)-1
            q.runs[0].text=str(text);q.runs[0].font.size=Pt(10)
            for r in q.runs[1:]:r.text=''
arms=['A1','A2','A3','B1','B2','B3']
labels=dict(zip(arms,['A1 原计划锁定','A2 原计划保序','A3 原计划重排','B1 重编锁定','B2 重编保序','B3 重编重排']))
# Preserve all field codes and original section breaks.
app(38,'另在同一批道路场景中交叉比较两种客运计划与三种接单策略。')
p[40].runs[0].text='每轮限时 50 毫秒时，开放保序插入较整趟锁定每场景多完成 4.156 笔动态订单。保护首次上车承诺后，重排较保序的增量从确定路时下的 0.613 笔降至高扰动下的 0.260 笔，全天达标货单仅增加 0.020 笔。在深圳道路场景中，按出租车行程标定路时，在确认预约前重编并留出时间，958 笔客单和 171 趟车保持不变，仅载客超时率从 22.20% 降至 6.49%。货单动态发布时，重编后保序插入和重排每次分别兑现 1.701 和 1.676 笔达标货单。按示例价格对闭场前交付付费，保序承货平均减少 3.045 元。接单前预留 10 分钟使超时率由 12.59% 降至 6.94%，平均增量收支为 0.668 元，95% 区间跨零。'
p[46].runs[0].text='With 50 ms per decision, insertion served 4.156 more requests per scenario than locking trips. With pickup commitments protected, the gain from resequencing fell from 0.613 requests under deterministic travel times to 0.260 under high variability. Only 0.020 more parcels met both windows. Using travel times calibrated from Shenzhen taxi trips, replanning before confirmation retained 958 passenger bookings and 171 trips. Passenger-only overruns fell from 22.20% to 6.49%. With dynamic parcel arrivals, insertion and resequencing on the revised timetable yielded 1.701 and 1.676 on-time deliveries per run. At illustrative prices, paying for all parcels delivered before closing gave an incremental balance of −3.045 yuan for insertion. Reserving ten minutes reduced overruns from 12.59% to 6.94%. The mean balance rose to 0.668 yuan, but its 95% interval included zero.'
app(411,'表6-20进一步考察乘客已全部预约、仅货单动态发布的情形，分开计量保序插入与重排带来的达标货量。')
head('6.5.5　标定路时下的动态承货试验设计')
add('表6-15的原计划（A）和标定留裕度计划（B）各实施整趟锁定（1）、保护保序（2）和保护重排（3）。两种计划在确认预约前分别确定发车和上车时刻，途中不改派乘客。')
table('表6-19　标定路时下六组动态调度试验参数',[
['环节','参数','取值','参数','取值'],
['客运计划','道路场景','32 个','客单／车次','958 笔／171 趟'],
['货运需求','候选货单','629 笔','发布时间','运营开始后'],
['答复规则','提前量','60～150 分钟','答复上限','45 分钟'],
['途中决策','每轮试插上限','1 500 次','上车延后限额','5 分钟'],
['运行约束','单趟时限','180 分钟','站点作业','3 分钟'],
['交通扰动','变异系数','0.20','共同方差占比','0.50'],
['配对回放','时段长度','30 分钟','每场景复制','30 次']],[2.55,3.55,3.1,3.3,3.55])
add('六组客货需求相同，不增开车次。原计划未接的 13 笔客单仍不进入比较。相对取货窗上界均匀抽取发布提前量，受开场时刻截断。答复期最迟止于取货窗上界，过半才可试插，仅已发车且尚未开始返场的车次参与。锁定组只载客。')
add('首段、途中试插和返场统一采用表6-12的标定均值。按第6.1.1节在驶入路段时施加扰动，冻结该段和目的站作业。即使原计划预测超限也保留全部已接客单。个人在途上限仍按原直达时间计算。')
add('保序组只插入新货单的取送点。重排组在逐车试插时还可移动一笔尚未接取的订单。每次调整须满足剩余路线的硬约束，且未冻结客单的预计上车时刻不得晚于本计划首次承诺加 5 分钟。主试验共回放 5 760 次，按场景及场景内交通复制配对重采样 10 000 次。')
head('6.5.6　途中接单与重排的货运增量')
add('表6-20每组含 960 次运行，每次覆盖一场景的全部车次。达标货单须按窗取送并在闭场前交付，合计数包含同一货单的多次交通复制。')
table('表6-20　标定路时下的动态货运服务量',[
['方案','交付合计\n（笔）','达标合计\n（笔）','平均交付量\n（笔／次）','平均达标量\n（笔／次）']]+[[labels[a],s[a]['totalCargo'],s[a]['totalOK'],fmt(s[a]['cargo']),fmt(s[a]['both'])] for a in arms],[3.45,2.85,2.85,3.45,3.45])
add('原计划下，重排相对保序多交付 80 笔，达标量净增 65 笔，平均每次多兑现 0.068 笔，95% 配对区间为［−0.019，0.168］笔。重编后，重排比保序少交付 110 笔，平均差为 −0.115 笔，区间为［−0.223，−0.014］笔。按双窗考核，两组相差 24 笔，平均差缩小为 −0.025 笔，区间为［−0.111，0.064］笔。')
add('重排相对保序的达标货量增量在重编后减少 0.093 笔，增量之差的 95% 区间为［−0.219，0.034］笔。B3 有 399 次接单改变了原站序，其中 347 次改变了乘客站序。B3 平均每次运行有 57.4 轮用尽试插预算，B2 仅有 1.6 轮。检查更多重排位置可能挤占后续车辆的试插机会。')
add('第五章允许客货请求动态出现和返场后组批。本试验固定乘客和车次，锁定组按规则不接货。两种计划下，重排相对保序的达标货量差异均不足以确认其优势。')
head('6.5.7　同一批乘客的实际履约与车次周转')
add('表6-21以每组 5 130 个车次观测计算单趟超时率，以 28 740 个客单观测计算各项客运比例。客单任一超限指上车超过预约窗上界或在途时间超过个人上限。首次承诺延后按各自确认时刻核对，与预约窗超限分列。')
table('表6-21　动态承货条件下的周转风险与乘客履约',[
['方案','单趟超时率\n（%）','客单任一超限率\n（%）','上车延后超\n5 分钟（%）','在途时长 P95\n（分钟）']]+[[labels[a]]+[fmt(s[a][k],2) for k in ['tripPct','eitherPct','latePct','p95']] for a in arms],[3.4,2.85,3.65,2.95,3.25])
add('在相同保序规则下，由 A2 改为 B2，单趟超时率下降 14.11 个百分点，95% 配对区间为［9.98，18.31］个百分点。客单任一超限率下降 10.26 个百分点，区间为［8.62，11.94］个百分点。相应的平均达标货量只相差 −0.005 笔，区间为［−0.403，0.397］笔。采用重排时，重编也使超时率下降 14.58 个百分点。')
add('重编改善了执行条件，但途中承货会占用原有余量。B2 较 B1 每次多完成 1.701 笔达标货单，超时率增加 6.10 个百分点，客单任一超限率增加 0.66 个百分点。B2 和 B3 的在途超限率分别为 2.11% 和 2.21%。两者的超时率及在途超限率均低于第6.4节示例门槛，实际上车延后超过 5 分钟的比例仍在 14% 以上。')
add('若同时要求客单取送达标、闭场前完成、在途合规且不突破首次上车延后限额，B1、B2 和 B3 的客运达标率依次为 85.28%、83.10% 和 83.46%。在途试插只能约束当时的预测，随后出现的交通波动仍会使部分乘客晚于承诺上车。')
head('6.5.8　动态承货的增量收支与返场余量')
add('按表6-12的计价条件，分别以 A1 和 B1 为同一客运计划下的仅载客参照。表6-22的交付结算对闭场前交付的每单支付 8 元，双窗结算只对其中取送均达标的货单付款。两种口径均扣除每车公里 1 元和每新增超时车次 13.4 元，未另计车辆工时。')
table('表6-22　动态承货相对同计划仅载客的平均增量',[
['方案','车公里\n（km／次）','车辆时间\n（分／次）','交付结算\n（元／次）','双窗结算\n（元／次）']]+[[labels[a]]+[fmt(s[a][k]) for k in ['dkm','dduration','full','timely']] for a in arms],[3.45,3.1,3.1,3.2,3.2])
add('按交付结算，B2 每次平均取得货款 15.93 元，新增 14.61 车公里，新增超时 0.326 趟，折合超时损失 4.37 元。按未取整值计算，平均增量收支为 −3.045 元，95% 区间为［−5.458，−0.762］元。B3 为 −3.108 元，区间为［−5.548，−0.892］元。若货款与双窗达标挂钩，两组的缺口均扩大。')
add('B2 的总体收支较 A2 改善 18.97 元，其中仅载客计划的调整已节省 18.50 元。两组承货增量收支相差 0.469 元，95% 区间为［−2.074，3.179］元。重编的主要经济作用来自减少原客运车次的里程和超时损失。')
add('在不施加随机扰动的 32 个场景中，B2 的平均增量收支为 0.370 元，B3 为 −0.497 元。引入扰动后，两组均出现额外超时损失。保持货单位置、预约窗及各次交通复制不变，另抽取四套货单发布时间。五套发布安排下，B2 的平均增量收支为 −3.78 至 −2.64 元，B3 为 −3.50 至 −2.41 元。四个允许承货的方案在五套安排下的样本均值全部为负。')
head('6.5.9　逐次接货前保留返场余量的效果')
add('在每次接受新货单前，用当前车次的预计返场时刻计算式（6-2）的剩余时间，要求距离闭场和单趟时限均至少留有 10 分钟。若不满足，剔除该候选位置。沿用主试验的发布时间、试插预算及交通复制，四种允许承货的方案另回放 3 840 次。')
table('表6-23　途中接货前保留 10 分钟余量的执行结果',[
['方案','达标货量\n（笔／次）','单趟超时率\n（%）','交付结算\n（元／次）','双窗结算\n（元／次）']]+[[labels[a],fmt(s[a+'R']['both']),fmt(s[a+'R']['tripPct'],2),fmt(s[a+'R']['full']),fmt(s[a+'R']['timely'])] for a in ['A2','A3','B2','B3']],[3.45,3.2,3.0,3.2,3.2])
add('重编后采用保序插入，预留 10 分钟使单趟超时率从 12.59% 降到 6.94%，每次少兑现 0.798 笔达标货单。相较不留余量，按交付结算的平均增量收支提高 3.713 元，95% 区间为［1.812，5.899］元。此时相对 B1 仅增加 0.668 元，区间为［−0.898，2.104］元。前一比较支持预留时间可以减少损失，后一比较尚不能确认承货能够稳定增收。')
add('在重编重排组，预留后超时率降至 6.78%，交付结算的平均增量收支为 0.108 元，95% 区间为［−1.239，1.357］元。若按双窗结算，保序和重排的增量均值分别为 −0.465 元和 −0.542 元。原计划即使预留 10 分钟，两组的单趟超时率仍高于 22%。')
add('表6-17在发车前筛选已经编好的混载车次，表6-23在途中针对当前可见货单逐次判断，二者的订单信息、筛选时点与搜索机会不同。出车前保序承货得到的 1.18 元平均结余不能直接用于估计途中接单的回报。运营中应先核验仅载客计划的履约风险，再结合实时剩余时间和结算规则决定是否接货。')
add('将同一批货单改为动态发布后，重编仍降低了载客车次的超时风险。保序插入与重排分别兑现 1.701 和 1.676 笔达标货单。按交付结算，两组相对仅载客每次平均减少 3.045 和 3.108 元。接单前保留 10 分钟使两组增量收支均值转正，95% 区间均跨零。',584)
# Place the dynamic result after the offline summary and keep the original section boundary.
q=p[584]._p.getprevious()
sec=p[584]._p.xpath('./w:pPr/w:sectPr')[0]
p[584]._p.addnext(q);q.find(qn('w:pPr')).append(sec)
add('按标定路时预测途中接货后的剩余行程，保序组的单趟超时率由原计划的 26.71% 降至重编后的 12.59%，平均达标货量从 1.706 笔变为 1.701 笔。重编后进一步允许重排，平均达标货量相对保序改变 −0.025 笔，95% 区间为［−0.111，0.064］笔。固定已接乘客及原车次时，重编的作用主要体现在客运履约。',593)
add('同一批道路场景中，途中保序插入相对重编后的仅载客计划平均减少 3.045 元。接单前保留 10 分钟返场余量后，平均增量收支为 0.668 元，区间仍跨零。出车前与途中两种决策都能通过预留时间减少超时，能够用于补贴客运的货运结余还取决于接单时机、绕行里程和付费条件。',601)
app(607,'六组动态对照假定当前已驶入路段的通行时间已知，且各车次无后续接续任务。若平台只能获得有误差的到达预报，或车辆须赶赴下一趟预约，途中可接货量仍需重新估计。')
# Keep the appendix with its own header.
tail=add('表6-19至表6-23见 experiments/dynamic_calibrated_20261212。simulate.py 读取原计划与留裕度计划，发布时间的随机种子为 7731 加 26121200 加场景编号，另四套依次加 1000。交通种子为 26121100 加场景编号，复制编号为 0 至 29。verify.py 逐段复核，stats.py 按种子 261212 配对重采样，streams.py 和 stream_stats.py 检验发布时间变化。',662)
tail._p.get_or_add_pPr().append(p[660]._p.xpath('./w:pPr/w:sectPr')[0])
dest=folder/'作者硕士学位论文_标定路时六组动态调度对照实验稿_20261212.docx'
d.save(dest)
