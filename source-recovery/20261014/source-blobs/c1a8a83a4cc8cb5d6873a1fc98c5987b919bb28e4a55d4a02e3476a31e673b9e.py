"""Real job/planner/authority seams with explicitly synthetic detector evidence.

No checkpoint or analyzer runs. Rich evidence is copied from the preserved
selector fixture and rebound to real temporary WAVs. A partial automatic map
publisher binds those test-supplied bytes without claiming model execution.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import soundfile as sf

from djai import mix_job, scheduled_render
from djai.cache import atomic_json, file_hash
from djai.contracts import validate_report
from djai.dedicated_voice_activity import validate_activity
from djai.mix_execution import ExecutionContext
from djai.technique_controls import POLICY

ROOT = Path(__file__).resolve().parents[2]
RATE = 44100


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def preserved_fixture():
    path = ROOT/'development/automatic-technique-selection-candidate/test_selection.py'
    spec = importlib.util.spec_from_file_location('technique_integration_preserved_fixture', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bind_report(report, path):
    report = deepcopy(report)
    identity = file_hash(path)
    report['source'].update(sha256=identity, duration_seconds=sf.info(path).duration)
    for name in ('polyphonic_notes', 'lyrics', 'source_activity', 'dedicated_voice_activity'):
        branch = report['analysis'].get(name)
        if branch is not None:
            branch['source_sha256'] = identity
    voice = report['analysis'].get('dedicated_voice_activity')
    if voice is not None:
        # Use the production attachment validator's exact query convention:
        # integer zero and float zero have distinct canonical query hashes.
        voice['whole_source_query'] = validate_activity(voice, report['source'])
    report.update(warnings=[], capabilities=[], evidence=[], processing={})
    report['test_evidence_scope'] = 'Synthetic detector contract fixtures; no real detector/model inference.'
    validate_report(report)
    return report


def make_case(tmp_path, monkeypatch, *, profile='scratch', count=2, real_renderer=False):
    # Internal technical compatibility fixture: exercise existing planner,
    # renderer and provenance oracles. The production default and the
    # genuine public refusal regression are not patched by this fixture.
    from djai import prepared_set
    monkeypatch.setattr(prepared_set, 'observe_entry_evidence', lambda request, reports, folder: {
        'schema': 'prepared-entry-policy-observation-v1', 'status': 'unsupported',
        'purpose': 'internal_technical_compatibility_fixture',
        'reason': 'No prepared policy supplied by this controlled technical fixture.',
        'natural_acceptance': False, 'production_activation': False})
    # No required-policy refusal flag is supplied. This is the separately
    # covered absent-flag fallback contract, not a natural qualification.
    duration = 35.123 if count == 3 else 20.123
    fixture = preserved_fixture()
    _, supplied = fixture.fixture(count=count, duration=duration, profile=profile)
    if count == 3:
        for frame in supplied[2]['analysis']['timbre']['frames']:
            frame['rms_dbfs'] = -24.
    paths = []
    for index in range(count):
        path = (tmp_path/f'owned-source-{index}.wav').resolve()
        timeline = np.arange(2000)/8000
        # Repeated quarter-second, nonzero two-frequency audio. Metadata above
        # is explicitly synthetic evidence; it is not derived from this signal.
        signal = .08*np.sin(2*np.pi*(220+40*index)*timeline)+.035*np.sin(2*np.pi*(920+40*index)*timeline)
        with sf.SoundFile(path, 'w', samplerate=8000, channels=1, subtype='FLOAT') as stream:
            for _ in range(240):
                stream.write(signal)
        paths.append(path)
    reports = [bind_report(report, path) for report, path in zip(supplied, paths)]
    now = [100.]
    ctx = ExecutionContext(started_monotonic=100., deadline_monotonic=700.,
                           supervisor_guard=lambda: None, clock=lambda: now[0])
    calls = {'analysis': [], 'render': [], 'output': None, 'published': [], 'fixture': fixture,
             'reports': reports, 'now': now, 'context': ctx}

    def automatic(path, *, output_root, budget, remaining_tracks):
        budget.guard_analysis()
        index = paths.index(Path(path))
        calls['analysis'].append({'path': str(path), 'budget': budget, 'remaining_tracks': remaining_tracks})
        report = deepcopy(reports[index])
        folder = (Path(output_root)/f'fixture-{index}').resolve()
        folder.mkdir(parents=True)
        original = folder/'analysis.json'
        manifest = folder/'result.json'
        report['processing'].update(status='partial', full_music_understanding=False,
            music_understanding_status='partial', automatic_policy='automatic-evidence-bridge-v1',
            automatic_branches=[], automatic_manifest_path=str(manifest))
        atomic_json(original, report)
        atomic_json(manifest, {'policy_version': 'automatic-evidence-bridge-v1', 'status': 'partial',
            'source_path': str(path), 'source_sha256': report['source']['sha256'],
            'manifest_path': str(manifest), 'branches': [], 'full_music_understanding': False,
            'map_path': str(original), 'map_sha256': file_hash(original), 'map_semantic_sha256': digest(report)})
        calls['published'].append(original)
        return report

    def automatic_pair(pair_paths, *, output_root, budget):
        # Controlled contract fixture only: this does not run or simulate the
        # production obligation queue. Keep the supplied maps, original source
        # order and one shared budget used by the existing fixture assertions.
        assert len(pair_paths) == 2
        assert [Path(path) for path in pair_paths] == paths
        return [mix_job.analyze_automatic(path, output_root=output_root, budget=budget,
                          remaining_tracks=len(pair_paths)-index-1)
                for index, path in enumerate(pair_paths)]

    monkeypatch.setattr(mix_job, 'analyze_automatic_pair', automatic_pair)
    monkeypatch.setattr(mix_job, 'analyze_automatic', automatic)
    monkeypatch.setattr(mix_job, 'analyze', lambda path, **kwargs: deepcopy(reports[paths.index(Path(path))]))
    real = scheduled_render.render_scheduled_plan
    if not real_renderer:
        # Replace external header process with a real SoundFile header read.
        # The plan/control validator and source hashes themselves remain real.
        monkeypatch.setattr(scheduled_render, 'probe', lambda path: {'duration_seconds': sf.info(path).duration})

    def renderer(plan, output_root):
        calls['render'].append(deepcopy(plan))
        if real_renderer:
            rendered = real(plan, output_root)
            calls['output'] = Path(rendered['path']) if 'path' in rendered else None
            return rendered
        target, tracks, edges, fades, controls = scheduled_render._validate_plan(plan)
        folder = Path(output_root)
        folder.mkdir(parents=True)
        path = folder/'mix.wav'
        # Chunked publication prevents the fake output from needing a whole
        # target-sized array. These zeros establish contract publication only.
        with sf.SoundFile(path, 'w', samplerate=RATE, channels=2, subtype='FLOAT') as stream:
            block = np.zeros((4096, 2), dtype=np.float32)
            for start in range(0, target, len(block)):
                stream.write(block[:min(len(block), target-start)])
        calls['output'] = path
        return {'status': 'complete', 'path': str(path.resolve()), 'frames': target, 'sample_rate_hz': RATE,
            'plan_sha256': digest(plan), 'output_sha256': file_hash(path), 'transitions': edges,
            'effect_execution_policy': POLICY,
            'effect_automation': [{**control, 'prepared_return_sha256': 'a'*64} for control in controls]}

    monkeypatch.setattr(mix_job, 'render_scheduled_plan', renderer)
    return mix_job, paths, duration, ctx, calls


def kinds(plan):
    effects = {row['transition_index']: row['kind'] for row in plan.get('effect_automation', [])}
    return [effects.get(index, edge['technique']) for index, edge in enumerate(plan['transitions'])]


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def assert_selected_publication(result, calls, expected):
    assert result['status'] == 'complete', result.get('error')
    assert len(calls['render']) == 1
    chosen = calls['render'][0]
    assert kinds(chosen) == expected
    assert chosen == result['planning']['plan'] == read(result['planning_path'])['plan']
    assert result['planning']['plan_sha256'] == result['render']['plan_sha256'] == digest(chosen)
    selection = chosen['planning_evidence']['technique_selection']
    assert selection['policy'] == 'bounded-evidence-technique-selection-v1'
    assert selection['artistic_quality_status'] == 'not_evaluated'
    actual_maps = {row['track_id']: read(row['path']) for row in result['execution']['canonical_maps']}
    assert selection['analysis_sha256_by_track_id'] == {key: digest(report) for key, report in actual_maps.items()}
    assert result['execution']['planning']['sha256'] == file_hash(Path(result['planning_path']))
    assert result['execution']['planning']['semantic_sha256'] == digest(result['planning'])
    assert read(result['manifest_path']) == result
    assert len(chosen['tracks']) == len(calls['analysis'])
    assert chosen['tracks'][-1]['start_frame']+chosen['tracks'][-1]['frames'] == chosen['target_frames']
    assert all(row['voice_absence_established'] is False
               for decision in selection['decisions'] for row in decision['voice_observations'])
