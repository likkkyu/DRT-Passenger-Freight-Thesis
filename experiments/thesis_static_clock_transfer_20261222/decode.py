"""CPU-only fixed-weight diagnostics. No backward or optimizer step."""
from inputs import *
def load_model(run,role):
    p=read(R/run/'protocol.json')
    spec=next(a for a in plan['models'] if a['sha256']==p['initial_checkpoint_sha256'])
    initial=Path(spec['checkpoint'])
    check(sha(initial)==spec['sha256'],'source')
    c0=torch.load(initial,map_location='cpu',weights_only=True)
    file=initial if role=='init' else R/run/(role+'.pt')
    c=c0 if role=='init' else torch.load(file,map_location='cpu',weights_only=True)
    if role!='init':
        check(c['protocol']['pool_sha256']==p['pool_sha256'],'pool')
        check(c.get('source_checkpoint_sha256',p['initial_checkpoint_sha256'])==spec['sha256'],'weights')
    model=build_model(c0)
    model.load_state_dict(c['model_state_dict'],strict=True)
    model.eval();model.set_decode_type('greedy')
    return model,int(c['epoch']),sha(file)
def verify_files():
    q=read(D/'scope_a/sources.json')
    for file,h in q['files'].items():check(sha(ROOT/file)==h,'source changed')
    check(profile==q['profile'],'normalization')
    Config.set_normalization_profile(50,profile)
def decode(model,data,ids,kwargs,mode='greedy',bn=False):
    batch=select_batch(data,ids)
    model.train(bn)
    model.set_decode_type(mode)
    with torch.no_grad():
        cost,lp,pi=model(batch,return_pi=True,state_kwargs=kwargs)
        executable,forced=MCVRPPDTW._sanitize_underfilled_dispatches(pi,50)
    return [dict(i=i,hash=identity(data[i]),J=cost[j].item(),logp=lp[j].item(),act=pi[j].tolist(),
            force=int(forced[j]),paths=split_actions(executable[j].tolist(),50)) for j,i in enumerate(ids)]
def main(out,tag,roles):
    verify_files();torch.manual_seed(26122271)
    data,h=opening(tag)
    runs=[a for a in rows(D/'scope_a/runs.csv') if a['tag']==tag and a['split']=='valid']
    check(runs,'runs')
    summary=[]
    for z in runs:
        run=z['run'];p=read(R/run/'protocol.json')
        check(h==p['pool_sha256'] and sha(R/run/'protocol.json')==z['protocol_sha'],'protocol')
        ids=p['validation_indices']
        for role in roles:
            model,epoch,ch=load_model(run,role)
            key=run+'_'+role
            f=out/(key+'.jsonl')
            vals=[]
            t=time.monotonic()
            with f.open('x') as dest:
                for start in range(0,len(ids),p['batch_size']):
                    group=ids[start:start+p['batch_size']]
                    for a in decode(model,data,group,p.get('state_kwargs',STATE_KWARGS)):
                        audit=audit_routes(data[a['i']],a['paths'],physical)
                        a.update(audit=audit)
                        print(json.dumps(a,separators=(',',':')),file=dest)
                        vals.append(a)
                    dest.flush()
            q=dict(tag=tag,run=run,role=role,epoch=epoch,seed=z['init'],model_sha=ch,seconds=time.monotonic()-t,rows=len(vals),
                valid=sum(a['audit']['valid'] for a in vals),force=sum(a['force'] for a in vals),
                completed=sum(a['audit']['completed'] for a in vals),J=sum(a['J'] for a in vals)/len(vals),log=sha(f))
            write(out/(key+'.json'),q);summary.append(q)
            print(tag,role,z['init'],epoch,q['valid'],q['completed'],q['force'],round(q['J'],5),round(q['seconds'],2),flush=True)
    table(out/'summary.csv',summary)
if __name__=='__main__':main(fresh(sys.argv[1]),sys.argv[2],sys.argv[3:])
