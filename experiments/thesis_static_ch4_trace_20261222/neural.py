from replay import *
out=fresh()
lock=ROAD/'road_native_model_lock_v1.json';z=read(lock)
result=[];lost=Counter();coverage=Counter()
for model in z['models']:
    seed=model['initial_model_seed']
    f=ROAD/f'road_native_formal_test_v1_neural_lns3s_model{seed}_search1234'
    report=read(f/'report.json')
    assert digest(lock)==report['model_lock_sha256'] and digest(POOL)==report['test_pool_sha256']
    assert seed==report['model_seed'] and model['checkpoint_epoch']==report['checkpoint_epoch']
    assert digest(E.parent/model['checkpoint'])==model['checkpoint_sha256']==report['checkpoint_sha256']
    for i in range(128):
        s=sample(i);x=read(f/f'instance_{i:03}.json');assert x['test_index']==i
        y=x['neural'];q=replay(s,y['routes']);check(q,y)
        stat=dict(**metrics(q),seed=seed,epoch=model['checkpoint_epoch'],main=int(i in ix),served=q.done,
             final_completed=x['neural_lns']['cost']['completed'],lost=None,new=None,groups=None,sequences=None,
             ref_trips=None,lost_people=None,pick5=None,ride5=None,down5=None)
        if i in ix:
            a=base(s)
            for k in a.p:coverage[i,k]+=1;lost[i,k]+=int(k not in q.p)
            gone=a.p.keys()-q.p.keys()
            common=a.p.keys()&q.p.keys()
            p=np.array([[q.p[k][j]-a.p[k][j]for j in range(3)]for k in common])
            stat.update(lost=len(gone),new=len(q.p.keys()-a.p.keys()),ref_trips=a.trips,
             lost_people=sum(s.p[k] for k in gone),pick5=sum(abs(p[:,0])>5+T),ride5=sum(p[:,1]>5+T),down5=sum(p[:,2]>5+T),
             groups=sum(any(set(t.seq)<=set(v.seq)for v in q.rows)for t in a.rows),
             sequences=sum(any([k for k in v.seq if k in t.seq]==t.seq for v in q.rows)for t in a.rows))
        result.append(stat)
assert len(coverage)==958 and set(coverage.values())=={3}
write(out,'models.csv',result)
write(out,'coverage.csv',[dict(i=i,id=k,missing=lost[i,k])for i,k in sorted(coverage)])
save(out,'inputs.json',files)
print(Counter(lost.values()))
