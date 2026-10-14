"""Experimental saved-logit bar-cycle audit; no network forward or annotation input.

The root owner must supply a freshly admitted runtime and the original typed
supervisor grant. This component neither installs madmom nor starts a deadline.
No reference body is interpreted before both sources and all six hypotheses freeze.
"""
import time
NATIVE_CLOCK = time.monotonic
from copy import deepcopy
import hashlib
import importlib.machinery
import json
import math
import os
from pathlib import Path
import stat
import uuid

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / 'src/djai/__init__.py').is_file())
HELPER_PIN = (22832, 'd1a27921206f7ae296a0153b9adbcb73b33c6d0f1e2660b97a7bda8537e921b4')
ACQUISITION_PIN = (5559, '45b93fe6c06a860310d77613eb30abd1fe938bcd59b422c6a92ad8a944ec3fd4')
CHECKPOINT_PIN = (81058141, '8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331')
PROTOCOL_PIN = (3160, 'dbe5bbc3b379760a7e6f0a09c0504dd2b6938fce018f0f3229450ac3d4709670')
INFERENCE_PIN = (12781, 'ccccff4665399b931ebf181b73d264a6ad64fc1fe8acb4d3b950df825c47ce2d')
POSTPROCESSOR_PIN = (8406, '431d6aeef41a8e9e9e63ee2577e895a5e214e0dbbcd2d505458cdfec02a611ee')
MADMOM_REVISION = '27f032e8947204902c675e5e341a3faf5dc86dae'
MAX_JSON = 16 * 1024**2
AUDIT_PIN = (17399, '0c68617107a2b1a2e28b7d9006313cbd6e7e864faa89ca3588d21413697555a4')
INPUTS_PIN = (3315, '1c824cf6691d9edf6d607232aaeb025eee46c4f49c6440fe8306bc64a1575593')


def _helper():
    """Load the exact closed measurement's stdlib helpers, never its main."""
    path = HERE / 'original-measure_b03.py.txt'
    if path.stat().st_size != HELPER_PIN[0]:
        raise ValueError('Historical helper size changed.')
    with path.open('rb') as stream:
        raw = stream.read(HELPER_PIN[0] + 1)
    if (len(raw), hashlib.sha256(raw).hexdigest()) != HELPER_PIN:
        raise ValueError('Exact historical scoring and authority helper required.')
    namespace = {'__name__': '_b03_comparison_helpers', '__file__': str(path)}
    exec(compile(raw, str(path), 'exec'), namespace)
    return namespace


def _directory_owners(path):
    result = []
    for parent in (path, *path.parents):
        value = parent.lstat()
        if parent.resolve() != parent or parent.is_symlink() or not stat.S_ISDIR(value.st_mode):
            raise ValueError('Original owned physical directory required.')
        result.append((str(parent), value.st_dev, value.st_ino, value.st_mode))
    return tuple(result)


def _retract_owned(path, ownership, parents):
    """Changed bytes remain owned; missing/replaced files are never removed."""
    if ownership is None:
        return
    try:
        current = path.lstat()
    except FileNotFoundError:
        return
    if ((current.st_dev, current.st_ino, current.st_mode) == ownership
            and current.st_nlink == 1 and stat.S_ISREG(current.st_mode)
            and not path.is_symlink() and path.resolve() == path
            and _directory_owners(path.parent) == parents):
        path.unlink()



def _audit_module():
    path = HERE / 'bar_audit.py'
    with path.open('rb') as stream:
        raw = stream.read(AUDIT_PIN[0]+1)
    if (len(raw), hashlib.sha256(raw).hexdigest()) != AUDIT_PIN:
        raise ValueError('Original experimental evidence implementation changed')
    namespace = {'__name__': '_bar_cycle_evidence', '__file__': str(path)}
    exec(compile(raw, str(path), 'exec'), namespace)
    return namespace


def _publish_observation(h, owned, index, observation, retained):
    refs = {'features': h['publish'](owned / (str(index)+'-features.json'), observation['features'], retained), 'hypotheses': {}}
    expected = ['minimal','joint_dbn','dbn2','dbn3','dbn4','dbn6']
    if [v['name'] for v in observation['hypotheses']] != expected:
        raise ValueError('Exactly six original-order hypotheses required before publication')
    for value in observation['hypotheses']:
        refs['hypotheses'][value['name']] = h['publish'](owned / (str(index)+'-'+value['name']+'.json'), value, retained)
    refs['decision'] = h['publish'](owned / (str(index)+'-decision.json'), observation['decision'], retained)
    return refs


