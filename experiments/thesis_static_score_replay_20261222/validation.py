"""Decompose archived validation means. No attempt to reconstruct missing actions."""
from probe import *
L=P.parent/'static_lineage_audit_20261221'
sys.path.insert(0,str(L))
import audit
def decompose(r,p,n,epoch,kind,seed,count):
    def get(k):return r[k+'_mean'] if kind=='eval' else r['avg_'+k]
    q=r['train_cost_mean' if kind=='eval' else 'avg_objective']
    completed,declined,pending=[round(count*get(k+'_orders')) for k in ('completed','rejected','unfulfilled')]
    check(sum([completed,declined,pending])==count*n,'partition')
    reject=575*declined/count
    lost=750*pending/count
    check(abs(reject-get('reject_penalty'))<.01 and abs(lost-get('unfulfilled_penalty'))<.01,'fee')
    ot=get('trip_overtime_penalty')
    e=get('energy_cost')/p['energy_cost_raw']
    cargo=get('cargo_delay_cost')*2.5/p['cargo_delay_cost_raw']
    pax=get('passenger_delivery_delay_cost')*2.5/p['passenger_delivery_delay_cost_raw']
    tr=3*get('vehicle_cost')/p['vehicle_cost_norm']
    business=e+tr+cargo+pax
    total=business+reject+lost+ot
    if kind=='val':check(abs(total-q)<.01,'J',n,epoch,q,total)
    return dict(n=n,kind=kind,seed=seed,epoch=epoch,count=count,completed=completed,declined=declined,pending=pending,
        J=q,reject=reject,pending_penalty=lost,overtime=ot,energy=e,freight=cargo,passenger=pax,trip=tr,
        ordinary=business,ordinary_pct=100*business/total,checkpoint_rebuilt=total,error=q-total,without_ot=total-ot,partition_pct=100*(reject+lost)/total)
def main(out):
    archive=Archive(C/'closed')
    profiles={n:archive.config(n)['profile'] for n in [100,200]}
    hashes={k:h for h,k in [s.split('  ',1) for s in (L/'sources.sha256').read_text().splitlines()]}
    result=[]
    files={}
    def get(name):
        h=sha(ROOT/name)
        check(h==hashes[name],'data',name)
        files[name]=h
        return json.loads((ROOT/name).read_bytes())
    vals=get('outputs_cmp/n100_ours_rw1_fixed/pomo_n100_optimized/training_log.json')['val']
    for r in vals:
        result.append(decompose(r,profiles[100],100,r['epoch'],'val',1234,500))
    for z in rows(L/'checkpoints.csv'):
        n,ep=int(z['n']),int(z['epoch'])
        path=ROOT/z['file']
        check(sha(path)==z['sha256'],'checkpoint')
        files[z['file']]=z['sha256']
        ck=audit.read(path)
        check(ck['normalization_profile']==profiles[n] and ck['args']['seed']==1234 and ck['args']['val_size']==500,'config')
        a=decompose(ck['results'],profiles[n],n,ep,'val',1234,500)
        b=next((v for v in result if v['n']==n and v['epoch']==ep),None)
        if b is not None:check(a==b,'logs',n,ep)
        else:result.append(a)
    for f in ('eval500.csv','eval2000.csv'):
        for z in rows(L/f):
            n=int(z['n'])
            d=get(z['file'])
            run=d['run']
            result.append(decompose(d['aggregate'],profiles[n],n,run['loaded_epoch'],'eval',run['seed'],run['num_samples']))
    table(out/'decomposition.csv',result)
    diffs=[]
    for n,first,second in [(100,10,9),(200,6,7)]:
        def val(ep):return next(v for v in result if v['n']==n and v['epoch']==ep and v['kind']=='val')
        a,b=val(first),val(second)
        fields='completed declined pending reject pending_penalty overtime energy freight passenger trip ordinary J without_ot'.split()
        d={k:a[k]-b[k] for k in fields}
        c=d['pending']/500
        without_pending=d['without_ot']-d['pending_penalty']
        diffs.append(dict(n=n,first=first,second=second,**d,break_even_penalty=-(without_pending+d['overtime'])/c,
            break_even_no_ot=-without_pending/c))
    table(out/'deltas.csv',diffs)
    files.update({str((L/f).relative_to(ROOT)):sha(L/f) for f in ('checkpoints.csv','eval500.csv','eval2000.csv','audit.py','sources.sha256')})
    (out/'inputs.json').write_text(json.dumps(files,indent=2)+'\n')
if __name__=='__main__':main(outdir(sys.argv[1]))
