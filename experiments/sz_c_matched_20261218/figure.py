"""Single-column figures. Render with python -B charts.py. Retain numerical plot data."""
from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Rectangle
import numpy as np,pandas as pd
T=Path('/tmp/wtcc18');T.mkdir(exist_ok=True)
F='/System/Library/Fonts/PingFang.ttc'
def f(size=8):return FontProperties(fname=F,size=size)
ink='#171D26';blue='#095885';grey='#4c5868';rust='#973b13'
mpl.rcParams.update({'pdf.fonttype':42,'svg.fonttype':'path','font.size':8,'axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':.65,'xtick.major.size':2.5,'ytick.major.size':2.5,'text.color':ink,'axes.labelcolor':ink,'xtick.color':ink,'ytick.color':ink,'axes.edgecolor':ink,'axes.axisbelow':True,'hatch.linewidth':.45,'xtick.major.pad':2,'ytick.major.pad':2})
def save(g,name):
 for ext in ['png','pdf','svg']:g.savefig(name+'.'+ext,dpi=600,facecolor='white')
 g.savefig(T/(name+'.png'),dpi=165)
 plt.close(g)
from matplotlib.ticker import MaxNLocator
z=pd.read_csv('contrasts.csv')
def row(policy,metric,c='D-I',s='common7'):
 u=z[(z.scope==s)&(z.policy==policy)&(z.metric==metric)&(z.contrast==c)]
 assert len(u)==1
 return u.iloc[0]
g,axs=plt.subplots(1,2,figsize=(9.3,3.78));g.subplots_adjust(left=.255,bottom=.246,top=.79,wspace=.25,right=.962)
labs=['三模型均值与成对插入','模型 1234 与成对插入','模型 4321 与成对插入','模型 8765 与成对插入','受训与随机权重','受训与插入，失败计零']
for j,(ax,metric,title,xlbl) in enumerate(zip(axs,['both','passrate'],['双窗达标货量','全预约客单达标率'],['每次回放的差值（笔）','达标率之差（百分点）'])):
 ax.axvline(0,color=grey,lw=.85,ls='--')
 ax.axhspan(-.4,.4,color='#ebf4f8')
 for y,c in enumerate(['D-I','1234-I','4321-I','8765-I','D-R','D-I']):
  r=row('J2',metric,c,'failure_zero' if y==5 else 'common7')
  ax.errorbar(r['diff'],y,xerr=[[r['diff']-r.lo],[r.hi-r['diff']]],fmt='o' if y==0 else 's',lw=1.6 if y==0 else 1.2,c=blue if y<4 else rust,capsize=3,ms=5)
 ax.set_yticks(range(6),labels=labs if j==0 else ['']*6,fontproperties=f(10))
 ax.set_ylim(5.6,-.65);ax.set_xlabel(xlbl,fontproperties=f(10.2));ax.set_title(title,fontproperties=f(12),pad=8)
 ax.xaxis.set_major_locator(MaxNLocator(nbins=5));ax.tick_params(axis='x',labelsize=9)
 ax.yaxis.set_tick_params(length=0);ax.spines['left'].set_visible(False)
g.text(.034,.922,'固定乘客名单与车次后的方案比较',fontproperties=f(14),c=ink)
g.text(.034,.045,'点为前者减后者，横线为按需求场景配对重抽的95%区间。各组均用逐客保护。首行是主要比较，末行含全部96例。',fontproperties=f(9.3),c=grey)
save(g,'配对检验')
