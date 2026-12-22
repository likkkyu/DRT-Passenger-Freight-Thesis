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
tmp=Path('/tmp/ky_cost12');tmp.mkdir(exist_ok=True)
src=next(D.glob('李*全篇复核*docx'))
dest=tmp/'作者硕士学位论文_跨日路速与承货成本检验稿_20261212.docx'
d=Document(src);p=d.paragraphs;proto=d.tables[62]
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
sources=json.loads((F/'sources.json').read_text())
def cite(q,nums):
 runset=[cp(k._r) for k in p[102].runs[1:6]]
 instr=runset[1].xpath('.//w:instrText')[0];z=json.loads(instr.text[instr.text.index('{'):])
 lab='['+','.join(map(str,nums))+']'
 z['citationID']='dC26'+str(nums[0])+'sz'
 z['properties']['formattedCitation']=z['properties']['plainCitation']=lab
 root=z['citationItems'][0]['uris'][0].rsplit('/',1)[0]
 z['citationItems']=[dict(id=v['id'],uris=[root+'/'+v['key']],itemData=v['itemData']) for v in [sources[i-32] for i in nums]]
 instr.text=' ADDIN ZOTERO_ITEM CSL_CITATION '+json.dumps(z,ensure_ascii=False)+' '
 runset[3].xpath('.//w:t')[0].text=lab
 for r in runset:q._p.append(r)
def sec(title):
 q=add(647,title,True)
 if title.startswith('6.6.1　'):
  q.paragraph_format.page_break_before=False
  q.paragraph_format.space_before=Pt(2)
  q.paragraph_format.space_after=Pt(2)
def newheading(name):
 t=cp(p[92]._p);t.xpath('.//w:t')[0].text=name
 t.xpath('.//w:fldSimple')[0].set(qn('w:instr'),' PAGEREF ThesisHCOST '+chr(92)+'h ')
 p[92]._p.addprevious(t)
 u=cp(p[647]._p);u.xpath('.//w:t')[0].text=name
 u.xpath('.//w:bookmarkStart')[0].set(qn('w:name'),'ThesisHCOST')
 for v in u.xpath('.//w:bookmarkStart | .//w:bookmarkEnd'):v.set(qn('w:id'),'980')
 p[647]._p.addprevious(u)
 p[92].runs[0].text='6.7　本章小结';setp(647,'6.7　本章小结')
