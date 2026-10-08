"""Fixed-pair technical diagnostic using existing supervised components.

No main/CLI or authentic reference admission is supplied by this initial packet.
The exact publisher/source protocol is frozen separately; synthetic fixture
protocols are explicit metadata, not an authentic recording qualification.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import stat
import time
import uuid

from djai.automatic_analysis import analyze_automatic
from djai.mix_request import prepare_mix_request
from djai.performance_contract import verify_performance_execution
from djai.scheduled_render import _validate_plan, atomic_json, render_scheduled_plan
from djai.set_planner import plan_mix
from djai.technique_selection import select_techniques

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RATE = 44100
JSON_LIMIT = 16 * 1024**2


def _json(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()
    if len(raw) > JSON_LIMIT: raise ValueError('Diagnostic JSON exceeds its existing bounded budget.')
    return raw


def _stamp(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Diagnostic authority needs an original absolute physical path.')
    for part in [*path.parents, path]:
        item = part.lstat()
        if stat.S_ISLNK(item.st_mode) or getattr(item, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Diagnostic authority contains a link.')
    item = path.stat()
    if not stat.S_ISREG(item.st_mode) or item.st_nlink != 1 or item.st_size > 2 * 1024**3:
        raise ValueError('Diagnostic authority needs one bounded regular file.')
    return (item.st_dev, item.st_ino, item.st_size, item.st_mtime_ns, item.st_ctime_ns)


def _identity(path):
    path = Path(path); before = _stamp(path); digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024**2), b''): digest.update(block)
    if _stamp(path) != before: raise ValueError('Diagnostic authority changed during byte verification.')
    return {'path': str(path), 'bytes': before[2], 'sha256': digest.hexdigest()}, before


def _read_json(path, expected=None):
    path = Path(path); before = _stamp(path)
    if before[2] > JSON_LIMIT: raise ValueError('JSON authority exceeds its 16 MiB budget.')
    with path.open('rb') as stream: raw = stream.read(JSON_LIMIT + 1)
    row = {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    if len(raw) > JSON_LIMIT or len(raw) != before[2] or (expected is not None and row != expected):
        raise ValueError('Original JSON authority changed.')
    value = json.loads(raw.decode('utf-8'), parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    _json(value)
    after, stamp = _identity(path)
    if after != row or stamp != before: raise ValueError('Original parsed JSON buffer changed.')
    return value, row, stamp


def _scan_render(plan, rendered):
    """Independent bounded carrier/frame/finite check after genuine rendering."""
    import numpy as np
    import soundfile as sf
    if (rendered.get('status') != 'complete' or rendered.get('frames') != 60 * RATE
            or rendered.get('plan_sha256') != hashlib.sha256(_json(plan)).hexdigest()
            or rendered.get('sample_rate_hz') != RATE):
        raise ValueError('Rendered diagnostic did not execute the exact sixty-second plan.')
    path = Path(rendered['path']); row, stamp = _identity(path)
    if row['sha256'] != rendered['output_sha256']: raise ValueError('Rendered output identity changed.')
    with sf.SoundFile(path) as stream:
        if (stream.format != 'WAV' or stream.subtype != 'FLOAT' or stream.channels != 2
                or stream.samplerate != RATE or stream.frames != 60 * RATE):
            raise ValueError('Rendered output violates the exact stereo FLOAT carrier.')
        count = 0
        for block in stream.blocks(blocksize=32768, dtype='float32', always_2d=True):
            if not np.isfinite(block).all(): raise ValueError('Rendered output contains nonfinite samples.')
            count += len(block)
        if count != 60 * RATE: raise ValueError('Rendered output was truncated.')
    if _identity(path) != (row, stamp): raise ValueError('Rendered output changed during independent scanning.')
    return row, stamp


def _scorer():
    spec = importlib.util.spec_from_file_location('_jam_transition_scorer_' + uuid.uuid4().hex, HERE / 'scorer_candidate.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def _publisher_reference():
    spec = importlib.util.spec_from_file_location('_jam_publisher_reference_' + uuid.uuid4().hex, HERE / 'publisher_reference.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def run_pair(protocol, output_root, *, execution_context, adapters=None, reference_reader=None):
    """Analyze twice, plan/select once, render twice, freeze, then open references.

