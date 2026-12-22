"""Read archived metadata and scores without importing the model. Run from project root."""
import csv, hashlib, io, json, math, pickle, re, struct, zipfile
from collections import OrderedDict
from pathlib import Path

OUT = Path(__file__).resolve().parent
H = Path("wtc2027_zh/核验_每档200例_20261221")
IDX = Path("experiments/wtc_four_20261221/frozen/index.json")
F = Path("artifacts/cloud_audit_20261029/outputs_n200_phaseC_rw1_e10.log")
def load(p):
    return json.loads(Path(p).read_text())
def sha(p):
    return hashlib.file_digest(p.open("rb"), "sha256").hexdigest()
def save(name, rows):
    with (OUT / name).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
class Reader(pickle.Unpickler):
    def persistent_load(self, pid):
        return pid[2]
    def find_class(self, module, name):
        return {("collections","OrderedDict"): OrderedDict, ("torch","FloatStorage"):float,
                ("torch","LongStorage"):int, ("torch._utils","_rebuild_tensor_v2"):
                lambda key,offset,shape,*_: (key,offset,shape)}[module,name]
def read(p):
    with zipfile.ZipFile(p) as z:
        root = z.namelist()[0].split('/')[0]
        ck = Reader(io.BytesIO(z.read(root+'/data.pkl'))).load()
        return ck

def model_info(p):
    ck = read(p)
    digest = hashlib.sha256()
    with zipfile.ZipFile(p) as z:
        def data(key):
            return z.read(z.namelist()[0].split('/')[0]+'/data/'+key)
        for name,(key,off,shape) in sorted(ck['model_state_dict'].items()):
            digest.update(repr((name,off,shape)).encode())
            digest.update(data(key))
        steps = {struct.unpack('<f',data(s['step'][0]))[0] for s in ck['optimizer_state_dict']['state'].values()}
    return ck, digest.hexdigest(), max(steps)

def metrics(r, n, count, mode):
    def get(k):
        return r[k+'_mean'] if mode=='eval' else r['avg_'+k]
    out = {k:round(get(k)*count) for k in ('completed_orders','rejected_orders','unfulfilled_orders',
           'untouched_unrejected_orders','pickup_only_orders','started_not_completed_orders',
           'passenger_pickup_hard_violations','passenger_total_ride_time_violations','passenger_excess_ride_time_violations')}
    assert sum(list(out.values())[:3]) == count*n
    out.update(service_pct=out['completed_orders']*100/(count*n),avg_trip_overtime_penalty=get('trip_overtime_penalty'),
               J=r['train_cost_mean'] if mode=='eval' else r['avg_objective'])
    return out

def training(cfg):
    models,evals,large,epochs,args = [],[],[],[],{}
    for n,stem in [(100,'n100_ours_rw1_fixed'),(200,'n200_phaseC_rw1_e10')]:
        conf=cfg[n]
        formal=Path(conf['model']['path'])
        folder=formal.parent
        raw=Path('outputs_cmp/'+stem+'.log') if n==100 else F
        exact = {a['epoch']:a for a in load(folder/'training_log.json')['val']} if n==100 else {}
        for path in sorted(folder.glob('model*.pt')):
            ck,tensor_sha,step=model_info(path)
            a=ck['args']
            assert ck['normalization_profile']==conf['profile'] and a['seed']==1234 and a['val_size']==500
            ep=ck['epoch']
            if path==formal:
                assert sha(path)==conf['model']['sha256']
                args[str(n)]={k:v for k,v in a.items() if k not in ['normalization_dir','save_dir']}
            if ep in exact:
                assert abs(exact[ep]['avg_objective']-ck['results']['avg_objective'])<.001
            exact[ep]=ck['results']
            models.append(dict(n=n,file=str(path),formal=path==formal,epoch=ep,step=step,
                               clean=ck.get('business_clean'),rule=ck.get('selection_rule'),
                               **metrics(ck['results'],n,500,'val'),model_digest=tensor_sha,sha256=sha(path)))
        assert len({r['model_digest'] for r in models if r['n']==n and 'model_best_' in r['file']})==1
        file=Path('outputs_cmp/'+stem+'_eval500.json')
        ev=load(file)
        assert Path(ev['run']['checkpoint'])==formal and ev['run']['num_samples']==500
        evals.append(dict(n=n,seed=ev['run']['seed'],epoch=ev['run']['loaded_epoch'],file=str(file),
                          **metrics(ev['aggregate'],n,500,'eval')))
        folder2=Path(f"outputs_cmp/n{n}_eval2000_multiseed_20260727_120637")
        extra="n100_frozen" if n==100 else "n200_phasec"
        files=sorted(folder2.glob('eval2000_seed*.json'))+[Path(f"outputs_cmp/{extra}_eval2000_20260725_214810.json")]
        assert len(files)==5
        for f in files:
            d=load(f)
            run=d['run']
            assert Path(run['checkpoint'])==formal and run['num_samples']==2000
            large.append(dict(n=n,seed=run['seed'],epoch=run['loaded_epoch'],file=str(f),
                              **metrics(d['aggregate'],n,2000,'eval')))
        blocks=re.split(r'Epoch (\d+) training dataset seed: (\d+)',raw.read_text())
        for e,seed,block in zip(blocks[1::3],blocks[2::3],blocks[3::3]):
            e=int(e)
            assert int(seed)==1234+e*1000
            row=dict(n=n,epoch=e,train_seed=seed,batches=max(map(int,re.findall(r'(\d+)/342',block)),default=0),
                     source='log (rounded)',service_pct='',completed_mean='',unfulfilled_mean='',J='',saved='')
            if 'Val Objective:' in block:
                def val(label):
                    return float(re.search(label+r': ([0-9.]+)',block)[1])
                row.update(service_pct=round(100*val('Service Rate'),2),completed_mean=val('Avg Completed Orders'),
                           unfulfilled_mean=val('Avg Unfulfilled Orders'),J=val('Val Objective'),
                           saved=','.join(re.findall(r'Saved best model by (.*?)\]',block)))
                if e in exact:
                    m=metrics(exact[e],n,500,'val')
                    assert abs(row['J']-m['J'])<.006
                    row.update(source='json / checkpoint',service_pct=m['service_pct'],completed_mean=m['completed_orders']/500,
                               unfulfilled_mean=m['unfulfilled_orders']/500,J=m['J'])
            else:
                row['source']='log incomplete'
            epochs.append(row)
    save('checkpoints.csv',models)
    save('eval500.csv',evals)
    save('eval2000.csv',large)
    save('epochs.csv',epochs)
    (OUT/'args.json').write_text(json.dumps(args,indent=2)+'\n')

