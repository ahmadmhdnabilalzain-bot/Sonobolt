"""Root-only genuine installed BeatThis observation; no generated-intro eligibility."""
import time
STARTED = time.monotonic()  # Before remaining imports and every admission read.
NATIVE_CLOCK = time.monotonic
import hashlib
import importlib.machinery
import importlib.util
import json
import math
import os
from pathlib import Path
import stat
import sys
import uuid

ROOT = Path('/workspaces/djai-engine')
HERE = ROOT/'development/installed-beat-observation-candidate'
CONFIG = HERE/'CONFIG.json'
PRODUCER = ROOT/'development/intro-eligibility-integration-candidate/intro_rhythm_producer.py'
PRODUCER_PIN = (17176, '31fc391fd13b6aabf55f673d1a844ce629316f2c0290fe21b23db1fd08b6ef62')
DEADLINE = STARTED+600.
RETAINED = {}


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False).encode('utf-8')


def tick():
    if NATIVE_CLOCK() >= DEADLINE:
        raise ValueError('The original observation deadline expired; no reset.')


def stamp(path):
    path = Path(path)
    row = path.lstat()
    if (not path.is_absolute() or path.resolve() != path or path.is_symlink()
            or not stat.S_ISREG(row.st_mode) or row.st_nlink != 1):
        raise ValueError('An original physical single-link regular authority is required: '+str(path))
    parents = []
    for parent in path.parents:
        item = parent.lstat()
        if parent.resolve() != parent or parent.is_symlink() or not stat.S_ISDIR(item.st_mode):
            raise ValueError('An original physical directory ancestor is required.')
        parents.append((str(parent), item.st_dev, item.st_ino, item.st_mode))
    return ((row.st_dev,row.st_ino,row.st_mode,row.st_nlink,row.st_size,
             row.st_mtime_ns,row.st_ctime_ns), tuple(parents))


def file_ref(path, expected=None, *, retain=True):
    tick()
    path = Path(path); before = stamp(path); count = 0; digest = hashlib.sha256()
    with path.open('rb') as stream:
        while block := stream.read(1024*1024):
            tick(); count += len(block); digest.update(block)
    ref = {'path':str(path), 'bytes':count, 'sha256':digest.hexdigest()}
    if count != before[0][4] or stamp(path) != before or expected is not None and ref != expected:
        raise ValueError('Original authority bytes or physical identity changed: '+str(path))
    if retain:
        prior = RETAINED.setdefault(str(path), (ref, before))
        if prior != (ref, before):
            raise ValueError('Original authority cannot be rebased.')
    return ref


