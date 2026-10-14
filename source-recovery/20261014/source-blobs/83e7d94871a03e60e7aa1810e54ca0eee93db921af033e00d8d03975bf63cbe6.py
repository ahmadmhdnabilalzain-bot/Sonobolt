"""Inactive root-admitted conditional reference measurement on two real recordings.

No model inference happens before a fresh root-reviewed CONFIG/runtime admission.
This driver does not qualify stem labels, vocal removal, musical bars, or an intro.
"""
import time
STARTED = time.monotonic()
NATIVE_CLOCK = time.monotonic
DEADLINE = STARTED + 600.0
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
HERE = ROOT/'development/natural-voice-constructed-reference-candidate/ready'
PROTOCOL = HERE/'PROTOCOL.json'
METRICS = HERE/'reference_metrics.py'
PROTOCOL_PIN = (4374, '1f3f4d12af32ec9e918da2d4eed9d575a63192ff41f0703b780c98cf09a38cf7')
CONFIG = HERE/'CONFIG.json'
CHECKPOINT = ROOT/'models/hdemucs-musdb/checkpoint.pt'
MODEL_MANIFEST = ROOT/'models/hdemucs-musdb/manifest.json'
CHECKPOINT_PIN = (334697255, '85ce4420e0852344b816487b4c4bb821bd406376b93bf684b2b76aa56404c46a')
SOURCE_PINS = (
    ('benchmarks/natural-voice-constructed-reference/female1-long_tones.wav', 1042802, 'e1ff90d89de7e30a4dd717dd642173e57b083832f38e74eb8033d349c02bc340'),
    ('benchmarks/guitarset-pilot/audio/00_BN1-129-Eb_solo_mic.wav', 1969056, '2a6057d0485d8ee2f4a04175ee085d610c0f7a13194e083b13ce803bec091d43'))
METADATA_PINS = (
    ('benchmarks/natural-voice-constructed-reference/manifest.json', 8514,
     '0d18df8221618713b7236c2de66469553fe6ff1bedd25aeb12c37d5119f662eb'),
    ('benchmarks/natural-voice-constructed-reference/publisher-audio-record.json', 5602,
     '45154c10e83f94a3b3ff30d7b0dc79a8881ba4d5b50634460f9221590c735ad5'),
    ('benchmarks/natural-voice-constructed-reference/LICENSE.txt', 212,
     '30d734764796630b8b45b81122c1984a154337c9cdb792388f771f3452fb9117'),
    ('benchmarks/guitarset-pilot/manifest.json', 12112,
     '7030b9813ae825cf81d406c024093f7da92d67093e77a289a1751d937f25d089'))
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
    if not math.isfinite(now) or now >= DEADLINE:
        raise ValueError('Original whole 600-second allowance expired; no reset.')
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
    if config.get('status') != 'root_reviewed_ready_for_constructed_reference_measurement':
        raise ValueError('Inactive proposal: root-reviewed fresh runtime/source admission is required.')
    runtime_ref = config['runtime_admission_reference']
    inventory = read_json(runtime_ref)
    if inventory.get('schema') != 'constructed-natural-reference-runtime-admission-v1':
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
    if admitted.get(str(MODEL_MANIFEST)) != manifest_ref:
        raise ValueError('Original model manifest must be pre-admitted.')
    manifest = read_json(manifest_ref)
    if (manifest.get('name') != 'HDEMUCS_HIGH_MUSDB'
            or manifest.get('sha256') != CHECKPOINT_PIN[1]
            or manifest.get('bytes') != CHECKPOINT_PIN[0]
            or manifest.get('source_url') != 'https://download.pytorch.org/torchaudio/models/hdemucs_high_musdbhq_only.pt'
            or manifest.get('sources') != list(STEMS)
            or manifest.get('sample_rate_hz') != 44100 or manifest.get('channels') != 2):
        raise ValueError('Exact installed publisher-model identity/configuration required.')
    sources = [{'path': str(ROOT/name), 'bytes': size,
                'sha256': digest} for name, size, digest in SOURCE_PINS]
    if config.get('sources') != sources:
        raise ValueError('Only the two exact separately recorded reference originals are admitted.')
    for row in sources:
        file_ref(row['path'], row)
    protocol_ref = file_ref(PROTOCOL)
    metric_ref = file_ref(METRICS)
    if ((protocol_ref['bytes'], protocol_ref['sha256']) != PROTOCOL_PIN
            or any(admitted.get(row['path']) != row for row in (protocol_ref, metric_ref))):
        raise ValueError('Original predeclared protocol and metric implementation must be pre-admitted.')
    protocol = read_json(protocol_ref)
    if [{k:row[k] for k in ('path','bytes','sha256')} for row in protocol['source_rows']] != sources:
        raise ValueError('Protocol original source identities changed.')
    for row in sources:
        if admitted.get(row['path']) != row:
            raise ValueError('Original source is missing from fresh runtime/source admission.')
    evidence = config['source_admission_reference']
    if admitted.get(evidence['path']) != evidence:
        raise ValueError('Root transfer/original reference metadata must be pre-admitted.')
    verified = read_json(evidence)
    if verified.get('status') != 'original_sources_byte_admitted' or verified.get('sources') != sources:
        raise ValueError('Successful original two-source admission is required, not a pending copy.')
    expected_metadata = [{'path':str(ROOT/name),'bytes':size,'sha256':digest}
                         for name,size,digest in METADATA_PINS]
    if verified.get('metadata_references') != expected_metadata:
        raise ValueError('Exact original dataset edition/license metadata must be retained.')
    for ref in verified['metadata_references']:
        if admitted.get(ref['path']) != ref:
            raise ValueError('Original edition/license metadata was not admitted.')
        file_ref(ref['path'], ref)
    pure_proof(members)
    return config, inventory, admitted, observation, sources, manifest_ref, manifest


