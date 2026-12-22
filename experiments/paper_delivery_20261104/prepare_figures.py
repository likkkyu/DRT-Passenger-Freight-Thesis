"""Source-grounded vector figures; no simulated or interpolated measurements."""
import csv,hashlib,json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager,patches
ROOT=Path(__file__).resolve().parents[2];P=Path(__file__).resolve().parent;F=ROOT/'wtc2027_zh/figures'
FONT=Path('/System/Library/Fonts/Supplemental/Songti.ttc')
font_manager.fontManager.addfont(str(FONT))

def main():
 F.mkdir(exist_ok=True)
 with plt.rc_context({'font.family':'Songti SC','font.size':8,'pdf.fonttype':42,'svg.fonttype':'none','axes.unicode_minus':False}):
  fig,ax=plt.subplots(figsize=(3,3.7));fig.subplots_adjust(left=.01,right=.99,top=.99,bottom=.01);ax.set(xlim=(0,1),ylim=(0,1));ax.axis('off')
  def box(x,y,w,h,text,fill='#F3F6F9'):
   ax.add_patch(patches.Rectangle((x,y),w,h,facecolor=fill,edgecolor='#334155',linewidth=.7));ax.text(x+w/2,y+h/2,text,ha='center',va='center',fontsize=7.5)
  def arrow(a,b):ax.annotate('',xy=b,xytext=a,arrowprops=dict(arrowstyle='->',lw=.8,color='#334155'))
  box(.10,.86,.80,.11,'客货订单与车场\n坐标、需求、角色、时间窗')
  box(.10,.69,.80,.11,'配对注意力编码\n节点角色嵌入与取送关系')
  box(.10,.52,.80,.11,'动态上下文解码\n当前位置、时间、载荷与派遣预算')
  box(.10,.36,.36,.10,'节点访问得分');box(.54,.36,.36,.10,'拒单时机得分')
  box(.10,.18,.80,.11,'物理掩码与在途订单完成检查\n选择动作并更新状态')
  box(.10,.01,.80,.10,'独立路线回放\n服务、拒单、残留与分项成本')
  for a,b in [((.5,.86),(.5,.80)),((.5,.69),(.5,.63)),((.35,.52),(.24,.46)),((.65,.52),(.76,.46)),((.24,.36),(.35,.29)),((.76,.36),(.65,.29)),((.5,.18),(.5,.11))]:arrow(a,b)
  ax.plot([.90,.97,.97],[.235,.235,.575],color='#334155',lw=.7,linestyle='--')
  arrow((.97,.575),(.90,.575))
  ax.text(.94,.32,'继续',ha='center',va='center',fontsize=6)
  ax.text(.62,.145,'结束',ha='center',va='center',fontsize=6.5)
  for ext in ('png','pdf','svg'):fig.savefig(F/f'fig1_framework.{ext}',dpi=300,facecolor='white')
  plt.close(fig)
  source=ROOT/'experiments/sensitivity_20261030/v4_results_review/results.csv';rows=list(csv.DictReader(source.open()));lookup={x['scenario']:x for x in rows}
  def rate(r,tw,ex=1):return 100*float(lookup[f'r{r:g}_tw{tw:g}_ex{ex:g}']['service_rate_mean'])
  fig,axes=plt.subplots(3,1,figsize=(3,4.9),layout='constrained')
  ratios=[.3,.5,.6,.7,.9];axes[0].plot(ratios,[rate(r,1) for r in ratios],'-o',color='#0072B2',ms=3,lw=1)
  axes[0].set(xlabel='乘客请求生成概率',ylabel='服务率 / %',ylim=(80,96),xticks=ratios,title='(a) 需求组成')
  for r,c,marker,style in [(.3,'#D55E00','s','--'),(.6,'#0072B2','o','-'),(.9,'#333333','^',':')]:
   tws=[.5,.75,1,1.25,1.5] if r==.6 else [.75,1,1.25]
   axes[1].plot(tws,[rate(r,t) for t in tws],style+marker,color=c,ms=3,lw=1,label=f'ρ={r:g}')
  axes[1].set(xlabel='乘客取件窗口倍率',ylabel='服务率 / %',ylim=(80,96),title='(b) 取件窗口')
  axes[1].legend(fontsize=6.5,loc='upper center',frameon=False,ncol=3)
  excess=[.5,.75,1,1.25,1.5];axes[2].plot([30*x for x in excess],[rate(.6,1,x) for x in excess],'-D',color='#0072B2',ms=3,lw=1)
  axes[2].set(xlabel='额外乘车上限 / min',ylabel='服务率 / %',ylim=(80,96),xticks=[15,22.5,30,37.5,45],title='(c) 乘客在途约束')
  for ax in axes:ax.grid(alpha=.18)
  for ext in ('png','pdf','svg'):fig.savefig(F/f'fig3_sensitivity.{ext}',dpi=300,facecolor='white')
  plt.close(fig)
  manifest=dict(scope='general manuscript figure; WTC final formatting checked separately',figure1='code-grounded algorithm diagram; not a result',figure3='all 17 archived scenarios; fixed learned1234 v4 guard1 policy, 500 instances per scenario',source=str(source.relative_to(ROOT)),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),transform='service_rate_mean times 100; straight segments join measured scenarios; no smoothing or confidence intervals; same y limits',units='service percentage',replication='one frozen training seed; 500 instances per scenario, not independent training repeats',dimensions_inches={'figure1':[3,3.7],'figure3':[3,4.9]},matplotlib_version=matplotlib.__version__)
  (P/'figure_sources.json').write_text(json.dumps(manifest,indent=2))
if __name__=='__main__':main()
