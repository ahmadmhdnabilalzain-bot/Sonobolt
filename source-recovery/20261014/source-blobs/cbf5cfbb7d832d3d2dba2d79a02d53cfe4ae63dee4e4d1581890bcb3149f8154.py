"""Root-only metadata composition AFTER actual offline build and DBN import.

No target package imports, install, model/decoder calls or musical admission.
Retains original leaves twice; publishes one exclusive runtime file.
"""
import argparse
import ast
import hashlib
import importlib.machinery
import importlib.metadata
import json
import math
import os
from pathlib import Path
import stat
import sys
import time
from types import SimpleNamespace

ROOT = Path('/workspaces/djai-engine')
HERE = Path(__file__).resolve().parent
COMPARISON = HERE.parent.parent
ENTRY = COMPARISON / 'two_case_admission'
STARTED = time.monotonic()
NATIVE_CLOCK = time.monotonic
FILES = {}
SNAPSHOTS = {}
TOTAL_BYTES = 0
SOURCE_SELECTION_PIN = (35871, 'b94adc42dcf68b651f9b8ae06194a4bf8e843be5a23433dd9801f0a5fb53950a')
REQUIREMENTS_PIN = (1673, 'd90092e6ac73fa1b48ea8daf9ab16aeec5f2b7a6dadb76c5651f21471a2f7e30')
ENTRY_PIN = (17715, '5d2c600cb231e5a6f98cedfb7f5109f98bd345675f1e871e9a7dad903c37df3a')
MADMOM_REVISION = '27f032e8947204902c675e5e341a3faf5dc86dae'
CHECKPOINT_PIN = (8451101, '6074be2c4d490c5f6101fcc374a1ec72ae93456e23bb6019783b849f5dc7d47b')


def tick():
    elapsed = NATIVE_CLOCK() - STARTED
    if not math.isfinite(elapsed) or not 0 <= elapsed < 600:
        raise ValueError('Bounded metadata I/O expired; no inference grant is created.')


def physical(path):
    row = path.lstat()
    if (not path.is_absolute() or path.resolve() != path or not stat.S_ISREG(row.st_mode)
            or row.st_nlink != 1 or not 0 <= row.st_size <= 2*1024**3):
        raise ValueError('Physical bounded single-link regular metadata/runtime leaf required: '+str(path))
    ancestors = []
    for parent in path.parents:
        item = parent.lstat()
        if parent.resolve() != parent or not stat.S_ISDIR(item.st_mode):
            raise ValueError('Original physical directory ancestor required.')
        ancestors.append((str(parent), item.st_dev, item.st_ino, item.st_mode))
    return (row.st_dev,row.st_ino,row.st_mode,row.st_nlink,row.st_size,
            row.st_mtime_ns,row.st_ctime_ns),tuple(ancestors)

def full_ref(path, expected=None):
    tick(); path=Path(path); before=physical(path); digest=hashlib.sha256(); count=0
    with path.open('rb') as stream:
        opened=os.fstat(stream.fileno())
        if (opened.st_dev,opened.st_ino,opened.st_mode,opened.st_nlink,opened.st_size,
                opened.st_mtime_ns,opened.st_ctime_ns) != before[0]:
            raise ValueError('Opened original file differs from its physical path.')
        while block:=stream.read(min(1024**2,before[0][4]-count+1)):
            tick();count+=len(block);digest.update(block)
            if count>before[0][4]:raise ValueError('Original file grew during proof.')
    ref={'path':str(path),'bytes':count,'sha256':digest.hexdigest()}
    if count!=before[0][4] or physical(path)!=before or expected is not None and ref!=expected:
        raise ValueError('Original expected bytes/physical identity changed: '+str(path))
    if SNAPSHOTS.setdefault(str(path),(ref,before))!=(ref,before):
        raise ValueError('Captured authority cannot be rebased.')
    return ref

