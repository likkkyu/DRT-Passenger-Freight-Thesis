"""Sensitivity of the coefficient on log probability under the archived loss."""
from probe import *
import ast,itertools
def main(out):
    import torch
    torch.set_num_threads(1)
    src=subprocess.check_output(['git','show',GIT+':run_training_optimized.py'],cwd=ROOT)
    fn,=[v for v in ast.walk(ast.parse(src)) if isinstance(v,ast.FunctionDef) and v.name=='_pomo_loss']
    fn.decorator_list=[]
    ns={}
    exec(compile(ast.Module(body=[fn],type_ignores=[]),'historical_loss','exec'),ns)
    loss=ns['_pomo_loss']
    args=json.loads((P.parent/'static_lineage_audit_20261221/args.json').read_bytes())
    check(all((v['pomo_size'],v['baseline_mode'],v['batch_size'])==(1,'auto',3) for v in args.values()),'batch')
    test=torch.tensor([[2.],[5.],[11.]])
    lp=torch.zeros_like(test,requires_grad=True)
    grad,=torch.autograd.grad(loss(test,lp)[0],lp)
    check(torch.allclose(grad,(test-test.mean())/3),'loss')
    result=[]
    witnesses=[]
    for source in ('formal','dev'):
        d=rows(P/source/'runs.csv')
        for n,model in [('100','DRL'),('200','DRL'),('100','e9'),('100','e10'),('200','e6'),('200','e7')]:
            v=[r for r in d if r['n']==n and r['method']==model]
            if not v:continue
            it=itertools.combinations(range(len(v)),3)
            keys=['ref_J','july_J','prefix_J','rot_J','completed']
            t=torch.tensor([[float(r[k]) for k in keys] for r in v],dtype=torch.float32)
            count=defaultdict(int)
            found=False
            while chunk:=list(itertools.islice(it,8192)):
                a=t[torch.tensor(chunk)]
                factors=(a[:,:,:4]-a[:,:,:4].mean(1,keepdim=True))/3
                same=(a[:,:,4]==a[:,0:1,4]).all(dim=1)
                count['batches']+=len(chunk)
                count['same_batches']+=same.sum().item()
                for j,name in enumerate(('july','prefix','rot'),1):
                    old=factors[:,:,j]
                    new=factors[:,:,0]
                    flip=(new*old<0)
                    clear=flip&(new.abs()>.01)&(old.abs()>.01)
                    count[name+'_opposite']+=flip.sum().item()
                    count[name+'_zero']+=((new==0)|(old==0)).sum().item()
                    count[name+'_clear']+=clear.sum().item()
                    count[name+'_same_clear']+=clear[same].sum().item()
                    if j==1 and not found and clear.any():
                        u,z=clear.nonzero()[0].tolist()
                        for idx,pos in enumerate(chunk[u]):
                            scores=a[u,idx,:]
                            for q in (0,1):
                                b=a[u,:,q:q+1]
                                logp=torch.zeros_like(b,requires_grad=True)
                                derivative,=torch.autograd.grad(loss(b,logp)[0],logp)
                                check(torch.allclose(derivative[:,0],factors[u,:,q],atol=.0001),'coefficient')
                            witnesses.append(dict(n=n,model=model,i=v[pos]['i'],opposite=int(z==idx),
                                served=scores[4].item(),correct=scores[0].item(),july=scores[1].item(),
                                current_factor=factors[u,idx,0].item(),old_factor=factors[u,idx,1].item()))
                        found=True
            check(count['batches']==math.comb(len(v),3),'combos')
            result.append(dict(n=n,model=model,cases=len(v),**count))
    table(out/'factors.csv',result)
    table(out/'examples.csv',witnesses)
    (out/'loss.json').write_text(json.dumps(dict(commit=GIT,source=hashlib.sha256(src).hexdigest(),
        historical_function=ast.unparse(fn),torch=torch.__version__,coeff_threshold=.01),indent=2)+'\n')
if __name__=='__main__':main(outdir(sys.argv[1]))
