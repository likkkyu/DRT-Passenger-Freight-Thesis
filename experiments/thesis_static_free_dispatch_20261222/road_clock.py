"""Match stored Shenzhen road routes to their physical delay charges and counterfactual depot clock."""
from first_clock import *
from probe import cargo_fee
import json
from collections import defaultdict
ROAD=HERE.parent/'shenzhen_real_road_20261112'
P1=ROAD/'formal_p1_v1'
def read(f):return json.loads(f.read_text())
def scenarios():
    f=P1/'road_cases.pt'
    check(sha(f)==read(P1/'plan.json')['road_cases_sha256'],'P1')
    a=torch.load(f,map_location='cpu',weights_only=True)['data']
    seedrows={}
    for seed in (1234,4321,8765):
        h=P1/'neural_transfer_v1'/f'learned_{seed}.json'
        seedrows[seed]=({r['instance']:r for r in read(h)['rows']},h)
    for i,x in enumerate(a):
        h=P1/'controls_v1'/f'instance_{i:03d}.json'
        d=read(h)
        check(d['instance']==i,'id')
        for arm,r in d['arms'].items():
            yield 'P1',i,0,arm,x,r['lns_routes'],r['lns_cost'],h
        for seed,(z,h) in seedrows.items():
            r=z[i]
            yield 'transfer',i,seed,'road_fixed25',x,r['road_routes_after_repair'],r['road_cost_after_repair'],h
    f=ROAD/'road_native_formal_test_v1_seed2026111401_n128.pt'
    check(sha(f)==read(f.with_suffix('.json'))['sha256'],'native')
    a=torch.load(f,map_location='cpu',weights_only=True)['data']
    for seed in (1234,4321,8765):
        base=ROAD/f'road_native_formal_test_v1_neural_lns3s_model{seed}_search1234'
        check(sha(f)==read(base/'report.json')['test_pool_sha256'],'native arm')
        for i,x in enumerate(a):
            h=base/f'instance_{i:03d}.json'
            d=read(h)
            check(d['test_index']==i,'native id')
            yield 'native',i,seed,'native_matrix',x,d['neural']['routes'],d['neural']['cost'],h
def run(out):
    logs=[];groups=defaultdict(list)
    for src,i,seed,arm,x,routes,cost,h in scenarios():
        dist=x[('straight' if arm=='straight_fixed25' else 'road')+'_distance_matrix_km']
        mat=(dist/25 if arm.endswith('fixed25') else x['road_travel_time_matrix_hours']).tolist()
        tw=x['time_windows'].tolist()
        typ=x['node_type'].tolist()
        km=dist.tolist()
        def clock(path,root):
            a=path[0]
            t=max(10,tw[a-1][0]-mat[0][a])
            prev=0;cd=pd=0.;late=0;dist0=0.
            for o in path:
                if prev or not root:t+=mat[prev][o]
                dist0+=km[prev][o]
                t=max(t,tw[o-1][0])
                if o>50:
                    v=max(0,t-tw[o-1][1])*60
                    if typ[o-1]:pd+=v
                    else:cd+=v;late+=v>1e-5
                t+=.05;prev=o
            return cd,pd,late,dist0+km[prev][0]
        slack={k:(tw[k-1][0]-10-mat[0][k])*60 for k in range(1,51)}
        diff=[max(0,-slack[p[0]]) for p in routes]
        c,p,l,d=[sum(col) for col in zip(*(clock(z,False) for z in routes))]
        o,q,m,_=[sum(col) for col in zip(*(clock(z,True) for z in routes))]
        check(abs(d-cost['distance'])<.001 and abs(cargo_fee(c)-cost['cargo_delay_cost'])<.001,'reference',src,i,arm,d,cost['distance'],cargo_fee(c),cost['cargo_delay_cost'])
        check(min(c-o,p-q)>=-1e-6 and len(routes)==cost['vehicles'],'compare')
        row=dict(src=src,arm=arm,i=i,seed=seed,early=sum(a< -1e-5 for a in slack.values()),trips=len(routes),
            affected=sum(a>1e-5 for a in diff),max_early=max(diff),affected_run=int(max(diff)>1e-5),
            late_diff=int(c-o>1e-5),late=c,root_formula=o,under_min=c-o,missed_late=l-m,passenger_under=p-q,
            file_sha=sha(h))
        logs.append(row);groups[src,arm].append(row)
    check(len(logs)==576,'scope')
    table(out/'runs.csv',logs)
    stats=[]
    for (src,arm),v in groups.items():
        row=dict(src=src,arm=arm,n=len(v),scenes=len(set(a['i'] for a in v)),
            **{k:sum(a[k] for a in v) for k in 'trips affected affected_run late_diff late root_formula under_min missed_late passenger_under'.split()},
            max_early=max(a['max_early'] for a in v))
        stats.append(row)
        print(row,flush=True)
    table(out/'summary.csv',stats)
if __name__=='__main__':
    torch.set_num_threads(1)
    out=HERE/sys.argv[1];check(out.parent==HERE and not out.exists(),'fresh');out.mkdir()
    run(out)