def read(ref):
    if not 0<ref['bytes']<=16*1024**2:raise ValueError('Fixed metadata read cap exceeded.')
    full_ref(ref['path'],ref)
    with Path(ref['path']).open('rb') as stream:raw=stream.read(ref['bytes']+1)
    if len(raw)!=ref['bytes'] or hashlib.sha256(raw).hexdigest()!=ref['sha256']:
        raise ValueError('Original metadata changed during its bounded parse.')
    value=json.loads(raw,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
    full_ref(ref['path'],ref)
    return value

def put(ref):
    row={k:ref[k] for k in ('path','bytes','sha256')}
    if row['path'] in FILES and FILES[row['path']]!=row:
        raise ValueError('Two source observations disagree about one original leaf.')
    FILES[row['path']]=row


def add(reference):
    global TOTAL_BYTES
    reference = {key: reference[key] for key in ('path', 'bytes', 'sha256')}
    previous = SNAPSHOTS.get(reference['path'])
    if previous is None or previous[0] != reference or physical(Path(reference['path'])) != previous[1]:
        full_ref(reference['path'], reference)
    if reference['path'] not in FILES:
        TOTAL_BYTES += reference['bytes']
    put(reference)
    if len(FILES) > 30000 or TOTAL_BYTES > 5 * 1024**3:
        raise ValueError('Finite complete-file composition exceeds its declared scope.')


def metadata(reference):
    value = read(reference)
    put(reference)
    return value


def original_build_checks(runtime):
    """Reuse the exact reviewed entry's pure build verifier, not its main."""
    reference = full_ref(ENTRY / 'run_dbn.py')
    if (reference['bytes'], reference['sha256']) != ENTRY_PIN:
        raise ValueError('Reviewed original entry changed.')
    add(reference)
    with Path(reference['path']).open('rb') as stream:
        raw = stream.read(reference['bytes'] + 1)
    if hashlib.sha256(raw).hexdigest() != reference['sha256']:
        raise ValueError('Original verifier bytes changed.')
    tree = ast.parse(raw)
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef)
                 and n.name == 'verify_build_records']
    if len(functions) != 1:
        raise ValueError('Unique reviewed build verifier required.')
    scope = {'Path': Path, 'HERE': ENTRY, 'REQUIREMENTS_PIN': REQUIREMENTS_PIN,
             'namespace': {'MADMOM_REVISION': MADMOM_REVISION},
             'measure': SimpleNamespace(retain=lambda p, held=None, expected=None: full_ref(p, expected),
                                        read_json=lambda r, _: read(r))}
    exec(compile(ast.Module(body=functions, type_ignores=[]), reference['path'], 'exec'), scope)
    scope['verify_build_records'](runtime, FILES, SNAPSHOTS)


def guard(reference, stdout_reference, stderr_reference, command, sources):
    value = metadata(reference)
    add(stdout_reference); add(stderr_reference)
    if (value.get('status') != 'complete' or value.get('returncode') != 0
            or value.get('source_inventory_unchanged') is not True
            or value.get('command') != command
            or value.get('limits') != {'process_tree_mib': 3072, 'available_floor_mib': 256,
                'deadline_seconds': 600, 'minimum_launch_mib': 1536}
            or value.get('source_hashes_at_launch') != sources
            or value.get('stdout_sha256') != stdout_reference['sha256']
            or value.get('stderr_sha256') != stderr_reference['sha256']):
        raise ValueError('Actual unchanged source/caps/command/stream guard required.')
    if stdout_reference['bytes'] > 1024**2:
        raise ValueError('Actual stdout footer exceeds bound.')
    with Path(stdout_reference['path']).open('rb') as handle:
        raw = handle.read(stdout_reference['bytes'] + 1)
    if hashlib.sha256(raw).hexdigest() != stdout_reference['sha256']:
        raise ValueError('Original stdout changed during footer read.')
    return json.loads(raw.splitlines()[-1])


def packages(selected):
    """Observe complete installed RECORD membership without package import."""
    closure = {}
    for name in sorted(selected):
        distribution = importlib.metadata.distribution(name)
        members = []
        for member in distribution.files or ():
            if str(member).endswith(('.pyc', '.pyo')) or '__pycache__' in str(member):
                continue
            path = Path(distribution.locate_file(member)).resolve()
            add(full_ref(path))
            members.append({'record_member': str(member), 'resolved_path': str(path)})
        if not members:
            raise ValueError('Complete original RECORD membership unavailable: ' + name)
        closure[name] = {'version': distribution.version,
                         'members': sorted(members, key=lambda r: r['record_member'])}
    return closure


def fingerprints(names):
    result = {}
    for name in names:
        try:
            value = importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            result[name] = {'status': 'missing'}
            continue
        matches = [p for p in value.files or () if str(p).endswith('.dist-info/METADATA')]
        if len(matches) != 1:
            raise ValueError('Ambiguous original METADATA state: ' + name)
        reference = full_ref(Path(value.locate_file(matches[0])).resolve())
        add(reference)
        result[name] = {'status': 'present', 'version': value.version,
                        'metadata_path': reference['path']}
    return result


