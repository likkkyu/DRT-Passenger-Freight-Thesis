"""Unit checks and post-run path expressibility checks, without new optimization."""
import copy
import random
import unittest
from pilot import (CAP, OUTPUT, read, write, initial, swap, child_of, token_ids, reset,
                   config, tensors, dataset, decode, sha, HERE)
from verify import check_deadline, check_search


def encode_path(path,n):
    # An exact witness for representability only. Never import in pilot.py.
    depot,reject=map(iter,token_ids(n))
    prefix=[next(depot) if a==0 else next(reject) if a==2*n+1 else a for a in path]
    assert len(prefix)==len(set(prefix))
    return prefix+sorted(set(range(3*n+(n+5)//6))-set(prefix))


class PilotTests(unittest.TestCase):
    def test_encoding(self):
        rng=random.Random(1234)
        for n in CAP:
            dep,rej=token_ids(n)
            full=sorted(dep+rej+list(range(1,2*n+1)))
            self.assertEqual(full,list(range(3*n+(n+5)//6)))
            for seed in range(20):
                x=initial(n,seed)
                y=initial(n,seed+1)
                self.assertEqual(sorted(child_of(x,y,rng)),full)
                self.assertEqual(sum(a!=b for a,b in zip(x,swap(x,rng))),2)

    def test_late_exclusion(self):
        rec=read(OUTPUT/'n25/SA.json')
        rec['history'][-1]['score']=-1e9
        self.assertFalse(rec['history'][-1]['on_time'])
        check_deadline(rec)
        rec['best']=len(rec['history'])-1
        with self.assertRaises(AssertionError):
            check_deadline(rec)

    def test_no_submission(self):
        rec=read(OUTPUT/'n25/DRL.json')
        rec.update(first_s=7,elapsed_s=7.01,completed=0,late=1,best=None)
        rec['history'][0].update(on_time=False,submit_ns=7000000000)
        check_deadline(rec)
        rec['best']=0
        with self.assertRaises(AssertionError):
            check_deadline(rec)

    def test_seed_drift(self):
        rec=read(OUTPUT/'n25/GA.json')
        check_search(25,'GA',rec)
        rec['history'][1]['priority'].reverse()
        with self.assertRaises(AssertionError):
            check_search(25,'GA',rec)

    def test_representable(self):
        # All timings and RNG histories must already be closed and verified.
        summary=read(OUTPUT/'verification.json')
        assert summary['source']==sha(HERE/'pilot.py')
        import decoder as drl
        checked={}
        for n in CAP:
            row=dataset(n)[-1]
            cfg=config(n)
            drl.ac.Config.set_normalization_profile(n,cfg['profile'])
            inp=drl.default_collate([tensors(row['sample'])])
            x=read(OUTPUT/f'n{n}/DRL.json')['history'][0]
            reset(drl)
            with drl.torch.no_grad():
                score,path=decode(drl,inp,cfg['kwargs'],n,order=encode_path(x['actions'],n))
            self.assertEqual(path,x['actions'])
            self.assertEqual(score,x['score'])
            checked[n]=dict(plan_sha=x['audit']['plan_sha'],identical=True)
        for name,digest in summary['file_hashes'].items():
            self.assertEqual(sha(OUTPUT/name),digest)
        write(OUTPUT/'representation.json',checked)


if __name__=='__main__':
    unittest.main()
