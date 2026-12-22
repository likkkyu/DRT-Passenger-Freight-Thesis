"""Controlled sensitivity only; use a separate process for each executed version."""
from decode import *
import state_mcvrptw_v2 as statecode
def core(out):
    verify_files()
    torch.manual_seed(26122271)
    check(statecode.FEASIBILITY_TOLERANCE==.0001,'source')
    statecode.FEASIBILITY_TOLERANCE=.00001
    changes=[];summary=[]
    for tag,dir0 in [('native512','validation_a'),('map256','mapping_a')]:
        data,h=opening(tag)
        runs=rows(D/dir0/'summary.csv')
        for z in sorted(runs,key=lambda a:(int(a['seed']),a['role']!='last')):
            run=z['run'];p=read(R/run/'protocol.json');role=z['role']
            if role=='init':continue
            ids=p['validation_indices']
            check(h==p['pool_sha256'],'frozen')
            model,epoch,ch=load_model(run,role)
            check(z['model_sha']==ch,'weights')
            filename=run+'_'+role+'.jsonl'
            prev=list(map(json.loads,(D/dir0/filename).read_text().splitlines()))
            t=time.monotonic();done=[]
            with (out/filename).open('x') as f:
                for j in range(0,len(ids),8):
                    group=ids[j:j+8]
                    try:a=decode(model,data,group,p['state_kwargs'])
                    except RuntimeError as e:
                        print('failed',run,role,j,str(e)[:190],flush=True)
                        write(out/f'{run}_{role}_{j}_failure.json',dict(ids=group,error=str(e)))
                        continue
                    for orig,v in zip(prev[j:j+8],a):
                        i=v['i']
                        check(i==orig['i'] and orig['hash']==v['hash'],'order')
                        v.update(audit=audit_routes(data[i],v['paths'],physical))
                        print(json.dumps(v,separators=(',',':')),file=f)
                        done.append(v)
                        if v['paths']!=orig['paths'] or v['force']!=orig['force'] or abs(v['J']-orig['J'])>.001:
                            pos=next((k for k,(a0,b) in enumerate(zip(orig['act'],v['act'])) if a0!=b),-1)
                            changes.append(dict(run=run,role=role,i=i,first_diff=pos,
                                current=orig['act'][pos] if pos>=0 else None,small=v['act'][pos] if pos>=0 else None,
                                current_J=orig['J'],small_J=v['J'],current_completed=orig['audit']['completed'],
                                small_completed=v['audit']['completed'],current_force=orig['force'],small_force=v['force']))
                    f.flush()
            hist=read(R/run/'report.json')['epochs'][epoch-1]['validation']
            row=dict(run=run,role=role,epoch=epoch,rows=len(done),ok=sum(v['audit']['valid'] for v in done),
                current=z['completed'],small=sum(v['audit']['completed'] for v in done),old=round(len(ids)*hist['mean_completed']),
                current_J=z['J'],small_J=sum(v['J'] for v in done)/len(done) if done else None,old_J=hist['mean_cost'],
                seconds=time.monotonic()-t)
            summary.append(row);write(out/(filename[:-1]),row);print(row,flush=True)
    table(out/'summary.csv',summary)
    if changes:table(out/'changes.csv',changes)
if __name__=='__main__':core(fresh(sys.argv[1]))
