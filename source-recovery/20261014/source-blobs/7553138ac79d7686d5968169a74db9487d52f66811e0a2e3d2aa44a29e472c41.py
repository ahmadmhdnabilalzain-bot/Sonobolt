"""Connected automatic core regressions with real files/hash/job publication.

Reuse the existing real preflight/core fixture and substitute the expensive
analysis, planner and renderer boundaries. No detector, decoder or worker runs.
Fake automatic publications expose byte-bound early-track dependencies so late
mutations are meaningful whole-job failures, not mirror assertions.
"""
from copy import deepcopy
import importlib
import importlib.util
import json
from pathlib import Path

import pytest

from djai.cache import atomic_json, file_hash
from test_mix_job import recordings, setup_job, digest


def execution_context(now):
    assert importlib.util.find_spec('djai.mix_execution') is not None, 'Whole-job execution context is missing.'
    module = importlib.import_module('djai.mix_execution')
    return module.ExecutionContext(started_monotonic=100., deadline_monotonic=700.,
        supervisor_guard=lambda: None, clock=lambda: now[0])


def automatic_boundary(monkeypatch):
    module, calls = setup_job(monkeypatch)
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
    from djai.word_execution import observe_word_plan
    baseline = module.analyze
    original_planner = module.plan_mix
    def planner(request, reports):
        result = original_planner(request, reports)
        count, target = len(request['tracks']), request['target_frames']
        overlap = min(100, max(1, target//count//2))
        tracks, transitions = [], []
        for index, row in enumerate(request['tracks']):
            start, end = index*target//count, (index+1)*target//count
            tracks.append({'track_id': row['track_id'], 'source_path': row['source_path'],
                'source_sha256': row['source_sha256'], 'source_start_seconds': 0., 'tempo_multiplier': 1.,
                'start_frame': start, 'frames': end-start+(overlap if index < count-1 else 0)})
            if index:
                transitions.append({'outgoing_track_id': request['tracks'][index-1]['track_id'],
                    'incoming_track_id': row['track_id'], 'start_frame': start,
                    'frames': overlap, 'technique': 'bass_exchange'})
        result['plan'].update(tracks=tracks, transitions=transitions,
            planning_evidence={'policy': 'regular-pulse-set-planner-v1', 'tracks': [
                {'track_id': track['track_id'], 'analysis_sha256': digest(report)}
                for track, report in zip(request['tracks'], reports)]})
        # Geometry and evidence above replace the base fixture's plan, so bind
        # the genuine unknown observations only after that final replacement.
        result['plan']['planning_evidence']['observed_word_boundaries'] = observe_word_plan(
            request, reports, result['plan'])
        result['plan_sha256'] = digest(result['plan'])
        return result
    monkeypatch.setattr(module, 'plan_mix', planner)
    published, automatic_calls = [], []
    now = [100.]
    def automatic(path, *, output_root, budget, remaining_tracks):
        budget.guard_analysis()
        allowance = budget.optional_deadline(remaining_tracks)-now[0]
        automatic_calls.append({'path': str(path), 'budget': budget,
            'remaining_tracks': remaining_tracks, 'allowance': allowance})
        report = baseline(path)
        folder = Path(output_root)/('automatic-map-fixture-'+str(len(automatic_calls)))
        folder.mkdir(parents=True)
        asset = folder/'model.bin'; asset.write_bytes(b'fixed tiny model identity fixture')
        artifact_path = folder/'pitch.json'
        artifact = {'status': 'complete', 'source_sha256': report['source']['sha256'],
            'duration_seconds': report['source']['duration_seconds'], 'result_path': str(artifact_path.resolve())}
        atomic_json(artifact_path, artifact)
        row = {'name': 'pitch', 'argument': 'pitch_tracking', 'status': 'complete',
            'uncertainty': 'uncalibrated_model', 'coverage_status': 'unvalidated',
            'result_path': str(artifact_path.resolve()), 'artifact_sha256': file_hash(artifact_path),
            'artifact_semantic_sha256': digest(artifact), 'selection': {'selection': 'pyin',
            'local_assets': [{'path': str(asset.resolve()), 'bytes': asset.stat().st_size, 'sha256': file_hash(asset)}]}}
        row['selection_sha256'] = digest(row['selection'])
        manifest = folder/'result.json'
        report['processing'].update(status='partial', music_understanding_status='partial',
            full_music_understanding=False, automatic_policy='automatic-evidence-bridge-v1',
            automatic_branches=[deepcopy(row)], automatic_manifest_path=str(manifest.resolve()))
        map_path = folder/'analysis.json'; atomic_json(map_path, report)
        record = {'policy_version': 'automatic-evidence-bridge-v1', 'status': 'partial',
            'source_path': str(Path(path).resolve()), 'source_sha256': report['source']['sha256'],
            'manifest_path': str(manifest.resolve()), 'branches': [row], 'full_music_understanding': False,
            'map_path': str(map_path.resolve()), 'map_sha256': file_hash(map_path), 'map_semantic_sha256': digest(report)}
        atomic_json(manifest, record)
        published.append({'manifest': manifest, 'map': map_path, 'artifact': artifact_path, 'model': asset})
        now[0] += 2.
        return report
    monkeypatch.setattr(module, 'analyze_automatic', automatic, raising=False)
    bridge = importlib.import_module('djai.automatic_analysis')
    monkeypatch.setattr(bridge, 'analyze_automatic', automatic)
    # This lifecycle fixture controls analysis publications, not scheduling.
    # The ten queue controls exercise the genuine pair implementation.
    def pair(paths, *, output_root, budget):
        assert len(paths) == 2
        return [module.analyze_automatic(path, output_root=output_root, budget=budget,
                                        remaining_tracks=len(paths)-index-1)
                for index, path in enumerate(paths)]
    monkeypatch.setattr(module, 'analyze_automatic_pair', pair)
    monkeypatch.setattr(bridge, 'analyze_automatic_pair', pair)
    return module, calls, automatic_calls, published, now


@pytest.mark.parametrize('count', [2, 3, 20])
def test_supervised_core_reuses_one_budget_and_counts_all_uploads(recordings, tmp_path, monkeypatch, count):
    module, calls, automatic_calls, published, now = automatic_boundary(monkeypatch)
    ctx = execution_context(now)
    # Repeated sources deliberately retain independent required upload IDs.
    paths = [recordings[index % 2] for index in range(count)]
    result = module.create_mix(paths, duration_seconds=1.5, output_root=tmp_path/'jobs', execution_context=ctx)
    assert result['status'] == 'complete'
    assert len(automatic_calls) == count
    assert [row['remaining_tracks'] for row in automatic_calls] == list(range(count-1, -1, -1))
    assert all(row['budget'] is automatic_calls[0]['budget'] for row in automatic_calls)
    assert automatic_calls[0]['budget'].deadline == 700.
    assert len(result['map_paths']) == count
    request, reports = calls['plan'][0]
    assert len({track['track_id'] for track in request['tracks']}) == count
    assert all(report['processing']['full_music_understanding'] is False for report in reports)
    assert all(report['analysis']['rhythm']['bpm'] == 120 for report in reports)
    assert result['render']['plan_sha256'] == result['planning']['plan_sha256']
    assert json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')) == result


def test_early_source_delay_reduces_later_optional_allowance(recordings, tmp_path, monkeypatch):
    module, calls, automatic_calls, published, now = automatic_boundary(monkeypatch)
    ctx = execution_context(now)
    original = module.analyze_automatic
    def delayed(*args, **kwargs):
        report = original(*args, **kwargs)
        if len(automatic_calls) == 1: now[0] += 300.
        return report
    monkeypatch.setattr(module, 'analyze_automatic', delayed)
    monkeypatch.setattr(importlib.import_module('djai.automatic_analysis'), 'analyze_automatic', delayed)
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs', execution_context=ctx)
    assert result['status'] == 'complete'
    assert automatic_calls[1]['allowance'] < automatic_calls[0]['allowance']
    assert automatic_calls[1]['budget'] is automatic_calls[0]['budget']


@pytest.mark.parametrize('changed', ['manifest', 'map', 'artifact', 'model'])
def test_earlier_automatic_dependency_mutation_after_render_removes_owned_output(recordings, tmp_path, monkeypatch, changed):
    module, calls, automatic_calls, published, now = automatic_boundary(monkeypatch)
    ctx = execution_context(now)
    original = module.render_scheduled_plan
    def mutate_after_render(plan, output_root):
        rendered = original(plan, output_root)
        with published[0][changed].open('ab') as stream: stream.write(b'late earlier-track mutation')
        return rendered
    monkeypatch.setattr(module, 'render_scheduled_plan', mutate_after_render)
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs', execution_context=ctx)
    assert len(automatic_calls) == 2 and len(calls['render']) == 1
    assert result['status'] == 'failed' and result['output_cleanup']['status'] == 'removed'
    assert not list(Path(result['output_directory']).rglob('mix.wav'))
    assert json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')) == result


def test_earlier_automatic_dependency_mutation_during_later_analysis_blocks_planning(recordings, tmp_path, monkeypatch):
    module, calls, automatic_calls, published, now = automatic_boundary(monkeypatch)
    ctx = execution_context(now)
    original = module.analyze_automatic
    def mutate_earlier(*args, **kwargs):
        report = original(*args, **kwargs)
        if len(automatic_calls) == 2:
            with published[0]['artifact'].open('ab') as stream: stream.write(b'changed before planning')
        return report
    monkeypatch.setattr(module, 'analyze_automatic', mutate_earlier)
    monkeypatch.setattr(importlib.import_module('djai.automatic_analysis'), 'analyze_automatic', mutate_earlier)
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs', execution_context=ctx)
    assert result['status'] == 'failed' and calls['plan'] == [] and calls['render'] == []


def test_typed_automatic_supervisor_stop_never_reaches_planning(recordings, tmp_path, monkeypatch):
    from djai.jobs import WorkerResourceError
    module, calls, automatic_calls, published, now = automatic_boundary(monkeypatch)
    ctx = execution_context(now)
    def fatal(*args, **kwargs): raise WorkerResourceError('Observed global resource stop')
    monkeypatch.setattr(module, 'analyze_automatic', fatal)
    monkeypatch.setattr(importlib.import_module('djai.automatic_analysis'), 'analyze_automatic', fatal)
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs', execution_context=ctx)
    assert result['status'] == 'failed' and result['error']['type'] == 'WorkerResourceError'
    assert calls['plan'] == [] and calls['render'] == []


def test_final_context_deadline_after_callback_retracts_complete(recordings, tmp_path, monkeypatch):
    module, calls, automatic_calls, published, now = automatic_boundary(monkeypatch)
    ctx = execution_context(now)
    def callback(state):
        if state['stage'] == 'complete': now[0] = 701.
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs',
        execution_context=ctx, progress=callback)
    assert result['status'] == 'failed' and not list(Path(result['output_directory']).rglob('mix.wav'))
    assert json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')) == result


@pytest.mark.parametrize('changed', ['output', 'canonical_plan', 'saved_planning', 'earlier_source'])
def test_final_v2_probe_cannot_mutate_an_already_checked_authority(recordings, tmp_path, monkeypatch, changed):
    """Use the actual v2 validator; mutate only its final post-complete probe.

    Earlier source mutation is a preservation control: the renderer validator
    already revisits every source. Output and canonical/persisted planning
    identities also need a final pass after this callback-capable validation.
    """
    from test_mix_performance_contract import setup_job as performance_job
    import djai.scheduled_render as renderer
    module, calls = performance_job(monkeypatch, kind='scratch')
    complete = []
    mutated = []
    shared_plan = []
    original_render = module.render_scheduled_plan
    def capture_plan(plan, output_root):
        shared_plan.append(plan)
        return original_render(plan, output_root)
    monkeypatch.setattr(module, 'render_scheduled_plan', capture_plan)
    original_probe = renderer.probe
    def late_probe(path):
        header = original_probe(path)
        if complete and not mutated and Path(path).resolve() == recordings[1].resolve():
            mutated.append(changed)
            if changed == 'canonical_plan':
                # Finite extra metadata preserves all controls, while changing
                # the exact plan digest after the existing final digest check.
                shared_plan[0]['late_probe_annotation'] = 'changed after durable completion'
            elif changed == 'saved_planning':
                target = Path(complete[0]['planning_path'])
                payload = json.loads(target.read_text(encoding='utf-8'))
                payload['late_probe_annotation'] = 'changed saved planning'
                atomic_json(target, payload)
            else:
                target = calls['output'] if changed == 'output' else recordings[0]
                with target.open('ab') as stream:
                    stream.write(b'final v2 probe mutation')
        return header
    monkeypatch.setattr(renderer, 'probe', late_probe)
    def progress(state):
        if state['stage'] == 'complete': complete.append(state)
    result = module.create_mix(recordings, duration_seconds=1.5,
        output_root=tmp_path/'jobs', progress=progress)
    assert calls['validated_fixture'] == 1 and len(calls['render']) == 1
    assert mutated == [changed], 'Damage must occur inside the actual final source-header validation.'
    assert result['status'] == 'failed', 'Late validation cannot leave stale publication identities complete.'
    assert result['output_cleanup']['status'] == 'removed' and not calls['output'].exists()
    assert json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')) == result
