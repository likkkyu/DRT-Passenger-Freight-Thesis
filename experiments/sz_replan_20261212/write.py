from docx import Document
from docx.shared import Pt,Cm
from docx.table import Table
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from pathlib import Path
from copy import deepcopy
import csv,json
root=Path(__file__).resolve().parent
folder=root.parents[1]/'deliverables/学位论文_20261209'
file=next(folder.glob('*深圳轨迹标定与留出验证稿*.docx'))
doc=Document(file);p=doc.paragraphs
proto=doc.tables[42]
def edit(i,t):
    assert len(p[i].runs)==1 and not p[i]._p.xpath('.//w:instrText|.//m:oMath|.//w:drawing')
    p[i].runs[0].text=t
def add(t,i=533,heading=False):
    q=p[i].insert_paragraph_before(t,style=p[503 if heading else 505].style)
    f=q.paragraph_format
    if heading:f.keep_with_next=True
    else:f.first_line_indent=Pt(24);f.widow_control=True
    return q
def table(title,rows,widths):
    cap=p[533].insert_paragraph_before(title);cap.alignment=1;cap.runs[0].bold=True
    cap.paragraph_format.keep_with_next=True
    tab=Table(deepcopy(proto._tbl),doc._body);p[533]._p.addprevious(tab._tbl)
    while len(tab.rows)<len(rows):tab._tbl.append(deepcopy(tab.rows[-1]._tr))
    assert len(tab.rows)==len(rows)
    tab.autofit=False
    for col,w in zip(tab.columns,widths):
        col.width=Cm(w)
        for cell in col.cells:cell.width=Cm(w)
    for j,rr in enumerate(rows):
        assert len(rr)==5
        tr=tab.rows[j]._tr.get_or_add_trPr();tr.append(OxmlElement('w:cantSplit'))
        if not j:tr.append(OxmlElement('w:tblHeader'))
        for cell,value in zip(tab.rows[j].cells,rr):
            q=cell.paragraphs[0]
            q.paragraph_format.keep_with_next=j<len(rows)-1
            q.runs[0].text=value
            q.runs[0].font.size=Pt(10)
            for run in q.runs[1:]:run.text=''
def read(f):
    with (root/f).open() as fo:return list(csv.DictReader(fo))
from docx.text.paragraph import Paragraph
from decimal import Decimal,ROUND_HALF_UP
def num(v,k=2):return str(Decimal(str(v)).quantize(Decimal(1).scaleb(-k),rounding=ROUND_HALF_UP)).replace('-','−')
def get(arm,mode,sc='affine'):return data[sc,arm,mode]
data={(r['scenario'],r['arm'],r['mode']):{k:float(v) for k,v in r.items() if k not in ['arm','mode','scenario']} for r in read('summary.csv')}
paid={r['mode']:r for r in read('settlement.csv')}
names={'frozen':'原计划','old':'原车速重编','oldbuf':'原车速留裕度','fit':'标定重编','buffer':'标定留裕度'}
items={'P':'仅载客','M0':'不筛选','M5':'固定5分钟','M10':'固定10分钟','T5':'返场5%','T10':'返场10%','T20':'返场20%','A5':'综合5%','A10':'综合10%','A20':'综合20%'}
heading='6.5　标定路时下的客运计划重编与承货决策'
for i in (90,533):
    el=deepcopy(p[i]._p);p[i]._p.addprevious(el)
    q=Paragraph(el,doc._body);q.runs[0].text=heading
    p[i].runs[0].text='6.6　本章小结'
    if i==90:
        el.xpath('.//w:fldSimple')[0].set(qn('w:instr'),' PAGEREF Replan65 \\h ')
    else:
        el.xpath('./w:bookmarkStart')[0].set(qn('w:name'),'Replan65')
        for sub in el.xpath('./w:bookmarkStart|./w:bookmarkEnd'):sub.set(qn('w:id'),'1650')
