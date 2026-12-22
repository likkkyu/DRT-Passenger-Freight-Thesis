import unittest,random
from retime import *
from reach import candidates,merge
from model import Invalid

class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenes={i:Case(i,b,e) for i,b,e in load()}
        cls.solutions=read(D/'sensitivity_a/plans.json')

    def test_timing(self):
        self.assertEqual(solve([0,0],[2,10],[(0,1,3),(1,0,-3)]),[0,3])
        self.assertIsNone(solve([0,0],[10,10],[(0,1,2),(1,0,-1)]))
        self.assertIsNone(solve([1,0],[10,3],[(0,1,3)]))

    def test_layover(self):
        self.assertEqual(fleet([(610,700),(705,770)],5),(1,{1:0}))
        self.assertEqual(fleet([(610,700),(705,770)],6),(2,{}))

    def test_inputs(self):
        self.assertEqual(len(self.scenes),64)
        self.assertEqual(sum(len(s.pax) for s in self.scenes.values()),1811)
        self.assertEqual(sum(s.K for s in self.scenes.values()),159)
        self.assertEqual(sum(len(s.must) for s in self.scenes.values()),1228)
        self.assertTrue(all(schedule(s,s.original,0,True,True) for s in self.scenes.values()))

    def test_order_identity(self):
        s=self.scenes[0]
        swapped=s.ref[:]
        swapped[0],swapped[1]=swapped[1],swapped[0]
        with self.assertRaises(ValueError):
            s.verify(swapped)
        with self.assertRaises(ValueError):
            s.verify(s.ref[:-1])

    def test_exception(self):
        s=self.scenes[56]
        self.assertAlmostEqual(diagnose(s,s.ref,5)['max_duration'],180.00161259834)
        with self.assertRaisesRegex(Invalid,'trip overtime'):
            s.verify(s.ref)
        self.assertEqual(s.verify(s.ref,True)['strict'],'trip overtime')

    def test_clock_independent(self):
        # Simulate earliest visits from the original departure. If even these
        # are too late, waiting cannot repair the hard latest time.
        count=0
        for v in self.solutions:
            if v['strict']!='ok': continue
            count+=1
            s=self.scenes[v['i']]
            flags=set()
            for j,r in enumerate(v['routes'][:s.k]):
                p=0
                t=s.pure[j][6]*60
                for a in r:
                    lo,hi=s.e.s['time_windows'][a-1]
                    start=max(t+s.e.distance[p][a]*2.4,lo*60)
                    if start>hi*60+1e-7:flags.add('late')
                    k=(a-1)%50+1
                    if k in s.pax and start>s.pure[j][0][k][0 if a<=50 else 2]+5+1e-7:
                        flags.add('pax')
                    t=start+3
                    p=a
            self.assertEqual(flags,{'late','pax'})
            self.assertIsNone(schedule(s,v['routes'][:s.k],5,True,False))
        self.assertEqual(count,115)

    def test_historical_win(self):
        s=self.scenes[61]
        p=read(L/'result_809.json')[61]['new']
        self.assertEqual(s.verify(p['routes'])['added'],3)
        self.assertEqual(diagnose(s,s.ref,5)['all_vehicles'],7)
        self.assertEqual(diagnose(s,p['routes'],5)['all_vehicles'],7)
        self.assertIsNotNone(schedule(s,p['routes'][:s.k],0,False,True))

    def test_native_sample(self):
        # Independent sample of legal prefixes, including negative results.
        rng=random.Random(26122263)
        with (D/'paths_a/records.jsonl').open() as f:
            winners={(v['i'],frozenset(k for r in v['routes'][:self.scenes[v['i']].k] for k in r
                       if k in self.scenes[v['i']].goods),tuple(map(tuple,v['early_extra']))) for v in map(json.loads,f)}
        checked=0
        for i,s in self.scenes.items():
            if s.K==1:continue
            orig=[(g,v[1]) for g,v in merge(s).items() if len(g)>=s.H]
            for _ in range(2):
                start,path=rng.choice(orig)
                used=start
                extra=[]
                for j in range(s.K-1):
                    opts=candidates(s,used)
                    if not opts:break
                    r,g=rng.choice(opts)
                    extra.append(r)
                    used=used|g
                if not extra:continue
                prefix=tuple(extra)
                for k in s.b['goods']:
                    if k not in used:
                        more=best_insertion(s.e,extra,k,existing_only=True)
                        if more is not None:extra=more
                z=s.scoring(list(path)+extra)
                win=(s.must<=z['ids'] and s.due<=z['due'])
                self.assertEqual(win,(i,start,prefix) in winners)
                checked+=1
        self.assertGreaterEqual(checked,100)
        print('prefixes checked',checked)

if __name__=='__main__':
    unittest.main()
