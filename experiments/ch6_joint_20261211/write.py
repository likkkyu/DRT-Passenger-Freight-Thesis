from pathlib import Path
from docx import Document
from docx.shared import Pt,Cm
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import json,csv
root=Path(__file__).resolve().parent
base=next((root.parents[1]/'deliverables').glob('学位论文_*'))
d=Document(next(base.glob('*第五章限时调度稳定性*.docx')))
ps=d.paragraphs
assert ps[427].text.startswith('6.3') and ps[456].text.startswith('6.5')
read=lambda n:json.loads((root/(n+'.json')).read_text())
m,z,tails=map(read,['means','paired','tails'])
def title(t):
 a.insert_paragraph_before(t,'Heading 3')
def body(t):
 p=a.insert_paragraph_before(t);p.paragraph_format.first_line_indent=Pt(24)
def table(title,rows):
 p=a.insert_paragraph_before(title);p.alignment=1;p.paragraph_format.keep_with_next=True;p.runs[0].bold=True
 t=d.add_table(rows=0,cols=len(rows[0]));a._p.addprevious(t._tbl)
 borders=OxmlElement('w:tblBorders');t._tbl.tblPr.append(borders)
 for edge in ['top','bottom']:
  e=OxmlElement('w:'+edge);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'10');borders.append(e)
 for i,row in enumerate(rows):
  rr=t.add_row();rr._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
  if i==0:rr._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
  for c,tx in zip(rr.cells,row):
   p=c.paragraphs[0];p.paragraph_format.space_after=Pt(2);p.paragraph_format.line_spacing=1.05;p.alignment=1
   r=p.add_run(str(tx));r.bold=i==0;r.font.size=Pt(10);r.font.name='宋体';r._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'宋体')
   if i==0:
    cb=OxmlElement('w:tcBorders');c._tc.get_or_add_tcPr().append(cb);e=OxmlElement('w:bottom');e.set(qn('w:val'),'single');e.set(qn('w:sz'),'5');cb.append(e)
 t.autofit=False
 widths={4:[4.9,3.8,3.8,3.8],5:[3.4,3.2,3.2,3.2,3.2],6:[2.65,2.7,2.7,2.7,2.7,2.75],7:[2.55,2.25,2.25,2.25,2.25,2.25,2.4]}[len(rows[0])]
 for j,w in enumerate(widths):
  t.columns[j].width=Cm(w)
  for cell in t.columns[j].cells:cell.width=Cm(w)
 for row in t.rows[:-1]:
  for cell in row.cells:cell.paragraphs[0].paragraph_format.keep_with_next=True
def f(v,n=3):
 from decimal import Decimal,ROUND_HALF_UP
 return str(Decimal(str(round(v,9))).quantize(Decimal(1).scaleb(-n),rounding=ROUND_HALF_UP)).replace('-','−')
def ci(v,n=3):return '［'+f(v[1],n)+'，'+f(v[2],n)+'］'
def pct(v):return f(v,2)+'%'
def N(v):return str(round(v))
names=['原窗保序','原窗重排','保护保序','保护重排']
keys=['D1-SP','D2-SP','D1-SP-5','D2-SP-5']
q=keys[-1];basekey='20'+q
for j in [408,437]:ps[j].paragraph_format.page_break_before=False
a=ps[405]
body('为检验第五章的服务增量能否在交通波动下兑现，另将表5-7的 32 个合成场景逐一置于中、高扰动下。各策略使用同一组首趟站序、订单、发布时间和答复期限。路时变异系数分别为 0.10 和 0.20，每个场景各取 30 次交通复制。原预约窗与首次上车保护分别搭配保序和重排，共运行 7 680 次。零扰动对照沿用第五章五次重复。表6-1的 16 例单计划试验另作对照，两批样本分别计算。')
body('以全天双窗达标货单数衡量共享运力的兑现程度。货物须在闭场前完成交付，取货服务开始和送达时刻均须符合各自的时间窗上界。另按请求揭示时刻拆分开场已知和动态货单。比较两种策略时，在同一需求场景、同一交通复制内求差。按场景及其内部交通复制两级配对重采样 10 000 次，取第 2.5 与第 97.5 百分位数构成区间。比例按各组分子和分母分别汇总后相减。')
a=ps[427]
title('6.2.3　交通波动下的动态接单与全天货运履约')
body('保序与重排共用每轮 50 毫秒的搜索预算。保护组仅在候选变更时限制既有客单预计上车时刻相对首次确认值的延后，限额为 5 分钟。执行中，路时变化仍可能使乘客晚于该时刻上车。下表将动态完成总量与全天双窗达标货量分别列示，单位为单／次运行。')
rows=[['调度策略','无扰动\n动态总量','中扰动\n动态总量','高扰动\n动态总量','无扰动\n达标货量','中扰动\n达标货量','高扰动\n达标货量']]
for name,key in zip(names,keys):
 rows.append([name]+[f(m[str(cv)+key][metric]) for metric in ['dyn','allOK'] for cv in [0,10,20]])
