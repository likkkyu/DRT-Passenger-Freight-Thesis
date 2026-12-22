"""Offline evidence review. No solver, network import, training or queue control."""
import argparse
import csv
from datetime import datetime
import gzip
import hashlib
import json
import math
from pathlib import Path
import random
import sys
from collections import Counter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
E, O = ROOT/'experiments', ROOT/'outputs'
F = E/'wtc_four_20261221/frozen'
LOCAL = O/'wtc_shared_decoder_20261221/formal'
SPLIT = O/'wtc_autodl_split_20261221'
OLD = O/'wtc_autodl_20261221/progress_1639/cloud_1639'
ARCH = ROOT/'wtc2027_zh/核验_每档200例_20261221/audit800.csv'
STAGE = E/'thesis_stage1_20261221'
sys.path.insert(0, str(STAGE))
from model import Scenario, evaluate, legacy

SIZES = (25, 50, 100, 200)
CAP = {25:115, 50:190, 100:415, 200:1385}
REPS = {'DRL':1,'GA':5,'SA':5}
TIMING = ROOT/'wtc2027_zh/版本A_取送排序与客货履约_20261220/核验/timing'
sys.path.insert(0, str(TIMING))
from replay import replay, digest


def check(condition, *why):
    if not condition:
        raise ValueError(why)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def table(path, rows):
    with path.open('x', encoding='utf-8-sig', newline='') as f:
        if rows:
            w = csv.DictWriter(f,fieldnames=rows[0].keys())
            w.writeheader()
            w.writerows(rows)


class Inputs:
    def __init__(self, previous=None):
        self.used = {}
        self.lock = json.loads(previous.read_bytes()) if previous else None

    def record(self, p, h):
        k = str(p.relative_to(ROOT))
        if self.lock is not None:
            check(self.lock.get(k)==h,'inventory',k)
        check(self.used.setdefault(k,h)==h,'file changed',k)

    def read(self, p):
        data = p.read_bytes()
        self.record(p,hashlib.sha256(data).hexdigest())
        return json.loads(data)

    def verify(self, p, expected=None):
        h = sha(p)
        self.record(p,h)
        check(expected is None or h==expected,'wrong digest',p)
        return h

    def files(self, folder):
        if self.lock is None:
            return sorted(folder.glob('*.json'))
        return sorted(ROOT/k for k in self.lock if (ROOT/k).parent==folder and k.endswith('.json'))


