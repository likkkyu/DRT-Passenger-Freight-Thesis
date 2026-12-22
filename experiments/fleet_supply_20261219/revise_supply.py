"""Generate the editable full thesis from the archived Word original without mutating that file."""
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from copy import deepcopy,copy
from zipfile import ZipFile
from pathlib import Path
from lxml import etree as et
import json,re,hashlib,sys
base=Path(__file__).resolve().parent
src=base.parents[1]/'deliverables/学位论文_20261209/作者硕士学位论文_车辆接续与履约验证稿_20261219.docx'
assert hashlib.sha256(src.read_bytes()).hexdigest()=='a35abdaca9e421ec5e8c888a3cf68276ecb8946030b74bd8e36a6b2624bb8e94'
out=Path(sys.argv[1])
assert src.resolve()!=out.resolve()
d=Document(src);ps=[p._p for p in d.paragraphs];ts=[t._tbl for t in d.tables];old=[p.text for p in d.paragraphs]
assert len(ps)==965 and len(ts)==93
tails=ps.copy()
def el(tag,**kw):
 x=OxmlElement(tag)
 for k,v in kw.items(): x.set(qn('w:'+k),str(v))
 return x
def update(x,s):
 assert not x.xpath('.//m:oMath|.//w:instrText|.//w:fldChar|.//w:drawing|.//w:br')
 r=x.xpath('.//w:t');assert r
 r[0].text=s
 for t in r[1:]: t.text=''
 return x
def setp(i,t): update(ps[i],t)
def nextto(i,x):
 tails[i].addnext(x);tails[i]=x;return x
def add(i,s,proto=725):
 p=deepcopy(ps[proto]);assert not p.xpath('.//w:sectPr|.//w:bookmarkStart')
 return nextto(i,update(p,s))
def tab(h,rows,widths):
 assert len(h)==len(widths)
 tb=deepcopy(ts[76]);hdr,reg=tb.xpath('./w:tr')[:2]
 for tr in tb.xpath('./w:tr'):tb.remove(tr)
 grid=tb.find(qn('w:tblGrid'));grid.clear()
 widths=[int(round(x*9220/sum(widths))) for x in widths]
 for w in widths: grid.append(el('w:gridCol',w=w))
 for n,row in enumerate([h]+rows):
  assert len(row)==len(h),row
  tr=deepcopy(reg if n else hdr);model=tr.xpath('./w:tc')[0]
  for tc in tr.xpath('./w:tc'):tr.remove(tc)
  for j,cell in enumerate(row):
   tc=deepcopy(model);pr=tc.find(qn('w:tcPr'));pr.find(qn('w:tcW')).set(qn('w:w'),str(widths[j]))
   p=tc.find(qn('w:p'));pr=p.find(qn('w:pPr'));pr.find(qn('w:jc')).set(qn('w:val'),'center');pr.find(qn('w:spacing')).set(qn('w:before'),'32')
   if n and n<len(rows) and len(rows)<=9 and not p.xpath('./w:pPr/w:keepNext'):pr.insert(0,el('w:keepNext'))
   rp=deepcopy(p.xpath('./w:r/w:rPr')[0])
   for c in p.xpath('./w:r'): p.remove(c)
   r=el('w:r');r.append(rp)
   for k,line in enumerate(str(cell).split('|')):
    if k:r.append(el('w:br'))
    t=el('w:t');t.text=line;r.append(t)
   p.append(r);tr.append(tc)
  tb.append(tr)
 return tb
def table(i,caption,h,rows,widths,note=''):
 add(i,caption,724);nextto(i,tab(h,rows,widths))
 if note:add(i,'注　'+note,736)
from docx.table import Table
from docx.text.paragraph import Paragraph
import patch5
assert not out.exists()
patch5.edit(d)
def cell(i,x,y,s):
 p=Table(ts[i],d._body).cell(x,y).paragraphs[0]
 assert len(p.runs)==1 and not p._p.xpath('.//w:fldChar|.//m:oMath')
 p.runs[0].text=s