table('表6-3a　相同需求下的动态完成总量与全天双窗达标货量',rows)
rows=[['策略','已接订单\n综合达标率','上车延后\n超 5 分钟','乘客在途\n超限率','单趟\n超时率','闭场后\n返场率','决策轮次\n超预算率']]
for name,key in zip(names,keys):
 x=m['20'+key];rows.append([name]+[pct(x[k]) for k in ['onTime','over5rate','rideRate','longRate','lateRate','msRate']])
table('表6-3b　高扰动下的订单、乘客、车辆及计算风险',rows)
body('综合达标要求已接订单在闭场前完成并符合双窗，客单还需满足个体在途上限。上车延后和在途超限均按客单计，单趟超时与晚返按实际车次计，超预算按开场之后的决策轮次计。时间可行性核验容差为 0.006 分钟，计算计时直接与 50 毫秒比较。')
exec((root/'comparison.txt').read_text())
title('6.2.4　车次超时的发生阶段与途中承货')
body('以保护重排为例，先按出车时已承诺的取送时刻还原初始站序，计算距 180 分钟上限的余量。再按最终实际站序从离场时刻起用名义路时回放。若这条路线已超时，说明最终站序在名义路时下也难以按时执行。其余超时车次按末站离开时能否预见超时分组。各组互斥。')
def tc(x,k):return N(x['totals'][k])
def stages(k):
 x=m[k];return [tc(x,v) for v in ['trip','long','caseNom','caseEarly','caseLast']]