def read_json(ref, cap=16*1024**2):
    file_ref(ref['path'], ref)
    if type(ref['bytes']) is not int or not 0 < ref['bytes'] <= cap:
        raise ValueError('Metadata exceeds its fixed bound.')
    with Path(ref['path']).open('rb') as stream:
        raw = stream.read(ref['bytes']+1)
    if len(raw) != ref['bytes'] or hashlib.sha256(raw).hexdigest() != ref['sha256']:
        raise ValueError('Bounded metadata changed during its read.')
    value = json.loads(raw, parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
    encode(value); file_ref(ref['path'], ref)
    return value


def write_json(path, value):
    raw = encode(value)
    if len(raw) > 16*1024**2:
        raise ValueError('Observation metadata exceeds original16MiB bound.')
    with path.open('xb') as stream:
        stream.write(raw)
    return file_ref(path, {'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})


def pure_proof(source_members):
    if sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py')) != source_members:
        raise ValueError('Original full production membership changed.')
    for path, (ref, original) in tuple(RETAINED.items()):
        file_ref(path, ref)
        if stamp(path) != original:
            raise ValueError('Original authority physical association changed.')


def mapped_native_rows():
    """Observe actual mapped files after inference; new rows were NOT pre-admitted."""
    paths = set()
    with Path('/proc/self/maps').open('r', encoding='utf-8') as stream:
        for line in stream:
            parts = line.rstrip('\n').split(maxsplit=5)
            if len(parts) == 6 and parts[5].startswith('/'):
                if parts[5].endswith(' (deleted)'):
                    raise ValueError('A mapped native file is deleted; observation is unverifiable.')
                paths.add(parts[5])
    originally_admitted = set(RETAINED)
    rows = []
    for path in sorted(paths):
        ref = file_ref(path)
        rows.append({'reference':ref, 'present_before_inference_in_retained_admission':path in originally_admitted,
                     'qualification':'observed_mapped_bytes_not_exhaustive_loader_ABI_proof'})
    return rows


def main():
    # Root composes this fixed reviewed CONFIG and separately pins the driver/freeze.
    config_ref = file_ref(CONFIG)
    config = read_json(config_ref)
    if config.get('status') != 'root_reviewed_ready_for_genuine_observation':
        raise ValueError('Root-reviewed ready configuration required; no inference occurred.')
    runtime_ref = config['runtime_admission_reference']
    inventory = read_json(runtime_ref)
    if inventory.get('schema') != 'intro-rhythm-runtime-admission-v1':
        raise ValueError('Original producer runtime schema required.')
    rows = inventory['files']; members = inventory['source_members']
    if (len(rows) != 19645 or len(members) != 114
            or len({row['path'] for row in rows}) != len(rows)):
        raise ValueError('Exact original19645-runtime/114-source epoch required.')
    # All full original file bytes + original physical authorities before project/psutil imports.
    for row in rows:
        file_ref(row['path'], row)
    pure_proof(members)
    admitted = {row['path']:row for row in rows}
    producer_ref = file_ref(PRODUCER)
    if (producer_ref['bytes'], producer_ref['sha256']) != PRODUCER_PIN or admitted.get(str(PRODUCER)) != producer_ref:
        raise ValueError('Exact earned producer source must be pre-admitted.')
    file_ref(Path(__file__).resolve())
    for name in ('djai','psutil','beat_this','torch','torchaudio','soxr'):
        spec = importlib.machinery.PathFinder.find_spec(name)
        expected = inventory.get('import_roots', {}).get(name)
        # psutil must also have its genuine resolved executable origin in full inventory.
        if spec is None or spec.origin is None:
            raise ValueError('Installed module origin is unavailable: '+name)
        origin = str(Path(spec.origin).resolve())
        if origin not in admitted or (name != 'psutil' and origin != expected):
            raise ValueError('Runtime import origin was not admitted: '+name)
    sources = config['sources']
    fixed = ROOT/'.runtime/temp/pytest-of-vscode/pytest-235/variable-owned-tones0'
    if [row['path'] for row in sources] != [str(fixed/'owned-0.wav'),str(fixed/'owned-1.wav')]:
        raise ValueError('Only the two fixed existing owned carriers are allowed.')
    for row in sources:
        file_ref(row['path'], row)
    from djai import audio, engine
    from djai.mix_execution import ExecutionContext
    from djai.mix_request import prepare_mix_request
    from djai.contracts import validate_report
    import psutil
    supervisor = psutil.Process().parent()
    if supervisor is None:
        raise ValueError('The original enclosing guard is required.')
    supervisor_birth = supervisor.create_time()
    guard_path = ROOT/'scripts/run_guarded_check.py'
    argv = supervisor.cmdline()
    if not any(Path(arg).resolve() == guard_path for arg in argv if arg.endswith('run_guarded_check.py')):
        raise ValueError('The actual enclosing process is not the original guard.')
    stdout_path = Path(os.readlink('/proc/self/fd/1'))
    stderr_path = Path(os.readlink('/proc/self/fd/2'))
    if (stdout_path.name != 'stdout.txt' or stderr_path != stdout_path.parent/'stderr.txt'
            or stdout_path.parent.parent != ROOT/'.runtime/verification'
            or not stdout_path.parent.name.startswith('guarded-')):
        raise ValueError('Original guard-owned stdout/stderr required.')
    stdout_original = (os.fstat(1).st_dev,os.fstat(1).st_ino,os.fstat(1).st_mode)
    guard_state = read_json(file_ref(stdout_path.parent/'result.json'))
    # Guard state is mutable while running; retain its exact initial association only here.
    RETAINED.pop(str(stdout_path.parent/'result.json'))
    if (guard_state.get('status') != 'running' or guard_state.get('limits') !=
            {'process_tree_mib':3072,'available_floor_mib':256,'deadline_seconds':600,'minimum_launch_mib':1536}
            or guard_state.get('command') != [config['interpreter_command'],'-B',str(Path(__file__).resolve())]):
        raise ValueError('Original guard command and unchanged limits required.')
    if guard_state.get('source_hashes_at_launch') != {str(ROOT/n):admitted[str(ROOT/n)]['sha256'] for n in members}:
        raise ValueError('Original guard/source launch epoch differs.')
    native = {'python':Path(sys.executable).resolve(),'supervisor_python':Path(supervisor.exe()).resolve(),
              'ffmpeg':Path(audio.executable('ffmpeg')).resolve(),'ffprobe':Path(audio.executable('ffprobe')).resolve()}
    for path in native.values():
        if str(path) not in admitted:
            raise ValueError('Actual original interpreter/decoder was not pre-admitted.')
    owned = ROOT/'.runtime/installed-beat-observation'/('observation-'+uuid.uuid4().hex)
    owned.mkdir(parents=True,exist_ok=False)
    worker = owned/'worker'; worker.mkdir(); archive = owned/'source-archive'; archive.mkdir()
    source_inventory = []
    for name in members:
        source = ROOT/name
        if source.parent != ROOT/'src/djai':
            raise ValueError('Original from_launch flat source inventory differs.')
        expected = admitted[str(source)]
        if expected['bytes'] > 1024*1024:
            raise ValueError('Reviewed production source exceeds fixed1MiB bound.')
        with source.open('rb') as stream:
            raw = stream.read(expected['bytes']+1)
        if len(raw) != expected['bytes'] or hashlib.sha256(raw).hexdigest() != expected['sha256']:
            raise ValueError('Original source cannot change before archive.')
        frozen = archive/source.name
        with frozen.open('xb') as stream: stream.write(raw)
        file_ref(frozen, {'path':str(frozen), 'bytes':expected['bytes'], 'sha256':expected['sha256']})
        source_inventory.append({'path':str(source),'sha256':expected['sha256'],'archive_path':str(frozen)})
    controller = ROOT/'src/djai/mix_controller.py'
    implementation = {'source_inventory':source_inventory,'controller_path':str(controller),
        'controller_sha256':admitted[str(controller)]['sha256'],'controller_archive':str(archive/controller.name)}
    for role,path in native.items():
        implementation[role+'_path'] = str(path); implementation[role+'_sha256'] = admitted[str(path)]['sha256']
    launch = {'launch_schema_version':'1.0','paths':[r['path'] for r in sources],'output_root':str(worker),
        'execution':{'policy_version':'supervised-automatic-mix-v1','started_monotonic':STARTED,
        'deadline_monotonic':DEADLINE,'memory_mib':3072,'available_floor_mib':256,'worker_root':str(worker),
        'supervisor_pid':supervisor.pid,'supervisor_birth':supervisor_birth,'implementation':implementation,
        'source_identities':[{'path':r['path'],'size':r['bytes'],'sha256':r['sha256']} for r in sources]}}
    launch_ref = write_json(owned/'launch.json',launch)
    context, parsed = ExecutionContext.from_launch(launch_ref['path'],launch_ref['sha256'])
    if parsed != launch or context.started != STARTED or context.deadline != DEADLINE:
        raise ValueError('Original start/deadline was not inherited.')
    spec = importlib.util.spec_from_file_location('_installed_beat_observation_producer', PRODUCER)
    producer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(producer)
    file_ref(PRODUCER,producer_ref)
    request = prepare_mix_request([Path(r['path']) for r in sources],duration_seconds=6)
    request_ref = write_json(worker/'request.json',request)
    results = []
    for index,row in enumerate(sources):
        context.guard()
        phase = NATIVE_CLOCK()
        baseline = engine.analyze(Path(row['path']), rhythm_method='baseline',use_cache=False,
            sound_tags=False,pitch=False,voice_activity=False,cache_root=worker/('unused-cache-'+str(index)))
        validate_report(baseline)
        baseline_ref = write_json(worker/('baseline-'+str(index)+'.json'),baseline)
        baseline_seconds = NATIVE_CLOCK()-phase
        print(json.dumps({'phase':'genuine_beat_this_start','source_index':index,'baseline_seconds':baseline_seconds}),flush=True)
        phase = NATIVE_CLOCK()
        result = producer.produce_intro_observations(request,baseline,execution_context=context,
            owned_output_root=worker,runtime_admission_reference=runtime_ref)
        producer_seconds = NATIVE_CLOCK()-phase
        verified = producer.verify_intro_observations(result['artifact_reference'],original_request=request,
            original_report=baseline,original_runtime_admission_reference=runtime_ref)
        if (verified != result['observation'] or verified['eligibility'] != 'unsupported_missing_qualification'
                or verified['qualified_bar_profile_reference'] is not None
                or any(h['eligible_for_generated_intro'] for h in verified['meter_hypotheses'])):
            raise ValueError('Actual estimates must never be promoted to eligible bars.')
        file_ref(result['artifact_reference']['path'],result['artifact_reference'])
        file_ref(verified['rhythm_report_reference']['path'],verified['rhythm_report_reference'])
        results.append({'source_reference':row,'baseline_reference':baseline_ref,
            'artifact_reference':result['artifact_reference'],'full_model_report_reference':verified['rhythm_report_reference'],
            'status':verified['status'],'eligibility':verified['eligibility'],
            'rhythm_status':verified['rhythm_observations']['status'],
            'model_pulse_count':len(verified['rhythm_observations'].get('beats_seconds',[])),
            'meter_hypotheses':verified['meter_hypotheses'],'baseline_seconds':baseline_seconds,
            'producer_seconds_including_original_full_admission_proofs':producer_seconds})
    mapped = mapped_native_rows()
    summary = {'schema':'genuine-installed-beat-observation-v1','status':'published_requires_terminal_footer_not_eligible',
        'runtime_admission_reference':runtime_ref,'request_reference':request_ref,'sources':results,
        'post_inference_mapped_files':mapped,'new_native_files_not_pre_admitted':[r['reference'] for r in mapped
            if not r['present_before_inference_in_retained_admission']],
        'started_monotonic':STARTED,'deadline_monotonic':DEADLINE,'actual_supervisor':{'pid':supervisor.pid,'birth':supervisor_birth},
        'limits':{'whole_seconds':600,'whole_memory_mib':3072,'available_floor_mib':256},
        'limitations':['Owned synthetic carriers; no musical meter/phrase/intro-absence accuracy.',
            'Any new inference-time mapping is an observation, not pre-admission or total OS/C++ ABI proof.',
            'No generated intro, tempo deck, customer mix or artistic quality is exercised.',
            'Outer guard samples process tree; cooperative proof is not kernel containment.']}
    summary_ref = write_json(owned/'summary.json',summary)
    print(json.dumps({'phase':'summary_published_before_full_terminal_proof','summary_reference':summary_ref}),flush=True)
    context.guard(); context.verify_dependencies()
    pure_proof(members)
    if not supervisor.is_running() or supervisor.create_time() != supervisor_birth:
        raise ValueError('Original enclosing supervisor changed.')
    # No model/project/resource callback follows this final full original byte proof.
    pure_proof(members)
    if stdout_original != (os.fstat(1).st_dev,os.fstat(1).st_ino,os.fstat(1).st_mode):
        raise ValueError('Original guard stdout changed.')
    tick()
    os.write(1,encode({'terminal_observation_complete':True,'summary_reference':summary_ref})+b'\n')


if __name__ == '__main__':
    main()
