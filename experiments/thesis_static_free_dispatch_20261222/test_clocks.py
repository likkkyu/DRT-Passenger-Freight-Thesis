from pathlib import Path
import csv,unittest,hashlib
D=Path(__file__).resolve().parent
def load(name):
    with (D/name).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
class Clock(unittest.TestCase):
    def test_score_boundary(self):
        r=load('boundary/synthetic.csv')
        self.assertEqual(len(r),8)
        for a in r:
            self.assertEqual(a['hash'],hashlib.sha256((D.parents[1]/'problem_mcvrptw_v2.py').read_bytes()).hexdigest())
            self.assertAlmostEqual(float(a['under_min']),4 if int(a['release_min'])<12 else 0,delta=.001)
    def test_scope(self):
        w=load('boundary/scope.csv')
        self.assertEqual([sum(int(a[k]) for a in w) for k in ['runs','trips','affected','early']],[8660,134879,0,0])
        self.assertEqual(sum(int(a['runs']) for a in w if a['stage']=='formal'),8404)
    def test_road(self):
        a=load('road_a/runs.csv');b=load('road_b/root.csv')
        self.assertEqual(len(a),576)
        self.assertEqual(len(b),576)
        self.assertEqual([sum(int(v[k]) for v in a) for k in ('trips','affected','missed_late')],[4784,50,0])
        for u,v in zip(a,b):
            self.assertEqual([u[k] for k in ('src','arm','i','seed')],[v[k] for k in ('source','arm','i','seed')])
            self.assertLess(abs(float(v['root_charge'])-float(v['stored_charge'])),.0005)
        self.assertEqual([sum(int(v[k]) for v in b) for k in ('passenger','first_change','arrival_change','affected')],[16189,6,153,159])
    def test_tolerance(self):
        a=load('road_c/near.csv');r=load('road_c/diff.csv')
        z=[x for x in a if float(x['excess_sec'])>0]
        self.assertEqual(len(z),6)
        self.assertEqual(len(r),159)
        self.assertTrue(all(.0006<float(x['excess_sec'])<.36 and float(x['root_over'])==1 for x in z))
        self.assertTrue(all(float(x['excess_sec'])<0 for x in r))
        self.assertTrue(all((abs(float(x['ride'])-float(x['arrival']))>.0001) !=
                          (abs(float(x['arrival'])-float(x['root']))>.0001) for x in r))
if __name__=='__main__':unittest.main()
