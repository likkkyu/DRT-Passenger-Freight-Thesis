"""Run the parent study's event cross-check on the isolated replay directory."""
from pathlib import Path
import hashlib
import json
import gzip

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'sz_confirm_20261218'
audit = SOURCE / 'crosscheck.py'
manifest = {line.split()[1]: line.split()[0] for line in (SOURCE / 'archive.sha256').read_text().splitlines()}
assert hashlib.sha256(audit.read_bytes()).hexdigest()==manifest['crosscheck.py']
# The check reads plans and results relative to __file__. Supply the isolated path.
exec(compile(audit.read_text(), str(audit), 'exec'), {'__file__':str(HERE / 'verify_events.py')})

def check_releases(path):
    with gzip.open(path, 'rt') as file:
        for line in file:
            key, policy, run=json.loads(line)
            if policy=='B' and run['rep']==0:
                yield key, sorted((event['order'],event['time']) for event in run['log']
                                  if event['event']=='release' and event['time']>0)

all_scenes = 0
for scene in range(288,352):
    flows=[]
    for folder in [HERE,SOURCE]:
        name = folder/f'results/{scene}.jsonl.gz'
        plans=json.loads((folder / f'plans/{scene}.json').read_text())
        for key,flow in check_releases(name):
            assert {order for order,_ in flow} == set(plans[key]['cargo'])
            flows.append(flow)
    if len(flows)==8:
        all_scenes += 1
    assert all(flow==flows[0] for flow in flows)
print('Matched release times across available plans, scenes with 8 plans',all_scenes)
