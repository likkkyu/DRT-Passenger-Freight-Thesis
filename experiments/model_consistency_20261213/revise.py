from pathlib import Path
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from copy import deepcopy as cp
from docx.shared import Pt,Cm
from docx.oxml.ns import qn
import csv,hashlib
g=Path(__file__).resolve().parent;d=g.parents[1]/'deliverables/学位论文_20261209'
w=Path('/tmp/ky_model13');w.mkdir(exist_ok=True)
src=next(d.glob('李*客运承诺与排班约束修订稿*docx'))
assert hashlib.sha256(src.read_bytes()).hexdigest()=='539119ac9cef1e53b0538c386c3f118357b62bdbda8084ed3b4ad880b3ce414f'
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
def table(i,template,rows,widths):
 t=Table(cp(doc.tables[template]._tbl),doc._body);p[i]._p.addprevious(t._tbl)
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
change(40,p[40].text.replace('里程仍增加 124.69 公里。','增加 124.69 车公里。同一排班下枚举取送组合，最多完成 17 笔，均达标。'))
change(46,p[46].text.replace('With departures fixed and no later returns allowed, all 14 deliveries meet both windows. They use existing waiting time but add 124.69 km.', 'Fixing departures and barring later returns leaves 14 on-time deliveries at an extra 124.69 km. Enumerating freight sequences under these constraints yields at most 17 deliveries, all on time.'))
p[166].runs[-1].text+='第六章标定路时后，式（3-5）采用更新的行驶时间，式（3-7）仍按原直达时间核定个人在途上限。'
p[193].runs[-1].text=p[193].runs[-1].text.replace('调度员只能使用当前已发布的请求，并须在答复截止前确认或拒绝。','式（3-19）给出可见请求和待答复请求的期限。已确认的客单不再参与接单决策。')
m=p[196]._p.xpath('.//m:t')[-1];assert m.text=='⌀';m.text='∅'
change(315,p[315].text.replace('对于保留原客运车次的运营者，本实验中可直接归于既有车次的承货量约为每例四单。','保留车次数量、允许调整出入场时刻时，原车次平均每场景承运约四单。'))
title(339,'4.5.7　固定排班下可承运货量的枚举核验').paragraph_format.page_break_before=False
def add(t):return insert(339,t)
add('按取件期限接下第一笔货单后，车辆可能失去同时承接另外两笔货单的机会。为估计这种损失，选取表4-9中固定出场且返场不延后的两组，保留 171 趟车的乘客归属、站序和原行驶时间。每站按式（3-5）尽早服务，不另行安排等待。')
add('逐趟枚举下一客运站、尚未取件的货单取点及已取货单的送点，按第三章约束检验。对每种可承运的货单集合，保留取送达标量最高的路线。再逐趟合并没有重复货单的集合，先求每个场景的最大完成量，完成量相同时取达标量较大者。全程不设试插次数上限。')
cap(339,'表4-10　固定排班下顺序插单与枚举结果的比较（32 个场景）').paragraph_format.keep_with_next=True
res=list(csv.DictReader((g/'results.csv').open()))
rows=[['两项限额\n（分钟）','可承货场景\n（个）','顺序插单\n完成／达标','枚举结果\n完成／达标','可承货场景中\n达到最大量（个）','少完成\n（笔）']]
for lim in ['0','5']:
 v=[z for z in res if z['lim']==lim and float(z['tol'])>0]
 total=lambda key:sum(int(float(y[key])) for y in v)
 pos=[z for z in v if int(z['maximum'])]
 rows.append([lim,len(pos),f"{total('base')}／{total('baseok')}",f"{total('maximum')}／{total('timely_at_max')}",sum(int(z['maximum'])==float(z['base']) for z in pos),total('maximum')-total('base')])
