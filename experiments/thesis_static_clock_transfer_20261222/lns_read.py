"""Read archived LNS counts only. These files do not include final LNS routes."""
import json,hashlib,csv,sys
from pathlib import Path
D=Path(__file__).resolve().parent
R=D.parent/'shenzhen_real_road_20261112'
def main(dest):
    folder=D/dest
    assert folder.parent==D
    folder.mkdir()
    with (D/'archive_check/cases.csv').open(encoding='utf-8-sig') as f: rows=list(csv.DictReader(f))
    out=[]
    for r in rows:
        s=r['seed'];i=int(r['i'])
        f=R/f'road_native_formal_test_v1_neural_lns3s_model{s}_search1234/instance_{i:03d}.json'
        b=f.read_bytes()
        x=json.loads(b);a=x['neural'];z=x['neural_lns']
        assert x['test_index']==i and int(r['old_completed'])==a['cost']['completed']
        assert abs(float(r['old_scalar'])-a['cost']['objective'])<1e-5
        assert z['audit']['valid'] and z['audit']['completed']==z['cost']['completed']
        out.append(dict(seed=s,i=i,missing=int(r['old_missing']),raw=int(r['old_completed']),guard=int(r['new_completed']),
            old_plus_lns=z['cost']['completed'],raw_trips=int(r['old_trips']),guard_trips=int(r['new_trips']),
            lns_trips=z['cost']['vehicles'],lns_routes=int('routes' in z),seconds=z['search_seconds'],sha=hashlib.sha256(b).hexdigest()))
    with (folder/'counts.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
    for group in (out,[v for v in out if v['missing']]):
        print(len(group),{k:sum(r[k] for r in group) for k in list(out[0])[2:-2]})
    for r in out:
        if r['missing']:print(list(r.values())[:-2])
if __name__=='__main__':main(sys.argv[1])
