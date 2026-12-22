from pathlib import Path
import pandas as pd,numpy as np
out=Path(__file__).resolve().parent
x=pd.read_csv(out/'runs.csv.gz')
b=pd.read_csv(out/'bookings.csv.gz');t=pd.read_csv(out/'trips.csv.gz')
keys=['scenario','arm','mode']
idcols=['scene','rep']
assert not x.duplicated(keys+idcols).any()
assert (x.groupby(keys).size()==960).all()
assert (x.groupby(keys).pax.sum()==958*30).all() and (x.groupby(keys).trips.sum()==171*30).all()
def priced(frame):
    net=8*frame.cargo-frame.km-13.4*frame.overtime
    return net
x['net']=priced(x)
for key,sub,index in [('base',x.query('mode=="P"'),['scenario','arm',*idcols]),('prior',x.query('mode=="P" and arm=="frozen"'),['scenario',*idcols])]:
    x=x.join(sub.set_index(index).net.rename(key),on=index)
x['income']=x.net-x.base
x['loss']=100*(x.income< -1e-6)
x['global']=x.net-x.prior
stats=x.groupby(keys).mean()
rates={'overtime':'trips','late_return':'trips','ride':'pax','pickup':'pax','either':'pax','own5':'pax','original5':'pax','ownEither':'pax'}
for k,v in rates.items():stats[k]=100*stats[k]/stats[v]
stats.to_csv(out/'summary.csv')
print(stats.loc['affine'][['planned','both','km','pickup','ride','either','own5','original5','overtime','income','global','loss']].round(3).to_string())
print(stats.loc['old','frozen'][['both','pickup','ride','either','own5','overtime','income']].iloc[:4])
b['change']=b.start-b.original
b['past']=b.change>5.006
print(b.groupby(['arm','mode']).agg({'ride':'mean','change':['mean','min','max'],'past':'sum'}))
print(t.groupby(['arm','mode']).agg({'slack':['mean',lambda z:(z<5-.006).sum()],'duration':'sum'}))
print(stats.reset_index().query('mode=="M0" or mode=="P"')[['scenario','arm','mode','either','overtime','income']].round(3).to_string(index=False))
z=x.query('scenario=="affine"').set_index(['arm','mode',*idcols]).sort_index()
rng=np.random.default_rng(261212)
ii=rng.integers(32,size=(10000,32,1));jj=rng.integers(30,size=(10000,32,30))
def bs(s):return s.to_numpy().reshape(32,30)[ii,jj].sum((1,2))
den={k:bs(z.loc['buffer','P'][k]) for k in ['pax','trips']}
rows=[]
def evaluate(A,B,ks):
    a=z.loc[A]
    for k in ks.split():
        delta=a[k] if not B else a[k]-z.loc[B][k]
        m=delta.mean()
        if k in rates:
            n=rates[k]
            m=m*100/a[n].mean();r=100*bs(delta)/den[n]
        else:r=bs(delta)/960
        scene=delta.groupby(level=0).mean()
        rows.append([':'.join(A),':'.join(B) if B else 'level',k,m,*np.quantile(r,[.025,.975]),(scene>1e-6).sum(),(scene< -1e-6).sum()])
for arm,base in [('fit','frozen'),('fit','old'),('buffer','oldbuf'),('buffer','fit'),('buffer','frozen')]:
    for mode in ['P','M0']:
        evaluate((arm,mode),(base,mode),'overtime pickup ride either original5 own5 both income global')
for mode in ['P','M0','M5','M10','T5','T10','A5']:
    evaluate(('buffer',mode),None,'overtime ride income global')
    if mode!='P':evaluate(('buffer',mode),('buffer','P'),'overtime ride either km')
evaluate(('buffer','M10'),('buffer','M0'),'overtime both income')
evaluate(('buffer','M10'),('buffer','T5'),'income')
df=pd.DataFrame(rows,columns='a b metric mean lo hi higher lower'.split());df.to_csv(out/'contrasts.csv',index=False)
loo=[]
for (sc,arm),group in x.groupby(['scenario','arm']):
    vals=group.pivot(index=idcols,columns='mode',values='income').groupby(level=0).mean()
    for i in vals.index:
        choice=vals.drop(i).mean().idxmax()
        loo.append([sc,arm,i,choice,vals.loc[i,choice]])
pd.DataFrame(loo,columns='scenario arm scene choice gain'.split()).to_csv(out/'heldout.csv',index=False)
evaluate(('buffer','M10'),('frozen','M10'),'overtime both ride income global')
evaluate(('buffer','M10'),('buffer','T10'),'income')
df=pd.DataFrame(rows,columns='a b metric mean lo hi higher lower'.split())
df.to_csv(out/'contrasts.csv',index=False)
