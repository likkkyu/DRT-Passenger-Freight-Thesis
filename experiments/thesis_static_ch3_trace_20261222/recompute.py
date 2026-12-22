from pathlib import Path
import sys,os,hashlib,itertools,collections,json
HERE=Path(__file__).resolve().parent
E=HERE.parent
sys.path.insert(0,str(E/'thesis_static_clock_transfer_20261222'))
import decode as src
from inputs import read,write,rows,table,sha,check,torch,R,physical,profile,Config,STATE_KWARGS,identity,MCVRPPDTW
P=E/'p0_20261207'
A=E/'action_ranking_20261202/formal'
H=E.parent/'deliverables/学位论文_20261209/第三章复核'
def start():
    dest=HERE/sys.argv[1];dest.mkdir();return dest
def data():
    metadata=read(P/'road.json');p=read(P/'road_results/protocol.json')
    assert sha(P/'road.pt')==metadata['sha256']==p['scenarios']
    assert p['cfg']==physical and p['profile']==profile
    assert p['source']==sha(P/'road.py') and sha(R/'greedy_hard4.py')==p['priority_source']
    assert p['lock']==read(R/'road_native_model_lock_v1.json')
    assert metadata['model_lock_sha256']==sha(R/'road_native_model_lock_v1.json')
    return torch.load(P/'road.pt',map_location='cpu',weights_only=True)['data']
def main(out):
    src.verify_files();samples=data()
    torch.manual_seed(26120787)
    old={i:read(P/f'road_results/scene_{i:03}.json') for i in range(1,33)}
    meta=[];keep={}
    for stage in ['raw','guard']:
        if stage=='guard':
            sys.path.insert(0,str(E/'reject_ablation_20261029'))
            from depot_noop import install
            install()
        with (out/(stage+'.jsonl')).open('x') as f:
            for seed in [1234,4321,8765]:
                run=f'road_native_formal_n512_seed{seed}_v1'
                assert read(R/run/'protocol.json')['state_kwargs']==STATE_KWARGS
                for role in ['best','init','last']:
                    model,epoch,digest=src.load_model(run,role)
                    t=src.time.monotonic();count=same=0
                    original=model._select_node
                    def capture(*args,**kwargs):
                        z=original(*args,**kwargs);path.append(z.item());return z
                    model._select_node=capture
                    for i in range(1,33):
                        key=seed,role,i
                        if stage=='guard' and not keep[key]['loop']:continue
                        path=[]
                        try:
                            u,=src.decode(model,samples,[i],STATE_KWARGS)
                            assert path==u['act']
                        except RuntimeError as err:
                            if not str(err).startswith('Decoder reached an all-masked state with picked-up orders'):raise
                            u=dict(i=i,seed=seed,role=role,epoch=epoch,act=path,error=str(err),loop=1,stage=stage,hash=identity(samples[i]))
                            if stage=='raw':keep[key]=u
                            count+=1;print(json.dumps(u,separators=(',',':')),file=f,flush=True)
                            print('deadlock',stage,seed,role,i,len(path),flush=True)
                            continue
                        seq=u['act'];at=0;loop=0
                        for k in seq:
                            if k==at==0:loop+=1
                            at=k
                        reject=seq.count(101)
                        done=sum(len(r)//2 for r in u['paths'])
                        assert done+u['force']+reject<=50
                        audit=src.audit_routes(samples[i],u['paths'],physical,vehicles=9)
                        assert audit['valid'] and audit['completed']==done
                        u.update(stage=stage,seed=seed,role=role,epoch=epoch,reject=reject,loop=loop,
                                 unhandled=50-done-u['force']-reject,done=done)
                        if stage=='raw':keep[key]=u
                        same+=int(old[i][str(seed)]['initial']['routes']==u['paths'])
                        count+=1;print(json.dumps(u,separators=(',',':')),file=f,flush=True)
                    f.flush()
                    meta.append(dict(stage=stage,seed=seed,role=role,epoch=epoch,sha256=digest,n=count,same=same,wall=src.time.monotonic()-t))
                    print(stage,seed,role,count,same,flush=True)
    table(out/'meta.csv',meta)
if __name__=='__main__':main(start())