edit(532,'在全样本线性估计下，十个方案均未同时达到单趟超时率不超过 15%、客单在途超限率不超过 4% 的示例要求。仅载客车次也已超出这两项门槛，单靠撤下货单难以解决周转问题。下节将路时信息提前到编制客运计划时使用，检验同样的乘客和车次能否获得更可靠的服务。')
add('6.5.1　同一批客单和车次下的重编对照',heading=True)
add('第6.4.8节保持原站序，测量路时估计偏差带来的损失。本节允许调度员在确认预约时刻之前重新分配客单、调整站序和确定发车时刻。逐场景锁定第四章已安排的客单编号及车次数，不得以拒绝乘客或增加车次换取履约率改善。原先未被接纳的 13 笔客单仍不进入比较。')
add('除直接沿用原计划外，另设四组重编方案。两组仍按 25 公里／小时排班，两组采用表6-12的线性路时及相同的边界处理。每种路时下分别比较不另设裕度目标和在选线时优先保留时间裕度两种做法。四组使用相同的初始路线、搜索程序和迭代预算。所有方案实际执行时均采用标定路时和相同的基础随机数。')
table('表6-14　客运计划重编与承货试验参数',[
['环节','参数','设定值','固定条件','取值或范围'],
['需求','道路场景','32 个','原客单／候选货单','958／629 笔'],
['车次','合计车次','171 趟','每趟最低单量','4 笔'],
['运行','单趟上限','180 分钟','运营时段','10:00—16:00'],
['重编','每组每场景','24 000 步','分段搜索','4×6 000 步'],
['客运裕度','上车／在途','各 5 分钟','返场','10 分钟'],
['承货','每场景试探','16 000 次','上车计划延后','≤5 分钟'],
['执行','交通复制','30 次／场景','路时变异系数','0.20']],[2.2,3.2,3.1,3.9,3.5])
add('搜索从原客运计划出发，允许整笔客单跨车次移动、两车互换客单、同车重插取送点和单站移位。各车次保留至少 4 单，最终方案逐趟检查先取后送、分舱载荷、时间窗、在途时长和返场。个人在途上限沿用原直达路时加 30 分钟与 70 分钟中的较小值，避免因改变估计路时而放宽考核标准。')
add('在可行计划之间，以总车公里加时间偏差的加权值选线。下车迟到及较原计划晚于 5 分钟的上车偏差，仅对超出部分每分钟计 0.25 分。留裕度组另计算上车窗、个人在途及返场剩余时间与表6-14目标的差额，每缺 1 分钟计 2 分，车公里每公里计 1 分。返场余量取单趟时限与闭场余量的较小值。权重用于比较候选计划，未计入经营成本。')
add('6.5.2　原客运任务的履约恢复程度',heading=True)
add('表6-15按实际上车是否超过预约窗上界、在途是否超过个人上限逐笔统计，两者同时发生只计一次客单超限。每组有 28 740 条客单服务记录和 5 130 条车次记录。按第6.1.2节方法在需求场景和交通复制两层配对重采样 10 000 次。主结果固定一次客运搜索，另以五组种子检查稳定性。')
r=[['仅载客计划','上车超窗率','在途超限率','客单任一超限率','单趟超时率']]
for a,label in names.items():
    m=get(a,'P');r.append([label]+[num(m[k]) for k in ('pickup','ride','either','overtime')])
