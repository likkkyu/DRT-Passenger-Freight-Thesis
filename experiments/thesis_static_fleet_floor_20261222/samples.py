from mirror import *
def main(out):
    os.environ['OMP_NUM_THREADS']='1'
    import torch
    torch.set_num_threads(1)
    cfg=read(ROOT/S/'summary.json')
    verify=read(D/'restore_a/original.log')
    check(verify['status']=='passed' and verify['audited_plans']==512)
    for k,h in [('cases.pt','scenario_sha256'),('rows.jsonl','rows_sha256')]:
        check(sha(ROOT/S/k)==cfg[h]==verify[h])
    data=torch.load(ROOT/S/'cases.pt',weights_only=True,map_location='cpu')['data']
    vals=[{k:s[k].tolist() for k in ('loc','depot','time_windows','node_type','demand_passenger','demand_cargo')} for s in data]
    save(out/'data.json',vals);print(len(vals),sum(sum(s['node_type'][:50]) for s in vals))
if __name__=='__main__':main(fresh(sys.argv[1]))
