"""Inactive root-admitted single-source HDEMUCS runtime calibration.

No model inference happens before a fresh root-reviewed CONFIG/runtime admission.
This driver does not qualify stem labels, vocal removal, musical bars, or an intro.
"""
import time
ENTRY_STARTED = time.monotonic()
NATIVE_CLOCK = time.monotonic
import hashlib
import importlib.machinery
import importlib.metadata
import json
import math
import os
from pathlib import Path
import stat
import sys
import uuid
from contextlib import ExitStack

ROOT = Path('/workspaces/djai-engine')
HERE = ROOT/'development/hdemucs-single-source-calibration-candidate'
CONFIG = HERE/'CONFIG.json'
CHECKPOINT = ROOT/'models/hdemucs-musdb/checkpoint.pt'
MODEL_MANIFEST = ROOT/'models/hdemucs-musdb/manifest.json'
CHECKPOINT_PIN = (334697255, '85ce4420e0852344b816487b4c4bb821bd406376b93bf684b2b76aa56404c46a')
SOURCE_REFERENCE = {'path': '/workspaces/djai-engine/benchmarks/autonomous-mix/evaluation-f6019b9121944f5c9b3b780a6cd495d1/sources/synthetic-14.wav', 'bytes': 1792088, 'sha256': '0e87b1d5bf62603929c577aea47d9062a24ebcf5f5442a7959347cc811159e5d'}
WORKER_SECONDS = 60.0
STEMS = ('drums', 'bass', 'other', 'vocals')
FINGERPRINT_DISTRIBUTIONS = ('numpy', 'scipy', 'librosa', 'soundfile', 'torch', 'torchaudio',
    'beat-this', 'openai-whisper', 'tiktoken', 'faster-whisper', 'ctranslate2', 'tokenizers',
    'all-in-one-infer', 'madmom-infer', 'demucs-infer', 'omegaconf', 'onnxruntime', 'soxr')
RETAINED = {}
ALIASES = {}


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False).encode('utf-8')


def tick():
    now = NATIVE_CLOCK()
    if isinstance(now,bool) or not isinstance(now,(int,float)) or not math.isfinite(now):
        raise ValueError('Original captured native clock is invalid.')
    return now


def stamp(path):
    path = Path(path)
    row = path.lstat()
    if (not path.is_absolute() or path.resolve() != path or path.is_symlink()
            or not stat.S_ISREG(row.st_mode) or row.st_nlink != 1):
        raise ValueError('An original physical single-link regular file is required: '+str(path))
    parents = []
    for parent in path.parents:
        item = parent.lstat()
        if parent.resolve() != parent or parent.is_symlink() or not stat.S_ISDIR(item.st_mode):
            raise ValueError('An original physical directory ancestor is required.')
        parents.append((str(parent), item.st_dev, item.st_ino, item.st_mode))
    return ((row.st_dev, row.st_ino, row.st_mode, row.st_nlink, row.st_size,
             row.st_mtime_ns, row.st_ctime_ns), tuple(parents))


def file_ref(path, expected=None, *, retain=True):
    tick()
    path = Path(path)
    before = stamp(path)
    digest = hashlib.sha256()
    count = 0
    with path.open('rb') as stream:
        while block := stream.read(1024*1024):
            tick()
            count += len(block)
            digest.update(block)
    ref = {'path': str(path), 'bytes': count, 'sha256': digest.hexdigest()}
    if count != before[0][4] or stamp(path) != before or expected is not None and ref != expected:
        raise ValueError('Original file bytes/physical identity changed: '+str(path))
    if retain and RETAINED.setdefault(str(path), (ref, before)) != (ref, before):
        raise ValueError('Original retained authority cannot be rebased.')
    return ref


