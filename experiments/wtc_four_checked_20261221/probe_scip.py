"""One optional N200 model-build and 1 s solver smoke, watched separately for memory use."""
import json
from pathlib import Path
import psutil
import sys
import subprocess
import time
import shutil
package=Path(sys.argv[1]).resolve()
tested=Path(sys.argv[2]).resolve()
out=Path(sys.argv[3]).resolve()
out.mkdir(exist_ok=False)
for f in ('manifest.json','insert.so'):
    shutil.copy2(tested/f,out/f)
assert json.loads((out/'manifest.json').read_text())['smoke']
gib=2**30
assert psutil.virtual_memory().available/gib>=4.0
t=time.monotonic()
peak=0
low=1000
stop=None
with (out/'probe.log').open('x') as log:
    proc=subprocess.Popen([sys.executable,'-B',str(package/'worker.py'),str(out),'200','0','1','scip','check'],
                          stdout=log,stderr=subprocess.STDOUT)
    try:
        obs=psutil.Process(proc.pid)
        while proc.poll() is None:
            try:
                peak=max(peak,obs.memory_info().rss/gib)
            except psutil.NoSuchProcess:
                break
            low=min(low,psutil.virtual_memory().available/gib)
            if peak>3.55 or low<1.25 or time.monotonic()-t>135:
                stop='safety stop: limited available memory or time'
                break
            time.sleep(.12)
    finally:
        if proc.poll() is None:
            proc.terminate()
        proc.wait()
result=dict(exit=proc.returncode,peak_rss_gib=peak,min_available_gib=low,elapsed=time.monotonic()-t,stop=stop)
print(result)
(out/'memory.json').write_text(json.dumps(result,indent=2))
if proc.returncode==0:
    get=lambda p:json.loads(p.read_text())
    r=get(out/'raw/200/000_SCIP_0.json')
    for m in ['GA','SA']:
        assert get(tested/f'raw/200/000_{m}_0.json')['initial_actions']==r['warm_actions']
    assert r['stats']['warm_start_added'] and r['stats']['time_limit_seconds']==1
    print(r['stats']['status'],r['stats']['constraints'],r['stats']['objective_replay_error'])
else:
    sys.exit(1)
