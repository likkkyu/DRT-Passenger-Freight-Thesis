"""Run without torch. Check sources, states, pair balance, strict replay and constructed counterexamples."""
import unittest,hashlib,subprocess
from protect import *
def rows(f):
    with (D/f).open(encoding='utf-8-sig') as s:return list(csv.DictReader(s))
class Audit(unittest.TestCase):
    def test_sources(self):
        checked=set()
        for path in D.glob('*/code.json'):
            cfg=read(path)
            for name,h in cfg['files'].items():
                key=(cfg['commit'],name,h)
                if key in checked:continue
                b=subprocess.check_output(['git','-C',str(D),'show',cfg['commit']+':'+name])
                self.assertEqual(hashlib.sha256(b).hexdigest(),h)
                checked.add(key)
        self.assertEqual(len(set(k[0] for k in checked)),3)
    def test_calibration(self):
        for n,m in ((100,256),(200,64)):
            d=read(D/f'cal{n}/samples.json')
            self.assertEqual(len(set(d['train1'])),1024)
            self.assertEqual(len(set(d['valid'])),500)
            self.assertEqual(d['calibration'],d['valid'][:m])
            self.assertTrue(set(d['train1']).isdisjoint(d['valid']))
            self.assertEqual(d['valid'][:18],[x['sha'] for x in dataset(n)])
            r=read(D/('linear100' if n==100 else 'cal200')/'report.json')
            self.assertLess(max(map(abs,r['delta'].values())),1e-5)
        self.assertEqual(read(D/'linear100/samples.json'),read(D/'cal100/samples.json')['calibration'])
        self.assertGreater(read(D/'cal100/report.json')['delta']['cargo_delay_cost_raw'],436)
    def test_four_models(self):
        raw=rows('results/cases.csv')
        self.assertEqual(len(raw),72)
        self.assertEqual(sum(int(r['raw_short']) for r in raw),55)
        self.assertEqual(sum(int(r['raw_missing']) for r in raw),136)
        self.assertEqual(sum(int(r['raw_inroute']) for r in raw),1600)
        self.assertEqual(sum(r['raw_strict']=='ok' for r in raw),9)
        for n,e in ((100,9),(100,10),(200,6),(200,7)):
            record=list(pairs(n,e))
            self.assertEqual(len(record),18)
            for r in record:
                kept=next(q for q in raw if [int(q[k]) for k in ('n','epoch','i')]==[r[k] for k in ('n','epoch','i')])
                for k,v in r.items():self.assertEqual(str(v) if v is not None else '',kept[k])
                self.assertEqual(r['guard_missing'],0)
                self.assertEqual(r['raw_retained'],r['guard_retained'])
                self.assertEqual(r['raw_retained_pax'],r['guard_retained_pax'])
            for i,old in enumerate(read(D/f'jul13n{n}e{e}/raw_0.json')):
                a=plan(n,e,i)
                for k in ('pi','hist','sha','J'):self.assertEqual(a[k],old[k])
    def test_dead_end(self):
        for key in ['primary','alternate']:
            m=read(D/key/'masks.json')
            self.assertEqual(len(m),204)
            self.assertTrue(all(q['available']==[401] and q['previous']==294 for q in m[6:-1]))
            self.assertEqual(m[-1]['available'],[0])
            self.assertEqual(len({v['current'] for v in m[6:]}),1)
            self.assertEqual(read(D/key/'state.json')['available_if_min1'],[0])
        for key in ['mask_a','mask_b']:
            t=read(D/key/'result.json')
            self.assertTrue(t['finished'] and t['mask_allowed'] and t['steps']==t['total']==351)
            self.assertEqual((t['first_choice'],t['other'],t['rank']),(17,167,28))
            self.assertEqual(read(D/key/'prefix.json')[3]['proba'].get('173',0)>0,True)
    def test_routes(self):
        x=dataset(200)[0]
        for f in ['insert/witness.json','goods_b/combined.json']:
            w=read(D/f)
            z=evaluate(x,w['actions'],Scenario(200,34))
            for k in ('km','pax','trips','cargo','cargo_ontime'):self.assertEqual(z[k],w['checked'][k])
        vals=rows('stable/cases.csv')
        self.assertEqual([sum(int(v[k])>0 for v in vals) for k in ('choices','preserve_pax','fixed','fixed_timely')],[37,35,25,24])
        self.assertEqual(sum(int(v['tested']) for v in vals),40488)
        self.assertEqual(sum(int(r['fixed_timely']) for r in vals),212)
        tab=rows('all_goods/timely.csv')
        self.assertEqual(len(tab),212)
        self.assertEqual(sum(float(r['shared_km'])>0 for r in tab),8)
        self.assertEqual(len({r['sha'] for r in tab if float(r['shared_km'])>0}),1)
        data={n:dataset(n) for n in (100,200)}
        for row in tab:
            n,e,i,k,j,l=(int(row[z]) for z in ('n','epoch','i','freight','position','delivery'))
            s=data[n][i]
            _,trips=verify(plan(n,e,i),s,n)
            a=trips[-1];z=a[:j]+[k]+a[j:]
            b=z[:l]+[k+n]+z[l:]
            m=evaluate(s,actions(trips[:-1]+[b],n),Scenario(n,(n+5)//6))
            self.assertEqual(m['trips'],len(trips))
            t,u=times(s,a),times(s,b)
            self.assertLess(max(abs(u[v]-t[v]) for v in t),1e-10)
            self.assertLessEqual(u[k+n],s['time_windows'][k+n-1][1]+1e-12)
            self.assertFalse(s['node_type'][k-1])
    def test_interventions(self):
        data=dataset(200)
        for r in rows('partial/summary.csv'):
            trace=read(D/'partial'/(r['name']+'.json'))
            self.assertEqual(sum(v['old']!=v['choice'] for v in trace['steps']),int(r['changed']))
            for i,v in enumerate(trace['trace']):
                q=plan(200,7,i)
                if i:self.assertEqual(q['hist'],v['hist'])
                else:
                    self.assertEqual(q['hist'][:3],v['hist'][:3])
                    for u in trace['steps']:
                        self.assertEqual(v['hist'][u['t']]['action'],u['choice'])
                        self.assertGreater(u['p'],0)
                    checked,rt=verify(v,data[i],200)
                    self.assertEqual(checked['withdraw'],3)
                    self.assertEqual(checked['after'],'ok')
                    self.assertEqual(checked['retained'],int(r['retained']))
                    self.assertEqual(checked['retained_pax'],int(r['retained_pax']))
                    self.assertEqual(len(rt),int(r['trips']))
                    self.assertEqual(sum(len(t)>=8 for t in rt),len(rt)-1)
                    if r['name']=='one_173':
                        self.assertEqual(v['pi'][3],173)
                        self.assertEqual(checked['retained'],170)
if __name__=='__main__':unittest.main()
