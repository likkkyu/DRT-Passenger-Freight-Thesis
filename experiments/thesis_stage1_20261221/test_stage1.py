import unittest
from dataclasses import replace
from model import Invalid, Scenario, evaluate, cargo_fee, score
from protocol import batches, Splits, selection, seeds, verify, historical


def sample(n=4, group=1, freight=False):
    # Depot km 0, all pickups km 1, all drops km 2. One km = 2.4 min.
    pax = [0 if freight else group/15]*n
    kg = [1/20 if freight else 0]*n
    return dict(depot=[0.,0.],loc=[[.1,0.]]*n+[[.2,0.]]*n,
                time_windows=[[12.,13.] for _ in range(n)]+[[12.,14.] for _ in range(n)],
                node_type=[int(not freight)]*(2*n),
                demand_passenger=pax+[-x for x in pax], demand_cargo=kg+[-x for x in kg])


class RouteChecks(unittest.TestCase):
    def setUp(self):
        self.x = sample()
        self.s = Scenario(4,1)
        self.a = [1,2,3,4,5,6,7,8,0]

    def test_delay_first_arc_energy_and_return(self):
        r = evaluate(self.x, self.a, self.s)
        self.assertAlmostEqual(r['departures'][0], 11.96)
        self.assertAlmostEqual(r['returns'][0], 12.52)
        self.assertAlmostEqual(r['ride_minutes'][1], 11.4)
        self.assertAlmostEqual(r['km'],4.)
        self.assertAlmostEqual(r['energy_kwh'],.18*(1+1.026+2))
        self.assertEqual(r['scenario_dispatch'],20)

    def test_earliest_dispatch(self):
        self.x['time_windows'][0] = [10.,10.03]
        with self.assertRaisesRegex(Invalid,'pickup late'):
            evaluate(self.x,self.a,self.s)

    def test_only_rejections(self):
        r=evaluate(self.x,[9]*4+[0,0],self.s)
        self.assertEqual((r['trips'],r['energy_kwh'],r['scenario_dispatch'],r['loss_cost']),(0,0,0,4))
        with self.assertRaisesRegex(Invalid,'committed'):
            evaluate(self.x,[9]*4,self.s,committed=[1])

    def test_paired_capacity_and_minimum(self):
        for seq in ([1,2,3,4,5,6,7,0], [1,5,0,9,9,9], [9,9,9], [9,1], [1,6],
                    [1,9], self.a[:-1], [0]+self.a, [1,1], [1,5,5], [9]*5):
            with self.subTest(seq=seq), self.assertRaises(Invalid):
                evaluate(self.x,seq,self.s)
        with self.assertRaisesRegex(Invalid,'capacity'):
            evaluate(sample(group=4),self.a,self.s)
        with self.assertRaisesRegex(Invalid,'capacity'):
            evaluate(sample(7,freight=True),list(range(1,15))+[0],Scenario(7,2))

    def test_detour_and_duration(self):
        self.x['time_windows'][4]=[12.6,14]
        with self.assertRaisesRegex(Invalid,'detour'):
            evaluate(self.x,self.a,self.s)
        self.x['time_windows'][4]=[13.3,14]
        with self.assertRaisesRegex(Invalid,'passenger ride'):
            evaluate(self.x,self.a,self.s)
        x=sample(freight=True)
        x['time_windows'][4]=[15.,16.]
        with self.assertRaisesRegex(Invalid,'trip overtime'):
            evaluate(x,self.a,self.s)
        x['time_windows']=[[15.55,16.]]*8
        with self.assertRaisesRegex(Invalid,'late return'):
            evaluate(x,self.a,self.s)

    def test_separate_dispatches(self):
        seq=[1,2,3,4,9,10,11,12,0,5,6,7,8,13,14,15,16,0]
        with self.assertRaisesRegex(Invalid,'dispatch limit'):
            evaluate(sample(8),seq,Scenario(8,1))
        r=evaluate(sample(8),seq,Scenario(8,2))
        self.assertEqual(r['departures'],[11.96]*2)
        self.assertAlmostEqual(r['energy_kwh'],2*.18*4.026)

    def test_late_arrival_and_fees(self):
        x=sample(freight=True)
        x['time_windows'][4:]=[[11.,12.]]*4
        r=evaluate(x,self.a,self.s)
        self.assertAlmostEqual(r['cargo_late_min'],4*14.4+3*6)
        self.assertAlmostEqual(r['scenario_cargo_fee'],.06*30+.18*30+.36*15.6)
        for minutes,cny in [(0,0),(30,1.8),(40,3.6),(60,7.2),(61,7.56)]:
            self.assertAlmostEqual(cargo_fee(minutes),cny)

    def test_strict_priorities(self):
        for n in [25,50,100,200]:
            s=Scenario(n,(n+5)//6)
            e,t,k=s.limits()
            row=dict(n=n,cap=k,trips=k,energy_kwh=e,cargo_late_min=t,rejected=0,pax_rejected=0,cargo_rejected=0)
            self.assertLess(score(row,s),1)
            s=replace(s,priority='passenger')
            self.assertLess(score(dict(row,cargo_rejected=n),s),1)
        for bad in [(0,0,0),(1,-1,1),(float('nan'),2,3)]:
            with self.assertRaises(Invalid):
                Scenario(4,1,weights=bad)

    def test_ontime_tie(self):
        spec=replace(self.s,tie='ontime')
        r=evaluate(self.x,self.a,spec)
        self.assertLess(score(r,spec),score(dict(r,cargo_late=1,energy_kwh=0),spec))
        self.assertLess(score(dict(r,cargo_late=4),spec),1)

    def test_bad_input(self):
        for key,value in [('loc',[[float('nan'),0]]*8),('road_distance_matrix_km',[]),
                          ('demand_cargo',[0.1]*8),('time_windows',[[12,10]]*8)]:
            with self.assertRaises(Invalid):
                evaluate(dict(self.x,**{key:value}),self.a,self.s)


class TrainingGates(unittest.TestCase):
    def test_splits(self):
        with self.assertRaises(Invalid):
            Splits(dict(train=1,validation=1))
        r=Splits(seeds(10))
        r.add('train_1',[sample()])
        with self.assertRaisesRegex(Invalid,'overlap'):
            r.add('validation',[sample()])

    def test_batches(self):
        for n in range(2,22):
            for b in (2,3,4):
                parts=[list(range(n))[s] for s in batches(n,b)]
                self.assertTrue(min(map(len,parts))>=2)
                self.assertEqual(sum(parts,[]),list(range(n)))
        self.assertEqual(len(list(batches(1024,3))),341)

    def test_invalid_checkpoint(self):
        case=dict(id='a',n=4,pax=4,cargo=0,rejected=0,loss_cost=.1,verified=True)
        self.assertEqual(selection([case],['a'],'total'),(0,.1))
        for rows in ([],[dict(case,verified=False)],[dict(case,pax=3)],[dict(case,id='b')],
                     [dict(case,loss_cost=float('nan'))]):
            with self.assertRaises(Invalid):
                selection(rows,['a'],'total')

    def test_no_regression(self):
        from protocol import preserves_coverage
        ref=dict(pax=10,cargo=6,cargo_ontime=5)
        self.assertTrue(preserves_coverage(ref,ref))
        for r in (dict(ref,pax=9,cargo=8),dict(ref,cargo=5),dict(ref,cargo_ontime=4)):
            self.assertFalse(preserves_coverage(ref,r))

    def test_external_calibration(self):
        from calibrate import estimate
        # Exact toy function. These are test values only, never used for real runs.
        data=[dict(split='fit' if i<4 else 'holdout',block=str(i),trip_key=str(i),
                   km=10,kg_km=i*100,kwh=2+.01*i,electricity_yuan=(2+.01*i)*.95,
                   dispatch_increment_yuan=17.) for i in range(6)]
        fit=estimate(data,draws=50)
        self.assertAlmostEqual(fit['reference_kg'],2000.)
        self.assertAlmostEqual(fit['holdout_mae_kwh'],0)
        self.assertAlmostEqual(fit['estimates']['yuan_per_kwh'],.95)
        self.assertAlmostEqual(fit['estimates']['yuan_per_dispatch'],17)
        with self.assertRaises(Invalid):
            estimate([dict(r,kg_km=0.) for r in data])
        with self.assertRaises(Invalid):
            estimate(data[:-1]+[dict(data[-1],block='0')])

    def test_pairing(self):
        from paired import contrasts
        rows=[dict(id=i,pax=3,cargo=1,cargo_ontime=1,trips=1,energy_kwh=2.,cargo_late_min=0.) for i in range(3)]
        edited=[dict(r,pax=2,cargo=3) for r in rows]
        d=contrasts(edited,rows,draws=20)
        self.assertEqual((d['pax']['mean'],d['total']['mean'],d['pax']['negative']),(-1,1,3))
        with self.assertRaises(Invalid):
            contrasts(rows,edited[::-1],draws=20)

    def test_provenance(self):
        verify()
        for n,e in ((100,9),(100,10),(200,6),(200,7)):
            self.assertEqual(int(historical(n,e)['epoch']),e)


if __name__=='__main__':
    unittest.main(verbosity=2)
