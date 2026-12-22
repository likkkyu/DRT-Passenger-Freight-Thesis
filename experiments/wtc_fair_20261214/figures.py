from pathlib import Path
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
plt.rcParams.update({'font.family':FontProperties(fname='/System/Library/Fonts/Supplemental/Songti.ttc').get_name(),'font.size':10.8,'axes.spines.top':False,'axes.spines.right':False,'axes.unicode_minus':False,'xtick.major.size':2,'ytick.major.size':2})
navy='#144966';red='#B74C27';teal='#197665';gray='#555555'
def save(fig,name):
 fig.savefig(name+'.png',dpi=440,facecolor='white',bbox_inches='tight',pad_inches=.045);plt.close(fig)
df=pd.read_csv('estimates.csv')
def level(mode,metric):
 return df[(df.kind=='level')&(df['mode']==mode)&(df.metric==metric)].set_index('policy')
def bands(ax,d,c,m,lab,off):
 x=np.arange(len(d))+off
 ax.errorbar(x,d['mean'],yerr=np.array([d['mean']-d.lo,d.hi-d['mean']]),fmt=m+'-',markersize=4.1,capsize=2,color=c,elinewidth=.9,linewidth=1.3,markerfacecolor='white' if off<0 else c,label=lab)
fig,axs=plt.subplots(2,1,figsize=(4.08,3.57),sharex=True,gridspec_kw={'hspace':.16})
for ax,metric,label in zip(axs,['both','loss'],['达标货量（笔/次）','新增失约（次/回放）']):
 for mode,c,m,txt,off in [('check',navy,'o','原验证集',-.065),('fresh',red,'s','新验证集',.065)]:
  d=level(mode,metric).loc[['T10']+['J'+str(i) for i in range(6)]]
  bands(ax,d,c,m,txt,off)
 ax.grid(axis='y',lw=.5,color='#dddddd');ax.set_ylabel(label)
 ax.set_ylim(bottom=0);ax.set_axisbelow(True)
axs[0].legend(ncol=2,loc='lower left',frameon=False,bbox_to_anchor=(0,1.01),borderaxespad=0)
axs[1].set_xticks(range(7),['关闭','0','1','2','3','4','5']);axs[1].set_xlabel('逐客保护阈值（min）')
save(fig,'threshold')
fig,ax=plt.subplots(figsize=(4.05,2.44))
for g,lab,c,m in zip('TMFJ',['仅返场','最小裕度','固定下限','逐客保护'],[gray,teal,navy,red],['D','^','s','o']):
 keys=['T'+str(i) for i in range(10,21,2)] if g=='T' else ['T10']+[g+str(i) for i in range(6)]
 x=level('fresh','both').loc[keys]['mean'];y=level('fresh','loss').loc[keys]['mean']
 ax.plot(x,y,marker=m,ms=5.7 if g=='M' else 4.4,lw=1.1,color=c,label=lab,mfc='white' if g!='J' else c)
ax.axvline(.85*level('fresh','both').loc['T10','mean'],color='#777777',ls='--',lw=1)
ax.set(ylabel='新增失约（次/回放）',xlabel='双窗达标货量（笔/回放）')
ax.set_ylim(bottom=0);ax.legend(frameon=False,loc='lower left',bbox_to_anchor=(-.02,1.01),ncol=2,columnspacing=1.05,borderaxespad=0)
ax.grid(axis='y',lw=.5,color='#dddddd')
save(fig,'frontier')
# Paired differences in newly failed bookings per 100 runs. Intervals are descriptive here.
fig,axs=plt.subplots(1,2,sharey=True,figsize=(7.1,3.8))
for ax,kind,title in zip(axs,['frozen_diff','standard_diff'],['开发集权重固定','新集期望货量对齐']):
 z=df[(df.kind==kind)&(df.metric=='loss')].set_index(['goal','policy'])
 ax.axvline(0,color=gray,ls='--',lw=.8)
 for y,k in enumerate(['J-F','J-M','J-T']):
  for off,target,m,c in zip([-.2,0,.2],[.75,.85,.95],['o','s','^'],[teal,red,navy]):
   if (target,k) not in z.index:continue
   a=z.loc[(target,k)]
   ax.plot([a.lo*100,a.hi*100],[y+off]*2,c=c,lw=1.4)
   ax.scatter(a['mean']*100,y+off,c=c,marker=m,s=22,label=str(round(target*100))+'%' if not y else None)
 ax.set_title(title);ax.set_yticks(range(3),['逐客减固定下限','逐客减最小裕度','逐客减仅返场']);ax.set_xlabel('每百次回放新增失约差（次）');ax.grid(axis='y',lw=.4,color='#dddddd');ax.set_ylim(-.55,2.55)
axs[0].legend(loc='lower left',bbox_to_anchor=(.22,1.12),ncol=3,frameon=False)
save(fig,'differences')