table(339,41,rows,[2.0,2.6,2.7,2.7,3.8,2.2])
add('货量按笔计。零限额下，22 个场景无可行货单。其余 10 个中，顺序插单仅在场景 30、65 和 91 各少完成 1 笔。两项限额均为 5 分钟时，最多完成 25 笔，其中 24 笔达标。容差由 0.006 分钟降至零，各场景最大值不变。')
add('场景 65 第 5 趟车在客单 33 下车至客单 10 上车之间取送货单 48，多走 10.62 公里。若在同一段等候时间先取 50、再取 19，依次送达 19 和 50，则多走 10.75 公里。两单均达标，返场时刻不变。')
add('上述最大值仅适用于给定货单、客运排班、站序和确定性时刻递推。')
change(340,'仅限制上车不推迟，平均在途时间仍增加 0.734 分钟。两项时间均不得增加时，按首站定出场可完成 78 笔，64 笔达标。固定出场且返场不延后，顺序插单完成 14 笔，枚举最多完成 17 笔，均达标。')
change(617,'客单在开场前已确认。货单按取件窗上界随机提前发布，最早为开场后 0.001 分钟。按式（3-19）确定答复期限，答复期过半方可试插。仅已发车且未启程返场的车辆参与，当前路段和目的站作业冻结。保序组维持原站序，重排组另可移动一笔尚未接取的订单。剩余路线须满足硬约束，未冻结乘客的预计上车时刻至多晚于首次承诺 5 分钟。执行时保留全部客单并记录实际超限。')
change(622,'重编后，保序与重排每次平均完成 1.701 和 1.676 笔达标货单。B3 较 B2 少交付 110 笔，每次少 0.115 笔，差值区间为［−0.223，−0.014］笔。其中，交付但未达标的货单由 279 笔减至 193 笔，减少 86 笔。达标货单仅少 24 笔，平均差为 −0.025 笔，区间为［−0.111，0.064］笔。按双窗考核，尚不能确认保序与重排孰优。')
change(632,p[632].text.replace('每笔 8 元','每笔按式（6-3）的净收入计 8 元'))
change(635,p[635].text.replace('每次平均取得运费','按交付结算每次平均取得货运净收入'))
change(641,'预留 10 分钟后，B2 按交付结算比不预留每次改善 3.713 元，区间为［1.812，5.899］元。相对 B1 则仅增加 0.668 元，区间为［−0.898，2.104］元。按双窗结算，1 003 笔交付中有 136 笔不计收入，每次少计 1.133 元，增量降至 −0.465 元，区间为［−2.224，1.158］元。预留后的 B3 按交付结算增加 0.108 元，区间为［−1.239，1.357］元，按双窗结算减少 0.542 元。原计划两组预留后的超时率仍超过 22%。')
change(642,'预留能减少 B2 的承货损失，尚不能确认其相对仅载客稳定增收。附录 E 显示，预留后的 B2 在 960 次回放中有 338 次按交付结算增收，其中 67 次有客单由上车守约转为超限。全部 119 次出现新增超限的回放中，107 次的超时车次数没有增加。与表6-17出车前筛选整趟计划不同，途中逐单接货还需跟踪乘客的上车承诺。')
change(697,'重编后在途保序承货，预留 10 分钟使超时率从 12.59% 降至 6.94%，达标货量从每次 1.701 笔降至 0.903 笔，客运综合达标率仍低于仅载客 0.93 个百分点。相对仅载客，按交付和双窗结算每次分别增收 0.668 元和减收 0.465 元，两项区间均跨零。要求客运达标率不下降时，逐场景留出检验均选中仅载客。跨日检验中，若纯客计划已大范围超时，单靠收紧承货条件难以恢复客运履约。')
change(701,p[701].text+'在相同排班和站序下，枚举最多完成 17 笔，增量来自 3 个原本已能承货的场景。')
insert(799,p[799].text,798)
insert(799,'附录 E　承货组合与回放履约的配对核验',794)
def more(t):return insert(799,t,798)
more('表4-10按车次保留可行货单集合。第一种程序用有向最短路时作下界，剔除单笔货单也来不及完成的取送位置。筛选时按允许的最晚上车时刻加上车作业和最长在途时间放宽下车期限。完整路线按原路时逐站核算。另一程序直接枚举下一站，不作单笔位置筛选。')
more('两档客运限额和两档容差共核对 684 组车次。两种程序得到的 1 008 条车次与货单集合记录逐项一致，包含空集及不同条件下的重复记录。再按场景遍历各车次集合的组合，排除重复承运。各场景最大完成量与最大达标量均与逐趟合并结果一致。')
more('表 E-1 以同计划仅载客为参照，按场景、交通复制与客单编号匹配。仅载客时上车延后不超过 5 分钟，承货后超过该限额，记为新增上车超限。每次回放有一笔或多笔新增超限均计一次。超时未增指超时车次总数未超过参照组。')
cap(799,'表 E-1　承货增收与新增上车超限同时出现的回放次数（每组 960 次）').paragraph_format.keep_with_next=True
rows=[['承货组','新增上车\n超限','其中超时\n未增','交付结算\n增收','其中新增\n上车超限','双窗增收／其中\n新增上车超限']]
for v in csv.DictReader((g/'joint6.csv').open()):
 rows.append([v['arm'],v['affected'],v['no_more_ov_but_affected'],v['pos'],v['pos_bad'],v['posT']+'／'+v['posT_bad']])
table(799,20,rows,[1.9,2.4,2.4,2.7,2.6,4.0])
more('后缀 R 表示预留 10 分钟。增收指按表6-22价格计算的增量收支为正。各列均以回放为单位，不等于客单数量。未出现新增上车超限的回放仍可能发生在途超限。相同需求重复观测，表中比例不能直接用作实际运营日的违约概率。')
change(799,'复核程序位于 experiments/model_consistency_20261213。表4-10见 gap.py、independent.py 和 verify.py，表 E-1 见 pair6.py。')
change(342,'以上货单均在出场前已知。第五章考察车辆发车后还能接纳多少新订单。')
doc.save(w/'作者硕士学位论文_运力边界与履约核验稿_20261213.docx')
