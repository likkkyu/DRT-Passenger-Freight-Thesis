from pathlib import Path
import numpy as np,pandas as pd
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
f=Path(__file__).resolve().parent
font=Path('/System/Library/Fonts/STHeiti Light.ttc')
font_manager.fontManager.addfont(str(font))
mpl.rcParams.update({'font.family':font_manager.FontProperties(fname=str(font)).get_name(),'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.axisbelow':True,'axes.linewidth':.75,'axes.labelcolor':'#162631','axes.unicode_minus':False,'xtick.labelsize':9,'ytick.labelsize':9})
blue='#174e70';red='#aa4927'
def save(n):
 plt.savefig(f/f'fig{n}.png',dpi=360,bbox_inches='tight',pad_inches=.045);plt.close()
data=pd.read_csv(f/'window.csv').query('slot<24 and first==1').groupby('day').factor.mean()
fig,ax=plt.subplots(figsize=(6.18,2.3))
ax.axhline(1,color='.55',ls=':',lw=1)
ax.axvspan(21.5,31.5,color='#e4eff4',alpha=.85)
ax.axvline(10.5,ls='--',color='.45',lw=.9)
ax.plot(data.index,data.values,'o-',color=blue,ms=3.3,lw=1.35)
ax.text(26.5,.815,'留出日',ha='center',color=blue)
ax.annotate('第 10 与第 11 日之间',xy=(10.5,.95),xytext=(12.1,.865),arrowprops={'arrowstyle':'->','color':'.38'},fontsize=9)
ax.set(xlim=(.5,31.5),ylim=(.7,1.3),xticks=[1,4,7,10,13,16,19,22,25,28,31],xlabel='样本日序号（每 96 个时段为一组）',ylabel='日间平均路时倍率')
save(7)
fig,ax=plt.subplots(figsize=(6.18,2.23))
data=pd.read_csv(f/'days.csv').query("arm=='B3' and reserve==20")
ax.axhline(0,color='.35',lw=.85)
for mode,label,c,sym in [('external','以前 21 日为参照',red,'s--'),('recent','以第 11 至 21 日为参照',blue,'o-')]:
 t=data[data['mode']==mode]
 ax.plot(t.day,t.full,sym,lw=1.28,ms=4,color=c,label=label)
ax.grid(axis='y',color='.90')
ax.set(xlim=(21.6,31.4),ylim=(-.55,1.58),yticks=[-.5,0,.5,1,1.5],xticks=range(22,32),xlabel='留出日序号',ylabel='平均增量收支（元／次）')
ax.legend(loc='upper center',frameon=False,ncol=2,fontsize=9)
save(8)
