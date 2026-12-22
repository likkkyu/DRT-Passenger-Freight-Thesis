import unittest
import json
from dataio import D, rows, Archive
from delay import compare, COMP
from returns import matching, inspect
from audit_changes import visits
from strict import strict


class Checks(unittest.TestCase):
    def test_augment(self):
        self.assertEqual(matching([[1,2],[1],[],[3]]),{1:1,0:2,3:3})
        self.assertEqual(len(matching([[5],[5]])),1)

    def test_clip(self):
        u={1:(70.,5.,(40,12,6,9,0)),2:(21,3,())}
        v={1:(60.,0.,(35,12,6,3,1)),3:(55,0,())}
        r=compare(u,v)
        self.assertEqual(r['delta_late_min_common'],5.)
        self.assertEqual(r['late_pickup'],2.5)
        self.assertEqual(r['late_cargo_service'],3.)
        self.assertEqual(r['late_wait'],-.5)
        self.assertEqual(r['delta_late_min_unique'],3.)
        self.assertEqual(r['delta_ontime_unique'],-1)
        self.assertEqual(compare(v,u)['delta_ontime_common'],1)

    def test_equal(self):
        u={1:(70.,5.,(40,12,6,9,0))}
        v={1:(70.,5.,(37,12,9,9,0))}
        r=compare(u,v)
        self.assertEqual(r['late_pickup'],3)
        self.assertEqual(sum(r['late_'+k] for k in COMP),0)

    def test_frozen(self):
        recs=rows(D/'trace_a/events.csv')
        self.assertEqual({(int(r['i']),int(r['step'])):r['certified_extra'] for r in recs if int(r['addable'])},
                         {(130,31):'63',(171,175):'56 84 86'})
        self.assertTrue(all(r['direct']==r['released']==r['common'] for r in recs))
        self.assertTrue(all(v>0 for r in recs for v in json.loads(r['return_margin']).values()))

    def test_fixed_passengers(self):
        arc=Archive()
        n=200
        i,x=next(arc.scenarios(n))
        self.assertEqual(i,0)
        seq=arc.winner(n,i)['actions']
        w=strict(x,n,seq,arc.config(n)['profile'])
        self.assertEqual(w['gain'],2)
        self.assertAlmostEqual(w['minutes'],70.42143634)
        before=visits(x,n,seq)
        after=visits(x,n,w['actions'])
        for a in before:
            self.assertEqual(before[a][0],after[a][0])
            if x['node_type'][a-1]:
                self.assertEqual(before[a],after[a])
            elif a>n:
                self.assertLessEqual(after[a][1],before[a][1])

    def test_exhaustive_nested(self):
        for v in rows(D/'drop_a/cases.csv'):
            self.assertLessEqual(int(v['gain']),int(v['without_km_return_guard']))
            self.assertLessEqual(int(v['without_km_return_guard']),int(v['late']))
        self.assertEqual(sum(int(v['gain']) for v in rows(D/'strict_a/summary.csv')),318)

    def test_one_route_one_order(self):
        a=Archive()
        n=100
        i,x=next((j,x) for j,x in a.scenarios(n) if j==171)
        rec,w=inspect(n,i,x,a.winner(n,i),a.config(n)['profile'])
        self.assertEqual(rec[14]['addable_cargo'],3)
        self.assertEqual(len(w['added_by_route']),1)
        self.assertEqual(w['audit']['trips'],a.winner(n,i)['audit']['trips'])

if __name__=='__main__':
    unittest.main()