table('表6-15　相同标定路况下仅载客方案的履约风险（%）',r,[3.6,2.8,2.9,3.65,2.95])
add('表6-3中，按原车速设定均值且施加高扰动时，单趟超时率为 12.75%，在途超限率为 3.76%。改用标定路时执行原计划，两项比例升至 22.20% 和 6.70%。用标定路时重编后分别降至 15.65% 和 3.96%，周转风险仍高于原水平。与同预算的原车速重编组相比，标定重编使单趟超时率降低 5.91 个百分点，95% 区间为［1.81，10.30］个百分点。')
add('在标定重编时再为客运留出时间，单趟超时率降至 6.49%，在途超限率降至 1.53%。相对原计划，客单任一超限率由 13.16% 降至 2.74%，下降 10.42 个百分点，95% 区间为［8.84，12.05］个百分点。32 个场景的客单任一超限率和单趟超时率均下降。原车速留裕度组也能达到两项示例门槛，在此基础上改用标定路时，超时率进一步下降 4.87 个百分点。')
add('上车窗内的时间偏差仍需单独核对。以各自仅载客计划为准，标定重编组和标定留裕度组实际上车晚于计划 5 分钟以上的比例分别为 10.89% 和 13.27%。后者高出 2.38 个百分点，95% 区间为［1.18，3.68］个百分点。预留时间有利于控制超窗和在途超限，但不保证每位乘客都能更准时地按计划上车。')
add('在标定留裕度组，重编时有 163 笔客单的计划上车时刻较原计划推迟超过 5 分钟。若仍以原计划为承诺，实际晚于原时刻 5 分钟以上的比例为 21.82%。另将这 5 分钟限制作为重编的硬约束，主种子下仅有 19 个场景找到保留全部客单和原车次数的计划，五个种子下分别为 19、19、20、19、18 个。未找到可行计划的场景保留在分母中，搜索结果不能证明无解。')
add('6.5.3　重编后的可共享运力与增量收支',heading=True)
add('固定各组的仅载客计划，采用第四章的原车次保序搜索逐笔插货。货单不得改变已编排的乘客站序，预计上车较本组仅载客时最多推迟 5 分钟。所有组使用同一批货单和同一提案预算。表6-16先不对混载路线追加返场筛选，比较计划接受量与实际达标量。')
r=[['客运计划','计划承货\n（合计／笔）','达标货量\n（单／次）','单趟超时率\n（%）','增量收支\n（元／次）']]
for a,label in names.items():
    m=get(a,'M0');r.append([label,str(round(m['planned']*32)),num(m['both'],3),num(m['overtime']),num(m['income'],3)])
table('表6-16　不同客运计划下原车次保序承货的执行结果',r,[3.6,3,3.1,3.1,3.1])
add('原计划共接纳 124 笔货单，标定重编和标定留裕度分别接纳 74 笔和 72 笔。以标定留裕度组为例，每次达标货量由原计划的 2.672 笔减至 1.782 笔，减少 0.890 笔，95% 区间为［0.443，1.347］笔。单趟超时率则由 41.91% 降至 14.29%。原车速重编组可以排入更多货单，但其中未留客运裕度的一组有 45.40% 的车次超时。计划中能插入的货单数会高估可靠的配送能力。')
add('以下以标定留裕度组为例，比较表6-7的十种承货选择。编排客运时优先选择时间余量充足的路线，接货前再按混载后的余量决定是否承货。固定 10 分钟要求混载后仍有至少 10 分钟返场余量，未达要求的车次恢复本组仅载客站序。两个环节检查同一时限，余量不累加。')
r=[['出车前筛选','达标货量\n（单／次）','单趟超时率\n（%）','在途超限率\n（%）','增量收支\n（元／次）']]
for k,label in items.items():
    m=get('buffer',k);r.append([label,num(m['both'],3),num(m['overtime']),num(m['ride']),num(m['income'],3)])
