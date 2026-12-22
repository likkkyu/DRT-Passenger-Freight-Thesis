"""Run the checked experiment on this Mac. No login item or system-wide settings."""
from collections import Counter
from datetime import datetime
import fcntl
import shutil
import subprocess
import time
import psutil
from protocol import HERE, ROOT, SIZES, os, sys, write, read, sha

OUT = ROOT / 'outputs/wtc_four_checked_20261221'
DEST = OUT / 'formal'
STATUS = OUT / 'mac_status.json'
LOG = OUT / 'mac_run.log'
LOCK = OUT / 'mac_queue.lock'
STAGES = [('fast', [str(HERE/'run.py'), 'fast', '--workers', '4', '--scip-cases', '100']),
          ('SCIP', [str(HERE/'mac_scip.py')])]


def now():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def progress():
    counts = {n: dict(Counter(p.name.split('_')[1] for p in (DEST/'raw'/str(n)).glob('*_*_*.json')))
              for n in SIZES}
    return dict(updated=now(), runs=sum(sum(row.values()) for row in counts.values()),
                target=9200, by_size=counts,
                errors=len(list((DEST/'errors').glob('*.json'))),
                differences=len(list((DEST/'differences').glob('*.json'))),
                available_gib=round(psutil.virtual_memory().available/2**30, 2),
                disk_gib=round(shutil.disk_usage(OUT).free/2**30, 2))


def supervise(lock):
    info = dict(started=now(), pid=os.getpid(), launcher_sha256=sha(HERE/'mac_queue.py'),
                queue=[name for name,_ in STAGES])
    try:
        for name, command in STAGES:
            info.update(stage=name, state='running')
            print(now(), name, command, flush=True)
            write(STATUS, dict(info, **progress()))
            with subprocess.Popen([sys.executable, '-B', '-u', *command],
                                  pass_fds=(lock.fileno(),)) as child:
                info['stage_pid'] = child.pid
                while True:
                    write(STATUS, dict(info, **progress()))
                    try:
                        code = child.wait(timeout=15)
                        break
                    except subprocess.TimeoutExpired:
                        pass
                if code:
                    info.update(exit_code=code, state='resource_stop' if code==75 else 'review')
                    return code
            info.pop('stage_pid')
            result = read(DEST/'summary/status.json')
            if result['requires_review'] or (name=='fast' and
                    (not result['original_drl_reproduced'] or any(
                    x['complete_cases']!=x['required'] for x in result['progress'] if x['method']!='SCIP'))):
                raise RuntimeError('Review summary/status.json before continuing')
        if not result['complete']:
            raise RuntimeError('Incomplete experiment')
        info.update(state='complete')
        return 0
    except BaseException:
        info.update(state='review')
        raise
    finally:
        write(STATUS, dict(info, **progress()))
        print(now(), info['state'], flush=True)


def main():
    mode = sys.argv[1] if len(sys.argv)==2 else ''
    if mode not in ('start', 'run', 'status'):
        raise SystemExit('Usage: mac_queue.py start|run|status')
    OUT.mkdir(exist_ok=True,parents=True)
    if mode=='start':
        with LOG.open('ab') as stream:
            proc=subprocess.Popen([sys.executable,'-B','-u',str(HERE/'mac_queue.py'),'run'],
                start_new_session=True, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT)
            try:
                return proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                print('PID', proc.pid, LOG)
                return 0
    with LOCK.open('a') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            busy=False
        except BlockingIOError:
            busy=True
        if mode=='status':
            print('Queue lock held:',busy)
            if STATUS.exists():
                print('Last update:', read(STATUS))
            print('Live counts:',progress())
            return 0
        if busy:
            raise SystemExit('Already running. No new work started.')
        return supervise(lock)


if __name__=='__main__':
    sys.exit(main())
