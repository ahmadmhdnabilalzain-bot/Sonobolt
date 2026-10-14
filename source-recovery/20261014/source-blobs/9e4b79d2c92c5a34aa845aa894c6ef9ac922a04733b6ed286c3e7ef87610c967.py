"""Inherited caller grant and supervised publication controls, with fake transport."""
from copy import deepcopy
from pathlib import Path

import pytest


@pytest.mark.parametrize('condition', ['complete', 'cleanup_incomplete', 'source_replaced', 'cancelled',
    'extended_grant', 'result_mutated_on_final_guard', 'supervisor_replaced',
    'source_reference_mutated_on_final_guard'])
def test_normalization_caller_retains_original_grant_and_refuses_invalid_transport(tmp_path, monkeypatch, condition):
    import numpy as np
    import soundfile as sf
    import djai.jobs as jobs
    from djai.prepared_set import authority as a
    from djai.prepared_set.decoded_source import normalize_render_source
    from djai.mix_execution import ExecutionContext
    from djai.jobs import WorkerCleanupError
    source = tmp_path / 'original.wav'
    sf.write(source, np.zeros((44100, 2)), 44100, subtype='FLOAT')
    original = a.reference(source)
    calls = []
    observed = {'guards': 0, 'result': None}
    def supervisor():
        observed['guards'] += 1
        if condition == 'cancelled':
            raise WorkerCleanupError('Controlled original supervisor cancellation')
        if condition == 'extended_grant' and observed['guards'] == 1:
            context.deadline += 50.
        if condition == 'supervisor_replaced' and observed['guards'] == 1:
            context._supervisor_guard = lambda: None
        if condition == 'source_reference_mutated_on_final_guard' and observed['guards'] == 3:
            original['sha256'] = 'f' * 64
        if condition == 'result_mutated_on_final_guard' and observed['guards'] == 3:
            observed['result']['canonical']['frames'] += 1
    context = ExecutionContext(started_monotonic=0., deadline_monotonic=600.,
        supervisor_guard=supervisor, clock=lambda: 10.)
    root = tmp_path / 'normalized'; root.mkdir()
    def transport(path, output_root, **kwargs):
        calls.append((path, output_root, deepcopy(kwargs)))
        destination = root / 'job-controlled'; destination.mkdir()
        canonical = destination / 'render-source.wav'
        sf.write(canonical, np.zeros((44100, 2)), 44100, subtype='FLOAT')
        row = a.reference(canonical)
        result = {'status': 'complete', 'source_sha256': original['sha256'],
            'result_path': str(destination / 'normalized-pcm.json'),
            'canonical': {k: row[k] for k in ('path', 'bytes', 'sha256')} | {
                'frames': 44100, 'sample_rate_hz': 44100, 'channels': 2},
            'configuration': {'deadline_monotonic': 510., 'full_source': True},
            'coordinate_scope': {'musical_phase_qualified': False},
            'supervision': {'cleanup_complete': condition != 'cleanup_incomplete'}}
        a.publish(Path(result['result_path']), result)
        a.publish(destination / 'job-status.json', {'status': 'complete', 'cleanup_complete': True})
        observed['result'] = result
        if condition == 'source_replaced':
            replacement = tmp_path / 'same-byte-replacement.wav'
            replacement.write_bytes(source.read_bytes()); replacement.replace(source)
        return result
    monkeypatch.setattr(jobs, 'run_worker', transport)
    if condition == 'complete':
        result = normalize_render_source(original, root, context)
        assert result['encoded_source_reference'] == original
        assert result['canonical_source_reference']['frames'] == 44100
        assert result['coordinate_scope']['musical_phase_qualified'] is False
        a.verify(result['retained_dependencies'])
    elif condition == 'cancelled':
        with pytest.raises(WorkerCleanupError, match='supervisor cancellation'):
            normalize_render_source(original, root, context)
        assert calls == []
    elif condition in ('extended_grant', 'supervisor_replaced'):
        with pytest.raises(ValueError, match='execution context changed'):
            normalize_render_source(original, root, context)
        assert calls == []
    else:
        with pytest.raises(ValueError):
            normalize_render_source(original, root, context)
    if condition not in ('cancelled', 'extended_grant', 'supervisor_replaced'):
        assert len(calls) == 1
        path, output, kw = calls[0]
        assert path == source and output == root
        assert kw['module'] == 'djai.pcm_normalize_worker' and kw['result_name'] == 'normalized-pcm.json'
        assert kw['timeout_seconds'] == 500. and kw['memory_mib'] == 3072
        assert kw['parameters']['deadline_monotonic'] == 510. and kw['parameters']['cpu_threads'] == 2
        assert context.deadline == 600. and context.started == 0.
