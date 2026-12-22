import unittest
from endpoints import D, rows, tier, cargo_fee, validate, detail, defaultdict, sha, json

class WindowTests(unittest.TestCase):
    def test_inputs(self):
        meta=json.loads((D/'replay_a/meta.json').read_text())
        self.assertEqual(meta['program'],sha(D/'regenerate.py'))
        dataset=rows(D/'replay_a/periods.csv')
        self.assertEqual(len(dataset),804)
        self.assertEqual(len({r['scenario'] for r in dataset}),804)
        for n in (25,50,100,200):
            group=[r for r in dataset if int(r['n'])==n]
            self.assertEqual(sorted(int(r['i']) for r in group),list(range(-1,200)))
            for r in group:
                i=int(r['i'])
                self.assertEqual(int(r['seed']),n+(20270420 if i<0 else 20261220 if i<30 else 20270220 if i<100 else 20281221))
                self.assertEqual(len(r['draws']),n)
                self.assertFalse(set(r['draws'])-set('012'))
    def test_periods(self):
        g=rows(D/'data_a/distributions.csv')
        self.assertEqual(sum(int(r['orders']) for r in g if r['n']=='0'),75000)
        for r in g:
            for j in '012':
                self.assertEqual(sum(int(r['transition'+k+j]) for k in '012'),int(r['clock'+j]))
                self.assertEqual(sum(int(r['transition'+j+k]) for k in '012'),int(r['draw'+j]))
            self.assertLess(float(r['max_error']),.00022)
            if r['kind']=='pax':self.assertGreater(float(r['slack_lb']),3.14)
    def test_fee(self):
        for x,expect in [(0,0),(30,1.8),(60,7.2),(70,10.8)]:
            self.assertAlmostEqual(tier(x),expect)
            self.assertAlmostEqual(cargo_fee(x),expect)
        self.assertGreater(tier(70),2*tier(35))
    def test_negative_controls(self):
        a={1:(0,50,61,1,71,10)}
        b={1:(0,50,51,-7,61,10)}
        ref=dict(served=1,legacy=0,per=0,linear=0,total_late=0,max_late=0,hit60=1,within_60_pick=0,done_by=0,over60=0,
                 hit0=0,hit30=0,hit90=1,hit360=1)
        validate(a,ref)
        for k in ref:
            with self.assertRaises(ValueError):validate(a,{**ref,k:ref[k]+1})
        self.assertEqual(detail(a,b)['actual_common_net'],-1)
    def test_outputs(self):
        for source,d,check,count,events,ng in [('formal_a','out_a','check_a',8404,278481,8),('dev_a','out_dev','check_dev',256,14752,6)]:
            raw=rows(D/source/'runs.csv')
            self.assertEqual(len(raw),count)
            self.assertEqual(sum(int(r['served']) for r in raw),events)
            self.assertEqual(sum(int(r['near_boundary']) for r in raw),0)
            audit={(r['n'],r['i'],r['method'],r['j']):r for r in rows(D/check/'events.csv')}
            for r in raw:
                t=audit.pop((r['n'],r['i'],r['model'],r['rep']))
                self.assertEqual(int(t['actual_only']),0)
                self.assertEqual(int(r['hit60'])-int(r['within_60_pick']),int(t['original_only']))
                self.assertEqual(int(r['hit60']),int(r['done_by'])+int(r['miss_during_service']))
                if r['n']=='200':self.assertEqual(int(r['clean60']),0)
            self.assertFalse(audit)
            a={(r['n'],r['method']):r for r in rows(D/d/'totals.csv')}
            for r in rows(D/d/'ci.csv'):
                x=a[r['n'],r['first']]
                y=a[r['n'],r['second']] if r['second']!='vs_original' else x
                self.assertEqual(sum(int(r[k]) for k in ['positive','negative','ties']),int(x['cases']))
                self.assertAlmostEqual(float(r['delta']),float(x[r['field']])-float(y['hit60' if y is x else r['field']]))
                self.assertLessEqual(float(r['low']),float(r['high']))
            curves=defaultdict(list)
            for r in rows(D/check/'curves.csv'):
                curves[r['n'],r['first'],r['other'],r['measure']].append(r)
            self.assertEqual(len(curves),2*ng)
            for (n,m,b,k),g in curves.items():
                self.assertEqual([int(r['extra']) for r in g],list(range(181)))
                for column,method in [('a',m),('b',b)]:
                    v=[float(r[column]) for r in g]
                    self.assertEqual(v,sorted(v))
                    self.assertAlmostEqual(v[60],float(a[n,method]['hit60' if k=='window' else 'within_60_pick']))
    def test_changes(self):
        r=rows(D/'formal_a/ranks.csv')
        self.assertEqual(len(r),1528)
        for key,total in [('per',19),('linear',31)]:
            self.assertEqual(sum(int(x[key+'_changed']) for x in r),total)
            self.assertFalse(any(float(x[key+'_reject']) for x in r))

if __name__=='__main__':unittest.main()
