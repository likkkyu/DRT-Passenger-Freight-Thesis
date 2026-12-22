"""Read back only complete matched pairs. No calls to a network, search or GPU."""
import csv, hashlib, io, json, math, pickle, struct, sys, tarfile, zipfile
from pathlib import Path
from statistics import mean
from collections import OrderedDict
from itertools import product
from dataclasses import asdict

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'thesis_stage1_20261221'))
from stage1 import sources
from protocol import verify,sha,historical,seeds,Splits,selection,preserves_coverage,save
from model import Scenario,evaluate
from paired import contrasts

class Reader(pickle.Unpickler):
    def persistent_load(self,key):
        return key[1],key[2]

    def find_class(self,mod,name):
        return {('torch','FloatStorage'):'f',('torch','LongStorage'):'q',('torch','BoolStorage'):'?',
                ('collections','OrderedDict'):OrderedDict,('torch._utils','_rebuild_tensor_v2'):
                lambda key,offset,shape,stride,*args:(key,offset,shape,stride)}[mod,name]

def cases(path):
    keys=('depot','loc','node_type','time_windows','demand_passenger','demand_cargo')
    with zipfile.ZipFile(path) as z:
        assert z.read('samples/byteorder')==b'little'
        meta=Reader(io.BytesIO(z.read('samples/data.pkl'))).load()
        def field(t):
            (fmt,k),off,shape,stride=t
            size=struct.calcsize('<'+fmt)
            data=z.read('samples/data/'+k)
            def item(p):
                return struct.unpack_from('<'+fmt,data,(off+sum(i*j for i,j in zip(p,stride)))*size)[0]
            if len(shape)==1:
                return [item([i]) for i in range(shape[0])]
            assert len(shape)==2
            return [[item((i,j)) for j in range(shape[1])] for i in range(shape[0])]
        return [{k:field(row[k]) for k in keys} for row in meta]

def csv_out(p,rows):
    with p.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def run(tag,final=False):
    verify()
    path=HERE/f'snapshot_{tag}.tar.gz'
    out=HERE/tag
    raw,means,deltas=[],[],[]
    evidence=dict(snapshot_sha256=sha(path),scales={})
    with tarfile.open(path) as z:
        def load(k):
            return json.load(z.extractfile('pairs/'+k+'.json'))
        meta=load('protocol')
        assert meta['program']==sha(HERE/'compare_idle.py') and meta['development']==713020003
        assert meta['cases']==32 and meta['scheduler']=='SCHED_IDLE'
        for n,ep,other in [(100,10,9),(200,6,7)]:
            key=f'n{n}/'
            m=load(key+'manifest')
            assert m['sources']==sources() and m['seeds']['development']==713020003
            spec=Scenario(n,(n+5)//6,tie='ontime')
            assert m['scenario']==json.loads(json.dumps(asdict(spec)))
            p=HERE/f'n{n}_samples.pt'
            assert sha(p)==load(key+'inputs')['sha']
            data=cases(p)
            ids=Splits(seeds(1)).add('development',data)
            assert ids==load(key+'splits')['development'] and len(ids)==32
            for e in [ep,other]:
                assert historical(n,e)==load(key+f'source_{e}')
            labels=[f'e{ep}',f'e{other}']
            def files(label,i):
                return f'{key}{label}_{i:02d}'
            def exists(label,i):
                return 'pairs/'+files(label,i)+'.json' in z.getnames()
            indexes=[i for i in range(32) if all(exists(label,i) for label in labels)]
            assert indexes and indexes==list(range(len(indexes)))
            if final:
                assert len(indexes)==32
            if all(exists(k,i) for i in range(32) for k in ['NN','TW']):
                labels.extend(['NN','TW'])
            table={}
            totals={}
            fields=['pax','cargo','total','cargo_ontime','cargo_late','trips','km','energy_kwh','cargo_late_min']
            for label in labels:
                rows=[]
                for i in indexes:
                    recorded,=load(files(label,i))['rows']
                    assert recorded['id']==ids[i] and recorded['scorer']=='native+referee'
                    check=evaluate(data[i],recorded['actions'],spec)
                    for k,v in check.items():
                        if isinstance(v,float):
                            assert math.isclose(recorded[k],v,abs_tol=1.e-7),k
                        else:
                            assert recorded[k]==json.loads(json.dumps(v)),k
                    recorded['total']=recorded['pax']+recorded['cargo']
                    rows.append(recorded)
                    raw.append(dict(n=n,i=i,model=label,case=ids[i],
                                    **{k:recorded[k] for k in fields},
                                    pax_requests=recorded['pax']+recorded['pax_rejected'],
                                    cargo_requests=recorded['cargo']+recorded['cargo_rejected']))
                selection(rows,ids[:len(indexes)],'total')
                table[label]=rows
                sums={k:sum(r[k] for r in rows) for k in fields}
                totals[label]=sums
                pn=sum(r['pax']+r['pax_rejected'] for r in rows)
                cn=n*len(rows)-pn
                stats=dict(n=n,model=label,cases=len(rows),completed=sums['total'],
                    service_pct=100*sums['total']/(pn+cn),pax_completed=sums['pax'],pax_requests=pn,
                    cargo_completed=sums['cargo'],cargo_requests=cn,ontime_cargo=sums['cargo_ontime'],
                    cargo_ontime_pct_of_requests=100*sums['cargo_ontime']/cn,
                    trips_total=sums['trips'],**{f'avg_{k}':sums[k]/len(rows) for k in fields})
                means.append(stats)
                print(n,label,len(rows),stats['service_pct'],[sums[k] for k in fields[:6]])
            if len(indexes)>=2:
                for k in labels[1:]:
                    change=contrasts(table[k],table[labels[0]])
                    for f,vals in change.items():
                        deltas.append(dict(n=n,alt=k,ref=labels[0],cases=len(indexes),field=f,**vals))
                    if len(indexes)==32 and 'pairs/'+key+'paired.json' in z.getnames():
                        assert change==load(key+'paired')['comparisons'][k]['deltas']
            base,alt=labels[:2]
            pax_lost=sum(len(set(b['ride_minutes'])-set(a['ride_minutes'])) for b,a in zip(table[base],table[alt]))
            pax_gained=sum(len(set(a['ride_minutes'])-set(b['ride_minutes'])) for b,a in zip(table[base],table[alt]))
            evidence['scales'][n]=dict(ref=base,alt=alt,cases=len(indexes),sample_sha256=sha(p),
                      passes_aggregate_gate=preserves_coverage(totals[base],totals[alt]),
                      passenger_ids_lost=pax_lost,passenger_ids_gained=pax_gained)
    out.mkdir(exist_ok=False)
    csv_out(out/'summary.csv',means)
    csv_out(out/'routes.csv',raw)
    if deltas:
        csv_out(out/'deltas.csv',deltas)
    save(out/'audit.json',evidence)

if __name__=='__main__':
    run(sys.argv[1], '--full' in sys.argv)
