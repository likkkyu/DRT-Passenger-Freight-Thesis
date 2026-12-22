from replay import *
def main(out):
    sources=[]
    for name,h in M['sources'].items():
        f=E.parent/name;live=digest(f)
        if live!=h:f=E/'audit_v2_20261126/source_snapshot_20261126'/name
        assert digest(f)==h
        sources.append(dict(source=name,live=live,frozen=h,read_from=str(f.relative_to(E.parent))))
    write(out,'versions.csv',sources)
    details=[];pairs=[];delivery=[];bridge=[]
    for i in range(128):
        s=sample(i)
        x=read(MATCH/f'instance_{i:03}.json')
        assert x['instance']==i and x['cap']==9
        ids=x['matched_orders']
        aa=x['all_requests']['separated']
        assert ids==aa['accepted'] and restore(x['matched_common_start'],ids)==aa['routes']
        assert x['matched']['shared']['initial_cost']==x['matched']['separated']['initial_cost']
        matched={}
        for stage in ['all_requests','matched']:
            for name,y in x[stage].items():
                rs=y['routes'] if stage=='all_requests' else restore(y['routes'],ids)
                q=replay(s,rs);check(q,y)
                if name=='separated':assert not q.mixed
                if stage=='matched':
                    assert set(ids)=={v-1 for v in q.p.keys()|q.g.keys()} and y['accepted']==list(range(len(ids)))
                    for k in ('energy','distance','completed','vehicles','passenger_delay_cost','cargo_delay_cost'):
                        assert abs(y['initial_cost'][k]-aa['cost'][k])<Z
                    matched[name]=q
                details.append(dict(stage=stage,arm=name,**metrics(q),iterations=y['iterations'],seconds=y['search_seconds']))
        a,b=matched['separated'],matched['shared']
        assert a.g.keys()==b.g.keys()
        d=delta(a,b)
        for k in a.g:
            delivery.append(dict(i=i,id=k,separate_min=a.g[k][3],shared_min=b.g[k][3],ok0=int(k in a.ok),ok1=int(k in b.ok)))
        pairs.append(dict(i=i,km=a.dist-b.dist,energy=a.energy-b.energy,trips=a.trips-b.trips,fleet=a.fleet-b.fleet,
            ride_diff=d[:,1].mean(),ride_gt5=int(sum(d[:,1]>5)),ride_avg0=mean(v[1] for v in a.p.values()),ride_avg1=mean(v[1] for v in b.p.values()),
            pax=len(a.p),cargo=a.n,lost=len(a.ok-b.ok),gain=len(b.ok-a.ok),later_cargo=sum(b.g[k][3]-a.g[k][3]>T for k in a.g),
            mixed=len(b.mixed),joint=len(b.co),same_groups=sum(bool(z.seq) and any(set(z.seq)==set(v.seq) for v in b.rows) for z in a.rows),
            groups=sum(bool(z.seq)for z in a.rows),**diff(a,b)))
        if i in ix:
            ref=base(s)
            path=ROAD/f'road_native_formal_test_v1_neural_lns3s_model1234_search1234/instance_{i:03}.json'
            assert digest(path)==Q['archive_hash'][str(i)]
            orig=read(path);assert orig['test_index']==i
            for key in ('neural','neural_1','separated','shared'):
                if key in orig:
                    q=replay(s,orig[key]['routes']);check(q,orig[key])
                elif key=='neural_1':
                    v=read(PAX/f'scene_{i:03}.json')[key]
                    q=replay(s,restore(v['routes'],v['keep']))
                    assert set(v['keep'])=={x-1 for x in q.p.keys()|q.g.keys()}
                    assert abs(q.dist-v['cost']['distance'])<Z
                    assert abs(v['initial']['distance']-orig['neural']['cost']['distance'])<Z
                else:q=matched[key]
                ids0=set(ref.p);ids1=set(q.p)
                keep=sum(any(set(r.seq)<=set(t.seq)for t in q.rows)for r in ref.rows)
                seq=sum(any([v for v in t.seq if v in r.seq]==r.seq for t in q.rows)for r in ref.rows)
                bridge.append(dict(arm=key,**metrics(q),original=len(ids0),lost=len(ids0-ids1),new=len(ids1-ids0),
                    ref_trips=ref.trips,group_preserved=keep,seq_preserved=seq,missing=' '.join(map(str,sorted(ids0-ids1)))))
    for name,rows in [('routes',details),('pairs',pairs),('delivery',delivery),('reference',bridge)]:write(out,name+'.csv',rows)
    draws=np.random.default_rng(20261126).integers(0,128,(20000,128))
    outdata={}
    for k in ('km','energy','trips'):
        z=np.array([r[k]for r in pairs])
        av=[mean(r[k] for r in details if r['arm']==arm and r['stage']=='matched')for arm in ('separated','shared')]
        outdata[k]=av+[z.mean(),*np.quantile(z[draws].mean(1),[.025,.975])]
    print(outdata)
    save(out,'stats.json',outdata);save(out,'inputs.json',files)
if __name__=='__main__':main(fresh())
