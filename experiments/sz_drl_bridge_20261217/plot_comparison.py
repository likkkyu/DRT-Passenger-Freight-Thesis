from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
import numpy as np,pandas as pd
D=Path(__file__).resolve().parent
data=pd.read_csv(D/'bridge_means.csv').set_index(['scope','metric'])
font=FontProperties(fname='/System/Library/Fonts/PingFang.ttc')
mpl.rcParams.update({'pdf.fonttype':42,'axes.spines.right':False,'axes.spines.top':False,'axes.edgecolor':'#8796A4','axes.unicode_minus':False,'text.color':'#152F47','xtick.color':'#213A50','ytick.color':'#213A50'})
fig,axs=plt.subplots(1,3,figsize=(14.5,4.9))
fig.subplots_adjust(left=.055,right=.98,bottom=.25,top=.705,wspace=.33)
def note(x,y,s,n=10,c='#294558'):
 fig.text(x,y,s,fontproperties=font,fontsize=n,color=c)
note(.019,.899,'深圳路网仿真   |   发车前预调度与在途承货表现',16)
note(.02,.819,'原版 DRL、屏蔽车场空转后的 DRL 与成对插入均采用相同的邻域搜索和路线重编流程。')
colors=['#7889A5','#00756E','#BE5C1B']
labels=['原版 DRL','修复版 DRL','成对插入']
for p,(ax,title,lim) in enumerate(zip(axs,['(a) 预约排入率  /  %','(b) 达标货量  /  笔','(c) 新增乘客失约  /  次'],[121,1.55,.5])):
 ax.set_title(title,loc='left',pad=10,fontproperties=font,fontsize=12)
 ax.set_ylim(0,lim);ax.set_xlim(-.51,1.51);ax.set_axisbelow(True)
 ax.grid(axis='y',color='#DDE6ED',lw=.65);ax.tick_params(length=0,pad=5)
 if p==0:ax.set_yticks(range(0,101,20))
 ax.set_xticks([0,1],['初始方案','搜索后'] if p==0 else ['仅返场预留','加逐客保护'],fontproperties=font)
 for j,k in enumerate(['original','no_idle','insertion']):
  vals=([data.loc[('initial',m),k] for m in ['initial_pct','post_pct']] if p==0 else [data.loc[(s,'both' if p==1 else 'loss'),k] for s in ['T10','J2']])
  bars=ax.bar(np.arange(2)+(j-1)*.297,vals,.28,label=labels[j],color=colors[j])
  ax.bar_label(bars,fmt='%.2f' if p==0 else '%.3f',padding=4,fontsize=7.9)
fig.legend(*axs[0].get_legend_handles_labels(),loc='lower center',bbox_to_anchor=(.5,.077),ncol=3,prop=font,frameon=False)
note(.02,.032,'图 (a) 统计全部 64 个需求场景。图 (b)(c) 统计三组均可发车的 54 个场景，每场景 16 次回放，按场景等权。神经组取三个冻结模型的均值。',9)
for ext in ['png','pdf']:fig.savefig(D/('comparison.'+ext),dpi=300)
fig.savefig(D/'comparison_preview.png',dpi=90)
