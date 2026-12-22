from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
import pandas as pd
import numpy as np
D=Path(__file__).resolve().parent
cn=FontProperties(fname='/System/Library/Fonts/PingFang.ttc')
mpl.rcParams.update({'font.size':10,'axes.unicode_minus':False,'pdf.fonttype':42,'axes.spines.right':False,'axes.spines.top':False,'axes.edgecolor':'#7B8A9C','axes.labelcolor':'#223348','xtick.color':'#243746','ytick.color':'#243746','text.color':'#142E43'})
blue,orange='#006D80','#B45619'
fig,axs=plt.subplots(1,3,figsize=(12.8,4.45))
fig.subplots_adjust(top=.74,bottom=.26,left=.06,right=.984,wspace=.36)
def txt(x,y,t,size=10,clr='#142E43'):
 fig.text(x,y,t,fontproperties=cn,fontsize=size,color=clr)
txt(.024,.925,'深圳路网仿真    |    发车前预约编排与在途动态插单',16)
txt(.025,.845,'初始方案与搜索后方案分别计量。途中承货只使用已确认的客运车次。',10,'#425C6C')
s=pd.read_csv(D/'summary.csv').set_index(['key','policy'])
p=pd.read_csv(D/'planning.csv')
for panel,(ax,title) in enumerate(zip(axs,['(a) 预约排入率  /  %','(b) 达标货量  /  笔','(c) 新增乘客失约  /  次'])):
 ax.set_title(title,loc='left',pad=12,fontproperties=cn,fontsize=12)
 ax.grid(axis='y',color='#DFE6EB',lw=.7)
 ax.set_axisbelow(True)
 ax.set_xticks([0,1],['神经构造','成对插入'] if panel==0 else ['仅返场预留','加逐客保护'],fontproperties=cn)
 ax.tick_params(axis='both',length=0,pad=6)
 ax.set_ylim(0,[120,1.62,.51][panel]);ax.set_xlim(-.53,1.53)
 if panel==0: ax.set_yticks(range(0,101,20))
 for j,(arm,color) in enumerate([('DRL',blue),('I',orange)]):
  if panel==0:
   vals=[p.loc[g,['initial_pct','post_pct'][j]].mean() for g in (p.key!='I',p.key=='I')]
  else: vals=[s.loc[(arm,k),['','both','loss'][panel]] for k in ['T10','J2']]
  xs=np.arange(2)+(j-.5)*.39
  bars=ax.bar(xs,vals,.36,color=color if panel else ['#BBC9D4','#486686'][j])
  ax.bar_label(bars,fmt='%.2f' if panel==0 else '%.3f',padding=4,fontsize=9)
 labels=['初始方案','搜索后'] if panel==0 else ['神经组合','插入组合']
 leg=ax.legend(labels,loc='upper center',bbox_to_anchor=(.5,-.15),frameon=False,ncol=2,prop=cn,handlelength=1.1)
txt(.025,.039,'(a) 64 个需求场景，每份初解追加 50 轮搜索。  (b)(c) 57 个共同可行场景，每场景 16 次路况回放。神经组取三个冻结模型的均值。',9,'#425C6C')
for ext in ['png','pdf']:fig.savefig(D/('bridge.'+ext),dpi=270)
fig.savefig(D/'preview.png',dpi=90)
