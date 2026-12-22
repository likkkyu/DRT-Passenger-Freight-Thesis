"""Export only the runnable inputs from this workspace, for private use."""
from protocol import *
import tarfile

def main():
    verify_inputs()
    out=ROOT/'outputs/wtc_four_checked_20261221/wtc21_checked_cpu.tar.gz'
    out.parent.mkdir(parents=True,exist_ok=True)
    paths=[ROOT/p for p in read(DATA/'index.json')['inputs']]
    paths.append(DATA/'index.json')
    paths.extend(HERE/k for k in ['run.py','requirements.txt','worker.py','report.py',
                                   'protocol.py','start.sh','README.md','test_boundaries.py'])
    with tarfile.open(out,'x:gz',compresslevel=3) as tar:
        for p in sorted(paths):
            info=tar.gettarinfo(str(p),arcname='wtc21_checked/'+str(p.relative_to(ROOT)))
            assert info.isfile()
            info.uname=info.gname=''
            info.uid=info.gid=info.mtime=0
            info.mode=0o644
            with p.open('rb') as f:
                tar.addfile(info,f)
    out.with_suffix('.gz.sha256').write_text(sha(out)+'  '+out.name+'\n')
    print(len(paths),out.stat().st_size,sha(out))

if __name__=='__main__':
    main()
