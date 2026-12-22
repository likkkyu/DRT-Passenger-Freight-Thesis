"""Evaluate ordering on audited feasible outcomes only. No policy learning."""
from choose import *
import pandas as pd
import numpy as np
def guarded_return(saved,base_km,km_saved,extra_min,*,protect_time):
    """For a fixed, already audited commitment set and a feasible pure reference only."""
    if not all(math.isfinite(x)for x in (saved,base_km,km_saved,extra_min)):raise ValueError('missing measurement')
    if int(saved)!=saved or saved<0 or not 0<base_km or km_saved< -1e-7 or km_saved>=base_km:raise ValueError('ineligible plan')
    if protect_time and extra_min>1e-7:return None
    return saved+max(0.,km_saved)/base_km
def tests():
    assert guarded_return(0,100.,100.-1e-6,0.,protect_time=False)<guarded_return(1,100.,0.,0.,protect_time=True)
    assert guarded_return(1,20.,1.,1.,protect_time=True) is None
    assert guarded_return(0,100.,5.,1.,protect_time=False)==.05
    for args in [(-1,10.,0.,0.),(0,20.,-1.,0.),(0,20.,20.,0.),(1,0,0,0),(0,10,2,float('nan'))]:
        try:guarded_return(*args,protect_time=False)
        except ValueError:continue
        raise AssertionError(args)
def main(out):
    tests()
    source=pd.read_csv(HERE/'clock_a/plans.csv')
    refs=pd.read_csv(HERE/'clock_a/references.csv').set_index(['n','i'])
    assert not source.duplicated(['n','i','k']).any()
    choices=[];ambiguity=[];clocks=[];ranking=[]
    prior=read(HERE/'compare_a/selected.json')
    idmap={(z['n'],z['i'],z['index']):tuple(z['idx'])for z in prior}
    report=pd.read_csv(HERE/'compare_a/scores.csv')
    for (n,i),d in source.groupby(['n','i']):
        n=int(n);i=int(i)
        r=refs.loc[n,i];a,q=final_data(n,i,'final')
        seq=read(HERE/'all_a'/f'{n}_{i:02d}.json')['ids']
        ref=q['groups']['pure'];assert seq[int(r.base)]==ref['idx']
        assert (d.peak2>=0).all()
        denom=ref['km']
        ids={v.k:tuple(seq[v.k])for v in d.itertuples()}
        rows={v.k:v for v in d.itertuples(index=False)}
        def metric(v):return (-v.saved,math.floor((denom-v.km-a['base_km'])*1e8+.5),-v.moved,ids[v.k])
        for v in rows.values():
            unguarded=guarded_return(v.saved,denom,v.km,v.net2,protect_time=False)
            guard=guarded_return(v.saved,denom,v.km,v.net2,protect_time=True)
            ranking.append(dict(n=n,i=i,k=v.k,reference_km=denom,score=unguarded,guarded=guard))
        old_best=max(v.J for v in rows.values())
        most=max(v.count for v in rows.values())
        for label,eligible in [('J',[v for v in rows.values()if abs(v.J-old_best)<1.e-10]),
                               ('count',[v for v in rows.values()if v.count==most])]:
            amb=dict(n=n,i=i,score=label,options=len(eligible),positive=int(max(v.moved for v in eligible)>0))
            for field in ['km','co','post','moved','timely','net','net2','saved','raw']:
                values=[getattr(v,field)for v in eligible]
                amb[field+'_low']=min(values);amb[field+'_high']=max(values)
            ambiguity.append(amb)
        for rule,filt,key in [
            ('km',lambda v:True,metric),
            ('J',lambda v:old_best-v.J<1.e-10,metric),
            ('count',lambda v:v.count==most,metric),
            ('time_first',lambda v:True,lambda v:(-v.saved,round(v.net2,7),metric(v))),
            ('guard_old',lambda v:v.net<=1e-7,metric),
            ('guard_new',lambda v:v.net2<=1e-7,metric),
        ]:
            w=min(filter(filt,rows.values()),key=key)
            if rule in ('km','guard_new'):
                best=max(s for v in rows.values() if (s:=guarded_return(v.saved,denom,v.km,v.net2,protect_time=rule=='guard_new')) is not None)
                assert abs(best-guarded_return(w.saved,denom,w.km,w.net2,protect_time=False))<1e-9
            if rule in ('km','guard_old'):
                rec,=report[(report.n==n)&(report.i==i)&(report['mode']=='all')&(report.guard==int(rule=='guard_old'))&(report.pref=='km')&(report.cap=='180')].itertuples(index=False,name=None)
                assert ids[w.k]==idmap[n,i,rec[6]]
            choices.append(dict(rule=rule,**w._asdict()))
            if rule=='km':
                clocks.append(dict(n=n,i=i,k=w.k,base=int(r.base),peak_before=r.peak,peak_after=r.peak2,
                    unadjusted=r.duration,adjusted=r.adjusted,base_reduced=r.duration-r.adjusted,
                    share_reduced=r.duration+w.net-r.adjusted-w.net2,km=w.km,driving=-2.4*w.km,service=0,
                    waiting=w.wait,waiting2=w.wait2,bus=w.bus_min,freight=w.net-w.bus_min,freight2=w.net2-w.bus_min,
                    net=w.net,net2=w.net2,raw=w.raw,indifference_per_hour=(60*w.raw/w.net2 if w.net2>1e-7 else None)))
    data=pd.DataFrame(choices)
    assert len(data)==384
    summary=data.groupby(['n','rule'])[['saved','moved','co','post','km','energy','timely','net','net2','peak','peak2','raw']].sum()
    for f in ['net','net2']:summary[f+'_longer']=data.groupby(['n','rule'])[f].apply(lambda s:(s>1e-7).sum())
    summary.to_csv(out/'totals.csv',encoding='utf-8-sig')
    table(out/'ranks.csv',ranking);table(out/'choices.csv',choices);table(out/'ties.csv',ambiguity);table(out/'changes.csv',clocks)
    print(summary.round(2).to_string())
if __name__=='__main__':main(fresh())