def table(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def fee(t):
    return .06*t+.12*max(0,t-30)+.18*max(0,t-60)
def scoring(cfg):
    summary=[]
    for n in sorted(cfg):
        p=cfg[n]['profile']
        E,C,V=p['energy_cost_raw'],p['cargo_delay_cost_raw'],p['vehicle_cost_norm']
        k=math.ceil(n/6)
        assert V==20*k and p['num_vehicles']==k
        rows=[r for r in table(H/'audit800.csv') if int(r['n'])==n]
        pairs=[r for r in table(H/'score.csv') if int(r['n'])==n]
        assert sorted(int(r['i']) for r in rows)==list(range(200)) and len(pairs)==600
        tier=float(pairs[0]['new_den'])
        err=[]; nonreject=[]
        for r in rows:
            assert r['ontime_pax']==r['passenger'] and int(r['trips'])<=k
            assert int(r['total'])+int(r['unserved'])==n
            j=float(r['energy'])/E+2.5*fee(float(r['cargo_late_min']))/C+60*int(r['trips'])/V
            nonreject.append(j)
            err.append(abs(j+575*int(r['unserved'])-float(r['objective'])))
        assert max(err)<1e-6
        def s(field):return sum(int(r[field]) for r in rows)
        bound=.18*1.0995*75*k/E+2.5*fee(114*n)/C+3
        assert bound<125
        summary.append(dict(n=n,k=k,samples=p['num_samples'],E=E,P=p['passenger_delivery_delay_cost_raw'],C=C,V=V,
                        tier_reference=tier,ratio=tier/C,points_per_trip=3/k,upper_bound=bound,observed_max=max(nonreject),
                        max_error=max(err),passenger_unserved=s('pn')-s('passenger'),cargo_unserved=s('cn')-s('cargo'),
                        cargo_late=s('cargo')-s('ontime_cargo'),cargo_total=s('cn'),at_cap=sum(int(r['trips'])==k for r in rows),
                        **{f:sum(int(r[f]) for r in pairs) for f in ('equal','den_change','double_delay','tenfold_delay')}))
    save('scores.csv',summary)
    caps=table(H/'caps.csv')
    save('cap50.csv',[dict(k=k,**{f:sum(int(r[f]) for r in caps if int(r['cap'])==k)/200
                      for f in ('total','passenger','cargo','ontime_cargo','trips')}) for k in sorted({int(r['cap']) for r in caps})])

if __name__=='__main__':
    config={int(n):load(p) for n,p in load(IDX)['config'].items()}
    scoring(config)
    training(config)
    part=Path("outputs/wtc_autodl_split_20261221/three_way_partition.json")
    plan=load(part)
    assert plan['cap_s']==1385 and plan['repeats']==dict(GA=5,SA=5,DRL=1)
    assert sorted(sum(plan['cases'].values(),[]))==list(range(200))
    assert set(range(20))<=set(plan['cases']['old'])
    assert sha(part)==sha(part.parent/'mac200'/part.name)
    assert sorted(sum(load(part.parent/'mac200/three_way_assignments.json'),[]))==sorted(plan['cases']['mac'])
    files=[IDX,part,F,H/'score.csv',H/'audit800.csv',H/'calibration.log',H/'caps.csv',H/'timing.csv',
           Path('outputs_cmp/n100_ours_rw1_fixed.log')]+[Path(p) for p in load(IDX)['config'].values()]
    files += [Path(r['file']) for name in ('eval500.csv','eval2000.csv') for r in table(OUT/name)]
    files += [Path(config[100]['model']['path']).parent/'training_log.json']
    (OUT/'sources.sha256').write_text(''.join(sha(p)+'  '+str(p)+'\n' for p in files))