cell(4,5,1,'94 例，2 819 笔客单\n1 881 笔货单')
cell(4,5,3,'已排 2 799 笔，未排 20 笔\n另 2 例未纳入')
cell(9,-1,2,'三种策略使用相同开场派遣方案和请求发布序列')
setp(40,'在深圳道路样本池的 32 个场景中，保持乘客归属与站序，不推迟上车、不延长在途且不增加配车时，顺序插单完成 67 笔货单，其中 56 笔取送均按窗。进一步固定出场且返场不延后，只完成 14 笔。在全部 128 个场景中固定运输任务，共享较分运平均节约里程 5.99%，客单在途按场景等权平均增加 0.858 分钟。32 个合成动态场景中，保序插入较整趟锁定多完成 133 笔动态订单，按窗货单增加 55 笔。进一步重排多完成 24 笔，按窗货单仅增加 2 笔。')
setp(41,'按标定路时重编并留出时间，乘客按通知到站时，纯客车次超时率由 25.13% 降至 8.17%。重排接货并预留 20 分钟时，保护后趟发车使 300 次接续中的晚发由 126 次减至 48 次，960 次回放的双窗达标货量由 318 笔减至 236 笔。固定车队上限，每个场景减开一趟会使 958 笔预约中的 143 笔无法安排。双方均承货并保护后趟时，维持车次使达标覆盖率从 70.83% 提高到 83.50%。按每笔交付 8 元计，维持车次每次回放仍多支出 44.993 元，较双方仅载客缩小 0.310 元，95% 区间跨零。维持车次扩大了客运覆盖，货运结余难以稳定补偿增支。')
setp(46,'In 32 Shenzhen scenarios, insertion delivers 67 freight orders, 56 within both windows, while preserving passenger assignments and stop order without extra vehicles, later pickups or longer rides. Fixing departures and disallowing later returns leaves 14 deliveries. Across all 128 scenarios, including these 32, sharing saves 5.99% in mean distance for identical tasks. Mean ride time rises by 0.858 minutes with equal scenario weights. In 32 synthetic scenarios, order-preserving insertion serves 133 more dynamic requests than locking routes at departure, including 55 more freight orders meeting both windows. Resequencing adds 24 requests but only two such freight orders.')
setp(47,'When passengers arrive as notified, replanning with calibrated travel times and buffers cuts passenger-only trip overruns from 25.13% to 8.17%. With resequencing and a 20-minute reserve, protecting the next trip reduces late starts from 126 to 48 in 300 connections. Freight orders meeting both windows fall from 318 to 236 across 960 runs. Under a common fleet cap, cutting one trip per scenario leaves 143 of 958 bookings unassigned. With freight and departure protection under both schedules, retaining trips raises the share of all bookings meeting service commitments from 70.83% to 83.50%. At 8 yuan per delivery, retaining trips still costs an extra 44.993 yuan per run. Freight narrows the gap by 0.310 yuan on average (95% interval, −0.026 to 0.798), providing little support for relying on freight to fund off-peak service.')
setp(364,'在 32 例上车延后不超过 5 分钟的等预算搜索中，原趟保序承运 124 笔，其中 98 笔与乘客同行。增开保序相对原趟保序每场景平均多配 2.875 辆车，新增车次承运 542 笔。在相同发车权限下，重排与保序的达标货量相差不超过 1 笔，重排组在途增加超过 5 分钟的客单多 32 至 34 笔。')
add(364,'在含上述 32 例的 128 例道路样本中，固定运输任务后，共享比分运平均节约里程 5.99%、估算牵引用电 5.94%。先在各场景计算每笔客单的平均在途变化，再对场景等权平均，在途时间增加 0.858 分钟。')
setp(489,old[489].replace('同行货单总量未变。','在途接入的货量仍为 68 笔，场站组批货量增加 5 笔。与乘客同行的货量未变，其中双窗达标量由 109 笔降至 106 笔。'))
setp(493,old[493].replace('再改变乘客到站条件、车次供给和车辆接续。','再改变乘客到站条件、车次供给和车辆接续。最后在相同车队上限下，比较维持车次与减班两种计划的客运覆盖和支出，考察允许双方承货能抵减多少差额。'))
setp(579,old[579].replace('首趟车次','开场派遣车次'))
setp(580,old[580].replace('相同首趟客单','开场已确认客单'))
setp(660,old[660].replace('第6.5.9节再按同车接续执行。','第6.5.9、6.5.10节按同车接续执行。'))
setp(716,'先假定每趟均可独立出场。若确认预约前每个场景少开一趟，其他车次能否接回受影响的乘客？取表6-19重编计划的 958 笔客单。乘客按该计划到站，计划上车须在原窗内且不晚于到站后 5 分钟。')
setp(737,'重排无保护组比纯客组少 4 趟超时，后趟晚发却多 91 次。相对纯客，436 次客单观测由达标转为未达标，仅 8 次反向变化。晚发改变了后趟进入路段的时刻，可能缩短后续等候或改变遭遇的交通扰动。单趟用时从实际出场起算，无法反映出场前等车造成的延误。')
add(739,'对照表6-25b和表6-25f，在各自的出场条件下用重排预留 20 分钟组与纯客组配对。由独立出场改为固定接续、暂不保护后趟，两次试验均交付 345 笔货单，其中 318 笔取送均按窗，累计增程均为 2 551.774 公里。超时趟数差从 0 变为 −4，平均每次少计超时费用 0.056 元。按交付计的结余由 0.217 元升至 0.273 元，增量全部来自这一计时差异。同期达标客单净减少量从 56 次扩大到 428 次，闭场后返场的增量由 0 趟增至 14 趟。')
setp(741,old[741].replace('仍比纯客组少 71 次达标客单观测','相对纯客组仍有 77 次客单观测由达标转为未达标、6 次反向变化，净减 71 次'))
setp(742,old[742].replace('共 2 799 笔已排客单、1 881 笔候选货单、506 趟','2 819 笔客单中已排 2 799 笔、未排 20 笔，另有 1 881 笔候选货单，共安排 506 趟'))
i=746
add(i,'进一步逐次匹配经营结余与乘客履约。重排保护组相对同一交通复制的纯客组，主样本 960 次中有 134 次按交付结算的增量结余为正，其中 38 次至少有一笔原来达标的客单转为未达标，占 28.36%。补充样本 2 820 次中相应为 499 次和 131 次，占 26.25%。两项比例均以出现正结余的回放为分母，描述事后增收与新增失约同时发生的频率，不能当作单名乘客的失约概率。')
heading=add(i,'6.5.10　固定车队下维持车次的成本补偿与履约风险',715)
add(i,'在同一车队上限下，减班可将空出的车辆派给其他车次，也可能失去沿途配送机会。为估计保留一趟客运服务的模拟增支，将表6-25c中保留站序的两套计划分别置于纯客和允许承货两种条件下。每次回放对应一个场景和一个交通复制，对照组共用预约、货单发布时刻和交通随机场。')
table(i,'表6-25h　固定车队下车次供给与承货对照的试验设置',['项目','维持车次','每场景减开一趟'],[
 ['组别（仅限本节）','A 仅载客，B 允许承货','C 仅载客，D 允许承货'],
 ['车次与预约','171 趟，安排 958 笔','139 趟，安排 815 笔'],
 ['配车与接续','161 辆全部使用，接续 10 处','161 辆中用 138 辆，接续 1 处'],
 ['承货规则','B 途中重排，预留 20 分钟，保护后趟','D 与 B 同规则，均不增开车次'],
 ['配对设计','32 个场景，每组 960 次','同一场景各取相同的 30 个交通复制']
],[21,40,39],'车数为各场景分别核定后求和，各场景之间不调车。每组均面对原计划的 958 笔预约，减班未排的 143 笔仍计入覆盖率分母。原未接的 13 笔不在比较范围内。')
add(i,'各场景可用车数取维持组纯客计划从出场到返场后 5 分钟的最大同时占车数。减班时保留其余车次的出场时刻、首站及原乘客相对站序，优先转接更多客单，再按总里程择短。若沿用原车号，5 个场景在计划阶段便赶不上后趟出场。在确认预约前按第6.5.9节的规则重新配车后，两套计划在各场景均能排入同一车队。确认后不再调换车辆，实际出场按式（6-4）执行。减班闲置车辆仍在册，固定费用不变。')
add(i,'629 笔候选货单按表6-19发布。两承货组每轮最多试插 1 500 次，按原上车通知检查 5 分钟延后限制，另用式（6-5）核查后趟出场。四组共回放 3 840 次，维持组与第6.5.9节对应的两组逐次相同。交通扰动及区间算法见附录 L。')
add(i,'以 C 表示按表6-25d口径计算的每次回放平均净支出，下标表示组别。式（6-6）用双方纯客的支出差减去双方承货的支出差，得到货运对维持车次的平均补偿额 S。正值表示差额缩小，能否完全补偿则取决于承货后维持车次是否仍需多支出。')
eq=deepcopy(ps[733]);om=eq.xpath('./m:oMath')[0];sub=deepcopy(om[0]);run=deepcopy(om[1]);om.clear()
for part in ['S = (','A',' − ','C',') − (','B',' − ','D',')']:
 if part in ('A','B','C','D'):
  a=deepcopy(sub);b,c=list(a.iter(qn('m:t')));b.text='C';c.text=part
 else:
  a=deepcopy(run);list(a.iter(qn('m:t')))[0].text=part
 om.append(a)
