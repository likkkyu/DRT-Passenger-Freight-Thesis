"""Read-only tests on authentic archive data. No new evaluations."""
from protocol import *
import unittest
from report import cell
import numpy as np

class ArchiveTest(unittest.TestCase):
    def test_inputs(self):
        verify_inputs()
        seen=set()
        for n in SIZES:
            rows=dataset(n)
            ids={r['scenario'] for r in rows}
            self.assertTrue(seen.isdisjoint(ids))
            seen.update(ids)
            self.assertEqual(sum('reference' in r for r in rows),ORIGINAL[n])
            self.assertEqual(len({seed_for(n,i,m,r) for i in range(CASES)
                       for m in ('GA','SA') for r in range(REPEATS[m])}),2000)
        self.assertEqual(len(seen),804)

    def test_five_seeds(self):
        self.assertEqual(REPEATS,dict(DRL=1,SCIP=1,GA=5,SA=5))
        seeds=[seed_for(n,i,m,r) for n in SIZES for i in range(CASES)
               for m in ('GA','SA') for r in range(REPEATS[m])]
        self.assertEqual(len(set(seeds)),8000)

    def test_detect_anchor_drift(self):
        sample=dataset(25)[0]
        rec=read(ROOT/'outputs/wtc_four_20261221/preflight_mac/raw/25/000_DRL_0.json')
        profile=config(25)['profile']
        rec['stats']['tensor_objective']=rec['audit']['objective']
        validate(rec,sample,'DRL',0,profile,rec['run_id'],True)
        rec['stats']['calls']+=1
        rec['stats']['reference_match']=False
        with self.assertRaises(ValueError):
            validate(rec,sample,'DRL',0,profile,rec['run_id'],True)
        rec['stats']['tensor_objective']+=1
        with self.assertRaises(AssertionError):
            validate(rec,sample,'DRL',0,profile,rec['run_id'],True)

    def test_metrics(self):
        for n,target in zip(SIZES,[697,1428,9392,19824]):
            rows=dataset(n)
            archive=[json.loads(l) for l in (TIMING/f'times{n}.jsonl').read_text().splitlines()]
            a=sorted([r for r in archive if r['arm']=='DRL'],key=lambda r:r['i'])
            docs=[]
            for rec in a:
                row=rows[rec['i']]
                self.assertEqual(rec['scenario'],row['scenario'])
                check=replay(row['sample'],rec['actions'],n,config(n)['profile'])
                self.assertEqual(check,rec['audit'])
                docs.append([dict(audit=check,elapsed_s=rec['seconds'],cpu_s=rec['cpu'])])
            w=np.random.default_rng(12).multinomial(len(a),[1/len(a)]*len(a),size=1000)
            value,rates=cell(docs,w,n,'DRL','archive')
            self.assertAlmostEqual(value['service_pct'],100*target/(n*len(a)))
            self.assertEqual(value['served_seed_avg'],target)
            self.assertEqual(len(rates),ORIGINAL[n])
            self.assertLess(value['low_pct'],value['high_pct'])

    def test_reject_bad_routes(self):
        sample=dataset(25)[0]['sample']
        for seq in ([1,26,0]+[51]*24, [1,0]+[51]*24, [51]*24, [51]*26):
            with self.assertRaises(AssertionError):
                replay(sample,seq,25,config(25)['profile'])

if __name__=='__main__':
    unittest.main()
