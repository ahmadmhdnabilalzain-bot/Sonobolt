"""Fake decoder transport exercises real input binding; no audio quality claim."""
from copy import deepcopy
from pathlib import Path

import pytest


def setup(tmp_path, monkeypatch, count=2, condition=None):
    from djai.prepared_set import authority as a, intro_contract as C
    from djai.prepared_set import decoded_source
    from djai.mix_execution import ExecutionContext
    tracks = []
    for index in range(count):
        path = tmp_path / ('original-' + str(index) + '.mp3')
        path.write_bytes(b'explicit fake encoded fixture ' + str(index).encode())
        source = a.reference(path)
        tracks.append({'track_id': f'track-{index + 1:03d}', 'upload_index': index,
            'source_path': source['path'], 'source_bytes': source['bytes'], 'source_sha256': source['sha256'],
            'source_header': {'name': path.name, 'path': str(path), 'sample_rate_hz': 48000,
                              'channels': 1, 'duration_seconds': 2.}})
    request = {'request_schema_version': '1.0', 'status': 'prepared_requires_planning',
        'sample_rate_hz': 44100, 'target_frames': 75 * 44100, 'requested_duration_seconds': 75.,
        'render_duration_seconds': 75., 'all_uploaded_tracks_required': True, 'tracks': tracks,
        'instructions': {'text': 'switch after the second chorus', 'status': 'pending_interpretation'},
        'limits': {'maximum_tracks': 20, 'maximum_target_seconds': 1200,
                   'maximum_source_seconds': 1200, 'maximum_instruction_characters': 8192}}
    request['request_sha256'] = C._digest(request)
    a.publish(tmp_path / 'request.json', request)
    calls = []
    guards = []
    canonical_paths = []
    def supervisor():
        guards.append(None)
        if len(guards) == 1:
            if condition == 'customer_request_changed':
                request['instructions']['text'] = 'different request'
            elif condition == 'original_replaced':
                path = Path(tracks[0]['source_path'])
                retained = tmp_path / 'original-retained.mp3'
                path.rename(retained)
                path.write_bytes(retained.read_bytes())
            elif condition == 'supervisor_changed':
                context._supervisor_guard = lambda: None
            elif condition == 'launch_changed':
                context._launch['identity'] += 1
    context = ExecutionContext(started_monotonic=0., deadline_monotonic=600.,
        supervisor_guard=supervisor, clock=lambda: 10.)
    context._launch = {'identity': 1}
    def normalize(reference, folder, caller, **kw):
        assert caller is context
        calls.append((deepcopy(reference), folder, deepcopy(kw)))
        folder.mkdir()
        canonical = folder / 'render-source.wav'
        if condition == 'outside_owned_root':
            canonical = tmp_path / 'outside-render-source.wav'
        canonical.write_bytes(b'explicit fake normalizer PCM ' + str(len(calls)).encode())
        canonical_paths.append(canonical)
        canonical_owner = a.reference(canonical)
        physical = {key: canonical_owner[key] for key in ('path', 'bytes', 'sha256')}
        physical.update(frames=88200, sample_rate_hz=44100, channels=2)
        scope = {'musical_phase_qualified': False, 'native_frame_mapping': 'not_measured'}
        result = {'status': 'complete', 'source_sha256': reference['sha256'], 'source': reference['path'],
            'canonical': physical, 'configuration': {'full_source': True, 'cpu_threads': 2,
                'duration_truncation': False, 'padding_or_trim': False, 'deadline_monotonic': 130.},
            'coordinate_scope': scope, 'supervision': {'cleanup_complete': True}}
        result_owner = a.publish(folder / 'normalized-pcm.json', result)
        encoded = deepcopy(reference)
        if condition == 'wrong_encoded_source':
            encoded['sha256'] = 'f' * 64
        if condition == 'canonical_replaced' and len(calls) == 2:
            old = canonical_paths[0]
            retained = old.with_name('retained-original-pcm.wav')
            old.rename(retained)
            old.write_bytes(retained.read_bytes())
        retained = [a.prove(reference), canonical_owner, result_owner]
        if condition == 'result_owner_omitted':
            retained.pop()
        return {'encoded_source_reference': encoded, 'canonical_source_reference': physical,
            'normalization_result_reference': result_owner, 'coordinate_scope': scope,
            'retained_dependencies': retained}
    monkeypatch.setattr(decoded_source, 'normalize_render_source', normalize)
    return request, context, calls


