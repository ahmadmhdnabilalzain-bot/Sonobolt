"""Persist a local files-plus-duration mix job through analysis and rendering."""
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import uuid
import soundfile as sf

from .cache import atomic_json, file_hash
from .contracts import validate_report
from .engine import analyze
from .mix_instructions import parse_mix_instructions
from .mix_request import prepare_mix_request
from .scheduled_render import render_scheduled_plan
from .set_planner import plan_mix
from .automatic_analysis import analyze_automatic, analyze_automatic_pair, write_json as write_analysis_json
from .performance_contract import SUPPORTED_SCHEMAS, verify_performance_execution
from .technique_selection import select_techniques


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
        ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()


def create_mix(paths, *, duration_seconds, instructions=None, output_root, progress=None, execution_context=None):
    """Return a durable final manifest; caller owns wall-time/resource supervision.

    The automatic planner currently supports a technical pilot. Its limitations
    are retained alongside the renderer's controls rather than converted to a
    claim of professional DJ quality. Public callers provide a supervised context
    for automatic evidence; context-free library callers retain baseline behavior.
    """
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
    published = None
    prepared_completion = None
    try:
        if execution_context is not None:
            from .mix_execution import ExecutionContext, EXECUTION_POLICY
            if not isinstance(execution_context, ExecutionContext):
                raise ValueError('Automatic mixing requires the enclosing whole-job execution context.')
            budget = execution_context.analysis_budget()
            result['automatic_analysis'] = []
            result['execution'] = {'policy_version': EXECUTION_POLICY,
                                   'canonical_maps': [], 'planning': None}
        if progress is not None and not callable(progress):
            raise ValueError('Progress callback must be callable.')
        stage('preparing')
        request = prepare_mix_request(paths, duration_seconds=duration_seconds, instructions=instructions)
        result['request_path'] = str(folder/'request.json')
        atomic_json(folder/'request.json', request)
        if _digest({key:value for key,value in request.items() if key != 'request_sha256'}) != request.get('request_sha256'):
            raise ValueError('Prepared customer request identity is invalid.')
        bind_saved(folder/'request.json', request)
        parsed = parse_mix_instructions(request['instructions']['text'])
        result['instructions'] = parsed
        if parsed['status'] == 'unresolved_syntax':
            save_planning({'status': 'unsupported', 'request_sha256': request['request_sha256'],
                           'reason': 'unresolved_instruction_syntax', 'instructions': parsed,
                           'limitations': ['Unknown caller instructions remain pending; no mix is rendered.']})
            verify_sources(request)
            result['status'] = 'unsupported';stage('unsupported')
            return result
        stage('analyzing')
        reports = []
        pair_reports = None
        if execution_context is not None and len(request['tracks']) == 2:
            execution_guard()
            verify_sources(request)
            pair_reports = analyze_automatic_pair([Path(t['source_path']) for t in request['tracks']],
                output_root=folder/'analysis', budget=budget)
        for index, track in enumerate(request['tracks']):
            execution_guard()
            verify_sources(request)
            if execution_context is None:
                report = analyze(Path(track['source_path']), rhythm_method='baseline', sound_tags=False,
                                 pitch=False, voice_activity=False, cache_root=folder/'cache')
            elif pair_reports is not None:
                report = pair_reports[index]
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
            result['completed_analyses'] = len(reports)
            stage('analyzing')
        stage('planning')
        if execution_context is not None:
            from . import prepared_set
            original_map_refs = [{'path': str(p), 'bytes': p.stat().st_size,
                                  'sha256': authorities[p]} for p in [Path(s) for s in result['map_paths']]]
            prepared, prepared_completion = prepared_set.from_reports(request, reports, original_map_refs,
                [row['closure'] for row in result['automatic_analysis']], folder/'prepared-entry', execution_context)
            result['prepared_entry_policy'] = deepcopy(prepared)
            if prepared.get('refuse_playable_output') is True:
                save_planning({'status': 'unsupported', 'request_sha256': request['request_sha256'],
                               'reason': prepared['policy_observation']['reason']})
                result['status'] = 'unsupported'; stage('unsupported')
                return result
            if prepared.get('status') == 'complete_natural_set':
                # A natural completion is distinct from the composed TEST route.
                result.update(status='complete',render=deepcopy(prepared['rendered']),
                              qualification='application_calibrated_natural_estimate',production_activation=False)
                result['render']['output_sha256']=prepared['rendered']['sha256']
                verify_sources(request);verify_saved();verify_execution()
                prepared_completion.verify(prepared,request,reports,execution_context)
                stage('complete')
                prepared_completion.verify(prepared,request,reports,execution_context)
                return result
            if prepared.get('status') == 'complete_TEST_set':
                # Internal composed-control output cannot claim natural acceptance.
                result.update(status='complete_TEST_set', render=deepcopy(prepared['rendered']),
                              qualification='independently_composed_TEST_only', production_activation=False)
                stage('complete_TEST_set')
                verify_sources(request); verify_saved(); verify_execution()
                prepared_completion.verify(prepared, request, reports, execution_context)
                return result
        word_request = deepcopy(request)
        word_reports = deepcopy(reports)
        word_original_digest = _digest({'request':word_request, 'reports':word_reports})
        planning = plan_mix(deepcopy(request), deepcopy(reports))
        if not isinstance(planning, dict) or planning.get('status') not in {'planned', 'unsupported', 'infeasible'}:
            raise ValueError('Planner returned an unsupported result contract.')
        # Keep the selected baseline decision outside every mutable selector,
        # render and audit argument. Each audit receives a fresh decoded copy.
        original_paired_bytes = None
        original_observed_bytes = None
        if planning['status'] == 'planned':
            from .word_execution import observe_word_plan
            original_observed = observe_word_plan(word_request, word_reports, planning['plan'])
            paired = original_observed['paired_overlaps']
            if _digest(planning['plan']['planning_evidence']['observed_word_boundaries']) != _digest(original_observed):
                raise ValueError('Original complete word observation differs from its full reports.')
            original_observed_bytes = json.dumps(original_observed, sort_keys=True, separators=(',', ':'),
                ensure_ascii=False, allow_nan=False).encode('utf-8')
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
            if planning['status'] == 'planned':
                # A legitimate selected cut is explicitly unassessed by the
                # bass-pair observation. Reissue the selected record from the
                # unchanged original reports; the pre-selector paired decision
                # remains independently retained above and audited below.
                selected_plan = planning.get('plan')
                if not isinstance(selected_plan, dict):
                    raise ValueError('Technique selector lost the complete selected plan.')
                if planning.get('plan_sha256') != _digest(selected_plan):
                    raise ValueError('Selected complete plan identity changed before word observation refresh.')
                selected_observed = observe_word_plan(word_request, word_reports, selected_plan)
                returned_observed = selected_plan['planning_evidence'].get('observed_word_boundaries')
                if _digest(returned_observed) not in {
                        _digest(json.loads(original_observed_bytes)), _digest(selected_observed)}:
                    raise ValueError('Selector returned a forged observed-word record.')
                selected_plan['planning_evidence']['observed_word_boundaries'] = selected_observed
                planning['plan_sha256'] = _digest(selected_plan)
        save_planning(planning)
        if planning.get('request_sha256') != request['request_sha256'] or planning.get('instructions') != parsed:
            raise ValueError('Planning request identity or interpreted instructions changed.')
        verify_sources(request)
        verify_saved()
        if planning['status'] != 'planned':
            result['status'] = planning['status'];stage(result['status'])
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
        verify_observed_word_execution(plan, rendered, request=word_request, reports=word_reports)
        verify_paired_word_execution(plan, rendered, request=word_request, reports=word_reports,
            original_paired_decision=json.loads(original_paired_bytes))
        if _digest({'request':word_request, 'reports':word_reports}) != word_original_digest:
            raise ValueError('Original observed-word request/report snapshots changed.')
        verify_sources(request)
        verify_saved()
        if _digest(plan) != chosen_digest or file_hash(published) != rendered['output_sha256']:
            raise ValueError('Observed-word chosen plan or published output changed.')
        return result
    except BaseException as error:
        if prepared_completion is not None:
            try:
                prepared_completion.retract_owned_output()
            except BaseException as cleanup_error:
                error.add_note('Prepared output cleanup failed: '+str(cleanup_error))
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