table('表6-3c　保护重排组实际超时车次的分解（趟）',[['扰动程度','实际车次','超时合计','最终站序\n名义超时','途中累积至\n返场前可见','返场末段\n才超时'],['中扰动']+stages('10'+q),['高扰动']+stages('20'+q)])
x=m[basekey];u=x['totals'];om=z['omit'+q]
body(f"高扰动下，出车余量不足 5 分钟的 {N(u['tight'])} 趟车中，{N(u['startRisk'])} 趟实际超时（{pct(x['tightRate'])}），余量至少 5 分钟的车次超时率为 {pct(x['looseRate'])}。另有 {N(u['noActiveLong'])} 趟超时车次在出车后未再接单。运营者据此可以在发车前识别接续紧张的车次，途中再根据已发生的延误更新返场预计时刻。")
body(f"为估计途中承货占用的时间，保留各趟发车时刻和其余节点的最终相对顺序，移除途中接入货单的取送点，以原随机场重算后续路时。高扰动下共有 {N(u['activeCargo'])} 趟车途中接货。移除后，{N(u['avoided'])} 趟由超时转为按时，{N(u['emerged'])} 趟由按时转为超时。原方案与移除后方案的超时率相差 {f(om[0],2)} 个百分点，95% 区间为 {ci(om,2)}。绕行变化会改变进入路段的时段和冲击。此项回放衡量给定站序下的差异，未模拟拒单后重新调度或对后续车次的影响。")
a=ps[437]
title('6.3.3　在途新增订单的剩余路时检验')
body('车辆出发后，先冻结正在执行的行驶或站点作业。对于保护重排组通过名义检查的在途插单候选，自冻结操作结束后的车辆位置与时刻起，将剩余各段名义路时乘以 1＋α，包括末站至场站的路段。逐站更新到达、等候和作业时刻，已上车乘客沿用实际上车作业结束时刻，直达时间基准与首次上车承诺保持不变。')
body('若取点窗、既有乘客首次上车保护、在途上限、180 分钟单趟时限或闭场返场限制有一项不满足，则放弃该候选。原有订单继续执行。首趟与返场后组批沿用名义规则，新订单首次承诺仍由选中的名义方案确定。实际行驶使用原随机场。该规则只调整在途接单权限，不预先撤销整趟货单。')
body('高扰动下令 α 分别为 0、5%、10% 和 20%。零裕度复用同场景、同交通复制的保护重排结果，其余三组共新增 2 880 次运行。额外检查计入原有的每轮 50 毫秒预算。不同裕度的比较同时反映筛选条件与限时搜索范围的变化。')
a=ps[456]
title('6.4.4　在途接单裕度与实际履约')
variants=[q,'R5','R10','R20']
rows=[['路时增幅','在途接入\n货单','全天完成\n货单','全天达标\n货单','上车延后\n超 5 分钟','乘客在途\n超限率','单趟\n超时率']]
for name,key in zip(['0%','5%','10%','20%'],variants):
 x=m['20'+key];rows.append([name]+[f(x[k]) for k in ['activeF','cargoDone','allOK']]+[pct(x[k]) for k in ['over5rate','rideRate','longRate']])
table('表6-6　高扰动下在途裕度对承货和履约的影响（货量为单／次运行）',rows)
p=a.insert_paragraph_before();p.alignment=1;p.paragraph_format.keep_with_next=True;p.paragraph_format.line_spacing=1.0
p.add_run().add_picture(str(root/'tradeoff.png'),width=Cm(15.7))
p=a.insert_paragraph_before('图6-2　高扰动下全天达标货量与两类履约风险（标注为在途路时增幅）');p.alignment=1;p.runs[0].bold=True
exec((root/'tradeoff.txt').read_text())
title('6.4.5　承货收益的下行风险与价格敏感性')
body('回到相同乘客、相同车次的 32 个道路场景，以每次交通复制的仅载客收支为零点。按式（6-3）逐次计算增量收支。取货单净收入 8 元／单、增量里程成本 1 元／公里、新增超时损失 13.4 元／趟，暂不计迟到赔付。将 960 次回放中收支小于零的比例与至少完成一笔货单时的亏损比例分别列示。')
prices=list(csv.DictReader(open(root/'prices.csv')))
rows=[['承货筛选','平均增量\n收支（元）','收支第 5 百\n分位（元）','全部运行\n亏损率','有交付的\n运行次数','有交付时\n亏损率']]
for p,label in zip([p for p in prices if p['overtimeCost']=='13.4'],['仅载客','零裕度','固定 5 分','固定 10 分','比例 5%','比例 10%','比例 20%']):
 rows.append([label,f(float(p['mean']),2),f(float(p['p05']),2),pct(float(p['loss'])*100),p['deliveredRuns'],pct(float(p['lossIfDelivered'])*100) if p['lossIfDelivered'] else '—'])