def config_check(inp):
    m = inp.read(LOCAL/'manifest.json')
    for path, h in m['code'].items():
        inp.verify(ROOT/path,h)
    cal = LOCAL.parent/'calibration_paired'
    inp.verify(cal/'budgets.json',m['budget_sha'])
    caps = inp.read(cal/'budgets.json')
    inp.verify(cal/'manifest.json',caps['calibration'])
    for p,h in caps['records'].items():
        inp.verify(cal/p,h)
    check(m['budgets_s']==caps['budgets_s']=={str(k):v for k,v in CAP.items()},'budget')
    check([m[k] for k in ['temperature','cooling','population','mutation','elite','repeats']]==[50,.995,8,.2,1,5],'search')
    inp.verify(F/'index.json',m['inputs'])
    ix = inp.read(F/'index.json')
    for name,h in ix['inputs'].items():
        inp.verify(ROOT/name,h)
    entry = next(s for s in (STAGE/'SHA256SUMS').read_text().splitlines() if s.endswith('  model.py'))
    inp.verify(STAGE/'model.py',entry.split()[0])
    inp.verify(ARCH)
    with ARCH.open(encoding='utf-8-sig') as f:
        paper = {(int(r['n']),int(r['i'])):r for r in csv.DictReader(f)}
    check(len(paper)==800,'universe')
    profiles, frozen, hashes = {}, {}, set()
    for n in SIZES:
        cfg = inp.read(ROOT/ix['config'][str(n)])
        ck = cfg['model']
        check(ck['sha256']==ix['inputs'][ck['path']],n,'weights')
        profiles[n] = cfg['profile']
        check(profiles[n]['num_vehicles']==(n+5)//6,n,'capacity')
        path = F/f'n{n}.jsonl.gz'
        inp.verify(path)
        with gzip.open(path,'rt') as f:
            rows = list(map(json.loads,f))
        check([x['i'] for x in rows]==list(range(200))+[-1],n,'index')
        for row in rows:
            i = row['i']
            sid = digest(row['sample'])
            check(row['n']==n and row['scenario']==sid and sid not in hashes,n,i,'scenario')
            hashes.add(sid)
            if i>=0:
                check(paper[n,i]['scenario']==sid,n,i,'paper sample')
                check(('reference' in row)==(i<(30 if n<=50 else 100)),n,i,'reference')
                frozen[n,i]=row
    return profiles, frozen, paper


def physical(row, item, profile):
    n = row['n']
    seq, archived = item['actions'], item['audit']
    a = replay(row['sample'],seq,n,profile)
    check(a==archived,'native replay',n,row['i'])
    r = evaluate(row['sample'],seq,Scenario(n,(n+5)//6))
    expected = dict(total=r['pax']+r['cargo'],passenger=r['pax'],cargo=r['cargo'],
        ontime_cargo=r['cargo_ontime'],ontime_pax=r['pax'],unserved=r['rejected'],
        pn=r['pax']+r['pax_rejected'],cn=r['cargo']+r['cargo_rejected'],
        km=r['km'],energy=r['energy_kwh'],trips=r['trips'],
        cargo_late_min=r['cargo_late_min'],objective=legacy(r,profile))
    for key,v in expected.items():
        check(math.isclose(a[key],v,abs_tol=1e-7,rel_tol=1e-11),n,row['i'],key,a[key],v)
    check(abs(item.get('score',item.get('obj'))-a['objective'])<.02,'score')
    return a


def seed_check(rec, eligible):
    n, i, m, j = (rec[k] for k in ('n','i','method','repeat'))
    initial = 42612000+n*10000+i*40+j*4
    seed = initial + ('DRL','GA','SA').index(m)
    size = 3*n+(n+5)//6
    order = list(range(size))
    random.Random(initial).shuffle(order)
    check((initial,seed,digest(order))==(rec['init_seed'],rec['seed'],rec['init_sha']),'init',n,i,m,j)
    stats = rec['stats']
    if m=='GA':
        children=max(0,len(eligible)-8)
        check(stats['offspring']==children and stats['generations']==children//7,'GA accounting')
        return {}
    rng=random.Random(seed)
    temperature=50.
    accepted=changed=0
    counts=Counter()
    for j,b in enumerate(eligible):
        if j==0:
            current=b
            continue
        rng.sample(range(size),2)
        diff=b[1]-current[1]
        k=('fewer' if b[2]<current[2] else 'more' if b[2]>current[2] else
           'costlier' if diff>0 else 'cheaper' if diff<0 else 'equal')
        counts[k]+=1
        if diff<0 or rng.random()<math.exp(-diff/max(temperature,1e-6)):
            counts['accept_'+k]+=1
            accepted+=1
            changed+=int(diff!=0)
            current=b
        temperature*=.995
    check((accepted,changed,max(0,len(eligible)-1))==
          (stats['accepted'],stats['changed'],stats['proposals']),'SA accounting')
    return {q:counts[q] for k in ('fewer','more','costlier','cheaper','equal') for q in (k,'accept_'+k)}

def run_check(rec, row, profile, paper, run_id):
    n,i,m,j = (rec[k] for k in ('n','i','method','repeat'))
    cap=CAP[n]
    check(m in REPS and 0<=j<REPS[m] and rec['scenario']==row['scenario'] and
          not rec['development'] and rec['run_id']==run_id and rec['cap_s']==cap,'record',n,i,m,j)
    trace=rec['trace']
    check(all(0<t<=rec['elapsed_s']*1e9+1 and math.isfinite(v) and 0<=s<=n for t,v,s,h in trace)
          and all(x[0]<y[0] for x,y in zip(trace,trace[1:])), 'time or score')
    eligible=[x for x in trace if x[0]<=cap*1e9]
    check(len(eligible)==rec['completed'] and len(trace)-len(eligible)==rec['late']<=1
          and len({x[3] for x in eligible})==rec['unique'] and 0<=rec['max_score_gap']<.02,'eligible')
    best=rec['best']
    check((not eligible)==rec['no_submit']==(best is None),'delivery')
    sa={}
    if m=='DRL':
        check(len(trace)==1 and rec['seed'] is None and rec['init_seed'] is None,'greedy')
    else:
        sa=seed_check(rec,eligible)
    result=dict(n=n,i=i,method=m,repeat=j,scenario=row['scenario'],cap_s=cap,
                elapsed_s=rec['elapsed_s'],cpu_s=rec['cpu_s'],no_submit=int(best is None),
                eligible=len(eligible),unique=rec['unique'],late=rec['late'],
                half_total='',submit_s='',reference='',plan_sha='',total='',pax='',cargo='',
                ontime_cargo='',trips='',km='',energy='',cargo_late_min='',J='')
    if best:
        a=physical(row,best,profile)
        check(min(eligible,key=lambda x:x[1])==[best['submit_ns'],best['score'],a['total'],a['plan_sha'][:20]],'winner')
        half=min((x for x in eligible if x[0]<=cap*5e8),key=lambda x:x[1],default=None)
        result.update(half_total=half[2] if half else '',submit_s=best['submit_ns']/1e9,
                      pax=a['passenger'],J=a['objective'],
                      **{k:a[k] for k in ('plan_sha','total','cargo','ontime_cargo','trips','km','energy','cargo_late_min')})
        if m=='DRL':
            match=(paper['plan_sha']==a['plan_sha'] and int(paper['calls'])==best['calls']
                   and int(paper['total'])==a['total'] and abs(float(paper['objective'])-a['objective'])<.02)
            if 'reference' in row:
                check(rec['reference_match'] is True and row['reference']==dict(plan_sha=a['plan_sha'],
                      calls=best['calls'],total=a['total']),'frozen reference')
            result['reference']=('embedded' if 'reference' in row else 'archive') if match else 'MISMATCH'
    return result,sa


def scip_check(inp, scip, inputs, profiles, first):
    plan=inp.read(scip/'plan.json')
    h=sha(scip/'plan.json')
    for k,v in plan['source'].items():
        inp.verify(ROOT/k,v)
    for name in ('solve.py','supervise_long.py','strengthened.py'):
        base='wtc_scip_strengthened_20261221' if name=='strengthened.py' else 'wtc_scip_long_20261221'
        inp.verify(E/base/name,plan['files'][name])
    seen=set()
    records=[]
    for file in inp.files(scip/'formal'):
        r=inp.read(file)
        n,i=r['n'],r['i']
        check(n in SIZES and 0<=i<20 and (n,i) not in seen and file.name==f'{n}_{i:03d}.json','SCIP id')
        seen.add((n,i))
        x=inputs[n,i]
        check(r['scenario']==x['scenario'] and r['plan']==h and r['phase']=='formal' and
              r['cap_s']==7200==r['solver_seconds_configured'] and r['seed']==1234 and r['threads']==1,'SCIP plan')
        trace=r['trace']
        check(len(trace)>=2 and trace[0]['s']==trace[1]['s']==0 and
              all(0<=z['s']<=7200 and abs(z['tensor']-z['obj'])<.04 for z in trace),'SCIP trace')
        for z in trace:
            a=physical(x,z,profiles[n])
            check(abs(a['objective']-z['tensor'])<.02,'SCIP tensor')
        init=trace[1]
        matches=0
        for m in ('GA','SA'):
            t=first.get((n,i,m,0))
            if t is not None:
                check(t[:2]==(r['init_seed'],r['init_sha']) and
                      t[2][2:]==[init['audit']['total'],init['audit']['plan_sha'][:20]]
                      and abs(t[2][1]-init['obj'])<.02,'SCIP warm')
                matches+=1
        for k,v in r['marks'].items():
            check(0<=v['index']<len(trace) and trace[v['index']]['s']<=v['s']<=int(k),'SCIP mark')
        last=max(r['marks'].values(),key=lambda v:v['s'],default={})
        if r['optimal']:
            check(r['status']=='optimal' and r['solver_clock_s']<=7200 and last.get('gap')==0,'SCIP proof')
        records.append(dict(n=n,i=i,scenario=r['scenario'],status=r['status'],optimal=int(r['optimal']),
                            solver_s=r['solver_clock_s'],wall_s=r['wall_s'],pre_s=r['pre_s'],
                            init_checks=matches,initial=init['audit']['total'],total=a['total'],
                            pax=a['passenger'],cargo=a['cargo'],ontime_cargo=a['ontime_cargo'],trips=a['trips'],
                            J=a['objective'],initial_J=init['obj'],recorded_plans=len(trace),
                            mark_s=last.get('s'),mark_dual=last.get('dual'),mark_gap=last.get('gap'),
                            mark_nodes=last.get('nodes'),mark_index=last.get('index')))
    return records


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('name')
    parser.add_argument('--snapshot',default='progress_1222_1447')
    parser.add_argument('--inventory',type=Path)
    options=parser.parse_args()
    check(__debug__ and Path(options.name).name==options.name,'use an unused directory name and assertions')
    out=HERE/options.name
    check(not out.exists(),'will not overwrite',out)
    inp=Inputs(options.inventory)
    profiles, samples, paper=config_check(inp)
    snapshot=SPLIT/options.snapshot
    old=SPLIT/'progress_1222_1055/outputs/wtc_autodl_20261221'
    exception=snapshot/'outputs/wtc_autodl_20261221/exception_052'
    new=SPLIT/'new_cloud_archive/verified_final/outputs/wtc_autodl2_20261221'
    archive=new.parents[2]/'wtc_new_final_20261222.tgz'
    inp.verify(archive,inp.read(archive.parent/'new_cloud_final_verification.json')['sha256'])
    plans=inp.read(SPLIT/'three_way_partition.json')
    extra=inp.read(SPLIT/'exception_052_addendum.json')
    check(extra['original_partition_sha']==sha(SPLIT/'three_way_partition.json') and
          extra['case']==52 and extra['new_device']=='old' and 52 in plans['cases']['new'],'exception')
    owners={i:k for k,v in plans['cases'].items() for i in v}
    check(set(owners)==set(range(200)) and sum(map(len,plans['cases'].values()))==200,'partition')
    owners[52]='old'
    roots=[(25,'mac',LOCAL),(50,'new',new),(100,'old',OLD),
           (200,'old',old),(200,'new',new),(200,'mac',SPLIT/'mac200')]
    if (exception/'manifest.json').exists():
        roots.append((200,'old',exception))
    results,acceptance,first=[],[],{}
    ids=set()
    for n,device,base in roots:
        manifest=inp.read(base/'manifest.json')
        run_id=sha(base/'manifest.json')
        check(manifest.get('mac_id',run_id)==sha(LOCAL/'manifest.json')
              and manifest['budgets_s'][str(n)]==CAP[n],'link',base)
        if device!='mac':
            inp.verify(O/'wtc_autodl_20261221/transfer.json',manifest['transfer'])
        if n==200 and base.name!='exception_052':
            inp.verify(base/'three_way_partition.json',extra['original_partition_sha'])
        for path in inp.files(base/f'raw/{n}'):
            r=inp.read(path)
            i,m,j=r['i'],r['method'],r['repeat']
            key=n,i,m,j
            check(r['n']==n and path.name==f'{i:03d}_{m}_{j}.json' and key not in ids,'id',path)
            if n==200:
                check(r.get('exception_sha')==sha(SPLIT/'exception_052_addendum.json') if i==52 else (r.get('partition_sha')==extra['original_partition_sha'] or (device=='old' and 'partition_sha' not in r and r['started']<plans['created'])),'allocation',i)
                check(owners[i]==device and (i==52)==(base.name=='exception_052'),'wrong partition',path)
            ids.add(key)
            try:
                audit,sa=run_check(r,samples[n,i],profiles[n],paper[n,i],run_id)
            except Exception as err:
                raise RuntimeError(str(path)) from err
            results.append(dict(device=device,**audit))
            if m!='DRL' and r['trace']:
                first[key]=(r['init_seed'],r['init_sha'],r['trace'][0],r['seed'])
            if sa:
                acceptance.append(dict(n=n,i=i,device=device,repeat=j,**sa))
        print(n,device,'verified',len(results),flush=True)
    pairs=0
    for (n,i,m,j),t in first.items():
        other=first.get((n,i,'SA',j))
        if m=='GA' and other:
            check(t[:2]==other[:2] and t[2][1:]==other[2][1:] and t[3]!=other[3],'start',n,i,j)
            pairs+=1
    scip=scip_check(inp,snapshot/'scip_long_1221',samples,profiles,first)
    all_keys={(n,i,m,j) for n in SIZES for i in range(200) for m in REPS for j in range(REPS[m])}
    missing=[dict(n=n,i=i,method=m,repeat=j) for n,i,m,j in sorted(all_keys-ids)]
    scip_keys={(x['n'],x['i']) for x in scip}
    missing.extend(dict(n=n,i=i,method='SCIP',repeat=0) for n in SIZES for i in range(20) if (n,i) not in scip_keys)
    seen=Counter((r['n'],r['i']) for r in results)
    summary=dict(snapshot=options.snapshot,records=len(ids),pairs=pairs,
        complete_cases={n:sum(seen[n,i]==11 for i in range(200)) for n in SIZES},
        drl_comparison=dict(Counter(r['reference'] for r in results if r['method']=='DRL')),
        no_submit=sum(r['no_submit'] for r in results),late_candidates=sum(r['late'] for r in results),
        scip_cases=len(scip),scip_plans=sum(r['recorded_plans'] for r in scip),
        scip_status=dict(Counter(r['status'] for r in scip)),missing=len(missing))
    if inp.lock is not None:
        check(inp.lock==inp.used,'changed inventory')
    out.mkdir(exist_ok=False)
    for filename,data in [('runs',results),('sa',acceptance),('scip',scip),('missing',missing)]:
        table(out/(filename+'.csv'),data)
    for filename,data in [('inputs',inp.used),('summary',summary)]:
        (out/(filename+'.json')).write_text(json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
    print(summary)


if __name__=='__main__':
    main()

