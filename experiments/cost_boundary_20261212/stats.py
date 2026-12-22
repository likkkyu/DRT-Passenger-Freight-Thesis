from pathlib import Path
import pandas as pd,numpy as np
g=Path(__file__).resolve().parent;f=g.parent/'degree_review_20261212'
if (g/'runs.csv.gz').exists():
 x=pd.read_csv(g/'runs.csv.gz')
else:
 paths=sorted(g.glob('*_runs/*.csv'))
 assert len(paths)==1920
 x=pd.concat([pd.read_csv(y) for y in paths],ignore_index=True)
 x.to_csv(g/'runs.csv.gz',index=False)
assert len(x)==28800
assert (x.rep==(x.day-22)*3+x.trial).all() and (x.both<=x.cargo).all() and (x.cargo<=x.accepted).all()
assert not x.duplicated(['scene','arm','reserve','rep','mode']).any()
assert set(x.day)==set(range(22,32)) and set(x.trial)=={0,1,2}
assert x.scene.nunique()==32 and x.groupby(['arm','reserve','mode']).size().eq(960).all()
assert x.groupby(['scene'])[['pax','trip','demand']].nunique().eq(1).all().all()
assert tuple(x.groupby('scene')[['pax','trip','demand']].first().sum())==(958,171,629)
x['plan']=x.arm.str[0]
idx=['mode','scene','rep','plan']
b=x[x.arm.str[-1]=='1'].set_index(idx)
x=x.join(b[['km','overtime','duration','paxok']],on=idx,rsuffix='_p',validate='many_to_one')
for a in ['km','overtime','duration','paxok']:x['d'+a]=x[a]-x[a+'_p']
x['cost']=x.dkm+13.4*x.dovertime
x['full']=x.cargo*8-x.cost;x['timely']=x.both*8-x.cost
x['loss']=(x.full< -1e-7).astype(int)
for nm,keys in [('days',['mode','arm','reserve','day']),('summary',['mode','arm','reserve'])]:
 h=x.groupby(keys)[['trip','overtime','pax','paxok','own5','both','cargo','full','timely','loss','dkm','dovertime','dduration','dpaxok','late_return','cost']].mean()
 h['ok']=100*h.paxok/h.pax;h['over']=100*h.overtime/h.trip;h['late']=100*h.own5/h.pax
 h['drop']=-100*h.dpaxok/h.pax
 h['breakeven']=h.cost/h.cargo
 h.to_csv(g/(nm+'.csv'))
 if nm=='days':days=h
print(h[['over','ok','both','cargo','full','timely','drop']].round(4).to_string())
w=days.reset_index().query("arm=='B3' and reserve==20")
print(w.groupby('mode')[['over','ok','drop','full','timely']].agg(['min','max']).round(4).to_string())
print('days +',w.assign(pos=w.full>0,neg=w.full<0,viol=w['drop']>.5).groupby('mode')[['pos','neg','viol']].sum())
print('days B1 vs A1', (days.xs(('B1',0),level=('arm','reserve')).over < days.xs(('A1',0),level=('arm','reserve')).over).groupby(level=0).sum())
# Keep primary traffic from the main text independent of the external pressure runs.
y=pd.read_csv(f/'levels.csv').query("arm in ['B2','B3']").merge(pd.read_csv(f/'time_cost.csv').rename(columns={'r':'reserve'})[['arm','reserve','km','duration']],on=['arm','reserve'])
base=pd.read_csv(f/'levels.csv').query("arm=='B1'").iloc[0]
y['ot']=y.overtime-base.overtime
energy=np.array([94,92,98,104])*.8576/100
maint=np.array([75,152,211,242])/1000
c=energy+maint
print('km costs',c,'mean',c.mean())
rows=[]
for _,z in y.iterrows():
 assert abs(z.full-(8*z.cargo-z.km-z.ot*13.4))<1e-7
 for price in [*c,c.mean(),1.]:
  for overtime in [0,13.4,26.8]:
   for hour in [0,10]:
    for rule,qty in [('full',z.cargo),('timely',z.both)]:
     cost=z.km*price+z.ot*overtime+hour*z.duration/60
     rows.append(dict(arm=z.arm,reserve=z.reserve,perkm=price,pertrip=overtime,perhour=hour,rule=rule,quantity=qty,threshold=cost/qty,net8=8*qty-cost,net015=.15*qty-cost))
t=pd.DataFrame(rows);t.to_csv(g/'cost.csv',index=False)
print(t.query("perkm==@c.mean() and pertrip==13.4 and perhour==0").round(4).to_string(index=False))
print(t.query("arm=='B3' and reserve==20 and perkm==@c.mean()").round(4).to_string(index=False))
