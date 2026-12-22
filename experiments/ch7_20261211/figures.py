import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Rectangle
from pathlib import Path
import numpy as np
here=Path(__file__).parent
ft=FontProperties(fname='/System/Library/Fonts/Supplemental/Songti.ttc')
fig,ax=plt.subplots(figsize=(7,3.95));fig.subplots_adjust(0,0,1,1);ax.axis('off')
for j,(k,t,u) in enumerate([('第三章','联合调度模型','逐站核验取送、分舱载荷、乘客时限与车次衔接'),('第四章','出车前可承货量','固定乘客和车次，改变服务限额，分解新增货量与车公里'),('第五章','出发后服务增量','冻结当前操作，比较整趟锁定、保序插入与有界重排'),('第六章','交通波动下的履约','配对回放实际路时，比较完成量、乘客延后与车次超时')]):
 y=.88-.25*j
 ax.add_patch(Rectangle((.02,y-.092),.96,.184,ec='#23465a',lw=.85,fc='#f3f7f8'))
 ax.add_patch(Rectangle((.02,y-.092),.16,.184,fc='#23465a'))
 ax.text(.1,y,k,fontproperties=ft,fontsize=13,color='white',ha='center',va='center')
 for v,dy,sz in [(t,.036,13),(u,-.038,11)]:ax.text(.205,y+dy,v,fontproperties=ft,fontsize=sz,va='center')
 if j<3:ax.annotate('',(.5,y-.16),(.5,y-.09),arrowprops=dict(arrowstyle='-|>',color='#23465a'))
fig.savefig(here/'route.png',dpi=300)
fig,ax=plt.subplots(figsize=(6.5,3.45))
for f,col,mark,desc in [('alpha.csv','#854426','s','路时放大'),('../ch6_20261211/margins.csv','#125775','o','返场裕度')]:
 a=np.loadtxt(here/f,delimiter=',',skiprows=1);alpha=f=='alpha.csv'
 for i,k in enumerate(sorted(set(a[:,1 if alpha else 2]))):
  r=a[a[:,1 if alpha else 2]==k];x=r[:,4 if alpha else 5].mean();y=100*r[:,8 if alpha else 9].sum()/r[:,3 if alpha else 4].sum()
  if k==0 and alpha:continue
  ax.scatter(x,y,c=col,s=38,marker=mark)
  tx='共同基准' if not k else (str(round(k*100))+'%' if alpha else str(int(k))+' 分钟')
  ax.annotate(tx,(x,y),xytext=((-55,0) if not k else ((3,-14) if alpha else (3,7))),textcoords='offset points',fontproperties=ft,fontsize=10)
 ax.scatter([],[],c=col,marker=mark,label=desc)
ax.set(xlim=(-.06,4.15),ylim=(11.4,22.8));ax.legend(prop=ft,frameon=False,loc='upper left');ax.set_xlabel('闭场前完成货量（单／场景）',fontproperties=ft);ax.set_ylabel('单趟超时率（%）',fontproperties=ft);ax.grid(axis='y',alpha=.22);ax.spines[['right','top']].set_visible(False);fig.tight_layout();fig.savefig(here/'comparison.png',dpi=300)
