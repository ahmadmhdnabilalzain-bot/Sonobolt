"""Root-invoked, bounded literal metadata intake. Never imports the target project."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import stat
import subprocess
import time

ROOT = Path(__file__).resolve().parent.parent
CLOUD = '/workspaces/djai-engine/'
PREPARATION = ROOT / '.runtime/artbeat-eight-prediction-selections/DISPATCH-PREPARATION.json'
PREPARATION_PIN = (27265, '0a2f1114191108594aec093f696c39896f1fd540de300d7913969bffd2052d1a')
IDS = ['02', '03', '04', '05', '06', '15', '16', '23']
LIMITS = {'process_tree_mib': 3072, 'available_floor_mib': 256,
          'deadline_seconds': 600, 'minimum_launch_mib': 1536}
CONFIGURATION = {'decoder': 'dbn', 'device': 'cpu', 'float16': False,
                 'fps': 50, 'model': 'final0', 'torch_threads': 4}
MAX_JSON = 1024 * 1024


def physical(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns)


def parents(path):
    rows = []
    for p in reversed(path.absolute().parents):
        s = p.lstat()
        if not stat.S_ISDIR(s.st_mode) or stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 1024:
            raise ValueError('Linked or non-directory ancestor')
        rows.append((str(p), s.st_dev, s.st_ino, s.st_mode))
    return tuple(rows)


def read(path, cap, expected=None):
    ancestry = parents(path)
    before = path.lstat()
    if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
            or getattr(before, 'st_file_attributes', 0) & 1024 or before.st_size > cap):
        raise ValueError('Unbounded or aliased metadata leaf')
    with path.open('rb') as stream:
        # Windows 3.14 can report different ctime for this same path/FD.
        # Full original pathname stamps, including ctime, remain checked below.
        if physical(os.fstat(stream.fileno()))[:-1] != physical(before)[:-1]:
            raise ValueError('Original metadata FD changed')
        raw = stream.read(cap + 1)
        if physical(os.fstat(stream.fileno()))[:-1] != physical(before)[:-1]:
            raise ValueError('Metadata changed during read')
    if len(raw) > cap or physical(path.lstat()) != physical(before) or parents(path) != ancestry:
        raise ValueError('Metadata changed during proof')
    digest = hashlib.sha256(raw).hexdigest()
    if expected is not None and (len(raw), digest) != (expected['bytes'], expected['sha256']):
        raise ValueError('Literal byte identity mismatch')
    return raw, {'path': str(path), 'bytes': len(raw), 'sha256': digest}, (physical(before), ancestry)


def json_read(path, cap, expected=None):
    raw, row, identity = read(path, cap, expected)
    return json.loads(raw), row, identity


def remote_path(path):
    if (not isinstance(path, str) or not path.startswith(CLOUD)
            or not re.fullmatch(r'[A-Za-z0-9_./-]+', path)
            or str(PurePosixPath(path)) != path or '..' in PurePosixPath(path).parts):
        raise ValueError('Unadmitted cloud path')
    return path


def check_ref(ref, cap):
    if set(ref) != {'path', 'bytes', 'sha256'} or type(ref['bytes']) is not int or not 0 <= ref['bytes'] <= cap:
        raise ValueError('Invalid bounded original reference')
    if not re.fullmatch('[0-9a-f]{64}', ref['sha256']):
        raise ValueError('Invalid original SHA256')
    remote_path(ref['path'])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--case-id', required=True, choices=IDS[2:])
    parser.add_argument('--guard-id', required=True)
    parser.add_argument('--codespace', required=True)
    parser.add_argument('--collect', action='store_true', required=True)
    args = parser.parse_args()
    if not re.fullmatch('[0-9a-f]{32}', args.guard_id) or not re.fullmatch('[A-Za-z0-9-]{1,100}', args.codespace):
        raise ValueError('Invalid fixed guard or Codespace identity')
    started = time.monotonic()
    deadline = started + 300
    self_buffer, self_row, self_identity = read(Path(__file__).absolute(), 65536)
    preparation, preparation_row, preparation_identity = json_read(
        PREPARATION, 65536, {'bytes': PREPARATION_PIN[0], 'sha256': PREPARATION_PIN[1]})
    if preparation['fixed_order'] != IDS or preparation['limits'] != LIMITS:
        raise ValueError('Original dispatch order or caps changed')
    jobs = preparation['jobs']
    if len(jobs) != 8 or [j['case_id'] for j in jobs] != IDS or [j['order'] for j in jobs] != list(range(1, 9)):
        raise ValueError('Fixed dispatch case/order changed')
    job = jobs[IDS.index(args.case_id)]
    selected_ref = job['selection_reference']
    selection_path = ROOT / remote_path(selected_ref['path']).removeprefix(CLOUD)
    selection, selection_row, selection_identity = json_read(selection_path, 65536, selected_ref)
    if selection != {'schema': 'artbeat-fixed-phase-selection-v1', 'status': 'root_sealed_phase_selection',
                     'phase': 'prediction', 'case_id': args.case_id,
                     'capacity_outcome': preparation['capacity_outcome']}:
        raise ValueError('Original sealed selector changed')
    runtime_ref = preparation['runtime_reference']
    expected_command = ['.venv/bin/python', '-B', CLOUD + 'development/artbeat-eight-assessment-candidate/run_artbeat.py',
                        '--runtime', runtime_ref['path'], '--runtime-bytes', str(runtime_ref['bytes']),
                        '--runtime-sha256', runtime_ref['sha256'], '--selection', selected_ref['path'],
                        '--selection-bytes', str(selected_ref['bytes']), '--selection-sha256', selected_ref['sha256']]
    if job['child_argv'] != expected_command:
        raise ValueError('Fixed child command changed')
    runtime_path = ROOT / remote_path(runtime_ref['path']).removeprefix(CLOUD)
    runtime, runtime_row, runtime_identity = json_read(runtime_path, 8 * MAX_JSON, runtime_ref)
    source_rows = {r['path']: r for r in runtime['files']}
    expected_sources = {CLOUD + n: source_rows[CLOUD + n]['sha256'] for n in runtime['source_members']}
    if len(expected_sources) != 114:
        raise ValueError('Original 114 source authority required')
    destination = ROOT / '.runtime' / ('artbeat-eight-prediction-' + args.case_id + '-actual')
    original_parents = parents(destination)
    destination.mkdir(exist_ok=False)
    owner = (destination.lstat().st_dev, destination.lstat().st_ino, destination.lstat().st_mode)
    records, held, transfers = [], [], []

    def verify_directory():
        s = destination.lstat()
        if (s.st_dev, s.st_ino, s.st_mode) != owner or parents(destination) != original_parents:
            raise ValueError('Original collection directory changed')

    def command(argv):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('Metadata collection deadline expired')
        done = subprocess.run(argv, shell=False, capture_output=True, timeout=remaining)
        transfers.append({'argv': argv, 'returncode': done.returncode,
                          'stdout_bytes': len(done.stdout), 'stdout_sha256': hashlib.sha256(done.stdout).hexdigest(),
                          'stderr_bytes': len(done.stderr), 'stderr_sha256': hashlib.sha256(done.stderr).hexdigest()})
        if done.returncode != 0:
            # Preserve the exact bounded reason in the already-owned partial
            # directory. No retry, truncation, or promotion to success.
            verify_directory()
            diagnostics = []
            for role, raw in [('stdout', done.stdout), ('stderr', done.stderr)]:
                if len(raw) > 65536:
                    raise RuntimeError('Failed gh diagnostics exceed the bounded literal budget; partial directory retained')
                target = destination / ('failed-command-' + str(len(transfers)) + '-' + role + '.txt')
                with target.open('xb') as stream:
                    original_fd = os.fstat(stream.fileno())
                    stream.write(raw); stream.flush(); os.fsync(stream.fileno())
                expected = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
                _, local_reference, identity = read(target, 65536, expected)
                if identity[0][:2] != (original_fd.st_dev, original_fd.st_ino):
                    raise ValueError('Failed-command diagnostic original FD changed')
                diagnostics.append({'role': role, 'local_reference': local_reference})
                verify_directory()
            details = destination / ('failed-command-' + str(len(transfers)) + '.json')
            payload = (json.dumps({'schema': 'literal-gh-failed-command-v1',
                                  'command': transfers[-1], 'diagnostics': diagnostics,
                                  'partial_directory_retained': True,
                                  'no_retry_or_qualification': True}, sort_keys=True, indent=2) + '\n').encode()
            with details.open('xb') as stream:
                original_fd = os.fstat(stream.fileno())
                stream.write(payload); stream.flush(); os.fsync(stream.fileno())
            _, _, identity = read(details, 16384, {'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()})
            if identity[0][:2] != (original_fd.st_dev, original_fd.st_ino):
                raise ValueError('Failed-command manifest original FD changed')
            verify_directory()
            raise RuntimeError('Read-only gh metadata command failed; partial directory retained')
        return done.stdout

    def copy(path, name, cap, expected=None):
        path = remote_path(path)
        verify_directory()
        target = destination / name
        if target.exists() or target.is_symlink():
            raise ValueError('Metadata target is not exclusive')
        # Read-only stdlib lstat before transfer bounds the actual download. This
        # transfer observation never replaces the original execution stamps.
        probe = ('import os,stat,json,pathlib; p=' + repr(path) + '; s=os.lstat(p); '
                 'assert all(stat.S_ISDIR(os.lstat(a).st_mode) for a in pathlib.Path(p).parents); '
                 'assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=' + str(cap) + '; '
                 'print(json.dumps({"bytes":s.st_size}))')
        remote_command = shlex.join([CLOUD + '.venv/bin/python', '-I', '-B', '-c', probe])
        probe_output = command(['gh', 'codespace', 'ssh', '-c', args.codespace, '--', remote_command])
        observed = json.loads(probe_output)
        if type(observed.get('bytes')) is not int or not 0 <= observed['bytes'] <= cap:
            raise ValueError('Remote transfer-size gate changed')
        if expected is not None and observed['bytes'] != expected['bytes']:
            raise ValueError('Original declared size differs before transfer')
        # Windows scp requires gh's expansion adapter for absolute remote paths.
        # remote_path already excludes shell syntax, whitespace and traversal.
        command(['gh', 'codespace', 'cp', '-e', '-c', args.codespace, 'remote:' + path, str(target)])
        raw, local_ref, identity = read(target, cap, expected)
        if len(raw) != observed['bytes']:
            raise ValueError('Metadata transfer size changed')
        verify_directory()
        cloud_ref = {'path': path, 'bytes': local_ref['bytes'], 'sha256': local_ref['sha256']}
        records.append({'original_cloud_reference': cloud_ref, 'local_reference': local_ref})
        held.append((target, cap, cloud_ref, identity))
        return raw, cloud_ref

    guard_root = CLOUD + '.runtime/verification/guarded-' + args.guard_id
    raw_guard, guard_ref = copy(guard_root + '/result.json', 'result.json', 128 * 1024)
    guard = json.loads(raw_guard)
    if (guard.get('status') != 'complete' or guard.get('returncode') != 0
            or guard.get('source_inventory_unchanged') is not True or guard.get('limits') != LIMITS
            or guard.get('command') != expected_command or guard.get('output_directory') != guard_root
            or guard.get('source_hashes_at_launch') != expected_sources):
        raise ValueError('Exact completed original prediction guard required')
    execution = guard['execution']
    if execution['deadline_monotonic'] != execution['started_monotonic'] + 600:
        raise ValueError('Original grant changed')
    for key, maximum in [('elapsed_seconds', 600), ('peak_process_tree_rss_mib', 3072)]:
        value = guard[key]
        if type(value) not in (float, int) or not math.isfinite(value) or not 0 <= value <= maximum:
            raise ValueError('Original guard resource proof invalid')
    stream_refs = {}
    for role in ('stdout', 'stderr'):
        raw, stream_refs[role] = copy(guard_root + '/' + role + '.txt', role + '.txt', 65536)
        if stream_refs[role]['sha256'] != guard[role + '_sha256']:
            raise ValueError('Original stream digest changed')
        if role == 'stdout':
            footer = json.loads(raw)
    if (footer.get('terminal_artbeat_phase_complete') is not True
            or footer.get('original_started_monotonic') != execution['started_monotonic']
            or footer.get('original_deadline_monotonic') != execution['deadline_monotonic']):
        raise ValueError('Exact original completion footer required')
    result_ref = footer['result_reference']; check_ref(result_ref, MAX_JSON)
    if not re.fullmatch(re.escape(CLOUD) + r'\.runtime/finite-artbeat-eight-launch/launch-[0-9a-f]{32}/worker/artbeat-prediction-[0-9a-f]{32}/results\.json', result_ref['path']):
        raise ValueError('Unadmitted original worker result path')
    raw_result, _ = copy(result_ref['path'], 'results.json', MAX_JSON, result_ref)
    result = json.loads(raw_result)
    if (result.get('schema') != 'artbeat-fixed-phase-result-v1' or result.get('status') != 'phase_complete'
            or result.get('phase') != 'prediction' or result.get('case_id') != args.case_id
            or result.get('runtime_reference') != runtime_ref or result.get('selection_reference') != selected_ref
            or result.get('protocol_reference') != preparation['protocol_reference']
            or len(result.get('cases', [])) != 1):
        raise ValueError('Original one-case result authority changed')
    case = result['cases'][0]
    if (case.get('id') != args.case_id or case.get('status') != 'prediction_complete'
            or case.get('configuration') != CONFIGURATION or case.get('new_forward_passes') != 1
            or case.get('provider_qualification') != 'unknown'
            or case.get('model_reference') != runtime['checkpoint_reference']):
        raise ValueError('Original fixed prediction configuration changed')
    capacity_path = ROOT / '.runtime/artbeat-eight-capacity-actual/results.json'
    capacity, capacity_row, capacity_identity = json_read(capacity_path, 65536, preparation['capacity_outcome']['result_reference'])
    original_case = next(row for row in capacity['cases'] if row['id'] == args.case_id)
    if case.get('source_reference') != original_case['source_reference'] or case.get('native_clock') != original_case['native_clock']:
        raise ValueError('Original source/native capacity changed')
    worker_root = str(PurePosixPath(result_ref['path']).parent)
    for role in ('logits', 'prediction'):
        artifact = case[role + '_reference']; check_ref(artifact, MAX_JSON)
        if artifact['path'] != worker_root + '/' + role + '.json':
            raise ValueError('Artifact is outside the original one-case worker root')
        # Literal JSON bytes only: no numeric arrays parsed or scored locally.
        copy(artifact['path'], role + '.json', MAX_JSON, artifact)
    for path, cap, reference, identity in held:
        _, _, final_identity = read(path, cap, reference)
        if final_identity != identity:
            raise ValueError('Original collected metadata physical identity changed')
    for path, cap, reference, identity in [(Path(__file__).absolute(), 65536, self_row, self_identity),
                                           (PREPARATION, 65536, preparation_row, preparation_identity),
                                           (selection_path, 65536, selection_row, selection_identity),
                                           (capacity_path, 65536, capacity_row, capacity_identity),
                                           (runtime_path, 8 * MAX_JSON, runtime_row, runtime_identity)]:
        _, _, final_identity = read(path, cap, reference)
        if final_identity != identity:
            raise ValueError('Original collector input authority changed')
    verify_directory()
    receipt = {'schema': 'artbeat-fixed-prediction-literal-collection-v1',
               'status': 'literal_metadata_collected_not_independent_prediction_qualification',
               'case_id': args.case_id, 'guard_id': args.guard_id, 'codespace': args.codespace,
               'collector_reference': self_row, 'dispatch_preparation_reference': preparation_row,
               'selection_reference': selected_ref, 'runtime_reference': runtime_ref,
               'original_cloud_outcome_descriptor': {'result_reference': result_ref, 'guard_reference': guard_ref,
                                                     'stdout_reference': stream_refs['stdout'], 'stderr_reference': stream_refs['stderr']},
               'records': records, 'transfer_commands': transfers,
               'scope': 'Six bounded literal metadata files only; no media/models/annotations or numerical-array parsing. Original execution stamps preserved; local transfer stamps never substitute for cloud observations.',
               'elapsed_metadata_seconds': time.monotonic() - started,
               'independent_qualification_pending': True}
    payload = (json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    output = destination / 'COLLECTED.json'
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    receipt_owner = os.fstat(fd)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        original_receipt = output.lstat()
        if (original_receipt.st_dev, original_receipt.st_ino) != (receipt_owner.st_dev, receipt_owner.st_ino):
            raise ValueError('Original receipt FD owner changed')
        expected_receipt = {'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}
        receipt_identity = read(output, 128 * 1024, expected_receipt)[2]
        if receipt_identity[0] != physical(original_receipt):
            raise ValueError('First receipt read differs from original FD-owned leaf')
        for path, cap, reference, identity in held:
            if read(path, cap, reference)[2] != identity:
                raise ValueError('Late collected metadata change')
        for path, cap, reference, identity in [(Path(__file__).absolute(), 65536, self_row, self_identity),
                                               (PREPARATION, 65536, preparation_row, preparation_identity),
                                               (selection_path, 65536, selection_row, selection_identity),
                                               (capacity_path, 65536, capacity_row, capacity_identity),
                                               (runtime_path, 8 * MAX_JSON, runtime_row, runtime_identity)]:
            if read(path, cap, reference)[2] != identity:
                raise ValueError('Late collector input authority changed')
        verify_directory()
        if read(output, 128 * 1024, expected_receipt)[2] != receipt_identity:
            raise ValueError('Original receipt physical identity changed')
        if time.monotonic() > deadline:
            raise TimeoutError('Metadata collection deadline expired before footer')
        print(json.dumps({'terminal_literal_metadata_collection_complete': True,
                          'case_id': args.case_id, 'files': 6,
                          'receipt_reference': {'path': str(output), **expected_receipt}}, sort_keys=True))
    except BaseException:
        try:
            verify_directory(); current = output.lstat()
            if stat.S_ISREG(current.st_mode) and current.st_nlink == 1 and (current.st_dev, current.st_ino) == (receipt_owner.st_dev, receipt_owner.st_ino):
                output.unlink()
        except BaseException:
            pass
        raise


if __name__ == '__main__':
    main()
