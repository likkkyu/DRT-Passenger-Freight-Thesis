from replay import *
import unittest
def data(n):
    with (D/n).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
class Audit(unittest.TestCase):
    def test_sources(self):
        for p in D.glob('*/inputs.json'):
            for name,h in json.loads(p.read_text()).items():
                self.assertEqual(hashlib.sha256((E/name).read_bytes()).hexdigest(),h,name)
        w,=(E.parent/'deliverables/学位论文_20261209').glob('*绪论综述扩充与模型衔接稿*docx')
        self.assertEqual(hashlib.sha256(w.read_bytes()).hexdigest(),read(D/'word.json')['sha256'])
    def test_tables(self):
        tab=data('check_a/comparison.csv')
        self.assertEqual(Counter(r['status']for r in tab),{'ok':249,'half':15})
        for file,n in [('runs',128),('results',384)]:
            vals=data('again_a/'+file+'.json.csv')
            self.assertEqual(len(vals),n)
            self.assertTrue(all(v['same_routes']=='1'and not v['changed'] for v in vals))
        x=data('full_b/pairs.csv')
        self.assertEqual(len(x),128)
        self.assertEqual([sum(int(v[k])for v in x)for k in ('pax','cargo','ride_gt5','lost','gain')],[3815,2501,1125,12,21])
        self.assertEqual([sum(float(v['km'])*d>Z for v in x)for d in [1,-1]],[118,9])
    def test_identity(self):
        t=data('roads_a/models.csv')
        z=data('full_b/reference.csv')
        self.assertEqual(len(set((v['seed'],v['i'])for v in t)),384)
        for v in [w for w in t if w['main']=='1' and w['seed']=='1234']:
            r,=[y for y in z if y['i']==v['i'] and y['arm']=='neural']
            for k in ('lost','new','co','goods','timely','pax','trips','km'):self.assertEqual(v[k],r[k])
        self.assertEqual(Counter(v['missing']for v in data('roads_a/coverage.csv')),{'0':814,'1':102,'2':34,'3':8})
    def test_counts(self):
        x=data('proof_a/upper.csv')
        self.assertTrue(all(v['prior']==v['keep_all'] for v in x))
        for b in ['0','5']:
            a=[v for v in x if v['b']==b]
            self.assertEqual(len(a),32)
            self.assertEqual(sum(int(v['min_dropped'])for v in a),3 if b=='0' else 2)
        f=data('tables_a/flow.csv')
        self.assertEqual(len(set((r['i'],r['id'],r['reorder'])for r in f)),1258)
        self.assertEqual(sum(r['role0']!='out' and r['role1']=='added' and r['reorder']=='0' for r in f),96)
    def test_clocks(self):
        f=read(E/'thesis_review_20261213/shift.json')
        z=read(D/'co_a/witnesses.json')
        self.assertEqual(len(z),512)
        for i in ix:
            s=sample(i);a=base(s);start=[t.start for t in a.rows]
            for l in (0,5):
                sr,=[r for r in f if r['scene']==i and r['lim']==l and r['mode']=='both']
                ref=replay(s,sr['routes'],start)
                for mode in ['open','preserve']:
                    results={r['rule']:r for r in z if r['i']==i and r['b']==l and r['mode']==mode}
                    self.assertEqual(len(results),4)
                    self.assertEqual(len(set((r['done'],r['ok'])for r in results.values())),1)
                    for rule,row in results.items():
                        q=replay(s,row['routes'],start)
                        self.assertLessEqual(q.excess,Z)
                        self.assertTrue(all(x.seq==y.seq and x.end<=y.end+Z for x,y in zip(q.rows,a.rows)))
                        d=delta(a,q)
                        self.assertTrue(d.max()<=l+Z and d[:,0].min()>=-Z)
                        ok={k for k,v in q.g.items()if max(v[3:])<=Z}
                        self.assertEqual((q.n,len(ok),len(q.co),len(q.co&ok)),tuple(row[k]for k in ['done','ok','co','co_ok']))
                        self.assertAlmostEqual(q.dist-a.dist,row['extra'])
                        if mode=='preserve':
                            self.assertEqual(ref.g.keys(),q.g.keys())
                            self.assertTrue(ref.ok<=ok)
                        self.assertLessEqual(results['shortest']['extra'],row['extra']+Z)
                        self.assertTrue(results['least']['co']<=row['co']<=results['most']['co'])
if __name__=='__main__':unittest.main()