newheading('6.6　承货成本与跨日路速的敏感性检验')
def para(t):return add(647,t)
for i in (620,643,644,645):setp(i,p[i].text.replace('货款','运费'))
setp(41,'在标定路时的主试验中，确认预约前重编使仅载客车次超时率由 22.20% 降至 6.49%。途中保序承货时，预留 10 分钟使超时率由 12.59% 降至 6.94%，每次达标货量由 1.701 笔降至 0.903 笔，客运综合达标率仍比仅载客低 0.93 个百分点。按每笔 8 元计，交付结算和双窗达标结算的平均增量收支分别为 0.668 元和 −0.465 元。引入深圳跨日路速变化后，重编仍降低超时率，部分承货方案的收支方向随路速参照期改变。')
setp(47,'In the main simulation, replanning before confirmation reduced passenger-only trip overruns from 22.20% to 6.49%. For order-preserving insertion, a ten-minute buffer reduced overruns from 12.59% to 6.94% and orders meeting both windows from 1.701 to 0.903 per run. Passenger compliance remained 0.93 percentage points below the passenger-only baseline. At 8 yuan per freight order, the mean incremental balance was 0.668 yuan for deliveries before closing and −0.465 yuan when both time windows applied. Under daily speed variations from Shenzhen, replanning still reduced overruns, but the sign of the freight balance depended on the reference period.')
sec('6.6.1　单位里程成本与货运结算门槛')
cite(para('表6-24按每车公里 1 元计费。取世界银行深圳巴士集团案例中纯电动公交前四年运营数据，以含充电服务费的加权电价 0.8576 元／千瓦时折算电费，加上维护费，得到表6-26。'),[32])
tariffs=[94,92,98,104];maint=[75,152,211,242]
table(647,'表6-26　深圳纯电动公交的单位里程费用参照值',[
['使用年份','耗电量\n（千瓦时／百公里）','电费\n（元／公里）','维护费\n（元／公里）','合计\n（元／公里）']]+[[str(j+1),e,fmt(e*.8576/100),fmt(k/1000),fmt(e*.8576/100+k/1000)] for j,(e,k) in enumerate(zip(tariffs,maint))],[2.4,4.3,3.1,3.1,3.1])
para('四年等权均值为 1.002 元／公里。车型和维护合同会影响费用，该值仅作量级参照，不能直接作为需求响应式公交的边际成本。')
para('按四年均值重算表6-24，新增成本之和除以可结算货单总数即为保本单价。B3 预留 20 分钟时，按交付和双窗结算分别需 6.39 和 7.04 元／笔。每车小时另计 10 元时，门槛升至 9.64 和 10.60 元／笔，此时分年测算的交付门槛为 8.87 至 10.48 元／笔。')
para('B2 预留 10 分钟且不另计工时，假设每趟超时损失为 0、13.4、26.8 元。交付门槛依次为 7.07、7.37、7.68 元／笔，双窗门槛为 8.17、8.53、8.89 元／笔。按每笔 8 元计，三档均为交付结算有结余、双窗结算有缺口。')
cite(para('济宁市交通运输局披露，邹城乡镇客货邮线路按每件 0.15 元结算运费。'),[33])
para('本文每笔任务含一对取送点及相应时窗。件价不能直接代入，8 元也仅为示例。运营者需核实每笔件数、装卸工时和分成，再比较合同收入与保本单价。')
sec('6.6.2　深圳罗湖跨日路速变化的引入')
cite(para('为考察跨日路速变化，另取 Zhao 等的深圳罗湖出租车路速数据。样本覆盖 2015 年 1 月的 156 条道路，采样间隔为 15 分钟。公开矩阵含 2 976 行和 156 列。'),[34,35])
para('文件未附逐行时间戳。假定首行从零时开始，按文件顺序每 96 行划分一个样本日。下文的日序仅表示矩阵中的顺序。以前 21 个样本日为参照，后 10 个样本日作压力检验。10 时至 16 时共 24 个时段。全矩阵零值占 24.76%，成因未知，不用于计算速度比。保留参照期内该时段正值覆盖率不低于 90% 的 93 条道路。')
para('逐路逐时段计算参照期正路速的中位数，除以留出日同路同时段的正路速，再对道路取中位数，作为该时段的共同路时倍率。留出日间各时段至少有 82 条道路参与。倍率大于 1 表示相对于参照期行驶变慢。图6-4将相同算法用于全部样本日以检查参照期内的变化。')
figure(647,7,'图6-4　以前 21 个样本日为参照的日间平均路时倍率',14.6)
para('比较前 10 个与随后 11 个样本日，93 条道路中有 85 条的日间正路速中位数下降。仅凭矩阵无法区分交通变化与数据处理差异。考虑到这一突变，另以第 11 至 21 个样本日为参照，保持道路集合不变。该分段为事后敏感性分析。')
para('同一批留出时段在两种参照下的平均倍率分别为 1.190 和 1.007。采用较长参照期时，将道路覆盖率门槛改为 80%、95% 和 100%，均值依次为 1.194、1.193 和 1.178。参照期选择的影响大于上述道路筛选差异。')
sec('6.6.3　不同路速参照期下的客运履约与承货收益')
para('固定表6-19的客运计划、请求流和试插预算，仅改变实际行驶时间。以驶入路段时所在的 15 分钟时段选取共同倍率，另保留主试验的路段随机项。对照组将共同倍率固定为 1。三组共用相同的路段随机数生成规则，未进入路段仍按原标定均值试插。')
para('每组复用 32 个场景和 10 个留出日，每个组合做 3 次路段扰动复制。比较原六组和 B2、B3 各预留 10、20 分钟的四组，合计 28 800 次。表6-27列出与客运重编和 20 分钟预留直接相关的方案。收支按表6-22的示例价格计算，各承货方案见附录 D。')
z={(x['mode'],x['arm'],int(x['reserve'])):x for x in read('summary.csv')}
modes=[('paired','固定为 1'),('external','第 1 至 21 日'),('recent','第 11 至 21 日')]
def short(k,a,b):
 v=z[k,a,b];return [fmt(v['over'],2),fmt(v['ok'],2),fmt(v['full'])]