def _require_frozen_observations(cases):
    names = {'minimal','joint_dbn','dbn2','dbn3','dbn4','dbn6'}
    if len(cases) != 2 or any(set(c['observation_references']) != {'features','hypotheses','decision'} or set(c['observation_references']['hypotheses']) != names for c in cases):
        raise ValueError('Both sources and all observation files must freeze before reference')


def _cycle_diagnostics(h, reference, decision, measurement):
    # This function executes only after the full reference gate, never as inference.
    _, reference_rows, reference_times = h['reference_grid'](reference)
    down_times = [reference_times[i] for i,row in enumerate(reference_rows) if row['value']['position'] == 1]
    windows = []
    tolerance = measurement['downbeat_tolerance_seconds']
    for observed in decision['agreed_windows']:
        predicted = observed['anchor_endpoint_seconds']
        candidates = []
        for i in range(max(0, len(down_times)-8)):
            actual = down_times[i:i+9]
            if all(abs(a-b) <= tolerance for a,b in zip(actual,predicted)):
                candidates.append({'reference_first_index': i,
                    'phase_errors_seconds': [p-a for p,a in zip(predicted,actual)],
                    'duration_error_seconds': (predicted[-1]-predicted[0])-(actual[-1]-actual[0])})
        windows.append({'prediction_endpoint_seconds': predicted,
            'matching_reference_windows': candidates,
            'unique_match': len(candidates) == 1,
            'notation_and_phrase_qualification': 'unknown'})
    return {'schema':'separate_bar_cycle_diagnostic-v1', 'windows':windows,
        'candidate_count':len(windows), 'unique_matched':sum(w['unique_match'] for w in windows),
        'incorrect_or_ambiguous_admissions':sum(not w['unique_match'] for w in windows),
        'old_T05_reclassified':False, 'phrase_reference_available':False}


def _score_observations(h, cases, saved_inputs, retained, authority, admitted, protocol, guard):
    read, encode = h['read_json'], h['encode']
    _require_frozen_observations(cases)
    authority.require_reference_gate()
    old_ref = saved_inputs['original_result_reference']
    if admitted.get(old_ref['path']) != old_ref:
        raise ValueError('Original closed result must be in original admission')
    old_result = read(old_ref, retained)  # first reference-derived input read
    for index, case in enumerate(cases):
        authority.require_reference_gate()
        reference = read(case['annotation_reference'], retained)
        old_case = old_result['cases'][index]
        if old_case['source_reference'] != case['source_reference'] or old_case['id'] != case['id']:
            raise ValueError('Historical result edition mismatch')
        case['original_scores_unchanged'] = {}
        for name, prior_ref in case['baseline_references'].items():
            guard()
            prior = read(prior_ref, retained)
            measured = h['score_reference'](reference, prior['source_projected_prediction'], case['native_source_clock'], protocol['measurement'])
            old_name = 'dbn' if name == 'joint_dbn' else name
            if old_case['decoders'][old_name]['prediction_reference'] != prior_ref or encode(measured) != encode(old_case['decoders'][old_name]['scores']):
                raise ValueError('Unchanged original T05 scores did not reproduce')
            case['original_scores_unchanged'][name] = measured
        case['new_hypothesis_T05_diagnostics'] = {}
        for name, hyp_ref in case['observation_references']['hypotheses'].items():
            guard()
            if name in case['baseline_references']:
                continue
            hyp = read(hyp_ref, retained)
            prediction = {'analysis': {'rhythm': {'beats_seconds': hyp['beats_seconds'], 'downbeats_seconds': hyp['downbeats_seconds']}}}
            case['new_hypothesis_T05_diagnostics'][name] = h['score_reference'](reference, prediction, case['native_source_clock'], protocol['measurement'])
        decision = read(case['observation_references']['decision'], retained)
        case['bar_cycle_reference_diagnostics'] = _cycle_diagnostics(h, reference, decision, protocol['measurement'])

