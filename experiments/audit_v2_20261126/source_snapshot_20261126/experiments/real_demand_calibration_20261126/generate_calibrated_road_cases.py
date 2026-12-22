"""Generate semi-synthetic Shenzhen cases from anonymous coarse observed-demand aggregates."""
import argparse,hashlib,json,random,sys
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
import networkx as nx
from scipy.sparse.csgraph import dijkstra
import torch

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];ROAD=ROOT/'experiments/shenzhen_real_road_20261112'
sys.path.insert(0,str(ROAD));sys.path.insert(0,str(ROOT/'experiments/audit_v2_20261126'))
from road_network import load_overpass
from validated_audit import validate_sample
import extract_shenzhen_od_aggregates as ext


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main(args):
    torch.set_num_threads(1)
    base_path=ROAD/'road_native_formal_test_v1_seed2026111401_n128.pt';graph_path=ROAD/'data/futian_luohu_current.json';lock=ROAD/'road_native_model_lock_v1.json'
    base_manifest=json.loads(base_path.with_suffix('.json').read_text());assert sha(base_path)==base_manifest['sha256'] and sha(lock)==base_manifest['model_lock_sha256'] and sha(graph_path)==base_manifest['graph_sha256']
    assert sha(ext.SOURCE)==json.loads((HERE/'shenzhen_od_summary.json').read_text())['sha256']
    data=torch.load(base_path,map_location='cpu',weights_only=True)['data']
    groups,_=ext.read();trips,_=ext.extract(groups,120);primary,summary=ext.describe(trips,0);assert len(primary)==344
    ext.GRID=.03; od=Counter((ext.grid(t[1]),ext.grid(t[2])) for t in primary)
    aggregate={pair:c for pair,c in sorted(od.items()) if c>=5};time_counts=summary['pickup_halfhour_counts']
    graph=load_overpass(graph_path);nodes=sorted(graph.nodes());idx={node:i for i,node in enumerate(nodes)}
    coords=np.array([[graph.nodes[n]['lon'],graph.nodes[n]['lat']] for n in nodes]);cells=defaultdict(list)
    w,s,e,n=ext.BBOX
    for i,node in enumerate(nodes):
        lon,lat=coords[i]
        if w<=lon<=e and s<=lat<=n:cells[ext.grid((0,lon,lat))].append(node)
    assert all(cells[a] and cells[b] for a,b in aggregate)
    adjacency=nx.to_scipy_sparse_array(graph,nodelist=nodes,weight='length_km',format='csr',dtype=float)
    # scipy csgraph wants C-int indices; safe because graph is small.
    adjacency.indices=adjacency.indices.astype(np.int32);adjacency.indptr=adjacency.indptr.astype(np.int32)
    policy=json.loads((ROAD/'formal_p1_v1/plan.json').read_text());cfg=policy['physical_config']; speed=cfg['VEHICLE_SPEED'];serv=cfg['SERVICE_TIME']
    outputs=[];metadata=[]; selected_ids=[0,1] if args.pilot else sorted(random.Random(2026112609).sample(range(2,128),32))
    if args.output.exists():raise FileExistsError(args.output)
    for case_idx,i in enumerate(selected_ids):
        rng=random.Random((2026112611 if args.pilot else 2026112612)*1000003+i)
        old=data[i]; sample={k:v.clone() for k,v in old.items()}; terminals=sample['road_node_ids'].tolist();types=sample['node_type'][:50].tolist();used={terminals[0], *[terminals[j+1] for j in range(50) if types[j]==0], *[terminals[j+51] for j in range(50) if types[j]==0]}
        desired={}; pair_counts=Counter()
        for j,t in enumerate(types):
            if not t:continue
            o,d=rng.choices(list(aggregate),weights=list(aggregate.values()),k=1)[0]
            # Independently sample artificial nodes within aggregate cells, not real passenger endpoints.
            pickup=rng.choice([v for v in cells[o] if v not in used]);used.add(pickup)
            dest=rng.choice([v for v in cells[d] if v not in used]);used.add(dest)
            terminals[j+1]=pickup;terminals[j+51]=dest;pair_counts[(o,d)]+=1
            half=rng.choices(range(12),weights=time_counts,k=1)[0];desired[j]=10+.5*half+rng.random()*.5
        terminal_ix=[idx[v] for v in terminals];dist=dijkstra(adjacency,directed=True,indices=terminal_ix)[:,terminal_ix];assert np.isfinite(dist).all() and len(set(terminals))==101
        xy=coords[terminal_ix];norm=(xy-[w,s])/[e-w,n-s]
        sample.update(road_node_ids=torch.tensor(terminals),road_lonlat=torch.tensor(xy,dtype=torch.float64),depot=torch.tensor(norm[0],dtype=torch.float32),loc=torch.tensor(norm[1:],dtype=torch.float32),road_distance_matrix_km=torch.tensor(dist,dtype=torch.float32),road_travel_time_matrix_hours=torch.tensor(dist/speed,dtype=torch.float32))
        # Passenger pickup time is a synthetic preferred midpoint, not an observed release or requested window.
        # Fixed 1 h window clipped to operating bounds. Cargo windows unchanged from base case.
        windows=sample['time_windows'];passenger_distance=[]
        for j,preferred in desired.items():
            start=max(10.,min(15.,preferred-.5));end=start+1.;direct=dist[j+1,j+51]/speed
            earliest=min(16.,start+serv+direct);latest=min(16.,end+serv+direct+1.)
            windows[j]=torch.tensor([start,end]);windows[j+50]=torch.tensor([earliest,max(earliest,latest)])
            passenger_distance.append(dist[j+1,j+51])
        validate_sample(sample,road=True);outputs.append(sample);metadata.append({'instance':case_idx,'base_instance':i,'passenger_count':len(desired),'passenger_road_distance_mean':float(np.mean(passenger_distance)),'passenger_road_distance_max':float(np.max(passenger_distance))})
        print('generated',case_idx+1,'/',len(selected_ids),flush=True)
    args.output.mkdir(parents=True,exist_ok=False);path=args.output/'cases.pt';torch.save({'meta':{'purpose':'aggregate_proxy_semisynthetic','pilot':args.pilot},'data':outputs},path)
    manifest={'status':'prepared','pilot':args.pilot,'scope':'anonymous aggregate-derived passenger OD/time marginals; synthetic road nodes, cargo, party size, time windows and releases; date and source coordinate datum unverified; no actual request replay','seed':2026112611 if args.pilot else 2026112612,'base_indices':selected_ids,'n':len(outputs),'source_sha256':sha(ext.SOURCE),'graph_sha256':sha(graph_path),'base_pool_sha256':sha(base_path),'model_lock_sha256':sha(lock),'case_sha256':sha(path),'generator_sha256':sha(Path(__file__)),'observed_proxy_trips':len(primary),'grid_degrees':ext.GRID,'retained_aggregate_od_pairs':len(aggregate),'retained_od_trips':sum(aggregate.values()),'pickup_halfhour_counts':time_counts,'od_aggregation_threshold':5,'unmapped_pairs':0,'cases':metadata}
    (args.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--pilot',action='store_true');p.add_argument('--output',type=Path,required=True);main(p.parse_args())
