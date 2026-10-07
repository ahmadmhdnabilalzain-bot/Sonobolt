"""Persist a local files-plus-duration mix job through analysis and rendering."""
from copy import deepcopy
from pathlib import Path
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


def create_mix(paths, *, duration_seconds, instructions=None, output_root, progress=None):
    """Return a durable final manifest; caller owns wall-time/resource supervision.

    The automatic planner currently supports a technical pilot. Its limitations
    are retained alongside the renderer's controls rather than converted to a
    claim of professional DJ quality. No optional model branch is selected here.
    """
    folder = Path(output_root).resolve()/('mix-job-'+uuid.uuid4().hex)
    folder.mkdir(parents=True, exist_ok=False)
    result = {'job_schema_version': '1.0', 'status': 'running', 'stage': 'preparing',
              'manifest_path': str(folder/'result.json'), 'output_directory': str(folder), 'map_paths': []}
    def stage(name):
        result['stage'] = name
        atomic_json(folder/'result.json', result)
        if progress is not None:
            progress(deepcopy(result))
    def verify_sources(request):
        if any(file_hash(Path(track['source_path'])) != track['source_sha256'] for track in request['tracks']):
            raise ValueError('Uploaded source changed during the mix job.')
    def save_planning(planning):
        if len(json.dumps(planning, ensure_ascii=False, allow_nan=False).encode('utf-8')) > 2*1024**2:
            raise ValueError('Planning result exceeds the 2 MiB contract budget.')
        result['planning'] = planning
        result['planning_path'] = str(folder/'planning.json')
        atomic_json(folder/'planning.json', planning)
    published = None
    try:
        if progress is not None and not callable(progress):
            raise ValueError('Progress callback must be callable.')
        stage('preparing')
        request = prepare_mix_request(paths, duration_seconds=duration_seconds, instructions=instructions)
        result['request_path'] = str(folder/'request.json')
        atomic_json(folder/'request.json', request)
        parsed = parse_mix_instructions(request['instructions']['text'])
        result['instructions'] = parsed
        if parsed['status'] == 'unresolved_syntax':
            save_planning({'status': 'unsupported', 'reason': 'unresolved_instruction_syntax', 'instructions': parsed,
                           'limitations': ['Unknown caller instructions remain pending; no mix is rendered.']})
            verify_sources(request)
            result['status'] = 'unsupported';stage('unsupported')
            return result
        stage('analyzing')
        reports = []
        for track in request['tracks']:
            verify_sources(request)
            report = analyze(Path(track['source_path']), rhythm_method='baseline', sound_tags=False,
                             pitch=False, voice_activity=False, cache_root=folder/'cache')
            verify_sources(request)
            validate_report(report)
            if (report['source']['sha256'] != track['source_sha256']
                    or abs(report['source']['duration_seconds']-track['source_header']['duration_seconds']) > .1):
                raise ValueError('Analysis map does not match the uploaded source identity/timeline.')
            path = folder/'maps'/(track['track_id']+'.json')
            atomic_json(path, report)
            result['map_paths'].append(str(path));reports.append(report)
            result['completed_analyses'] = len(reports)
            stage('analyzing')
        stage('planning')
        planning = plan_mix(deepcopy(request), deepcopy(reports))
        if not isinstance(planning, dict) or planning.get('status') not in {'planned', 'unsupported', 'infeasible'}:
            raise ValueError('Planner returned an unsupported result contract.')
        save_planning(planning)
        verify_sources(request)
        if planning['status'] != 'planned':
            result['status'] = planning['status'];stage(result['status'])
            return result
        plan = planning.get('plan')
        if (not isinstance(plan, dict) or plan.get('plan_schema_version') != 'scheduled-performance-plan-v1'
                or plan.get('sample_rate_hz') != 44100 or plan.get('target_frames') != request['target_frames']):
            raise ValueError('Scheduled plan does not match the requested output timeline.')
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
        rendered = render_scheduled_plan(plan, folder/'render')
        if isinstance(rendered, dict) and isinstance(rendered.get('path'), str):
            candidate = Path(rendered['path']).resolve()
            if candidate.is_relative_to(folder/'render') and candidate.name == 'mix.wav':
                published = candidate
        if len(json.dumps(rendered, ensure_ascii=False, allow_nan=False).encode('utf-8')) > 2*1024**2:
            raise ValueError('Render result exceeds the 2 MiB contract budget.')
        result['render'] = rendered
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
        result['status'] = 'complete';stage('complete')
        # Callbacks can perform unrelated UI work; still leave the published
        # result bound to sources as they exist when this operation returns.
        verify_sources(request)
        if file_hash(published) != rendered['output_sha256']:
            raise ValueError('Rendered output changed during the completion callback.')
        return result
    except BaseException as error:
        if published is not None:
            published.unlink(missing_ok=True)
        result.update(status='failed', failed_at_stage=result['stage'], stage='failed',
                      error={'type': type(error).__name__, 'message': str(error)[:2000]})
        atomic_json(folder/'result.json', result)
        if progress is not None and callable(progress):
            try:progress(deepcopy(result))
            except Exception:pass
        if not isinstance(error, Exception):
            raise
        return result