def run_audit(*, launch_reference, runtime_admission_reference, authority):
    """Two fixed saved-logit sources; six hypotheses; one original600-second grant.

    Runtime schema is a NEW owner-reviewed full inventory, not the old40 gate.
    Its provenance records the fixed madmom revision, build/import receipt and
    code-only package contents. These declarations do not replace file proof or
    the enclosing native supervisor. No current admission has been minted.
    """
    h = _helper()
    retain, read, proof, encode, publish = (h[k] for k in
        ('retain', 'read_json', 'proof', 'encode', 'publish'))
    retained = authority._retained
    authority.check()
    original_authority = (authority, authority._identity)
    def proof():
        if authority is not original_authority[0] or authority._identity is not original_authority[1]:
            raise ValueError('Original shared authority ledger changed')
        authority.stage()
    retain(HERE / 'original-measure_b03.py.txt', retained)
    retain(Path(__file__).resolve(), retained)
    protocol_ref = retain(HERE / 'B03-PROTOCOL.json', retained)
    if (protocol_ref['bytes'], protocol_ref['sha256']) != PROTOCOL_PIN:
        raise ValueError('Original fixed source/reference protocol changed.')
    protocol = read(protocol_ref, retained)
    runtime = read(runtime_admission_reference, retained)
    if encode(runtime) != authority._runtime_buffer:
        raise ValueError('Original selected model is not admitted: shared runtime buffer mismatch.')
    launch = read(launch_reference, retained)
    original_metadata = tuple(encode(x) for x in (protocol, runtime, launch))
    execution = launch['execution']
    started, deadline = execution['started_monotonic'], execution['deadline_monotonic']
    if (any(type(x) not in (int, float) or not math.isfinite(x) for x in (started, deadline))
            or not started < deadline <= started + 600 or NATIVE_CLOCK() >= deadline
            or execution['memory_mib'] != 3072 or execution['available_floor_mib'] != 256):
        raise ValueError('Original unchanged supervisor allowance required.')
    if (runtime.get('schema') != 'beat-unit-pareto-runtime-admission-v1'
            or runtime.get('madmom_source_revision') != MADMOM_REVISION
            or runtime.get('madmom_models_included') is not False):
        raise ValueError('A fresh code-only madmom runtime admission is required.')
    rows = runtime['files']
    if not rows or len({r['path'] for r in rows}) != len(rows):
        raise ValueError('Unique original runtime identities required.')
    admitted = {r['path']: r for r in rows}
    authority.check()  # all rows were byte-proved once by the bootstrap before imports
    for row in (runtime['compiled_import_receipt'], runtime['build_provenance_reference']):
        if admitted.get(row['path']) != row:
            raise ValueError('Native build/import receipt must be in the reviewed closure.')
    for row in (runtime['checkpoint_reference'], runtime['model_manifest_reference']):
        if admitted.get(row['path']) != row:
            raise ValueError('Checkpoint and its original model manifest must be admitted.')
    members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
    if (members != runtime['source_members'] or any(str(ROOT / p) not in admitted for p in members)
            or str(Path(__file__).resolve()) not in admitted
            or str(HERE / 'original-measure_b03.py.txt') not in admitted):
        raise ValueError('Current production membership and actual component must be admitted.')
    implementation = execution['implementation']
    authorities = [(r['path'], r['sha256']) for r in execution['source_identities']]
    authorities += [(r[key], r['sha256']) for r in implementation['source_inventory']
                    for key in ('path', 'archive_path')]
    authorities += [(implementation[k], implementation['controller_sha256'])
                    for k in ('controller_path', 'controller_archive')]
    authorities += [(implementation[r + '_path'], implementation[r + '_sha256'])
                    for r in ('python', 'supervisor_python', 'ffmpeg', 'ffprobe')]
    for path, sha in authorities:
        if NATIVE_CLOCK() >= deadline or retain(path, retained)['sha256'] != sha:
            raise ValueError('Original launch authority or deadline changed.')
    for name in ('djai', 'psutil', 'torch', 'torchaudio', 'soxr', 'beat_this', 'madmom'):
        spec = importlib.machinery.PathFinder.find_spec(name)
        if (spec is None or spec.origin is None
                or str(Path(spec.origin).resolve()) != runtime['import_roots'].get(name)
                or str(Path(spec.origin).resolve()) not in admitted):
            raise ValueError('Actual selected import origin is not admitted: ' + name)
    beat_root = Path(runtime['import_roots']['beat_this']).parent
    for path, pin in ((beat_root / 'inference.py', INFERENCE_PIN),
                      (beat_root / 'model/postprocessor.py', POSTPROCESSOR_PIN)):
        row = retain(path, retained)
        if admitted.get(str(path)) != row or (row['bytes'], row['sha256']) != pin:
            raise ValueError('The unchanged original official BeatThis decoding source is required.')
    manifest = retain(ROOT / protocol['manifest_relative_path'], retained)
    if (manifest['bytes'], manifest['sha256']) != (protocol['manifest_bytes'], protocol['manifest_sha256']):
        raise ValueError('Original corpus edition manifest changed.')
    sources, annotations = [], []
    for case in protocol['cases']:
        for key, target in (('audio', sources), ('annotation', annotations)):
            target.append(retain(ROOT / case[key + '_relative_path'], retained, {
                'path': str(ROOT / case[key + '_relative_path']),
                'bytes': case[key + '_bytes'], 'sha256': case[key + '_sha256']}))
    if len(sources) != 2 or launch['paths'] != [r['path'] for r in sources]:
        raise ValueError('Only the two unchanged original B03 cases may run.')
    from djai import audio
    from djai.mix_execution import ExecutionContext
    import torch
    import numpy as np
    import soundfile as sf
    context, bound = ExecutionContext.from_launch(launch_reference['path'], launch_reference['sha256'])
    if bound != launch:
        raise ValueError('Original typed grant changed.')
    original_context = (context.started, context.deadline, context.clock, context._supervisor_guard,
                        context.memory_mib, context.available_floor_mib, context._launch)
    original_launch = encode(context._launch[2])
    original_closures = encode(context._closures)
    # Explicit acquired candidate; never call/patch the installed small0 selector.
    acquisition = read(runtime['model_manifest_reference'], retained)
    selected = (Path(runtime['checkpoint_reference']['path']), acquisition)
    model_ref = retain(selected[0], retained)
    if (selected[0] != ROOT / '.runtime/beat-this-final0-acquisition/final0.ckpt'
            or (model_ref['bytes'], model_ref['sha256']) != CHECKPOINT_PIN
            or model_ref != runtime['checkpoint_reference'] or admitted.get(model_ref['path']) != model_ref
            or (runtime['model_manifest_reference']['bytes'], runtime['model_manifest_reference']['sha256']) != ACQUISITION_PIN
            or acquisition.get('schema') != 'beat-this-final0-acquisition-receipt-v1'
            or acquisition.get('status') != 'acquired_bytes_not_loaded' or acquisition.get('model') != 'final0'
            or {k:acquisition['checkpoint_reference'][k] for k in ('path','bytes','sha256')} != model_ref
            or acquisition.get('publisher_sha256') is not None
            or acquisition.get('model_loaded') is not False or acquisition.get('inference_performed') is not False):
        raise ValueError('Original selected model is not admitted: exact separate final0 required.')
    for role in ('ffmpeg', 'ffprobe'):
        if str(Path(audio.executable(role)).resolve()) not in admitted:
            raise ValueError('Actual native decoder is not admitted.')
    context.guard(); context.verify_dependencies(); proof()
    torch.set_num_threads(4)
    audit = _audit_module()
    input_ref = retain(HERE / 'SAVED-INPUTS.json', retained)
    if (input_ref['bytes'], input_ref['sha256']) != INPUTS_PIN or admitted.get(input_ref['path']) != input_ref:
        raise ValueError('Exact original saved-input selection required')
    saved_inputs = read(input_ref, retained)
    if saved_inputs.get('schema') != 'fixed-saved-final0-inputs-v1' or len(saved_inputs['cases']) != 2:
        raise ValueError('Only the two originally saved sources may run')
    original_input_buffer = encode(saved_inputs)
    retain(HERE / 'bar_audit.py', retained, admitted[str(HERE / 'bar_audit.py')])
    owned = Path(launch['output_root']) / ('beat-unit-pareto-audit-' + uuid.uuid4().hex)
    owned.mkdir(exist_ok=False)
    original_output_parents = _directory_owners(owned)
    record = {'schema': 'saved-logit-bar-cycle-audit-result-v1', 'status': 'running',
        'protocol_reference': protocol_ref, 'launch_reference': deepcopy(launch_reference),
        'runtime_admission_reference': deepcopy(runtime_admission_reference),
        'selected_model_reference': model_ref, 'selected_model': deepcopy(selected[1]),
        'original_deadline_monotonic': deadline, 'case_count': 2,
        'qualification': 'experimental_bar_cycle_evidence_no_P11_P22_provider_phrase_or_intro_qualification',
        'selected_model_name': 'final0', 'new_network_forward_passes': 0, 'checkpoint_loaded': False, 'saved_input_reference': input_ref, 'proof_schedule': 'three_full_original_runtime_barriers_v1', 'cases': []}
    result_path, result_ref, result_owner = owned / 'results.json', None, None
    try:
        for index, source in enumerate(sources):
            context.guard(); context.verify_dependencies(); proof()
            fixed = saved_inputs['cases'][index]
            if fixed['source_reference'] != source or fixed['id'] != protocol['cases'][index]['id']:
                raise ValueError('Saved inputs/source/protocol identity mismatch')
            logit_ref = fixed['original_logits_reference']
            for row in [logit_ref, *fixed['baseline_references'].values()]:
                if admitted.get(row['path']) != row:
                    raise ValueError('Saved logit or baseline missing from original admission')
            original = read(logit_ref, retained)
            clock = audio.native_decoded_timeline(Path(source['path']), expected_sha256=source['sha256'])
            if (original.get('schema') != 'original-beat-this-logits-v1'
                    or original['source_reference'] != source or original['model_reference'] != model_ref
                    or original['native_source_clock'] != clock or original['fps'] != 50
                    or original['analysis_sample_rate_hz'] != 22050):
                raise ValueError('Original saved model/source/native clock mismatch')
            timeline = clock['source_timeline']
            if timeline['sample_rate_hz'] != 44100 or timeline['channels'] != 1:
                raise ValueError('Fixed original native44100 mono sources required')
            if timeline['frames'] != 984506 or timeline['frames'] % 2:
                raise ValueError('Original fixed native frame count changed')
            expected_analysis_frames = timeline['frames']//2
            with audio.decoded_stream(Path(source['path']), mono=True, sample_rate=22050) as stream:
                analysis_bytes = stream.read(expected_analysis_frames*4+4)
                if len(analysis_bytes) != expected_analysis_frames*4 or stream.read(1):
                    raise ValueError('Actual zero-seek analysis/native clock count differs')
            if (not np.isfinite(np.frombuffer(analysis_bytes, dtype='<f4')).all()
                    or len(original['beat_logits']) != (timeline['frames']+881)//882
                    or len(original['downbeat_logits']) != len(original['beat_logits'])):
                raise ValueError('Original finite50Hz/22050/native clock association differs')
            clock_map = {'native_frames': timeline['frames'], 'native_rate_hz': 44100,
                'verified_analysis_frames': expected_analysis_frames, 'analysis_rate_hz': 22050,
                'verified_analysis_buffer_sha256': hashlib.sha256(analysis_bytes).hexdigest(),
                'saved_logit_frames': len(original['beat_logits']), 'fps': 50,
                'logit_frame_to_native_frames': 882, 'decoder_origin': 'original_zero_seek_source',
                'duration_fit_or_timestamp_retiming': False, 'learned_phase_accuracy': 'unknown',
                'padded_final_feature_neighborhood': 'unknown_outside_original_source'}
            samples, rate = sf.read(source['path'], dtype='float64', always_2d=False)
            if rate != 44100 or samples.ndim != 1 or len(samples) != timeline['frames']:
                raise ValueError('Actual native samples disagree with original source clock')
            baselines = {}
            for name, reference in fixed['baseline_references'].items():
                prior = read(reference, retained)
                if (prior.get('schema') != 'fixed-decoder-prediction-v1'
                        or prior['source_reference'] != source or prior['original_logits_reference'] != logit_ref
                        or prior['decoder'] != ('dbn' if name == 'joint_dbn' else name)):
                    raise ValueError('An unchanged baseline must bind the same original logits')
                baselines[name] = {'beats_seconds': prior['raw_beats_seconds'],
                                   'downbeats_seconds': prior['raw_downbeats_seconds']}
            original_case_buffers = (encode(original), encode(baselines),
                                     hashlib.sha256(samples.tobytes()).hexdigest())
            context.guard(); proof()
            observation = audit['audit_case'](samples, rate, original, baselines)
            if original_case_buffers != (encode(original), encode(baselines),
                                         hashlib.sha256(samples.tobytes()).hexdigest()):
                raise ValueError('Original saved logits, baseline events or sample buffer changed')
            context.guard(); context.verify_dependencies(); proof()
            case = {'id': fixed['id'], 'source_reference': source,
                    'annotation_reference': annotations[index], 'native_source_clock': clock,
                    'original_clock_mapping': clock_map,
                    'original_logits_reference': logit_ref,
                    'baseline_references': deepcopy(fixed['baseline_references']),
                    'observation_references': _publish_observation(h, owned, index, observation, retained)}
            record['cases'].append(case)
        # All new signal features, six hypotheses and decisions precede annotation parsing.
        context.guard(); context.verify_dependencies(); proof()
        _require_frozen_observations(record['cases'])
        if encode(saved_inputs) != original_input_buffer:
            raise ValueError('Original saved-input selection was mutated')
        authority.full('before_reference')
        _score_observations(h, record['cases'], saved_inputs, retained, authority, admitted, protocol, context.guard)
        record.update(status='complete_experimental_bar_cycle_audit', confident_automatic_profiles=0, P11=False, P22=False)
        context.guard(); context.verify_dependencies()
        proof_started = NATIVE_CLOCK(); observed = context.clock()
        h['number'](observed, 'final original caller clock', 0, float('inf'))
        proof()
        if (original_metadata != tuple(encode(x) for x in (protocol, runtime, bound))
                or encode(saved_inputs) != original_input_buffer
                or original_launch != encode(context._launch[2]) or original_closures != encode(context._closures)
                or original_context != (context.started, context.deadline, context.clock, context._supervisor_guard,
                    context.memory_mib, context.available_floor_mib, context._launch)
                or context._fatal is not None
                or members != sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))):
            raise ValueError('Original source/runtime/context buffers changed.')
        elapsed = NATIVE_CLOCK() - proof_started
        if not math.isfinite(elapsed) or elapsed < 0 or observed + elapsed >= deadline:
            raise ValueError('Original allowance expired during final proof.')
        result_bytes = encode(record)
        if len(result_bytes) > MAX_JSON or _directory_owners(owned) != original_output_parents:
            raise ValueError('Original owned bounded result publication required.')
        with result_path.open('xb') as stream:
            owner = os.fstat(stream.fileno())
            result_owner = (owner.st_dev, owner.st_ino, owner.st_mode)
            stream.write(result_bytes)
            stream.flush()
            os.fsync(stream.fileno())
        result_ref = retain(result_path, retained, {'path': str(result_path),
            'bytes': len(result_bytes), 'sha256': hashlib.sha256(result_bytes).hexdigest()})
        published = result_path.lstat()
        if ((published.st_dev, published.st_ino, published.st_mode) != result_owner
                or published.st_nlink != 1 or result_path.is_symlink()
                or result_path.resolve() != result_path
                or _directory_owners(owned) != original_output_parents):
            raise ValueError('Original result descriptor or publication ancestors changed.')
        proof()
        authority.full('terminal')
        if (original_metadata != tuple(encode(x) for x in (protocol, runtime, bound))
                or encode(saved_inputs) != original_input_buffer
                or original_launch != encode(context._launch[2]) or original_closures != encode(context._closures)
                or original_context != (context.started, context.deadline, context.clock, context._supervisor_guard,
                    context.memory_mib, context.available_floor_mib, context._launch)
                or context._fatal is not None
                or members != sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))):
            raise ValueError('Original source/runtime/context buffers changed after publication.')
        published = result_path.lstat()
        if ((published.st_dev, published.st_ino, published.st_mode) != result_owner
                or published.st_nlink != 1 or result_path.is_symlink()
                or result_path.resolve() != result_path
                or _directory_owners(owned) != original_output_parents):
            raise ValueError('Original result descriptor or publication ancestors changed.')
        elapsed = NATIVE_CLOCK() - proof_started
        if not math.isfinite(elapsed) or elapsed < 0 or observed + elapsed >= deadline:
            raise ValueError('Original allowance expired during publication proof.')
        authority.require_terminal()
        return result_ref
    except BaseException as error:
        persistence_errors = []
        try:
            _retract_owned(result_path, result_owner, original_output_parents)
        except BaseException as cleanup_error:
            persistence_errors.append({'phase': 'owned_complete_retraction',
                'type': type(cleanup_error).__name__, 'message': str(cleanup_error)})
        record.update(status='failed', error={'type': type(error).__name__, 'message': str(error)})
        if persistence_errors:
            record['persistence_errors'] = persistence_errors
        try:
            if _directory_owners(owned) != original_output_parents:
                raise ValueError('Failed journal directory no longer belongs to this run.')
            publish(owned / 'failed.json', record, {})
        except BaseException as journal_error:
            persistence_errors.append({'phase': 'failed_journal',
                'type': type(journal_error).__name__, 'message': str(journal_error)})
        if persistence_errors:
            error.add_note('Secondary persistence errors: ' + json.dumps(persistence_errors, sort_keys=True))
        raise