def create_context(config, inventory, admitted, sources):
    # These real imports follow the complete source/runtime/checkpoint byte proof.
    import psutil
    from djai import audio
    from djai.mix_execution import ExecutionContext
    supervisor = psutil.Process().parent()
    if supervisor is None:
        raise ValueError('Actual original enclosing guard is required.')
    birth = supervisor.create_time()
    guard = ROOT/'scripts/run_guarded_check.py'
    if not any(Path(a).resolve() == guard for a in supervisor.cmdline()
               if a.endswith('run_guarded_check.py')):
        raise ValueError('The original parent is not run_guarded_check.py.')
    output = Path(os.readlink('/proc/self/fd/1'))
    error = Path(os.readlink('/proc/self/fd/2'))
    if (output.name != 'stdout.txt' or error != output.parent/'stderr.txt'
            or output.parent.parent != ROOT/'.runtime/verification'
            or not output.parent.name.startswith('guarded-')):
        raise ValueError('Original guard-owned stdout/stderr are required.')
    stream_identities = [(os.fstat(fd).st_dev, os.fstat(fd).st_ino, os.fstat(fd).st_mode) for fd in (1, 2)]
    state_ref = file_ref(output.parent/'result.json', retain=False)
    state = read_json(state_ref)
    RETAINED.pop(state_ref['path'])  # Original guard state legitimately changes at terminal.
    if (state.get('status') != 'running' or state.get('limits') !=
            {'process_tree_mib':3072, 'available_floor_mib':256,
             'deadline_seconds':600, 'minimum_launch_mib':1536}
            or state.get('command') != [config['interpreter_command'], '-B', str(Path(__file__).resolve())]
            or state.get('source_hashes_at_launch') !=
               {str(ROOT/n): admitted[str(ROOT/n)]['sha256'] for n in inventory['source_members']}):
        raise ValueError('Original launch command/resource/source epoch differs.')
    native = {'python':Path(sys.executable).resolve(), 'supervisor_python':Path(supervisor.exe()).resolve(),
              'ffmpeg':Path(audio.executable('ffmpeg')).resolve(),
              'ffprobe':Path(audio.executable('ffprobe')).resolve()}
    if any(str(path) not in admitted for path in native.values()):
        raise ValueError('Actual interpreter/decoder origins were not pre-admitted.')
    ALIASES[str(Path(os.path.abspath(sys.executable)))] = alias_record(Path(sys.executable))
    owned = ROOT/'.runtime/natural-voice-constructed-reference'/('measurement-'+uuid.uuid4().hex)
    owned.mkdir(parents=True, exist_ok=False)
    worker = owned/'worker'; worker.mkdir()
    archive = owned/'source-archive'; archive.mkdir()
    source_inventory = []
    for name in inventory['source_members']:
        source = ROOT/name
        expected = admitted[str(source)]
        if expected['bytes'] > 1024**2:
            raise ValueError('Admitted source exceeds the fixed archive read bound.')
        with source.open('rb') as stream:
            raw = stream.read(expected['bytes']+1)
        if len(raw) != expected['bytes'] or hashlib.sha256(raw).hexdigest() != expected['sha256']:
            raise ValueError('Original source changed during archive capture.')
        frozen = archive/source.name
        with frozen.open('xb') as stream:
            stream.write(raw)
        file_ref(frozen, {'path':str(frozen), 'bytes':len(raw), 'sha256':expected['sha256']})
        source_inventory.append({'path':str(source), 'sha256':expected['sha256'], 'archive_path':str(frozen)})
    controller = ROOT/'src/djai/mix_controller.py'
    implementation = {'source_inventory':source_inventory, 'controller_path':str(controller),
        'controller_sha256':admitted[str(controller)]['sha256'], 'controller_archive':str(archive/controller.name)}
    for role, path in native.items():
        implementation[role+'_path'] = str(path)
        implementation[role+'_sha256'] = admitted[str(path)]['sha256']
    launch = {'launch_schema_version':'1.0', 'paths':[r['path'] for r in sources], 'output_root':str(worker),
        'execution':{'policy_version':'supervised-automatic-mix-v1', 'started_monotonic':STARTED,
            'deadline_monotonic':DEADLINE, 'memory_mib':3072, 'available_floor_mib':256,
            'worker_root':str(worker), 'supervisor_pid':supervisor.pid, 'supervisor_birth':birth,
            'implementation':implementation,
            'source_identities':[{'path':r['path'], 'size':r['bytes'], 'sha256':r['sha256']} for r in sources]}}
    launch_ref = write_json(owned/'launch.json', launch)
    context, actual = ExecutionContext.from_launch(launch_ref['path'], launch_ref['sha256'])
    if actual != launch or context.started != STARTED or context.deadline != DEADLINE:
        raise ValueError('The original start/deadline was not inherited.')
    return context, owned, worker, supervisor, birth, stream_identities, launch_ref


