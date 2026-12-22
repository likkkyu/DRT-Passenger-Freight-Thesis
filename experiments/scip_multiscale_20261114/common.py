from pathlib import Path
import hashlib, json, math, sys

ROOT = Path(__file__).resolve().parents[2]
SNAP = ROOT / 'experiments/evaluation_alignment_20261103/snapshot'
# Insert in reverse priority because insert(0, ...) prepends.  The frozen
# snapshot must win over the mutable repository root; isolated patch modules
# must then win over their archived counterparts.
for folder in reversed((
    ROOT / 'experiments/hard4_confirmation_20261106',
    ROOT / 'experiments/dispatch_clock_fix_20261106',
    ROOT / 'experiments/hard4_speed_20261106',
    ROOT / 'experiments/hard4_lns_20261106',
    ROOT / 'experiments/min_dispatch_hard_20261106',
    ROOT / 'experiments/mip_scip_20261106',
    SNAP / 'experiments/reject_ablation_20261029',
    SNAP / 'experiments/sensitivity_20261030',
    SNAP,
)):
    sys.path.insert(0, str(folder))

import torch
torch.set_num_threads(1)
from problem_mcvrptw_v2 import Config, MCVRPPDTW
# Preload the frozen State before unpickling historical argparse namespaces;
# otherwise their repository-root module references can silently replace it.
from state_mcvrptw_v2 import StateMCVRPPDTW as FrozenState
from baseline_utils import sample_to_batch
from route_audit import audit
from scip_selective import SelectiveSCIP, parameters, scalar_cost, audit_config, lists

SIZES = (25, 50, 100, 200)
CHECKPOINTS = {
    25: ROOT / 'outputs_cloud/n25_sr_s1_warmup0_20260724_201223/pomo_n25_optimized/model_best_service.pt',
    50: ROOT / 'artifacts/cloud_audit_20261029/n50_short_train_candidate_v3_rw0_cleanrepair_plus8_lr1e5/pomo_n50_optimized/model_best_service.pt',
    100: ROOT / 'outputs_cmp/n100_ours_rw1_fixed/pomo_n100_optimized/model_best_service.pt',
    200: ROOT / 'outputs_n200_phaseC_rw1_e10/pomo_n200_optimized/model_best_service.pt',
}

def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def profile(n):
    return json.loads((SNAP / f'outputs/normalization_profiles/normalization_n{n}.json').read_text())

def configure(n, bundle):
    p = profile(n)
    Config.set_normalization_profile(n, p)
    Config.PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES = bundle['meta']['excess_minutes']
    if Config.PASSENGER_MAX_RIDE_TIME_MINUTES != bundle['meta']['total_ride_minutes']:
        raise ValueError('Total passenger ride-time semantics differ from frozen configuration')
    return parameters(Config), p

def checkpoint_record(n):
    path = CHECKPOINTS[n]
    ckpt = torch.load(path, map_location='cpu', weights_only=False)
    args = ckpt['args']; args = vars(args) if hasattr(args, '__dict__') else args
    p = profile(n)
    if ckpt['normalization_profile'] != p or args.get('graph_size') != n:
        raise ValueError(f'Checkpoint/profile mismatch for N{n}')
    return {
        'graph_size': n,
        'path': str(path.relative_to(ROOT)),
        'sha256': sha256(path),
        'epoch': ckpt.get('epoch'),
        'training_seed': args.get('seed'),
        'checkpoint_role': ckpt.get('checkpoint_role'),
        'business_clean': ckpt.get('business_clean'),
        'training_architecture_version': ckpt.get('training_architecture_version'),
        'training_cost_semantics_version': args.get('cost_semantics_version'),
        'training_dispatch_clock_version': args.get('dispatch_clock_version'),
        'normalization_profile': p,
    }

_PATCHES_INSTALLED = False
def install_deployment_patches():
    global _PATCHES_INSTALLED
    if _PATCHES_INSTALLED:
        return
    from clock_patch import install as install_clock
    from timing_candidate import install as install_timing
    from completion_guard import install as install_guard
    from admission_targeted import install as install_admission
    from depot_noop import install as install_noop
    install_clock(); install_timing(); install_guard(); install_admission(); install_noop()
    _PATCHES_INSTALLED = True

def verify_actions(sample, actions, n, c, p):
    """Three-way hard audit and cost agreement on one original instance."""
    k = math.ceil(n / 6)
    a = audit(sample, actions, audit_config(c, n, k))
    if a['violations'] or a['unfulfilled']:
        raise RuntimeError({'audit': a})
    from route_engine import RouteEngine, split_actions
    routes = split_actions(actions, n)
    independent = RouteEngine(sample, c, p, vehicles=k).cost(routes)
    if independent is None:
        raise RuntimeError('Independent route engine rejected plan')
    replay = scalar_cost(sample, actions, c, p)
    pi = torch.tensor([actions], dtype=torch.long)
    with torch.no_grad():
        tensor_objective, details = MCVRPPDTW.get_costs(sample_to_batch(sample), pi, return_details=True)
    errors = {
        'scalar_vs_route_objective': abs(replay['objective']-independent['objective']),
        'tensor_vs_route_objective': abs(float(tensor_objective[0])-independent['objective']),
        'tensor_vs_route_raw': abs(float(details['total_cost_raw'][0])-independent['raw_cost']),
    }
    if max(errors.values()) > .02:
        raise RuntimeError(('three-way cost mismatch', errors, replay, independent))
    return {'audit': a, 'cost': independent, 'scalar_cost': replay,
            'cost_errors': errors, 'completed_per_trip': [len(r)//2 for r in routes]}

