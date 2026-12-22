"""Isolated N200 warm-start mapping diagnosis; never publication evidence."""
from common import *
import json, math, signal, time, traceback

P=Path(__file__).resolve().parent
SOURCE=P/'preflight_v4/development_n200.pt'
OUT=P/'n200_warm_diagnostic_v1'

def main():
    if OUT.exists(): raise FileExistsError(OUT)
    OUT.mkdir(); started=time.monotonic()
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('N200 diagnostic 30 minute limit')))
    signal.alarm(1800)
    report={'status':'running','scope':'development-only N200 warm-start mapping diagnosis','scenario':str(SOURCE),'scenario_sha256':sha256(SOURCE)}
    def save():
        report['wall_seconds']=time.monotonic()-started
        (OUT/'report.json').write_text(json.dumps(report,indent=2))
    save()
    try:
        bundle=torch.load(SOURCE,map_location='cpu',weights_only=False); c,p=configure(200,bundle); sample=bundle['data'][0]
        import strict_insertion as sm
        sm.C=c;sm.PROFILE=p;sm.lists=lists;sm.audit=audit;sm.scalar_cost=scalar_cost;sm.audit_config=audit_config
        begin=time.monotonic(); start=sm.make_start(sample);report['insertion_seconds']=time.monotonic()-begin
        torch.save(start,OUT/'warm_start.pt')
        report['warm_summary']={k:v for k,v in start.items() if k!='actions'}
        report['warm_actions_sha256']=hashlib.sha256(json.dumps(start['actions']).encode()).hexdigest();save()
        solver=SelectiveSCIP(c,p,vehicles=math.ceil(200/6),time_limit=1,seed=1234,threads=1,verbose=False,min_completed_per_dispatch=4)
        result=solver.solve(sample,warm_actions=start['actions'],logfile=OUT/'scip.log')
        report['result']=result;report['status']='unexpectedly_passed'
    except BaseException as exc:
        report['status']='diagnosed_failure';report['error']=repr(exc);report['traceback']=traceback.format_exc()
        if isinstance(exc,TimeoutError):raise
    finally:
        save();signal.alarm(0)

if __name__=='__main__':main()
