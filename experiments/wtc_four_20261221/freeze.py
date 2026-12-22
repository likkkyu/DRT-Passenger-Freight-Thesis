"""Freeze matched data and audit the two separate historical archives, once."""
from protocol import *
import csv
import gzip
import statistics
import decoder as drl

def freeze():
    if DATA.exists():
        raise FileExistsError('Do not overwrite the frozen experiment.')
    DATA.mkdir()
    source = read(TIMING/'manifest.json')
    legacy = SUPP/'timed/series1'
    old = read(legacy/'manifest.json')
    refs = {}
    for folder,hashes in [(TIMING,source['sources']),(legacy,read(legacy/'done.json')['hashes'])]:
        for name,h in hashes.items():
            assert sha(folder/name)==h
    def add(path,h=None):
        s = sha(path)
        assert not h or h==s, path
        refs[str(path.relative_to(ROOT))] = s
    for name in ['decoder.py','replay.py']:
        add(TIMING/name)
    for name in ['compare.py','insert.cpp']:
        p = SUPP/'ga_sa'/name
        add(p,old['inputs'][str(p.relative_to(ROOT))])
    add(SOLVER/'scip_selective.py')
    records = [json.loads(l) for l in (legacy/'raw.jsonl').read_text().splitlines()]
    ga = {(r['n'],r['i'],r['arm']):r for r in records if r['arm'] in ('GA','SA')}
    assert len(ga)==240 and len(records)==600
    summaries = []
    configs = {}
    seen = set()
    history = {'archive':{},'ga_sa':read(legacy/'done.json')['hashes']}
    for n in SIZES:
        info = source['config'][str(n)]
        path = drl.ref/f'n{n}.json'
        add(path,info['ref_sha'])
        configs[n] = str(path.relative_to(ROOT))
        cfg = read(path)
        assert cfg['model']==info['cfg']
        for name,h in cfg['inputs'].items():
            add(ROOT/name,h)
        drl.setup(n)
        raw = TIMING/f'times{n}.jsonl'
        history['archive'][n] = sha(raw)
        assert sha(raw)==info['done']
        rows = [json.loads(line) for line in raw.read_text().splitlines()]
        assert [[r['i'],r['arm']] for r in rows]==info['order']
        ref = {r['i']:r for r in rows if r['arm']=='DRL'}
        assert len(ref)==ORIGINAL[n]==len(info['scenes'])
        totals = {'DRL':[], 'GA':[], 'SA':[]}
        out = DATA/f'n{n}.jsonl.gz'
        with out.open('xb') as stream, gzip.GzipFile(filename='', mode='wb',fileobj=stream,mtime=0,compresslevel=5) as f:
            for offset,count,seed in [(0,30,20261220+n),(30,70,20270220+n),(100,100,20281221+n),(-1,1,20270420+n)]:
                ds = drl.MCVRPPDTWDataset(num_samples=count,graph_size=n,seed=seed)
                for j in range(count):
                    i = offset+j
                    s = drl.ac.lists(ds[j])
                    h = digest(s)
                    assert h not in seen
                    seen.add(h)
                    assert all(10<=lo<=15.95 and hi>=10 for lo,hi in s['time_windows'])
                    row = dict(n=n,i=i,scenario=h,data_seed=seed,within_batch=j,sample=s)
                    if 0<=i<ORIGINAL[n]:
                        a = ref[i]
                        assert h==info['scenes'][i]==a['scenario'] and a['status']=='ok'
                        audit = replay(s,a['actions'],n,cfg['profile'])
                        assert audit==a['audit']
                        row['reference'] = dict(plan_sha=audit['plan_sha'],total=audit['total'],calls=a['calls'])
                        totals['DRL'].append(audit)
                    if 0<=i<30:
                        for arm in ['GA','SA']:
                            a = ga[n,i,arm]
                            assert a['scenario']==h and a['status']=='completed'
                            assert a['deadline']==int(BUDGET[n]*1e9)
                            stamp,act = a['entries'][-1]
                            assert stamp<=a['deadline']
                            audit = replay(s,act,n,cfg['profile'])
                            assert abs(audit['objective']-a['stats']['objective'][-1])<1e-5
                            totals[arm].append(audit)
                    f.write((encode(row)+'\n').encode())
        add(out)
        for arm,items in totals.items():
            for count in sorted({30,len(items)}):
                sub = items[:count]
                served = [r['total'] for r in sub]
                sums = {k:sum(r[k] for r in sub) for k in ('total','pn','passenger','cn','cargo','ontime','trips','km')}
                sd = statistics.stdev(served)*100/n
                summaries.append(dict(n=n,method=arm,cases=count,orders=n*count,**sums,
                    service_pct=100*sum(served)/(count*n),scenario_sd_pp=sd,approx_half_width_100_pp=1.96*sd/10,
                    budget_s='full' if arm=='DRL' else BUDGET[n]))
        print(n,summaries[-3:],flush=True)
    with (DATA/'prior_audit.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=summaries[0])
        w.writeheader()
        w.writerows(summaries)
    add(DATA/'prior_audit.csv')
    # The historical plan contains machine paths and is not read at inference.
    key='experiments/scip_multiscale_20261114/formal_v1_20261114/plan.json'
    history['registry_sha256']=refs.pop(key)
    write(DATA/'index.json',dict(inputs=refs,config=configs,history=history,
          generation_torch=drl.torch.__version__,scenarios=len(seen)-4,warmups=4))
    print('Input manifest:',verify_inputs())

if __name__=='__main__':
    freeze()
