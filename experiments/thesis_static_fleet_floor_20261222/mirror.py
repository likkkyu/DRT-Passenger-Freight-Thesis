"""Materialize scoped original dependencies in a temporary tree and invoke archived checks unchanged."""
from pathlib import Path
import hashlib,json,shutil,tempfile,os,sys,subprocess,time,csv
D=Path(__file__).resolve().parent
ROOT=D.parents[1]
T=Path('thesis_research_20261107')
S=T/'threshold_confirmation_v1'
E=Path('experiments')
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(x,*msg):
    if not x:raise ValueError(msg)
def save(p,obj):
    with p.open('x') as f:json.dump(obj,f,indent=1,ensure_ascii=False)
def table(p,rows):
    with p.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
def fresh(v):
    p=D/v;check(p.parent==D);p.mkdir();return p
def mirror(root,out):
    plan=read(ROOT/S/'protocol.json')
    summary=read(ROOT/S/'summary.json')
    mapping={}
    for dn in [E/'mip_scip_20261106',E/'min_dispatch_hard_20261106',E/'evaluation_alignment_20261103/snapshot']:
        for q in (ROOT/dn).rglob('*.py'):mapping[q.relative_to(ROOT)]=q
    dependencies=[T/'threshold_pilot_v2/summary.json',T/'run_fleet_screen.py',T/'verify_threshold.py',E/'evaluation_alignment_20261103/snapshot/outputs/normalization_profiles/normalization_n50.json']
    for k in dependencies:mapping[k]=ROOT/k
    fixed=[]
    for key,h in plan['source_sha256'].items():
        k=Path(key);p=ROOT/k
        if sha(p)!=h:
            folder=T/'dynamic_factorial_preflight_d2_earliest_v1/source_snapshot' if k.name=='threshold_model.py' else E/'audit_v2_20261126/source_snapshot_20261126'
            p=ROOT/folder/k
        check(sha(p)==h,k)
        mapping[k]=p
        fixed.append(dict(module=key,current_sha=sha(ROOT/k),original=h,file=str(p.relative_to(ROOT)),substituted=int(p!=ROOT/k)))
    table(out/'sources.csv',fixed)
    for k in [Path(f) for f in summary['checked_no_overlap_with']]+[S/f for f in ('protocol.json','summary.json','rows.jsonl','cases.pt','cases.json')]:
        mapping[k]=ROOT/k
    for k,p in mapping.items():
        target=root/k;target.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(p,target)
    save(out/'mirror.json',{str(k):sha(p) for k,p in mapping.items()})
def main(out,rerun):
    for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
    with tempfile.TemporaryDirectory(prefix='static-n50-') as temp:
        root=Path(temp);mirror(root,out)
        def run(args,tag):
            t=time.monotonic()
            r=subprocess.run([sys.executable,'-B']+list(map(str,args)),cwd=root,capture_output=True,text=True)
            (out/(tag+'.log')).write_text(r.stdout+r.stderr)
            print(tag,r.returncode,round(time.monotonic()-t,3),r.stdout[-320:],r.stderr[-530:],flush=True)
            check(r.returncode==0,tag)
        run([T/'verify_threshold.py',S],'original')
        if rerun:
            path=T/'reproduction'
            run([T/'threshold_study.py','--output',path],'replay')
            run([T/'verify_threshold.py',path],'check')
            for f in ['rows.jsonl','summary.json','cases.json','protocol.json']:
                shutil.copyfile(root/path/f,out/f)
            import torch
            a,b=[torch.load(root/p/'cases.pt',weights_only=True,map_location='cpu')['data'] for p in (S,path)]
            for l,r in zip(a,b,strict=True):
                check(l.keys()==r.keys())
                for k in l:check(torch.equal(l[k],r[k]) if torch.is_tensor(l[k]) else l[k]==r[k],k)
            rows=lambda f:{(r['instance'],r['cap'],r['minimum']):r for r in map(json.loads,f.read_text().splitlines())}
            x,y=rows(ROOT/S/'rows.jsonl'),rows(out/'rows.jsonl')
            check(x.keys()==y.keys())
            data=[]
            for k in sorted(x):
                u,v=x[k],y[k]
                data.append(dict(instance=k[0],cap=k[1],m=k[2],pool_equal=int(u['pool_only']==v['pool_only']),plan_equal=int(u['plan']==v['plan']),
                    steps_old=u['steps'],steps_new=v['steps'],before=u['plan']['completed'],after=v['plan']['completed'],old_search=u['search_seconds'],new_search=v['search_seconds']))
            table(out/'compare.csv',data)
            final=dict(same_inputs=len(a),same_pool=sum(r['pool_equal'] for r in data),same_plan=sum(r['plan_equal'] for r in data),
                same_steps=sum(r['steps_old']==r['steps_new'] for r in data),same_coverage=sum(r['before']==r['after'] for r in data))
            save(out/'report.json',final);print(final)
if __name__=='__main__':main(fresh(sys.argv[1]),len(sys.argv)>2)
