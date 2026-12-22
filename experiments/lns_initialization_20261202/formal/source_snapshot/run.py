"""Paired frozen-start LNS replication; CPU only, no model training."""
from pathlib import Path
import argparse
import hashlib
import json
import platform
import random
import sys
import time
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'experiments/audit_v2_20261126'))
from cached_insertion import RouteEngine
from check_cached_insertion import audit_config
from validated_audit import audit
from route_engine import split_actions
from search import solve

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cases', type=int, default=32)
    args = parser.parse_args()
    if not 1 <= args.cases <= 32:
        raise ValueError('cases must be between 1 and 32')
    args.output.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(1)
    base = ROOT / 'experiments/neural_confirmation_20261107/confirmation_v1'
    archive = ROOT / 'experiments/audit_v2_20261126/equal_budget_formal_n50'
    plan = json.loads((base / 'plan.json').read_text())
    datafile = base / 'common_n50_seed20711369.pt'
    sources = [Path(__file__), ROOT / 'experiments/hard4_lns_20261106/search.py',
               ROOT / 'experiments/hard4_lns_20261106/route_engine.py',
               ROOT / 'experiments/audit_v2_20261126/validated_audit.py',
               ROOT / 'experiments/reject_ablation_20261029/route_audit.py',
               base / 'plan.json', datafile]
    sources += [archive / f'instance_{i:03d}.json' for i in range(args.cases)]
    protocol = dict(
        stage='frozen before execution', purpose='initialization effect under repeated handcrafted LNS',
        independent_units=args.cases, orders=50, fixed_neural_models=['1234','4321','8765'],
        initializers=['insertion','1234','4321','8765'], search_seeds=[6120201,6120202,6120203],
        search_seconds=0.5, max_iterations=1000, execution='serial CPU, fresh engine for each run',
        snapshots_seconds=[0,0.1,0.25], endpoint='returned best from cooperative 0.5-second search',
        primary='neural minus insertion final service percentage points, within-case mean over fixed models and search seeds',
        secondary='objective difference, paired wins/ties/losses, initial-to-final gains and trace',
        resampling='32 paired cases, fixed model and three search-seed averages within case; 100000 percentile draws',
        scope='reused instances and starts; conditional post-hoc follow-up, no fresh construction or training',
        timing='search only; initialization, audit and serialization excluded; actual search runtime recorded',
        source_sha256={str(p.relative_to(ROOT)):sha(p) for p in sources},
        python=platform.python_version(), torch=torch.__version__, config=plan['physical_config'],
        normalization=plan['normalization_profile'])
    (args.output / 'protocol.json').write_text(json.dumps(protocol, indent=2))
    data = torch.load(datafile, map_location='cpu', weights_only=False)['data']
    cfg = audit_config(protocol['config'], 50)
    count = 0
    try:
        for i in range(args.cases):
            sample = data[i]
            old = json.loads((archive / f'instance_{i:03d}.json').read_text())
            tasks = [(label, seed) for label in protocol['initializers'] for seed in protocol['search_seeds']]
            random.Random(61202+i).shuffle(tasks)
            runs = []
            for label, seed in tasks:
                raw = old['methods'][label]['raw_actions']
                checked = audit(sample, raw, cfg)
                if checked['violations'] or checked['unfulfilled']:
                    raise ValueError('invalid archived initial plan')
                engine = RouteEngine(sample, protocol['config'], protocol['normalization'])
                initial = engine.cost(split_actions(raw, 50))
                result = solve(engine, split_actions(raw, 50), seed=seed, seconds=.5, max_iterations=1000)
                final_audit = audit(sample, result['actions'], cfg)
                if final_audit['violations'] or final_audit['unfulfilled']:
                    raise ValueError('invalid final plan')
                if result['cost']['objective'] > initial['objective'] + 1e-8:
                    raise ValueError('best incumbent worsened')
                if result['cost']['completed'] != final_audit['completed']:
                    raise ValueError('independent completed count mismatch')
                runs.append(dict(initializer=label, search_seed=seed, initial_cost=initial,
                                 final_cost=result['cost'], history=result['history'],
                                 search_seconds=result['seconds'], iterations=result['iterations'],
                                 partial_discarded=result['partial_last_iteration_discarded'],
                                 actions=result['actions'], audit=final_audit))
                count += 1
            (args.output / f'instance_{i:03d}.json').write_text(json.dumps(dict(instance=i,runs=runs),indent=2))
            print(f'completed {i+1}/{args.cases} cases, {count} runs', flush=True)
    except BaseException as error:
        (args.output / 'status.json').write_text(json.dumps(dict(status='failed',runs=count,error=repr(error))))
        raise
    (args.output / 'status.json').write_text(json.dumps(dict(status='complete',cases=args.cases,runs=count)))
if __name__ == '__main__':
    main()
