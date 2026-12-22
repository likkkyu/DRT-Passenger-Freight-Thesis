"""Isolated training utilities. Losses minimize a detached terminal cost. No training side effects."""
from typing import NamedTuple
import torch

class Estimate(NamedTuple):
    loss: torch.Tensor
    advantage: torch.Tensor
    effective_groups: int

def balanced_batches(shuffled_indices, batch_size=3):
    """Use the full shuffled list exactly once. A final singleton borrows from the preceding group."""
    order=list(shuffled_indices)
    if type(batch_size) is not int or batch_size<3 or len(order)<2:
        raise ValueError('need at least 2 items and a batch size of at least 3')
    if len(set(order))!=len(order):
        raise ValueError('duplicate scenario index')
    batches=[order[i:i+batch_size] for i in range(0,len(order),batch_size)]
    if len(batches[-1])==1:
        batches[-1].insert(0,batches[-2].pop())
    return batches

def estimate(costs, log_likelihood, *, baseline, feasible):
    """Both inputs are [instances, draws]; true means externally validated for that specific task.

    Return a proposed minimization loss. Pass minus reward for a maximization task.
    Never ignore an infeasible episode. If effective_groups is zero the caller should
    log it and skip the optimizer step (including decoupled weight decay). No mask repairs here.
    """
    if costs.ndim!=2 or log_likelihood.shape!=costs.shape or feasible.shape!=costs.shape:
        raise ValueError('expected matched rectangular batch of scenarios and draws')
    if not (costs.is_floating_point() and log_likelihood.is_floating_point()):
        raise TypeError('floating point costs and log likelihoods required')
    if log_likelihood.device!=costs.device or feasible.device!=costs.device:
        raise ValueError('inconsistent devices')
    if not log_likelihood.requires_grad:
        raise ValueError('log likelihoods detached')
    if not costs.numel() or not torch.isfinite(costs).all() or not torch.isfinite(log_likelihood).all():
        raise ValueError('empty or non-finite input')
    if feasible.dtype!=torch.bool or not feasible.all():
        raise ValueError('audit failed: retain the batch for diagnosis')
    b,m=costs.shape
    if baseline=='instance_loo':
        if m<2:raise ValueError('two or more draws required per scenario')
        axis=1
    elif baseline=='batch_loo':
        if m!=1 or b<2:raise ValueError('one draw per scenario and two or more scenarios required')
        axis=0
    else:raise ValueError('choose a baseline explicitly')
    # Subtract a shared origin before reducing, so identical scores always yield exact zero.
    dtype=torch.float64 if costs.dtype==torch.float64 else torch.float32
    fixed=costs.detach().to(dtype)
    spread=fixed-fixed.narrow(axis,0,1)
    adv=(spread-spread.mean(axis,keepdim=True))*(fixed.shape[axis]/(fixed.shape[axis]-1))
    loss=(adv*log_likelihood.to(dtype)).mean()
    if not torch.isfinite(loss):raise ValueError('non-finite loss')
    return Estimate(loss,adv,int((adv!=0).any(dim=axis).sum()))