def read_json(ref, cap=16*1024**2):
    if type(ref.get('bytes')) is not int or not 0 < ref['bytes'] <= cap:
        raise ValueError('Metadata exceeds its fixed read budget.')
    file_ref(ref['path'], ref)
    with Path(ref['path']).open('rb') as stream:
        raw = stream.read(ref['bytes']+1)
    if len(raw) != ref['bytes'] or hashlib.sha256(raw).hexdigest() != ref['sha256']:
        raise ValueError('Original bounded metadata changed during read.')
    value = json.loads(raw, parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
    encode(value)
    file_ref(ref['path'], ref)
    return value


def write_json(path, value):
    raw = encode(value)
    if len(raw) > 16*1024**2:
        raise ValueError('Observation exceeds the original metadata bound.')
    with path.open('xb') as stream:
        stream.write(raw)
    return file_ref(path, {'path': str(path), 'bytes': len(raw),
                           'sha256': hashlib.sha256(raw).hexdigest()})


def pure_proof(members):
    if sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py')) != members:
        raise ValueError('Original complete production source membership changed.')
    for path, (ref, original) in tuple(RETAINED.items()):
        file_ref(path, ref)
        if stamp(path) != original:
            raise ValueError('Original physical authority changed.')
    for path, original in ALIASES.items():
        if alias_record(Path(path)) != original:
            raise ValueError('Original executable alias/target association changed.')


def alias_record(path):
    """Retain the genuine interpreter spelling used again by jobs.run_worker."""
    path = Path(os.path.abspath(path))
    target = path.resolve()
    rows = []
    for _ in range(8):
        item = path.lstat()
        for parent in path.parents:
            if parent.resolve() != parent or parent.is_symlink():
                raise ValueError('Executable alias ancestors must be physical directories.')
        if not stat.S_ISLNK(item.st_mode):
            if path != target:
                raise ValueError('Executable alias chain differs from its resolved target.')
            return (tuple(rows), str(target), stamp(target))
        link = os.readlink(path)
        rows.append((str(path), item.st_dev, item.st_ino, item.st_mode, item.st_size,
                     item.st_mtime_ns, item.st_ctime_ns, link))
        path = Path(os.path.abspath(path.parent/link))
    raise ValueError('Executable alias chain exceeds its bounded admission.')


def distribution_proof(observation, admitted):
    """Read package metadata only; no third-party package code before admission."""
    required = {'torch', 'torchaudio', 'numpy', 'soundfile', 'psutil', 'cffi'}
    distributions = observation['distribution_closure']
    if not required <= set(distributions):
        raise ValueError('The selected separator/scan runtime closure is incomplete.')
    for name, row in distributions.items():
        distribution = importlib.metadata.distribution(name)
        actual = sorted((str(p), str(Path(distribution.locate_file(p)).resolve()))
                        for p in distribution.files or ()
                        if not str(p).endswith(('.pyc', '.pyo')) and '__pycache__' not in str(p))
        expected = sorted((p['record_member'], p['resolved_path']) for p in row['members'])
        if distribution.version != row['version'] or actual != expected:
            raise ValueError('Original distribution version/RECORD membership changed: '+name)
        if any(path not in admitted for _, path in expected):
            raise ValueError('A distribution member was not fully byte-admitted.')
    if set(observation['fingerprint_metadata']) != set(FINGERPRINT_DISTRIBUTIONS):
        raise ValueError('All eighteen cache.fingerprint metadata states are required.')
    for name in FINGERPRINT_DISTRIBUTIONS:
        row = observation['fingerprint_metadata'][name]
        try:
            distribution = importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            if row.get('status') != 'missing':
                raise ValueError('An originally present fingerprint distribution is missing.')
            continue
        metadata = [p for p in distribution.files or () if str(p).endswith('.dist-info/METADATA')]
        if (row.get('status') != 'present' or row.get('version') != distribution.version
                or len(metadata) != 1
                or str(Path(distribution.locate_file(metadata[0])).resolve()) != row['metadata_path']
                or row['metadata_path'] not in admitted):
            raise ValueError('Original fingerprint metadata changed: '+name)


def preflight():
    config_ref = file_ref(CONFIG)
    config = read_json(config_ref)
    if config.get('status') != 'root_reviewed_ready_for_single_source_calibration':
        raise ValueError('Inactive proposal: root-reviewed fresh runtime/source admission is required.')
    runtime_ref = config['runtime_admission_reference']
    inventory = read_json(runtime_ref)
    if inventory.get('schema') != 'hdemucs-single-source-calibration-runtime-v1':
        raise ValueError('This observation requires its own post-integration runtime epoch.')
    rows = inventory['files']
    members = inventory['source_members']
    if (members != sorted(set(members)) or len(members) != 114
            or len(rows) != len({r['path'] for r in rows})
            or any(Path(n).parent.as_posix() != 'src/djai' for n in members)):
        raise ValueError('Explicit complete flat114 source membership is required.')
    for row in rows:
        file_ref(row['path'], row)
    admitted = {row['path']: row for row in rows}
    own_ref = file_ref(Path(__file__).resolve())
    if (admitted.get(own_ref['path']) != own_ref
            or any(str(ROOT/n) not in admitted for n in members)
            or str(ROOT/'scripts/run_guarded_check.py') not in admitted):
        raise ValueError('Driver, original guard and full production source must be admitted.')
    observation = read_json(inventory['distribution_observation_reference'])
    for row in observation['files']:
        ref = {key: row[key] for key in ('path', 'bytes', 'sha256')}
        if admitted.get(ref['path']) != ref:
            raise ValueError('Runtime differs from its full distribution/native observation.')
    imported = read_json(inventory['import_observation_reference'])
    if imported.get('status') != 'actual_imports_complete_no_inference':
        raise ValueError('Original selected import/native observation is required.')
    if any(admitted.get(r['path']) != r for r in imported['mapped_files']):
        raise ValueError('An observed native mapping was not pre-admitted.')
    learned_imports = read_json(inventory['inference_mapping_observation_reference'])
    if (learned_imports.get('schema') != 'genuine-installed-beat-observation-v1'
            or len(learned_imports.get('new_native_files_not_pre_admitted', [])) != 10):
        raise ValueError('The original actual BeatThis ten additional mapped files must be retained.')
    if any(admitted.get(row['reference']['path']) != row['reference']
           for row in learned_imports['post_inference_mapped_files']):
        raise ValueError('A previously observed inference mapping was omitted from fresh admission.')
    distribution_proof(observation, admitted)
    for name in ('djai', 'psutil', 'numpy', 'soundfile', 'torch', 'torchaudio'):
        spec = importlib.machinery.PathFinder.find_spec(name)
        if spec is None or spec.origin is None:
            raise ValueError('Selected module origin is unavailable: '+name)
        origin = str(Path(spec.origin).resolve())
        if origin != inventory['import_roots'].get(name) or origin not in admitted:
            raise ValueError('Actual module origin was not fully admitted: '+name)
        if name == 'djai' and origin != str(ROOT/'src/djai/__init__.py'):
            raise ValueError('Actual package root differs from the admitted source tree.')
    checkpoint = file_ref(CHECKPOINT)
    if ((checkpoint['bytes'], checkpoint['sha256']) != CHECKPOINT_PIN
            or admitted.get(str(CHECKPOINT)) != checkpoint):
        raise ValueError('Exact installed HDEMUCS_HIGH_MUSDB checkpoint is required.')
    manifest_ref = file_ref(MODEL_MANIFEST)
    if (admitted.get(str(MODEL_MANIFEST)) != manifest_ref
            or (manifest_ref['bytes'],manifest_ref['sha256']) !=
               (761,'49d1c0db5c1de3674d72ac7a6f62e8e731ea4bbba2268746d116beb77da0b67b')):
        raise ValueError('Original model manifest must be pre-admitted.')
    manifest = read_json(manifest_ref)
    if (manifest.get('name') != 'HDEMUCS_HIGH_MUSDB'
            or manifest.get('sha256') != CHECKPOINT_PIN[1]
            or manifest.get('bytes') != CHECKPOINT_PIN[0]
            or manifest.get('source_url') != 'https://download.pytorch.org/torchaudio/models/hdemucs_high_musdbhq_only.pt'
            or manifest.get('sources') != list(STEMS)
            or manifest.get('sample_rate_hz') != 44100 or manifest.get('channels') != 2):
        raise ValueError('Exact installed publisher-model identity/configuration required.')
    sources = [dict(SOURCE_REFERENCE)]
    if config.get('sources') != sources:
        raise ValueError('Only the exact failed original synthetic-14 is in this calibration.')
    for row in sources:
        if admitted.get(row['path']) != row:
            raise ValueError('The original calibration source must be in fresh admission.')
        file_ref(row['path'], row)
    protocol_ref = file_ref(HERE/'PROTOCOL.json')
    if admitted.get(protocol_ref['path']) != protocol_ref:
        raise ValueError('The original calibration protocol must be pre-admitted.')
    protocol = read_json(protocol_ref)
    if (protocol.get('source') != SOURCE_REFERENCE or protocol.get('worker_seconds') != WORKER_SECONDS
            or protocol.get('source_native_geometry') !=
               {'frames':224000, 'sample_rate_hz':16000, 'channels':2, 'subtype':'FLOAT'}):
        raise ValueError('Fixed source/measurement protocol differs.')
    pure_proof(members)
    return config, inventory, admitted, observation, sources, manifest_ref, manifest


def bind_guard(config, inventory, admitted):
    # All project and third-party imports follow complete original-byte admission.
    import psutil
    from djai import audio
    supervisor = psutil.Process().parent()
    if supervisor is None:
        raise ValueError('The actual original enclosing guard is required.')
    birth = supervisor.create_time()
    guard = ROOT/'scripts/run_guarded_check.py'
    if not any(Path(a).resolve() == guard for a in supervisor.cmdline()
               if a.endswith('run_guarded_check.py')):
        raise ValueError('Actual direct parent is not the original run_guarded_check.')
    output = Path(os.readlink('/proc/self/fd/1'))
    error = Path(os.readlink('/proc/self/fd/2'))
    if (output.name != 'stdout.txt' or error != output.parent/'stderr.txt'
            or output.parent.parent != ROOT/'.runtime/verification'
            or not output.parent.name.startswith('guarded-')):
        raise ValueError('Original guard-owned output streams are required.')
    streams = [(os.fstat(fd).st_dev, os.fstat(fd).st_ino, os.fstat(fd).st_mode) for fd in (1, 2)]
    state_ref = file_ref(output.parent/'result.json', retain=False)
    state = read_json(state_ref)
    RETAINED.pop(state_ref['path'])  # Genuine parent status changes at terminal.
    if (state.get('status') != 'running' or state.get('limits') !=
            {'process_tree_mib':3072, 'available_floor_mib':256,
             'deadline_seconds':600, 'minimum_launch_mib':1536}
            or state.get('command') != [config['interpreter_command'], '-B', str(Path(__file__).resolve())]
            or state.get('source_hashes_at_launch') !=
               {str(ROOT/n):admitted[str(ROOT/n)]['sha256'] for n in inventory['source_members']}):
        raise ValueError('Original guard command/limits/source inventory differs.')
    native = {'python':Path(sys.executable).resolve(), 'supervisor_python':Path(supervisor.exe()).resolve(),
              'ffmpeg':Path(audio.executable('ffmpeg')).resolve(), 'ffprobe':Path(audio.executable('ffprobe')).resolve()}
    if any(str(path) not in admitted for path in native.values()):
        raise ValueError('Original interpreter/decoder origins must be pre-admitted.')
    ALIASES[str(Path(os.path.abspath(sys.executable)))] = alias_record(Path(sys.executable))
    def guard_live():
        tick()
        if not supervisor.is_running() or supervisor.create_time() != birth:
            raise ValueError('Original parent PID/birth identity changed.')
        current = psutil.Process()
        rss = 0
        for process in [current, *current.children(recursive=True)]:
            try:
                rss += process.memory_info().rss
            except psutil.NoSuchProcess:
                pass
        if rss > 3072*1024**2 or psutil.virtual_memory().available < 256*1024**2:
            raise ValueError('Original process-memory/floor policy is unavailable.')
    guard_live()
    return guard_live, streams, {'guard_result_path':str(output.parent/'result.json'),
        'guard_running_snapshot':state, 'parent_pid':supervisor.pid, 'parent_birth':birth,
        'native_origins':{k:admitted[str(v)] for k,v in native.items()}}


def inspect_result(result, source, worker, manifest, admitted):
    import soundfile as sf
    result_path = Path(result['result_path']); destination = result_path.parent
    if destination.parent != worker or result_path.name != 'separation.json':
        raise ValueError('Actual result escaped the one exclusive calibration job.')
    result_ref = file_ref(result_path)
    if read_json(result_ref,32*1024**2) != result:
        raise ValueError('Returned worker result differs from original saved bytes.')
    status_ref = file_ref(destination/'job-status.json'); status = read_json(status_ref)
    request_ref = file_ref(destination/'job.json'); request = read_json(request_ref)
    if (request != {'source':source['path'],'source_sha256':source['sha256'],
                    'destination':str(destination),'segment_seconds':2.0,'overlap':0.25}
            or status.get('status') != 'complete' or status.get('cleanup_complete') is not True
            or status.get('cleanup_state') != 'verified_observed_identities'
            or status.get('result_sha256') != result_ref['sha256']
            or status.get('request_sha256') != request_ref['sha256']
            or status.get('source_sha256') != source['sha256']
            or status.get('limits') != {'timeout_seconds':WORKER_SECONDS,'memory_mib':3072,
                'available_memory_floor_mib':256,'cleanup_seconds':5.0}):
        raise ValueError('Original complete worker request/status/budget/cleanup did not agree.')
    expected_code = {str(q):admitted[str(q)]['sha256'] for q in sorted((ROOT/'src/djai').glob('*.py'))}
    supervision = result['supervision']
    if (status.get('implementation_hashes') != expected_code
            or supervision.get('implementation_hashes') != expected_code
            or supervision.get('cleanup_complete') is not True
            or supervision.get('containment_mode') != 'observed_pid_birth'
            or supervision.get('request_sha256') != request_ref['sha256']
            or supervision.get('worker_result_sha256_before_supervisor_fields') !=
               status.get('worker_result_sha256_before_supervisor_fields')
            or not status.get('observed_process_identities')
            or result.get('source') != source['path'] or result.get('source_sha256') != source['sha256']
            or result.get('model') != manifest or result.get('status') != 'complete'
            or result.get('resources') != status.get('resources')):
        raise ValueError('Original source/model/code/complete worker associations differ.')
    if result.get('configuration') != {'segment_seconds':2.0,'overlap':0.25,'device':'cpu','threads':2,
            'weighting':'Hann with 0.001 floor, normalized overlap/add'}:
        raise ValueError('Original two-second/.25-overlap CPU recipe changed.')
    for value in [result.get('elapsed_seconds'),result['resources'].get('elapsed_seconds'),
                  result['resources'].get('peak_process_tree_rss_mib')]:
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value <= 0:
            raise ValueError('Completed timing/resource observations must be finite and positive.')
    if result['resources']['elapsed_seconds'] > WORKER_SECONDS or result['resources']['peak_process_tree_rss_mib'] > 3072:
        raise ValueError('Recorded worker observation exceeded its fixed calibration allowance.')
    original_info = sf.info(source['path'])
    if (original_info.frames,original_info.samplerate,original_info.channels,original_info.subtype)!=(224000,16000,2,'FLOAT'):
        raise ValueError('Original exact14-second native source header differs.')
    frames = 617400
    if result.get('canonical_frames') != frames or result.get('duration_seconds') != 14.0:
        raise ValueError('Actual canonical duration/frame count differs from admitted native14s extent.')
    canonical = destination/'canonical.wav'; canonical_ref = file_ref(canonical)
    if result.get('canonical_path') != str(canonical) or result.get('canonical_sha256') != canonical_ref['sha256']:
        raise ValueError('Canonical path/full hash differs.')
    if [row.get('name') for row in result['stems']] != list(STEMS):
        raise ValueError('Original four stem names/order differ.')
    refs = []
    for name,row in zip(STEMS,result['stems']):
        path=destination/(name+'.wav'); ref=file_ref(path); refs.append(ref)
        if (row.get('path') != str(path) or row.get('sha256') != ref['sha256']
                or row.get('frames') != frames or row.get('sample_rate_hz') !=44100
                or row.get('channels') !=2 or row.get('time_origin_seconds') !=0
                or row.get('normalization_applied') is not False):
            raise ValueError('Original aligned stem geometry/full hash differs.')
    for ref in [canonical_ref,*refs]:
        header=sf.info(ref['path'])
        if (header.frames,header.samplerate,header.channels,header.subtype)!=(frames,44100,2,'FLOAT'):
            raise ValueError('Original decoded canonical/stem header differs.')
    entries=sorted(destination.rglob('*'))
    if any(not path.is_file() or path.is_symlink() for path in entries):
        raise ValueError('Unexpected nested/aliased owned worker product.')
    products=[file_ref(path) for path in entries]
    return {'result_reference':result_ref,'request_reference':request_ref,'status_reference':status_ref,
        'canonical_reference':canonical_ref,'stem_references':refs,'owned_products':products,
        'worker_resources':result['resources'],'worker_inside_work_elapsed_seconds':result['elapsed_seconds'],
        'observed_process_identities':status['observed_process_identities'],
        'source_native_geometry':{'frames':224000,'sample_rate_hz':16000,'channels':2,'subtype':'FLOAT'},
        'canonical_geometry':{'frames':frames,'sample_rate_hz':44100,'channels':2,'subtype':'FLOAT'},
        'mapping':'full14s source resampled16000_to44100 by genuine worker; no sample-identity claim',
        'cleanup_complete':True,'configuration':result['configuration']}


def main():
    config,inventory,admitted,distributions,sources,manifest_ref,manifest=preflight()
    guard_live,streams,parent=bind_guard(config,inventory,admitted)
    from djai.separation import separate
    from djai.stem_model import installed_stem_model
    import soundfile
    if str(Path(soundfile.__file__).resolve())!=inventory['import_roots']['soundfile']:
        raise ValueError('Actual header reader differs from admitted module root.')
    distribution_proof(distributions,admitted)
    installed=installed_stem_model()
    if installed is None or installed[0]!=CHECKPOINT or installed[1]!=manifest:
        raise ValueError('Actual installed model/manifest differs.')
    owned=ROOT/'.runtime/hdemucs-single-source-calibration'/('calibration-'+uuid.uuid4().hex)
    owned.mkdir(parents=True,exist_ok=False); worker=owned/'worker';worker.mkdir()
    guard_live();pure_proof(inventory['source_members'])
    # Only the actual enclosing run_guarded_check owns the600-second hard wall.
    # No secondary whole-job deadline is constructed or reset. It can terminate
    # this measurement before the separate60-second worker ceiling expires.
    guard_live()
    started=NATIVE_CLOCK()
    result=separate(Path(SOURCE_REFERENCE['path']),worker,segment_seconds=2.0,
                    timeout_seconds=WORKER_SECONDS,memory_mib=3072,model='hdemucs')
    completed=NATIVE_CLOCK()
    if not all(math.isfinite(x) for x in (started,completed)) or completed<=started:
        raise ValueError('Original parent call timing is invalid.')
    guard_live()
    row=inspect_result(result,SOURCE_REFERENCE,worker,manifest,admitted)
    summary={'schema':'one-source-hdemucs-runtime-calibration-v1',
        'status':'published_requires_terminal_footer_not_production_policy',
        'source_reference':SOURCE_REFERENCE,'runtime_admission_reference':config['runtime_admission_reference'],
        'checkpoint_reference':admitted[str(CHECKPOINT)],'model_manifest_reference':manifest_ref,
        'original_guard':parent,'worker':row,'worker_measurement_ceiling_seconds':WORKER_SECONDS,
        'separate_call_elapsed_seconds':completed-started,
        'elapsed_scope':'parent genuine separate entry through returned fully supervised publication; excludes driver post-inspection',
        'entry_elapsed_before_dispatch_seconds':started-ENTRY_STARTED,
        'entry_started_for_measurement_only':ENTRY_STARTED,
        'whole_deadline_authority':'actual enclosing original run_guarded_check; no secondary600 deadline',
        'claims':{'production_admission_changed':False,'runtime_upper_bound':False,'vocal_absence':False,
                  'separation_quality':False,'public20_replay':False,'cold_filesystem_cache':False},
        'limitations':['One fresh worker process on one retained14-second controlled-tone source.',
            'OS filesystem/library caches may already be warm; this is not a cold-machine bound.',
            'Worker timing and parent-call timing remain separate; failed/censored runs are not completed costs.',
            'The original outer guard is the600-second authority; its native start is not exported to this entry.',
            'Full canonical/stem hashes and headers establish artifact association, not independent signal-quality metrics.',
            'Observed PID/birth cleanup is not kernel containment of unseen descendants.']}
    summary_ref=write_json(owned/'summary.json',summary)
    print(json.dumps({'phase':'calibration_summary_published_before_terminal_proof','summary_reference':summary_ref}),flush=True)
    guard_live();distribution_proof(distributions,admitted)
    if sorted(str(q) for q in Path(row['result_reference']['path']).parent.rglob('*'))!=sorted(q['path'] for q in row['owned_products']):
        raise ValueError('Original owned output membership changed.')
    pure_proof(inventory['source_members'])
    if streams!=[(os.fstat(fd).st_dev,os.fstat(fd).st_ino,os.fstat(fd).st_mode) for fd in (1,2)]:
        raise ValueError('Original guard output stream descriptors changed.')
    tick()
    os.write(1,encode({'terminal_hdemucs_calibration_complete':True,'summary_reference':summary_ref})+b'\n')


if __name__=='__main__':
    main()