eq.xpath('.//w:t')[0].text='（6-6）';nextto(i,eq)
table(i,'表6-25i　相同车队上限下四组方案的客运覆盖、货运履约与净支出',
 ['方案','达标客单|（次）','已排|达标率','达标|覆盖率','交付／双窗|（笔）','行驶里程|（公里／次）','净支出|（元／次）'],[
 ['A 维持纯客','24 070','83.75%','83.75%','0／0','255.329','261.163'],
 ['B 维持承货','23 999','83.50%','83.50%','259／236','257.044','260.721'],
 ['C 减班纯客','20 367','83.30%','70.87%','0／0','210.039','215.860'],
 ['D 减班承货','20 356','83.26%','70.83%','90／90','210.656','215.727']
 ],[17,13,12,12,16,16,14],
 '客单达标条件同表6-25c。维持与减班分别有 28 740 和 24 450 次已排客单观测，达标覆盖率均以 28 740 次为分母。货量为 960 次回放合计，净支出按交付每笔 8 元计算，差额用未舍入值求得。')
add(i,'双方仅载客时，维持车次使达标覆盖率提高 12.884 个百分点，95% 配对区间为［11.802，13.918］个百分点。双方承货时，维持车次多保障了 3 643 次达标乘车，平均每次回放增加 3.795 笔。达标覆盖率提高 12.676 个百分点，95% 配对区间为［11.550，13.770］个百分点。对减班无法安排的 143 笔预约，维持时有 3 581 次观测达标。双方都接的预约中，188 次由未达标转为达标，126 次反向变化。覆盖改善主要来自保留乘车机会。')
add(i,'若只看已排客单，两承货组的达标率仅差 0.248 个百分点，区间为［−0.511，1.030］个百分点。减班后超时车次少 1 趟，但总趟次由 5 130 减至 4 170，超时率由 8.15% 升至 10.00%。维持组则面临更多接续，承货后晚发从 35 次增至 48 次，上车延后超过 5 分钟的客单观测由 4 289 次增至 4 342 次。各项风险的分母见表 L-1。')
table(i,'表6-25j　维持车次相对减班的支出、服务增量与货运补偿',
 ['比较条件','达标客单增量|（笔／次）','净增支及 95% 区间|（元／次）','单位增支|（元／笔）','补偿额及 95% 区间|（元／次）'],[
 ['双方纯客','3.857','45.303|［40.622，49.811］','11.745','—'],
 ['双方承货','3.795','44.993|［40.182，49.641］','11.857','0.310|［−0.026，0.798］'],
 ['仅维持时承货','3.783','44.861|［40.041，49.576］','11.857','0.443|［−0.126，1.133］']
 ],[16,16,27,14,27],
 '三行依次比较 A 与 C、B 与 D、B 与 C。单位增支为净增支合计除以达标客单净增量。末列均以双方纯客为参照，第三行未扣除减班也能获得的货运结余。')
