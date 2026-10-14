"""Root-only fixed-eight timing diagnostic bootstrap under guard_b03's exact original-start grant.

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
import stat
from pathlib import Path
import sys
import uuid

from types import SimpleNamespace

ROOT = Path('/workspaces/djai-engine')
HERE = Path(__file__).resolve().parent
COMPARISON = HERE
ORIGINAL_B03 = ROOT / 'development/generated-intro-tempo-candidate/musical_qualification'
REQUIREMENTS_PIN = (2336, 'e51bbbdc266b0844e698cd75c0a193095c0fa7d8a56c5713a90217e8d10ef1e6')
COMPARISON_PIN = (26250, '2edcdcf70d2a41db75c51b1243961aa86fb67ffd7c3d0037a1568c06e70df8a6')
def _early_physical(path):
    path = Path(path)
    item = path.lstat()
    if path.resolve() != path or path.is_symlink() or not stat.S_ISREG(item.st_mode) or item.st_nlink != 1:
        raise ValueError('Original bootstrap code leaf required')
    parents = []
    for parent in path.parents:
        original = parent.lstat()
        if parent.resolve() != parent or parent.is_symlink() or not stat.S_ISDIR(original.st_mode):
            raise ValueError('Original bootstrap code ancestry required')
        parents.append((str(parent), original.st_dev, original.st_ino, original.st_mode))
    return ((item.st_dev, item.st_ino, item.st_mode, item.st_nlink, item.st_size,
             item.st_mtime_ns, item.st_ctime_ns), tuple(parents))


# Hold the ORIGINAL pre-execution code epoch; a later unchanged byte replacement
# is refused rather than becoming the initial runtime-ledger authority.
component = COMPARISON / 'measure_diagnostic.py'
early_code = {}
early_buffers = {}
for path in (Path(__file__).resolve(), component, HERE/'original-measure_b03.py.txt',
             HERE/'authority.py', HERE/'assessment_core.py', HERE/'bar_audit.py',
             HERE/'diagnostic_core.py', HERE/'PROTOCOL.json',
             HERE.parent/'DIAGNOSTIC-PROTOCOL.json'):
    stamp = _early_physical(path)
    with path.open('rb') as stream:
        descriptor = os.fstat(stream.fileno()); raw = stream.read(1024**2+1)
    if (len(raw) > 1024**2 or _early_physical(path) != stamp
            or (descriptor.st_dev, descriptor.st_ino, descriptor.st_mode) != stamp[0][:3]):
        raise ValueError('Original early bootstrap buffer changed')
    early_buffers[str(path)] = raw
    early_code[str(path)] = ({'path':str(path), 'bytes':len(raw),
                             'sha256':hashlib.sha256(raw).hexdigest()}, stamp)
component_raw = early_buffers[str(component)]
if (len(component_raw), hashlib.sha256(component_raw).hexdigest()) != COMPARISON_PIN:
    raise ValueError('Exact finality-reviewed comparison component required.')
if _early_physical(component) != early_code[str(component)][1]:
    raise ValueError('Parsed component physical epoch changed')
namespace = {'__name__': '_fixed_b03_comparison', '__file__': str(component)}
exec(compile(component_raw, str(component), 'exec'), namespace)
measure = SimpleNamespace(**namespace['_helper']())
for path, original in early_code.items():
    if measure.physical(path) != original[1]:
        raise ValueError('Original helper-load code epoch changed')
AUTHORITY_PIN = (4042, '1d6be204327af2a99244f2eac565b803f30e6ddfb79d96e93879e2fdebb08107')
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
    if len(runtime['distribution_closure']) < 42 or len(runtime['fingerprint_metadata']) != 18:
        raise ValueError('Fresh full closure including original40, madmom and mido required.')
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


def verify_build_records(runtime, admitted, retained):
    """Require actual code-only build and ABI evidence before target imports."""
    reference = measure.retain(HERE / 'ADMISSION-REQUIREMENTS.json', retained)
    if ((reference['bytes'], reference['sha256']) != REQUIREMENTS_PIN
            or admitted.get(reference['path']) != reference):
        raise ValueError('Fixed measurement admission requirements changed.')
    requirements = measure.read_json(reference, retained)
    records = {}
    for key in ('build_provenance_reference', 'build_action_reference',
                'wheel_inspection_reference', 'compiled_import_receipt'):
        reference = runtime[key]
        if admitted.get(reference['path']) != reference:
            raise ValueError('Actual build evidence absent from full closure: ' + key)
        records[key] = measure.read_json(reference, retained)
    source = records['build_provenance_reference']
    action = records['build_action_reference']
    wheel = records['wheel_inspection_reference']
    abi = records['compiled_import_receipt']
    version = '0.17.dev0+djai.dbncode1'
    if (source.get('schema') != 'fixed-madmom-code-only-tree-v1'
            or source.get('publisher_revision') != namespace['MADMOM_REVISION']
            or source.get('package_version') != version
            or (source['archive_reference']['bytes'], source['archive_reference']['sha256'])
               != (2469298, '9ed8d684642891cb51b78231ee6226143f5d45aee5dcfc3ba7cfeb7c97ab8900')
            or source.get('trained_model_material_copied') is not False
            or source.get('test_data_copied') is not False):
        raise ValueError('Original code-only publisher provenance required.')
    statements = {
        'madmom/__init__.py': (
            'from . import audio, evaluation, features, io, ml, models, processors, utils',
            'from . import audio, evaluation, features, io, ml, processors, utils'),
        'setup.py': ("version = '0.17.dev0'", "version = '0.17.dev0+djai.dbncode1'")}
    patches = source['packaging_patches']
    if (len(patches) != 2 or {p['path'] for p in patches} != set(statements)
            or any((p['old_statement'], p['new_statement']) != statements[p['path']] for p in patches)):
        raise ValueError('Only the two disclosed packaging edits are admitted.')
    expected_stages = ['source_prepare', 'independent_written_tree', 'fixed_build_tools',
                       'code_only_wheel', 'built_wheel_inspection', 'install_inspected_wheel',
                       'mandatory_actual_abi_dbn']
    if (action.get('schema') != 'offline-root-code-only-dependency-action-v1'
            or action.get('status') != 'dependency_action_completed_fresh_runtime_admission_required'
            or action.get('no_new_deadline') is not True
            or [s['name'] for s in action['stages']] != expected_stages
            or any(s.get('returncode') != 0 for s in action['stages'])):
        raise ValueError('Actual completed offline build stages required.')
    for stage in action['stages']:
        for role in ('stdout', 'stderr'):
            row = stage[role]
            if admitted.get(row['path']) != row:
                raise ValueError('Original build stage streams absent from closure.')
    if action['stages'][-1]['stdout'] != runtime['compiled_import_receipt']:
        raise ValueError('ABI receipt is not the actual mandatory build stage output.')
    if (wheel.get('schema') != 'built-code-only-wheel-inspection-v1'
            or wheel.get('status') != 'inspected_not_installed'
            or wheel.get('version') != version
            or wheel.get('original_notice_retained') is not True
            or wheel.get('models_and_test_data_absent') is not True
            or admitted.get(wheel['wheel']['path']) != wheel['wheel']):
        raise ValueError('Original inspected derivative wheel must be retained.')
    defaults = {'min_bpm': 55, 'max_bpm': 215, 'num_tempi': 60,
                'transition_lambda': 100, 'observation_lambda': 16,
                'threshold': .05, 'correct': True, 'num_threads': 1}
    if (abi.get('schema') != 'actual-code-only-dbn-abi-construction-v1'
            or abi.get('status') != 'actual_import_and_fixed_constructors_completed'
            or abi.get('version') != version or abi.get('hypotheses') != [3, 4]
            or abi.get('fps') != 50 or abi.get('parameters') != defaults
            or abi.get('no_audio_gold_model_or_decoder_inference') is not True):
        raise ValueError('Mandatory actual ABI and unchanged DBN constructor receipt required.')
    for key in ('compiled_hmm', 'madmom_initializer', 'official_dbn_source',
                'installed_beat_this_postprocessor'):
        row = abi[key]
        if admitted.get(row['path']) != row:
            raise ValueError('Actual ABI source/native reference not admitted.')
    if (Path(runtime['import_roots']['madmom']).parent / 'models').exists():
        raise ValueError('Excluded model namespace exists in installed package.')
    expected_original = runtime['original_forty_versions']
    if (expected_original != requirements['original_forty_versions']
            or not {'madmom', 'mido'} <= set(runtime['distribution_closure'])):
        raise ValueError('Original forty plus real new dependencies required.')
    for name, version in expected_original.items():
        if runtime['distribution_closure'].get(name, {}).get('version') != version:
            raise ValueError('An original selected distribution version changed.')

def _finish_result(result_ref, retained, streams, authority, original_authority, start, deadline):
    # Capture the original component publication stamp; never grant ownership
    # from a new path snapshot after a callback or from a replacement file.
    result_owner = None; result_parents = None
    try:
        original = retained[result_ref['path']]
        if original[0] != result_ref:
            raise ValueError('Returned result is not its original retained publication')
        result_owner, result_parents = original[1][0][:3], original[1][1]
        if authority is not original_authority[0] or authority._identity is not original_authority[1]:
            raise ValueError('Original shared ledger identity changed')
        # No new process/header/caller-clock observer follows the measurement's
        # terminal proof. Retain its original saved result and check pure originals.
        measure.retain(result_ref['path'], retained, result_ref)
        if streams != [(os.fstat(fd).st_dev, os.fstat(fd).st_ino, os.fstat(fd).st_mode) for fd in (1,2)]:
            raise ValueError('Original guard stream identities changed.')
        authority.stage()
        if NATIVE_CLOCK() >= deadline:
            raise TimeoutError('Original allowance expired during bootstrap final proof.')
        authority.require_terminal()
        print(measure.encode({'terminal_artbeat_timing_diagnostic_complete':True,
                              'result_reference':result_ref, 'original_started_monotonic':start,
                              'original_deadline_monotonic':deadline}).decode('utf-8'))
    except BaseException as error:
        try:
            namespace['_retract_owned'](Path(result_ref['path']), result_owner, result_parents)
        except BaseException as cleanup_error:
            error.add_note('Secondary bootstrap result retraction: '+type(cleanup_error).__name__+': '+str(cleanup_error))
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--runtime-bytes', type=int, required=True)
    parser.add_argument('--runtime-sha256', required=True)
    parser.add_argument('--selection', type=Path, required=True)
    parser.add_argument('--selection-bytes', type=int, required=True)
    parser.add_argument('--selection-sha256', required=True)
    args = parser.parse_args()
    retained = {}
    runtime_ref = {'path': str(args.runtime), 'bytes': args.runtime_bytes,
                   'sha256': args.runtime_sha256}
    runtime = measure.read_json(runtime_ref, retained)
    if runtime.get('schema') != 'artbeat-timing-diagnostic-runtime-admission-v1':
        raise ValueError('Original full B03 runtime admission required.')
    selection_ref = {'path': str(args.selection), 'bytes': args.selection_bytes, 'sha256': args.selection_sha256}
    selection = measure.read_json(selection_ref, retained)
    if selection.get('status') != 'root_sealed_diagnostic_selection' or selection.get('schema') != 'artbeat-timing-diagnostic-selection-v1' or selection.get('phase') != 'diagnostic' or selection.get('case_id') is not None:
        raise ValueError('Explicit fixed phase selection required')
    rows = runtime.get('files')
    if not isinstance(rows, list) or not rows or len({r['path'] for r in rows}) != len(rows):
        raise ValueError('Unique original full runtime rows required.')
    admitted = {r['path']: r for r in rows}
    guard = ORIGINAL_B03/'guard_b03.py'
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
    expected_command = ['.venv/bin/python', '-B', str(HERE/'run_diagnostic.py'),
        '--runtime', str(args.runtime), '--runtime-bytes', str(args.runtime_bytes),
        '--runtime-sha256', args.runtime_sha256,
        '--selection', str(args.selection), '--selection-bytes', str(args.selection_bytes),
        '--selection-sha256', args.selection_sha256]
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
    for path, (row, stamp) in early_code.items():
        if admitted.get(path) != row or measure.physical(path) != stamp or retained[path] != (row, stamp):
            raise ValueError('Early code buffers may not be rebased during full admission')
    members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    if (members != runtime['source_members'] or len(members) != 114
            or state['source_hashes_at_launch'] != {str(ROOT/n):admitted[str(ROOT/n)]['sha256'] for n in members}
            or sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').glob('test_*.py')) != runtime['test_members']
            or len(runtime['test_members']) != 125
            or str(Path(__file__).resolve()) not in admitted
            or str(COMPARISON/'original-measure_b03.py.txt') not in admitted
            or str(component) not in admitted
            or Path(sys.prefix) != ROOT/'.venv'):
        raise ValueError('Original driver/runtime/source epoch differs.')
    verify_membership(runtime, admitted)
    verify_build_records(runtime, admitted, retained)
    if NATIVE_CLOCK() >= deadline:
        raise TimeoutError('Original allowance expired during pre-import membership proof.')
    authority_path = HERE/'authority.py'
    authority_ref = measure.retain(authority_path, retained)
    if (authority_ref['bytes'], authority_ref['sha256']) != AUTHORITY_PIN or admitted.get(str(authority_path)) != authority_ref:
        raise ValueError('Exact three-barrier authority implementation required')
    with authority_path.open('rb') as authority_stream:
        authority_raw = authority_stream.read(AUTHORITY_PIN[0]+1)
    if (len(authority_raw),hashlib.sha256(authority_raw).hexdigest()) != AUTHORITY_PIN:
        raise ValueError('Original authority parsed buffer changed')
    authority_namespace = {'__name__':'_final0_original_ledger','__file__':str(authority_path)}
    exec(compile(authority_raw,str(authority_path),'exec'),authority_namespace)
    critical = [str(ROOT/name) for name in members]
    critical += [str(guard),str(Path(__file__).resolve()),str(component),str(authority_path),
                 str(COMPARISON/'original-measure_b03.py.txt'),str(HERE/'PROTOCOL.json'),str(HERE/'assessment_core.py')]
    critical += [r['path'] for r in (runtime['checkpoint_reference'],runtime['model_manifest_reference'],
                                   runtime['artbeat_source_admission_reference'])]
    critical += list(runtime['import_roots'].values())
    if runtime['assessment_protocol_reference'] != admitted.get(str(ROOT/'development/artbeat-eight-assessment-candidate/PROTOCOL.json')):
        raise ValueError('Fixed eight protocol not admitted')
    source_admission = measure.read_json(runtime['artbeat_source_admission_reference'], retained)
    sources_all = source_admission['sources']
    if [c['id'] for c in sources_all] != ['02','03','04','05','06','15','16','23']:
        raise ValueError('Eight original extracted sources required')
    for case in sources_all:
        row = case['source_reference']
        if admitted.get(row['path']) != row:
            raise ValueError('Original extracted source absent from full runtime')
        critical.append(row['path'])
    previous_ref = runtime['previous_artbeat_runtime_reference']
    if ((previous_ref['bytes'], previous_ref['sha256']) !=
            (7807134, '086e4776d680dce0ec763de4543f24c36b46fa2652589881fe248ba774f96e67')
            or admitted.get(previous_ref['path']) != previous_ref):
        raise ValueError('Exact original ART runtime receipt required')
    previous = measure.read_json(previous_ref, retained)
    if any(admitted.get(row['path']) != row for row in previous['files']):
        raise ValueError('Original ART runtime rows may not be replaced')
    for key in ('distribution_closure','fingerprint_metadata','import_roots',
                'checkpoint_reference','model_manifest_reference','assessment_protocol_reference',
                'artbeat_source_admission_reference','baseline_runtime_reference'):
        if runtime[key] != previous[key]:
            raise ValueError('Original ART runtime/configuration changed')
    required_roles = {'bootstrap': HERE/'run_diagnostic.py', 'component': component,
        'core': HERE/'diagnostic_core.py', 'assessment_core': HERE/'assessment_core.py',
        'bar_audit': HERE/'bar_audit.py', 'authority': HERE/'authority.py',
        'helper': HERE/'original-measure_b03.py.txt', 'original_phase': HERE/'original-phase.py.txt',
        'original_bootstrap': HERE/'original-run_artbeat.py.txt', 'protocol_copy': HERE/'PROTOCOL.json',
        'admission_requirements': HERE/'ADMISSION-REQUIREMENTS.json',
        'method': HERE.parent/'DIAGNOSTIC-PROTOCOL.json', 'method_proposal': HERE.parent/'SOURCE-PROPOSAL.json'}
    if set(runtime['diagnostic_roles']) != set(required_roles):
        raise ValueError('Exact new diagnostic role membership required')
    for role, path in required_roles.items():
        row = runtime['diagnostic_roles'][role]
        if admitted.get(str(path)) != row or row['path'] != str(path):
            raise ValueError('Original diagnostic role not admitted: '+role)
        critical.append(str(path))
    if runtime['diagnostic_protocol_reference'] != runtime['diagnostic_roles']['method']:
        raise ValueError('Original diagnostic method reference differs')
    # Every saved observation and prior actual outcome is stage-critical before
    # target imports. Bodies remain unchanged; no model is called by this driver.
    for descriptor in [selection['capacity_outcome'], *selection['prediction_outcomes'], selection['assessment_outcome']]:
        if set(descriptor) != {'guard_reference','stdout_reference','stderr_reference','result_reference'}:
            raise ValueError('Exact original four-reference outcome required')
        for row in descriptor.values():
            if admitted.get(row['path']) != row:
                raise ValueError('Original completed outcome absent from runtime')
            critical.append(row['path'])
        outcome = measure.read_json(descriptor['result_reference'], retained)
        for case in outcome['cases']:
            for role in ('logits_reference','prediction_reference'):
                if role in case:
                    row = case[role]
                    if admitted.get(row['path']) != row:
                        raise ValueError('Original saved artifact absent from runtime')
                    critical.append(row['path'])
    baseline_ref = runtime['baseline_runtime_reference']
    if (baseline_ref['bytes'],baseline_ref['sha256']) != (7781337,'4d1f71baf527188ea0abb6efc0e3ed261e7279435190c0de46117d566939cdbe'):
        raise ValueError('Exact qualified final0/DBN baseline required')
    if admitted.get(baseline_ref['path']) != baseline_ref:
        raise ValueError('Original baseline receipt itself must be admitted')
    baseline = measure.read_json(baseline_ref, retained)
    if any(admitted.get(row['path']) != row for row in baseline['files']):
        raise ValueError('Original final0 runtime byte identity may not be replaced')
    for key in ('distribution_closure','fingerprint_metadata','import_roots','checkpoint_reference','model_manifest_reference'):
        if runtime[key] != baseline[key]:
            raise ValueError('Original model/runtime configuration changed')
    beat_root = Path(runtime['import_roots']['beat_this']).parent
    critical += [str(beat_root/'inference.py'),str(beat_root/'model/postprocessor.py')]
    critical += [str(Path(sys.executable).resolve()),
                 str(Path('/proc'+'/'+str(os.getppid())+'/exe').resolve()),
                 '/usr/bin/ffmpeg', '/usr/bin/ffprobe']
    authority = authority_namespace['AuthorityLedger'](namespace['_helper'](),retained,runtime,critical)
    original_authority = (authority, authority._identity)
    authority.stage()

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
    phase, case_id = selection['phase'], selection.get('case_id')
    if phase != 'diagnostic' or case_id is not None:
        raise ValueError('Exact phase/case identity required')
    # The genuine typed launch requires2..20 paths. Retain all eight original
    # sources for supervision; this diagnostic performs zero forwards or decodes of logits.
    sources = [c['source_reference'] for c in sources_all]
    owned = ROOT/'.runtime/finite-artbeat-timing-diagnostic-launch'/('launch-'+uuid.uuid4().hex)
    owned.mkdir(parents=True, exist_ok=False)
    worker = owned/'worker'; worker.mkdir()
    archive = owned/'source-archive'; archive.mkdir()
    inventory = []
    original_names = members+[p.relative_to(ROOT).as_posix() for p in
                              (guard, HERE/'run_diagnostic.py', component, HERE/'diagnostic_core.py', HERE/'assessment_core.py', HERE/'bar_audit.py', HERE/'authority.py', COMPARISON/'original-measure_b03.py.txt')]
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
    authority.stage()
    if NATIVE_CLOCK() >= deadline:
        raise TimeoutError('Original start allowance expired before measurement.')
    result_ref = namespace['run_comparison'](launch_reference=launch_ref,
                                        runtime_admission_reference=runtime_ref, authority=authority,
                                        selection_reference=selection_ref)
    _finish_result(result_ref, retained, streams, authority, original_authority, start, deadline)



if __name__ == '__main__':
    main()
