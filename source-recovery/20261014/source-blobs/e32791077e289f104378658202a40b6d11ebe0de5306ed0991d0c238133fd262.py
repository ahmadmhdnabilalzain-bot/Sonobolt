"""Controlled transport checks inherited fair decoder grants; no actual decode."""
from copy import deepcopy
from pathlib import Path

import pytest


def setup(tmp_path, monkeypatch, deadline=600.):
    from djai.prepared_set import authority as a
    from djai.mix_execution import ExecutionContext
    import djai.audio as audio
    import djai.jobs as jobs
    source = tmp_path / 'original.mp3'
    source.write_bytes(b'explicit fake encoded source')
    programs = {}
    for name in ('ffmpeg', 'ffprobe'):
        path = tmp_path / name
        path.write_bytes(b'controlled runtime identity ' + name.encode())
        programs[name] = str(path)
    monkeypatch.setattr(audio, 'executable', lambda name: programs[name])
    root = tmp_path / 'outputs'
    root.mkdir()
    calls = []
    def transport(path, output_root, **kw):
        calls.append((path, output_root, deepcopy(kw)))
        canonical = root / 'render-source.wav'
        canonical.write_bytes(b'explicit fake PCM output')
        row = a.reference(canonical)
        result = {'status': 'complete', 'source_sha256': a.reference(source)['sha256'],
            'result_path': str(root / 'normalized-pcm.json'),
            'canonical': {k: row[k] for k in ('path', 'bytes', 'sha256')} | {
                'frames': 44100, 'sample_rate_hz': 44100, 'channels': 2},
            'configuration': {'deadline_monotonic': kw['parameters']['deadline_monotonic'], 'full_source': True},
            'coordinate_scope': {'musical_phase_qualified': False},
            'supervision': {'cleanup_complete': True}}
        a.publish(Path(result['result_path']), result)
        a.publish(root / 'job-status.json', {'status': 'complete', 'cleanup_complete': True})
        return result
    monkeypatch.setattr(jobs, 'run_worker', transport)
    context = ExecutionContext(started_monotonic=0., deadline_monotonic=deadline,
        supervisor_guard=lambda: None, clock=lambda: 10.)
    return a.reference(source), root, context, calls


@pytest.mark.parametrize('operations,baseline,expected', ((1, 0, 500.), (4, 20, 120.), (40, 200, 7.5)),
    ids=('single_original_grant', 'four_operations_twenty_baseline', 'forty_operations_twohundred_baseline'))
def test_decoder_grant_preserves_remaining_operation_share_baselines_and_render_reserve(tmp_path, monkeypatch, operations, baseline, expected):
    from djai.prepared_set.decoded_source import normalize_render_source
    original, root, context, calls = setup(tmp_path, monkeypatch)
    result = normalize_render_source(original, root, context,
        remaining_operations=operations, baseline_reserve_seconds=baseline)
    assert result['encoded_source_reference'] == original
    assert len(calls) == 1
    kwargs = calls[0][2]
    assert kwargs['timeout_seconds'] == expected
    assert kwargs['parameters']['deadline_monotonic'] == 10. + expected
    assert kwargs['parameters']['cpu_threads'] == 2 and kwargs['memory_mib'] == 3072
    assert 10. + expected <= context.deadline - 90. - baseline
    assert (10. + operations * expected) == context.deadline - 90. - baseline
    assert context.started == 0. and context.deadline == 600.


@pytest.mark.parametrize('operations,baseline', ((True, 0), (0, 0), (41, 0), (1, True), (1, -1), (1, 201)),
    ids=('boolean_count', 'zero_count', 'too_many', 'boolean_reserve', 'negative_reserve', 'too_large_reserve'))
def test_invalid_internal_obligation_reservation_refuses_before_worker(tmp_path, monkeypatch, operations, baseline):
    from djai.prepared_set.decoded_source import normalize_render_source
    original, root, context, calls = setup(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match='unfinished-operation reservation'):
        normalize_render_source(original, root, context,
            remaining_operations=operations, baseline_reserve_seconds=baseline)
    assert calls == []


def test_subsecond_fair_share_cannot_launch_or_consume_other_obligations(tmp_path, monkeypatch):
    from djai.prepared_set.decoded_source import normalize_render_source
    original, root, context, calls = setup(tmp_path, monkeypatch, deadline=310.)
    with pytest.raises(TimeoutError, match='No original normalization grant'):
        normalize_render_source(original, root, context,
            remaining_operations=40, baseline_reserve_seconds=200)
    assert calls == [] and context.deadline == 310.