add(i,'维持车次比减班多交付 169 笔，其中 102 笔由减班时会停开的车次承运，67 笔由双方都保留的车次承运（表 L-2）。按每笔 8 元计算，平均每次回放多收 1.408 元。相对纯客，维持组因承货平均每次多行驶 1.715 公里，减班组多行驶 0.617 公里，两组超时趟数均未增加。多出的货款扣除两组增程费用之差，平均仅抵减 0.310 元，约占纯客增支的 0.68%。若只比较维持承货与减班纯客，就会将减班也能取得的 0.133 元结余计入维持车次的贡献。')
add(i,'32 个场景中，允许双方承货后有 5 例支出差缩小，26 例不变，1 例扩大。逐一剔除场景，补偿额均值为 0.116 至 0.357 元。两层配对区间仍包含零，且各场景平均净增支均为正。改按取送双窗达标结算，补偿额降至 0.118 元。按交付计费并另计每车小时 10 元，补偿额转为 −0.172 元（表 L-3）。')
add(i,'承货使维持组达标客单净减 71 次，减班组净减 11 次。相较双方纯客，保留车次带来的达标增量少了 60 次，覆盖率优势缩小 0.209 个百分点，区间为［0.035，0.446］个百分点。由于达标增量下降的比例大于净增支降幅，每多保障一笔达标客单的支出反而增加 0.112 元，区间为［0.012，0.257］元。')
add(i,'各趟独立出场时，表6-25d的交付补偿额为 0.079 元。改用固定车队并保护后趟后，补偿额增至 0.310 元。两次试验同时改变了出场约束和接货条件，差异不能单独归因于车辆接续。两种条件下，保留车次均扩大客运覆盖，货运结余均未抵足相应支出。')
setp(502,old[502].replace('同一组首趟站序','相同的开场派遣方案'))
setp(783,old[783].replace('同一批首趟客单','开场已确认的同一批客单'))
setp(786,'按通知到站并固定车辆接续时，重排接货加上后趟发车保护，接续晚发率由 42.00% 降至 16.00%，双窗达标货量由 318 笔降至 236 笔。同源补充样本也出现这一取舍。进一步固定两种供给的车队上限，双方均承货并保护后趟时，维持车次使达标覆盖率提高 12.676 个百分点，仍平均多支出 44.993 元。货运对维持车次的平均补偿额在独立出场和固定车队下分别为 0.079 元和 0.310 元，两项区间均跨零。')
setp(791,old[791].replace('另在 128 个场景中','在包含上述 32 例的 128 个场景中'))
setp(793,old[793].replace('货单 56 笔，其中双窗达标净增','货单 56 笔。双窗达标货单净增'))
setp(794,'进一步重排净增 19 笔客单、5 笔货单。两组在途接入货单均为 68 笔，场站组批货量从 109 笔增至 114 笔。按窗货量净增 2 笔，与乘客同行且按窗的货单却从 109 笔减至 106 笔。仅遵守预约窗时，重排组开场已确认的 298 笔客单中有 37 笔被推迟上车，最长达 29.945 分钟。')
add(794,'将上车延后限制在首次确认后 5 分钟内，五次限时重复中重排比保序每次在 32 个场景合计多完成 19 至 20 笔动态请求。五次共多交付 44 笔动态货单，双窗达标量净增 22 笔，其中分段承运增加 35 笔，同行减少 13 笔，纯货车次不变。32 个场景中有 20 个达标量持平，8 个增加，4 个减少。')
setp(805,old[805]+'在重排保护组相对纯客取得正结余的回放中，两批样本分别有 28.36% 和 26.25% 同时出现新增客单失约。')
setp(806,'固定各场景车队上限，两种供给均按每笔交付 8 元承货并保护后趟时，维持车次把达标覆盖率由 70.83% 提高到 83.50%，其中大部分增量来自减班后无法安排的预约。维持车次每次回放平均多支出 44.993 元，比双方仅载客缩小 0.310 元，95% 配对区间为［−0.026，0.798］元。多保留一趟车可扩大客运覆盖，现有货量和运价尚不足以支撑这部分支出。')
setp(814,'确认预约前应核对减班后仍能服务的客单数。每场景减开一趟，保留其余车次站序时有 143 笔原客单无法安排，允许全车调整仍有 134 笔。在保留站序的纯客比较中，维持车次每多保障一笔达标客单，独立出场时多支出 11.50 元，固定车队接续后为 11.74 元。固定车队下双方均承货并保护后趟时，该值升至 11.86 元。运营者可将这一支出与新增客票净收入和服务补贴对照。')
setp(816,'洽谈配送合同时，应明确计费单位、超窗结算和新增工时的承担方式。按表6-26a的里程费用，乘客按通知到站、重排预留 20 分钟时，每笔交付的保本价在独立出场、固定接续、固定接续并保护后趟三种条件下依次为 7.41 元、7.25 元和 6.37 元。最后一种条件改按双窗达标计费时为 6.99 元。若每新增车小时另计 10 元，保护后趟时两项均升至示例运价 8 元以上，分别为 9.48 元和 10.40 元。上述保本价只核算既定车次承货增加的费用，未计入相对减班多保留一趟的成本。')
setp(819,'固定车队试验在确认后不允许换车、借用备用车或调整发车顺序。主样本中维持车次有 9 个场景发生接续，减班后只剩 1 个场景。94 例同源补充样本检验了后趟保护，未重复四组减班对照，另有两例在既定预算内未找到合规计划。当前结论限于每场景减开一趟、按既定规则重新配车的情形。后续可在不同车队规模和减班幅度下联合确定车次、车辆接续与司机排班，并检验临时换车的作用。')
i=955
app=add(i,'附录 L　固定车队下的车次供给、承运来源与配对核算',715)
add(i,'在附录 G 保留站序的两套名义计划上，按附录 K 的车次分配、随机场与发布规则配对。每一场景两组供给共用按维持计划核定的车队，开场全部车辆可用，最早可用时刻相同时取编号小者。减班后保留原车次编号作为随机场索引，按实际进入路段的时刻取值。实际路时可随路径和进入时段改变。')
add(i,'取送作业各需 3 分钟，周转 5 分钟，单趟时限 180 分钟，第 360 分钟闭场，数值容差为 0.006 分钟。乘客按原通知到站，转接不重置通知时刻。标定均值叠加变异系数 0.20 的对数正态扰动，30 分钟共同冲击方差占比 0.50。交通与货单发布种子分别以 26121100 和 26128931 为基数，各加场景号。')
table(i,'表 L-1　各组的客运延误、占车时间与周转风险',
 ['组别','上车延后|超 5 分钟','在途|超限','晚发／|接续','晚发超|5 分钟','超时／|总趟次','闭场后|返场','平均车分钟|（分钟／次）'],[
 ['A','4 289','408','35／300','20','418／5 130','3','872.830'],
 ['B','4 342','429','48／300','24','418／5 130','4','877.864'],
 ['C','3 760','353','0／30','0','417／4 170','3','724.297'],
 ['D','3 760','364','1／30','0','417／4 170','3','726.437']
 ],[8,14,9,13,12,16,11,17],
 '组别同表6-25h。前两项按已排客单观测统计，可重叠。晚发以同车接续为分母，超时及闭场后返场以总趟次为分母。车分钟按各趟实际出场至返场的时长累计后除以回放次数。')
