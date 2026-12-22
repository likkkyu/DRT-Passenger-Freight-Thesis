"""Process-local adapter. No writes to the repository's decoder or its generated files."""
import os
import sys
from pathlib import Path
from model import evaluate, require, legacy
from protocol import verify, sha, TIMING, ROOT, historical, advantage

verify()
for var in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[var]='1'
sys.path.insert(0, str(TIMING))
import decoder as frozen  # same v4 patch stack, generated files in TemporaryDirectory
import replay as referee
import torch
from torch.utils.data import default_collate
from nets.attention_model import AttentionModel
from problem_mcvrptw_v2 import Config, MCVRPPDTW, MCVRPPDTWDataset

require(Path(frozen.__file__).resolve() == TIMING/'decoder.py', 'decoder mismatch')
require(Path(referee.__file__).resolve() == TIMING/'replay.py', 'referee mismatch')
require(Config.HARD_CARGO_PICKUP_TIMEWINDOW and Config.HARD_PASSENGER_MAX_RIDE_TIME, 'relaxed environment')
KW = dict(max_concurrent_open_orders=6, min_orders_per_dispatch=4,
          enable_delivery_viability=True, enable_viability_fallback=False,
          relax_pickup_commitment_trip_time=False)
ARCH = dict(embedding_dim=256, hidden_dim=256, n_encode_layers=6, n_heads=8,
            normalization='batch', tanh_clipping=10., reject_init_bias=-2.5, shrink_size=None)


def generate(n, size, seed):
    # The archived constructor resets global generators. Keep policy RNG independent.
    import numpy as np
    old = np.random.get_state()
    try:
        with torch.random.fork_rng(devices=[]):
            return MCVRPPDTWDataset(num_samples=size, graph_size=n, seed=seed).data
    finally:
        np.random.set_state(old)


def plain(x):
    return {k:v.tolist() if hasattr(v,'tolist') else v for k,v in x.items()
            if k in ('depot','loc','demand_passenger','demand_cargo','node_type','time_windows')}


def network(spec, epoch=None, architecture=None):
    params = dict(architecture or ARCH)
    model = AttentionModel(problem=MCVRPPDTW, **params)
    if epoch is not None:
        rec = historical(spec.n, epoch)
        path = ROOT/rec['file']
        require(sha(path)==rec['sha256'], 'source weight changed')
        ck = torch.load(path, map_location='cpu', weights_only=True)
        require(ck['epoch']==epoch and ck['args']['graph_size']==spec.n, 'source identity')
        model.load_state_dict(ck['model_state_dict'],strict=True)
    return model


def references(seq, x, spec, row):
    # A tighter limit can still be checked with the historical upper bound.
    if row['trips'] > (spec.n+5)//6:
        return 'native'
    p = dict(graph_size=spec.n, num_vehicles=spec.cap, energy_cost_raw=1.,
             passenger_delivery_delay_cost_raw=1., cargo_delay_cost_raw=1., vehicle_cost_norm=20*spec.cap)
    seq = list(seq)
    while len(seq)>1 and seq[-1] == seq[-2] == 0:
        seq.pop()
    while len(seq)>1 and seq[-1]==0 and seq[-2]==2*spec.n+1:
        seq.pop()
    r = referee.replay(x, seq, spec.n, p)
    for field, other in [('energy_kwh','energy'),('km','km'),('cargo_late_min','cargo_late_min'),
                         ('pax','passenger'),('cargo','cargo'),('cargo_ontime','ontime_cargo'),
                         ('trips','trips'),('rejected','unserved')]:
        require(abs(row[field]-r[other])<1e-8, f'referee disagrees: {field}')
    require(abs(r['objective']-legacy(row,p))<1e-7, 'fee mismatch')
    return 'native+referee'


def decode(m, batch, spec, train, trace):
    require(not any(k.startswith('road_') for x in batch for k in x), 'planar samples only')
    require(spec.n == batch[0]['loc'].size(0)//2, 'sample scale')
    frozen.lazy.clear()
    for k in frozen.STATS:
        frozen.STATS[k]=0
    old_ratio = Config.DEFAULT_NUM_VEHICLE_RATIO
    old_problem = m.problem
    data = default_collate(batch)
    rows = []

    class Strict(MCVRPPDTW):
        @staticmethod
        def get_costs(dataset, pi):
            actions = pi.detach().cpu().tolist()
            trace['actions'] = actions
            require(len(actions)==len(batch), 'rollout size')
            for sample, seq in zip(batch, actions):
                x = plain(sample)
                row = evaluate(x, seq, spec)
                row['scorer'] = references(seq, x, spec, row)
                rows.append(dict(**row, verified=True))
            return pi.new_tensor([r['loss_cost'] for r in rows],dtype=torch.float64), None

    try:
        # Pick an interior ratio so ceil(n*ratio) is exactly cap, even after rounding.
        Config.DEFAULT_NUM_VEHICLE_RATIO = (spec.cap-.5)/spec.n
        require(Config.get_default_num_vehicles(spec.n)==spec.cap, 'decoder cap')
        m.problem = Strict
        m.train(train)
        m.set_decode_type('sampling' if train else 'greedy')
        with torch.set_grad_enabled(train):
            costs, ll, pi = m(data, return_pi=True, state_kwargs=KW)
        require(not frozen.STATS['failed_recoveries'], 'recovery failed')
        require(torch.isfinite(ll).all() and torch.isfinite(costs).all(), 'nonfinite rollout')
        require(len(rows)==len(batch) and ll.shape==costs.shape, 'cost and policy alignment')
        trace.update(rows=rows, calls=frozen.lazy.STATS['calls'])
        return costs, ll
    finally:
        m.problem = old_problem
        Config.DEFAULT_NUM_VEHICLE_RATIO = old_ratio
        frozen.lazy.clear()


def step(m, opt, batch, spec, trace):
    cost, ll = decode(m, batch, spec, True, trace)
    adv = advantage(cost)
    loss = (adv*ll.double()).mean()
    trace.update(loss=loss.item(), advantage=adv.tolist())
    require(torch.isfinite(loss), 'loss')
    opt.zero_grad(set_to_none=True)
    if bool((adv==0).all()):
        trace.update(status='no contrast', grad_norm=0.)
        return False
    loss.backward()
    norm = torch.nn.utils.clip_grad_norm_(m.parameters(), 1., error_if_nonfinite=True)
    trace.update(grad_norm=norm.item())
    if float(norm)==0:
        trace.update(status='no gradient')
        return False
    opt.step()
    require(all(torch.isfinite(v).all() for v in m.parameters()), 'nonfinite parameters')
    trace.update(status='updated')
    return True