One original 600-second/3072-MiB context covers all work. Unsupported planning or
deadline expiry retains the fixed pair and reports zero evaluated transitions.
Retain real analysis closures and original source/plan/output/prediction/
reference/code identities through final callbacks.
"""
    from djai.automatic_analysis import BudgetExceeded
    from djai.jobs import WorkerResourceError
    from djai.mix_execution import ExecutionContext
    if not isinstance(execution_context, ExecutionContext):
        raise ValueError('The original shared ExecutionContext is required.')
    context = execution_context
    trusted_monotonic = time.monotonic
    original_context = (context.started, context.deadline, context.memory_mib, context.available_floor_mib, context.clock)
    if (context.deadline > context.started+600 or context.memory_mib != 3072
            or context.available_floor_mib != 256):
        raise ValueError('The original sixty-second comparison uses unchanged whole-job limits.')
    protocol_buffer = _json(protocol)
    original = json.loads(protocol_buffer)
    publisher_reference = (isinstance(original.get('reference'), dict)
        and original['reference'].get('schema_version') == 'jam-alt-publisher-reference-v1')
    sources = original.get('source_rows')
    if (original.get('schema_version') != 'jam-alt-transition-protocol-v1'
            or type(original.get('duration_seconds')) not in (int, float) or original['duration_seconds'] != 60
            or original.get('maximum_renders') != 2 or original.get('allow_pair_substitution') is not False
            or original.get('limits') != {'seconds': 600, 'memory_mib': 3072, 'available_floor_mib': 256}
            or not isinstance(sources, list) or len(sources) != 2
            or len({row.get('path') for row in sources}) != 2):
        raise ValueError('Use exactly the frozen two-source sixty-second diagnostic protocol.')
    folder = Path(output_root).absolute()
    folder.mkdir(parents=True, exist_ok=False)
    result = {'status': 'running', 'source_rows': deepcopy(sources), 'evaluated_transitions': 0,
        'scores': {}, 'prediction_references': {}, 'summary_path': str(folder / 'summary.json'),
        'evidence_of_artistic_improvement': False,
        'scope': 'one paired technical line-envelope diagnostic; no musical-quality acceptance'}
    authorities = {}
    budget_state = None
    code_members = tuple(sorted(str(path.resolve()) for path in (ROOT / 'src/djai').glob('*.py')))
    plans, renders = {}, {}
    source_geometry = []
    publisher_code = None

    def retain(path, expected=None):
        row, stamp = _identity(Path(path))
        if expected is not None and row != expected:
            raise ValueError('Original diagnostic byte authority changed: ' + str(path))
        key = row['path']; value = (_json(row), stamp)
        if key in authorities and authorities[key] != value:
            raise ValueError('Retained diagnostic authority was rebased: ' + key)
        authorities[key] = value
        return row

    def save(path, value):
        # Bind intended raw bytes before the caller-visible writer. The current
        # production atomic_json writes indent=2 text without a trailing newline.
        frozen = json.loads(_json(value))
        raw = json.dumps(frozen, ensure_ascii=False, allow_nan=False, indent=2).replace('\n', os.linesep).encode('utf-8')
        expected = {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        atomic_json(path, deepcopy(frozen))
        saved, observed, _ = _read_json(path, expected)
        if _json(saved) != _json(frozen): raise ValueError('Saved diagnostic JSON differs from the intended record.')
        retain(path, observed)
        return observed

    def pure_authorities():
        if (context.started, context.deadline, context.memory_mib, context.available_floor_mib, context.clock) != original_context:
            raise ValueError('Original whole diagnostic deadline/resources were rebased.')
        if budget_state is not None:
            original_budget, deadline, memory, render_reserve, baseline_reserve, clock, guard = budget_state
            if (context._budget is not original_budget or original_budget.deadline != deadline
                    or original_budget.memory_mib != memory or original_budget.reserve_render != render_reserve
                    or original_budget.reserve_baseline != baseline_reserve
                    or original_budget.clock is not clock or original_budget.supervisor_guard is not guard):
                raise ValueError('Original shared analysis budget was rebased.')
        if _json(protocol) != protocol_buffer:
            raise ValueError('Original diagnostic protocol was rebased.')
        if tuple(sorted(str(path.resolve()) for path in (ROOT / 'src/djai').glob('*.py'))) != code_members:
            raise ValueError('Original production code membership changed.')
        for path, (buffer, stamp) in authorities.items():
            observed, current = _identity(Path(path))
            if _json(observed) != buffer or current != stamp:
                raise ValueError('Retained diagnostic authority changed: ' + path)

    def observer_checks():
        context.guard()
        for label in plans:
            verify_performance_execution(plans[label], renders[label])
            _scan_render(plans[label], renders[label])
        context.guard()
        context.verify_dependencies()

    def final_authorities():
        # The supplied clock is an observer too. Run it before the last byte
        # proof; retain only its observed value afterward. Account for the
        # clock call and proof cost with the original trusted monotonic clock.
        proof_started = trusted_monotonic()
        observed = original_context[4]()
        pure_authorities()
        elapsed = trusted_monotonic()-proof_started
        if context._fatal is not None:
            raise context._fatal
        if (isinstance(observed, bool) or not isinstance(observed, (int, float))
                or not math.isfinite(observed) or not math.isfinite(elapsed) or elapsed < 0):
            raise ValueError('Original diagnostic clock is invalid.')
        if observed+elapsed >= original_context[1]:
            raise WorkerResourceError('The original whole diagnostic deadline expired.')

    def publish_terminal():
        summary = Path(result['summary_path'])
        save(summary, result)
        observer_checks()
        final_authorities()
        return result

    try:
        # Capture code before model/registry/resource/reference/writer callbacks.
        for path in [Path(__file__).resolve(), HERE / 'scorer_candidate.py', HERE / 'SOURCE-PINS.json',
                     HERE / 'FIXED-PROTOCOL.json', *(Path(name) for name in code_members)]:
            retain(path)
        if publisher_reference:
            publisher_code = _json(retain(HERE / 'publisher_reference.py'))
        pins, _, _ = _read_json(HERE / 'SOURCE-PINS.json')
        for name, pin in pins['files'].items():
            retain(ROOT / name, {'path': str(ROOT / name), **pin})
        for row in sources:
            if set(row) != {'path', 'bytes', 'sha256'}:
                raise ValueError('Source identities must retain exact original path/bytes/hash.')
            retain(Path(row['path']), row)
        context.guard()
        save(folder / 'protocol.json', original)
        request = prepare_mix_request([row['path'] for row in sources], duration_seconds=60.)
        if [row['source_sha256'] for row in request['tracks']] != [row['sha256'] for row in sources]:
            raise ValueError('Prepared request changed the fixed source pair.')
        save(folder / 'request.json', request)
        budget = context.analysis_budget()
        budget_state = (budget, budget.deadline, budget.memory_mib, budget.reserve_render,
                        budget.reserve_baseline, budget.clock, budget.supervisor_guard)
        reports = []
        result['analysis_paths'] = []
        for index, source in enumerate(sources):
            context.guard(); context.verify_dependencies(); pure_authorities()
            report = analyze_automatic(source['path'], output_root=folder / 'analysis',
                budget=budget, remaining_tracks=1-index, adapters=adapters)
            context.guard()
            context.retain_analysis(report, source_path=source['path'], owned_root=folder)
            reports.append(report)
            manifest_path = Path(report['processing']['automatic_manifest_path'])
            manifest, manifest_row, _ = _read_json(manifest_path)
            retain(manifest_path, manifest_row)
            map_path = Path(manifest['map_path'])
            saved, map_row, _ = _read_json(map_path)
            if _json(saved) != _json(report): raise ValueError('Original automatic map differs from its report.')
            retain(map_path, map_row); result['analysis_paths'].append(str(map_path))
            geometry = {'source_sha256': source['sha256'],
                        'duration_seconds': saved['source']['duration_seconds']}
            if publisher_reference and 'clock_metadata_reference' in original['reference']:
                geometry['sample_rate_hz'] = saved['source'].get('sample_rate_hz')
            source_geometry.append(_json(geometry))
            pure_authorities()
        context.guard(); context.verify_dependencies()
        baseline = plan_mix(request, reports)
        result['planning'] = deepcopy(baseline)
        save(folder / 'baseline-planning.json', baseline)
        if baseline['status'] != 'planned':
            result.update(status='unsupported', planning_status=baseline['status'], reason=baseline.get('reason'))
            return publish_terminal()
        baseline_buffer = _json(baseline)
        by_id = {track['track_id']: report for track, report in zip(request['tracks'], reports)}
        candidate = select_techniques(baseline, by_id)
        if (_json(baseline) != baseline_buffer or candidate.get('status') != 'planned'
                or candidate['plan']['tracks'] != baseline['plan']['tracks']
                or candidate['plan']['target_frames'] != 60 * RATE
                or candidate['plan']['request_sha256'] != baseline['plan']['request_sha256']
                or any(candidate['plan'].get(key, 0) != baseline['plan'].get(key, 0)
                       for key in ('master_fade_in_frames', 'master_fade_out_frames'))):
            raise ValueError('Technique selection altered the fixed baseline geometry or authority.')
        save(folder / 'candidate-planning.json', candidate)
        for label, planned in [('baseline', baseline), ('candidate', candidate)]:
            context.guard(); context.verify_dependencies(); pure_authorities()
            plan = deepcopy(planned['plan']); plan_buffer = _json(plan)
            if hashlib.sha256(plan_buffer).hexdigest() != planned['plan_sha256']:
                raise ValueError('Chosen plan identity changed before rendering.')
            target, tracks, edges, fades, effects = _validate_plan(plan)
            if target != 60 * RATE or {row['source_sha256'] for row in tracks} != {row['sha256'] for row in sources}:
                raise ValueError('Validated plan does not include the exact fixed pair and target.')
            rendered = render_scheduled_plan(plan, folder / 'renders' / label)
            if _json(plan) != plan_buffer: raise ValueError('Renderer changed its chosen original plan.')
            verify_performance_execution(plan, rendered)
            _scan_render(plan, rendered)
            path = Path(rendered['path'])
            if not path.is_relative_to(folder / 'renders' / label):
                raise ValueError('Rendered output escaped its owned diagnostic folder.')
            status_path = path.parent / 'status.json'
            saved, status_row, _ = _read_json(status_path)
            if _json(saved) != _json(rendered): raise ValueError('Rendered result differs from its saved original status.')
            retain(status_path, status_row); retain(path)
            plans[label], renders[label] = plan, deepcopy(rendered)
            prediction = {'schema_version': 'jam-alt-transition-prediction-v1', 'label': label,
                'plan': deepcopy(plan), 'plan_sha256': planned['plan_sha256'], 'rendered': deepcopy(rendered),
                'normalized': {'target_frames': target, 'tracks': tracks, 'transitions': edges,
                    'master_fades': fades, 'effect_automation': effects},
                'scope': 'genuine validated execution controls; no artistic acceptance'}
            result['prediction_references'][label] = save(folder / 'predictions' / (label + '.json'), prediction)
            context.guard(); context.verify_dependencies(); pure_authorities()
        # The first reference-content read occurs only after both predictions.
        observer_checks(); final_authorities()
        reference_id = original['reference']
        if publisher_reference:
            # Original JSONL is opened here for the first time, after both
            # genuine predictions. The code and expected descriptor were
            # retained before observer callbacks, without reading gold content.
            admission = _publisher_reference().admit_reference(deepcopy(reference_id),
                source_rows=deepcopy(sources), source_geometry=[json.loads(row) for row in source_geometry])
            admission = json.loads(_json(admission))
            reference, provenance = admission['reference'], admission['provenance']
            if (provenance['metadata_reference'] != reference_id['metadata_reference']
                    or _json(provenance['implementation_reference']) != publisher_code
                    or provenance['descriptor_sha256'] != hashlib.sha256(_json(reference_id)).hexdigest()
                    or provenance['reference_sha256'] != hashlib.sha256(_json(reference)).hexdigest()):
                raise ValueError('Publisher reference admission changed its original authorities.')
            retain(Path(reference_id['metadata_reference']['path']), reference_id['metadata_reference'])
            if 'clock_metadata_reference' in reference_id:
                clock_reference = reference_id['clock_metadata_reference']
                if provenance.get('clock_metadata_reference') != clock_reference:
                    raise ValueError('Publisher clock admission changed its original metadata authority.')
                retain(Path(clock_reference['path']), clock_reference)
            save(folder / 'reference-admission.json', admission)
            result['reference_provenance'] = deepcopy(provenance)
        else:
            reference, bound, _ = _read_json(Path(reference_id['path']), reference_id)
            retain(Path(reference_id['path']), bound)
        reference_buffer = _json(reference)
        if reference_reader is not None:
            observed = reference_reader(deepcopy(reference_id))
            if _json(observed) != reference_buffer:
                raise ValueError('Reference reader changed the original parsed reference buffer.')
        observer_checks(); final_authorities()
        scorer = _scorer()
        scores = {label: scorer.score_prediction(row['path'], expected_sha256=row['sha256'], reference=reference)
                  for label, row in result['prediction_references'].items()}
        result.update(status='complete_technical_diagnostic', evaluated_transitions=1,
            scores=scores, reference_scope=deepcopy(reference['scope']))
        return publish_terminal()
    except Exception as error:
        incomplete = isinstance(error, (BudgetExceeded, WorkerResourceError))
        result.update(status='incomplete' if incomplete else 'failed', evaluated_transitions=0, scores={},
            error={'type': type(error).__name__, 'message': str(error)[:2000]})
        # Preserve the primary failure; the failed journal is not an accepted
        # score/output authority and no resource callback can reset the deadline.
        try:
            atomic_json(Path(result['summary_path']), json.loads(_json(result)))
            saved, _, _ = _read_json(Path(result['summary_path']))
            if _json(saved) != _json(result): raise ValueError('Failed diagnostic journal changed.')
        except Exception as secondary:
            result['persistence_error'] = {'type': type(secondary).__name__, 'message': str(secondary)[:2000]}
        return result
