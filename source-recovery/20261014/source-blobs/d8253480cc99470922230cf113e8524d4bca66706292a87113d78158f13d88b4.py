"""Private installed-model observation producer; no qualified intro activation.

The caller supplies a root-reviewed runtime inventory, never a customer field.
Blocking model work requires the original enclosing supervisor. This adapter's
cooperative guards do not create a new process owner or resource allowance.
"""
from copy import deepcopy
import hashlib
import importlib
import importlib.machinery
import json
import math
from pathlib import Path
import time
import uuid

POLICY = 'installed-intro-rhythm-observations-v1'
ROOT = next(p for p in Path(__file__).resolve().parents
            if (p/'src/djai/__init__.py').is_file() and (p/'pyproject.toml').is_file())
REQUIRED_ROOTS = ('djai', 'beat_this', 'torch', 'torchaudio', 'soxr')


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def _digest(value):
    return hashlib.sha256(_json(value)).hexdigest()


def _stamp(path):
    info = path.stat()
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _ancestry(path):
    return tuple((str(parent), parent.stat().st_dev, parent.stat().st_ino,
                  parent.stat().st_mode) for parent in path.parents)


def _file(path, expected=None):
    path = Path(path)
    if not path.is_absolute() or path.is_symlink() or path.resolve() != path or not path.is_file():
        raise ValueError('Producer authority must be an original physical regular file.')
    before = (_stamp(path), _ancestry(path))
    value = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024*1024), b''):
            value.update(block)
    row = {'path': str(path), 'bytes': before[0][4], 'sha256': value.hexdigest()}
    if (_stamp(path), _ancestry(path)) != before or (expected is not None and row != expected):
        raise ValueError('Producer authority differs from its original file identity.')
    return row, before


