from pathlib import Path
import zipfile,hashlib,json,sys
h=Path(__file__).resolve().parent
root=h.parents[1];w=Path('/tmp/ky_thesis13')
e=root/'experiments'
d=root/'deliverables/学位论文_20261209'
with zipfile.ZipFile(next(d.glob('跨日路速*zip'))) as z:
 files={a:z.read(a) for a in z.namelist() if (a.startswith('experiments/') or a.startswith('outputs/') or '/' not in a) and not any(t in a for t in ['cost_boundary','dynamic_calibrated','degree_review','sz_replan','ch4_factorial','SHA256SUMS','修订说明'])}
base=e/'drt_energy_20261202/formal'
extra=[base/f'scene_{i:03d}.json' for i in json.loads((base/'protocol.json').read_text())['indices']]
for k in [*extra,e/'ch4_20261210/results.json',e/'dynamic_calibrated_20261212/fonts.conf',*h.iterdir()]:
 if not k.is_file():continue
 files[str(k.relative_to(root))]=k.read_bytes()
for k in list(files):
 if (root/k).exists():assert files[k]==(root/k).read_bytes(),k
files['SHA256SUMS']=''.join(f'{hashlib.sha256(v).hexdigest()}  {k}\n' for k,v in sorted(files.items())).encode()
out=w/(sys.argv[1]+'.zip')
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
 for k,v in files.items():z.writestr(k,v)
with zipfile.ZipFile(out) as z:
 assert not z.testzip()
 dest=out.with_suffix('');dest.mkdir()
 z.extractall(dest)
 for k,v in files.items():assert (dest/k).read_bytes()==v
print(out,len(files),out.stat().st_size)
