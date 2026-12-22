from eval import *
from guard import operate
from bridge import run
paths=list(D.glob('*.py'))+[D/'protocol.md',D/'data/manifest.json',D/'data/profile.json']
for name,mod in list(sys.modules.items()):
 f=getattr(mod,'__file__',None)
 if f and Path(f).resolve().is_relative_to(E) and f.endswith('.py'):paths.append(Path(f).resolve())
for s in seeds:
 paths.append(D/f'base_{s}/step64.pt')
 paths.append(E.parent/next(r['path'] for r in read(E/'thesis_static_audit_20261221/verified.json')['models'] if r['args']['seed']==s))
for name in labels+['low_1234','high_1234','new_1234']:
 assert all((D/'validation_raw'/f'{i:02d}_{name}.json').exists() for i in range(32)),name
for arm in ['low','high','new']:paths.append(D/f'{arm}_1234/step64.pt')
for path in paths:assert path.exists(),path
dump(D/'lock.json',{str(p.relative_to(E.parent)):sha(p) for p in sorted(set(paths))})
