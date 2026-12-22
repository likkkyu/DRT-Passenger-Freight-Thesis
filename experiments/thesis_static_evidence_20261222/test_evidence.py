"""Mutation checks on copies only. Run from here with python3 -B -m unittest."""
from copy import deepcopy
import gzip
import json
import unittest
import verify as v

class Guards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(v.F/'n25.jsonl.gz','rt') as f:
            cls.row=json.loads(next(f))
        cls.profile=json.loads((v.ROOT/json.loads((v.F/'index.json').read_bytes())['config']['25']).read_bytes())['profile']
        cls.sa=json.loads((v.LOCAL/'raw/25/000_SA_0.json').read_bytes())
        cls.run_id=v.sha(v.LOCAL/'manifest.json')

    def validate(self, value):
        return v.run_check(value,self.row,self.profile,None,self.run_id)

    def test_valid(self):
        a,stats=self.validate(self.sa)
        self.assertEqual(a['total'],a['cargo']+a['pax'])
        self.assertEqual(sum(stats[k] for k in stats if k.startswith('accept_')),self.sa['stats']['accepted'])

    def test_wrong_values(self):
        for k in ['scenario','seed','init_seed','init_sha','cap_s','run_id','late','completed','unique','development']:
            with self.subTest(key=k):
                alt=deepcopy(self.sa)
                alt[k]=-1
                with self.assertRaises(ValueError):
                    self.validate(alt)

    def test_false_score_and_time(self):
        for k in ('score','submit_ns'):
            x=deepcopy(self.sa)
            x['best'][k]+=1
            with self.assertRaises(ValueError):
                self.validate(x)

    def test_replay(self):
        for k in ['passenger','energy','km','trips','cargo_late_min','objective','co_km']:
            x=deepcopy(self.sa)
            x['best']['audit'][k]+=1
            with self.assertRaises(ValueError):
                self.validate(x)
        x=deepcopy(self.sa)
        x['best']['actions'][0]=26
        with self.assertRaises((ValueError,AssertionError)):
            self.validate(x)

    def test_decisions(self):
        for k in ['changed','proposals','accepted']:
            x=deepcopy(self.sa)
            x['stats'][k]+=1
            with self.assertRaises(ValueError):
                self.validate(x)

    def test_budget_boundary(self):
        x=deepcopy(self.sa)
        x['trace'][0][0]=x['cap_s']*10**9+1
        with self.assertRaises(ValueError):
            self.validate(x)
        x=deepcopy(self.sa)
        x['best']=None
        with self.assertRaises(ValueError):
            self.validate(x)