table('表6-17　标定留裕度计划下的承货筛选与客运风险',r,[3.3,3.2,3.15,3.15,3.1])
add('表6-16和表6-17的增量收支均以各自仅载客计划为参照，价格沿用表6-12。例如，综合 20% 组平均每次交付 0.031 笔货单，虽无双窗达标货单，仍按闭场前交付计费。不再筛选时，平均每次交付 2.250 笔货单，增加 13.746 车公里和 0.417 趟超时，增量收支为 −1.33 元，95% 区间为［−3.49，0.75］元。单趟超时率的 95% 区间为［11.89%，16.81%］，其上界超过 15% 的示例门槛。')
add('在标定留裕度组要求承货后保留 10 分钟返场余量时，32 个场景中有 14 个仍可承货，共接纳 22 笔货单。每次平均交付 0.688 笔，其中 0.517 笔取送均达标。增量里程降至 3.856 车公里，新增超时降至 0.034 趟。按未取整的结果计算，平均增量收支为 1.18 元，95% 区间为［0.33，2.05］元。960 次回放中有 420 次实际交付货物，这些回放中有 20.71% 发生增量亏损。')
add('固定 10 分钟组比不筛选组平均少兑现 1.266 笔达标货单，增量收支提高 2.51 元，95% 区间为［0.60，4.63］元。逐次留出一个需求场景，用其余场景按平均收支选规则，固定 10 分钟入选 32 次。但其相对返场 5% 的平均收支优势仅为 0.41 元，95% 区间为［−0.42，1.32］元，尚不足以确定唯一优选规则。')
add('新旧计划均按固定 10 分钟筛选，可以单独看出重编的影响。与表6-12的原计划相比，单趟超时率从 24.97% 降至 7.13%，在途超限率从 7.76% 降至 1.72%。平均每次少兑现 0.479 笔达标货单，95% 区间为［0.056，0.927］笔。两组货运增量收支分别为 1.124 和 1.183 元，重编后仅提高 0.059 元，95% 区间为［−1.883，1.890］元。客运履约明显改善，现有样本还不能确认相同筛选规则下货运净收益提高。')
add('经营评价需要区分重新排班节约的成本和货运带来的收入。以原计划仅载客为共同参照，标定留裕度组仅载客时每次平均节省 18.50 元，按固定 10 分钟筛选后总改善为 19.69 元。货运贡献为两者未取整的差额 1.18 元。若其他价格不变，每笔货单只在双窗均达标时取得 8 元、其余交付收入为零，货运贡献降至 −0.18 元。该算例未计改约成本和乘客时间价值。')
add('6.5.4　搜索重复与交通扰动敏感性',heading=True).paragraph_format.page_break_before=True
add('四组重编各用五个搜索种子，货单提案种子与执行路况保持不变。640 次客运搜索中，638 次在预算内找到合格计划。按数据编号，场景 108 在标定重编和标定留裕度组各有一次未找到合格计划。表6-15至表6-17保留主种子的全部 32 个场景。比较种子波动时只取各组五次均可行的 31 个共同场景。')
add('在这 31 个场景中，标定留裕度组仅载客时的单趟超时率为 5.42% 至 6.63%。不筛选承货车次时，五次平均增量收支均为负，介于 −3.06 与 −1.07 元之间。采用固定 10 分钟筛选后，五次平均增量收支为 0.32 至 1.62 元，单趟超时率为 5.86% 至 7.11%。上述范围反映搜索结果的波动。')
r=[['执行路时','仅载客\n超时率（%）','承货后\n超时率（%）','承货后在途\n超限率（%）','增量收支\n（元／次）']]
for sc,label in [('early','前时段线性'),('half','等权平均'),('affine','全样本线性'),('wide','增大离散度')]:
    m=get('buffer','M10',sc);r.append([label,num(get('buffer','P',sc)['overtime']),num(m['overtime']),num(m['ride']),num(m['income'],3)])
