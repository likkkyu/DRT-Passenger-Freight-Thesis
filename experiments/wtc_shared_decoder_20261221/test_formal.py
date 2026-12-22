"""Read-only checks for calibration records, workload assignment and reporting."""
from copy import deepcopy
import unittest
from experiment import (CAL, DEV_LIMIT, SIZES, METHODS, THREADS, read, config, sha,
                        seeds, pilot, POPULATION)
from formal_worker import REPEATS, indices, order
from budget import pair, validate, percentile75
from formal_report import detail, aggregate, cutoff


class FormalTests(unittest.TestCase):
    def test_partition(self):
        all_seeds=set()
        jobs=set()
        for n in SIZES:
            group=[indices(n,j) for j in range(THREADS)]
            self.assertTrue(all(len(x)==50 for x in group))
            self.assertEqual(sorted(sum(group,[])),list(range(200)))
            for i in range(200):
                calls=list(order(n,i))
                self.assertEqual(len(calls),11)
                self.assertEqual(sorted(m for m,r in calls),sorted(['DRL']+['GA','SA']*REPEATS))
                jobs.update((n,i,m,r) for m,r in calls)
                for r in range(REPEATS):
                    init,ga=seeds(n,i,r,'GA',False)
                    same,sa=seeds(n,i,r,'SA',False)
                    self.assertEqual(same,init)
                    all_seeds.update((init,ga,sa))
        self.assertEqual(len(jobs),8800)
        self.assertEqual(len(all_seeds),12000)
        self.assertEqual(pilot.POP,POPULATION)
        self.assertEqual(percentile75([3.,1.,4.,2.]),3.25)

    def setUp(self):
        self.row=read(CAL/'data_25.json')[0]
        self.records={m:read(CAL/'raw'/'25'/f'0_{m}.json') for m in METHODS}
        self.cfg=config(25)['profile']

    def check(self,rec):
        return validate(self.row,rec,rec['method'],0,DEV_LIMIT[25],sha(CAL/'manifest.json'),True,self.cfg)

    def test_saved_and_tampered(self):
        for rec in self.records.values():
            self.assertTrue(self.check(rec))
        a,b=self.records['GA'],self.records['SA']
        pair(a,b)
        corrupted=deepcopy(a)
        corrupted['init_sha']='not the seed'
        with self.assertRaises(AssertionError):
            self.check(corrupted)
        with self.assertRaises(AssertionError):
            pair(corrupted,b)
        corrupted=deepcopy(b)
        corrupted['trace'][0][3]='not the first plan'
        with self.assertRaises(AssertionError):
            pair(a,corrupted)
        corrupted=deepcopy(b)
        corrupted['stats']['accepted']+=1
        with self.assertRaises(AssertionError):
            self.check(corrupted)

    def test_exclude_late_even_when_better(self):
        rec=self.records['GA']
        self.assertEqual(rec['late'],1)
        rec['trace'][-1][1]=rec['best']['score']-1000
        eligible=self.check(rec)
        self.assertEqual(min(x[1] for x in eligible),rec['best']['score'])
        rec['best']['submit_ns']=rec['trace'][-1][0]
        with self.assertRaises(AssertionError):
            self.check(rec)

    def test_missing_is_distinct_from_zero(self):
        rec=self.records['DRL']
        self.assertIsNone(aggregate(25,'DRL',12,[],'test',1)['service_pct'])
        rec['best']=None
        rec['no_submit']=True
        rec['trace'][0][0]=12000000001
        rec.update(completed=0,unique=0,late=1,elapsed_s=12.1)
        self.assertEqual(self.check(rec),[])
        entry=detail(self.row,rec)
        self.assertEqual(entry['pn']+entry['cn'],25)
        agg=aggregate(25,'DRL',12,[entry],'test',1)
        self.assertEqual(agg['service_pct'],0)
        self.assertIsNone(agg['mean_objective'])

    def test_mean_not_best(self):
        data=[]
        for r in range(REPEATS):
            value=detail(self.row,self.records['GA'])
            value.update(total=25 if r==0 else 10,repeat=r)
            data.append(value)
        self.assertIsNone(aggregate(25,'GA',12,data[:-1],'test',1)['service_pct'])
        self.assertEqual(aggregate(25,'GA',12,data,'test',1)['service_pct'],52.)

    def test_cutoff_and_ties(self):
        t=[[1000000000,2.,10,'a'],[2000000000,2.,12,'b'],[2000000001,1.,8,'c']]
        self.assertEqual(cutoff(t,.5),(0,0,0,None))
        self.assertEqual(cutoff(t,2.),(2,2,10,2.))
        self.assertEqual(cutoff(t,4.),(3,3,8,1.))


if __name__=='__main__':
    unittest.main()
