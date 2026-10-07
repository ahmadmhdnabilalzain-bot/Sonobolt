"""Stage-only verification supervisor; not yet exercised or installed.

Tracks sampled descendants by PID and birth time, including after root exit.
This is sampled supervision, not an OS process containment guarantee. An
instant orphan created and detached between samples may not be discoverable.
Use run_frozen_stage.py inside this guard to freeze exact stage/test inputs.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

import psutil


MIB = 1024 ** 2
TREE_LIMIT = 3072 * MIB
AVAILABLE_FLOOR = 256 * MIB
DEADLINE = 600
STABLE_HEADROOM_SECONDS = 5
CLEANUP_SECONDS = 15


class GuardFailure(RuntimeError):
    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as data:
        for chunk in iter(lambda: data.read(MIB), b''):
            value.update(chunk)
    return value.hexdigest()


def source_inventory(root):
    return {str(path): digest(path) for path in sorted((root / 'src/djai').rglob('*.py'))}


def write_receipt(path, result):
    staging = path.with_name('state-' + uuid.uuid4().hex + '.tmp')
    try:
        with staging.open('w', encoding='utf-8', newline='\n') as stream:
            json.dump(result, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        staging.replace(path)
    finally:
        try:
            staging.unlink(missing_ok=True)
        except OSError:
            pass


class OwnedTree:
    """Never adopts a reused remembered PID, and checks birth before actions."""
    def __init__(self, process):
        self.process = process
        self.identities = {}
        self.ownership_errors = []
        self.peak = 0
        self.minimum_available = None
        self.root_bound = False
        try:
            root = psutil.Process(process.pid)
            self.identities[root.pid] = root.create_time()
            self.root_bound = True
        except (psutil.Error, OSError) as error:
            self.ownership_errors.append('Root birth unavailable: ' + repr(error))

    def matching(self, pid, birth):
        try:
            observed = psutil.Process(pid)
            if observed.create_time() != birth:
                return None
            if not observed.is_running() or observed.status() == psutil.STATUS_ZOMBIE:
                return None
            # Recheck after inspecting liveness; callers recheck before kill.
            return observed if observed.create_time() == birth else None
        except psutil.NoSuchProcess:
            return None

    def discover(self, failures=None):
        # A remembered live descendant can create further descendants after
        # the root exits. Repeatedly examine newly discovered live parents.
        visited = set()
        while True:
            pending = [(pid, birth) for pid, birth in self.identities.items() if pid not in visited]
            if not pending:
                return
            for pid, birth in pending:
                visited.add(pid)
                try:
                    parent = self.matching(pid, birth)
                    if parent is None:
                        continue
                    children = parent.children(recursive=True)
                    # Process.create_time() is cached by psutil. A fresh
                    # lookup prevents a reused parent's new children from
                    # being admitted through a stale Process instance.
                    if self.matching(pid, birth) is None:
                        continue
                    for child in children:
                        try:
                            child_birth = child.create_time()
                            if child.pid not in self.identities:
                                self.identities[child.pid] = child_birth
                        except psutil.NoSuchProcess:
                            pass
                except psutil.NoSuchProcess:
                    pass
                except (psutil.Error, OSError) as error:
                    if failures is None:
                        raise
                    failures.append('Descendant discovery unavailable: ' + repr(error))

    def live(self, failures=None):
        live = []
        for pid, birth in list(self.identities.items()):
            try:
                observed = self.matching(pid, birth)
                if observed is not None:
                    live.append((observed, birth))
            except (psutil.Error, OSError) as error:
                if failures is None:
                    raise
                failures.append('Owned liveness unavailable: ' + repr(error))
        return live

    def sample(self):
        available = psutil.virtual_memory().available
        self.minimum_available = available if self.minimum_available is None else min(self.minimum_available, available)
        self.discover()
        total = 0
        for observed, birth in self.live():
            try:
                amount = observed.memory_info().rss
                if observed.create_time() == birth:
                    total += amount
            except psutil.NoSuchProcess:
                pass
        self.peak = max(self.peak, total)
        return total, available

    def cleanup(self):
        """Cleanup always runs, even if status storage is unavailable."""
        started = time.monotonic()
        failures = list(self.ownership_errors)
        survivors = []
        while True:
            try:
                self.sample()
            except (psutil.Error, OSError) as error:
                failures.append('Cleanup observation unavailable: ' + repr(error))
            try:
                self.discover(failures)
                live = self.live(failures)
            except (psutil.Error, OSError) as error:
                failures.append('Owned liveness unavailable: ' + repr(error))
                live = []
            for observed, birth in reversed(live):
                try:
                    if observed.create_time() == birth and observed.is_running():
                        observed.kill()
                except psutil.NoSuchProcess:
                    pass
                except (psutil.Error, OSError) as error:
                    failures.append('Owned kill unavailable: ' + repr(error))
            # Popen on Windows retains the original process handle. If birth
            # capture failed, terminate that handle without adopting its PID.
            if self.process.poll() is None:
                try:
                    if os.name == 'nt':
                        self.process.kill()
                    elif self.root_bound:
                        root_birth = self.identities[self.process.pid]
                        original = self.matching(self.process.pid, root_birth)
                        if original is not None and original.create_time() == root_birth:
                            original.kill()
                except (psutil.Error, OSError) as error:
                    failures.append('Root termination unavailable: ' + repr(error))
            remaining = CLEANUP_SECONDS - (time.monotonic() - started)
            try:
                self.process.wait(timeout=max(0, min(.1, remaining)))
            except subprocess.TimeoutExpired:
                pass
            try:
                # Discover once more before exit verification; this includes
                # children created by a remembered survivor during cleanup.
                self.discover(failures)
                survivors = [{'pid': item.pid, 'birth': birth} for item, birth in self.live(failures)]
            except (psutil.Error, OSError) as error:
                failures.append('Exit verification unavailable: ' + repr(error))
                survivors = [{'verification': 'unavailable'}]
            if not survivors and self.process.poll() is not None:
                break
            if time.monotonic() - started >= CLEANUP_SECONDS:
                break
            time.sleep(min(.1, max(0, CLEANUP_SECONDS - (time.monotonic() - started))))
        # Once an ownership or access failure happened, absence cannot be
        # certified just because a later sampled call saw no process.
        complete = self.root_bound and not failures and not survivors and self.process.poll() is not None
        return {
            'cleanup_complete': complete,
            'cleanup_state': 'verified_exit' if complete else 'incomplete',
            'cleanup_elapsed_seconds': time.monotonic() - started,
            'cleanup_survivors': survivors,
            'cleanup_errors': sorted(set(failures)),
            'owned_identities': [{'pid': pid, 'birth': birth} for pid, birth in sorted(self.identities.items())],
        }


def wait_headroom(args, result, save):
    started = None
    stable_started = None
    samples = []
    minimum = maximum = None
    # zero means no waiting for initially low memory; initially high memory
    # still needs the mandatory five-second stability probe.
    budget = max(STABLE_HEADROOM_SECONDS, args.wait_headroom_seconds)
    result['headroom_wait'] = {
        'requested_wait_seconds': args.wait_headroom_seconds,
        'effective_probe_budget_seconds': budget,
        'required_continuous_seconds': STABLE_HEADROOM_SECONDS,
        'samples': samples,
    }
    while True:
        available = psutil.virtual_memory().available
        now = time.monotonic()
        # The probe deadline and the first stable interval share an origin.
        # In particular, a requested zero wait still permits one complete
        # five-second high-headroom probe, without a sub-millisecond deficit.
        started = now if started is None else started
        minimum = available if minimum is None else min(minimum, available)
        maximum = available if maximum is None else max(maximum, available)
        enough = available >= args.minimum_launch_mib * MIB
        if enough:
            stable_started = now if stable_started is None else stable_started
        else:
            stable_started = None
        stable = now - stable_started if stable_started is not None else 0
        elapsed = now - started
        samples.append({'elapsed_seconds': elapsed, 'available_memory_mib': available / MIB,
                        'above_launch_threshold': enough, 'continuous_headroom_seconds': stable})
        result['headroom_wait'].update(elapsed_seconds=elapsed, minimum_available_memory_mib=minimum / MIB,
                                      maximum_available_memory_mib=maximum / MIB)
        save()
        if enough and stable >= STABLE_HEADROOM_SECONDS:
            return
        if (args.wait_headroom_seconds == 0 and not enough) or elapsed >= budget:
            raise GuardFailure('launch_headroom', 'Insufficient sustained launch headroom; no check process started.')
        time.sleep(min(1, max(0, budget - elapsed)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--minimum-launch-mib', type=int, default=1536)
    parser.add_argument('--wait-headroom-seconds', type=int, default=0)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if not command or not 256 <= args.minimum_launch_mib <= 8192 or not 0 <= args.wait_headroom_seconds <= 1800:
        parser.error('Supply a command and bounded resource settings.')
    root = Path(__file__).resolve().parents[2]
    implementation = Path(__file__).resolve()
    folder = root / '.runtime/verification' / ('guarded-' + uuid.uuid4().hex)
    folder.mkdir(parents=True)
    receipt = folder / 'result.json'
    result = {
        'status': 'preparing', 'command': command, 'cwd': str(root), 'output_directory': str(folder),
        'limits': {'process_tree_mib': 3072, 'available_floor_mib': 256, 'deadline_seconds': DEADLINE,
                   'minimum_launch_mib': args.minimum_launch_mib, 'cleanup_seconds': CLEANUP_SECONDS},
        'coverage': ['Recursive production Python inventory and this supervisor are hashed before/after.',
                     'Exact staged inputs must be frozen by the child run_frozen_stage.py wrapper.',
                     'Sampled PID+birth descendants are supervised; this is not OS process containment.',
                     'No test result establishes musical or product acceptance.'],
        'cleanup_complete': True, 'cleanup_state': 'not_launched',
    }
    process = tree = None
    started = None
    code = guard_hash = None
    candidate_success = False

    def fail(kind, error):
        result.setdefault('failures', []).append({'kind': kind, 'error': str(error)})
        result['status'] = 'failed'
        result.setdefault('failure_kind', kind)
        result.setdefault('error', str(error))

    def save():
        try:
            write_receipt(receipt, result)
        except OSError as error:
            result['persistence_error'] = type(error).__name__ + ': ' + str(error)
            raise GuardFailure('receipt_persistence', result['persistence_error']) from error

    try:
        save()
        result['status'] = 'waiting_for_headroom'
        wait_headroom(args, result, save)
        code = source_inventory(root)
        guard_hash = digest(implementation)
        result.update(source_hashes_at_launch=code, supervisor_sha256_at_launch=guard_hash)
        environment = dict(os.environ, OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2',
                           PYTHONUTF8='1', TEMP=str(root / '.runtime/temp'), TMP=str(root / '.runtime/temp'))
        launch_options = {}
        if os.name == 'nt':
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = 0
            launch_options = {'startupinfo': startup, 'creationflags': subprocess.CREATE_NO_WINDOW}
        result['status'] = 'launching'
        save()
        with (folder / 'stdout.txt').open('wb') as output, (folder / 'stderr.txt').open('wb') as error:
            # File hashing, journal I/O, and stream creation can consume the
            # apparent headroom. Check again immediately before Popen.
            actual_launch_available = psutil.virtual_memory().available
            result['actual_prelaunch_available_memory_mib'] = actual_launch_available / MIB
            if actual_launch_available < args.minimum_launch_mib * MIB:
                raise GuardFailure('launch_headroom_after_freeze', 'Launch headroom fell after source hashing; no check process started.')
            started = time.monotonic()
            process = subprocess.Popen(command, cwd=root, env=environment, stdin=subprocess.DEVNULL,
                                       stdout=output, stderr=error, **launch_options)
            result.update(status='running', root_pid=process.pid, cleanup_complete=False, cleanup_state='pending')
            tree = OwnedTree(process)
            if not tree.root_bound:
                raise GuardFailure('ownership_unavailable', 'Could not bind root process birth; cleanup cannot certify descendants.')
            save()
            while True:
                total, available = tree.sample()
                if total > TREE_LIMIT:
                    raise GuardFailure('process_tree_budget', 'Check exceeded its 3072 MiB process-tree budget.')
                if available < AVAILABLE_FLOOR:
                    raise GuardFailure('available_memory_floor', 'Check stopped at the 256 MiB available-memory floor.')
                if time.monotonic() - started > DEADLINE:
                    raise GuardFailure('execution_deadline', 'Check exceeded its 600-second deadline.')
                if process.poll() is not None:
                    break
                time.sleep(.2)
        result['returncode'] = process.returncode
        if process.returncode:
            raise GuardFailure('command_failed', 'Check command failed; retained stdout/stderr contain diagnostics.')
        candidate_success = True
    except BaseException as error:
        fail(error.kind if isinstance(error, GuardFailure) else 'supervisor_error', type(error).__name__ + ': ' + str(error))
    finally:
        # No persistence call may precede required cleanup in this finally.
        if process is not None:
            result['status'] = 'stopping'
            try:
                tree = tree if tree is not None else OwnedTree(process)
                result.update(tree.cleanup())
            except BaseException as error:
                result.update(cleanup_complete=False, cleanup_state='incomplete', cleanup_errors=[repr(error)])
            if not result['cleanup_complete']:
                fail('cleanup_incomplete', 'Owned process exit could not be verified; inspect cleanup_errors and cleanup_survivors.')
            elif not candidate_success:
                result['status'] = 'failed'
            if tree is not None and tree.peak > TREE_LIMIT and result.get('failure_kind') != 'process_tree_budget':
                fail('process_tree_budget', 'Sampled process-tree budget was exceeded, including owned cleanup.')
            if (tree is not None and tree.minimum_available is not None and tree.minimum_available < AVAILABLE_FLOOR
                    and result.get('failure_kind') != 'available_memory_floor'):
                fail('available_memory_floor', 'The available-memory floor was crossed, including owned cleanup.')
        result.update(elapsed_seconds=time.monotonic() - started if started is not None else 0,
                      peak_process_tree_rss_mib=tree.peak / MIB if tree is not None else 0,
                      minimum_sampled_available_memory_mib=(tree.minimum_available / MIB
                          if tree is not None and tree.minimum_available is not None else None))
        try:
            if code is not None:
                after = source_inventory(root)
                result.update(source_hashes_after=after, source_inventory_unchanged=after == code)
                if after != code:
                    raise GuardFailure('source_changed', 'Production source changed during the check.')
            if guard_hash is not None:
                result['supervisor_sha256_after'] = digest(implementation)
                if result['supervisor_sha256_after'] != guard_hash:
                    raise GuardFailure('supervisor_changed', 'Supervisor source changed during the check.')
            for name in ('stdout', 'stderr'):
                path = folder / (name + '.txt')
                if path.is_file():
                    result[name + '_sha256'] = digest(path)
                    result[name + '_bytes'] = path.stat().st_size
            if candidate_success and result['cleanup_complete'] and not result.get('failure_kind') and not result.get('persistence_error'):
                result['status'] = 'complete'
            else:
                result['status'] = 'failed'
            canonical = json.dumps(result, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
            result['outcome_sha256'] = hashlib.sha256(canonical.encode('utf-8')).hexdigest()
            save()
        except BaseException as error:
            fail(error.kind if isinstance(error, GuardFailure) else 'finalization_error', type(error).__name__ + ': ' + str(error))
            result.pop('outcome_sha256', None)
            try:
                save()
            except BaseException:
                print(json.dumps(result, ensure_ascii=True, allow_nan=False), file=sys.stderr)
        print(receipt)
    return 0 if result['status'] == 'complete' else 1


if __name__ == '__main__':
    raise SystemExit(main())
