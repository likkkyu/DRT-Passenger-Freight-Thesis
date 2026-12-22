import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
import json
root=Path(__file__).resolve().parent
d=json.loads((root/'means.json').read_text())
x=[d['20'+k] for k in ['D2-SP-5','R5','R10','R20']]
plt.rcParams.update({'font.family':'Songti SC','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#646464'})
fig,axes=plt.subplots(1,2,figsize=(8,3.45))
for ax,k,label,ylim,color in zip(axes,['longRate','over5rate'],['单趟超时率（%）','上车延后超 5 分钟的客单占比（%）'],[(18.2,31),(8.7,11.1)],['#185174','#964120']):
 a=[z['allOK'] for z in x];b=[z[k] for z in x]
 ax.plot(a,b,'o-',color=color,ms=6,lw=1.4)
 for idx,(u,v,tx) in enumerate(zip(a,b,['0%','5%','10%','20%'])):
    ax.annotate(tx,(u,v),xytext=(-9,6) if idx!=3 else (0,7),textcoords='offset points',ha='center',color=color)
 ax.set(xlim=(11.6,12.75),ylim=ylim,xlabel='全天双窗达标货量（单／次运行）')
 ax.set_xticks([11.7,12,12.3,12.6]);ax.set_title(label,fontsize=12,pad=9)
 ax.grid(axis='y',alpha=.25);ax.set_axisbelow(True)
fig.tight_layout(pad=1.1,w_pad=2)
fig.savefig(root/'tradeoff.png',dpi=260)
