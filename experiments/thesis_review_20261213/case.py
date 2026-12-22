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
import sys,json
sys.path.insert(0,str(f.parent/'model_audit_20261212'))
from audit_static import arrays,load,road
km,tm,w,p,freight=arrays(load(road)[71])
case=next(x for x in json.loads((f/'shift.json').read_text()) if x['scene']==71 and x['lim']==0 and x['mode']=='both')
t1=case['routes'][4]
t0=[v for v in t1 if p[v]]
records=[]
for k,q in enumerate([t0,t1]):
 u=0;t=(case['departure'][4]-10)*60
 for v in q:
  arr=t+tm[u,v];ws=max(arr,w[v,0]);end=ws+3
  records.append(dict(route=k,prev=u,node=v,t0=t,km=km[u,v],drive=tm[u,v],arrive=arr,wait=ws-arr,start=ws,end=end))
  t=end;u=v
 records.append(dict(route=k,prev=u,node=0,t0=t,km=km[u,0],drive=tm[u,0],arrive=t+tm[u,0],wait=0,start=t+tm[u,0],end=t+tm[u,0]))
df=pd.DataFrame(records)
df.to_csv(f/'case71.csv',index=False)
ref=df.pivot(index='node',columns='route',values='start')
assert np.allclose(ref.loc[t0+[0],0],ref.loc[t0+[0],1])
fig,ax=plt.subplots(figsize=(6.25,2.75))
from matplotlib.patches import Patch
for n,(start,stop,task,lab) in enumerate([(24,40,35,"取件前后"),(90,3,85,"送件前后")]):
 for k in [0,1]:
  y=4-3*n-k
  q=df[df.route==k].set_index('node')
  origin=q.loc[start,'end']
  for v in ([stop] if k==0 else [task,stop]):
   r=q.loc[v]
   ax.barh(y,r.drive,left=r.t0-origin,height=.61,color=blue)
   if v==task:ax.barh(y,3,left=r.start-origin,height=.61,color='#b35225')
   if v==stop:
    ax.barh(y,r.wait,left=r.arrive-origin,height=.61,color='#d1dee4')
    ax.text(r.start-origin+.38,y,f'等候 {r.wait:.2f}',va='center',fontsize=8.5)
    print(n,k,'total',r.start-origin,'wait',r.wait)
    if not k:ax.plot([r.start-origin]*2,[y-1.42,y+.42],color='#303c48',lw=.7,ls='--')
ax.set_yticks([4,3,1,0],['接客单40前　仅载客','加入取件','接客单3前　仅载客','加入送件'])
ax.set_xlim(0,33)
ax.set_xticks(range(0,31,5))
ax.set_ylim(-.7,4.7)
ax.set_xlabel('自前一客运站作业结束起算的时间（分钟）')
ax.legend(handles=[Patch(color=c,label=l) for c,l in [(blue,'行驶'),('#b35225','取件或送件作业'),('#d1dee4','等候上车时窗开放')]],loc='lower center',bbox_to_anchor=(.45,.97),frameon=False,ncol=3,fontsize=8.5)
plt.savefig(f/'wait.png',dpi=350,bbox_inches='tight',pad_inches=.04)