def _read(reference):
    row, stamp = _file(reference['path'], reference)
    if row['bytes'] > 16*1024**2:
        raise ValueError('Producer metadata exceeds the existing 16 MiB budget.')
    with Path(row['path']).open('rb') as handle:
        raw = handle.read(16*1024**2+1)
    if len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
        raise ValueError('Producer metadata changed during its read.')
    value = json.loads(raw.decode('utf-8'), parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
    _json(value)
    return value, (row, stamp)


def _verify(retained):
    for row, stamp in retained:
        actual, current = _file(row['path'], row)
        if current != stamp or actual != row:
            raise ValueError('Retained producer authority changed.')


def _publish(path, value):
    raw = _json(value)
    if len(raw) > 16*1024**2:
        raise ValueError('Producer result exceeds the existing 16 MiB budget.')
    with path.open('xb') as handle:
        handle.write(raw)
    return _file(path)


def _hypotheses(cycles):
    """Conditional interpretations only; supplied model pulses have no unit."""
    result = []
    for count in (3, 4):
        supporting = [index for index, row in enumerate(cycles['cycles'])
                      if row['pulse_count'] == count]
        if supporting:
            result.append({'numerator': count, 'denominator': 4,
                'condition': 'if each selected model pulse represents a quarter note',
                'physical_beat_unit': 'unknown', 'qualification': 'unvalidated_model_hypothesis',
                'supporting_original_cycle_indices': supporting,
                'eligible_for_generated_intro': False})
    return result


def produce_intro_observations(request, report, *, execution_context,
                               owned_output_root, runtime_admission_reference):
    """Run the genuine explicit BeatThis route inside an inherited launch.

    runtime_admission_reference is a root-owned {path,bytes,sha256} JSON record:
    schema intro-rhythm-runtime-admission-v1, files (full original identities),
    import_roots (mandatory package name -> actual __init__ origin), and exact
    source_members (all current src/djai Python relative names). Root must admit
    transitive runtime/native/model coverage before real model execution. This
    function binds that inventory; it does not manufacture its qualification.
    """
    native_clock = time.monotonic
    from djai.mix_execution import ExecutionContext
    from djai.contracts import validate_report
    from djai.jobs import WorkerResourceError
    if type(execution_context) is not ExecutionContext or execution_context._launch is None:
        raise ValueError('Genuine inherited supervised ExecutionContext required.')
    context = execution_context
    budget = context.analysis_budget()
    context_original = (context.started, context.deadline, context.memory_mib,
                        context.available_floor_mib, context.clock, context._supervisor_guard,
                        budget.deadline, budget.reserve_render, budget.reserve_baseline,
                        budget.clock, budget.supervisor_guard, budget.memory_mib)
    input_bytes = _json({'request': request, 'report': report})
    runtime_reference_bytes = _json(runtime_admission_reference)
    budget.guard_analysis()
    context.verify_dependencies()
    closures_bytes = _json(context._closures)
    validate_report(report)
    if _digest({k:v for k,v in request.items() if k != 'request_sha256'}) != request.get('request_sha256'):
        raise ValueError('Prepared request digest changed.')
    matches = [row for row in request['tracks'] if row['source_sha256'] == report['source']['sha256']
               and row['source_path'] == report['source']['path']]
    if len(matches) != 1:
        raise ValueError('Rhythm producer requires exactly one original request/report source.')
    track = matches[0]
    source, source_stamp = _file(track['source_path'], {
        'path': track['source_path'], 'bytes': track['source_bytes'], 'sha256': track['source_sha256']})
    launch_path, launch_sha, launch = context._launch
    launch_bytes = _json(launch)
    launch_object = context._launch
    parent = Path(owned_output_root)
    launch_root = Path(launch['output_root'])
    if (not parent.is_absolute() or parent.is_symlink() or parent.resolve() != parent
            or not parent.is_dir() or not parent.is_relative_to(launch_root)):
        raise ValueError('Producer output is outside its original owned launch directory.')
    parent_original = (_ancestry(parent/'unused'), _stamp(parent)[:3])
    if (str(source['path']) not in launch['paths']
            or not any(row.get('path') == source['path'] and row.get('sha256') == source['sha256']
                       for row in launch['execution']['source_identities'])):
        raise ValueError('Source is outside the original supervised launch.')
    inventory, inventory_identity = _read(runtime_admission_reference)
    if inventory.get('schema') != 'intro-rhythm-runtime-admission-v1':
        raise ValueError('Root-reviewed runtime inventory schema required.')
    if inventory.get('source_members') != sorted(p.relative_to(ROOT).as_posix()
                                                for p in (ROOT/'src/djai').rglob('*.py')):
        raise ValueError('Runtime inventory differs from current production membership.')
    rows = inventory.get('files')
    if not isinstance(rows, list) or not rows or len({row['path'] for row in rows}) != len(rows):
        raise ValueError('Runtime inventory requires unique original file identities.')
    launch_identity = _file(launch_path)
    if launch_identity[0]['sha256'] != launch_sha:
        raise ValueError('Original launch bytes changed.')
    retained = [(source, source_stamp), inventory_identity, _file(Path(__file__).resolve()), launch_identity]
    for closure in context._closures:
        for row in closure['dependencies']:
            budget.guard_analysis()
            retained.append(_file(row['path'], {key: row[key] for key in ('path', 'bytes', 'sha256')}))
    implementation = launch['execution']['implementation']
    launch_pairs = [(row['path'], row['sha256']) for row in launch['execution']['source_identities']]
    launch_pairs += [(row[key], row['sha256']) for row in implementation['source_inventory']
                    for key in ('path', 'archive_path')]
    launch_pairs += [(implementation[key], implementation['controller_sha256'])
                     for key in ('controller_path', 'controller_archive')]
    launch_pairs += [(implementation[key+'_path'], implementation[key+'_sha256'])
                     for key in ('python', 'supervisor_python', 'ffmpeg', 'ffprobe')]
    for name, expected in dict(launch_pairs).items():
        budget.guard_analysis()
        identity = _file(name)
        if identity[0]['sha256'] != expected:
            raise ValueError('Original launch source/runtime/code identity changed.')
        retained.append(identity)
    for row in rows:
        budget.guard_analysis()
        retained.append(_file(row['path'], row))
    admitted = {row['path'] for row in rows}
    if str(Path(__file__).resolve()) not in admitted or any(str(ROOT/name) not in admitted for name in inventory['source_members']):
        raise ValueError('Runtime inventory omits producer or production code.')
    for name in REQUIRED_ROOTS:
        spec = importlib.machinery.PathFinder.find_spec(name)
        expected = inventory.get('import_roots', {}).get(name)
        if spec is None or spec.origin is None or str(Path(spec.origin).resolve()) != expected or expected not in admitted:
            raise ValueError('Selected runtime package origin differs from its reviewed inventory.')
    from djai import audio, engine, models
    for name in ('ffmpeg', 'ffprobe'):
        if str(Path(audio.executable(name)).resolve()) not in admitted:
            raise ValueError('Reviewed runtime inventory omits the actual decoder executable.')
    for name in ('manifest.json', 'small0.ckpt'):
        if str((models.MODEL_ROOT/name).resolve()) not in admitted:
            raise ValueError('Reviewed runtime inventory omits the actual local beat-model authority.')
    budget.guard_analysis()
    selected = models.installed_model()
    if selected is None:
        raise ValueError('No admitted installed beat model; no model execution occurred.')
    checkpoint, model = selected
    if str(checkpoint.resolve()) not in admitted:
        raise ValueError('Selected checkpoint is outside the reviewed original runtime.')
    _verify(retained)
    budget.guard_analysis()
    clock = audio.native_decoded_timeline(Path(source['path']), expected_sha256=source['sha256'])
    if (clock['source_duration_seconds'] != report['source']['duration_seconds']
            or clock['source_timeline']['sample_rate_hz'] != report['source']['sample_rate_hz']
            or clock['source_timeline']['channels'] != report['source']['channels']):
        raise ValueError('Original report and native decoded source clock disagree.')
    budget.guard_analysis()
    model_report = engine.analyze(Path(source['path']), rhythm_method='beat-this', use_cache=False,
        sound_tags=False, pitch=False, voice_activity=False, cache_root=Path(owned_output_root)/'unused-cache')
    budget.guard_analysis()
    validate_report(model_report)
    if (model_report['source']['sha256'] != source['sha256']
            or model_report['source']['path'] != source['path']
            or model_report['source']['duration_seconds'] != clock['source_duration_seconds']
            or model_report['analysis']['rhythm'].get('checkpoint_sha256') != model['sha256']):
        raise ValueError('Genuine model report source/checkpoint changed.')
    cycles = model_report['analysis']['pulse_cycles']
    result = {'schema': 'automatic-intro-observations-v1', 'policy': POLICY,
        'status': 'observed_estimates' if model_report['analysis']['rhythm']['status'] == 'estimated' else 'unavailable_rhythm',
        'source_reference': source, 'native_source_clock': clock,
        'request_sha256': request['request_sha256'], 'baseline_report_semantic_sha256': _digest(report),
        'rhythm_report_semantic_sha256': _digest(model_report), 'selected_model': deepcopy(model),
        'runtime_admission_reference': deepcopy(runtime_admission_reference),
        'rhythm_observations': deepcopy(model_report['analysis']['rhythm']),
        'pulse_cycles': deepcopy(cycles), 'meter_hypotheses': _hypotheses(cycles),
        'eligibility': 'unsupported_missing_qualification', 'qualified_bar_profile_reference': None,
        'phrase_status': 'unknown_no_qualified_phrase_mapping',
        'no_intro_status': 'unknown_no_qualified_opening_function_policy',
        'limitations': ['Model pulse-unit and phase remain unqualified.',
            'Conditional 3/4 or 4/4 interpretations are not qualified bars or eight-bar phrases.',
            'No empty lyric, low voice score or stem label establishes no-intro or voice absence.',
            'Actual runtime admission and model execution do not establish musical accuracy.']}
    if (_ancestry(parent/'unused'), _stamp(parent)[:3]) != parent_original:
        raise ValueError('Original owned publication directory changed.')
    folder = parent/('intro-observations-'+uuid.uuid4().hex)
    folder.mkdir(exist_ok=False)
    report_identity = _publish(folder/'rhythm-report.json', model_report)
    result['rhythm_report_reference'] = report_identity[0]
    result['retained_dependencies'] = [row for row, _ in retained]
    artifact_identity = _publish(folder/'observations.json', result)
    retained.extend((report_identity, artifact_identity))
    # Every supplied resource/clock callback precedes the final pure proof.
    budget.guard_analysis()
    context.verify_dependencies()
    proof_started = native_clock()
    observed = context.clock()
    if (isinstance(observed, bool) or not isinstance(observed, (int, float))
            or not math.isfinite(observed)):
        raise ValueError('Final caller clock must be finite numeric time.')
    _verify(retained)
    if _json({'request': request, 'report': report}) != input_bytes:
        raise ValueError('Original producer request/report changed.')
    if (_json(runtime_admission_reference) != runtime_reference_bytes
            or _json(context._closures) != closures_bytes
            or inventory['source_members'] != sorted(p.relative_to(ROOT).as_posix()
                                                     for p in (ROOT/'src/djai').rglob('*.py'))):
        raise ValueError('Original producer runtime/source/dependency closure changed.')
    if context_original != (context.started, context.deadline, context.memory_mib,
            context.available_floor_mib, context.clock, context._supervisor_guard,
            budget.deadline, budget.reserve_render, budget.reserve_baseline,
            budget.clock, budget.supervisor_guard, budget.memory_mib):
        raise ValueError('Original inherited execution allowance changed.')
    if (context._launch is not launch_object or _json(context._launch[2]) != launch_bytes
            or context._budget is not budget or context._fatal is not None
            or (_ancestry(parent/'unused'), _stamp(parent)[:3]) != parent_original):
        raise ValueError('Original launch/context/publication authority changed.')
    proof_elapsed = native_clock()-proof_started
    if not math.isfinite(proof_elapsed) or proof_elapsed < 0:
        raise ValueError('Original native clock must provide finite nonnegative elapsed time.')
    if observed+proof_elapsed >= context_original[1]-context_original[7]:
        raise WorkerResourceError('Original analysis allowance expired during final producer proof.')
    return {'artifact_reference': artifact_identity[0], 'observation': result}


def verify_intro_observations(artifact_reference, *, original_request, original_report,
                              original_runtime_admission_reference):
    """Pure later-stage full-byte proof; does not mint musical qualification."""
    artifact, original = _read(artifact_reference)
    if (artifact.get('schema') != 'automatic-intro-observations-v1'
            or artifact.get('policy') != POLICY
            or artifact.get('request_sha256') != original_request['request_sha256']
            or artifact.get('baseline_report_semantic_sha256') != _digest(original_report)
            or artifact.get('runtime_admission_reference') != original_runtime_admission_reference):
        raise ValueError('Retained intro observation association changed.')
    retained = [original, _read(original_runtime_admission_reference)[1]]
    for row in artifact['retained_dependencies']:
        retained.append(_file(row['path'], row))
    report, report_identity = _read(artifact['rhythm_report_reference'])
    retained.append(report_identity)
    if _digest(report) != artifact['rhythm_report_semantic_sha256']:
        raise ValueError('Retained model report changed.')
    _verify(retained)
    return deepcopy(artifact)
