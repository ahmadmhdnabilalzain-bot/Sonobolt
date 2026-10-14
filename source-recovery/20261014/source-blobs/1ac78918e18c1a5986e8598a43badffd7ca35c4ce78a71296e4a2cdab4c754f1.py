"""Root-only B03 bootstrap under guard_b03's exact original-start grant.

The standard-library admission precedes psutil and all project imports. No new
allowance is created. This is a finite measurement driver, not a customer API.
"""
import time
NATIVE_CLOCK = time.monotonic
import argparse
import hashlib
import importlib.machinery
import importlib.metadata
import json
import math
import os
from pathlib import Path
import sys
import uuid

import measure_b03 as measure

ROOT = Path('/workspaces/djai-engine')
HERE = ROOT/'development/generated-intro-tempo-candidate/musical_qualification'
GUARD_PIN = (5982, '4d88519bd96816fb5f095eb94f8f3f4330903930ff9352be0115d16de2370eb4')


def verify_membership(runtime, admitted):
    for name, original in runtime['distribution_closure'].items():
        actual = importlib.metadata.distribution(name)
        rows = sorted((str(p), str(Path(actual.locate_file(p)).resolve()))
            for p in actual.files or ()
            if not str(p).endswith(('.pyc','.pyo')) and '__pycache__' not in str(p))
        expected = sorted((p['record_member'],p['resolved_path']) for p in original['members'])
        if actual.version != original['version'] or rows != expected or any(p not in admitted for _,p in rows):
            raise ValueError('Original selected distribution RECORD membership differs.')
    if len(runtime['distribution_closure']) != 40 or len(runtime['fingerprint_metadata']) != 18:
        raise ValueError('Original full40/eighteen metadata states required.')
    for name, original in runtime['fingerprint_metadata'].items():
        try:
            actual = importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            if original['status'] != 'missing':
                raise ValueError('Original fingerprint metadata disappeared.')
            continue
        paths = [p for p in actual.files or () if str(p).endswith('.dist-info/METADATA')]
        if (original['status'] != 'present' or actual.version != original['version'] or len(paths) != 1
                or str(Path(actual.locate_file(paths[0])).resolve()) != original['metadata_path']
                or original['metadata_path'] not in admitted):
            raise ValueError('Original fingerprint metadata state differs.')
    for name, origin in runtime['import_roots'].items():
        spec = importlib.machinery.PathFinder.find_spec(name)
        if spec is None or spec.origin is None or str(Path(spec.origin).resolve()) != origin or origin not in admitted:
            raise ValueError('Original selected package import origin differs.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--runtime-bytes', type=int, required=True)
    parser.add_argument('--runtime-sha256', required=True)
    args = parser.parse_args()
    retained = {}
    runtime_ref = {'path': str(args.runtime), 'bytes': args.runtime_bytes,
                   'sha256': args.runtime_sha256}
    runtime = measure.read_json(runtime_ref, retained)
    if runtime.get('schema') != 'intro-rhythm-runtime-admission-v1':
        raise ValueError('Original full B03 runtime admission required.')
    rows = runtime.get('files')
    if not isinstance(rows, list) or not rows or len({r['path'] for r in rows}) != len(rows):
        raise ValueError('Unique original full runtime rows required.')
    admitted = {r['path']: r for r in rows}
    guard = HERE/'guard_b03.py'
    guard_ref = measure.retain(guard, retained)
    if (guard_ref['bytes'], guard_ref['sha256']) != GUARD_PIN or admitted.get(str(guard)) != guard_ref:
        raise ValueError('Exact original-start guard derivative required.')
    # Original guard stdout identifies the live owner's already-running state.
    output = Path(os.readlink('/proc/self/fd/1'))
    error = Path(os.readlink('/proc/self/fd/2'))
    if (output.name != 'stdout.txt' or error != output.parent/'stderr.txt'
            or output.parent.parent != ROOT/'.runtime/verification'
            or not output.parent.name.startswith('guarded-')):
        raise ValueError('Original guard-owned output streams required.')
    streams = [(os.fstat(fd).st_dev, os.fstat(fd).st_ino, os.fstat(fd).st_mode) for fd in (1, 2)]
    state_ref = measure.retain(output.parent/'result.json', retained)
    state = measure.read_json(state_ref, retained)
    execution = state['execution']
    start, deadline = execution['started_monotonic'], execution['deadline_monotonic']
    expected_command = ['.venv/bin/python', '-B', str(HERE/'run_b03.py'),
        '--runtime', str(args.runtime), '--runtime-bytes', str(args.runtime_bytes),
        '--runtime-sha256', args.runtime_sha256]
    if (state.get('status') != 'running' or state.get('command') != expected_command
            or state.get('limits') != {'process_tree_mib':3072, 'available_floor_mib':256,
                'deadline_seconds':600, 'minimum_launch_mib':1536}
            or type(start) not in (int,float) or type(deadline) not in (int,float)
            or not math.isfinite(start) or not math.isfinite(deadline)
            or deadline != start+600 or start > NATIVE_CLOCK() or NATIVE_CLOCK() >= deadline
            or execution['supervisor_pid'] != os.getppid()):
        raise ValueError('Original outer start, command or limits differ.')
    for row in rows:
        if NATIVE_CLOCK() >= deadline:
            raise TimeoutError('Original allowance expired before runtime imports.')
        measure.retain(row['path'], retained, row)
    members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    if (members != runtime['source_members'] or len(members) != 114
            or state['source_hashes_at_launch'] != {str(ROOT/n):admitted[str(ROOT/n)]['sha256'] for n in members}
            or str(Path(__file__).resolve()) not in admitted
            or str(Path(measure.__file__).resolve()) not in admitted
            or Path(sys.prefix) != ROOT/'.venv'):
        raise ValueError('Original driver/runtime/source epoch differs.')
    verify_membership(runtime, admitted)
    measure.proof(retained)
    if NATIVE_CLOCK() >= deadline:
        raise TimeoutError('Original allowance expired during pre-import membership proof.')
    # These imports follow the full original runtime proof and consume the same
    # native guard deadline exported before the child was created.
    import psutil
    from djai import audio
    supervisor = psutil.Process(os.getppid())
    birth = supervisor.create_time()
    if (birth != execution['supervisor_birth'] or not supervisor.is_running()
            or supervisor.cmdline() != ['.venv/bin/python', str(guard), '--minimum-launch-mib', '1536', '--', *expected_command]):
        # Process argv[0] may be the absolute original virtualenv spelling;
        # only that equivalent spelling is allowed, never a different command.
        expected_parent = [str(ROOT/'.venv/bin/python'), str(guard), '--minimum-launch-mib', '1536', '--', *expected_command]
        if birth != execution['supervisor_birth'] or not supervisor.is_running() or supervisor.cmdline() != expected_parent:
            raise ValueError('Original live typed guard identity or argv differs.')
    native = {'python':Path(sys.executable).resolve(),
              'supervisor_python':Path(supervisor.exe()).resolve(),
              'ffmpeg':Path(audio.executable('ffmpeg')).resolve(),
              'ffprobe':Path(audio.executable('ffprobe')).resolve()}
    if any(str(p) not in admitted for p in native.values()):
        raise ValueError('Original live interpreter/decoder not admitted.')
    protocol_ref = admitted[str(HERE/'B03-PROTOCOL.json')]
    protocol = measure.read_json(protocol_ref, retained)
    sources = [admitted[str(ROOT/c['audio_relative_path'])] for c in protocol['cases']]
    owned = ROOT/'.runtime/finite-b03-launch'/('launch-'+uuid.uuid4().hex)
    owned.mkdir(parents=True, exist_ok=False)
    worker = owned/'worker'; worker.mkdir()
    archive = owned/'source-archive'; archive.mkdir()
    inventory = []
    original_names = members+[p.relative_to(ROOT).as_posix() for p in
                              (guard, HERE/'run_b03.py', HERE/'measure_b03.py')]
    for name in original_names:
        original = ROOT/name; ref = admitted[str(original)]
        if not 0 < ref['bytes'] <= 1024*1024:
            raise ValueError('Original source exceeds archive read bound.')
        with original.open('rb') as handle:
            payload = handle.read(ref['bytes']+1)
        if len(payload) != ref['bytes'] or hashlib.sha256(payload).hexdigest() != ref['sha256']:
            raise ValueError('Original source changed during archive capture.')
        saved = archive/original.name
        with saved.open('xb') as handle:
            handle.write(payload)
        measure.retain(saved, retained, {'path':str(saved),'bytes':len(payload),'sha256':ref['sha256']})
        if name in members:
            inventory.append({'path':str(original),'sha256':ref['sha256'],'archive_path':str(saved)})
    controller = ROOT/'src/djai/mix_controller.py'
    implementation = {'source_inventory':inventory, 'controller_path':str(controller),
        'controller_sha256':admitted[str(controller)]['sha256'],
        'controller_archive':str(archive/controller.name)}
    for role, path in native.items():
        implementation[role+'_path'] = str(path)
        implementation[role+'_sha256'] = admitted[str(path)]['sha256']
    launch = {'launch_schema_version':'1.0', 'paths':[r['path'] for r in sources],
        'output_root':str(worker), 'execution':{'policy_version':'supervised-automatic-mix-v1',
            'started_monotonic':start, 'deadline_monotonic':deadline,
            'memory_mib':3072, 'available_floor_mib':256, 'worker_root':str(worker),
            'supervisor_pid':supervisor.pid, 'supervisor_birth':birth,
            'implementation':implementation,
            'source_identities':[{'path':r['path'],'size':r['bytes'],'sha256':r['sha256']} for r in sources]}}
    launch_ref = measure.publish(owned/'launch.json', launch, retained)
    measure.proof(retained)
    if NATIVE_CLOCK() >= deadline:
        raise TimeoutError('Original start allowance expired before measurement.')
    result_ref = measure.run_measurement(launch_reference=launch_ref,
                                        runtime_admission_reference=runtime_ref)
    # No new process/header/caller-clock observer follows the measurement's
    # terminal proof. Retain its original saved result and check pure originals.
    measure.retain(result_ref['path'], retained, result_ref)
    if streams != [(os.fstat(fd).st_dev, os.fstat(fd).st_ino, os.fstat(fd).st_mode) for fd in (1,2)]:
        raise ValueError('Original guard stream identities changed.')
    measure.proof(retained)
    if NATIVE_CLOCK() >= deadline:
        raise TimeoutError('Original allowance expired during bootstrap final proof.')
    print(measure.encode({'terminal_finite_b03_complete':True,
                          'result_reference':result_ref, 'original_started_monotonic':start,
                          'original_deadline_monotonic':deadline}).decode('utf-8'))


if __name__ == '__main__':
    main()
