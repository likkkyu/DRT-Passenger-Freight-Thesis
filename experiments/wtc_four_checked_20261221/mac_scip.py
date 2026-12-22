"""Run one SCIP size at a time after the Mac fast batch has been verified."""
import fcntl
import importlib.util
import shutil
import subprocess
import sys
import time

import psutil
from protocol import HERE, ROOT, SIZES, read, record_path, sha, write


def sibling(name):
    # protocol also exposes the archive's timing directory, whose run.py starts
    # an old benchmark at import time. Never resolve either entry by module name.
    spec = importlib.util.spec_from_file_location('wtc_mac_' + name, HERE / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


runner = sibling('run')
prepare, resources = runner.prepare, runner.resources
report = sibling('report').report

DEST = ROOT/'outputs/wtc_four_checked_20261221/formal'
CASES_PER_SIZE = 100
WORKERS = {25: 3, 50: 2, 100: 1, 200: 1}
# The N200 300-second development run used ~10 GB. Reserve 12 GiB before entry.
START_GIB = {25: 2.5, 50: 3.0, 100: 3.5, 200: 12.0}
MAX_RSS_GIB = {25: 3.5, 50: 4.5, 100: 5.5, 200: 12.0}


class ResourceStop(Exception):
    pass


def space(dest):
    return (psutil.virtual_memory().available / 2**30, shutil.disk_usage(dest).free / 2**30)


def precheck(n, available, disk):
    if disk < 2 or available < START_GIB[n]:
        raise ResourceStop(f'N={n} available {available:.2f} GiB (need {START_GIB[n]}), '
                           f'free disk {disk:.2f} GiB (need 2)')


def guard(n, available, disk, rss, low_count):
    low_count = low_count + 1 if available < 1.25 else 0
    if available < .75 or low_count >= 6 or disk < 1.5 or rss > MAX_RSS_GIB[n]:
        raise ResourceStop(f'N={n} available {available:.2f} GiB, free disk {disk:.2f} GiB, '
                           f'workers RSS {rss:.2f} GiB')
    return low_count


def stage(dest, n, count, lock, smoke=False):
    if read(dest/'manifest.json')['smoke'] is not smoke:
        raise ValueError('Smoke and formal outputs must be separate')
    if smoke and count != 1:
        raise ValueError('Smoke only has a single scenario')
    run_log = dest/'launches'/f'{time.time_ns()}.json'
    cpus, mem = resources()
    info = dict(action='mac_scip', n=n, cpus=cpus, mem_gib=mem, workers_limit=count,
                scip_cases=CASES_PER_SIZE, smoke=smoke, manifest=sha(dest/'manifest.json'),
                scheduler=sha(HERE/'mac_scip.py'), start_gib=START_GIB[n],
                max_rss_gib=MAX_RSS_GIB[n], state='starting', peak_rss_gib=0.0)
    jobs = []
    started = time.monotonic()
    try:
        avail, disk = space(dest)
        info.update(min_available_gib=avail, min_disk_gib=disk)
        precheck(n, avail, disk)
        print(f'N={n} SCIP workers={count}', flush=True)
        info.update(state='running')
        write(run_log, info)
        for j in range(count):
            cmd = [sys.executable, '-B', str(HERE/'worker.py'), str(dest), str(n),
                   str(j), str(count), 'scip', 'check' if smoke else 'formal']
            jobs.append(subprocess.Popen(cmd, pass_fds=(lock.fileno(),)))
        low = 0
        last_log = started
        while True:
            active = [p for p in jobs if p.poll() is None]
            if any(p.returncode for p in jobs):
                raise RuntimeError(f'N={n} worker exited with error. Inspect mac_run.log and errors.')
            if not active:
                break
            rss = 0
            for proc in active:
                try:
                    rss += psutil.Process(proc.pid).memory_info().rss / 2**30
                except psutil.NoSuchProcess:
                    pass
            avail, disk = space(dest)
            info['peak_rss_gib'] = max(info['peak_rss_gib'], rss)
            info['min_available_gib'] = min(info['min_available_gib'], avail)
            info['min_disk_gib'] = min(info['min_disk_gib'], disk)
            low = guard(n, avail, disk, rss, low)
            if time.monotonic() - last_log >= 30:
                write(run_log, info)
                last_log = time.monotonic()
            time.sleep(.5)
        info['state'] = 'finished'
    except ResourceStop as exc:
        info.update(state='resource_stop', reason=str(exc))
        raise
    except BaseException as exc:
        info.update(state='error', reason=str(exc))
        raise
    finally:
        for proc in jobs:
            if proc.poll() is None:
                proc.terminate()
        for proc in jobs:
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        info.update(elapsed_s=time.monotonic()-started, exit_codes=[p.returncode for p in jobs])
        write(run_log, info)


def main():
    with (DEST/'launch.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not (DEST/'manifest.json').exists():
            raise RuntimeError('Run the fast phase first')
        prepare(DEST, False, CASES_PER_SIZE)
        for n in SIZES:
            done = report(DEST)
            status = read(DEST/'summary/status.json')
            if not status['original_drl_reproduced'] or any(
                    item['complete_cases'] != item['required'] for item in status['progress']
                    if item['method'] != 'SCIP'):
                raise RuntimeError('The fast phase needs completion or review')
            if done:
                return 0
            if all(record_path(DEST,n,i,'SCIP',0).exists() for i in range(CASES_PER_SIZE)):
                continue
            try:
                stage(DEST, n, WORKERS[n], lock)
            except ResourceStop as exc:
                print('SCIP paused:', exc, flush=True)
                if space(DEST)[1] >= 1.5:
                    report(DEST)
                return 75
        if not report(DEST):
            raise RuntimeError('Incomplete run. Review summary/status.json')
        return 0


if __name__=='__main__':
    sys.exit(main())
