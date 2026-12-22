"""Compare the independent audit with all transfer tables, keeping solver and wall time separate."""
from stats import *
archive=ROOT/'outputs/wtc_autodl_split_20261221/progress_1222_1556'
def main(out):
    summaries=load('summary',archive)
    r=load('full_a/runs')
    u=load('all_individual_runs',archive)
    p=load('full_a/scip');q=load('scip_formal',archive)
    assert len(u)==len(r)==8800 and len(p)==len(q)==54
    a=r.merge(u,on=['n','method','i','repeat','scenario'],validate='one_to_one')
    assert len(a)==8800 and (a.total==a.served).all() and (a.eligible==a.evaluations).all()
    assert (a.device_x.map(dict(mac='Mac',new='AutoDL Intel',old='AutoDL AMD'))==a.device_y).all()
    assert np.allclose(a.elapsed_s,a.wall_s,atol=1e-7,rtol=0)
    assert np.allclose(a.service_pct,a.total*100/a.n,atol=1.e-9,rtol=0)
    a['gap']=abs(a.J_x-a.J_y)
    assert a.gap.max()<.02
    print('abs J gap',a.gap.max())
    a.groupby(['n','method']).gap.agg(['max','mean']).to_csv(out/'cost_gap.csv')
    s=q.merge(p,on=['n','i','scenario','status'],validate='one_to_one')
    assert len(s)==54 and (s.total==s.served).all() and (s.optimal==0).all()
    for k in ['wall_s','solver_s','J']:assert np.allclose(s[k+'_x'],s[k+'_y'],atol=1.e-7,rtol=0)
    data=pd.concat([u,q]);results=[]
    paired=load('four_method_paired',archive)
    assert len(summaries)==len(paired)==16
    for paired_flag,df in enumerate([summaries,paired]):
        for z in df.itertuples():
            v=data[(data.n==z.n)&(data.method==z.method)]
            if paired_flag:
                cases=set(map(int,z.case_ids.split(';')))
                assert cases==set(p[p.n==z.n].i)
                v=v[v.i.isin(cases)]
            else:assert len(v)==z.records
            groups=v.groupby('i')
            assert groups.ngroups==(z.cases if paired_flag else z.common_cases)
            row=dict(n=z.n,method=z.method,scope='common_scip' if paired_flag else 'all_available',repeats=len(v)//groups.ngroups,cases=groups.ngroups)
            for k,c in [('mean_s','solver_s' if z.method=='SCIP' else 'wall_s'),('service_pct','service_pct'),('mean_J','J')]:
                assert abs(groups[c].mean().mean()-getattr(z,k))<1e-7
                row[k]=getattr(z,k)
            row['wall_s']=groups.wall_s.mean().mean()
            results.append(row)
    table(out/'reconciled.csv',results)
    files=[archive/f for f in ['summary.csv','scip_formal.csv','all_individual_runs.csv','four_method_paired.csv']]
    files+=[SRC/'inputs.json',SRC/'runs.csv',PREV/'SHA256SUMS',PAIR/'final/audit.json',PAIR/'snapshot_final.tar.gz',PAIR/'n100_samples.pt',PAIR/'n200_samples.pt']
    files+=list(PREV.glob('*.py'))+[PREV/'enumerate.cpp']
    (out/'inputs.json').write_text(json.dumps({str(f.relative_to(ROOT)):sha(f)for f in files},ensure_ascii=False,indent=1,sort_keys=True))
if __name__=='__main__':main(fresh())
