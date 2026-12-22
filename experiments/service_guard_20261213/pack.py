"""Package archived logs, the locally imported simulation stack and the audit scripts."""
import sys,zipfile,hashlib,platform
from pathlib import Path
h=Path(__file__).resolve().parent;root=h.parents[1];w=Path('/tmp/ky_service13')
import guard
import torch,scipy,pandas,numpy
if __name__=='__main__':
 (h/'versions.txt').write_text(str((sys.version,platform.platform(),torch.__version__,numpy.__version__,scipy.__version__,pandas.__version__))+'\n')
 files=set()
 for m in list(sys.modules.values()):
  f=getattr(m,'__file__',None)
  if f and Path(f).is_file() and Path(f).resolve().is_relative_to(root):files.add(Path(f).resolve())
 files.update(p for p in h.rglob('*') if p.is_file() and '__pycache__' not in str(p))
 e=h.parent
 files.update((e/'ch5_stability_20261211').glob('synthetic_*.json'))
 files.update((e/'ch5_20261210').glob('fixed*.json'))
 files.update((e/'model_audit_20261212/extra_events').glob('Trial-*-1-1500-*.json.gz'))
 files.update([e/'evaluation_alignment_20261103/snapshot/outputs/normalization_profiles/normalization_n50.json',e/'sz_time_20261212/affine.json',guard.root/'protocol.json',guard.root/'cases.pt',e/'dynamic_calibrated_20261212/fonts.conf'])
 data={str(p.relative_to(root)):p.read_bytes() for p in sorted(files)}
 data['SHA256SUMS']=''.join(f'{hashlib.sha256(v).hexdigest()}  {k}\n' for k,v in data.items()).encode()
 out=w/'第五章动态运力与乘客时间保障_实验复核包_20261213.zip'
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for k,v in data.items():z.writestr(k,v)
 target=w/sys.argv[1];target.mkdir(exist_ok=False)
 with zipfile.ZipFile(out) as z:
  assert not z.testzip()
  z.extractall(target)
  for k,v in data.items():assert (target/k).read_bytes()==v
 print(len(data)-1,out.stat().st_size)
