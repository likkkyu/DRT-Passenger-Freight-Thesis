from recompute import *
import random
out=start()
samples=data()
lock=read(R/'road_native_model_lock_v1.json')
split=R/'road_native_validation_v1.json'
v=read(split)['validation_indices']
assert sha(split)==lock['validation_split_source_sha256']
dev,h=src.opening('native512');old,old_h=src.opening('native256');test,t_h=src.opening('native128')
assert len(dev)==512 and len(old)==256 and len(test)==128 and len(samples)==33
assert h==lock['development_pool_sha256'] and old_h==read(split)['source_pool_sha256']
assert [identity(x)for x in old]==[identity(x)for x in dev[:256]]
assert not set(v)-set(range(256)) and len(set(v))==32
p=read(A/'protocol.json')
summ=[];ep=[];ledger={}
for spec in lock['models']:
    seed=spec['initial_model_seed']
    f=R/f'road_native_formal_n512_seed{seed}_v1'
    report=read(f/'report.json');cfg=read(f/'protocol.json')
    assert report['protocol']==cfg and cfg['status']==report['status']=='completed'
    assert sha(f/'best.pt')==spec['checkpoint_sha256']
    assert cfg['pool_sha256']==h and cfg['validation_indices']==v
    assert cfg['validation_split_source_sha256']==sha(split)
    assert cfg['training_indices']==sorted(set(range(512))-set(v))
    assert cfg['initial_checkpoint_sha256']==p['models'][str(seed)]
    assert cfg['learning_rate']==1e-6 and cfg['seed']==spec['training_seed'] and cfg['batch_size']==8
    assert cfg['epochs']==cfg['completed_epochs']==len(report['epochs'])==15
    val=read(f/'independent_validation_best.json')
    assert val['training_protocol_sha256']==sha(f/'protocol.json') and val['checkpoint_sha256']==sha(f/'best.pt')
    assert [r['pool_index'] for r in val['rows']]==v
    for row in report['epochs']:
        e=row['validation']
        ep.append(dict(seed=seed,epoch=row['epoch'],train_J=row['train_mean_cost'],norm=row['train_mean_gradient_norm_before_clip'],**e))
    eligible=[z for z in ep if z['seed']==seed and not z['hard_invalid']]
    best=min(eligible,key=lambda z:(-z['service_rate_percent'],z['mean_cost']))
    assert spec['checkpoint_epoch']==best['epoch']==val['checkpoint_epoch']
    assert spec['validation_service_rate_percent']==best['service_rate_percent']==val['service_rate_percent']
    last=torch.load(f/'last.pt',weights_only=True,map_location='cpu')
    assert last['epoch']==15 and last['source_checkpoint_sha256']==cfg['initial_checkpoint_sha256']
    steps=collections.Counter(int(z['step'])for z in last['optimizer_state_dict']['state'].values())
    assert set(steps)=={900},steps
    summ.append(dict(seed=seed,finetune=cfg['seed'],chosen=best['epoch'],val=best['service_rate_percent'],last=eligible[-1]['service_rate_percent'],tensors=sum(steps.values()),steps=900,
           count_source1=sum(i<256 for i in cfg['training_indices']),count_source2=sum(i>=256 for i in cfg['training_indices'])))
    for u in ['protocol.json','report.json','best.pt','last.pt','independent_validation_best.json']:ledger[str((f/u).relative_to(E.parent))]=sha(f/u)
table(out/'epochs.csv',ep);table(out/'training.csv',summ)
groups=dict(train1=[dev[i]for i in range(256) if i not in v],train2=dev[256:],valid=[dev[i]for i in v],formal128=test,warmup=samples[:1],road32=samples[1:])
sets={};lst=[];pairs=[]
for group,bag in groups.items():
    q=collections.defaultdict(set)
    for i,x in enumerate(bag):
        nodes=x['road_node_ids'].flatten().tolist()
        assert len(nodes)==101
        sig=identity(x)
        q['full'].add(sig);q['nodes'].update(nodes[1:]);q['depots'].add(nodes[0])
        q['od'].update(zip(nodes[1:51],nodes[51:]))
        for j in range(50):
            q['order'].add((nodes[j+1],nodes[j+51],float(x['demand_passenger'][j]),float(x['demand_cargo'][j]),*x['time_windows'][j].tolist(),*x['time_windows'][j+50].tolist()))
        lst.append(dict(group=group,position=i,sha=sig,pax=int((x['node_type'][:50]==1).sum())))
    assert len(q['full'])==len(bag)
    sets[group]=q
for a,b in itertools.combinations(sets,2):
    pairs.append(dict(a=a,b=b,**{k:len(sets[a][k]&sets[b][k])for k in sets[a]}))
assert sum(r['full'] for r in pairs)==0
assert set().union(*(sets[g]['full']for g in groups if g in ('road32','warmup'))).isdisjoint({r['sha'] for r in rows(src.D/'scope_a/samples.csv')})
table(out/'overlap.csv',pairs);table(out/'ids.csv',lst)
for f in [P/'road.pt',P/'road.json',P/'road.py',P/'road_results/protocol.json',split,R/'road_native_model_lock_v1.json',R/'train_matrix_aware_finetune.py',A/'protocol.json',
        R/'greedy_hard4.py',E/'hard4_lns_20261106/search.py',src.D/'scope_a/samples.csv',src.D/'scope_a/sources.json',E/'reject_ablation_20261029/depot_noop.py']:
    ledger[str(f.relative_to(E.parent))]=sha(f)
for k in ['native512','native128','native256']:
    f=R/(src.tags[k]+'.pt');ledger[str(f.relative_to(E.parent))]=sha(f)
write(out/'inputs.json',ledger)
print(summ)
print(pairs[-5:])
