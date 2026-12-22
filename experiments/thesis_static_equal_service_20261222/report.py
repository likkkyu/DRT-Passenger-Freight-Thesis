"""Summarize paired cases. One scenario contributes once to each condition."""
from common import *
from statistics import fmean

def rows(path):
    with path.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

def collect(name):
    d=P/name
    joined={}
    vals=rows(d/'independent.csv')
    data=list(map(json.loads,(d/'paths.jsonl').read_text().splitlines()))
    check(len(vals)==len(data)==640,'count')
    for v,r in zip(vals,data):
        k=(r['i'],r['mode'],r['fixed'],r['limit'])
        check(k==(int(v['i']),v['mode'],int(v['fixed']),int(v['limit'])) and k not in joined,'key')
        joined[k]=dict(**r,**{j:float(x) for j,x in v.items() if j not in r})
    return joined

def summarize(name,out):
    data=collect(name)
    details=[]
    summary=[]
    for mode,f,l in [('raw',1,0),('separate',1,0)]+[('shared',f,l) for f in [1,0] for l in [0,3,5,10]]:
        group=[]
        for i in range(64):
            v=data[i,mode,f,l]
            b=data[i,'separate',1,0]
            values=dict(i=i,mode=mode,fixed=f,limit=l,**{key:v[key] for key in
                ('shared','max_shared','util','co','work','direct_util','served','ontime','late_min','extra','peak','km','orig_km','extra_km','shifted')})
            for key in ('km','orig_km','extra_km','extra','peak','ontime','late_min'):
                values['diff_'+key]=v[key]-b[key]
            values['saves']=b['extra']-v['extra']
            group.append(values)
            details.append(values)
        sums={k:sum(r[k] for r in group) for k in ('extra','peak','shared','max_shared','served','ontime','late_min','km','saves','diff_km','diff_orig_km','diff_extra_km','diff_late_min','shifted')}
        means={'mean_'+k:fmean(r[k] for r in group) for k in ('util','co','direct_util','work','km','diff_km')}
        add=dict(any_shared=sum(r['shared']>0 for r in group),save_cases=sum(r['saves']>0 for r in group),
            fewer_peak=sum(r['diff_peak']<0 for r in group),more_peak=sum(r['diff_peak']>0 for r in group),
            fewer_km=sum(r['diff_km']<-1e-6 for r in group),more_km=sum(r['diff_km']>1e-6 for r in group),
            fewer_punctual=sum(r['diff_ontime']<0 for r in group),more_punctual=sum(r['diff_ontime']>0 for r in group),
            saved_ids=' '.join(str(r['i']) for r in group if r['saves']>0))
        summary.append(dict(mode=mode,fixed=f,limit=l,**sums,**means,**add))
        print(name,mode,f,l,sums['extra'],sums['shared'],sums['ontime'],round(means['mean_util'],3),
              round(means['mean_diff_km'],3),add['saved_ids'])
    table(out/(name+'_details.csv'),details)
    table(out/(name+'_summary.csv'),summary)
    return data

def main(out,names):
    data=[summarize(n,out) for n in names]
    # Expansion must not exclude a previously available trip count.
    for a,b in zip(data,data[1:]):
        for k,v in a.items():
            y=b[k]
            check((y['extra'],-y['shared'],-y['work'],round(y['km'],6))<=
                  (v['extra'],-v['shared'],-v['work'],round(v['km'],6)),'nested',k)
if __name__=='__main__':
    main(outdir(sys.argv[1]),sys.argv[2:])
