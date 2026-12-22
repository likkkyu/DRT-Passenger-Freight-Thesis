"""Run from the project root using /opt/anaconda3/bin/python3 -B, outputs append-only per size."""
from decoder import *
import random, datetime, platform, traceback
from replay import replay
def stamp():return datetime.datetime.now().astimezone().isoformat()
arms=['DRL','TW','NN']
manifest=dict(start=stamp(),pid=os.getpid(),os=platform.platform(),python=sys.version,torch=torch.__version__,
              threads=[torch.get_num_threads(),torch.get_num_interop_threads()],sources={p.name:sha(p) for p in here.iterdir() if p.suffix in ('.py','.md')},config={})
def once(s,n,m,i,env):
    info=dict(n=n,i=i,arm=m,scenario=fingerprint(s),started=stamp())
    lazy.clear()
    for k in STATS:STATS[k]=0
    model,c,p,kw=env
    acts=[];cum=[]
    def record(a):
        acts.append(a);cum.append(int(lazy.STATS['search_nodes']))
    choose=model._select_node
    def logged(logp,mask):
        a=choose(logp,mask);record(int(a.item()));return a
    with torch.no_grad(), patch.object(model,'_select_node',logged):
        cpu=time.process_time_ns();wall=time.perf_counter_ns()
        try:
            if m=='DRL':
                score,ll,pi=model(default_collate([s]),return_pi=True,state_kwargs=kw)
                answer=pi[0].tolist()
            else:answer=rule(default_collate([s]),n,m,kw,record)
            dt=time.perf_counter_ns()-wall;dc=time.process_time_ns()-cpu
            assert answer==acts
            info.update(status='ok')
        except Exception:
            dt=time.perf_counter_ns()-wall;dc=time.process_time_ns()-cpu
            info.update(status='error',error=traceback.format_exc())
    info.update(seconds=dt/1.e9,cpu=dc/1.e9,actions=acts,cumulative=cum,calls=int(lazy.STATS['search_nodes']))
    if info['status']=='ok':
        try:info['audit']=replay(ac.lists(s),acts,n,p)
        except Exception:info.update(status='audit',trace=traceback.format_exc())
    return info
def line(f,r):f.write(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n');f.flush()
def js(f,r):f.write_text(json.dumps(r,indent=2,ensure_ascii=False))
print('start',stamp(),os.getpid(),flush=True)
for n in (25,50,100,200):
    env=setup(n)
    frozen=[json.loads(row) for row in (ref/f'n{n}.jsonl').read_text().splitlines()]
    old=MCVRPPDTWDataset(num_samples=30,graph_size=n,seed=20261220+n)
    ds=[old[i] for i in range(30)]
    assert all(frozen[i]['scenario']==fingerprint(ds[i]) for i in range(30))
    if n>50:
        new=MCVRPPDTWDataset(num_samples=70,graph_size=n,seed=20270220+n)
        ds.extend(new[i] for i in range(70))
    hashes=list(map(fingerprint,ds));assert len(set(hashes))==len(ds)
    ids=list(range(len(ds)));random.Random(20270320+n).shuffle(ids)
    order=[]
    for i in ids:
        arr=arms.copy();random.Random(2027032000+1000*n+i).shuffle(arr)
        order.extend((i,m) for m in arr)
    manifest['config'][n]=dict(ref_sha=sha(ref/f'n{n}.json'),cfg=json.loads((ref/f'n{n}.json').read_text())['model'],scenes=hashes,order=order)
    js(here/'manifest.json',manifest)
    test=MCVRPPDTWDataset(num_samples=1,graph_size=n,seed=20270420+n)[0]
    with (here/'warm.jsonl').open('a') as f:
        for m in arms:
            a=once(test,n,m,-1,env);line(f,a)
            if a['status']!='ok':print(a.get('error',a.get('trace')),flush=True)
    print(stamp(),n,'warmed',flush=True)
    fp=here/f'times{n}.jsonl'
    done=list(map(json.loads,fp.read_text().splitlines())) if fp.exists() else []
    assert [(a['i'],a['arm']) for a in done]==order[:len(done)] and all(hashes[a['i']]==a['scenario'] for a in done)
    with fp.open('a') as f:
        for j,(i,m) in enumerate(order):
            if j<len(done):continue
            a=once(ds[i],n,m,i,env)
            if i<30 and m=='DRL':
                a['same']=frozen[i]['actions']==a['actions'] and a['calls']==frozen[i]['admission']['search_nodes']
            if a['status']!='ok' or not a.get('same',True):print(n,i,m,a.get('error',a.get('trace','different')),flush=True)
            line(f,a)
            if j%15==14:print(stamp(),n,(j+1)//3,'/',len(ds),round(a['seconds'],3),flush=True)
    manifest['config'][n]['done']=sha(fp)
manifest['ended']=stamp()
js(here/'manifest.json',manifest)
print('done',stamp())
