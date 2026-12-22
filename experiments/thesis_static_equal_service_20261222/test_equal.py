import unittest
from guarded import *
from verify_schedules import validate
from report import collect,rows
from threshold import latest

class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs={s.i:(s,b,l) for s,b,l in inputs()}
        cls.data=collect('guard_a')

    def test_full_coverage(self):
        self.assertEqual(len(self.inputs),64)
        self.assertEqual(sum(len(l) for _,_,l in self.inputs.values()),1242)
        self.assertEqual(sum(len(s.pax) for s,_,_ in self.inputs.values()),1811)
        self.assertEqual(sum(s.must!=l.keys() for s,b,l in self.inputs.values()),39)

    def test_overtime(self):
        s,b,_=self.inputs[20]
        self.assertEqual(sum(clock(s.e,r) is None for r in b['raw']),1)
        self.assertTrue(all(clock(s.e,r) for r in b['cargo']))
        self.assertEqual(set().union(*map(ids,b['raw'])),set().union(*map(ids,b['cargo'])))

    def test_extra_optimum(self):
        bank={mask(x):(cost,(j,)) for j,(x,cost) in enumerate([
              ([1,2,3,4],4),([5,6,7,8],4),([1,2,3,5],2),([4,6,7,8],3),([1,2,3,4,5,6,7,8],10)])}
        full=mask(range(1,9))
        for cls in (Indexed,Cover):
            z=cls(bank)
            self.assertEqual(z.minimum(full,2)[:2],(1,10))
            self.assertEqual(z.solve(full,2)[0],5)
            self.assertIsNone(z.minimum(full^2,2))
            self.assertIsNone(z.minimum(mask(range(1,10)),2))
            self.assertEqual(z.minimum(0,0)[:2],(0,0.))

    def test_nonmonotone_distance(self):
        class Scene:
            goods=set()
            i=-1
        bank={mask(x):(cost,tuple(x)) for x,cost in
            [(range(1,9),11),(range(1,5),5),(range(5,9),4)]}
        c=Indexed(bank)
        v=guard(Scene(),{0:(0,())},c,dict.fromkeys(range(1,9)),2,10.)
        self.assertEqual(v[0],2)

    def test_negative_identity(self):
        s,b,l=self.inputs[0]
        w=json.loads(json.dumps(self.data[0,'separate',1,0]))
        w['original'][0],w['original'][1]=w['original'][1],w['original'][0]
        with self.assertRaises(ValueError):
            validate(s,b,w)
        w=json.loads(json.dumps(self.data[0,'separate',1,0]))
        w['cargo'].pop()
        with self.assertRaises(ValueError):
            validate(s,b,w)

    def test_fixed_dispatch(self):
        s,b,l=self.inputs[61]
        w=self.data[61,'shared',0,0]
        self.assertEqual(w['extra'],3)
        self.assertFalse(schedule(s,w['original'],0,True,True))
        self.assertIsNotNone(schedule(s,w['original'],0,False,True))
        z=latest(s,w['original'],0)
        self.assertGreater(z[0],5.)
        self.assertLess(z[0],5.2)

    def test_symmetry(self):
        ds=collect('more_b')
        for key,r in self.data.items():
            u=ds[key]
            if r['mode']!='shared':
                self.assertEqual(u['cargo'],r['cargo'])
                self.assertEqual(u['original'],r['original'])
            else:
                self.assertLessEqual(u['extra'],r['extra'])
                self.assertLessEqual(r['km'],self.data[r['i'],'separate',1,0]['km']+1.e-7)

    def test_guard_results(self):
        vals=rows(P/'calc_b/guard_a_summary.csv')
        self.assertEqual([int(r['saves']) for r in vals[2:]],[0,0,2,2,1,1,8,8])
        self.assertTrue(all(int(r['served'])==1242 for r in vals))
        self.assertTrue(all(int(r['more_km'])==0 and int(r['fewer_punctual'])==0 for r in vals[2:]))
        self.assertEqual(sum(int(r['options']) for r in rows(P/'limits_a/summary.csv')),53)

if __name__=='__main__':
    unittest.main()
