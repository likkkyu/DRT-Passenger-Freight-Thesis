"""Bounded development-only check of four frozen policies and hard4 SCIP.

One independently generated development instance per size.  This is for
compatibility and resource scaling, not a publication comparison.
"""
from common import *
import gc, json, math, signal, time, traceback

P = Path(__file__).resolve().parent
OUT = P / 'preflight_v4'
SEED = 2026111401

def verify(sample, actions, n, c, p):
    return verify_actions(sample, actions, n, c, p)

def neural(sample, n, c, p, record):
    install_deployment_patches()
    from admission_targeted import clear as clear_admission, STATS as admission_stats
    from completion_guard import STATS as guard_stats
    from run_v3 import install_policy
    from evaluate_model import build_model_from_checkpoint
    from torch.utils.data import default_collate
    install_policy('learned'); clear_admission()
    for key in guard_stats: guard_stats[key] = 0
    path = ROOT / record['path']; ckpt = torch.load(path, map_location='cpu', weights_only=False)
    model = build_model_from_checkpoint(ckpt, torch.device('cpu'))
    model.load_state_dict(ckpt['model_state_dict']); model.eval(); model.set_decode_type('greedy')
    begin = time.monotonic()
    with torch.no_grad():
        objective, ll, pi = model(default_collate([sample]), return_pi=True, state_kwargs={
            'max_concurrent_open_orders': 6, 'min_orders_per_dispatch': 4,
            'enable_delivery_viability': True, 'enable_viability_fallback': False,
            'relax_pickup_commitment_trip_time': False,
        })
    seconds = time.monotonic() - begin
    if not torch.isfinite(objective).all() or not torch.isfinite(ll).all():
        raise RuntimeError('Non-finite neural output')
    actions = pi[0].tolist(); checked = verify(sample, actions, n, c, p)
    return dict(actions=actions, objective=float(objective[0]), inference_seconds=seconds,
                admission_stats=dict(admission_stats), guard_stats=dict(guard_stats), **checked)

def baseline(sample, n, c, p, seconds):
    # Import before the comparatively expensive insertion construction so a
    # missing solver dependency fails without wasting CPU time.
    import strict_insertion as insertion_module
    # strict_insertion historically imports a generic module called bootstrap;
    # inject the audited dependencies explicitly to avoid path-order ambiguity.
    insertion_module.C = c; insertion_module.PROFILE = p
    insertion_module.lists = lists; insertion_module.audit = audit
    insertion_module.scalar_cost = scalar_cost; insertion_module.audit_config = audit_config
    begin = time.monotonic(); start = insertion_module.make_start(sample); init_seconds = time.monotonic()-begin
    start_check = verify(sample, start['actions'], n, c, p)
    solver = SelectiveSCIP(c, p, vehicles=math.ceil(n/6), time_limit=seconds,
                           seed=1234, threads=1, verbose=False,
                           min_completed_per_dispatch=4, feasibility_tolerance=1e-4)
    begin = time.monotonic()
    result = solver.solve(sample, warm_actions=start['actions'], logfile=OUT/f'n{n}_scip.log')
    external_seconds = time.monotonic()-begin
    if result['actions'] is None:
        raise RuntimeError('SCIP returned no incumbent despite audited warm start')
    checked = verify(sample, result['actions'], n, c, p)
    return dict(initialization_seconds=init_seconds, initial=start_check,
                external_solver_seconds=external_seconds, result=result, final=checked)

def main():
    if OUT.exists(): raise FileExistsError(OUT)
    OUT.mkdir(); started=time.monotonic()
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('Preflight exceeded finite 45 minute limit')))
    signal.alarm(2700)
    records=[checkpoint_record(n) for n in SIZES]
    protocol=dict(status='running', scope='development-only one-instance compatibility and scaling preflight; not formal evidence',
                  seed=SEED, sizes=list(SIZES), checkpoints=records, scip_seconds={25:3,50:3,100:3,200:3},
                  threads=1, hard_minimum_completed_orders_per_trip=4, cost_semantics_version=4,
                  exclusions='none; any failure is retained', rows=[])
    def save():
        protocol['wall_seconds']=time.monotonic()-started
        (OUT/'report.json').write_text(json.dumps(protocol,indent=2))
    save()
    try:
        sys.path.insert(0,str(ROOT/'experiments/sensitivity_20261030'))
        from scenarios import make
        for n,record in zip(SIZES,records):
            print(f'PREP N{n}',flush=True)
            bundle=make(n=n,samples=1,seed=SEED+n,ratio=None,tw=1.,excess=1.)
            scenario=OUT/f'development_n{n}.pt'; torch.save(bundle,scenario)
            c,p=configure(n,bundle); sample=bundle['data'][0]
            row={'graph_size':n,'scenario_sha256':sha256(scenario),'checkpoint':record}
            try:
                row['DRL']=neural(sample,n,c,p,record)
                print(f"DRL N{n} valid served {row['DRL']['audit']['completed']}/{n} time {row['DRL']['inference_seconds']:.3f}s",flush=True)
            except BaseException as exc:
                row['DRL_error']=repr(exc); row['DRL_traceback']=traceback.format_exc(); print(f'DRL N{n} FAILED {exc!r}',flush=True)
            try:
                row['SCIP']=baseline(sample,n,c,p,protocol['scip_seconds'][n])
                sr=row['SCIP']['result']; print(f"SCIP N{n} {sr['status']} served {row['SCIP']['final']['audit']['completed']}/{n} build {sr['build_seconds']:.2f}s solve {sr['solve_seconds']:.2f}s vars {sr['variables']} conss {sr['constraints']}",flush=True)
            except BaseException as exc:
                row['SCIP_error']=repr(exc); row['SCIP_traceback']=traceback.format_exc(); print(f'SCIP N{n} FAILED {exc!r}',flush=True)
            protocol['rows'].append(row); save(); gc.collect()
        protocol['status']='completed_with_failures' if any('DRL_error' in r or 'SCIP_error' in r for r in protocol['rows']) else 'passed'
    except BaseException as exc:
        protocol['status']='failed'; protocol['fatal_error']=repr(exc); protocol['fatal_traceback']=traceback.format_exc(); raise
    finally:
        save(); signal.alarm(0)

if __name__=='__main__': main()

