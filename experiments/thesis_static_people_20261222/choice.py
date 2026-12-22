from order import source
from people import *
import pandas as pd
from model import legacy
def main(out,formal):
    out.mkdir();opts=[]
    major=read(E/'wtc_four_20261221/frozen/index.json')
    profiles={n:read(ROOT/major['config'][str(n)])['profile'] for n in [25,50,100,200]}
    scores={(int(a['n']),int(a['i']),a['method'],int(a['repeat'])):a for a in rows(checked(F,'full_a/runs.csv'))}
    runs=iter(rows(formal/'runs.csv'))
    for s,allruns in source():
        groups={}
        for k,routes in allruns.items():
            n,i,m,j=k
            a=scores[k];q=next(runs)
            assert k==(int(q['n']),int(q['i']),q['method'],int(q['rep']))
            served=tuple(sorted(v for r in routes for v in r if v<=n))
            assert len(served)==int(a['total'])
            candidate=dict(name=m+str(j),ride=float(q['ride']),persons=int(q['people']),extra=float(q['extra']),J=float(a['J']),
                trips=int(q['trips']),km=float(a['km']),energy=float(a['energy']),late=float(a['cargo_late_min']),timely=int(a['ontime_cargo']))
            calc=legacy(dict(n=n,cap=(n+5)//6,energy_kwh=candidate['energy'],cargo_late_min=candidate['late'],
                pax_late_min=0.,trips=candidate['trips'],rejected=n-len(served)),profiles[n])
            assert abs(calc-candidate['J'])<1e-5,(calc,candidate['J'])
            groups.setdefault(served,{})[digest(routes)]=candidate
        for names,w in groups.items():
            if len(w)<2:continue
            S=list(w.values())
            assert len({r['persons']for r in S})==1 and max(x['ride']-x['extra']for x in S)-min(x['ride']-x['extra']for x in S)<1e-7
            best=min(S,key=lambda x:(x['J'],x['ride']))
            pax=min(S,key=lambda x:(x['ride'],x['J']))
            keep=[x for x in S if x['timely']>=best['timely'] and all(x[k]<=best[k]+1e-8 for k in ['km','energy','trips','late'])]
            safe=min(keep,key=lambda x:(x['ride'],x['J']))
            opts.append(dict(n=n,i=i,served=digest(names),selected=best['name'],other=pax['name'],members=len(S),base=best['ride'],persons=best['persons'],
              gain=best['ride']-pax['ride'],gain_person=(best['ride']-pax['ride'])/best['persons'],safe=best['ride']-safe['ride'],
              **{k:pax[k]-best[k]for k in ('J','timely','late','km','energy','trips')}))
    assert next(runs,None)is None
    table(out/'sets.csv',opts)
    d=pd.DataFrame(opts)
    summary=[]
    for n,g in d.groupby('n'):
        shorter=g[g.gain>1e-7];strong=shorter[shorter.J>1e-5];safer=g[g.safe>1e-7]
        summary.append(dict(n=n,groups=len(g),scenes=g.i.nunique(),short=len(shorter),strict=len(strong),strict_cases=strong.i.nunique(),
            no_loss=len(safer),lost_punctual=(strong.timely<0).sum(),more_trips=(strong.trips>0).sum(),
            over1=(strong.gain_person>1).sum(),max_gain=strong.gain_person.max()))
    table(out/'summary.csv',summary)
if __name__=='__main__':main(P/sys.argv[1],P/sys.argv[2])