def inspect_result(result, source, timeline, worker, allowance, manifest, context):
    import numpy as np
    import soundfile as sf
    result_path = Path(result['result_path'])
    destination = result_path.parent
    if destination.parent != worker or result_path.name != 'separation.json':
        raise ValueError('Separation publication escaped its exact owned job.')
    raw_ref = file_ref(result_path)
    if read_json(raw_ref, 32*1024**2) != result:
        raise ValueError('Returned result differs from its genuine final publication.')
    status_ref = file_ref(destination/'job-status.json')
    status = read_json(status_ref)
    request_ref = file_ref(destination/'job.json')
    request = read_json(request_ref)
    expected_request = {'source':source['path'], 'source_sha256':source['sha256'],
        'destination':str(destination), 'segment_seconds':2.0, 'overlap':0.25}
    if (request != expected_request or status.get('status') != 'complete'
            or status.get('result_sha256') != raw_ref['sha256']
            or status.get('request_sha256') != request_ref['sha256']
            or status.get('source_sha256') != source['sha256']
            or status.get('cleanup_complete') is not True
            or status.get('cleanup_state') != 'verified_observed_identities'
            or status.get('limits') != {'timeout_seconds':allowance, 'memory_mib':3072,
                                     'available_memory_floor_mib':256, 'cleanup_seconds':5.0}):
        raise ValueError('Original job request/status/budget/observed cleanup did not complete.')
    expected_code = {str(p):RETAINED[str(p)][0]['sha256'] for p in sorted((ROOT/'src/djai').glob('*.py'))}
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
            or result.get('model') != manifest or result.get('status') != 'complete'):
        raise ValueError('Original source/model/code/supervised worker association differs.')
    if result.get('configuration') != {'segment_seconds':2.0, 'overlap':0.25,
            'device':'cpu', 'threads':2, 'weighting':'Hann with 0.001 floor, normalized overlap/add'}:
        raise ValueError('The unchanged production worker configuration differs.')
    canonical = destination/'canonical.wav'
    if result.get('canonical_path') != str(canonical):
        raise ValueError('Canonical decoder path differs from the owned original.')
    canonical_ref = file_ref(canonical)
    if result.get('canonical_sha256') != canonical_ref['sha256']:
        raise ValueError('Canonical decoder bytes differ.')
    native = timeline['source_timeline']
    frames = native['frames']
    if native['sample_rate_hz'] != 44100 or native['channels'] != 2:
        raise ValueError('This exact owned-carrier gate requires native 44.1 kHz stereo; no remapping.')
    if result.get('canonical_frames') != frames or result.get('duration_seconds') != frames/44100:
        raise ValueError('Worker canonical duration must match exact original native frames.')
    if [row.get('name') for row in result['stems']] != list(STEMS):
        raise ValueError('The four model output rows/order differ.')
    refs = []
    for name, row in zip(STEMS, result['stems']):
        path = destination/(name+'.wav')
        if (row.get('path') != str(path) or row.get('frames') != frames
                or row.get('sample_rate_hz') != 44100 or row.get('channels') != 2
                or row.get('time_origin_seconds') != 0 or row.get('normalization_applied') is not False):
            raise ValueError('Original full stem source-clock alignment differs.')
        ref = file_ref(path)
        if row.get('sha256') != ref['sha256']:
            raise ValueError('Original stem bytes differ.')
        refs.append(ref)
    error = power = 0.0
    peak = np.zeros(4, dtype=np.float64)
    consumed = 0
    # Actual sample reads are performed only by root's admitted numerical run.
    with ExitStack() as stack:
        original = stack.enter_context(sf.SoundFile(source['path']))
        mixture = stack.enter_context(sf.SoundFile(canonical))
        stems = [stack.enter_context(sf.SoundFile(r['path'])) for r in refs]
        for reader in [original, mixture, *stems]:
            if (reader.frames != frames or reader.samplerate != 44100 or reader.channels != 2
                    or reader.subtype != 'FLOAT'):
                raise ValueError('Actual file header differs from its original full-frame geometry.')
        while consumed < frames:
            context.guard()
            count = min(65536, frames-consumed)
            src = original.read(count, dtype='float32', always_2d=True)
            mix = mixture.read(count, dtype='float32', always_2d=True)
            chunks = [reader.read(count, dtype='float32', always_2d=True) for reader in stems]
            if (any(a.shape != (count, 2) or not np.isfinite(a).all() for a in [src, mix, *chunks])
                    or not np.array_equal(src, mix)):
                raise ValueError('Native owned source/canonical samples changed or output is invalid.')
            summed = np.stack(chunks).sum(axis=0)
            error += float(np.sum((summed-mix).astype(np.float64)**2))
            power += float(np.sum(mix.astype(np.float64)**2))
            peak = np.maximum(peak, [float(np.max(np.abs(a))) for a in chunks])
            consumed += count
        if any(reader.read(1, dtype='float32', always_2d=True).size for reader in [original, mixture, *stems]):
            raise ValueError('Unexpected data beyond the admitted native window.')
    if not power > 0 or not math.isfinite(error) or not math.isfinite(power):
        raise ValueError('Genuine nonzero finite source/reconstruction measurement is required.')
    measured = math.sqrt(error/power)
    reported = result.get('reconstruction_relative_rms')
    if (isinstance(reported, bool) or not isinstance(reported, (int, float))
            or not math.isfinite(reported) or reported < 0
            or not math.isclose(measured, reported, rel_tol=1e-9, abs_tol=1e-12)
            or any(float(peak[i]) != result['stems'][i]['sample_peak'] for i in range(4))):
        raise ValueError('Independent reconstruction/peak measurement differs from the worker.')
    # Retain every owned regular product/log after genuine observed-process cleanup.
    paths = sorted(destination.rglob('*'))
    for path in paths:
        if path.is_dir():
            raise ValueError('This fixed worker does not publish nested output trees.')
        file_ref(path)
    return {'source_reference':source, 'source_native_timeline':native,
        'source_window':{'start_native_frame':0, 'end_native_frame':frames,
            'sample_rate_hz':44100, 'channels':2, 'selection':'entire_original_owned_file'},
        'canonical_reference':canonical_ref,
        'canonical_mapping':{'sample_rate_hz':44100, 'channels':2, 'frames':frames,
            'source_origin_native_frame':0, 'resampling':'none_native_rate_equals_canonical',
            'channel_mapping':'identity_stereo', 'original_samples_equal':True},
        'stem_references':refs, 'result_reference':raw_ref, 'job_request_reference':request_ref,
        'job_status_reference':status_ref, 'configuration':result['configuration'],
        'normalization_lineage':{'source_gain':1.0, 'canonical_gain':1.0,
            'independent_stem_gain':False, 'worker_overlap_add':result['configuration']['weighting']},
        'reconstruction':{'independent_relative_rms':measured, 'worker_relative_rms':reported,
            'comparison_tolerance':{'relative':1e-9, 'absolute':1e-12},
            'tolerance_scope':'numerical_accumulation_agreement_only_not_separation_quality',
            'error_sum_squares':error, 'source_sum_squares':power, 'samples_per_channel':consumed},
        'stem_sample_peaks':[float(v) for v in peak],
        'worker_timeout_from_original_remaining_seconds':allowance,
        'worker_resources':result['resources'], 'cleanup':{
            'complete':True, 'scope':'only_genuine_observed_pid_birth_identities',
            'identities':status['observed_process_identities']},
        'owned_output_members':[p.name for p in paths],
        'qualification':{'vocal_removal':False, 'stem_semantics':False, 'generated_intro':False}}