table('表6-18　承货后保留 10 分钟返场余量的路时敏感性',r,[3.4,3.05,3.05,3.3,3.1])
add('表6-18重新使用主种子的 32 个场景，沿用表6-13的四种执行路时，保持客运计划及承货选择不变。将变异系数从 0.20 放大到 0.389，承货后单趟超时率升到 16.30%，在途超限率升到 5.09%，均高于示例门槛。此时仅载客的在途超限率已达 4.83%。对于波动较大的运营日，还需按当日可靠性要求调整客运路线。')
edit(536,'在同一批深圳道路场景中，用标定路时重编并为客运留出时间，单趟超时率从原计划的 22.20% 降至 6.49%。若按原车次直接承货，超时率回升至 14.29%。进一步要求混载后保留 10 分钟返场时间，超时率为 7.13%，每次平均兑现 0.517 笔达标货单。按闭场前交付结算时，货运平均增加 1.18 元，但改为按双窗达标结算后，平均减少 0.18 元。')
edit(116,p[116].text.replace('后者固定乘客与车次以识别承货代价','后者固定客单与车次数，对比沿用原计划和重编计划的承货代价'))
edit(40,'在 32 个动态场景中，保序插入较整趟锁定每场景多完成 4.156 单。保护首次上车承诺后，重排较保序的动态完成量增幅由确定性路时下的 0.613 单降至高扰动下的 0.260 单，后者全天达标货量仅增加 0.020 单。另在深圳道路场景中，按出租车载客行程估计路时，在预约时刻确认前重编并为客运留出时间，保留原有 958 笔客单和 171 趟车，单趟超时率由 22.20% 降至 6.49%。要求承货后保留 10 分钟返场余量，单趟超时率为 7.13%，每次平均兑现 0.517 笔达标货单。示例价格下，按闭场前交付或按取送均准时结算，货运平均增量收支分别为 1.18 元和 −0.18 元。')
edit(46,'Across 32 dynamic scenarios, insertion served 4.156 more requests per scenario than locked trips. With pickup commitments protected, the gain from resequencing fell from 0.613 requests under deterministic travel times to 0.260 under high variability, with only 0.020 additional on-time deliveries per run. In a separate Shenzhen road-network simulation, travel times were estimated from occupied taxi trips. Replanning before pickup confirmation with passenger and turnaround time margins retained 958 bookings and 171 trips and reduced trip overruns from 22.20% to 6.49%. Requiring ten minutes of remaining slack after parcel insertion yielded a 7.13% overrun rate and 0.517 on-time deliveries per run. At illustrative prices, the incremental balance was CNY 1.18 when all deliveries before closing were paid and −0.18 when payment required both time windows to be met.')
add('若在确认上车时刻前重新编排，按标定路时选线并为客运留出时间，原有 958 笔客单的上车超窗或在途超限比例从 13.16% 降至 2.74%。保序承货的计划货量由 124 笔降至 72 笔。若再要求承货后保留 10 分钟返场余量，则有 14 个场景可以承货，合计接纳 22 笔。按示例价格计算，每次平均收支较原计划仅载客改善 19.69 元，其中仅重编客运计划已节省 18.50 元。',549)
edit(555,'运营者可在确认预约时刻前留出客运服务与车辆周转所需的时间，再检查承货后剩余的返场时间。已确认的预约需另行处理。标定留裕度组有 163 笔计划上车时刻比原计划推迟超过 5 分钟，直接替换原计划会影响这些乘客的安排。配送协议也会影响接单选择。在本文示例中，仅对取送均达标的货单付费时，表6-17的九种承货规则平均增量收支均为负。')
edit(558,'载客行程标定采用出租车的状态转换时刻及道路最短路距离，未观测公交实际行驶路径和各站停靠时间。现有样本支持按车辆和前后时段留出检验，缺少可对齐的多个运营日。第六章重编结果来自给定路时模型下的配对回放，后续应按日期分开标定与检验样本，利用公交到离站记录验证周转时间和承货收益。')
add('表6-14至表6-18的程序与记录位于 experiments/sz_replan_20261212。plan.cpp 生成客运计划，主种子为 261212 加场景编号，另四次依次加 1000。insert.py 按第四章种子插货，execute.py 按第六章原交通复制编号回放。stats.py 输出配对结果，seeds.py 保留重复试验中未找到合格计划的记录，audit.py 核对预约约束和两种货运结算方式。',610).paragraph_format.keep_together=True
p[555].paragraph_format.widow_control=True
doc.save(folder/'作者硕士学位论文_标定路时重编与承货实验稿_20261212.docx')
