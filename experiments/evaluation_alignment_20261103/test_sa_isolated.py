import random,json,copy,hashlib
from collections import Counter
from pathlib import Path
from sa_isolated import FixedTwoOptSA,TracedSA,source

def bag(routes):return Counter(x for route in routes for x in route)
def make(cls,seed):return cls(iterations=20,initial_temperature=50,cooling_rate=.995,num_vehicles=5,seed=seed,scoring_mode='objective')
def main():
    total=0
    shapes=[[],[[]],[[0]],[[0],[1,2],[3]],[[0],[],[1,2,3],[4]],[[0,1],[2,3],[4,5]]]
    for seed in range(100):
        rng=random.Random(seed);ids=list(range(rng.randrange(1,31)));rng.shuffle(ids);routes=[[] for _ in range(5)]
        for x in ids:routes[rng.randrange(5)].append(x)
        for before in shapes+[routes]:
            original=copy.deepcopy(before);after=make(FixedTwoOptSA,seed).two_opt(before)
            assert before==original and bag(after)==bag(before) and len(after)==len(before)
            for i,route in enumerate(before):
                if len(route)<=1:assert after[i]==route
            total+=1
    before=[[0],[1,2],[3]];legacy=make(TracedSA,0).two_opt(before);fixed=make(FixedTwoOptSA,0).two_opt(before)
    assert bag(legacy)!=bag(before) and bag(fixed)==bag(before)
    assert FixedTwoOptSA.solve is TracedSA.solve and FixedTwoOptSA._search_objective is TracedSA._search_objective
    for mode in ['pax_lex','objective']:
        a=make(TracedSA,7);b=make(FixedTwoOptSA,7);a.scoring_mode=b.scoring_mode=mode
        info={'hard_violation_count':0,'passenger_delivery_delay_minutes':2,'raw_total_cost':200}
        assert a._search_objective(info,100)==b._search_objective(info,100)
        assert a._search_objective(info,100)==(100 if mode=='objective' else 2000200)
    a=make(TracedSA,7)
    a.scoring_mode='pax_lex'
    first={'hard_violation_count':0,'passenger_delivery_delay_minutes':0,'raw_total_cost':300}
    second={'hard_violation_count':0,'passenger_delivery_delay_minutes':1,'raw_total_cost':100}
    assert a._search_objective(first,300)<a._search_objective(second,100)
    a.scoring_mode='objective'
    assert a._search_objective(first,300)>a._search_objective(second,100)
    p=Path(__file__).resolve().parent
    source_checks={r['path']:hashlib.sha256((p.parent.parent/r['path']).read_bytes()).hexdigest()==r['sha256'] for r in json.loads((p/'SOURCE_MANIFEST.json').read_text()) if r['path'] in ('sa_mcvrppdtw.py','ga_mcvrppdtw.py','baseline_utils.py')}
    assert len(source_checks)==3 and all(source_checks.values())
    report={'status':'passed','invariant_cases':total,'legacy_minimal_output':legacy,'fixed_minimal_output':fixed,'source_root_unchanged':True,'search_and_scoring_inherited':True}
    report.update(source_checks=source_checks,scoring_values_and_conflicting_ranking_verified=True)
    (p/'SA_OPERATOR_TEST.json').write_text(json.dumps(report,indent=2));print(report)
if __name__=='__main__':main()