def validate_window(window):
    expected = {'start_frame':0, 'end_frame':352800, 'sample_rate_hz':44100,
        'original_channels':1, 'derived_channels':2, 'channel_mapping':'identical_mono_duplication'}
    if window != expected:
        raise ValueError('Original fixed native-frame reference window differs; no shift is allowed.')


def prepare_references(sources, owned, context):
    import numpy as np
    import soundfile as sf
    protocol = read_json(file_ref(PROTOCOL))
    validate_window(protocol['window'])
    shifted = dict(protocol['window']); shifted['start_frame'] = 1; shifted['end_frame'] += 1
    try:
        validate_window(shifted)
    except ValueError:
        pass
    else:
        raise ValueError('Shifted native-clock control was incorrectly admitted.')
    originals = []
    geometry = []
    for index, source in enumerate(sources):
        context.guard(); file_ref(source['path'], source)
        with sf.SoundFile(source['path']) as handle:
            if (handle.samplerate != 44100 or handle.channels != 1
                    or handle.frames < 352800 or handle.frames > 44100*1200):
                raise ValueError('Only finite native44.1k mono originals with full fixed8s are admitted.')
            if index == 0 and handle.frames != 521379:
                raise ValueError('The original VocalSet native frame count differs.')
            native = {'frames':handle.frames, 'sample_rate_hz':handle.samplerate,
                      'channels':handle.channels, 'format':handle.format, 'subtype':handle.subtype}
            data = handle.read(352800, dtype='float32', always_2d=True)
            if (data.shape != (352800,1) or not np.isfinite(data).all()
                    or np.max(np.abs(data)) > 1):
                raise ValueError('The fixed original reference samples are invalid.')
        file_ref(source['path'], source)
        originals.append(np.repeat(data, 2, axis=1).astype(np.float64))
        geometry.append({'reference':source, 'native_header':native,
            'window':protocol['window'], 'role':protocol['source_rows'][index]['role']})
    v_raw, a_raw = originals
    energies = [float(np.sum(x*x,dtype=np.float64)) for x in (a_raw,v_raw)]
    if any(not math.isfinite(x) or x <= 0 for x in energies):
        raise ValueError('Fixed reference has no positive whole-window activity; no replacement selection.')
    peak = float(np.max(np.abs(a_raw+v_raw)))
    if not math.isfinite(peak) or peak <= 0:
        raise ValueError('The reference-defined mixture has no finite positive amplitude.')
    gain = min(1.0,0.9/peak)
    a = np.asarray(gain*a_raw,dtype=np.float32)
    v = np.asarray(gain*v_raw,dtype=np.float32)
    x = np.asarray(a+v,dtype=np.float32)
    refs = {}
    buffers = {}
    for name, data in (('accompaniment',a),('vocals',v),('mixture',x)):
        context.guard()
        path = owned/(name+'.wav')
        with path.open('xb') as stream:
            sf.write(stream,data,44100,format='WAV',subtype='FLOAT')
        refs[name] = file_ref(path)
        buffers[name] = hashlib.sha256(data.tobytes(order='C')).hexdigest()
    lineage = {'source_geometry':geometry, 'common_gain':gain,
        'unscaled_sum_sample_peak':peak, 'original_reference_energies':energies,
        'reference_files':refs, 'float32_sample_buffer_sha256':buffers,
        'mixture_recipe':'A=float32(g*A_raw), V=float32(g*V_raw), X=float32(A+V)',
        'separate_performances':True, 'source_clock_shift_or_resampling':False,
        'source_stereo_mapping':'identical_mono_duplication',
        'suitability':protocol['suitability'], 'qualification':protocol['qualification'],
        'shifted_window_control':'rejected_before_audio_selection'}
    lineage_ref = write_json(owned/'reference-lineage.json',lineage)
    return a,v,x,refs,buffers,lineage_ref


