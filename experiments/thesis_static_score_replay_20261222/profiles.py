"""Match recorded mean scores against explicitly identified denominator sets."""
from probe import *
from collections import Counter
L=P.parent/'static_lineage_audit_20261221'
OTHER=ROOT/'artifacts/cloud_recovery_20261031/raw/project-vrp-v6-4-main/outputs/normalization_profiles/normalization_n200.json'
def candidates(n):
    unit={k:1. for k in ['energy_cost_raw','passenger_delivery_delay_cost_raw','cargo_delay_cost_raw','vehicle_cost_norm']}
    p=Archive(C/'closed').config(n)['profile']
    opts={'frozen':p,'ones':unit}
    if n==200:opts['alt256']=json.loads(OTHER.read_bytes())
    return opts
def rebuild(x,profile):
    def get(k):return x[k+'_mean']
    pen=sum(get(k+'_penalty') for k in ('reject','unfulfilled','trip_overtime'))
    e=get('energy_cost')
    pax=get('passenger_delivery_delay_cost')
    cargo=get('cargo_delay_cost')
    vehicle=get('vehicle_cost')
    raw=pen+e+pax+cargo+vehicle
    return (pen+e/profile['energy_cost_raw']+2.5*pax/profile['passenger_delivery_delay_cost_raw']+
            2.5*cargo/profile['cargo_delay_cost_raw']+3*vehicle/profile['vehicle_cost_norm']),raw
def main(out):
    result=[]
    tags={r['file'] for f in ('eval500.csv','eval2000.csv') for r in rows(L/f)}
    h={n:candidates(n) for n in [25,50,100,200]}
    for file in sorted((ROOT/'outputs_cmp').rglob('*.json')):
        if file.stat().st_size>5000000:continue
        d=json.loads(file.read_bytes())
        if not isinstance(d,dict) or type(d.get('aggregate'))!=dict or 'train_cost_mean' not in d['aggregate']:continue
        r=d['run']
        n=r['graph_size']
        a=d['aggregate']
        name=str(file.relative_to(ROOT))
        j=a['train_cost_mean']
        base=dict(file=name,sha256=sha(file),selected_archive=int(name in tags),n=n,
                  epoch=r.get('loaded_epoch'),seed=r['seed'],count=r['num_samples'],recorded=j)
        fits=[]
        for k in ('frozen','ones','alt256'):
            if k not in h[n]:
                base[k]=base[k+'_residual']=''
                continue
            est,raw=rebuild(a,h[n][k])
            base[k]=est
            base[k+'_residual']=j-est
            if abs(j-est)<.001:fits.append(k)
        result.append(dict(**base,match=fits[0] if len(fits)==1 else ('ambiguous' if fits else 'none'),
                           raw_error=a['total_cost_raw_mean']-raw))
    table(out/'profiles.csv',result)
    (out/'candidates.json').write_text(json.dumps(dict(options=h,other_path=str(OTHER.relative_to(ROOT)),other_sha256=sha(OTHER)),indent=2)+'\n')
    print(Counter((r['n'],r['selected_archive'],r['match']) for r in result))
    print('raw max',max(abs(r['raw_error']) for r in result))
    for r in result:
        if r['selected_archive'] or r['match'] in ('none','ambiguous'):
            print(r['file'],r['match'],r.get(r['match']+'_residual'))
if __name__=='__main__':main(outdir(sys.argv[1]))
