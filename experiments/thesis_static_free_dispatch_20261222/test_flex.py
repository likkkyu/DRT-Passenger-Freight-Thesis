import unittest,copy
from cargo_fleet import *
from check_results import check_all
from required import prove
def rows(name):
    with (HERE/name).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
class Flex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data={s.i:(s,b,g,p,t) for s,b,g,p,t in dataset()}
        cls.opt=read(HERE/'frozen/options.json')
        cls.tours=read(HERE/'fleet_a/schedules.json')
        cls.detail=rows('fleet_a/details.csv')
        cls.main=[a for a in cls.detail if (a['fixed'],a['limit'],a['fleet'],a['pref'])==('0','5','cap','C')]
    def test_trials(self):
        x=get_runs('first_a','free_a')
        y=readruns(['scan_a'])
        counts=Counter()
        for i in range(64):
            s,b,*_=self.data[i]
            size=len(y[i])
            self.assertEqual(len(x[i]),2*size)
            for (_,a),(_,r),(_,old) in zip(x[i][:size],x[i][size:],y[i]):
                self.assertEqual((a['orders'],a['k']),(r['orders'],r['k']))
                self.assertEqual((a['calls'],a['at']),(old['calls'],old['found_at']))
                self.assertEqual([d['orders'] for d in a['details']],old['routes'])
                for item in [a,r]:
                    if item['details']:
                        v=verify_free(s,b['limits'],[d['orders'] for d in item['details']],item['orders'],item['free'])
                        self.assertAlmostEqual(sum(d['km'] for d in v),item['km'])
                counts[bool(a['details']),bool(r['details'])]+=1
                if r['details'] and not a['details']:self.assertTrue(any(q['shift']>1e-7 for q in r['details']))
        self.assertEqual(counts,Counter({(True,True):254,(False,True):24,(False,False):312}))
    def test_replay(self):
        self.assertEqual(check_all('outcome','frozen'),4045)
    def test_obstructions(self):
        self.assertEqual([int(a['i']) for a in self.main if int(a['gain'])],[4,19,20,22,29,40,46])
        for a in self.main:
            if not int(a['gain']):continue
            self.assertEqual((a['base'],a['extra']),('3','2'))
            i=int(a['i'])
            s,b,g,p,t=self.data[i]
            w=self.opt[a['pure']]['plan']
            d=OLD if i in (20,22,29,40) else HERE
            proof={20:'proof_d',22:'proof_d',29:'proof_d',40:'proof_b'}.get(i,'proof_e')
            verifier={20:'reverse_final',22:'reverse_d',29:'reverse_d',40:'reverse_b'}.get(i,'reverse_e')
            f=d/proof/f'obstructions_{i}.json'
            ob=read(f)
            rev=read(d/verifier/f'check_{i}.json')
            self.assertEqual(sha(f),rev['input_sha'])
            self.assertEqual(sorted(b['limits']),ob['orders'])
            self.assertEqual(rev['partitions'],1<<(len(t)-1))
            self.assertEqual(ob['remaining'],rev['left'])
            for k,v in w['late'].items():
                self.assertLessEqual(v,(b['limits'][int(k)] if d==OLD else 0)+1e-7)
            if i==20:self.assertEqual(rev['left'],252)
            else:self.assertFalse(rev['left'])
    def test_residual(self):
        for i in [2,20,26,32]:
            a=read(HERE/'search_a'/f'res_{i}.json')
            b=read(HERE/'reverse_a'/f'res_{i}.json')
            for z in (a,b):
                self.assertEqual(z['left'],z['done'])
                self.assertEqual(z['sha'],sha(OLD/'proof_d'/f'obstructions_{i}.json'))
            self.assertEqual(a['masks'],b['masks'])
            self.assertEqual(len(a['masks']),36 if i==32 else 0)
    def test_fleet(self):
        self.assertEqual(len(self.tours),1144)
        for ix,q in self.tours.items():
            a=self.opt[ix]
            s=self.data[a['i']][0]
            self.assertEqual(prove(s.e.s,a['plan'],q)[0],q['num'])
    def test_bad_chain(self):
        ix='364'
        v=copy.deepcopy(self.tours[ix])
        v['buses'][0]+=v['buses'].pop()
        v['num']-=1
        with self.assertRaises(ValueError):prove(self.data[24][0].e.s,self.opt[ix]['plan'],v)
    def test_guard(self):
        self.assertEqual(len(self.detail),64*48)
        for row in self.detail:
            p,w=[self.opt[row[k]]['plan'] for k in ['pure','chosen']]
            self.assertTrue(compliant(w,p))
            self.assertLessEqual(w['delay'],float(row['limit'])+1.e-7)
            self.assertTrue(not int(row['fixed']) or w['locked'])
            if row['fleet']!='any':self.assertLessEqual(int(row['fleet_after']),int(row['fleet_before']))
        self.assertEqual([sum(int(a[k]) for a in self.main) for k in ('base','extra','fleet_before','fleet_after','ontime','shared','co','shifted')],[177,170,168,162,1237,34,19,34])
    def test_case26(self):
        u,v=[self.opt[ix]['plan'] for ix in ('373','375')]
        self.assertEqual((u['extra'],v['extra'],v['co'],v['changed'],u['changed']),(3,2,0,0,0))
        self.assertAlmostEqual(v['km']-u['km'],.13215185591832324)
        self.assertFalse(compliant(v,u))
    def test_old(self):
        for row in rows('outcome/totals.csv'):
            if row['arm']=='old_extra' and row['fixed']=='0' and row['limit']=='5':
                self.assertEqual((row['gain'],row['shared'],row['shifted']),('6','100','127'))
                self.assertAlmostEqual(float(row['km_delta']),-163.74215750591134)
                return
        self.fail('missing old')
if __name__=='__main__':unittest.main()
