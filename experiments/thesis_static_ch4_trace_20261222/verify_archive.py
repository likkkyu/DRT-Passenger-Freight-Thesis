"""Replay original independent enumeration in a clean scratch directory."""
from replay import *
import subprocess,shutil,tempfile
out=fresh()
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    for n in ['drt_energy_20261202','shenzhen_real_road_20261112','thesis_review_20261213']:
        (root/n).symlink_to(E/n,target_is_directory=True)
    source=E/'model_consistency_20261213';v=root/source.name;v.mkdir()
    for n in ['independent.py','traverse.cpp','gap.json','verify.py']:
        digest(source/n);shutil.copyfile(source/n,v/n)
    for n in ['independent','verify']:
        with (out/(n+'.log')).open('x') as f:
            subprocess.run([sys.executable,'-B',str(v/(n+'.py'))],stdout=f,stderr=subprocess.STDOUT,check=True)
    for n in ['independent.txt','results.csv','changed.csv']:
        assert digest(source/n)==hashlib.sha256((v/n).read_bytes()).hexdigest(),n
    save(out,'inputs.json',files)
print('Matched 3 files')
