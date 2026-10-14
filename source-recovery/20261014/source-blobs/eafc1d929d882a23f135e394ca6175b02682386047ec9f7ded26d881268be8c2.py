"""Reached genuine from_reports semantic/owner boundary; fake compile/execution.

These bookkeeping controls produce no models, analysis, audio or render. The
four unchanged connected PCM controls separately test the real execution path.
"""
from copy import deepcopy
from pathlib import Path

import pytest


@pytest.mark.parametrize('condition', (
    'unchanged_handoff', 'compiled_mutated', 'transport_mutated',
    'saved_map_owner_replaced', 'report_mutated', 'context_mutated', 'source_owner_replaced',
))
def test_reached_natural_transport_preserves_compiled_authority_and_rejects_mutation(tmp_path, monkeypatch, condition):
    import djai.prepared_set as prepared
    import djai.automatic_analysis as automatic
    import djai.contracts as contracts
    from djai.prepared_set import natural_producer, natural_contract, natural_execution
    from djai.prepared_set import authority as a, intro_contract as C
    from djai.mix_execution import ExecutionContext
    tracks = []
    reports = []
    map_references = []
    closures = []
    maps = tmp_path / 'maps'
    maps.mkdir()
    for index in range(2):
        source = tmp_path / ('controlled-original-' + str(index) + '.bin')
        source.write_bytes(b'Explicit bookkeeping fixture, not audio ' + str(index).encode())
        ref = a.reference(source)
        tracks.append({'track_id': f'track-{index + 1:03d}', 'upload_index': index,
            'source_path': ref['path'], 'source_bytes': ref['bytes'], 'source_sha256': ref['sha256']})
        report = {'source': {'path': ref['path'], 'sha256': ref['sha256'], 'duration_seconds': 2.},
                  'scope': 'controlled bookkeeping report; not analysis or musical evidence'}
        reports.append(report)
        map_references.append(a.publish(maps / (str(index) + '.json'), report))
        closures.append({'source_sha256': ref['sha256'], 'dependencies': []})
    request = {'tracks': tracks, 'target_frames': 75 * 44100,
               'instructions': {'text': ''}, 'scope': 'controlled bookkeeping request'}
    context = ExecutionContext(started_monotonic=0., deadline_monotonic=600.,
        supervisor_guard=lambda: None, clock=lambda: 10.)
    inputs_before = C._buffer([request, reports, map_references, closures])
    observed = {}
    execution_calls = []

    def validate(report):
        assert report['scope'].startswith('controlled bookkeeping report')
        assert report['source']['sha256'] in {track['source_sha256'] for track in tracks}
    def verify_closure(closure):
        assert set(closure) == {'source_sha256', 'dependencies'}
        assert closure['dependencies'] == []
        assert closure['source_sha256'] in {track['source_sha256'] for track in tracks}
    def observe(request_value, report_values, folder):
        assert request_value == request and report_values == reports
        return {'schema': 'natural-prepared-entry-evidence-v1',
                'purpose': 'natural_observation_and_independent_qualification'}
    def produce(*args, **kw):
        return observe(args[0], args[1], args[3])
    def compile_entry(request_value, report_values, source_observations):
        assert request_value is request and report_values is reports
        compiled = {'schema': 'controlled-compiled-bookkeeping-object-v1',
                    'status': 'planned_natural_contract',
                    'program': {'target_frames': request['target_frames'],
                                'scope': 'controlled compiler result; no musical admission'},
                    'retained_dependencies': []}
        observed['compiled'] = compiled
        observed['compiled_before'] = C._buffer(compiled)
        return compiled
    def replace_owner(path):
        retained = path.with_name('retained-owner-' + path.name)
        path.rename(retained)
        path.write_bytes(retained.read_bytes())
        assert path.read_bytes() == retained.read_bytes()
    def execute(request_value, report_values, closure_values, folder, caller, transport, *, guard, publish):
        execution_calls.append(transport)
        compiled = observed['compiled']
        assert transport is not compiled and transport['program'] is not compiled['program']
        assert C._buffer(compiled) == observed['compiled_before'] and 'map_references' not in compiled
        assert transport['map_references'] == map_references and transport['map_references'] is not map_references
        assert all(copy is not original for copy, original in zip(transport['map_references'], map_references))
        assert request_value is request and report_values is reports and closure_values is closures and caller is context
        if condition == 'compiled_mutated':
            compiled['program']['target_frames'] += 1
        elif condition == 'transport_mutated':
            transport['map_references'][0]['sha256'] = 'f' * 64
        elif condition == 'saved_map_owner_replaced':
            replace_owner(Path(map_references[0]['path']))
        elif condition == 'report_mutated':
            reports[0]['source']['duration_seconds'] += 1.
        elif condition == 'context_mutated':
            context._supervisor_guard = lambda: None
        elif condition == 'source_owner_replaced':
            replace_owner(Path(tracks[0]['source_path']))
        guard()
        return {'status': 'controlled_handoff_only', 'render_authorized': False}, None

    monkeypatch.setattr(contracts, 'validate_report', validate)
    monkeypatch.setattr(automatic, 'verify_dependency_closure', verify_closure)
    monkeypatch.setattr(prepared, 'observe_entry_evidence', observe)
    monkeypatch.setattr(natural_producer, 'produce', produce)
    monkeypatch.setattr(natural_contract, 'compile_natural_entry', compile_entry)
    monkeypatch.setattr(natural_execution, 'execute_from_reports', execute)
    if condition == 'unchanged_handoff':
        result, completion = prepared.from_reports(request, reports, map_references, closures,
            tmp_path / 'prepared', context)
        assert result == {'status': 'controlled_handoff_only', 'render_authorized': False} and completion is None
        assert C._buffer([request, reports, map_references, closures]) == inputs_before
        assert C._buffer(observed['compiled']) == observed['compiled_before']
        a.verify(map_references)
    else:
        with pytest.raises(ValueError) as raised:
            prepared.from_reports(request, reports, map_references, closures, tmp_path / 'prepared', context)
        expected = ('semantic authority changed' if condition in ('compiled_mutated', 'transport_mutated')
                    else 'inputs changed' if condition == 'report_mutated'
                    else 'grant/context changed' if condition == 'context_mutated'
                    else 'physical authority changed')
        assert expected in str(raised.value)
    assert len(execution_calls) == 1
    assert context.started == 0. and context.deadline == 600.
