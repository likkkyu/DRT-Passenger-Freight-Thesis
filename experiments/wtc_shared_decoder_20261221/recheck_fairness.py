"""Re-audit the recorded comparison, including an actual equal-elapsed-time slice."""
import csv
import math
import sys
from collections import defaultdict
from pathlib import Path
from statistics import fmean
HERE=Path(__file__).resolve().parent
from experiment import ROOT,DEST,read,sha,config,dataset,verify_inputs
from budget import validate,pair
from formal_worker import check_files
from formal_report import csv_file,cutoff

def mean(values):
    values=list(values)
    return fmean(values) if values else None

def main(cloud,summary,out):
    out.mkdir(exist_ok=False,parents=True)
    local=read(DEST/'manifest.json')
    remote=read(cloud/'manifest.json')
    check_files(local)
    assert verify_inputs()==local['inputs']
    assert remote['mac_id']==sha(DEST/'manifest.json') and remote['budgets_s']==local['budgets_s']
    assert remote['transfer']==sha(ROOT/'outputs/wtc_autodl_20261221/transfer.json')
    table=list(csv.DictReader((summary/'details.csv').open(encoding='utf-8-sig')))
    paper={(int(r['n']),int(r['i'])):r for r in csv.DictReader(
        (ROOT/'wtc2027_zh/核验_每档200例_20261221/audit800.csv').open(encoding='utf-8-sig'))}
    rows={n:dataset(n)[:200] for n in local['sizes']}
    records=defaultdict(dict)
    paper_matched=0
    for r in table:
        n,i,m,j=int(r['n']),int(r['i']),r['method'],int(r['repeat'])
        base=DEST if r['source']=='Mac' else cloud
        record=read(base/'raw'/str(n)/f'{i:03d}_{m}_{j}.json')
        validate(rows[n][i],record,m,j,local['budgets_s'][str(n)],sha(base/'manifest.json'),False,config(n)['profile'])
        assert (m,j) not in records[n,i]
        records[n,i][m,j]=record
        if m=='DRL':
            expected=paper[n,i]
            actual=record['best']['audit']
            assert expected['scenario']==record['scenario']
            assert expected['plan_sha']==actual['plan_sha'] and int(expected['total'])==actual['total']
            assert int(expected['calls'])==record['best']['calls']
            assert abs(float(expected['objective'])-actual['objective'])<.02
            paper_matched+=1
    paired=0
    summary_rows=[];case_details=[];budget_rows=[]
    for n in local['sizes']:
        g={i:r for (size,i),r in records.items() if size==n}
        for recs in g.values():
            for j in range(5):
                if ('GA',j) in recs and ('SA',j) in recs:
                    pair(recs['GA',j],recs['SA',j]);paired+=1
        agreed=[i for i,recs in g.items() if len(recs)==11]
        for i in agreed:
            recs=g[i];drl=recs['DRL',0]
            equal_cap=drl['elapsed_s']
            for m in ('GA','SA','DRL'):
                runs=[recs[m,j] for j in range(1 if m=='DRL' else 5)]
                full=[cutoff(r['trace'],r['cap_s']) for r in runs]
                equal=[cutoff(r['trace'],equal_cap) for r in runs]
                first=[r['trace'][0] for r in runs]
                case_details.append(dict(n=n,i=i,method=m,scenario=rows[n][i]['scenario'],
                    equal_cap_s=equal_cap,full_cap_s=local['budgets_s'][str(n)],repeats=len(runs),
                    actual_s=mean(r['elapsed_s'] for r in runs),
                    first_rate=100*mean(x[2] for x in first)/n,
                    full_rate=100*mean(x[2] for x in full)/n,
                    equal_rate=100*mean(x[2] for x in equal)/n,
                    equal_no_submit=sum(x[3] is None for x in equal),
                    equal_evaluations=mean(x[0] for x in equal),
                    generations=mean(r['stats']['generations'] for r in runs) if m=='GA' else None,
                    moves=mean(r['stats']['proposals'] for r in runs) if m=='SA' else None,
                    accepted=mean(r['stats']['accepted'] for r in runs) if m=='SA' else None,
                    eligible=mean(r['completed'] for r in runs),
                    unique=mean(r['unique'] for r in runs),
                    full_no_submit=sum(x[3] is None for x in full),
                    objective=mean(x[3] for x in full if x[3] is not None)))
                for f in (.25,.5,1.):
                    picks=[cutoff(r['trace'],r['cap_s']*f) for r in runs]
                    budget_rows.append(dict(n=n,i=i,method=m,fraction=f,
                        time_s=local['budgets_s'][str(n)]*f,
                        service_pct=100*mean(pick[2] for pick in picks)/n,
                        no_submit=sum(pick[3] is None for pick in picks),
                        objective=mean(pick[3] for pick in picks if pick[3] is not None)))
        for m in ('GA','SA','DRL'):
            a=[x for x in case_details if x['n']==n and x['method']==m]
            summary_rows.append(dict(n=n,method=m,matched_cases=len(a),repeats=1 if m=='DRL' else 5,
                cap_s=local['budgets_s'][str(n)],actual_s=mean(x['actual_s'] for x in a),
                first_service_pct=mean(x['first_rate'] for x in a),
                full_service_pct=mean(x['full_rate'] for x in a),
                drl_elapsed_service_pct=mean(x['equal_rate'] for x in a),
                equal_no_submit=sum(x['equal_no_submit'] for x in a),
                equal_evaluations=mean(x['equal_evaluations'] for x in a),
                full_no_submit=sum(x['full_no_submit'] for x in a),
                generations=mean(x['generations'] for x in a if x['generations'] is not None),
                moves=mean(x['moves'] for x in a if x['moves'] is not None),
                accepted=mean(x['accepted'] for x in a if x['accepted'] is not None),
                eligible=mean(x['eligible'] for x in a),unique=mean(x['unique'] for x in a),
                objective=mean(x['objective'] for x in a)))
    csv_file(out/'summary.csv',summary_rows)
    csv_file(out/'paired_scenarios.csv',case_details)
    csv_file(out/'budget_slices.csv',budget_rows)
    print('verified',len(table),'GA-SA pairs',paired,'DRL same as manuscript',paper_matched)
    print('maximum score replay difference',max(float(r['max_score_gap']) for batch in records.values() for r in batch.values()))
    for line in summary_rows:
        if line['matched_cases']:print(line)
if __name__=='__main__':
    main(*(Path(p).resolve() for p in sys.argv[1:4]))
