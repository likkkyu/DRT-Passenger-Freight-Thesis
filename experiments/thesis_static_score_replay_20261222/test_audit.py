import unittest
from probe import *
from collections import Counter
class Audit(unittest.TestCase):
    def test_loss(self):
        v=rows(P/'factor/factors.csv')
        self.assertEqual(len(v),6)
        for r in v:
            self.assertEqual(int(r['batches']),math.comb(int(r['cases']),3))
            self.assertEqual(int(r['rot_opposite']),0)
            self.assertEqual(int(r['prefix_clear']),0)
            self.assertGreater(int(r['july_clear']),0)
            self.assertLessEqual(int(r['july_clear']),int(r['july_opposite']))
        g=defaultdict(list)
        for r in rows(P/'factor/examples.csv'):g[r['n'],r['model']].append(r)
        for z in g.values():
            self.assertEqual(len(z),3)
            for k,j in [('correct','current_factor'),('july','old_factor')]:
                avg=sum(float(r[k]) for r in z)/3
                for r in z:self.assertAlmostEqual((float(r[k])-avg)/3,float(r[j]),delta=.001)
            self.assertTrue(any(float(r['old_factor'])*float(r['current_factor'])<0 for r in z))
    def test_profiles(self):
        data=rows(P/'denom/profiles.csv')
        self.assertEqual(Counter((int(r['n']),r['match']) for r in data),
            Counter({(25,'ones'):10,(50,'ones'):14,(100,'ones'):24,(200,'frozen'):14,(200,'alt256'):10}))
        self.assertEqual(len({r['sha256'] for r in data}),68)
        cfg=json.loads((P/'denom/candidates.json').read_text())
        self.assertEqual(sha(ROOT/cfg['other_path']),cfg['other_sha256'])
        for r in data:
            self.assertEqual(sha(ROOT/r['file']),r['sha256'])
            a=json.loads((ROOT/r['file']).read_bytes())['aggregate']
            for k,v in cfg['options'][r['n']].items():
                raw=a['total_cost_raw_mean']
                for what,weight in [('energy_cost',1),('passenger_delivery_delay_cost',2.5),('cargo_delay_cost',2.5),('vehicle_cost',3)]:
                    denom=what+('_norm' if what=='vehicle_cost' else '_raw')
                    raw+=a[what+'_mean']*(weight/v[denom]-1.)
                self.assertAlmostEqual(raw,float(r[k]),delta=.0002)
                self.assertEqual(k==r['match'],abs(float(r[k+'_residual']))<.001)
    def test_logs(self):
        v=rows(P/'archive/decomposition.csv')
        self.assertEqual(len(v),24)
        for r in v:
            self.assertEqual(sum(int(r[k]) for k in ('completed','declined','pending')),int(r['count'])*int(r['n']))
            if r['kind']=='val':
                self.assertLess(abs(float(r['error'])),.01)
        for r in rows(P/'archive/deltas.csv'):
            self.assertLess(float(r['J']),0)
            self.assertLess(float(r['without_ot']),0)
            self.assertAlmostEqual(float(r['J'])+float(r['pending'])/500*(float(r['break_even_penalty'])-750),0,delta=.01)
    def test_replay(self):
        for name,c,ot in [('formal',8404,7928),('dev',256,207)]:
            data=rows(P/name/'runs.csv')
            self.assertEqual(len(data),c)
            self.assertEqual(sum(float(r['july_ot'])>0 for r in data),ot)
            inputs={(int(r['n']),int(r['i']),r['model'],int(r['rep'])):r for r in rows(W/(name+'_a')/'runs.csv')}
            for r in data:
                k=int(r['n']),int(r['i']),r['method'],int(r['rep'])
                ref=inputs.pop(k)
                self.assertAlmostEqual(float(r['score_ref']),float(ref['J']),delta=1e-6)
                self.assertAlmostEqual(float(r['july_ot']),200*max(0,float(r['first_end'])-13),delta=.005)
                self.assertAlmostEqual(float(r['ref_dist'])-float(r['july_dist']),float(r['first_km']),delta=.001)
                self.assertAlmostEqual(float(r['july_en'])-float(r['ref_en']),float(r['energy_diff']),delta=.0005)
                self.assertLessEqual(float(r['first_duration']),3)
                self.assertLessEqual(float(r['score_lo']),float(r['score_july']))
                self.assertLessEqual(float(r['score_july']),float(r['score_hi']))
                self.assertLess(abs(float(r['ref_J'])-float(r['rot_J'])),.0001)
                for a in ('july','ref','rot','hi','prefix'):
                    self.assertLess(abs(float(r[a+'_err'])),.002)
                    self.assertEqual(float(r[a+'_pax']),0)
                    self.assertLess(abs(float(r[a+'_late_diff'])),.006)
                    if a in ('ref','rot','prefix'):self.assertEqual(float(r[a+'_ot']),0)
            self.assertFalse(inputs)
    def test_aggregate_ranks(self):
        r=rows(P/'stats/rerank.csv')
        self.assertEqual(len(r),1528)
        self.assertEqual(sum(int(t['score_july_flip']) for t in r),322)
        self.assertEqual({(t['n'],t['i'],t['method']) for t in r if int(t['score_july_worse'])},{('100','157','SA'),('25','97','SA')})
        for t in r:
            self.assertEqual(t['score_july_flip'],t['july_J_flip'])
            self.assertEqual(t['score_july_flip'],t['clock_only_flip'])
            self.assertEqual(t['ref_J_flip'],'0')
        a=rows(P/'stats/formal_pairs.csv')
        self.assertEqual(sum(int(t['score_july_flip']) for t in a),44)
        self.assertEqual(sum(int(t['ref_J_flip']) for t in a),0)
    def test_edges(self):
        v={(r['version'],r['setting'],r['case']):r for r in rows(P/'edge/edges.csv')}
        self.assertEqual(len(v),42)
        for version in ('July','root'):
            a=v[version,'explicit','original']
            self.assertEqual(a['J'],v[version,'frozen','original']['J'])
            self.assertEqual(a['J'],v[version,'explicit','padding']['J'])
            self.assertGreater(float(v[version,'missing','original']['J'])-float(a['J']),1000)
        self.assertEqual(v['root','explicit','original']['J'],v['root','explicit','prefix']['J'])
        self.assertEqual(float(v['root','explicit','empty']['used_vehicles']),0)
        self.assertEqual(float(v['July','explicit','empty']['used_vehicles']),1)
        self.assertLess(float(v['root','explicit','no_final_return']['total_distance']),float(v['root','explicit','valid_one_trip']['total_distance']))
    def test_invariants(self):
        # Valid scores require a route-level check in addition to the scalar objective.
        n,i,x,a=next(cases('dev'))
        v=list(trips(n,a['e6',0]['actions']))[0]
        ins=Instance(x,n)
        ins.replay(v)
        with self.assertRaises(ValueError):list(trips(n,v))
        with self.assertRaises(ValueError):ins.replay(v+[v[0]])
        with self.assertRaises(ValueError):ins.replay([v[0],v[0]+n])
if __name__=='__main__':unittest.main()
