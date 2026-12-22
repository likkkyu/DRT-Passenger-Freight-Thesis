from road_clock import *
import csv
def get(path):
    with path.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def main(out):
    ref=get(HERE/'road_b/root.csv')
    limits=[];diff=[]
    for j,(src,i,seed,arm,x,routes,cost,h) in enumerate(scenarios()):
        r=ref[j]
        check((src,str(i),str(seed),arm)==(r['source'],r['i'],r['seed'],r['arm']),'order')
        dist=x[('straight' if arm=='straight_fixed25' else 'road')+'_distance_matrix_km']
        mat=(dist/25 if arm.endswith('fixed25') else x['road_travel_time_matrix_hours']).tolist()
        tw=x['time_windows'].tolist()
        typ=x['node_type'].tolist()
        for q,path in enumerate(routes):
            t=max(10.,tw[path[0]-1][0]-mat[0][path[0]])
            z=t;prev=0
            pick={};nominal={}
            for o in path:
                arr=t+mat[prev][o]
                other=z+(mat[prev][o] if prev else 0)
                t=max(arr,tw[o-1][0])+.05;z=max(other,tw[o-1][0])+.05
                prev=o
                if o<=50:
                    pick[o]=t;nominal[o]=z
                elif typ[o-1]:
                    k=o-50
                    ride=(t-.05-pick[k])*60
                    mid=(arr-pick[k])*60
                    target=(other-nominal[k])*60
                    direct=mat[k][o]*60
                    over=(ride-direct-30)*60
                    a=dict(src=src,arm=arm,i=i,seed=seed,trip=q,k=k,ride=ride,direct=direct,
                        arrival=mid,root=target,excess_sec=over,root_over=float(r['root_count_excess']))
                    if over>-.01:limits.append(a)
                    if abs(ride-target)>.0001:diff.append(a)
    for name,z in [('near',limits),('diff',diff)]:
        table(out/(name+'.csv'),z)
        print(name,len(z),min(a['excess_sec'] for a in z),max(a['excess_sec'] for a in z),
              sum(a['excess_sec']>0 for a in z),sum(a['root_over']>0 for a in z))
    print([(a['i'],a['k'],a['excess_sec']) for a in limits if a['root_over']])
if __name__=='__main__':
    torch.set_num_threads(1)
    out=HERE/sys.argv[1];check(out.parent==HERE and not out.exists(),'fresh');out.mkdir()
    main(out)
