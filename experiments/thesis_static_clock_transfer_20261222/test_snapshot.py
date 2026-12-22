"""Offline regression checks, Python standard library only. No optimizer, network or model imports."""
import csv,json,unittest
from pathlib import Path
D=Path(__file__).resolve().parent
def rows(f):
    with (D/f).open(encoding='utf-8-sig') as src:return list(csv.DictReader(src))
def total(rr,k):return sum(int(r[k]) for r in rr)
def lines(f):return list(map(json.loads,f.read_text().splitlines()))
class Snapshot(unittest.TestCase):
    def test_splits(self):
        pools={}
        for r in rows('scope_a/samples.csv'):
            pools.setdefault(r['name'],set()).add(r['sha'])
        self.assertEqual(len(pools),7)
        self.assertTrue(pools['native256']<pools['native512'])
        self.assertTrue(pools['native128'].isdisjoint(pools['native512']))
        for row in rows('scope_a/overlap.csv'):
            if row['run']==row['other']:
                for k in ['train_valid','own_train_test','own_valid_test']: self.assertEqual(int(row[k]),0)
    def test_plane(self):
        v=rows('actions_a/actions.csv')
        self.assertEqual(len(v),128+764)
        for r in v:
            self.assertEqual(int(r['done'])+int(r['reject']),int(r['n']))
            self.assertEqual((r['short'],r['zeros']),('0','0'))
        for tag,n in [('dev',256),('formal',8404)]:
            data=rows('euclid_a/'+tag+'.csv')
            self.assertEqual(len(data),n)
            for r in data:
                self.assertLess(abs(float(r['diff_J'])),1e-6)
                for k in ('done','missed','rejected','trips'): self.assertEqual(float(r['diff_'+k]),0)
    def test_paired_traces(self):
        h={(r['name'],int(r['i'])):r['sha'] for r in rows('scope_a/samples.csv')}
        for src,log,n,expected in [('validation_check','verification',32,(3,33,11,10,10,5,12,0)),
                                   ('archive_check','archived',128,(5,92,45,16,12,12,26,5))]:
            rr=rows(src+'/cases.csv')
            self.assertEqual(len(rr),3*n)
            self.assertEqual(tuple(total(rr,k) for k in ('different','old_missing','d_pax','d_goods','d_ontime','d_trips','d_rejected','d_withdraw')),expected)
            index={(int(r['seed']),int(r['i'])):r for r in rr}
            self.assertEqual(len(index),len(rr))
            for s in (1234,4321,8765):
                records=lines(D/log/f'seed{s}.jsonl')
                self.assertEqual(len({v['i'] for v in records}),n)
                for v in records:
                    r=index[s,v['i']]
                    self.assertTrue(v['same'])
                    a,b=v['before'],v['after']
                    self.assertEqual(a['paths'],b['paths'][:len(a['paths'])])
                    self.assertEqual(b['events'],[])
                    self.assertEqual(a['J'],v['reference'])
                    if a['events']:
                        e=a['events'][0]
                        self.assertTrue(v['rerun'])
                        self.assertEqual(e['pending'],int(r['old_missing']))
                        self.assertEqual(e['finite'],e['pending']+1)
                        self.assertEqual(sum(x['finite']>0 for x in a['events']),7)
                        self.assertEqual(b['act'][e['t']],e['next_action'])
                    else:self.assertEqual(a['paths'],b['paths'])
                    for p,x in [('old_',a),('new_',b)]:
                        self.assertEqual(x['hash'],h[r['source'],v['i']])
                        self.assertTrue(x['audit']['valid'])
                        picked=[k for route in x['paths'] for k in route if 1<=k<=50]
                        self.assertEqual(len(set(picked)),len(picked))
                        rem=50-len(picked)-x['act'].count(101)-x['force']
                        self.assertEqual(rem,int(r[p+'missing']))
                        if p=='new_':self.assertEqual(rem,0)
                        self.assertAlmostEqual(x['J'],float(r[p+'scalar'])+175*rem+float(r[p+'ot']),delta=.004)
    def test_clock(self):
        for v in rows('narrow/summary.csv'):
            self.assertEqual(v['small'],v['old'])
            self.assertAlmostEqual(float(v['small_J']),float(v['old_J']),delta=.0003)
        checks=json.loads((D/'cause_a/paths.json').read_text())
        self.assertEqual(len(checks),8)
        for r in checks:
            self.assertEqual([m['allowed'] for m in r['masks']],[[True,True],[False,True]])
            self.assertLess(.036,r['proposed'][0]['minimal'])
            self.assertLessEqual(r['proposed'][0]['minimal'],.36)
            self.assertEqual(r['proposed'][1]['minimal'],0)
    def test_signal(self):
        for k in range(3):
            self.assertEqual((D/'signal_map'/f'batch_{k}.json').read_bytes(),(D/'signal_b'/f'batch_{k}.json').read_bytes())
        for path,n,hits in [('signal_b',32,4),('signal_control',8,0)]:
            data=rows(path+'/pairs.csv')
            self.assertEqual(len(data),n)
            self.assertEqual(sum(abs(float(r['change']))>.001 for r in data),hits)
            self.assertEqual(total(data,'opposite'),0)
if __name__=='__main__':unittest.main()
