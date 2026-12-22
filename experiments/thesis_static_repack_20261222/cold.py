from generate import *
def solve(exe,n,seed,k,steps,params,rr):
    ids=sorted(a for r in rr for a in r if a<=n)
    if len(ids)<k*4 or k<1:return dict(seed=seed,k=k,steps=0,skipped=True,secs=0,calls=0,paths=[],found=[],when=-1)
    assert len(rr)==1 and k>1 and all(len(r)>=8 for r in rr)
    seq=[n,seed,len(ids),k,steps,*ids,*params,len(rr)]
    for r in rr:seq.extend([len(r),*r])
    text=' '.join(map(str,seq))+'\n';t=time.monotonic()
    v=iter(subprocess.run([str(exe)],text=True,input=text,capture_output=True,check=True).stdout.split())
    secs=time.monotonic()-t
    def take():return int(next(v))
    def group():return [[take()for j in range(take())]for _ in range(take())]
    calls,when,cost,miss=take(),take(),float(next(v)),take()
    found=group();paths=group();assert next(v,None)is None
    assert (not found and when<0)or(len(found)==k and sorted(a for r in found for a in r if a<=n)==ids)
    return dict(seed=seed,k=k,steps=steps,secs=secs,skipped=False,calls=calls,when=when,miss=miss,cost=cost,found=found,paths=paths)
