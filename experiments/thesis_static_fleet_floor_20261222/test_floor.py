"""Re-read the original and diagnostic outputs, including failed comparisons."""
from clocks import *
import unittest
def rows(fn):
    with (D/fn).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def lines(fn):return list(map(json.loads,(D/fn).read_text().splitlines()))
class FloorTests(unittest.TestCase):
    def test_provenance(self):
        v=read(ROOT/S/'summary.json')
        self.assertEqual(read(D/'restore_b/original.log'),read(ROOT/S/'verification.json'))
        for k,h in [('cases.pt','scenario_sha256'),('protocol.json','protocol_sha256'),('rows.jsonl','rows_sha256')]:self.assertEqual(sha(ROOT/S/k),v[h])
        files=rows('restore_b/sources.csv')
        self.assertEqual(len(files),10)
        for row in files:self.assertEqual(sha(ROOT/row['file']),row['original'])
        self.assertEqual(sum(int(r['substituted']) for r in files),3)
    def test_steps(self):
        b=lines('restore_b/rows.jsonl');z=lines('by_step/cases.jsonl')
        u={(r['i'],r['f'],r['m']):r for r in z}
        self.assertEqual((len(b),len(u),len(z)),(256,140,140))
        diff=loss=0
        for q in b:
            k=q['instance'],q['cap'],q['minimum']
            old=R[k]
            self.assertEqual(old['pool_only'],q['pool_only'])
            diff+=old['plan']!=q['plan']
            loss+=old['plan']['completed']-q['plan']['completed']
            self.assertEqual(k in u,old['steps']!=q['steps'])
            self.assertEqual(old['plan'],u.get(k,q)['plan'])
            self.assertEqual(old['steps'],u.get(k,q)['steps'])
        self.assertEqual((diff,loss),(34,72))
    def test_times(self):
        a=lines('revised_a/times.jsonl')
        self.assertEqual(len(a),496)
        for v in a:
            i=v['i'];f=v['cap'];m=v['m']
            r=R[i,f,m][v['kind']];z=dict(routes=r['routes'],chains=v['chains'])
            self.assertNotEqual(i,3)
            extract(i,z,f,m,0.)
            for u,b in zip(v['chains'],r['chains'],strict=True):
                for (j,(dep,st,end)),(k,(d,s,t)) in zip(u,b,strict=True):
                    self.assertEqual(k,j)
                    self.assertLess(max(abs(l-y) for l,y in zip(st,s)),EPS)
        fixes=read(D/'route_a/plans.json')
        self.assertEqual(len(fixes),16)
        for v in fixes:
            f,m=v['f'],v['m']
            old=extract(3,R[3,f,m][v['kind']],f,m)
            new=extract(3,v,f,m,0.)
            self.assertEqual((old['served'],old['timely']),(new['served'],new['timely']))
            self.assertGreater(old['err']['ride'],0.)
    def test_min_shift(self):
        versions=read(D/'route_a/choices.json')
        self.assertEqual(len({tuple(v['nodes']) for v in versions}),248)
        self.assertFalse(any(v['same_order'] for v in versions))
        for v in versions:extract(3,dict(routes=[v['nodes']],chains=[[(0,v['cert'])]]),1,4,0.)
        for v,expected in zip(read(D/'bounds_a/plans.json'),(8.22234593,15.91862993),strict=True):
            self.assertAlmostEqual(v['max_abs'],expected,places=6)
            if v['no_early']:self.assertTrue(all(time>=-EPS for u,time in v['changes'].items() if int(u)<=50))
    def test_pools(self):
        ledger=rows('pool_a/selected.csv')
        self.assertEqual(sum(int(r['match']) for r in rows('proof_a/proof.csv')),len(ledger))
        index={(int(r['i']),float(r['tol']),int(r['cap']),int(r['m']),r['condition']):r for r in ledger if int(r['sets'])}
        for v in lines('pool_a/solutions.jsonl'):
            i,f,m,t,c=v['i'],v['f'],v['m'],v['tol'],v['condition']
            q=index.pop((i,t,f,m,c))
            data=extract(i,v,f,m,t)
            self.assertEqual((len(data['served']),data['vehicles'],data['trips']),tuple(int(q[k]) for k in ('total','fleet','trips')))
            base=R[i,f,4]['plan']
            ref=extract(i,base,f,4)
            if c=='pax_trips':self.assertTrue(all(a in v['routes'] for a in base['routes'] if set(a)&pax(i)))
            if c=='pax_ids':self.assertTrue(ref['p'].keys()<=data['p'].keys())
            if c=='all_ids':self.assertTrue(ref['served']<=data['served'])
        self.assertFalse(index)
    def test_protected(self):
        for v in read(D/'locked_a/changes.json'):
            i,f,t=v['i'],v['cap'],v['tol'];a=R[i,f,4]['plan']
            if t==0:a=assign(i,a['routes'],[[j for j,_ in ch] for ch in a['chains']],0.)
            b=extract(i,v,f,v['m'],t);z=extract(i,a,f,4,t)
            self.assertTrue(z['p'].items()<=b['p'].items() and z['c'].items()<=b['c'].items())
            for j,ch in enumerate(a['chains']):self.assertTrue(all(json.loads(json.dumps(stop)) in v['chains'][j] for stop in ch))
        p=read(D/'fixed_a/plans.json')
        self.assertEqual(len(p),3)
        for v in p:
            i,f=v['i'],v['f']
            a=extract(i,R[i,f,4]['plan'],f,4);b=extract(i,v,f,4,0.)
            self.assertEqual((a['trips'],a['vehicles'],a['p'].keys()),(b['trips'],b['vehicles'],b['p'].keys()))
            self.assertEqual(len(b['timely']-a['timely']),1)
            for orders in ('p','c'):
                for k,rec in a[orders].items():
                    self.assertLess(max(abs(x-y) for x,y in zip(rec[:2],b[orders][k][:2])),EPS)
if __name__=='__main__':unittest.main()
