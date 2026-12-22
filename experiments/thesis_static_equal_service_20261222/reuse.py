"""How many old decisions can be reused if the cargo contract is changed?
Keep each historical final choice for every original trip, including previous
fallbacks. Apply the same strict extra-trip optimizer. No new inference."""
from guarded import *
from report import collect
from verify_schedules import validate

def evaluate_old(s,b,limits,cover,ref,r,add,cache,upper,fixed,shift):
    paths=tuple(map(tuple,r['routes'][:s.k]))
    key=paths,fixed,shift
    if key not in cache:
        onboard=set().union(*(ids(z)&s.goods for z in paths))
        km=sum(distance(s.e,z) for z in paths)
        status='ok'
        rows=None
        if not onboard<=limits.keys():
            status='outside_contract'
        elif not schedule(s,paths,shift,fixed,True):
            status='passenger_or_chain'
        else:
            remaining=mask(limits.keys()-onboard)
            limit=ref['extra']
            for k in range((remaining.bit_count()+cover.maxn-1)//cover.maxn,min(remaining.bit_count()//4,limit)+1):
                sol=cover.solve(remaining,k)
                if sol is not None and km+sol[0]<=ref['km']+1e-8:
                    extra=tuple(cover.bank[z][1] for z in sol[1])
                    states={mask(onboard):(km,paths)}
                    rows=normalize(s,record(s,limits,'shared',fixed,shift,paths,extra,states))
                    validate(s,dict(b,limits={str(k):v for k,v in limits.items()}),json.loads(json.dumps(rows)),add)
                    check((rows['extra'],-rows['shared'])>=(upper['extra'],-upper['shared']),'exceeds bound')
                    break
            if rows is None:status='cargo_or_km'
        z=rows or ref
        cache[key]=dict(status=status,shared=z['shared'],added=z['extra'],saved=ref['extra']-z['extra'],
                  offered=len(onboard),util=z['util'],diff_km=z['km']-ref['km'],possible=ref['extra']-upper['extra'],
                  routes=rows if rows else None)
    return cache[key]

def run(out):
    files=list(outcomes())
    diag=read(OLD/'sensitivity_a/plans.json')
    bounds=collect('guard_a')
    details=[]
    with (out/'options.jsonl').open('x') as f:
        for s,r,_ in inputs():
            i=s.i
            ref=bounds[i,'separate',1,0]
            add=additions(s,files,diag,'expanded')+r['cargo']
            limits,c=tighter(s,ref,add)
            cache={}
            for fixed in (1,0):
                for l in (0,5):
                    upper=bounds[i,'shared',fixed,l]
                    for seed,file in zip(SEEDS,files):
                        for arm,a in file[i].items():
                            result=evaluate_old(s,r,limits,c,ref,a,add,cache,upper,fixed,l)
                            item=dict(i=i,seed=seed,method=arm,fixed=fixed,limit=l,previous_ref=a['ref'],
                                **{k:v for k,v in result.items() if k!='routes'})
                            details.append(item)
                            if result['routes'] and result['saved']>0:
                                print(json.dumps(dict(**item,witness=result['routes']),separators=(',',':')),file=f)
            if i%8==7:print(i,flush=True)
            time.sleep(.45)
    table(out/'records.csv',details)
    summary=[]
    for fixed,limit,arm in sorted({(r['fixed'],r['limit'],r['method']) for r in details}):
        q=[r for r in details if (r['fixed'],r['limit'],r['method'])==(fixed,limit,arm)]
        counts={k:sum(v['status']==k for v in q) for k in ('ok','outside_contract','passenger_or_chain','cargo_or_km')}
        check(sum(counts.values())==len(q)==192,'partition')
        summary.append(dict(fixed=fixed,limit=limit,method=arm,**counts,saved=sum(v['saved'] for v in q),
            scenes_with_saving=len(set(v['i'] for v in q if v['saved']>0)),possible=sum(v['possible'] for v in q),
            mean_shared=sum(v['shared'] for v in q)/192,mean_util=sum(v['util'] for v in q)/192,
            saved_without_previous_fallback=sum(v['saved'] for v in q if not v['previous_ref'])))
    table(out/'summary.csv',summary)

if __name__=='__main__':
    run(outdir(sys.argv[1]))
