"""Retrospective paired checks, read-only inputs. Run with a new output folder."""
from stage import *

def small(out):
    z=[];samples=data()
    for i in range(1,33):
        s=matrix(samples[i])
        for arm,x in read(P/f'road_results/scene_{i:03}.json').items():
            for tag in ('initial','final'):
                q,m=audit(s,x[tag]['routes'],x[tag]['cost'])
                def check(name,k,j,d):
                    if d>1e-7:
                        z.append(dict(i=i,arm=arm,stage=tag,test=name,order=k,trip=j+1,sec=d*60))
                for k,(b,r,drop,j) in q.p.items():
                    check('board',k,j,b-s.w[k,1])
                    check('ride',k,j,r-min(s.t[k,k+50]+30,70))
                for k,v in q.g.items():check('collect',k,v[2],v[4])
                for j,r in enumerate(q.rows):
                    check('duration',None,j,r.end-r.start-180)
                    check('shift',None,j,r.end-360)
    table(out/'tolerance.csv',z)
    print(z)

def formal(out):
    data=[];hashes={}
    def log(p):
        hashes[str(p.relative_to(E.parent))]=sha(p);return read(p)
    prior=log(R/'road_native_formal_test_v1_analysis.json')
    meta=pd.read_csv(HERE/'policies_b/meta.csv').query("stage=='raw' and role=='best'").set_index('seed')
    for seed in (0,1234,4321,8765):
        f=R/('road_native_formal_test_v1_controls_lns3s_seed1234' if not seed else f'road_native_formal_test_v1_neural_lns3s_model{seed}_search1234')
        report=log(f/'report.json')
        assert report['test_pool_sha256']==sha(ck.POOL)==prior['test_pool_sha256']
        assert report['model_lock_sha256']==sha(R/'road_native_model_lock_v1.json')
        assert report['lns_seconds_per_instance']==3 and report['lns_seed']==1234
        assert report['status']=='completed' and len(report['rows'])==128
        if seed:assert report['checkpoint_sha256']==meta.loc[seed,'sha256']
        for i in range(128):
            x=log(f/f'instance_{i:03}.json')
            assert x==report['rows'][i] and x['test_index']==i
            a,b=(x['neural'],x['neural_lns']) if seed else (x['insertion'],x['lns'])
            for u in (a,b):
                assert u['audit']['valid'] and not u['audit']['violations']
                assert all(u['audit'][k]==u['cost'][k] for k in ('completed','vehicles'))
            if seed:audit(ck.sample(i),a['routes'],a['cost'])
            assert 'routes' not in b
            data.append(dict(i=i,seed=seed,init=a['cost']['completed'],end=b['cost']['completed'],
                initial_s=a['seconds'],search_s=b['search_seconds'],integrated_s=b['integrated_seconds'],
                evals=b['route_evaluations'],iterations=b['iterations'],discard=b['partial_last_iteration_discarded']))
    table(out/'extra3.csv',data)
    (out/'inputs.json').write_text(json.dumps(hashes,sort_keys=True))
    x=pd.DataFrame(data);g=x[x.seed!=0].groupby('i').mean();c=x[x.seed==0].set_index('i')
    print(x.groupby(x.seed!=0).mean().to_string())
    d=2*(g.end-c.end).to_numpy()
    # The original analysis first consumes 4*5 summaries, 3*5 contrasts and 1 order contrast.
    rng=np.random.default_rng(2026111402)
    for j in range(37):ix=rng.integers(0,128,(20000,128))
    ci0=np.quantile(d[ix].mean(1),[.025,.975])
    assert np.allclose(ci0,prior['paired_contrasts']['hybrid_minus_lns']['service_rate_percentage_points']['bootstrap_95_ci'])
    print(d.mean(),ci0,collections.Counter(d))

def larger(out):
    a=pd.read_csv(HERE/'progress_b/runs.csv').query('n==200')
    assert len(a)==2199 and not a.duplicated(['i','method','repeat']).any()
    assert list(a.groupby('i').size().loc[lambda s:s!=11].items())==[(52,10)]
    x=a[a.i!=52];cols=['total','pax','cargo','ontime_cargo','trips','km','cargo_late_min']
    m=x.groupby(['method','i'])[cols].mean()
    rows=[]
    for alt in ['GA','SA']:
        d=m.loc['DRL']-m.loc[alt]
        print(alt,'more served but fewer timely',int(((d.total>0)&(d.ontime_cargo<0)).sum()))
        for k in cols:
            avg,lo,hi=ci(d[k],26122215)
            rows.append(dict(method=alt,metric=k,drl=m.loc['DRL'][k].mean(),other=m.loc[alt][k].mean(),
                diff=avg,low=lo,high=hi,up=(d[k]>0).sum(),tie=(d[k]==0).sum(),down=(d[k]<0).sum()))
    table(out/'paired199.csv',rows)
    one=next((E.parent/'outputs/wtc_autodl_split_20261221/progress_1222_1447').rglob('052_DRL_0.json'))
    cn=read(one)['best']['audit']['cn'];assert cn==82
    for k,mx in [('total',200),('ontime_cargo',cn)]:
        upper=a[a.method=='DRL'][k].mean()-a[a.method=='SA'][k].sum()/1000
        print('DRL - SA',k,upper-mx/1000,upper)
if __name__=='__main__':
    out=start()
    small(out);larger(out);formal(out)
