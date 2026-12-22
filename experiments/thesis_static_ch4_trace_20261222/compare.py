from replay import *
import pandas as pd
out=fresh()
tables=read(D/'word.json')['tables']
def get(n):
    f=D/(n+'.csv');digest(f);return pd.read_csv(f)
rows=[]
def compare(num,t,j,values):
    actual=[v.strip() for c in tables[t][1+j][1:] for v in c.replace('～','／').split('／')]
    assert len(actual)==len(values),(num,j,actual,values)
    for col,(v,w) in enumerate(zip(actual,values)):
        if v=='—':
            assert w is None;continue
        step=10**(-len(v.split('.')[1])) if '.' in v else 0
        gap=abs(float(v)-w)
        status='outside' if gap>step*.5+1e-8 else 'half' if step and abs(gap-step*.5)<1e-9 else 'ok'
        rows.append(dict(table='4-'+str(num),word_table=16+t,row=j+1,value_index=col+1,word=v,raw=w,status=status))
a=get('tables_a/fixed')
for j,(u,h) in enumerate([(0,999),(3,999),(5,999),(10,999),(999,0),(999,5),(999,10),(999,15)]):
    vals=[]
    for f in ('0','1'):
        x=a[(a.b==u)&(a.h==h)&(a.f==f)]
        assert x.i.nunique()==len(x)==32
        vals.extend([x.goods.sum(),x.timely.sum(),x.up.mean(),x.ride.mean()])
    compare(1,0,j,vals)
    z=get('tables_a/joint');z=z[(z.b==u)&(z.h==h)]
    compare(2,1,j,z[['solo','goods','mixed','trips']].mean().tolist())
b=get('tables_a/intensity')
for j,f in enumerate([.5,.75,1]):
    y=b[(b.f==f)&(b.cap==20)]
    compare(3,2,j,[y.offered.sum(),y.goods.sum(),100*y.goods.sum()/y.offered.sum(),y.extra_km.mean()])
c=get('single_a/spatial').merge(get('tables_a/orders'),on=['i','v'],validate='1:1')
assert len(c)==629
for j,w in enumerate([c[c.near==1],c[c.near==0],c]):
    compare(3,3,j,[len(w),w.extra.mean() if j<2 else None,w.ok.sum(),w.selected.sum()])
for j,k in enumerate(['km','energy','trips']):compare(4,4,j,read(D/'full_b/stats.json')[k])
d=get('tables_a/factorial')
for j,(ad,r) in enumerate(itertools.product([0,1],repeat=2)):
    f=d[(d['add']==ad)&(d.reorder==r)]
    assert len(f)==f.i.nunique()==32
    compare(6,6,j,f[['mixed','new_goods','new_trips','old_km','new_km','km']].mean().tolist())
    compare(7,7,j,f[['up','up90','ride','ride90']].mean().tolist())
    compare(7,8,j,f[['goods','timely','early5','ride5','ride10']].sum().tolist())
    compare(8,9,j,[f.mixed.sum(),f.co.sum(),f.mixed.sum()-f.co.sum(),100*f.share_km.sum()/f.old_km.sum()])
for j,(l,m) in enumerate(itertools.product([0,5],['0','1','start','both'])):
    g=a[(a.b==l)&(a.h==l)&(a.f==m)]
    assert g.i.nunique()==len(g)==32
    # Table 4-9 also contains a text column after the policy threshold.
    i=9+1
    tables[i][1+j]=tables[i][1+j][:1]+tables[i][1+j][2:]
    compare(9,i,j,g[['goods','timely','co','early_trip','ret_late']].sum().tolist())
e=get('tables_a/enum')
for j,l in enumerate([0,5]):
    y=e[(e.b==l)&(e.tol>0)]
    compare(10,11,j,[sum(y.goods>0),y.before.sum(),y.before_ok.sum(),y.goods.sum(),y.timely.sum(),sum((y.goods>0)&(y.goods==y.before)),y.goods.sum()-y.before.sum()])
write(out,'comparison.csv',rows)
print(Counter(x['status']for x in rows),[x for x in rows if x['status']=='outside'][:6])
save(out,'inputs.json',files)
