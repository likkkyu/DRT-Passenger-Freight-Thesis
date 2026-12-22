"""Re-read paired submission logs from the older timed experiment. No new timed trials."""
from statistics import mean
from gap_check import table, OUT
from protocol import SUPP, TIMING, dataset, config, read, sha, replay, verify_inputs, write, json


def main():
    verify_inputs()
    td=SUPP/'timed/series1'
    hashes=read(td/'done.json')['hashes']
    assert sha(td/'raw.jsonl')==hashes['raw.jsonl']
    assert sha(td/'manifest.json')==hashes['manifest.json']
    stored=[json.loads(line) for line in (td/'raw.jsonl').read_text().splitlines()]
    result=[]
    totals=[]
    for n in (25,50):
        p=config(n)['profile']
        data=dataset(n)
        jobs={(row['arm'],row['i']):row for row in stored if row['n']==n}
        assert len(jobs)==150
        for i in range(30):
            sample=data[i]['sample']
            drl=jobs['DRL',i]
            stop=drl['entries'][-1][0]
            assert drl['status']=='completed'
            for m in ('DRL','GA','SA'):
                job=jobs[m,i]
                assert job['scenario']==data[i]['scenario'] and job['status']=='completed'
                entries=job['entries']
                assert [t for t,_ in entries]==sorted(t for t,_ in entries)
                history=[(t,replay(sample,seq,n,p)) for t,seq in entries]
                if m=='DRL':
                    assert history[-1][1]['plan_sha']==data[i]['reference']['plan_sha']
                full=next((t for t,a in history if a['total']==n),None)
                for protocol,deadline in (('T',job['deadline']//2),('2T',job['deadline']),
                                          ('common_drl_finish',stop)):
                    # No extrapolation beyond the end of a recorded search.
                    cutoff=min(deadline,job['deadline']) if m!='DRL' else deadline
                    valid=[(t,a) for t,a in history if t<=cutoff]
                    result.append(dict(n=n,i=i,method=m,protocol=protocol,deadline_ms=deadline/1e6,
                         observed_ms=cutoff/1e6,served=valid[-1][1]['total'] if valid else 0,
                         first_full_ms=full/1e6 if full else '',submitted=int(bool(valid)),
                         scenario=job['scenario']))
        for mode in ('T','2T','common_drl_finish'):
            for m in ('DRL','GA','SA'):
                a=[x for x in result if x['n']==n and x['method']==m and x['protocol']==mode]
                assert len(a)==30
                full_times=[x['first_full_ms'] for x in a if x['first_full_ms']!='']
                totals.append(dict(n=n,protocol=mode,method=m,served=sum(x['served'] for x in a),orders=30*n,
                            reaches_full=len(full_times),mean_first_full_ms=mean(full_times) if full_times else '',
                            max_first_full_ms=max(full_times) if full_times else '',
                            min_cutoff_ms=min(x['observed_ms'] for x in a),
                            limited_by_log=sum(x['observed_ms']<x['deadline_ms'] for x in a)))
                print(n,mode,m,totals[-1]['served'],totals[-1]['mean_first_full_ms'],totals[-1]['limited_by_log'])
    table('old_timed_replay.csv',result)
    table('old_timed_totals.csv',totals)
    write(OUT/'old_timed_source.json',dict(source=str(td.relative_to(SUPP)),sha=hashes['raw.jsonl']))


if __name__=='__main__':
    main()
