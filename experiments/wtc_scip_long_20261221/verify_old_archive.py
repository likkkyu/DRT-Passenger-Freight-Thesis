"""Verify the final old-cloud archive before shutting down its instance."""
from pathlib import Path
from collections import Counter, defaultdict
import statistics
import sys
import tarfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'wtc_shared_decoder_20261221'))
from experiment import ROOT,DEST,read,write,sha,dataset,config,replay,seeds
from budget import validate,pair
from formal_worker import check_files
from formal_report import csv_file


def main(archive,expected,target):
    assert sha(archive)==expected
    assert not target.exists()
    target.mkdir(parents=True)
    with tarfile.open(archive,'r:gz') as stream:
        for member in stream.getmembers():
            assert not Path(member.name).is_absolute() and '..' not in Path(member.name).parts
            assert member.isfile() or member.isdir(),member.name
        stream.extractall(target,filter='data')
    old=target/'outputs/wtc_autodl_20261221'
    scip=target/'scip_long_1221'
    local=ROOT/'outputs/wtc_autodl_split_20261221'
    old_plan=read(old/'manifest.json')
    partition=read(local/'three_way_partition.json')
    assert sha(old/'manifest.json')==partition['manifests']['old']
    assert sha(old/'three_way_partition.json')==sha(local/'three_way_partition.json')
    exception=old/'exception_052'
    assert sha(exception/'addendum.json')==sha(local/'exception_052_addendum.json')
    assert sha(exception/'manifest.json')==sha(old/'manifest.json')
    assert old_plan['mac_id']==sha(DEST/'manifest.json')
    check_files(read(DEST/'manifest.json'))
    assert read(old/'three_way_status.json')['stage']=='complete'
    assert read(exception/'status.json')['state']=='complete'
    transfer=read(old/'transfer.json')
    assert sha(old/'transfer.json')==old_plan['transfer']
    for name,digest in transfer['files'].items():
        p=target/name
        assert sha(p if p.is_file() else ROOT/name)==digest,name
    assert sha(scip/'plan.json')==sha(ROOT/'outputs/wtc_scip_long_20261221/plan.json')
    assert sha(scip/'parallel_plan.json')==sha(ROOT/'outputs/wtc_scip_long_20261221/parallel_plan.json')
    plan=read(scip/'plan.json')
    dispatch=read(scip/'parallel_plan.json')
    assert dispatch['original_plan_sha']==sha(scip/'plan.json')
    assert sha(scip/'parallel_remaining.py')==dispatch['controller_sha']
    assert all(sha(scip/name)==digest for name,digest in plan['files'].items())
    for name,digest in plan['source'].items():
        p=target/name
        assert sha(p if p.is_file() else ROOT/name)==digest,name
    assert read(scip/'parallel_status.json')['state']=='complete'
    assert read(scip/'parallel_status.json')['completed']=={'development':4,'formal':80}
    assert not read(scip/'parallel_status.json')['active']
    for f in ('formal.log','formal_parallel.log','parallel_controller.log','parallel_status.json'):
        assert (scip/f).is_file(),f
    baseline=[]
    for n,locations in [(100,[(old,set(range(200)))]),(200,[(old,set(partition['cases']['old'])),(exception,{52})])]:
        cases={r['i']:r for r in dataset(n)}
        profile=config(n)['profile']
        budget=old_plan['budgets_s'][str(n)]
        for root,ids in locations:
            expected_keys={(i,m,j) for i in ids for m in ('GA','SA','DRL') for j in range(1 if m=='DRL' else 5)}
            records={}
            for f in sorted((root/'raw'/str(n)).glob('*.json')):
                r=read(f);i,m,j=r['i'],r['method'],r['repeat']
                assert (i,m,j) in expected_keys and (i,m,j) not in records
                assert r['origin']=='autodl'
                if root==exception:assert r['exception_sha']==sha(exception/'addendum.json')
                validate(cases[i],r,m,j,budget,sha(root/'manifest.json'),False,profile)
                assert r['best'] is not None
                records[i,m,j]=r
                baseline.append(dict(n=n,i=i,method=m,repeat=j,device='AutoDL AMD',scenario=r['scenario'],
                    service_pct=100*r['best']['audit']['total']/n,elapsed_s=r['elapsed_s'],J=r['best']['score'],evaluations=r['completed']))
            assert set(records)==expected_keys
            for i in ids:
                for j in range(5):pair(records[i,'GA',j],records[i,'SA',j])
            print(n,root.name,len(records),'formal baseline runs verified',flush=True)
    assert len(baseline)==3355
    final=[]; development=[]
    for phase,count in [('formal',20),('development',1)]:
        for n in (25,50,100,200):
            rows=read(scip/f'data_{n}.json')[phase]
            assert len(rows)==count
            if phase=='formal':
                frozen=dataset(n)
                assert all(row['scenario']==frozen[row['i']]['scenario'] for row in rows)
            profile=config(n)['profile']
            for i in range(count):
                r=read(scip/phase/f'{n}_{i:03d}.json')
                row=rows[i]
                assert (r['n'],r['i'],r['phase'],r['scenario'])==(n,i,phase,row['scenario'])
                assert r['plan']==sha(scip/'plan.json') and r['cap_s']==7200 and r['solver_seconds_configured']==7200
                assert r['threads']==1 and r['seed']==plan['seed']
                assert r['status'] in ('optimal','timelimit','gaplimit','memlimit')
                assert r['init_seed']==seeds(n,i,0,'GA',phase=='development')[0]
                for q in r['trace']:
                    a=replay(row['sample'],q['actions'],n,profile)
                    assert a==q['audit'] and abs(a['objective']-q['obj'])<.02 and abs(a['objective']-q['tensor'])<.02
                q=r['trace'][-1]
                rec=dict(n=n,i=i,phase=phase,method='SCIP',device='AutoDL AMD',scenario=r['scenario'],status=r['status'],
                         service_pct=100*q['audit']['total']/n,served=q['audit']['total'],solver_s=r['solver_clock_s'],
                         wall_s=r['wall_s'],J=q['obj'],started=r['started'],ended=r['ended'])
                (final if phase=='formal' else development).append(rec)
    assert len(final)==80 and len(development)==4
    assert len(list((scip/'formal').glob('*.json')))==80 and len(list((scip/'development').glob('*.json')))==4
    csv_file(target.parent/'old_cloud_final_baseline.csv',baseline)
    csv_file(target.parent/'scip_final_formal.csv',final)
    csv_file(target.parent/'scip_final_development.csv',development)
    summary=[]
    for n in (25,50,100,200):
        rr=[r for r in final if r['n']==n]
        c=Counter(r['status'] for r in rr)
        summary.append(dict(n=n,cases=len(rr),service_pct=statistics.fmean(r['service_pct'] for r in rr),
                            mean_s=statistics.fmean(r['solver_s'] for r in rr),mean_J=statistics.fmean(r['J'] for r in rr),
                            timelimit=c['timelimit'],memlimit=c['memlimit'],optimal=c['optimal'],gaplimit=c['gaplimit']))
    csv_file(target.parent/'scip_final_summary.csv',summary)
    archive.with_suffix(archive.suffix+'.sha256').write_text(f'{expected}  {archive.name}\n')
    report=dict(archive=archive.name,sha256=expected,verified=True,baseline_records=len(baseline),
                scip_formal=len(final),scip_development=len(development),scip_status=dict(Counter(r['status'] for r in final)),
                original_plan_sha=sha(scip/'plan.json'),dispatch_sha=sha(scip/'parallel_plan.json'))
    write(target.parent/'old_cloud_final_verification.json',report)
    print(report,flush=True)


if __name__=='__main__':
    main(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]))
