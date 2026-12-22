"""Single in-memory gradient unit test on toy examples. Never reads or saves fitted weights."""
from model import Scenario, require
from engine import torch, network, step, decode, generate, plain, Config, ARCH, advantage


def toy(n, seed):
    # Force one small compact cluster with broad, feasible windows.
    x=generate(n, 1, seed)[0]
    x['depot'][:]=.5
    x['loc'][:] = x['loc']*.02+.49
    x['time_windows'][:n,0]=11.
    x['time_windows'][:n,1]=12.
    x['time_windows'][n:,0]=11.05
    x['time_windows'][n:,1]=13.
    return x


def run():
    torch.manual_seed(315)
    old = torch.get_rng_state()
    batch = [toy(6,i) for i in (315,316,317)]
    assert torch.equal(old,torch.get_rng_state())
    assert advantage(torch.tensor([1.,4.,10.])).tolist()==[-6.,-1.5,7.5]
    original=Config.DEFAULT_NUM_VEHICLE_RATIO
    arch = dict(ARCH,embedding_dim=16,hidden_dim=16,n_encode_layers=1,n_heads=2)
    m=network(Scenario(6,1), architecture=arch)
    opt=torch.optim.AdamW(m.parameters(),lr=1e-5,weight_decay=1e-5)
    before = [p.detach().clone() for p in m.parameters()]
    trace={}
    ok=step(m,opt,batch,Scenario(6,1),trace)
    print('gradient',ok,trace['grad_norm'],'served',[6-r['rejected'] for r in trace['rows']])
    assert ok and any(not torch.equal(x,y) for x,y in zip(before,m.parameters()))
    t={}
    j,ll=decode(m,batch[:1],Scenario(6,1),False,t)
    assert t['rows'][0]['scorer']=='native+referee' and j.item()==t['rows'][0]['loss_cost']
    assert not ll.requires_grad and Config.DEFAULT_NUM_VEHICLE_RATIO==original
    q={}
    cost,_=decode(m,batch[:1],Scenario(6,2,priority='passenger',tie='ontime'),False,q)
    assert q['rows'][0]['trips']<=2 and q['rows'][0]['loss_cost']==float(cost[0])
    assert Config.DEFAULT_NUM_VEHICLE_RATIO==original
    print('ok',torch.__version__,torch.get_num_threads(),t['calls'])




def pipeline():
    """One tiny lifecycle in an OS temporary directory. No external weights or samples."""
    import json
    from pathlib import Path
    from argparse import Namespace
    from tempfile import TemporaryDirectory
    from unittest.mock import patch
    from protocol import Splits,seeds
    from stage1 import create_manifest, samples, fit, final_test, measure
    import engine
    opt=Namespace(epochs=1,lr=1e-5,batch=3,size=3,test_size=1,seed=315,source_epoch=None)
    registry=Splits(seeds(1))
    spec=Scenario(6,1)
    arch=dict(ARCH,embedding_dim=16,hidden_dim=16,n_encode_layers=1,n_heads=2)
    def cluster(n,size,seed):
        return [toy(n,(315 if seed==registry.plan['train_1'] else seed)+i) for i in range(size)]
    with TemporaryDirectory() as tmp, patch.object(engine,'generate',cluster):
        out=Path(tmp)
        create_manifest(opt,spec,arch,registry.plan,out)
        val=samples(spec,1,'validation',registry)
        measure('TW',*val,spec,out/'TW.json')
        measure('NN',*val,spec,out/'NN.json')
        winner=fit(spec,out,opt,registry,val,arch)
        assert json.loads((out/'train_001_0000.json').read_text())['status']=='updated'
        dest=out/'heldout'
        dest.mkdir()
        final_test(out,dest)
        assert json.loads((dest/'test.json').read_text())['rows'][0]['verified']
        print('verified TW/NN, strict selection, checkpoint restoration, held-out toy scoring; winner epoch',winner['epoch'])


def old_shapes():
    # No forward pass, checkpoint tensors read as metadata only.
    from protocol import historical, ROOT, sha
    for n,ep in ((100,9),(100,10),(200,6),(200,7)):
        row=historical(n,ep)
        path=ROOT/row['file']
        assert sha(path)==row['sha256']
        ck=torch.load(path,map_location='meta',weights_only=True,mmap=True)
        with torch.device('meta'):
            net=network(Scenario(n,(n+5)//6))
        net.load_state_dict(ck['model_state_dict'],strict=True,assign=True)
        assert ck['epoch']==ep and ck['args']['graph_size']==n
        print('source keys and shapes',n,ep,len(ck['model_state_dict']))


if __name__=='__main__':
    run()
    pipeline()
    old_shapes()
