"""Check archive overlap, Mac assignment closure, and effects of extending the snapshot."""
import tarfile
from verify import *
before=HERE.parent/'thesis_static_evidence_20261222'/'initial'
after=HERE/'closed'

def rows(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))

def archive():
    path=SPLIT/'new_cloud_archive/wtc_new_partial_20261222_1106.tgz'
    check(sha(path)=='793689c4948d4941c78330611ea48ac6126afb11775dcb6f912d44d9e1115840','archive')
    root=SPLIT/'progress_1222_1055'
    prefix='outputs/wtc_autodl2_20261221/'
    items=set()
    with tarfile.open(path) as tf:
        for f in tf:
            if not (f.isfile() and f.name.startswith(prefix) and f.name.endswith('.json')): continue
            t=f.name[len(prefix):]
            if not (t.startswith('raw/') or t in ('manifest.json','three_way_partition.json')): continue
            check('..' not in Path(t).parts and t not in items,'name')
            check(tf.extractfile(f).read()==(root/f.name).read_bytes(),'mismatch',t)
            items.add(t)
    check(len(items)==2815 and items.issuperset({'manifest.json','three_way_partition.json'}),'count')
    check({str(p.relative_to(root/prefix)) for p in (root/prefix/'raw').glob('*/*.json')}=={p for p in items if p.startswith('raw/')},'missing')
    print('Intel overlap:',len(items)-2)

def main():
    archive()
    a,b=[json.loads((p/'inputs.json').read_bytes()) for p in (before,after)]
    check(a.items()<=b.items(),'changed input')
    extra=set(b)-set(a)
    check(len(extra)==12 and all(k.startswith(str(SPLIT.relative_to(ROOT))+'/mac200/raw/200/') for k in extra),'delta')
    prev,now=[rows(p/'runs.csv') for p in (before,after)]
    key=lambda r:(int(r['n']),int(r['i']),r['method'],int(r['repeat']))
    cur={key(r):r for r in now}
    check(len(cur)==len(now)==len(prev)+12 and all(cur[key(r)]==r for r in prev),'changed output')
    assigned=json.loads((SPLIT/'three_way_partition.json').read_bytes())['cases']['mac']
    mac=[r for r in now if r['n']=='200' and r['device']=='mac']
    check({key(r) for r in mac}=={(200,i,m,k) for i in assigned for m,t in REPS.items() for k in range(t)},'coverage')
    counts=Counter(int(r['i']) for r in prev if r['device']=='mac' and r['n']=='200')
    new={i for i in assigned if counts[i]<11}
    check(new=={44,120,130,158},'new')
    print('added',sorted(extra),'completed',sorted(new))
    print('late submissions excluded',sum(int(r['late']) for r in mac))
    check(all(float(r['submit_s'])<=1385 and r['no_submit']=='0' and r['reference']!='MISMATCH' for r in mac),'submission')
    table(after/'mac_runs.csv',mac)
    metrics=['total','pax','cargo','ontime_cargo','trips','km','cargo_late_min']
    ds=[rows(p/'cases.csv') for p in (before,after)]
    check(all(r in ds[1] for r in ds[0]),'old means')
    for d in ds:
        for row in d:
            check(abs(float(row['pax'])+float(row['cargo'])-float(row['total']))<1e-7,'parts')
    pairs={(int(r['i']),r['method']):r for r in ds[1] if r['n']=='200'}
    out=[]
    for cohort in ('before','increment','after','mac'):
        idx=sorted(i for i,m in pairs if m=='DRL' and {'before':i not in new,'increment':i in new,'after':True,'mac':i in assigned}[cohort])
        for m in ['GA','SA']:
            rec=dict(cohort=cohort,n=200,cases=len(idx),baseline=m)
            for f in metrics:
                rec[f]=sum(float(pairs[i,'DRL'][f])-float(pairs[i,m][f]) for i in idx)/len(idx)
            out.append(rec)
    table(after/'change.csv',out)
if __name__=='__main__':main()
