import unittest
from loss_options import *

def attempt(values, mode='instance_loo', valid=None):
    c=torch.tensor(values,dtype=torch.float64,requires_grad=True)
    lp=torch.zeros_like(c,requires_grad=True)
    if valid is None:valid=torch.ones_like(c,dtype=torch.bool)
    return estimate(c,lp,baseline=mode,feasible=valid),c,lp

class CheckTraining(unittest.TestCase):
    def test_partition(self):
        for n in [2,3,4,5,6,7,8,9,10,1024]:
            order=list(range(n))[::-1]
            batches=balanced_batches(order)
            self.assertEqual(sum(batches,[]),order)
            self.assertTrue(all(2<=len(s)<=3 for s in batches))
            if n==1024:
                self.assertEqual([len(x) for x in batches],[3]*340+[2,2])
        for inputs in [[1],[],[0,0,1]]:
            with self.assertRaises(ValueError):balanced_batches(inputs)
    def test_no_unilateral_signal(self):
        for mode in ('instance_loo','batch_loo'):
            with self.assertRaises(ValueError):attempt([[8]],mode)
        with self.assertRaises(ValueError):attempt([[8],[3]])
        with self.assertRaises(ValueError):attempt([[8,1],[3,9]],'batch_loo')
    def test_each_loo(self):
        for m in [2,3,4]:
            obs=torch.arange(m*3).reshape(3,m).square().double()
            q,c,p=attempt(obs.tolist())
            ref=torch.tensor([[float(x[j])-sum(float(v)for i,v in enumerate(x)if i!=j)/(m-1)for j in range(m)]for x in obs],dtype=torch.float64)
            torch.testing.assert_close(q.advantage,ref)
            grad,gc=torch.autograd.grad(q.loss,[p,c],allow_unused=True)
            torch.testing.assert_close(grad,ref/(3*m))
            self.assertIsNone(gc)
    def test_historical_scaling(self):
        q,c,p=attempt([[10],[9],[4]],'batch_loo')
        torch.testing.assert_close(q.advantage,(c.detach()-c.mean().detach())*1.5)
        self.assertEqual(q.effective_groups,1)
    def test_cost_sign(self):
        q,c,p=attempt([[-1.2],[-.35]],'batch_loo')
        q.loss.backward()
        self.assertLess(p.grad[0].item(),0)
        self.assertGreater(p.grad[1].item(),0)
    def test_instance_invariance(self):
        a,_,_=attempt([[2,2,2],[7,8,2]])
        b,_,_=attempt([[80002]*3,[1007,1008,1002]])
        torch.testing.assert_close(a.advantage,b.advantage)
        self.assertEqual(a.effective_groups,1)
        z,_,_=attempt([[.1]*3,[.9]*3])
        self.assertEqual(z.effective_groups,0)
    def test_invalid(self):
        for v in [[[2,float('nan')]],[[float('inf'),1]]]:
            with self.assertRaises(ValueError):attempt(v)
        with self.assertRaises(ValueError):attempt([[1,2]],valid=torch.tensor([[True,False]]))
        with self.assertRaises(ValueError):attempt([[1,2]],valid=torch.tensor([[1,1]]))
        with self.assertRaises(ValueError):attempt([[1,2]],valid=torch.tensor([True]))
        with self.assertRaises(ValueError):attempt([[1,2]],mode='auto')
        with self.assertRaises(ValueError):
            estimate(torch.zeros((1,2)),torch.zeros((1,2)),baseline='instance_loo',feasible=torch.ones((1,2),dtype=torch.bool))
if __name__=='__main__':unittest.main()
