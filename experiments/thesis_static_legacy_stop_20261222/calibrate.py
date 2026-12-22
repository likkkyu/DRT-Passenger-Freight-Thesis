"""Recreate the actual model denominators using archived code and compare SHA-256 per scene."""
from source import *
def main(out,v,n):
    folder=deploy(v,out)
    import problem_mcvrptw_v2 as pm
    p=pm.Config
    a,h=checkpoint(n,6 if n==200 else 10)
    cfg=a['normalization_profile']
    args=a['args']
    check(cfg['seed']==args['seed']==1234 and args['val_size']==500 and args['enable_rideshare_curriculum']==False)
    p.set_normalization_profile(n,dict(cfg))
    t=time.monotonic()
    old=pm.MCVRPPDTWDataset
    digests={}
    def monitor(*a,**kw):
        d=old(*a,**kw)
        digests['calibration']=[identity(x) for x in d]
        return d
    pm.MCVRPPDTWDataset=monitor
    try:
        ref=pm.calibrate_normalization(graph_size=n,num_samples=cfg['num_samples'],seed=cfg['seed'],num_vehicles=cfg['num_vehicles'],output_path=str(out/'reconstructed.json'))
    finally:pm.MCVRPPDTWDataset=old
    print('calibration',cfg,ref,round(time.monotonic()-t,2),flush=True)
    for key,seed,size in [('valid',1234,500),('train1',2234,1024)]:
        d=old(num_samples=size,graph_size=n,seed=seed)
        digests[key]=[identity(x) for x in d];del d
        print(key,len(digests[key]),time.monotonic()-t,flush=True)
    a,b,c=digests.values()
    outdata=dict(n=n,archived=cfg,computed=ref,delta={k:ref[k]-cfg[k] for k in cfg},n_match=len(set(a)&set(b)),
        same_prefix=a==b[:len(a)],train1_val=len(set(b)&set(c)),train1_cal=len(set(a)&set(c)),seconds=time.monotonic()-t,sha=h)
    save(out/'samples.json',digests);save(out/'report.json',outdata);print(outdata)
if __name__=='__main__':main(fresh(sys.argv[1]),sys.argv[2],int(sys.argv[3]))
