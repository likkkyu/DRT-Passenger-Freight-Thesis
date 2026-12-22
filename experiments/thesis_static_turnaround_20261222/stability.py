"""Post hoc sensitivity. Both freight start conventions, with identical route identities."""
from ranking import *
def main(out):
    d=pd.read_csv(HERE/'clock_a/plans.csv')
    p=pd.read_csv(HERE/'rank_a/ranks.csv')
    score=pd.read_csv(HERE/'compare_a/scores.csv')
    u=read(HERE/'compare_a/selected.json')
    owner={(r['n'],r['i'],r['index']):tuple(r['idx'])for r in u}
    legacy=pd.read_csv(HERE/'compare_a/coverage.csv')
    audit=pd.read_csv(HERE/'all_a/trace.csv')
    assert not any(legacy.incomplete)and not any(audit.incomplete)
    assert audit.kept.sum()==len(d)==len(p)
    assert len(d.groupby(['n','i']))==64
    assert len(score)==64*170
    selection=[];checks=[]
    for (n,i),g in d.merge(p,on=['n','i','k'],validate='one_to_one').groupby(['n','i']):
        ids=read(HERE/'all_a'/f'{n}_{i:02d}.json')['ids']
        assert len(g)==len(ids)
        assert g.peak2.min()>=0 and g.peak.min()>=0
        full=list(g.itertuples(index=False))
        for mode in MODES[:-1]:
            allowed=[v for v in full if {'all':True,'before':v.post==0,'after':v.post==v.moved,'joint':v.moved==v.co}[mode]]
            pred=score[(score.n==n)&(score.i==i)&(score['mode']==mode)]
            for h in [0,1]:
                limit=[v for v in allowed if not h or v.net<=1.e-7]
                for line in pred[pred.guard==h].itertuples(index=False,name=None):
                    pref,cap,index=line[4:7]
                    if cap=='threshold':
                        cand=limit;key=lambda v:(-v.saved,round(v.max_min,7))
                    else:
                        cand=[v for v in limit if v.max_min<=float(cap)+1.e-7]
                        key=lambda v:(-v.saved,-v.moved,-round(v.km,7))if pref=='load'else(-v.saved,-round(v.km,7),-v.moved)
                    w=next(v for v in cand if tuple(ids[v.k])==owner[n,i,index])
                    assert key(w)==min(key(v)for v in cand)
                    checks.append((n,i,mode,h,pref,cap))
            for cap in CAPS:
                for clock in ['published','postponed','both','neither']:
                    def passed(v):
                        return ((clock not in ('published','both') or v.net<=1e-7)and
                                (clock not in ('postponed','both')or v.net2<=1e-7))
                    cand=[v for v in allowed if passed(v) and v.max_min<=cap+1.e-7]
                    w=min(cand,key=lambda v:(-v.saved,-round(v.km,8),-v.moved,ids[v.k]))
                    assert abs(w.score-max(v.score for v in cand))<1.e-9
                    selection.append(dict(mode=mode,cap=cap,clock=clock,**w._asdict()))
    assert len(checks)==64*4*2*17
    s=pd.DataFrame(selection)
    summary=s.groupby(['mode','cap','clock','n'])[['saved','moved','co','post','km','energy','net','net2','timely','peak','peak2']].sum()
    summary.to_csv(out/'totals.csv',encoding='utf-8-sig')
    s.to_csv(out/'choices.csv',index=False,encoding='utf-8-sig')
    print('checked',len(checks),'selected',len(s))
    print(summary.loc[('all',180)].round(3).to_string())
if __name__=='__main__':main(fresh())
