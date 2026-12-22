from reassign import g,inputs
import tempfile,gzip,pathlib,subprocess as sp,hashlib
with tempfile.TemporaryDirectory() as name:
 d=pathlib.Path(name)
 src=(g/'routes.cpp').read_text()
 src=src[:src.index(' if(t+sp')]+' if(t>endtime)return;\n'+src[src.index(' if(!riding'):]
 src=src.replace('>50000000','>200000000')
 (d/'routes.cpp').write_text(src)
 s=(g/'columns.py').read_text()
 s=s.replace('from reassign import inputs,g','from reassign import inputs\ng=d')
 exec(compile(s,'columns.py','exec'),{'d':d})
 with gzip.open(g/'routes.gz') as f,gzip.open(d/'routes.gz') as h:
  a,b=f.read(),h.read()
  assert a==b
  print('Shortest-path pruning disabled. Identical columns:',a.count(b'\n'),hashlib.sha256(a).hexdigest())
