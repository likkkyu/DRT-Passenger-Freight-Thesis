"""Compare 60 reruns, including canonical event-stream hashes, against the archived sample."""
import sys
from pathlib import Path
import pandas as pd
g=Path(__file__).resolve().parent
import replay
x=pd.read_csv(g/'runs.csv.gz')
for index,j in [(0,0),(-1,29)]:
 i=replay.sim.scenes[index]['scene']
 rows=replay.work((i,j))
 for row in rows:
  sel=x[(x.scene==i)&(x.rep==j)&(x.arm==row['arm'])&(x['mode']==row['mode'])&(x.reserve==row['reserve'])]
  assert len(sel)==1 and sel.log_sha256.iloc[0]==row['log_sha256'],(i,j,row['mode'],row['arm'])
 print('matches',i,j,len(rows),set(r['mode'] for r in rows))
print('project sources')
for f in sorted(set(Path(q.__file__).resolve() for q in list(sys.modules.values()) if getattr(q,'__file__',None))):
 if g.parents[1] in f.parents:print(f.relative_to(g.parents[1]))
