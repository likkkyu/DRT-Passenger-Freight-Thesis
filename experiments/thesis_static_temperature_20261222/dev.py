from pathlib import Path
import sys,math,random,json,time,hashlib,os,csv
D=Path(__file__).resolve().parent
E=D.parent
sys.path.insert(0,str(E/'wtc_shared_decoder_20261221'))
import experiment as ex
from experiment import pilot,sha,read,digest,CAL,ROOT
ARMS={'ref':50.,'small':.05/math.log(2),'large':575/math.log(10)}
L=25
def main(out):
    started=time.monotonic()
    drl,ix=ex.inputs()
    manifest=read(CAL/'manifest.json')
    assert manifest['inputs']==ix and ex.source_hashes()==manifest['sources']
    assert pilot.T0==50 and pilot.COOLING==.995
    report=[];files={}
    def meta(p):
        files[str(p.relative_to(ROOT))]=sha(p);return read(p)
    meta(CAL/'manifest.json')
    test={r['scenario']for n in ex.SIZES for r in ex.dataset(n)}
    for n in [25,50]:
        rows=meta(CAL/f'data_{n}.json')
        assert sha(CAL/f'data_{n}.json')==manifest['files'][str(n)] and len(rows)==4
        model,profile,kw=ex.setup(drl,n)
        del model
        for i,row in enumerate(rows):
            assert row['data_seed']==33720000+n and row['i']==i
            assert row['scenario']==digest(row['sample']) and row['scenario'] not in test
            test.add(row['scenario'])
            orig=meta(CAL/f'raw/{n}/{i}_SA.json')
            shared,seed=ex.seeds(n,i,0,'SA',True)
            assert orig['scenario']==row['scenario'] and (shared,seed)==(orig['init_seed'],orig['seed'])
            assert orig['run_id']==sha(CAL/'manifest.json') and orig['development']
            inp=drl.default_collate([ex.tensors(row['sample'])])
            cache={}
            path=out/f'case_{n}_{i}.jsonl'
            arms=['ref']+(['small','large']if i%2==0 else ['large','small'])
            with path.open('x')as dest, drl.torch.no_grad():
                for name in arms:
                    seq=[]
                    def evaluate(order):
                        j=len(seq)
                        if j==L:return None
                        t=time.monotonic();key=tuple(order);hit=key in cache
                        if not hit:
                            ex.reset(drl)
                            score,act=ex.decode(drl,inp,kw,n,order)
                            a=ex.replay(row['sample'],act,n,profile)
                            assert abs(score-a['objective'])<.02
                            cache[key]=dict(sequence=act,score=score,audit=a,checks=drl.lazy.STATS['search_nodes'])
                        obs=cache[key];a=obs['audit']
                        if name=='ref' and j<len(orig['trace']):
                            z=orig['trace'][j]
                            assert [obs['score'],a['total'],a['plan_sha'][:20]]==z[1:],(n,i,j,z,a)
                        rec=dict(n=n,i=i,arm=name,j=j,t0=ARMS[name],shared=shared,seed=seed,scenario=row['scenario'],
                                 order_sha=digest(key),hit=hit,seconds=time.monotonic()-t,**obs)
                        seq.append(rec);print(json.dumps(rec,separators=(',',':')),file=dest,flush=True)
                        return obs['score']
                    pilot.T0=ARMS[name]
                    try:stats=pilot.search('SA',n,random.Random(seed),shared,evaluate)
                    finally:pilot.T0=50.
                    assert stats['proposals']==L-1 and len(seq)==L
                    best=min(seq,key=lambda z:z['score']);a=best['audit']
                    r=dict(n=n,i=i,arm=name,scenario=row['scenario'],matched=min(len(orig['trace']),L)if name=='ref'else 0,
                        distinct=len({z['audit']['plan_sha'] for z in seq}),computed=sum(not z['hit']for z in seq),
                        served=a['total'],pax=a['passenger'],cargo=a['cargo'],timely=a['ontime_cargo'],trips=a['trips'],
                        J=best['score'],pos=best['j'],accepted=stats['accepted'],changed=stats['changed'])
                    report.append(r)
                    print(n,i,name,'match',r['matched'],'eval',r['computed'],'served',r['served'],'time',round(time.monotonic()-started,1),flush=True)
    with (out/'summary.csv').open('x',encoding='utf-8-sig',newline='')as f:
        w=csv.DictWriter(f,fieldnames=list(report[0]));w.writeheader();w.writerows(report)
    (out/'meta.json').write_text(json.dumps(dict(sources=ex.source_hashes(),data=files,ix=ix,arms=ARMS,steps=L,seconds=time.monotonic()-started,torch=drl.torch.__version__),indent=1))
if __name__=='__main__':
    out=D/sys.argv[1];assert out.parent==D;out.mkdir();main(out)
