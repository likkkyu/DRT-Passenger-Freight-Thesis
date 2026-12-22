from pathlib import Path
import zipfile,hashlib
h=Path(__file__).resolve().parent
root=h.parents[1];w=Path('/tmp/ky_model13')
d=root/'deliverables/学位论文_20261209'
with zipfile.ZipFile(next(d.glob('客运承诺*zip'))) as z:
 files={a:z.read(a) for a in z.namelist() if a!='SHA256SUMS'}
for p in [*h.iterdir(),next(d.glob('六组动态调度*zip'))]:
 if p.is_file():files[str(p.relative_to(root))]=p.read_bytes()
files['SHA256SUMS']=''.join(f'{hashlib.sha256(v).hexdigest()}  {k}\n' for k,v in sorted(files.items())).encode()
out=w/'运力边界与履约_实验复核包_20261213.zip'
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
 for k,v in files.items():z.writestr(k,v)
with zipfile.ZipFile(out) as z:
 assert not z.testzip()
 dest=w/'repeat';dest.mkdir(exist_ok=True)
 z.extractall(dest)
 for k,v in files.items():assert (dest/k).read_bytes()==v
print(out,len(files),out.stat().st_size)
