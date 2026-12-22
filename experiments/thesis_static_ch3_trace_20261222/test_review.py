"""Regression checks on frozen audit evidence, no decoder or search required."""
import hashlib, unittest, json, csv, collections, math
from pathlib import Path
D=Path(__file__).resolve().parent
root=D.parents[1]
def load(f):return json.loads((D/f).read_bytes())
def tab(f):
    with (D/(f+'.csv')).open(encoding='utf-8-sig')as h:return list(csv.DictReader(h))
def lines(f):return [json.loads(x)for x in (D/(f+'.jsonl')).read_text().splitlines()]
def sha(p):
    h=hashlib.sha256()
    with p.open('rb')as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()
class Review(unittest.TestCase):
    def test_inputs(self):
        for group in ('audit_a','archived_a','check_a','progress_b'):
            files=load(group+'/inputs.json')
            for p,h in files.items():self.assertEqual(sha(root/p),h,p)
        f,=(root/'deliverables/学位论文_20261209').glob('*绪论综述扩充与模型衔接稿*docx')
        self.assertEqual(sha(f),load('word.json')['sha'])
    def test_training(self):
        self.assertEqual(len(tab('audit_a/epochs')),45)
        self.assertEqual([int(x['chosen'])for x in tab('audit_a/training')],[14,11,15])
        ids=tab('audit_a/ids')
        self.assertEqual(len(set(x['sha']for x in ids)),673)
        self.assertTrue(all(int(r[k])==0 for r in tab('audit_a/overlap') for k in ['full','od','order']))
    def test_tables(self):
        a=tab('archived_a/cells')
        self.assertEqual(len(a),28)
        for r in a:
            self.assertLessEqual(abs(float(r['word'])-float(r['actual'])),.5*10**(-len(r['word'].split('.')[1]))+1e-9)
        x=tab('archived_a/routes')
        self.assertEqual(len(x),704)
        self.assertEqual({(r['i'],r['arm'],r['stage'])for r in x if float(r['over_s'])>6e-6},
                         {(r['i'],r['arm'],r['stage'])for r in tab('check_a/tolerance')})
        self.assertEqual(sum(float(r['over_s'])>6e-6 for r in x),5)
        self.assertLess(max(float(r['over_s'])for r in x),.36)
    def test_actions(self):
        key=lambda r:(r['seed'],r['role'],r['i'])
        x={key(r):r for r in lines('policies_b/raw')}
        self.assertEqual(len(x),288)
        self.assertEqual([k for k,v in x.items()if 'error'in v],[(1234,'init',16)])
        g={key(r):r for r in lines('policies_b/guard')}
        self.assertEqual(set(g),{k for k,v in x.items() if v['loop']})
        b=[k for k in x if k[1]=='best']
        self.assertEqual(len(b),96)
        self.assertEqual(sum(x[k]['unhandled']for k in b),38)
        self.assertEqual(sum(g.get(k,x[k])['done']-x[k]['done']for k in b),27)
        for k in b:
            r=x[k]
            self.assertEqual(r['paths'],load('../p0_20261207/road_results/scene_%03d.json'%k[2])[str(k[0])]['initial']['routes'])
        strict=lines('strict_a/actions')
        self.assertEqual({key(r) for r in strict},{k for k in x if k[1]!='last'})
        self.assertTrue(all(r['unhandled']==0 for r in strict))
        self.assertEqual([sum(r['done'] for r in strict if r['role']==v)for v in ('init','best')],[2048,4372])
        trace=load('test_a/trace.json')
        self.assertEqual([trace[v][-1]['allowed']for v in ['False','True']],[[],[62]])
    def test_separate_budget(self):
        a=tab('check_a/extra3')
        self.assertEqual(len(a),512)
        d=collections.Counter()
        for r in a:d[r['i']]+=int(r['end'])*(1 if int(r['seed']) else -3)
        self.assertEqual(collections.Counter(d.values()),{0:124,-1:2,3:2})
    def test_archive(self):
        x=tab('progress_b/runs')
        ids={(int(r['n']),int(r['i']),r['method'],int(r['repeat']))for r in x}
        full={(n,i,m,j)for n in (25,50,100,200) for i in range(200) for m,c in [('GA',5),('SA',5),('DRL',1)]for j in range(c)}
        self.assertEqual(len(ids),len(x));self.assertEqual(full-ids,{(200,52,'SA',4)})
        self.assertFalse(ids-full)
        s=load('progress_b/summary.json')
        self.assertEqual(s['records'],8799);self.assertEqual(s['scip_cases'],53)
        self.assertEqual(len(tab('progress_b/missing')),28)
        for r in tab('check_a/paired199'):
            self.assertLessEqual(float(r['low']),float(r['diff']))
            self.assertGreaterEqual(float(r['high']),float(r['diff']))
            self.assertEqual(sum(int(r[k])for k in ['up','tie','down']),199)
            if r['metric'] in ('total','ontime_cargo'):
                self.assertEqual(float(r['low'])*float(r['high'])>0,True)
                self.assertEqual(float(r['low'])>0,r['metric']=='total')
if __name__=='__main__':unittest.main()
