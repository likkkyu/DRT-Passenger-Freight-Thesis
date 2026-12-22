import unittest
from core import *
from transfer import match
from validate import timeline
from isolate import can_serve,independent
import random,itertools

class Tests(unittest.TestCase):
    def test_matching(self):
        rng=random.Random(17)
        for _ in range(24):
            keys=list(itertools.combinations(range(7),2))
            edges={v:(rng.randint(-10,11),*v) for v in rng.sample(keys,10)}
            answer=match(edges)
            expected=min((-k,sum(edges[e][0] for e in opts)) for k in range(4)
                  for opts in itertools.combinations(edges,k) if len({i for pair in opts for i in pair})==2*k)
            self.assertEqual((-len(answer),sum(a[0] for a in answer)),expected)

    def test_lower_bound(self):
        n,i,x,arms=next(cases('formal'))
        s=Instance(x,n)
        seq=arms['DRL',0]['actions']
        for p in trips(n,seq):
            b=s.replay(p)
            pax=[a for a in p if s.pax[a]]
            for z,v in b['delays'].items():
                current=can_serve(s,b,pax,z-n)
                self.assertEqual(current,independent(s,b,pax,z-n))
                if v==0:self.assertTrue(current)
    def test_broken_timestamp(self):
        n,i,x,arms=next(cases('formal'))
        with (P/'formal_a/witnesses.jsonl').open() as f:w=json.loads(next(f))
        self.assertEqual((n,i),(w['n'],w['i']))
        b=timeline(x,n,w['old'])
        timeline(x,n,w['old'],w,b)
        w['starts'][0]+=1./60
        with self.assertRaises(ValueError):timeline(x,n,w['old'],w,b)

    def test_coverage(self):
        for src,count,solutions in [('dev',64,256),('formal',764,8404)]:
            folder=P/(src+'_a')
            meta=json.loads((folder/'meta.json').read_text())
            for name,value in meta['programs'].items():self.assertEqual(sha(P/name),value)
            v=rows(P/(src+'_check')/'certificates.csv')
            self.assertEqual(len(v),count)
            self.assertEqual(sum(int(r['unique_late']) for r in v),meta['unique_late_trips_within_case'])
            with (folder/'witnesses.jsonl').open() as f:self.assertEqual(sum(int(r['checked']) for r in v),sum(1 for _ in f))
            self.assertEqual(len(rows(folder/'runs.csv')),solutions*3)

    def test_order(self):
        for src in ('dev','formal'):
            def key(r):return r['n'],r['i'],r['method'],r['rep']
            v=rows(P/(src+'_a')/'runs.csv')
            g={(key(r),r['phase']):int(r['gain']) for r in v}
            for r in rows(P/(src+'_d')/'runs.csv'):
                k=key(r)
                self.assertTrue(0<=int(r['gain'])<=g[k,'A']<=g[k,'B']<=g[k,'C'])
            for r in v:
                if r['phase']!='C':
                    self.assertEqual(int(r['later_return'])+int(r['served_later'])+int(r['lost']),0)
                    self.assertLessEqual(float(r['km_delta']),1.e-7)
            for r in rows(P/(src+'_iso')/'cases.csv'):
                self.assertEqual(int(r['late']),sum(int(r[k]) for k in ('recovered_net','impossible_alone',
                                    'incompatible_with_passengers','joint_minimum')))
                self.assertEqual(int(r['recovered_net']),g[key(r),'C'])
    def test_formal_summary(self):
        v=[r for r in rows(P/'formal_move/runs.csv') if r['method']=='DRL']
        self.assertEqual(len(v),164)
        self.assertEqual([sum(int(r[k]) for r in v) for k in ['issues','other_possible','can_insert','can_save_km',
            'can_keep_pick','same_km_pick','same_km','allow_km']],[1300,1274,385,177,120,102,148,230])
        g=[r for r in rows(P/'formal_join/runs.csv') if r['method']=='DRL' and r['phase']=='B']
        self.assertEqual(sum(int(r['gain']) for r in g),932)
        self.assertEqual(sum(int(r['extra']) for r in g),90)

if __name__=='__main__':unittest.main()
