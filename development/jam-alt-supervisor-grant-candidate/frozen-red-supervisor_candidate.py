"""Run a verification subprocess with recorded resource and source guards."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

import psutil


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CHILD_ENTRY = Path(__file__).resolve().parent / 'child_candidate.py'
SOURCE_PATHS = (PROJECT_ROOT/'benchmarks/jam-alt-pilot/original/Rxbyn_-_Bad_Side.mp3',
                PROJECT_ROOT/'benchmarks/jam-alt-pilot/original/CHRISTMAS_AVEC_TOI_-_imfreshyourepretty.mp3')
# Real runtime paths must come from the original reviewed public runtime locator,
# never from a serialized caller certificate. Fixtures replace only this boundary.
RUNTIME_PATHS = None


def prepare_launch_grant(project_root, guard_folder, *, started_monotonic,
                         supervisor_pid, supervisor_birth, source_hashes):
    """Publish one original deadline/command/source grant before the one Popen.

    No reset600, arbitrary command, detached process owner or media content.
    Return {'command': fixed_child_argv, 'reference': exact grant path/size/SHA}.
    """
    raise NotImplementedError('Original supervisor grant publication is not implemented.')


def digest(path):
    import hashlib
    value = hashlib.sha256()
    with path.open('rb') as data:
        for chunk in iter(lambda: data.read(1024*1024), b''):
            value.update(chunk)
    return value.hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--minimum-launch-mib', type=int, default=1536)
    parser.add_argument('--wait-headroom-seconds', type=int, default=0)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    parser.add_argument('--jam-alt-launcher', action='store_true')
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if ((not command and not args.jam_alt_launcher) or (command and args.jam_alt_launcher)
            or not 256 <= args.minimum_launch_mib <= 8192 or not 0 <= args.wait_headroom_seconds <= 1800):
        parser.error('Supply a command and bounded resource settings.')
    root = PROJECT_ROOT
    folder = root/'.runtime/verification'/('guarded-'+uuid.uuid4().hex)
    folder.mkdir(parents=True, exist_ok=False)
    (root/'.runtime/temp').mkdir(parents=True, exist_ok=True)
    result = {'status': 'preparing', 'command': command, 'output_directory': str(folder),
              'limits': {'process_tree_mib': 3072, 'available_floor_mib': 256,
                         'deadline_seconds': 600, 'minimum_launch_mib': args.minimum_launch_mib}}
    def save():
        staging = folder/'state.tmp'
        staging.write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
        staging.replace(folder/'result.json')
    save()
    process = None;birth = None;peak = 0;minimum = None;started = None
    try:
        wait_started = time.monotonic()
        result['status'] = 'waiting_for_headroom';save()
        while psutil.virtual_memory().available < args.minimum_launch_mib*1024**2:
            if time.monotonic()-wait_started >= args.wait_headroom_seconds:
                raise ValueError('Insufficient launch headroom; no check process started.')
            time.sleep(1)
        code = {str(p): digest(p) for p in sorted((root/'src/djai').glob('*.py'))}
        result['source_hashes_at_launch'] = code
        result['status'] = 'running';save()
        environment = dict(os.environ, OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2',
                           PYTHONUTF8='1', TEMP=str(root/'.runtime/temp'), TMP=str(root/'.runtime/temp'))
        launch_options = {}
        if os.name == 'nt':
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = 0
            launch_options = {'startupinfo': startup, 'creationflags': subprocess.CREATE_NO_WINDOW}
        started = time.monotonic()
        if args.jam_alt_launcher:
            issuer = psutil.Process()
            prepared = prepare_launch_grant(root, folder, started_monotonic=started,
                supervisor_pid=issuer.pid, supervisor_birth=issuer.create_time(), source_hashes=code)
            command = prepared['command']
            result['command'] = command
            result['supervisor_grant'] = prepared['reference']
            save()
        with (folder/'stdout.txt').open('wb') as output, (folder/'stderr.txt').open('wb') as error:
            process = subprocess.Popen(command, cwd=root, env=environment, stdin=subprocess.DEVNULL,
                stdout=output, stderr=error, **launch_options)
            monitored = psutil.Process(process.pid);birth = monitored.create_time()
            while process.poll() is None:
                try:
                    peak = max(peak, sum(p.memory_info().rss for p in [monitored, *monitored.children(recursive=True)] if p.is_running()))
                except psutil.NoSuchProcess:
                    pass
                available = psutil.virtual_memory().available
                minimum = available if minimum is None else min(minimum, available)
                if peak > 3072*1024**2:
                    raise ValueError('Check exceeded its 3072 MiB process-tree budget.')
                if available < 256*1024**2:
                    raise ValueError('Check stopped at the 256 MiB available-memory floor.')
                if time.monotonic()-started > 600:
                    raise ValueError('Check exceeded its 600-second deadline.')
                time.sleep(.2)
        result['returncode'] = process.returncode
        if process.returncode:
            raise ValueError('Check command failed; retained stdout/stderr contain diagnostics.')
        if {str(p): digest(p) for p in sorted((root/'src/djai').glob('*.py'))} != code:
            raise ValueError('Source changed during the check.')
        result.update(status='complete', source_inventory_unchanged=True,
                      stdout_sha256=digest(folder/'stdout.txt'), stderr_sha256=digest(folder/'stderr.txt'))
    except BaseException as error:
        result.update(status='failed', error=f'{type(error).__name__}: {error}')
    finally:
        if process is not None and process.poll() is None:
            try:
                owned = psutil.Process(process.pid)
                if owned.create_time() == birth:
                    descendants = [(p, p.create_time()) for p in owned.children(recursive=True)]
                    for child, child_birth in reversed(descendants):
                        try:
                            if child.create_time() == child_birth:child.kill()
                        except psutil.NoSuchProcess:pass
                    owned.kill()
            except psutil.NoSuchProcess:
                pass
            process.wait(timeout=15)
        result.update(elapsed_seconds=time.monotonic()-started if started else 0,
                      peak_process_tree_rss_mib=peak/1024**2,
                      minimum_sampled_available_memory_mib=minimum/1024**2 if minimum is not None else None)
        save();print(folder/'result.json')
    return 0 if result['status'] == 'complete' else 1


if __name__ == '__main__':
    raise SystemExit(main())