@pytest.mark.parametrize('count', (2, 20), ids=('two', 'twenty'))
def test_private_derivation_preserves_complete_customer_request_and_remaining_obligations(tmp_path, monkeypatch, count):
    from djai.prepared_set.decoded_mix_inputs import prepare_decoded_mix_inputs
    from djai.prepared_set import authority as a, intro_contract as C
    request, context, calls = setup(tmp_path, monkeypatch, count)
    before = a.encoded(request)
    bound = prepare_decoded_mix_inputs(request, tmp_path / 'decoded', context)
    analysis = bound.analysis_request(request, context)
    assert a.encoded(request) == before
    assert len(calls) == count
    assert [call[2] for call in calls] == [
        {'remaining_operations': 2 * count - index, 'baseline_reserve_seconds': 10 * count}
        for index in range(count)]
    for old, new in zip(request['tracks'], analysis['tracks']):
        assert old['track_id'] == new['track_id'] and old['upload_index'] == new['upload_index']
        assert old['source_path'] != new['source_path'] and old['source_sha256'] != new['source_sha256']
        assert new['source_header']['sample_rate_hz'] == 44100 and new['source_header']['channels'] == 2
        assert new['source_header']['duration_seconds'] == 2.
    allowed = {'source_path', 'source_bytes', 'source_sha256', 'source_header'}
    assert all({k: v for k, v in old.items() if k not in allowed} ==
               {k: v for k, v in new.items() if k not in allowed}
               for old, new in zip(request['tracks'], analysis['tracks']))
    assert {k: v for k, v in request.items() if k not in ('tracks', 'request_sha256')} == \
           {k: v for k, v in analysis.items() if k not in ('tracks', 'request_sha256')}
    assert analysis['request_sha256'] == C._digest({k: v for k, v in analysis.items() if k != 'request_sha256'})
    snapshot = bound.snapshot(request, context)
    assert snapshot['customer_request_sha256'] == request['request_sha256']
    assert snapshot['canonical_request_sha256'] == analysis['request_sha256']
    assert snapshot['render_authorized'] is False and snapshot['frontend_origin_and_coverage_qualified'] is False
    assert snapshot['mixing_status'] == 'unsupported_pending_frontend_clock_qualification'
    assert snapshot['customer_request_reference']['path'] == str(tmp_path / 'request.json')
    assert [row['track_id'] for row in snapshot['sources']] == [row['track_id'] for row in request['tracks']]
    a.verify(snapshot['retained_dependencies'])
    analysis['instructions']['text'] = 'mutated returned copy'
    assert bound.analysis_request(request, context)['instructions'] == request['instructions']
    assert context.started == 0. and context.deadline == 600.


@pytest.mark.parametrize('condition', (
    'customer_request_changed', 'original_replaced', 'supervisor_changed', 'launch_changed',
    'outside_owned_root', 'wrong_encoded_source', 'canonical_replaced', 'result_owner_omitted',
))
def test_private_binding_rejects_changed_original_and_unowned_or_incomplete_derivatives(tmp_path, monkeypatch, condition):
    from djai.prepared_set.decoded_mix_inputs import prepare_decoded_mix_inputs
    request, context, calls = setup(tmp_path, monkeypatch, condition=condition)
    with pytest.raises(ValueError):
        prepare_decoded_mix_inputs(request, tmp_path / 'decoded', context)
    if condition in ('customer_request_changed', 'original_replaced', 'supervisor_changed', 'launch_changed'):
        assert calls == []
    elif condition == 'canonical_replaced':
        assert len(calls) == 2
    else:
        assert len(calls) == 1


def test_caller_cannot_construct_the_private_decoded_input_authority():
    from djai.prepared_set.decoded_mix_inputs import _DecodedMixInputs
    with pytest.raises(ValueError, match='original internal decoder factory'):
        _DecodedMixInputs(object(), {}, {}, [], [], None)


@pytest.mark.parametrize('owner', ('encoded', 'canonical'))
def test_bound_inputs_never_adopt_a_later_same_byte_owner(tmp_path, monkeypatch, owner):
    from djai.prepared_set.decoded_mix_inputs import prepare_decoded_mix_inputs
    request, context, calls = setup(tmp_path, monkeypatch)
    bound = prepare_decoded_mix_inputs(request, tmp_path / 'decoded', context)
    if owner == 'encoded':
        path = Path(request['tracks'][0]['source_path'])
    else:
        path = Path(bound.analysis_request(request, context)['tracks'][0]['source_path'])
    retained = path.with_name('retained-original-owner.bin')
    path.rename(retained)
    path.write_bytes(retained.read_bytes())
    with pytest.raises(ValueError):
        bound.snapshot(request, context)
    assert len(calls) == 2