table('表6-7　出车前筛选方案相对仅载客的收支分布（假设价格）',rows)
body('固定 5 分钟裕度的平均增量收支最高。与零裕度、固定 10 分钟相比，每次运行分别多 1.05 元和 1.03 元，配对重采样的 95% 区间分别为［−0.63，2.88］和［−0.03，2.46］元。两项差值均有较大不确定性。比例 20% 组仅 90 次运行完成货运，全部运行亏损率虽低，平均收支也仅增加 0.31 元。若运营者希望日常稳定提供配送服务，还需同时考察获得承货机会的频率。')
body('取单笔净收入 4、6、8、10、12 元，公里成本 0.5、1、1.5 元，每趟超时损失 0、10、20、30、50 元，每笔送点迟到损失 0、2、5、10 元，交叉形成 300 组假设。下表固定前两项为 8 元和 1 元，比较表6-7中七种方案的样本平均增量收支。')
rows=[['超时损失\n（元／趟）','迟到赔付\n0 元／单','迟到赔付\n2 元／单','迟到赔付\n5 元／单','迟到赔付\n10 元／单']]
for o in [0,10,20,30,50]:
 rows.append([str(o)]+[{'M0':'零裕度','M5':'固定 5 分','M10':'固定 10 分'}[next(p['plan'] for p in prices if p['price']=='8' and p['kmCost']=='1' and p['overtimeCost']==str(o) and p['lateCost']==str(l) and p['best']=='1')] for l in [0,2,5,10]])
table('表6-8　不同履约损失下平均增量收支最高的出车前方案',rows)
body('每趟超时损失为 20 元时，迟到赔付从 2 元升至 5 元，平均收支最高的方案由固定 5 分钟转为固定 10 分钟。300 组假设中，79 组以仅载客为优，各组合未按市场频率加权。')
a=ps[524]
body('第六章联合试验数据见 experiments/ch6_joint_20261211。run.py 与 reserve.py 分别生成四组策略与在途裕度记录。每个场景的交通种子为 26121100 加场景编号，复制编号为 0 至 29。四组策略按 26121100 加复制编号的 32 倍再加场景编号随机排序。三档裕度另批运行，沿用相同编号。两批均采用五个单线程进程。')
body('audit.py 逐单核对接单、服务与首次承诺，逐段复算随机路时。runs.csv 含随机运行 10 560 条及零扰动运行 640 条。summarize.py 和 contrast.py 采用种子 261211，先抽场景，再在场景内配对抽取复制。比例区间由每次重采样所得比率之差计算。economy.py 从道路回放的 paired.csv、margins.csv 及 ch7_20261211/alpha.csv 生成 prices.csv。')
ps[40].text=ps[40].text.split(' 固定首趟')[0]+' 同一批动态场景在高扰动下，保护重排较保护保序多完成 0.260 单，全天双窗达标货量仅多 0.020 单，95% 区间为［−0.138，0.174］单。'
ps[46].text=ps[46].text.split('Pickups more')[0]+'Under high variability in the same 32 scenarios, protected resequencing completed 0.260 more dynamic requests than protected insertion. The gain in parcels meeting both time windows was 0.020 per run (95% interval, −0.138 to 0.174).'
ps[457].text='首次上车保护下，重排较保序多完成的动态订单从无扰动时的 0.613 单降至高扰动时的 0.260 单，全天达标货量净增仅 0.020 单。高扰动下，保护使重排组上车延后超过 5 分钟的客单占比由 16.56% 降至 10.81%。'
ps[470].text='在第五章同一批 32 个场景的高扰动试验中，保护重排相对保护保序多完成 250 笔动态订单，全天达标货单仅增加 19 笔，平均每次运行增加 0.020 笔，95% 区间跨零。另一批 16 个场景的原窗重排较保序少 7 笔全天达标货单。两组对照均表明，按动态完成总量估算可兑现的准时配送能力会忽略既有订单的履约变化。'
exec((root/'conclusions.txt').read_text())
for p in d.paragraphs:
 if p.text.startswith(('四组对照以场景','动态单计划层使用','表4-6和表4-7以','表6-2c利用','表5-7至表5-10对应','第六章联合试验数据','audit.py','表5-6和表6-2b由')):p.paragraph_format.line_spacing=1.15
d.save(base/'作者硕士学位论文_第六章随机交通联合实验稿_20261212.docx')