table(647,'表6-27　跨日路速压力下的配对结果（每行 960 次）',[
['共同倍率参照','方案及余量\n（分钟）','车次超时率\n（%）','客运综合\n达标率（%）','交付增量收支\n（元／次）']]+[[label,a+'　'+str(r),*short(k,a,r)] for k,label in modes for a,r in [('A1',0),('B1',0),('B3',20)]],[3.75,2.85,2.9,3.2,3.3])
para('两种参照期下，10 个留出日中仅载客的重编计划超时率均低于原计划。较长参照期下，重编将超时率从 63.43% 降至 57.12%，客运综合达标率仍仅为 37.12%。此时即使停止承货，也需重新核验客运计划本身。')
para('较短参照期下，B1 的车次超时率为 3.43%，B3 预留 20 分钟后超时率相同，客运综合达标率仍降约 0.31 个百分点。固定倍率对照仅含路段扰动，表6-21另有随机公共扰动，两表的绝对超时率不可直接相减。')
sec('6.6.4　跨日收支差异与接单条件')
para('同一套客运计划下，将重排预留 20 分钟的承货方案与仅载客配对。每个样本日汇总 32 个场景各 3 次复制。图6-5按闭场前交付计费，各点表示 96 次回放的平均增量收支。')
figure(647,8,'图6-5　不同路速参照期下重排预留 20 分钟的交付结算增量',14.8)
para('以前 21 个样本日为参照时，10 个留出日中 5 个增收、5 个减收，平均每次减少 0.063 元。改按双窗结算，10 个样本日均减收，平均每次减少 0.588 元。以第 11 至 21 个样本日为参照时，10 个样本日两种结算均增收，交付和双窗结算平均分别增加 0.725 元和 0.475 元。')
para('两种情形下，平均每次分别交付 0.172 和 0.429 笔，其中双窗达标 0.106 和 0.398 笔。较长参照期下，每次平均少取得 2.058 元运费，绕行和超时成本合计少支出 1.270 元，因而结余减少 0.788 元。按两组各自的交付量折算，承运方应取得的平均每笔交付收入至少为 '+fmt(z['external','B3',20]['breakeven'],2)+' 元和 '+fmt(z['recent','B3',20]['breakeven'],2)+' 元，才能抵偿绕行与超时损失。')
para('与不预留的重排方案相比，预留 20 分钟在两种参照下分别使超时率降低 8.36 和 4.44 个百分点，每次少完成 0.508 和 1.205 笔达标货单。预留时间缓解了返场压力，代价是放弃部分取送机会。是否值得承货还取决于客运计划本身的履约能力。')
para('上述比较固定了计划与决策规则，只改变相对路速输入。参照期缩短不会使车辆实际提速。倍率来自罗湖道路的总体变化，未将各道路逐一对应到车辆行驶路径。10 个留出日共享同一批需求，不能将 960 次回放当作 960 个独立运营日，也不能将其中的超时率视为深圳公交实测值。')
setp(651,p[651].text+' 外部路速序列显示，若仅载客计划已出现大范围超时，单靠收紧承货条件难以恢复客运履约。')
setp(669,p[669].text+' 在罗湖路速压力检验中，重编的超时率改善方向保持一致。重排预留 20 分钟的交付结算增量在两种路速参照下分别为 −0.063 元和 0.725 元，不能据此承诺稳定增收。')
setp(676,'路时标定依赖出租车载客状态与最短路距。罗湖路速序列只提供跨日相对变化，矩阵未附逐行时间戳，参照期内的水平突变也缺乏可核验的解释。后续应另取带日期的公交到离站和返场记录，按运营日分开标定与验证。六组动态对照还假定驶入路段时已知本段行程时间，车次无后续接续任务。若到达预报有误或车辆须赶赴下一趟预约，应重新评估可接货量。')
# Retain the bibliography field boundary and section break on the final reference.
for t in [p[711].text]+[x['bib'] for x in sources[:-1]]:
 q=cp(p[710]._p);q.xpath('.//w:t')[0].text=t
 p[711]._p.addprevious(q)
p[711].runs[0].text=sources[-1]['bib']
add(738,p[738].text)
add(738,'附录 D　跨日路速回放与费用复算',True)
add(738,'在表6-19的标定均值上，乘以共同路时倍率与独立路段乘数。后者沿用原实验的路段随机键和 30 分钟分段，取均值为 1、对数方差为 ln(1＋0.20²)／2 的对数正态分布。共同倍率按 15 分钟更新，闭场后仍按驶入时段取值。每个样本日内，各场景和策略共用该日的倍率序列。')
add(738,'表 D-1 每格依次列出每次回放的双窗达标货量和相对同计划仅载客的平均增量收支。增量按闭场前交付结算，成本沿用表6-22。固定倍率组用于分离共同路速变化的影响。')
def cell(k,a,r):
 v=z[k,a,r];return fmt(v['both'])+'／'+fmt(v['full'])
table(738,'表 D-1　不同共同路时倍率下的达标货量及交付增量收支（笔／次，元／次）',[
['方案','预留\n（分钟）','固定为 1','第 1 至 21 日\n作参照','第 11 至 21 日\n作参照']]+[[a,str(r)]+[cell(k,a,r) for k,_ in modes] for a,r in [('A2',0),('A3',0),('B2',0),('B2',10),('B2',20),('B3',0),('B3',10),('B3',20)]],[1.65,2.05,4.1,4.1,4.1])
add(738,'按文件行序从 0 开始编号，每个样本日取第 40 至 63 个时段（从 0 计）作为日间样本。复制号为留出日从零计的序号乘 3 加日内复制号，种子见附录 B。速度为零时不计算该路段比值，时间片共同倍率取其余道路的中位数。')
setp(738,'程序位于 experiments/cost_boundary_20261212。profile_sz.py 构造倍率，replay.py 运行并逐次重建车辆事件。stats.py 汇总回放和主试验重计价结果，verify_series.py 核对公共路速数据、配对收支与计费门槛。')
print('tables',len(d.tables),'citations',len(d.element.xpath('.//w:instrText')))
d.save(dest)
