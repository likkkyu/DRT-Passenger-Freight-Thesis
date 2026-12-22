from stats import *
from complete import validate
from fleet import peak
import unittest

class Reassignment(unittest.TestCase):
    def test_inputs(self):
        validate()
        for file in (D/'confirm_a/inputs.json',D/'full_a/inputs.json'):
            for rel,h in json.loads(file.read_text()).items():self.assertEqual(sha(ROOT/rel),h,rel)
        self.assertEqual(sha(D/'progress.py'),sha(SRC.parent/'progress.py'))
    def test_competition(self):
        r=load('full_a/runs');self.assertEqual(len(r),8800)
        self.assertTrue(r.groupby(['n','i']).size().eq(11).all())
        self.assertTrue(r.groupby(['n','i']).scenario.nunique().eq(1).all())
        self.assertTrue(r.submit_s.le(r.cap_s).all())
        self.assertEqual(int(r.late.sum()),7995)
        self.assertTrue((load('full_a/missing').method=='SCIP').all())
        self.assertFalse(load('full_a/scip').optimal.any())
        self.assertTrue((load('confirm_a/cost_gap')['max']<.001).all())
        self.assertEqual(len(load('confirm_a/reconciled')),32)
    def test_full_sample(self):
        f=load('full_a/runs').query("n>=100")
        keys=['n','i','m','j']
        a=complete('move_a/summary').query("batch=='formal'")
        z=f.drop(columns=['late']).rename(columns={'method':'m','repeat':'j'}).merge(a,on=keys,validate='one_to_one')
        self.assertEqual(len(z),4400)
        self.assertTrue(z.raw.eq(z.ontime_cargo).all())
        self.assertTrue((z.after==z.prior+z.extra).all())
        self.assertTrue((z.prior>=z.raw).all())
        for k,w in zip(('can_lose','donor_ok','any_receiver','empty','balanced','moved'),('late','can_lose','donor_ok','any_receiver','empty','balanced')):
            self.assertTrue((z[k]<=z[w]).all())
    def test_selection(self):
        sel=load('stats_a/selected')
        self.assertTrue(sel.km.le(1e-8).all() and sel.energy.le(1e-8).all())
        self.assertTrue(sel[sel['mode'].str.startswith('empty')].more_stops.eq(0).all())
        self.assertTrue(sel[sel['mode'].str.endswith(('early','pick'))].later_pick.eq(0).all())
        self.assertTrue(sel[sel['mode'].str.endswith(('early','drop'))].later_drop.eq(0).all())
        verified=load('independent_a/verified')
        self.assertEqual(len(verified),4224)
        b=verified.merge(sel[~sel.m.isin(['GA','SA'])][KEY+['mode','number']],on=['n','i','m','mode'],how='left',validate='one_to_one')
        self.assertTrue(b.best.eq(b.number.fillna(0)).all())
    def test_peak(self):
        self.assertEqual(peak([(10,11),(11+5/60,12)]),1)
        self.assertEqual(peak([(10,11),(11,12)]),2)
        sel=load('stats_a/selected')
        full=load('fleet_a/vehicles').merge(sel,on=KEY+['mode','deleted'],validate='one_to_one')
        self.assertEqual(len(full),len(sel))
        self.assertTrue((full.delta<=full.saved).all()and(full.delta>=0).all())
        self.assertEqual(len(load('fleet_a/moves')),int(sel.moved.sum()))
        a=full.query("m=='DRL' and n==200").groupby('mode')[['saved','delta']].sum()
        self.assertEqual(tuple(a.loc['empty_punctual']),(22,21))
        self.assertEqual(tuple(a.loc['empty_early']),(3,3))
    def test_pickup(self):
        v=load('bounds_a/necessary')
        for pre in ['empty','allow']:
            x=v[(v.policy==pre)&(v.protected==1)]
            self.assertEqual(len(x),3);self.assertGreater(x.min_advance.min(),11.)
        self.assertEqual(v.loc[v.policy=='empty','possible_joint'].sum(),0)
    def test_wait(self):
        z=load('wait_a/paired')
        self.assertEqual(len(z),9056)
        self.assertTrue(z.query("rule=='no_extra_onboard'").max_extra.le(1e-8).all())
        self.assertTrue(z.km.le(1.e-7).all()and z.energy.le(1.e-7).all())
        c=z.pivot(index=KEY,columns='rule',values='count')
        self.assertTrue(c.any_wait.ge(c.no_extra_onboard).all())
if __name__=='__main__':unittest.main()
