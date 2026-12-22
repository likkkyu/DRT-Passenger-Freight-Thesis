from pathlib import Path
from copy import deepcopy
import csv
from docx import Document
from docx.shared import Pt
from docx.table import Table
root=Path(__file__).resolve().parent
folder=next((root.parents[1]/'deliverables').glob('学位论文_*'))
d=Document(next(folder.glob('*联合实验*.docx')))
p=d.paragraphs
tables=d.tables
def fill(cell,s):
 run=cell.paragraphs[0].runs[0]
 run.text=s
 for x in cell.paragraphs[0].runs[1:]: x.text=''
def put(t,i,values):
 for cell,s in zip(t.rows[i].cells,values):fill(cell,s)
def add(t):
 t._tbl.append(deepcopy(t.rows[-1]._tr))
def data(path):
 with path.open() as f:return list(csv.DictReader(f))
prices=data(root/'prices.csv')
labels=dict(P='仅载客',M0='零裕度',M5='固定5分',M10='固定10分',A5='综合5%',A10='综合10%',A20='综合20%',T5='返场5%',T10='返场10%',T20='返场20%')
t=tables[36]
for _ in range(3):add(t)
for i,r in enumerate((v for v in prices if v['overtimeCost']=='13.4'),1):
 put(t,i,[labels[r['plan']],format(float(r['mean']),'.2f'),format(float(r['p05']),'.2f'),format(100*float(r['loss']),'.2f')+'%',r['deliveredRuns'],format(100*float(r['lossIfDelivered']),'.2f')+'%' if r['lossIfDelivered'] else '—'])
for i,o in enumerate([0,10,20,30,50],1):
 put(tables[37],i,[str(o)]+[labels[next(v['plan'] for v in prices if (v['price'],v['kmCost'],v['overtimeCost'],v['lateCost'],v['best'])==('8','1',str(o),str(l),'1'))] for l in [0,2,5,10]])
p[41].text=p[41].text.replace('。','；')
p[485].add_run(' 表中“综合”指对取点窗、乘客在途和返场限制同时进行路时压力检查，“返场”指对单趟时限与闭场返场进行压力检查。两者均从满足原客运约束的名义计划出发。')
p[487].text='每次运行的平均增量收支以返场5%和固定5分钟两组最高，分别为3.82元和3.77元。按需求场景和交通复制配对重采样10 000次，两者之差为0.045元，95%区间为［−0.633，0.792］元。固定5分钟组的亏损频率较低（15.21%），返场5%组则有更多运行完成货运交付（780/960）。两者收益接近，服务机会和亏损频率提供了进一步的选择依据。'
p[488].text=p[488].text.replace('七种','十种')
p[490].text='当每趟超时损失为20元时，迟到赔付由2元升至5元，平均增量收支最高的方案由固定5分钟转为返场10%。在300组价格设定中，79组以仅载客为优。若企业另设服务门槛，例如要求单趟超时率不超过15%、客单在途超限率不超过4%，则在表6-7的示例价格下，综合5%组在满足两项样本门槛的方案中平均收支最高（2.18元）。其单趟超时率为14.46%，客单在途超限率为3.89%。'
p[480].add_run(' 逐场景比较，32个需求场景中有30个的单趟超时率下降，1个持平，1个上升。全天达标货量在24个场景减少、8个增加。按场景等权计算，单趟超时率平均下降5.86个百分点，与按实际车次加权的结果一致。')
p[295].add_run(' 保持原车次时，保序与重排分别得到124和123笔货单。保序路线仍属于允许重排的可行集合，两组相差一单反映给定搜索预算下找到的路线质量。')
p[506].add_run(' 对出车前承货，企业可先按客单在途和车辆周转要求筛选路线，再按货运净收入、里程和履约成本选择承货规则。')
p[561].text=p[561].text.split('economy.py')[0]+'十种方案的收支复算见 thesis_final_20261212/economy.py。ch7_20261211 与 revision_20261211 中的 alpha.csv 分别对应综合检查和返场检查，均按场景与交通复制匹配仅载客基准。'
# Preserve all equations in the original economic paragraph.
p[466].insert_paragraph_before('先在仅载客及固定分钟裕度四种方案中比较超时成本的影响。比例裕度方案与客运服务门槛的联合比较见表6-7和表6-8。')
a=p[239];cap=a.insert_paragraph_before('表3-9　各类调度决策的约束、选择标准与运营指标');cap.alignment=1;cap.runs[0].bold=True;cap.paragraph_format.keep_with_next=True
tab=Table(deepcopy(tables[34]._tbl),d._body);a._p.addprevious(tab._tbl)
rows=[['调度任务','可调对象','必须满足','选择标准','报告指标'],['基础排程','接单与站序','成对、容量、时限','式（3-15）综合评分','服务率、用电与费用'],['客运基准下联合编排','接单与车次组合','最终保留参照客单','式（3-17）候选评分','承货量、上车与在途偏差'],['四组权限比较','增开、站序','保留客单及归属','先货量、后里程','原趟与新增车次货量'],['车辆在途接单','未执行后缀','冻结作业、保留承诺','预计返场时刻优先','全天达标货量及超时率']]
for i,row in enumerate(rows):put(tab,i,row)
d.save(folder/'作者硕士学位论文_客运保障与经营决策修订稿_20261212.docx')
