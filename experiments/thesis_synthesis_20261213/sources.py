from pathlib import Path
import re
g=Path(__file__).resolve().parent
t=(g.parent/'evidence_review_20261213/evidence.md').read_text().splitlines()
t[2]=t[2].replace('引文证据与模型校核稿','研究评述与运营主线修订稿').replace('条目键、','本轮沿用前次文库元数据快照，逐项比对修订稿。条目键、')
t[4]='**核读层级**　27 条核至相关正文、公开片段或作者工作稿，3 条限于摘要，另有 4 条政策、报告、许可或政府案例及 1 项数据文件。正文片段仅支持列明的具体表述。没有将工作稿当作刊本，也未将阅读片段计作通读全文。'
t[6]='**本次补查**　序号 1、3、9、14、21、23、30 补到相关正文或片段。其中 3 仅补到案例背景，30 的载荷与车速依据仍以摘要为主。序号 7、13、24 只按摘要概括设计。送审前优先核对这三篇的正式全文，以及 9、11、21 的作者稿与刊本。链接指向期刊或机构来源，能否查看全文受访问权限影响。'
items={
1:('期刊 PDF 第 35、45 页片段','按到达量发车，比较阈值；第 45 页讨论时间价值、发车成本和车队规模。不能据此确定本研究的最低发车量。'),
3:('[出版社案例预览](https://www.sciencedirect.com/science/article/abs/pii/S0965856423000241)及摘要','正文片段仅核到意大利 Misano Adriatico 案例背景。覆盖与里程按摘要概括，未移用节约率。'),
9:('[DTU 公开稿](https://backend.orbit.dtu.dk/ws/files/313439896/TR_preprint.pdf#page=15)第 2 节、3.1.1 节','共乘与公共交通运货的分类，最长在途时间及载客途中包裹服务数。各模型限制不一。'),
14:('[出版页第 5 页片段](https://www.sciencedirect.com/science/article/pii/S0965856426004167/pdf#page=5)及摘要','客运硬窗、配送软窗与场站发货。错峰效应只概括该研究的结果，不能移作途中取送量或利润。'),
21:('[作者工作稿](https://www.fww.ovgu.de/fww_media/femm/femm_2022/2022_06.pdf#page=11)第 4 节与期刊摘要','分时改变优先服务乘客的车辆比例，优先车允许很小的货运绕行。没有将其等同于完全禁运，绩效方向按期刊摘要。'),
23:('[出版社引言与算例片段](https://www.sciencedirect.com/science/article/pii/S0191261525001626)','先排分区次序，后匹配请求。需求和服务时间的不确定性与给定客单后的路时风险分开讨论。'),
30:('[机构版论文](https://iris.univpm.it/retrieve/023e6491-a668-477f-9513-830f120ff09a/1-s2.0-S0305054823001259-main.pdf#page=8)方法片段及摘要','正文核到速度线性化及求解方法，载荷、速度影响能耗的概括据摘要。未使用其系数或声称实测。')}
for i,row in enumerate(t):
 m=re.match(r'^\|(\d+)\|',row)
 if not m:continue
 j=int(m[1]);x=row.split('|')
 if j in items:
  x[4]='正文 · '+items[j][0];x[5]=items[j][1].replace('；','。')
 if j==13:x[4]='摘要 · [出版社摘要](https://www.sciencedirect.com/science/article/pii/S2352146526001572)与 TRID'
 if j==7:x[4]='摘要 · 期刊中英文摘要'
 t[i]='|'.join(x)
s='\n'.join(t)+'\n'
print([(k,s.count('|'+k+' ·')) for k in ('正文','摘要','文件','数据')])
assert s.count('|正文 ·')==27 and s.count('|摘要 ·')==3
(g/'evidence.md').write_text(s)
