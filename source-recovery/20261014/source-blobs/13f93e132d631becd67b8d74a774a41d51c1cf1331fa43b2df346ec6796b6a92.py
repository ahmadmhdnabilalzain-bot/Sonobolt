"""Persist a local files-plus-duration mix job through analysis and rendering."""
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import math
import time
import uuid
import soundfile as sf

from .cache import atomic_json, file_hash
from .contracts import validate_report
from .engine import analyze
from .mix_instructions import parse_mix_instructions
from .mix_request import prepare_mix_request
from .scheduled_render import render_scheduled_plan
from .set_planner import plan_mix
from .automatic_analysis import analyze_automatic, write_json as write_analysis_json
from .performance_contract import SUPPORTED_SCHEMAS, verify_performance_execution
from .technique_selection import select_techniques


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
        ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()


def create_mix(paths, *, duration_seconds, instructions=None, output_root, progress=None, execution_context=None,
               intro_runtime_admission_reference=None):
    """Return a durable final manifest; caller owns wall-time/resource supervision.

    The automatic planner currently supports a technical pilot. Its limitations
    are retained alongside the renderer's controls rather than converted to a
    claim of professional DJ quality. Public callers provide a supervised context
    for automatic evidence; context-free library callers retain baseline behavior.
    """
    intro_native_clock = time.monotonic
    intro_producer = None
    intro_bindings = []
    intro_request_bytes = None
    folder = Path(output_root).resolve()/('mix-job-'+uuid.uuid4().hex)
    folder.mkdir(parents=True, exist_ok=False)
    result = {'job_schema_version': '1.0', 'status': 'running', 'stage': 'preparing',
              'manifest_path': str(folder/'result.json'), 'output_directory': str(folder), 'map_paths': []}
    authorities = {}
    def execution_guard():
        if execution_context is not None:
            execution_context.guard()
    def verify_execution():
        if execution_context is not None:
            execution_context.verify_dependencies()
    def saved_identity(path, value):
        if path.resolve() != path or not path.is_relative_to(folder):
            raise ValueError('Saved job authority is outside its owned folder.')
        payload = path.read_bytes()
        if _digest(json.loads(payload.decode('utf-8'))) != _digest(value):
            raise ValueError('Saved job authority differs from its expected object.')
        identity = hashlib.sha256(payload).hexdigest()
        if file_hash(path) != identity:
            raise ValueError('Saved job authority changed during its identity snapshot.')
        return identity
    def bind_saved(path, value):
        authorities[path] = saved_identity(path, value)
        return authorities[path]
    def verify_saved():
        for path, identity in authorities.items():
            if path.resolve() != path or file_hash(path) != identity:
                raise ValueError('Saved request, map or planning authority changed during the job.')
    def stage(name):
        execution_guard()
        result['stage'] = name
        atomic_json(folder/'result.json', result)
        manifest_identity = saved_identity(folder/'result.json', result)
        if progress is not None:
            progress(deepcopy(result))
        if file_hash(folder/'result.json') != manifest_identity:
            raise ValueError('Saved job manifest changed during the progress callback.')
        execution_guard()
        verify_saved()
        verify_execution()
    def verify_sources(request):
        if any(file_hash(Path(track['source_path'])) != track['source_sha256'] for track in request['tracks']):
            raise ValueError('Uploaded source changed during the mix job.')
    def save_planning(planning):
        if len(json.dumps(planning, ensure_ascii=False, allow_nan=False).encode('utf-8')) > 2*1024**2:
            raise ValueError('Planning result exceeds the 2 MiB contract budget.')
        result['planning'] = planning
        result['planning_path'] = str(folder/'planning.json')
        atomic_json(folder/'planning.json', planning)
        identity = bind_saved(folder/'planning.json', planning)
        if execution_context is not None:
            result['execution']['planning'] = {'path': result['planning_path'],
                'sha256': identity, 'semantic_sha256': _digest(planning)}
    def intro_context_values():
        return (execution_context.started, execution_context.deadline,
            execution_context.memory_mib, execution_context.available_floor_mib,
            execution_context.clock, execution_context._supervisor_guard,
            budget.deadline, budget.reserve_render, budget.reserve_baseline,
            budget.clock, budget.supervisor_guard, budget.memory_mib)
    def verify_intro():
        # No caller/resource/clock callbacks. Learned observations are separate
        # from the immutable original automatic maps and never qualify an intro.
        if intro_producer is None:
            return
        if (_digest(intro_runtime_admission_reference) != intro_runtime_digest
                or intro_context_values() != intro_context_original
                or execution_context._budget is not budget or execution_context._fatal is not None
                or execution_context._launch is not intro_launch_object
                or _digest(execution_context._launch[2]) != intro_launch_digest
                or intro_producer._json(execution_context._closures) != intro_closures_bytes):
            raise ValueError('Original intro observation grant/runtime/closure changed.')
        if (intro_producer.produce_intro_observations, intro_producer.verify_intro_observations,
                intro_producer._verify) != intro_functions:
            raise ValueError('Original intro observation implementation binding changed.')
        intro_functions[2]([intro_core_identity])
        expected_rows = []
        for binding_bytes in intro_bindings:
            binding = json.loads(binding_bytes)
            observed = intro_functions[1](binding['row']['artifact_reference'],
                original_request=json.loads(intro_request_bytes), original_report=binding['report'],
                original_runtime_admission_reference=json.loads(intro_runtime_bytes))
            if (observed['eligibility'] != 'unsupported_missing_qualification'
                    or observed['qualified_bar_profile_reference'] is not None
                    or binding['row']['source_sha256'] != observed['source_reference']['sha256']
                    or binding['row']['status'] != observed['status']):
                raise ValueError('Unqualified intro observation cannot activate a generated intro.')
            expected_rows.append(binding['row'])
        if result['intro_observations'] != expected_rows:
            raise ValueError('Saved intro observation references changed.')
    def observe_intro_deadline():
        if intro_producer is None:
            return None
        # Trusted native observer is captured at entry. All caller callbacks
        # finish before the final source/report/artifact authority pass.
        execution_context.guard()
        started = intro_native_clock()
        observed = execution_context.clock()
        if isinstance(observed, bool) or not isinstance(observed, (int, float)) or not math.isfinite(observed):
            raise ValueError('Final intro integration clock must be finite numeric time.')
        return started, observed
    def verify_intro_deadline(observation):
        if observation is not None:
            elapsed = intro_native_clock()-observation[0]
            if not math.isfinite(elapsed) or elapsed < 0:
                raise ValueError('Original native integration clock elapsed time is invalid.')
            if observation[1]+elapsed >= intro_context_original[1]:
                from .jobs import WorkerResourceError
                raise WorkerResourceError('Original whole-job allowance expired during intro authority proof.')
    published = None
    try:
        if execution_context is not None:
            from .mix_execution import ExecutionContext, EXECUTION_POLICY
            if not isinstance(execution_context, ExecutionContext):
                raise ValueError('Automatic mixing requires the enclosing whole-job execution context.')
            budget = execution_context.analysis_budget()
            result['automatic_analysis'] = []
            result['execution'] = {'policy_version': EXECUTION_POLICY,
                                   'canonical_maps': [], 'planning': None}
        if intro_runtime_admission_reference is not None:
            if execution_context is None or execution_context._launch is None:
                raise ValueError('Intro observations require the original supervised launch.')
            from . import intro_rhythm_producer as intro_producer
            intro_functions = (intro_producer.produce_intro_observations,
                intro_producer.verify_intro_observations, intro_producer._verify)
            intro_runtime_bytes = intro_producer._json(intro_runtime_admission_reference)
            intro_runtime_digest = _digest(intro_runtime_admission_reference)
            intro_inventory, _ = intro_producer._read(json.loads(intro_runtime_bytes))
            code_path = str(Path(__file__).resolve())
            code_rows = [row for row in intro_inventory['files'] if row['path'] == code_path]
            if len(code_rows) != 1:
                raise ValueError('Root-reviewed runtime must admit the actual private customer core.')
            intro_core_identity = intro_producer._file(code_path, code_rows[0])
            intro_context_original = intro_context_values()
            intro_launch_object = execution_context._launch
            intro_launch_digest = _digest(execution_context._launch[2])
            intro_closures_bytes = intro_producer._json(execution_context._closures)
            result['intro_observations'] = []
        if progress is not None and not callable(progress):
            raise ValueError('Progress callback must be callable.')
        stage('preparing')
        request = prepare_mix_request(paths, duration_seconds=duration_seconds, instructions=instructions)
        result['request_path'] = str(folder/'request.json')
        atomic_json(folder/'request.json', request)
        if _digest({key:value for key,value in request.items() if key != 'request_sha256'}) != request.get('request_sha256'):
            raise ValueError('Prepared customer request identity is invalid.')
        bind_saved(folder/'request.json', request)
        if intro_producer is not None:
            intro_request_bytes = intro_producer._json(request)
        parsed = parse_mix_instructions(request['instructions']['text'])
        result['instructions'] = parsed
        if parsed['status'] == 'unresolved_syntax':
            save_planning({'status': 'unsupported', 'request_sha256': request['request_sha256'],
                           'reason': 'unresolved_instruction_syntax', 'instructions': parsed,
                           'limitations': ['Unknown caller instructions remain pending; no mix is rendered.']})
            verify_sources(request)
            result['status'] = 'unsupported';stage('unsupported')
            intro_final = observe_intro_deadline()
            verify_intro()
            verify_sources(request)
            verify_saved()
            verify_intro_deadline(intro_final)
            return result
        stage('analyzing')
        reports = []
        for index, track in enumerate(request['tracks']):
            execution_guard()
            verify_sources(request)
            if execution_context is None:
                report = analyze(Path(track['source_path']), rhythm_method='baseline', sound_tags=False,
                                 pitch=False, voice_activity=False, cache_root=folder/'cache')
            else:
                report = analyze_automatic(Path(track['source_path']), output_root=folder/'analysis',
                    budget=budget, remaining_tracks=len(request['tracks'])-index-1)
            execution_guard()
            verify_sources(request)
            validate_report(report)
            if (report['source']['sha256'] != track['source_sha256']
                    or abs(report['source']['duration_seconds']-track['source_header']['duration_seconds']) > .1):
                raise ValueError('Analysis map does not match the uploaded source identity/timeline.')
            if execution_context is not None:
                closure = execution_context.retain_analysis(report, source_path=Path(track['source_path']), owned_root=folder)
                result['automatic_analysis'].append({'track_id': track['track_id'], 'closure': closure})
                if intro_producer is not None:
                    intro_closures_bytes = intro_producer._json(json.loads(intro_closures_bytes)+[closure])
            path = folder/'maps'/(track['track_id']+'.json')
            path.parent.mkdir(parents=True, exist_ok=True)
            write_analysis_json(path, report)
            identity = bind_saved(path, report)
            if execution_context is not None:
                originals = [row for row in closure['dependencies'] if row['role'] == 'automatic_map']
                if len(originals) != 1 or originals[0]['path'] != closure['map_path']:
                    raise ValueError('Automatic closure must bind exactly one original source map.')
                result['execution']['canonical_maps'].append({'track_id': track['track_id'],
                    'path': str(path), 'sha256': identity, 'semantic_sha256': _digest(report),
                    'automatic_map_path': originals[0]['path'], 'automatic_map_sha256': originals[0]['sha256']})
            result['map_paths'].append(str(path));reports.append(report)
            if intro_producer is not None:
                # The original full automatic report stays unchanged. The
                # independently saved learned report is an observation only.
                verify_intro()
                original_report_bytes = intro_producer._json(report)
                observation = intro_functions[0](json.loads(intro_request_bytes),
                    json.loads(original_report_bytes), execution_context=execution_context,
                    owned_output_root=folder,
                    runtime_admission_reference=json.loads(intro_runtime_bytes))
                row = {'track_id': track['track_id'], 'source_sha256': track['source_sha256'],
                    'artifact_reference': deepcopy(observation['artifact_reference']),
                    'status': observation['observation']['status'],
                    'eligibility': 'unsupported_missing_qualification',
                    'qualified_bar_profile_reference': None}
                intro_bindings.append(intro_producer._json({'row': row,
                    'report': json.loads(original_report_bytes)}))
                result['intro_observations'].append(deepcopy(row))
                verify_intro()
            result['completed_analyses'] = len(reports)
            stage('analyzing')
        stage('planning')
        verify_intro()
        word_request = deepcopy(request)
        word_reports = deepcopy(reports)
        word_original_digest = _digest({'request':word_request, 'reports':word_reports})
        planning = plan_mix(deepcopy(request), deepcopy(reports))
        if not isinstance(planning, dict) or planning.get('status') not in {'planned', 'unsupported', 'infeasible'}:
            raise ValueError('Planner returned an unsupported result contract.')
        # Keep the selected baseline decision outside every mutable selector,
        # render and audit argument. Each audit receives a fresh decoded copy.
        original_paired_bytes = None
        if planning['status'] == 'planned':
            from .word_execution import observe_word_plan
            paired = observe_word_plan(word_request, word_reports, planning['plan'])['paired_overlaps']
            if planning['plan']['planning_evidence']['observed_word_boundaries'].get('paired_overlaps') != paired:
                raise ValueError('Original paired-word decision differs from its complete report evidence.')
            original_paired_bytes = json.dumps(paired, sort_keys=True, separators=(',', ':'),
                ensure_ascii=False, allow_nan=False).encode('utf-8')
        if (execution_context is not None or any(report['analysis'].get('lyrics') is not None for report in reports)) and planning['status'] == 'planned':
            execution_guard()
            planning = select_techniques(deepcopy(planning), {
                track['track_id']: deepcopy(report)
                for track, report in zip(request['tracks'], reports)})
            execution_guard()
            verify_sources(request)
            verify_saved()
            verify_execution()
            if not isinstance(planning, dict) or planning.get('status') not in {'planned', 'unsupported', 'infeasible'}:
                raise ValueError('Technique selector returned an unsupported planning contract.')
        verify_intro()
        save_planning(planning)
        if planning.get('request_sha256') != request['request_sha256'] or planning.get('instructions') != parsed:
            raise ValueError('Planning request identity or interpreted instructions changed.')
        verify_sources(request)
        verify_saved()
        if planning['status'] != 'planned':
            result['status'] = planning['status'];stage(result['status'])
            intro_final = observe_intro_deadline()
            verify_intro()
            verify_sources(request)
            verify_saved()
            verify_intro_deadline(intro_final)
            return result
        plan = planning.get('plan')
        if (not isinstance(plan, dict) or plan.get('plan_schema_version') not in SUPPORTED_SCHEMAS
                or plan.get('sample_rate_hz') != 44100 or plan.get('target_frames') != request['target_frames']):
            raise ValueError('Scheduled plan does not match the requested output timeline.')
        if plan.get('request_sha256') != request['request_sha256']:
            raise ValueError('Scheduled plan belongs to a different customer request.')
        chosen_digest = _digest(plan)
        if planning.get('plan_sha256') != chosen_digest:
            raise ValueError('Planning digest does not bind the complete chosen plan.')
        expected = {track['track_id']: track for track in request['tracks']}
        tracks = plan.get('tracks')
        if not isinstance(tracks, list) or len(tracks) != len(expected):
            raise ValueError('Scheduled plan must retain every uploaded source exactly once.')
        seen = set()
        for track in tracks:
            if not isinstance(track, dict) or track.get('track_id') not in expected or track['track_id'] in seen:
                raise ValueError('Scheduled plan source IDs must match the request exactly once.')
            seen.add(track['track_id']);original = expected[track['track_id']]
            if track.get('source_sha256') != original['source_sha256'] or track.get('source_path') != original['source_path']:
                raise ValueError('Scheduled plan source identity differs from the uploaded request.')
        stage('rendering')
        verify_sources(request)
        verify_saved()
        rendered = render_scheduled_plan(plan, folder/'render')
        if isinstance(rendered, dict) and isinstance(rendered.get('path'), str):
            candidate = Path(rendered['path']).resolve()
            if candidate.is_relative_to(folder/'render') and candidate.name == 'mix.wav':
                published = candidate
        if len(json.dumps(rendered, ensure_ascii=False, allow_nan=False).encode('utf-8')) > 2*1024**2:
            raise ValueError('Render result exceeds the 2 MiB contract budget.')
        result['render'] = rendered
        verify_intro()
        verify_performance_execution(plan, rendered)
        from .word_execution import verify_observed_word_execution, verify_paired_word_execution
        verify_observed_word_execution(plan, rendered, request=word_request, reports=word_reports)
        verify_paired_word_execution(plan, rendered, request=word_request, reports=word_reports,
            original_paired_decision=json.loads(original_paired_bytes))
        if (not isinstance(rendered, dict) or _digest(plan) != chosen_digest
                or rendered.get('plan_sha256') != chosen_digest):
            raise ValueError('Rendered output is not bound to the unchanged complete chosen plan.')
        if (not isinstance(rendered, dict) or rendered.get('status') != 'complete'
                or rendered.get('frames') != request['target_frames'] or rendered.get('sample_rate_hz') != 44100
                or published is None or not published.is_file()):
            raise ValueError('Renderer did not publish a complete matching job output.')
        if file_hash(published) != rendered.get('output_sha256'):
            raise ValueError('Rendered output identity changed or is invalid.')
        info = sf.info(published)
        if info.frames != request['target_frames'] or info.samplerate != 44100 or info.channels != 2:
            raise ValueError('Rendered file violates the requested stereo output timeline.')
        verify_sources(request)
        verify_saved()
        execution_guard()
        verify_execution()
        result['status'] = 'complete';stage('complete')
        # Callbacks can perform unrelated UI work; still leave the published
        # result bound to sources as they exist when this operation returns.
        # V2 control validation itself reads audio headers. Finish it before
        # the last callback-free authority pass, including canonical metadata.
        verify_performance_execution(plan, rendered)
        verify_sources(request)
        verify_saved()
        if _digest(plan) != chosen_digest:
            raise ValueError('Chosen performance plan changed during completion.')
        if file_hash(published) != rendered['output_sha256']:
            raise ValueError('Rendered output changed during the completion callback.')
        verify_execution()
        if execution_context is not None:
            execution_context.check_deadline()
        intro_final = observe_intro_deadline()
        verify_observed_word_execution(plan, rendered, request=word_request, reports=word_reports)
        verify_paired_word_execution(plan, rendered, request=word_request, reports=word_reports,
            original_paired_decision=json.loads(original_paired_bytes))
        verify_intro()
        if _digest({'request':word_request, 'reports':word_reports}) != word_original_digest:
            raise ValueError('Original observed-word request/report snapshots changed.')
        verify_sources(request)
        verify_saved()
        if _digest(plan) != chosen_digest or file_hash(published) != rendered['output_sha256']:
            raise ValueError('Observed-word chosen plan or published output changed.')
        verify_intro_deadline(intro_final)
        return result
    except BaseException as error:
        result.update(status='failed', failed_at_stage=result['stage'], stage='failed',
                      error={'type': type(error).__name__, 'message': str(error)[:2000]})
        def persist_failure():
            # Journal errors must not bypass owned-output cleanup or replace
            # the primary job failure. Keep an observed storage error even if
            # a subsequent write succeeds.
            try:
                # A renderer can damage the shared planning object after
                # writing media. Retain explicit invalid-field diagnostics,
                # rather than publishing damaged evidence as valid planning
                # or letting it make the failure envelope unserializable.
                for field in list(result):
                    try:
                        json.dumps(result[field], ensure_ascii=False, allow_nan=False)
                    except (TypeError, ValueError, OverflowError, RecursionError) as invalid:
                        result.pop(field)
                        result.setdefault('invalid_result_fields', {})[field] = {
                            'status': 'invalid', 'reason': 'not_finite_json',
                            'error': {'type': type(invalid).__name__, 'message': str(invalid)[:2000]}}
                atomic_json(folder/'result.json', result)
                saved_identity(folder/'result.json', result)
            except Exception as persistence_error:
                result['persistence_error'] = {'type': type(persistence_error).__name__,
                    'message': str(persistence_error)[:2000]}
        # Attempt failed status first, but continue cleanup if storage rejects
        # this write. A locked WAV is recorded separately from the job error.
        try:
            persist_failure()
        finally:
            if published is not None:
                try:
                    published.unlink(missing_ok=True)
                    result['output_cleanup'] = {'status': 'removed'}
                except OSError as cleanup_error:
                    result['output_cleanup'] = {'status': 'failed', 'retained_path': str(published),
                        'error': {'type': type(cleanup_error).__name__, 'message': str(cleanup_error)[:2000]}}
        persist_failure()
        if progress is not None and callable(progress):
            try:
                progress(deepcopy(result))
            except Exception:
                pass
            finally:
                # A notification callback cannot be the last writer of the
                # failure authority. Restore and verify the expected record.
                persist_failure()
        if not isinstance(error, Exception):
            raise
        return result
