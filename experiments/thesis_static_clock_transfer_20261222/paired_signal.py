from assess import *
import random
def main(out,tag,count):
    verify_files()
    data,h=opening(tag)
    run=next(r['run'] for r in rows(D/'scope_a/runs.csv') if r['tag']==tag and r['init']=='1234')
    p=read(R/run/'protocol.json')
    check(p['pool_sha256']==h and p['reinforce_baseline']=='self_critical' and p['batch_size']==8,'source')
    model,epoch,f=load_model(run,'best')
    original={k:v.detach().clone() for k,v in model.state_dict().items()}
    idx=sorted(p['training_indices'])
    random.Random(26122273).shuffle(idx)
    pairs=[];logs=[]
    for j in range(count):
        group=idx[8*j:8*(j+1)]
        check(len(group)==8 and set(group).isdisjoint(p['validation_indices']),'split')
        torch.manual_seed(26122274+j)
        t=time.monotonic()
        g=decode(model,data,group,p['state_kwargs'])
        v=decode(model,data,group,p['state_kwargs'],'sampling',True)
        model.eval()
        for k,buf in model.named_buffers():buf.copy_(original[k])
        check(all(torch.equal(original[k],v1) for k,v1 in model.state_dict().items()),'state')
        for a in g+v:a.update(audit=audit_routes(data[a['i']],a['paths'],physical))
        write(out/f'batch_{j}.json',dict(index=group,greedy=g,sample=v,seed=26122274+j,epoch=epoch,weights=f))
        z=run_set(data,g+v,out/f'scores_{j}.csv')
        for a,b,l in zip(z[:8],z[8:],v):
            check(a['i']==b['i']==l['i'],'pair')
            raw=b['J']-a['J'];corrected=b['fixed_J']-a['fixed_J']
            rejgap=b['force']+b['explicit']-a['force']-a['explicit']
            pairs.append(dict(batch=j,i=a['i'],greedy_valid=a['ok'],sample_valid=b['ok'],
                greedy_trigger=a['trigger'],sample_trigger=b['trigger'],greedy_J=a['J'],sample_J=b['J'],
                greedy_shift=a['fixed_J']-a['J'],sample_shift=b['fixed_J']-b['J'],
                raw=raw,adjusted=corrected,change=corrected-raw,opposite=int(raw*corrected<0),
                logp=l['logp'],loss_term_diff=(corrected-raw)*l['logp']/8,
                rejected_gap=rejgap,explicit_gap=b['explicit']-a['explicit'],forced_gap=b['force']-a['force'],
                force_g=a['force'],force_s=b['force'],root_missed=a['missed']+b['missed']))
        logs.append(dict(j=j,seconds=time.monotonic()-t))
        print(j,logs[-1]['seconds'],sum(abs(a['change'])>.001 for a in pairs),flush=True)
    table(out/'pairs.csv',pairs);table(out/'times.csv',logs)
if __name__=='__main__':main(fresh(sys.argv[1]),sys.argv[2],int(sys.argv[3]))
