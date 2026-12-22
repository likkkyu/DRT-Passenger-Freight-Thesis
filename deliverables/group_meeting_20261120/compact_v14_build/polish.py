from pathlib import Path
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
p=Path(__file__).resolve().parent.parent/'组会汇报_二十页学术精简版_20261201_v14.pptx'
r=Presentation(p)
def txt(s,x,y,w,h,text,size=18,bold=False):
 b=s.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h));b.text_frame.word_wrap=True;b.text=text
 for pp in b.text_frame.paragraphs:
  for rr in pp.runs:rr.font.name='PingFang SC';rr.font.size=Pt(size);rr.font.bold=bold;rr.font.color.rgb=RGBColor.from_string('123B5D')
 return b
t=next(z.table for z in r.slides[2].shapes if z.has_table)
t.cell(5,0).text='再优化：Schulz等（2026）'
for pp in t.cell(5,0).text_frame.paragraphs:
 for rr in pp.runs:rr.font.name='PingFang SC';rr.font.size=Pt(16)
s=r.slides[8]
for sh in list(s.shapes):
 if Inches(1.3)<sh.top<Inches(6.1):sh._element.getparent().remove(sh._element)
labels=['运营事件完成，释放新订单','投影冻结操作结束后的状态','生成D1插入 / D2有界重排候选','完整回放：承诺、时间、载荷、返场','提交可行计划，更新订单与车辆账本','轮末维护备选后缀，进入下一事件']
for i,lab in enumerate(labels):
 y=1.48+i*.72
 sh=s.shapes.add_shape(MSO_SHAPE.RECTANGLE,Inches(.9),Inches(y),Inches(7.2),Inches(.54));sh.fill.solid();sh.fill.fore_color.rgb=RGBColor.from_string('EEF3F6');sh.line.color.rgb=RGBColor.from_string('A4B6C4')
 txt(s,1.08,y+.05,6.8,.42,f'{i+1:02d}   {lab}',18)
 if i<5:txt(s,4.2,y+.52,.5,.22,'↓',13)
txt(s,8.65,1.65,3.7,.6,'提交前的共同条件',20,True)
txt(s,8.65,2.45,3.7,2.8,'继承非零客货载荷与取件时钟\n\n已接受订单始终保留服务责任\n\n基准后缀首先通过名义回放\n\n搜索截止与实际轮次耗时分别记录',17)
# Explain node indices without adding another symbol-table page.
txt(r.slides[5],.86,5.88,11.5,.25,'节点索引：a为任意节点；pᵢ、dᵢ分别为订单i的取件、送达节点。',12)
for ss in r.slides:
 for sh in ss.shapes:
  if sh.has_text_frame and sh.top<Inches(.8) and sh.width>Inches(4):sh.name='Title'
r.save(p)
exec((Path(__file__).parent/'repair_workbook_font.py').read_text())
