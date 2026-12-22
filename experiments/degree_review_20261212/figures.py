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
v=pd.read_csv(f/'overlap.csv').query('reorder==0').copy()
v['share']=v.mixed/v.oldkm*100
t=v.pivot(index='scene',columns='add',values='share').sort_values(by=0).reset_index()
z=np.arange(1,33)
fig,ax=plt.subplots(figsize=(6.1,2.35))
ax.grid(axis='y',color='.9')
ax.vlines(z,t[0],t[1],color='#788895',lw=1)
ax.scatter(z,t[0],color=blue,s=18,label='固定原车次',zorder=3)
ax.scatter(z,t[1],edgecolors=red,facecolors='white',s=17,marker='s',label='允许增开',zorder=4)
ax.set(xticks=[1,4,8,12,16,20,24,28,32],yticks=range(0,36,5),xlim=(0,33),ylim=(-1.5,36),xlabel='场景排序（按固定原车次时的同行里程占比从低到高）',ylabel='同行里程占比（%）')
ax.legend(loc='upper left',frameon=False,ncol=2,fontsize=9)
print(t.describe()); print('paired drops',sum(t[0]>t[1]),sum(t[0]<t[1]))
save(4)
y=pd.read_csv(f.parent/'verification_20261212/transitions.csv')
a=(y[['locked','insertion','resequence']]!='unserved').groupby(y.scene).sum()
fig,ax=plt.subplots(figsize=(6.1,2.35));ax.grid(axis='y',color='.9')
z=np.arange(-1,8)
for s,label,offset,col in [(a.insertion-a.locked,'保序较锁定',-.2,blue),(a.resequence-a.insertion,'重排较保序',.2,red)]:
 vals=s.value_counts().reindex(z,fill_value=0)
 print(label,vals.to_list(),s.sum(),s.median())
 bars=ax.bar(z+offset,vals,width=.375,color=col,label=label)
 if offset>0:
  for b in bars:b.set_hatch('////');b.set_edgecolor('white');b.set_linewidth(.3)
 ax.bar_label(bars,labels=[str(k) if k else '' for k in vals],fontsize=9,padding=2)
ax.set(xticks=z,yticks=range(0,17,4),ylim=(0,17),xlabel='每个场景完成的动态订单净增量（笔）',ylabel='场景数（个）')
ax.legend(frameon=False,fontsize=9)
save(5)
s=pd.read_csv(f/'heldout.csv').query("criterion=='full'")
a=s.query('delta==0.5').set_index('scene');b=s.query('delta==0').set_index('scene')
x=100*(b.paxok-a.paxok)/a.pax;y=a.full/30
fig,ax=plt.subplots(figsize=(6.1,3.05))
ax.grid(axis='y',color='.9')
ax.axhline(0,c='.35',lw=.75)
ax.axvline(.5,ls='--',c='.32',lw=1)
ax.text(.55,-10.8,'0.5 个百分点',fontsize=9)
for mask,m,c in [(x<=.5,'o',blue),(x>.5,'^',red)]:
 ax.scatter(x[mask],y[mask],marker=m,s=26,c=c,edgecolors='white',linewidths=.55,zorder=3)
for k in [45,41,77,30]:
 ax.annotate('场景 '+str(k),(x[k],y[k]),xytext=((-38 if k==41 else 5),(-13 if k==41 else 2)),textcoords='offset points',fontsize=9)
ax.annotate('16 个场景重合',(0,0),xytext=(47,-41),textcoords='offset points',fontsize=9,arrowprops=dict(arrowstyle='-',color='.35',lw=.65))
ax.set(xlim=(-.115,3.1),ylim=(-13.7,10.5),yticks=range(-12,9,4),xlabel='相对仅载客的综合达标率降幅（百分点）',ylabel='平均增量收支（元／次）')
save(6)
pure=pd.read_csv(f.parent/'dynamic_calibrated_20261212/runs.csv').query("cv==0.2 and arm=='B1'")
rows=[]
for i,r in a.iterrows():
 u=pd.read_csv(f/'rows'/f"{i}_{int(r.reserve)}.csv").query('arm==@r.arm').sort_values('rep')
 k=pure.query('scene==@i').sort_values('rep')
 assert len(k)==len(u)==30 and u.rep.to_list()==k.rep.to_list()
 dm=u.km.mean()-k.km.mean();do=u.overtime.mean()-k.overtime.mean();pay=u.cargo.mean()*8
 assert abs(pay-dm-13.4*do-y[i])<1e-7
 rows.append(dict(scene=i,arm=r.arm,drop=x[i],cash=y[i],cargo=u.cargo.mean(),pay=pay,dkm=dm,dover=do,penalty=13.4*do,passengers=u.pax.sum(),okchange=u.paxok.sum()-k.paxok.sum()))
out=pd.DataFrame(rows);print(out.query('scene in [30,41,45,77]').round(5).to_string(index=False))
out.to_csv(f/'decision.csv',index=False)
assert sum((x==0)&(y==0))==16
