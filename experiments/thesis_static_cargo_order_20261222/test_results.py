import unittest
from source import *
def t(name):return rows(D/(name+'.csv'))
def total(q,k):return sum(int(r[k])for r in q)

class Audit(unittest.TestCase):
    def test_sources(self):
        for path,h in json.loads((D/'run_b/sources.json').read_text()).items():self.assertEqual(sha(ROOT/path),h)
        self.assertEqual(json.loads((D/'run_b/counts.json').read_text())['cap'],0)
        self.assertEqual(json.loads((D/'run_b/counts.json').read_text())['examined'],34786)
    def test_counts_and_order(self):
        d=t('run_b/runs');self.assertEqual(len(d),13551)
        a=t('run_a/runs')
        self.assertEqual(total(a,'unresolved'),1);self.assertEqual(total(d,'unresolved'),0)
        for u,r in zip(a,d):
            for k in ('batch','model','i','rep','mode','n','gain','after','prior'):self.assertEqual(u[k],r[k])
        for i in range(0,len(d),3):
            x=d[i:i+3]
            self.assertEqual([q['mode']for q in x],['early','punctual','resource_free'])
            gains=[int(q['gain'])for q in x]
            self.assertEqual(gains,sorted(gains))
            self.assertLessEqual(max(gains),int(d[i]['late']))
            self.assertEqual(x[0]['later_delivery'],'0')
            for q in x[:2]:
                self.assertGreaterEqual(float(q['energy_saved']),-1e-7);self.assertGreaterEqual(float(q['km_saved']),-1e-7)
    def test_guards(self):
        a=t('more_a/guarded');self.assertEqual(len(a),13551)
        for x in a:
            for k in ['no_more_stops','no_later_pick']:
                self.assertTrue(0<=int(x['both'])<=int(x[k])<=int(x['gain']))
        d=[r for r in t('joint_a/records')if r['model']=='DRL'and r['n']=='200']
        self.assertEqual(len(d),199)
        for k,v in dict(gain=448,new_joint=364,mixed=401,earlier_pick=4,same_pick=444).items():self.assertEqual(total(d,k),v)
    def test_category(self):
        a=t('types_c/types');self.assertEqual(len(a),9034)
        z=collections.Counter((r['batch'],r['n'],r['i'],r['model'],r['rep'],r['stage'])for r in t('types_c/zero'))
        for r in a:
            self.assertEqual(int(r['joint_ok'])+int(r['apart_ok']),int(r['mixed_ok']))
            self.assertEqual(int(r['mixed_ok'])+int(r['pure_ok']),int(r['timely']))
        for k,x in enumerate(t('joint_a/records')):
            b,c=a[2*k:2*k+2]
            for name,r in [('before',b),('both',c)]:
                u=(x['batch'],x['n'],x['i'],x['model'],x['rep'],name)
                self.assertEqual(u,tuple(r[k] for k in ('batch','n','i','m','rep','stage')))
                self.assertEqual(int(r['joint'])+z[u],int(x['co'])+(int(x['co_change'])if name=='both'else 0))
                self.assertEqual(int(r['timely']),int(x['prior'])+(int(x['gain'])if name=='both'else 0))
        self.assertEqual(sum(z.values()),98)
    def test_development(self):
        a=t('flow_a/orders')
        self.assertEqual(len(a),3822)
        self.assertEqual(len({(r['n'],r['i'],r['k']) for r in a}),3822)
        for r in rows(PAIR/'final/sharing_totals.csv'):
            if not r['model'].startswith('e'):continue
            dev=[x for x in t('types_c/types')if x['m']==r['model']and x['stage']=='before']
            for label,k in [('overlap_cargo','joint'),('overlap_ontime','joint_ok'),('sequential_ontime','apart_ok'),('pure_ontime','pure_ok')]:
                self.assertEqual(total(dev,k),int(r[label]))
        for r in t('flow_a/groups'):
            self.assertEqual(int(r['net']),int(r['gained'])-int(r['lost'])+int(r['transfer_in'])-int(r['transfer_out']))
    def test_small(self):
        q=t('confirm_a/brute');self.assertEqual(len(q),64)
        self.assertEqual(total([r for r in q if r['flag']=='0'],'trials'),371353)
        for r in q:
            self.assertTrue(0<=int(r['early'])<=int(r['punctual'])<=int(r['resource_free']))
if __name__=='__main__':unittest.main()
