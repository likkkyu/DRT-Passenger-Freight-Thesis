"""Recreate July 1 N100 constants by invoking the original calibration function in a disposable checkout."""
from source import *
def main(out):
    v='86f0593';folder=deploy(v,out)
    import problem_mcvrptw_v2 as pm
    ref=json.loads(git('show',v+':outputs/normalization_profiles/normalization_n100.json'))
    p=checkpoint(100,10)[0]['normalization_profile']
    check(ref==p)
    pm.Config.set_normalization_profile(100,dict(p))
    old=pm.MCVRPPDTWDataset
    def get(*a,**k):
        z=old(*a,**k)
        save(out/'samples.json',[identity(x) for x in z])
        return z
    pm.MCVRPPDTWDataset=get
    start=time.monotonic()
    try:
        actual=pm.calibrate_normalization(graph_size=100,num_samples=256,seed=1234,num_vehicles=17,output_path=str(out/'reconstructed.json'))
    finally:pm.MCVRPPDTWDataset=old
    r=dict(archived=p,computed=actual,delta={k:actual[k]-p[k] for k in p},seconds=time.monotonic()-start)
    save(out/'report.json',r);print(r)
if __name__=='__main__':main(fresh(sys.argv[1]))