def membership(selection):
    for folder, expected in (('src/djai', 114), ('tests', 125)):
        actual = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / folder).rglob('*.py'))
        original = sorted(n for n in selection['files'] if n.startswith(folder + '/'))
        if len(actual) != expected or actual != original:
            raise ValueError('Original current production/test membership changed.')


def owners(path):
    rows = []
    for parent in (path, *path.parents):
        item = parent.lstat()
        if parent.resolve() != parent or parent.is_symlink() or not stat.S_ISDIR(item.st_mode):
            raise ValueError('Physical publication ancestors required.')
        rows.append((str(parent), item.st_dev, item.st_ino, item.st_mode))
    return tuple(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--inputs-bytes', type=int, required=True)
    parser.add_argument('--inputs-sha256', required=True)
    args = parser.parse_args()
    if Path(sys.prefix) != ROOT / '.venv' or not sys.dont_write_bytecode:
        raise ValueError('Original primary virtualenv/-B metadata entry required.')
    if any(n.split('.')[0] in {'djai', 'torch', 'numpy', 'madmom', 'beat_this'} for n in sys.modules):
        raise ValueError('Composer must not inherit target package imports.')
    own = full_ref(Path(__file__).resolve()); add(own)
    inputs_reference = {'path': str(args.inputs), 'bytes': args.inputs_bytes,
                        'sha256': args.inputs_sha256}
    inputs = metadata(inputs_reference)
    if inputs.get('schema') != 'fixed-dbn-runtime-composition-inputs-v1':
        raise ValueError('Explicit reviewed real future input receipt required.')
    selection_ref = full_ref(HERE / 'SOURCE-SELECTION.json')
    if (selection_ref['bytes'], selection_ref['sha256']) != SOURCE_SELECTION_PIN:
        raise ValueError('Current114/125 source-selection identity changed.')
    selection = metadata(selection_ref); membership(selection)
    for name, pin in selection['files'].items():
        add({'path': str(ROOT / name), **pin})
    members = sorted(n for n in selection['files'] if n.startswith('src/djai/'))
    source_hashes = {str(ROOT / n): selection['files'][n]['sha256'] for n in members}
    requirements_ref = full_ref(ENTRY / 'ADMISSION-REQUIREMENTS.json')
    if (requirements_ref['bytes'], requirements_ref['sha256']) != REQUIREMENTS_PIN:
        raise ValueError('Original forty package versions changed.')
    requirements = metadata(requirements_ref)
    original_distribution = metadata(inputs['original_distribution_observation_reference'])
    if (inputs['original_distribution_observation_reference']['bytes'],
            inputs['original_distribution_observation_reference']['sha256']) != (
                12563501, 'fa6798bdf0de9e02de15cb15429487799391f242c265576fe758dea1afe33f39'):
        raise ValueError('Exact original full forty observation required.')
    for row in original_distribution['files']:
        add(row)
    prior = metadata(inputs['prior_inference_mapping_reference'])
    if (inputs['prior_inference_mapping_reference']['bytes'],
            inputs['prior_inference_mapping_reference']['sha256']) != (
                133316, '09901edec849ca17e3c392eec0f277a65228f1010845b7c4cb6228c39ef99dde'):
        raise ValueError('Exact closed original inference mappings required.')
    for row in prior['post_inference_mapped_files']:
        add(row['reference'])
    # Incoming refs are REAL future records, never a filled template or old40 pass.
    for key in ('build_action_reference', 'build_provenance_reference',
                'wheel_inspection_reference', 'compiled_import_receipt'):
        metadata(inputs[key])
    action = metadata(inputs['build_action_reference'])
    for stage in action['stages']:
        for role in ('stdout', 'stderr'):
            add(stage[role])
    wheel = metadata(inputs['wheel_inspection_reference']); add(wheel['wheel'])
    build_command = ['.venv/bin/python', '-B', str(HERE.parent / 'build_action/run_guarded_build.py'), '--execute']
    # The actual existing relative child command is preserved exactly.
    build_command[2] = (HERE.parent / 'build_action/run_guarded_build.py').relative_to(ROOT).as_posix()
    footer = guard(inputs['build_guard_reference'], inputs['build_stdout_reference'],
                   inputs['build_stderr_reference'], build_command, source_hashes)
    if footer != {'status': 'dependency_action_completed_fresh_runtime_admission_required',
                  'record': inputs['build_action_reference']['path']}:
        raise ValueError('Actual build footer not associated with original ACTION.')
    native = metadata(inputs['native_import_observation_reference'])
    if (native.get('schema') != 'actual-code-only-dbn-native-import-observation-v1'
            or native.get('status') != 'actual_fixed_DBN_imports_complete'
            or native.get('compiled_import_receipt') != inputs['compiled_import_receipt']
            or native.get('models_included') is not False):
        raise ValueError('Fresh actual DBN/native import mapping observation required.')
    if len(native['mapped_files']) != len({r['path'] for r in native['mapped_files']}):
        raise ValueError('Duplicate native mappings are not an original observation.')
    for row in native['mapped_files']:
        add(row)
    footer = guard(inputs['native_import_guard_reference'], inputs['native_import_stdout_reference'],
                   inputs['native_import_stderr_reference'], inputs['native_import_command'], source_hashes)
    if footer != {'terminal_dbn_import_mapping_complete': True,
                  'observation_reference': inputs['native_import_observation_reference']}:
        raise ValueError('Fresh native import footer not bound to original mapped record.')
    for row in inputs['bootstrap_and_native_references']:
        add(row)
    for path in (ENTRY / 'run_dbn.py', ENTRY / 'ADMISSION-REQUIREMENTS.json',
                 COMPARISON / 'compare_decoders.py', COMPARISON / 'original-measure_b03.py.txt',
                 COMPARISON.parent / 'guard_b03.py', ROOT / 'scripts/run_guarded_check.py'):
        add(full_ref(path))
    protocol_ref = full_ref(COMPARISON.parent / 'B03-PROTOCOL.json')
    if (protocol_ref['bytes'], protocol_ref['sha256']) != (3160, 'dbe5bbc3b379760a7e6f0a09c0504dd2b6938fce018f0f3229450ac3d4709670'):
        raise ValueError('Original two editions/protocol changed.')
    protocol = metadata(protocol_ref)
    add({'path': str(ROOT / protocol['manifest_relative_path']),
         'bytes': protocol['manifest_bytes'], 'sha256': protocol['manifest_sha256']})
    for case in protocol['cases']:
        for role in ('audio', 'annotation'):
            add({'path': str(ROOT / case[role + '_relative_path']),
                 'bytes': case[role + '_bytes'], 'sha256': case[role + '_sha256']})
    checkpoint = inputs['checkpoint_reference']
    if (checkpoint['path'] != str(ROOT / 'models/beat-this-small0/small0.ckpt')
            or (checkpoint['bytes'], checkpoint['sha256']) != CHECKPOINT_PIN):
        raise ValueError('Exact original B03 small0 checkpoint required.')
    add(checkpoint)
    manifest = metadata(inputs['model_manifest_reference'])
    if (inputs['model_manifest_reference']['path'] != str(ROOT / 'models/beat-this-small0/manifest.json')
            or (inputs['model_manifest_reference']['bytes'], inputs['model_manifest_reference']['sha256'])
               != (648, 'c1bcaeb5cb11a273e2c176571ea022c4160244a6320d881022e256c68f9bc423')
            or manifest['sha256'] != checkpoint['sha256'] or manifest['bytes'] != checkpoint['bytes']):
        raise ValueError('Exact original cloud B03 model manifest required.')
    closed_measurement = metadata(inputs['closed_b03_measurement_reference'])
    if ((inputs['closed_b03_measurement_reference']['bytes'], inputs['closed_b03_measurement_reference']['sha256'])
            != (20616, 'c79814dbece62f9cd55a09351198acc981b9c453a77aedd12bc23a4e856d8e6c')
            or closed_measurement['selected_model'] != manifest):
        raise ValueError('Selected model differs from the closed original B03 record.')
    selected = set(requirements['original_forty_versions']) | {'Cython', 'wheel', 'pytest-runner', 'mido', 'madmom'}
    distribution = packages(selected)
    names = ['all-in-one-infer', 'beat-this', 'ctranslate2', 'demucs-infer', 'faster-whisper',
             'librosa', 'madmom-infer', 'numpy', 'omegaconf', 'onnxruntime', 'openai-whisper',
             'scipy', 'soundfile', 'soxr', 'tiktoken', 'tokenizers', 'torch', 'torchaudio']
    fingerprint = fingerprints(names)
    origins = {}
    for name in ('djai', 'psutil', 'numpy', 'soundfile', 'torch', 'torchaudio', 'soxr', 'beat_this', 'madmom'):
        spec = importlib.machinery.PathFinder.find_spec(name, [str(ROOT / 'src')] if name == 'djai' else None)
        if spec is None or spec.origin is None:
            raise ValueError('Actual selected import root missing: ' + name)
        location = str(Path(spec.origin).resolve())
        if location not in FILES or native['import_roots'].get(name) != location:
            raise ValueError('Fresh observed package import root is not admitted: ' + name)
        origins[name] = location
    abi = metadata(inputs['compiled_import_receipt'])
    for key in ('compiled_hmm', 'madmom_initializer', 'official_dbn_source', 'installed_beat_this_postprocessor'):
        add(abi[key])
    package_parent = Path(origins['madmom']).parent.parent
    for row in wheel['member_rows']:
        if row['path'].startswith('madmom/'):
            add({'path': str(package_parent / row['path']), 'bytes': row['bytes'], 'sha256': row['sha256']})
    value = {'schema': 'b03-fixed-dbn-runtime-admission-v1', 'status': 'metadata_composed_not_inference_admitted',
             'source_members': members, 'test_members': sorted(n for n in selection['files'] if n.startswith('tests/')),
             'import_roots': origins, 'distribution_closure': distribution,
             'fingerprint_metadata': fingerprint, 'original_forty_versions': requirements['original_forty_versions'],
             'madmom_source_revision': MADMOM_REVISION, 'madmom_models_included': False,
             'composition_source_reference': own, 'composition_inputs_reference': inputs_reference,
             'source_selection_reference': selection_ref,
             **{k: inputs[k] for k in ('build_action_reference', 'build_provenance_reference',
                'wheel_inspection_reference', 'compiled_import_receipt', 'checkpoint_reference',
                'model_manifest_reference', 'native_import_observation_reference', 'build_guard_reference',
                'native_import_guard_reference')}}
    original_build_checks(value)
    for path, row in sorted(FILES.items()):
        full_ref(path, row)
    if distribution != packages(selected) or fingerprint != fingerprints(names):
        raise ValueError('Original distribution/METADATA membership changed during composition.')
    membership(selection)
    value['files'] = [FILES[n] for n in sorted(FILES)]
    payload = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    if len(payload) > 16 * 1024**2:
        raise ValueError('Original runtime metadata exceeds 16MiB.')
    destination = Path(inputs['destination'])
    if (destination.parent != ROOT / '.runtime/cloud-reports'
            or not destination.name.startswith('b03-fixed-dbn-runtime-') or destination.suffix != '.json'):
        raise ValueError('Only new exclusive fixed DBN metadata destination allowed.')
    parent_proof = owners(destination.parent); owner = None
    try:
        with destination.open('xb') as stream:
            current = os.fstat(stream.fileno()); owner = (current.st_dev, current.st_ino, current.st_mode)
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        written = full_ref(destination, {'path': str(destination), 'bytes': len(payload),
                                        'sha256': hashlib.sha256(payload).hexdigest()})
        if distribution != packages(selected) or fingerprint != fingerprints(names):
            raise ValueError('Original installed membership changed after publication.')
        membership(selection)
        for path, (reference, original) in tuple(SNAPSHOTS.items()):
            full_ref(path, reference)
            if physical(Path(path)) != original:
                raise ValueError('Original authority changed after publication.')
        item = destination.lstat()
        if ((item.st_dev, item.st_ino, item.st_mode) != owner or owners(destination.parent) != parent_proof):
            raise ValueError('Original publication descriptor/ancestors changed.')
        tick()
    except BaseException as error:
        try:
            item = destination.lstat()
            if (owner is not None and (item.st_dev, item.st_ino, item.st_mode) == owner
                    and item.st_nlink == 1 and stat.S_ISREG(item.st_mode)
                    and owners(destination.parent) == parent_proof):
                destination.unlink()
        except FileNotFoundError:
            pass
        except BaseException as cleanup_error:
            error.add_note('Secondary owned publication retraction failed: ' + repr(cleanup_error))
        raise
    print(json.dumps({'status': 'metadata_composed_NO_inference', 'admission_reference': written,
                      'files': len(FILES), 'source_members': 114, 'test_members': 125,
                      'actual_distribution_count': len(distribution), 'target_imports_executed': False}))


if __name__ == '__main__':
    main()
