"""Only the single newly complete scenario, using the original scripts in an isolated process."""
from locked import *
from source import Inputs, F
import review, guards, timely, locked, cover, split_times, transfer
class Last:
    def __init__(self):
        self.inv=Inputs(D/'full_a/inputs.json')
        self.profiles=Source().profiles
    def cases(self):
        f=F/'n200.jsonl.gz'
        self.inv.verify(f)
        with gzip.open(f,'rt')as stream:
            a,=[v for v in map(json.loads,stream) if v['i']==52]
        plans={}
        for p in self.inv.lock:
            path=ROOT/p
            if path.parent.name!='200' or not path.name.startswith('052_') or path.parent.parent.name!='raw':continue
            b=self.inv.read(path)
            assert b['scenario']==digest(a['sample']) and b['i']==52 and b['n']==200
            key=b['method'],b['repeat']
            assert key not in plans
            plans[key]=b['best']
        assert len(plans)==11
        yield 'formal',200,52,a['sample'],dict(sorted(plans.items()))
def validate():
    def index(d):
        r=rows(d/'runs.csv')
        a={(v['n'],v['i'],v['method'],v['repeat']):v for v in r}
        assert len(a)==len(r)
        return a
    old=index(SRC);new=index(D/'full_a')
    assert len(new)==8800 and new.keys()-old.keys()=={('200','52','SA','4')}
    for k,v in old.items():assert v==new[k],k
    h=json.loads((D/'full_a/inputs.json').read_text())
    for key,v in json.loads((SRC/'inputs.json').read_text()).items():
        if key in h:assert h[key]==v
        elif 'exception_052/' in key and key.endswith('.json'):assert h[key.replace('1222_1447','1222_1556')]==v
        else:assert 'scip_long_1221/' in key
    print('8800 unique, 8799 unchanged and 052 SA repeat 4 verified')
def run(out,lib):
    validate()
    # Route imports use separate module-level paths. Override these for this process only.
    for module in [review,guards,timely,locked,cover,split_times,transfer]:
        module.Source=Last
        module.D=out
    transfer.PREV=out
    def new(s):
        p=out/s;p.mkdir();return p
    review.main(new('run_b'),lib)
    guards.main(new('more_a'),lib)
    timely.main(new('types_c'))
    locked.main(new('screen_a'))
    cover.main(new('cover_a'))
    split_times.main(new('split_a'))
    transfer.main(new('move_a'))
if __name__=='__main__':run(fresh(),sys.argv[2])
