"""Carry extra feasible counterexamples into the comparison without changing the original runs."""
import review,strict
from review import *
from collections import Counter
getruns=review.readruns
def supplemented(sources):
    result=getruns(sources)
    for i,name in ((3,'residual_extra'),(32,'residual_d')):
        z=read(D/name/f'check_{i}.json')
        check(z['possible']>0 and z['i']==i,'source')
        result[i].append(('partition',dict(orders=needed({'cargo':z['paths']}),k=2,routes=z['paths'],km=z['km'])))
    return result
def portions(x,path):
    loc=[x['depot']]+x['loc']
    h=set()
    pkg={}
    on=set()
    pax=[i for i,a in enumerate(path) if x['node_type'][a-1]]
    check(pax,'pure passenger')
    prev=0
    for j,a in enumerate(path):
        leg=math.dist(loc[prev],loc[a])*10
        for k in on:
            pkg[k]['km']+=leg
            pkg[k]['co']+=leg*bool(h)
        v=(a-1)%50+1
        if x['node_type'][a-1]:
            if a<=50:h.add(v)
            else:h.remove(v)
        elif a<=50:
            on.add(a)
            pkg[a]=dict(kg=round(20*x['demand_cargo'][a-1]),start=j,km=0.,co=0.)
        else:
            on.remove(v)
            p=pkg[v];p['end']=j
            p['kind']='concurrent' if p['co']>1.e-10 else 'after' if p['start']>max(pax) else 'before' if j<min(pax) else 'between'
        prev=a
    check(not h and not on,'return')
    return pkg
def analyze(out,place):
    plans=read(D/place/'routes.json')
    g=defaultdict(list)
    counts=[]
    goods=[]
    for w in plans:
        if w['rule']=='both':g[w['i']].append(w)
    for s,b,orig in data():
        for w in g[s.i]:
            m=dict(i=s.i,fixed=w['fixed'],limit=w['limit'],gain=w['gain'])
            p=[]
            for j,path in enumerate(w['original']):
                for order,info in portions(s.e.s,path).items():
                    p.append(dict(**m,trip=j,order=order,**info))
            check(len(p)==w['shared'],'total')
            check(abs(sum(a['km']*a['kg'] for a in p)-w['kgkm'])<1e-6,'work')
            check(abs(sum(a['co']*a['kg'] for a in p)-w['co_kgkm'])<1e-6,'co')
            z=Counter(a['kind'] for a in p)
            goods.extend(p)
            counts.append(dict(**m,shared=len(p),concurrent=z['concurrent'],before=z['before'],after=z['after'],between=z['between'],
                shifted=w['shifted'],higher=round(w['delay'],6),km_diff=w['distance_delta'],advance=w['advance'],peak_delta=w['peak_delta']))
    table(out/'goods.csv',goods)
    table(out/'counts.csv',counts)
    summary=[]
    for j in range(8):
        z=counts[j::8]
        summary.append(dict(fixed=z[0]['fixed'],limit=z[0]['limit'],
            **{k:sum(v[k] for v in z) for k in 'gain shared concurrent before after between shifted km_diff'.split()},
            gain_with_co=sum(v['gain']>0 and v['concurrent']>0 for v in z),
            gain_without_co=sum(v['gain']>0 and not v['concurrent'] for v in z),
            gain_peak_down=sum(v['gain']>0 and v['peak_delta']<0 for v in z)))
    table(out/'summary.csv',summary)
if __name__=='__main__':
    review.readruns=strict.readruns=supplemented
    a,b,c=sys.argv[1:4]
    review.main(outdir(a),'scan_a','case61')
    strict.main(outdir(b),a,'scan_a','case61')
    analyze(outdir(c),b)
