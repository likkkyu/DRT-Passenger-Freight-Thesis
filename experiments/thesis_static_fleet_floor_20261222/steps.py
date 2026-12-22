"""Recheck all cells whose original step count was not reached at low priority; don't credit offline results as 1s."""
from mirror import *
def run(out,root):
    mirror(root,out)
    for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
    sys.path.insert(0,str(root/T))
    from threshold_study import torch,ThresholdEngine,rebuild,search_threshold,describe
    torch.set_num_threads(1)
    dat=torch.load(root/S/'cases.pt',weights_only=True,map_location='cpu')['data']
    plan=read(root/S/'protocol.json')
    replay={(r['instance'],r['cap'],r['minimum']):r for r in map(json.loads,(D/'restore_b/rows.jsonl').read_text().splitlines())}
    summary=[];cache={}
    t=time.monotonic()
    with (out/'cases.jsonl').open('x') as dest:
        for r in map(json.loads,(root/S/'rows.jsonl').read_text().splitlines()):
            i,f,m=r['instance'],r['cap'],r['minimum']
            q=replay[i,f,m];redo=q['steps']!=r['steps']
            if redo:
                if i not in cache:
                    starter=ThresholdEngine(dat[i],plan['config'],plan['profile'],1,vehicles=9)
                    cache[i]=rebuild(starter,[],0,float('inf'))
                engine=ThresholdEngine(dat[i],plan['config'],plan['profile'],m,vehicles=9)
                sol,timing=search_threshold(engine,cache[i],f,5,90.,9160+i,8)
                check(timing['steps']==8 or sum(len(a)//2 for a in sol[0])==50,'incomplete')
                v=describe(dat[i],engine,sol,f,5)
                v=json.loads(json.dumps(v))
                print(json.dumps(dict(i=i,f=f,m=m,plan=v,**timing)),file=dest,flush=True)
            else:v=q['plan'];timing=q
            summary.append(dict(i=i,f=f,m=m,redo=int(redo),same=int(v==r['plan']),old=r['plan']['completed'],limited=q['plan']['completed'],offline=v['completed'],old_steps=r['steps'],limited_steps=q['steps'],steps=timing['steps'],seconds=timing['search_seconds']))
            if len(summary)%32==0:print(len(summary),int(time.monotonic()-t),flush=True)
    table(out/'result.csv',summary)
    result=dict(same=sum(z['same'] for z in summary),redo=sum(z['redo'] for z in summary),rows=len(summary),seconds=time.monotonic()-t)
    print(result);save(out/'report.json',result)
if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='offline-fleet-') as dn:run(fresh(sys.argv[1]),Path(dn))