def read_metric_output(stem_refs, context):
    import numpy as np
    import soundfile as sf
    output = np.zeros((352800,2),dtype=np.float64)
    for ref in stem_refs[:3]:
        context.guard(); file_ref(ref['path'],ref)
        with sf.SoundFile(ref['path']) as reader:
            if (reader.frames,reader.samplerate,reader.channels,reader.subtype) != (352800,44100,2,'FLOAT'):
                raise ValueError('The actual instrumental output geometry differs from fixed references.')
            value = reader.read(352801,dtype='float64',always_2d=True)
        if value.shape != output.shape or not np.isfinite(value).all():
            raise ValueError('Nonfinite or incomplete actual instrumental samples.')
        output += value
        file_ref(ref['path'],ref)
    return output


def main():
    config, inventory, admitted, distributions, sources, manifest_ref, manifest = preflight()
    context, owned, worker, supervisor, birth, streams, launch_ref = create_context(
        config, inventory, admitted, sources)
    from djai.audio import native_decoded_timeline
    from djai.jobs import run_worker
    from djai.stem_model import installed_stem_model
    import soundfile
    if str(Path(soundfile.__file__).resolve()) != inventory['import_roots']['soundfile']:
        raise ValueError('Actual sample-reader module differs from admitted origin.')
    metric_ref = file_ref(METRICS)
    with METRICS.open('rb') as stream: metric_bytes = stream.read(metric_ref['bytes']+1)
    if (len(metric_bytes) != metric_ref['bytes']
            or hashlib.sha256(metric_bytes).hexdigest() != metric_ref['sha256']):
        raise ValueError('Metric source changed before exact-buffer module load.')
    namespace = {'__name__':'_root_admitted_reference_metrics','__file__':str(METRICS)}
    exec(compile(metric_bytes,str(METRICS),'exec'),namespace)
    controls = namespace['self_check']()
    context.guard(); distribution_proof(distributions,admitted)
    pure_proof(inventory['source_members'])
    a,v,x,references,buffers,lineage_ref = prepare_references(sources,owned,context)
    # Freeze all originals/derived references before the trained separator sees X.
    context.guard(); context.verify_dependencies(); pure_proof(inventory['source_members'])
    source = references['mixture']
    timeline = native_decoded_timeline(Path(source['path']),expected_sha256=source['sha256'])
    installed = installed_stem_model()
    if installed is None or installed[0] != CHECKPOINT or installed[1] != manifest:
        raise ValueError('The genuine installed checkpoint/manifest changed.')
    context.guard(); pure_proof(inventory['source_members'])
    allowance = DEADLINE-tick()
    if allowance < 10:
        raise ValueError('No original minimum10-second worker allowance after reference preparation.')
    result = run_worker(Path(source['path']),worker,module='djai.stems_worker',
        result_name='separation.json',parameters={'segment_seconds':2.0,'overlap':0.25},
        timeout_seconds=allowance,memory_mib=3072)
    context.guard()
    observed = inspect_result(result,source,timeline,worker,allowance,manifest,context)
    # Real four-stem publications are retained before independent measurement.
    y = read_metric_output(observed['stem_references'],context)
    measurement = namespace['measure_full'](a,v,x,y,sample_rate_hz=44100)
    for name,data in (('accompaniment',a),('vocals',v),('mixture',x)):
        if hashlib.sha256(data.tobytes(order='C')).hexdigest() != buffers[name]:
            raise ValueError('Original metric reference buffer changed.')
    summary = {'schema':'constructed-natural-reference-measurement-v1',
        'status':'published_requires_terminal_footer_conditional_diagnostic_only',
        'runtime_admission_reference':config['runtime_admission_reference'],
        'source_admission_reference':config['source_admission_reference'],
        'protocol_reference':file_ref(PROTOCOL),'metric_reference':metric_ref,
        'launch_reference':launch_ref,'checkpoint_reference':admitted[str(CHECKPOINT)],
        'model_manifest_reference':manifest_ref,'reference_lineage':lineage_ref,
        'arithmetic_controls':controls,'separation':observed,'measurement':measurement,
        'started_monotonic':STARTED,'deadline_monotonic':DEADLINE,
        'limits':{'whole_seconds':600,'whole_memory_mib':3072,'available_floor_mib':256},
        'qualification':{'vocal_absence':False,'generated_intro':False,'natural_full_song':False,
            'musical_compatibility':False,'held_out_generalization':False,'production_activation':False},
        'scope':'One known constructed sum from two separate dataset recordings; original artist mixture is not claimed.'}
    summary_ref = write_json(owned/'summary.json',summary)
    print(json.dumps({'phase':'summary_published_before_terminal_proof','summary_reference':summary_ref}),flush=True)
    context.guard(); context.verify_dependencies(); distribution_proof(distributions,admitted)
    if not supervisor.is_running() or supervisor.create_time() != birth:
        raise ValueError('Original enclosing supervisor identity changed.')
    parent = Path(observed['result_reference']['path']).parent
    if sorted(p.name for p in parent.rglob('*')) != observed['owned_output_members']:
        raise ValueError('Original owned separator output membership changed.')
    pure_proof(inventory['source_members'])
    if streams != [(os.fstat(fd).st_dev,os.fstat(fd).st_ino,os.fstat(fd).st_mode) for fd in (1,2)]:
        raise ValueError('Original output stream identities changed.')
    tick()
    os.write(1,encode({'terminal_constructed_reference_complete':True,'summary_reference':summary_ref})+b'\n')


if __name__ == '__main__':
    main()
