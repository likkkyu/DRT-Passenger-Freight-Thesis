import unittest,copy
from review import *
def rows(f):
    with (D/f).open(encoding='utf-8-sig') as h:return list(csv.DictReader(h))
def totals(f):
    return {(r['rule'],int(r['fixed']),int(r['limit'])):r for r in rows(f+'/totals.csv')}
class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx={s.i:(s,b,p) for s,b,p in data()}
        cls.paths=read(D/'revised/routes.json')
        cls.pure=read(D/'matched/witness.json')[::9]
    def test_scope(self):
        cases=self.ctx
        self.assertEqual(set(cases),set(range(64)))
        self.assertEqual(sum(len(s.goods) for s,b,p in cases.values()),1327)
        self.assertEqual(sum(len(s.pax) for s,b,p in cases.values()),1811)
        self.assertEqual(sum(len(b['limits']) for s,b,p in cases.values()),1242)
        for k,count in [('scan_a',590),('case61',8)]:
            a=read(D/k/'run.json')
            self.assertEqual(a['jobs'],count)
            self.assertEqual(a['driver'],sha(D/'scan.py'))
            self.assertEqual(a['algorithm'],sha(D/'witness.cpp'))
    def test_all_candidates_and_pure(self):
        for i,(s,b,p) in self.ctx.items():
            z=self.pure[i]
            self.assertEqual(z['i'],i)
            self.assertEqual(z['original'],s.original)
            verify(s,b,z['cargo'],needed(p[0]))
            self.assertLessEqual(z['km'],p[0]['km']+1e-7)
        for name in ['scan_a','case61']:
            for z in map(json.loads,(D/name/'trial.jsonl').read_text().splitlines()):
                if not z['routes']:continue
                s,b,_=self.ctx[z['i']]
                km,_=verify(s,b,z['routes'],z['orders'])
                self.assertAlmostEqual(km,z['km'])
    def test_selected(self):
        seen=set()
        for w in self.paths:
            if w['rule']!='both':continue
            i=w['i'];s,b,_=self.ctx[i]
            z=self.pure[i]
            limits=commitments(s,z['cargo'])
            val=validate(s,{**b,'limits':limits},w,sources=w['cargo'])
            self.assertLessEqual(w['km'],z['km']+1e-7)
            self.assertEqual(w['later'],0)
            self.assertEqual(w['gain'],z['extra']-w['extra'])
            self.assertEqual(w['shifted'],val['shifted'])
            seen.add((i,w['fixed'],w['limit']))
        self.assertEqual(len(seen),512)
    def test_rejection(self):
        s,b,_=self.ctx[26]
        z=self.pure[26]
        with self.assertRaises(ValueError):verify(s,b,z['cargo'][:-1],needed(z))
        r=z['cargo'][0]
        with self.assertRaises(ValueError):check_route(s.e.s,r[::-1],b['limits'])
        with self.assertRaises(ValueError):check_route(s.e.s,r[:2],b['limits'])
        with self.assertRaises(ValueError):check_route(s.e.s,r+r,b['limits'])
        w=copy.deepcopy(next(v for v in self.paths if v['rule']=='both' and v['i']==26 and v['limit']==0 and v['fixed']))
        w['times'][0][1]+=1
        with self.assertRaises(ValueError):validate(s,b,w,sources=w['cargo'])
    def test_pure_replacements(self):
        cases=[i for i,(s,b,p) in self.ctx.items() if p[7]['extra']<p[0]['extra']]
        self.assertEqual(set(cases),{1,2,3,25,29,40,41,61})
        self.assertEqual({i for i in cases if self.pure[i]['extra']<=self.ctx[i][2][7]['extra']},{1,3,25,61})
        self.assertEqual(sum(z['extra'] for z in self.pure),177)
        self.assertEqual(sum(z['ontime'] for z in self.pure),1235)
    def test_bounds(self):
        for i in [2,20,22,26,29,32,40,41]:
            proof='proof_b' if i in [40,41] else 'proof_d'
            reverse={2:'reverse_final',20:'reverse_final',26:'reverse_26',40:'reverse_b',41:'reverse_b'}.get(i,'reverse_d')
            path=D/proof/f'obstructions_{i}.json'
            a=read(path)
            b=read(D/reverse/f'check_{i}.json')
            self.assertEqual(a['orders'],sorted(self.ctx[i][1]['limits']))
            self.assertEqual(b['input_sha'],sha(path))
            self.assertEqual(b['left'],a['remaining'])
            self.assertEqual(b['partitions'],2**(len(a['orders'])-1))
            self.assertEqual(b['cuts'],len(a['cuts']))
            if b['left']:
                c=read(D/'first_d'/f'check_{i}.json')
                d=read(D/('residual_d' if i in (26,32) else 'residual_extra')/f'check_{i}.json')
                self.assertEqual(c['checked'],b['left'])
                self.assertEqual(c['input_sha'],sha(path))
                self.assertEqual(d['done'],b['left'])
                self.assertEqual(c['possible'],d['possible'])
                self.assertEqual(c['possible'],int(i==32))
        s=read(D/'residual_extra/check_12.json')
        self.assertGreater(s['left'],s['done'])
    def test_sensitivity(self):
        self.assertEqual([int(totals(f)['both',0,5]['gain']) for f in ('tighten','extended','revised')],[8,7,6])
        self.assertEqual(int(totals('tighten')['original',0,5]['gain']),16)
        r=totals('revised')
        for mode in ['original','new_deadlines','new_km','both']:
            for fixed in (0,1):
                g=[int(r[mode,fixed,t]['gain']) for t in (0,3,5,10)]
                self.assertEqual(g,sorted(g))
                self.assertTrue(all(int(r[mode,1,t]['gain'])<=int(r[mode,0,t]['gain']) for t in (0,3,5,10)))
    def test_priorities(self):
        a=rows('choose_a/plans.csv')
        self.assertEqual(len(a),1536)
        for j in range(0,len(a),3):
            h,k,l=a[j:j+3]
            self.assertEqual(h['saved'],l['saved'])
            self.assertGreaterEqual(int(l['ontime']),int(h['ontime']))
        v=[r for r in rows('choose_a/summary.csv') if (r['fixed'],r['limit'])==('0','5')]
        self.assertEqual([int(z['later_pickup']) for z in v],[127,34,30])
        self.assertEqual([int(z['any_delay']) for z in v],[182,50,45])
        self.assertEqual([int(z['ontime']) for z in v],[1237]*3)
    def test_empty_segments(self):
        goods=rows('mix/goods.csv')
        a=[r for r in goods if r['fixed']=='1' and r['limit']=='0' and r['gain']=='1']
        self.assertEqual([(r['i'],r['order'],r['kind']) for r in a],[('26','31','after')])
if __name__=='__main__':unittest.main()
