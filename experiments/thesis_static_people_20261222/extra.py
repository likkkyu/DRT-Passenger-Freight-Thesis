from people import *
import numpy as np
import torch
torch.set_num_threads(1)
sys.path.insert(0,str(B))
from audit_pairs import cases
def identity(s):
    h=hashlib.sha256()
    for k in ('depot','loc','node_type','time_windows','demand_passenger','demand_cargo'):
        a=np.asarray(s[k],dtype='<f4');assert np.isfinite(a).all()
        h.update(k.encode());h.update(str(a.shape).encode());h.update(a.tobytes())
    return h.hexdigest()
def extra():
    new=read(checked(G,'input/manifest.json'))
    with tarfile.open(checked(B,'snapshot_models.tar.gz'))as tar:
        for n,epochs in [(100,[10,9]),(200,[6,7])]:
            data=cases(checked(B,f'n{n}_samples.pt'))
            assert len(data)==32
            for i,x in enumerate(data):
                assert identity(x)not in new['inputs'][str(n)]['ids']
                for e in epochs:
                    row,=json.load(tar.extractfile(f'pairs/n{n}/e{e}_{i:02d}.json'))['rows']
                    m,r=replay(x,row['actions'])
                    assert set(r)==set(map(int,row['ride_minutes'])) and m['timely']==row['cargo_ontime']
                    yield ('dev32',n,i,f'e{e}',0),m,r
            inputs=torch.load(checked(G,f'input/n{n}.pt'),map_location='cpu',weights_only=True)
            for i,s in enumerate(inputs[:12]):
                x={k:v.tolist()for k,v in s.items()if torch.is_tensor(v)}
                assert identity(x)==new['inputs'][str(n)]['ids'][i]
                for j in range(4):
                    d=read(checked(G,f'w{i%3}/r{n}_{i:02d}_{j}.json'))
                    assert not d['error'] and d['id']==identity(x)
                    m,r=replay(x,d['trace']['actions'][0])
                    row=d['trace']['rows'][0]
                    assert set(r)==set(map(int,row['ride_minutes'])) and m['timely']==row['cargo_ontime']
                    yield ('new12',n,i,'e'+str(d['e'])+'_'+d['variant'],0),m,r
if __name__=='__main__':run(P/sys.argv[1],extra)