add(i,'减班的 30 次接续都来自场景 77。同一场景的重复交通扰动不能代表 30 套不同接续计划。减班承货较减班纯客有 12 次达标转未达标、1 次反向变化。与维持组相同，超时趟数没有变化仍可能伴随客单履约下降。')
table(i,'表 L-2　承货组按原车次匹配的交付来源（笔）',
 ['交付来源','交付','双窗达标','同行','同行且|双窗达标','不同|货单数'],[
 ['两组均交付，原车次相同','90','90','54','54','9'],
 ['仅维持交付，减班停开车次','102','91','74','68','10'],
 ['仅维持交付，双方保留车次','67','55','40','30','8'],
 ['维持组总计','259','236','168','152','27']
 ],[37,10,14,10,16,13],
 '按场景、交通复制和货单号配对。末列仅按场景和货单号去重。同行要求乘客与货物在同一正里程路段同时在车。减班组无单独交付的货单。')
add(i,'多出的 169 笔交付观测对应 18 笔不同的货单，146 笔观测取送均按窗，其中 98 笔与乘客同行。减班后停开的车次承担了 102 笔额外交付，其余 67 笔来自场景 17、45 的保留车次。这两趟在减班时分别转接 1 笔和 2 笔客单，接续安排也有变化，现有比较无法单独识别转接的影响。')
add(i,'按每车公里 1 元、每超时趟 13.4 元计支出，每笔可结算货单收入 8 元。双窗计费仅对取送均按窗且在闭场前交付者结算。计时方案对各趟实际出场至返场的时长另计每车小时 10 元。不计客票、补贴、车辆固定费用和未约定的失约罚款。下表均用各行相应的纯客成本作为比较基准。')
table(i,'表 L-3　两种供给均可承货时的维持成本与补偿额（元／次）',
 ['结算方式','纯客增支','承货增支','补偿额及 95% 区间','单位增支变化|（元／笔）'],[
 ['按交付','45.303','44.993','0.310|［−0.026，0.798］','0.112'],
 ['按双窗达标','45.303','45.185','0.118|［−0.273，0.626］','0.162'],
 ['按交付另计时间','70.059','70.231','−0.172|［−0.687，0.240］','0.345']
 ],[22,14,14,28,22],
 '补偿额见式（6-6）。末列为双方承货与双方纯客的单位增支之差。计时方案下，维持与减班两承货组较各自纯客组每次多用 5.034 和 2.140 车分钟。')
