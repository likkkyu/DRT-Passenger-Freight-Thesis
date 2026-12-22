import unittest
from increment import *

class Validation(unittest.TestCase):
    def test_mac(self):
        s=json.loads((HERE/'mac_status.json').read_text())
        m=rows(after/'mac_runs.csv')
        self.assertEqual(s['stage'],'complete')
        self.assertEqual(Counter(r['method'] for r in m),s['by_method'])
        self.assertEqual(len(set((r['i'],r['method'],r['repeat']) for r in m)),132)
        self.assertTrue(all(float(r['submit_s'])<=1385 for r in m))
    def test_coverage(self):
        missing=rows(after/'missing.csv')
        self.assertEqual(Counter(r['method'] for r in missing),dict(GA=144,SA=144,DRL=23,SCIP=35))
        self.assertEqual(len({r['i'] for r in missing if r['method']!='SCIP'}),36)
        self.assertEqual(sum(r['method']!='SCIP' and int(r['i'])==52 for r in missing),11)
        self.assertEqual(len(rows(after/'runs.csv'))+len(missing)+len(rows(after/'scip.csv')),8880)
    def test_bounds(self):
        for r in rows(after/'bounds.csv'):
            a,b,c=map(float,(r['observed_max'],r['frozen_upper'],r['upper']))
            self.assertTrue(0<a<=b<=c<382)
            self.assertAlmostEqual(c,sum(float(r[k]) for k in ('energy_term','trip_term','cargo_term')))
            self.assertAlmostEqual(575-c,float(r['min_margin']))
    def test_pairs(self):
        d=rows(after/'tradeoff.csv')
        self.assertEqual(len(d),8)
        for r in d:
            self.assertAlmostEqual(float(r['J']),sum(float(r[k]) for k in ('reject','trip_score','energy_score','cargo_score')))
            self.assertAlmostEqual(float(r['reject']),-575*float(r['total']))
            if r['n']=='200':
                self.assertEqual(int(r['more_total_fewer_timely']),159)
                self.assertEqual(int(r['complete']),164)
    def test_accepted_data(self):
        for name in ('runs','cases','paired_orders','scip','overlap'):
            def as_set(p):
                return {tuple(r.items()) for r in rows(p/(name+'.csv'))}
            self.assertTrue(as_set(before)<=as_set(after))
if __name__=='__main__':unittest.main()
