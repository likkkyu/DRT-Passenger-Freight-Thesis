"""Exhaustively enumerate tiny route instances and compare both physical MILPs."""
import itertools
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'wtc_shared_decoder_20261221'))
from experiment import ROOT,CAL,read,config,replay
from scip_selective import SelectiveSCIP
from strengthened import StrengthenedSCIP,CompactSCIP
from validate_strengthened import exact,csv_save

def subset(sample,indices):
    n=len(sample['loc'])//2
    nodes=indices+[i+n for i in indices]
    out=sample.copy()
    for key in ('loc','time_windows','node_type','demand_passenger','demand_cargo'):
        out[key]=[sample[key][i] for i in nodes]
    return out

def sequences(accepted,n):
    """Enumerate all precedence-respecting orderings for one complete trip."""
    def extend(path,pending,opened):
        if not pending and not opened:
            yield path
        for i in sorted(pending):
            yield from extend(path+[i+1],pending-{i},opened|{i})
        for i in sorted(opened):
            yield from extend(path+[i+n+1],pending,opened-{i})
    yield from extend([],set(accepted),set())

def enumerate_best(sample,n,profile):
    fallback=[2*n+1]*n
    best=replay(sample,fallback,n,profile)
    actions=fallback
    tested=valid=1
    for size in range(4,n+1):
        for group in itertools.combinations(range(n),size):
            for path in sequences(group,n):
                candidate=path+[0]+[2*n+1]*(n-size)
                tested+=1
                try:
                    audit=replay(sample,candidate,n,profile)
                except AssertionError:
                    continue
                valid+=1
                if audit['objective']<best['objective']:
                    best=audit;actions=candidate
    return actions,best,tested,valid

def main(out):
    out.mkdir(parents=True,exist_ok=False)
    rows=read(CAL/'data_25.json')
    profile=config(25)['profile']
    conf=config(25)['config']
    results=[]
    # Predetermined routes from the already validated development GA result.
    for n,i in [(4,0),(5,1)]:
        rec=read(CAL/'raw/25'/f'{i}_GA.json')
        route=[]
        trips=[]
        for token in rec['best']['actions']:
            if token==0:
                trips.append(route);route=[]
            elif 1<=token<=25:
                route.append(token-1)
        selected=next(t[:n] for t in trips if len(t)>=n)
        sample=subset(rows[i]['sample'],selected)
        actions,audit,tested,valid=enumerate_best(sample,n,profile)
        for cls in (SelectiveSCIP,StrengthenedSCIP,CompactSCIP):
            engine=cls(conf,profile,vehicles=1,time_limit=40,threads=1,seed=1234,
                       verbose=False,min_completed_per_dispatch=4,feasibility_tolerance=1e-7)
            result=engine.solve(exact(sample),warm_actions=actions)
            independently=replay(sample,result['actions'],n,profile)
            assert abs(independently['objective']-audit['objective'])<.02
            assert result['status']=='optimal',result['status']
            results.append(dict(n=n,source_case=i,source_indices=str(selected),model=cls.__name__,
                                enumerated=tested,feasible=valid,served=independently['total'],
                                enumeration_cost=audit['objective'],milp_cost=result['objective'],
                                status=result['status'],solve_s=result['solve_seconds']))
            engine.model.freeProb()
            csv_save(out/'exhaustive.csv',results)
            print(results[-1],flush=True)

if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