add(i,'以场景及其 30 次交通复制为两层，按附录 K 的抽样顺序和种子 261212 同步重抽四组 10 000 次。在每份重抽样本中，以总量之比计算达标覆盖率、补偿比例和单位增支，再计算组间差。各区间取第 2.5、97.5 百分位数。单位增支及分组分析用于解释差异，未作多重比较校正，区间未包括标定误差。')
add(i,'按交付结算，货运补偿占纯客增支的 0.68%，95% 区间为［−0.06%，1.82%］。场景 30 平均每次补偿 6.336 元，按 32 个场景等权折合总体均值中的 0.198 元。可补偿的支出集中在少量场景，按样本均值安排各场景的日常资金会高估多数场景的结余。')
add(i,'复核记录见 fleet_supply_20261219。run_supply.py 生成四组逐次记录，check_supply.py 重建路段、作业与车辆接续，independent.py 从道路矩阵和事件复算覆盖及支出。维持组 1 920 次与原接续记录相同，减班组无接续的 1 860 次与原独立出场结果的共同指标一致。货单来源见 flows.csv，逐次配对差与重抽区间见 pairs.csv.gz、intervals.csv。')
sect=ps[955].find(qn('w:pPr')).find(qn('w:sectPr'));tails[i].find(qn('w:pPr')).append(sect)
num=max(int(u.get(qn('w:id')))for u in d._element.xpath('.//w:bookmarkStart'))+1
for para,name in [(heading,'SupplyComparison'),(app,'AppendixL')]:
 para.insert(1,el('w:bookmarkStart',id=num,name=name));para.append(el('w:bookmarkEnd',id=num));num+=1
# Keep each new table title with its first row. Keep the economic definition with the equation.
for para in d.paragraphs:
 if para.text.startswith(('表6-25h　','表6-25i　','表6-25j　','表 L-','表5-3b　','以 C 表示按表6-25d')):
  para.paragraph_format.keep_with_next=True
with ZipFile(src) as z,ZipFile(out,'w')as zz:
 for m in z.infolist():
  body=et.tostring(d._element,encoding='UTF-8',xml_declaration=True,standalone=True) if m.filename=='word/document.xml' else z.read(m.filename)
  zz.writestr(copy(m),body)
print(out,len(d.paragraphs),len(d.tables),len(d.sections))
