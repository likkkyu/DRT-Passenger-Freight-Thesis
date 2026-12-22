from simulate import *
def check(job):
    i,rep,r=job
    for arm in ('A2','A3','B2','B3'):
        a=simulate(i,rep,arm,reserve=r,fast=True)
        b=simulate(i,rep,arm,reserve=r,fast=False)
        for key in b:assert a[key]==b[key],(job,arm,key)
    return job
if __name__=='__main__':
    with Pool(3) as pool:
        for x in pool.imap_unordered(check,[(r['scene'],0,0) for r in scenes]+[(r['scene'],2,10) for r in scenes[:6]]):print(x,flush=True)
