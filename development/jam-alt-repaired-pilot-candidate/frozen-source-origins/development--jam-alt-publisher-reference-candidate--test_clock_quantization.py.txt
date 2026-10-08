"""Same-source clock evidence, not a global duration epsilon or audio proof.

The pure examples reproduce published clock scalars in invented metadata. Only
the connected examples use the fixture's actual 40 s / 8 kHz WAV header clock.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sys

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('_jam_clock_reference_fixture', HERE / 'reference_fixture.py')
q = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = q
spec.loader.exec_module(q)

# Independent published preparation scalars; native frame numbers are inferred
# integer witnesses, not fields observed by the current production decoder.
PUBLISHED_CLOCKS = [
    (216.555238, 44100, 9550086, 216.55525, 3464884),
    (233.63322, 44100, 10303225, 233.63325, 3738132),
]
EXACT_FIXTURE_CLOCKS = [(40., 8000, 320000, 40., 640000)] * 2


def clock_evidence(tmp_path, descriptor, sources, geometry, clocks):
    prepared = {'items': []}
    for source, mapping, clock, numbers in zip(sources, descriptor['sources'], geometry, clocks):
        native, rate, inferred, retained, retained_frames = numbers
        assert round(inferred / rate, 6) == native
        assert (inferred * 16000 + rate - 1) // rate == retained_frames
        assert retained_frames / 16000 == retained
        mapping['duration_seconds'] = retained
        clock.update(duration_seconds=native, sample_rate_hz=rate)
        prepared['items'].append({'original': deepcopy(source), 'audio_duration_seconds': retained,
            'canonical': {'original': deepcopy(source),
                'container_header': {'sample_rate_hz': rate, 'duration_seconds': native},
                'canonical_frames': retained_frames, 'canonical_sample_rate_hz': 16000,
                'decoded_duration_seconds': retained,
                'decoded_minus_container_seconds': round(retained - native, 6)}})
    path = tmp_path / 'prepared-clock.json'
    descriptor['clock_metadata_reference'] = q.f.write(path, prepared)
    return path, prepared


def test_published_quantization_keeps_both_clocks_original_lines_and_unknown_tail(tmp_path):
    api, descriptor, sources, geometry, content = q.pure_case(tmp_path)
    clock_path, _ = clock_evidence(tmp_path, descriptor, sources, geometry, PUBLISHED_CLOCKS)
    original = deepcopy((descriptor, sources, geometry, content))
    result = api.admit_reference(descriptor, source_rows=sources, source_geometry=geometry)
    assert (descriptor, sources, geometry, content) == original
    assert result['provenance']['clock_metadata_reference'] == q.f.identity(clock_path)
    for index, (row, numbers) in enumerate(zip(result['provenance']['source_clocks'], PUBLISHED_CLOCKS)):
        native, rate, inferred, retained, retained_frames = numbers
        assert row['source_sha256'] == sources[index]['sha256']
        assert (row['analysis_duration_seconds'], row['analysis_sample_rate_hz']) == (native, rate)
        assert (row['retained_duration_seconds'], row['retained_frames'], row['retained_sample_rate_hz']) == (retained, retained_frames, 16000)
        assert row['inferred_native_frames'] == inferred
        assert row['frame_evidence'] == 'inferred_from_rounded_clock_not_decoder_observed'
        assert row['unknown_tail'] == {'start_seconds': native, 'end_seconds': retained, 'status': 'unknown'}
        source = result['reference']['sources'][index]
        assert source['duration_seconds'] == retained
        assert [(line['start_seconds'], line['end_seconds']) for line in source['lines']] == [
            (line['start'], line['end']) for line in content[index]['lines']]
    assert result['reference']['scope']['unannotated_time'] == 'unknown'


def test_close_duration_without_bound_same_source_preparation_is_not_admitted(tmp_path):
    api, descriptor, sources, geometry, _ = q.pure_case(tmp_path)
    for mapping, clock, numbers in zip(descriptor['sources'], geometry, PUBLISHED_CLOCKS):
        mapping['duration_seconds'] = numbers[3]
        clock.update(duration_seconds=numbers[0], sample_rate_hz=numbers[1])
    with pytest.raises(ValueError, match='clock|duration|geometry|quantization'):
        api.admit_reference(descriptor, source_rows=sources, source_geometry=geometry)


def test_material_one_second_shift_is_not_quantization_even_with_reissued_metadata(tmp_path):
    api, descriptor, sources, geometry, _ = q.pure_case(tmp_path)
    path, prepared = clock_evidence(tmp_path, descriptor, sources, geometry, PUBLISHED_CLOCKS)
    descriptor['sources'][0]['duration_seconds'] += 1.
    item = prepared['items'][0]
    item['audio_duration_seconds'] += 1.
    item['canonical']['decoded_duration_seconds'] += 1.
    item['canonical']['canonical_frames'] += 16000
    item['canonical']['decoded_minus_container_seconds'] += 1.
    descriptor['clock_metadata_reference'] = q.f.write(path, prepared)
    with pytest.raises(ValueError, match='clock|duration|geometry|quantization'):
        api.admit_reference(descriptor, source_rows=sources, source_geometry=geometry)


@pytest.mark.parametrize('damage', ['other-source', 'retained-frame-count', 'stale-byte-identity'])
def test_explicit_clock_authority_is_verified_even_when_report_durations_equal(tmp_path, damage):
    api, descriptor, sources, geometry, _ = q.pure_case(tmp_path)
    path, prepared = clock_evidence(tmp_path, descriptor, sources, geometry, EXACT_FIXTURE_CLOCKS)
    if damage == 'other-source':
        prepared['items'][0]['canonical']['original']['sha256'] = 'f' * 64
        descriptor['clock_metadata_reference'] = q.f.write(path, prepared)
    elif damage == 'retained-frame-count':
        prepared['items'][0]['canonical']['canonical_frames'] += 1
        descriptor['clock_metadata_reference'] = q.f.write(path, prepared)
    else:
        path.write_bytes(path.read_bytes() + b'\n')
    assert all(mapping['duration_seconds'] == clock['duration_seconds'] == 40.
               for mapping, clock in zip(descriptor['sources'], geometry))
    with pytest.raises(ValueError, match='source|clock|frame|identity|metadata|quantization'):
        api.admit_reference(descriptor, source_rows=sources, source_geometry=geometry)


def connected_clock_case(tmp_path, monkeypatch):
    case, descriptor, _ = q.connected(tmp_path, monkeypatch)
    module, protocol, context, adapters, reader, state = case
    geometry = [{'source_sha256': row['sha256']} for row in protocol['source_rows']]
    path, _ = clock_evidence(tmp_path, descriptor, protocol['source_rows'], geometry, EXACT_FIXTURE_CLOCKS)
    protocol['reference'] = deepcopy(descriptor)
    real_baseline = adapters.baseline
    def baseline(*args, **kwargs):
        report = real_baseline(*args, **kwargs)
        report['source']['sample_rate_hz'] = 8000  # actual owned WAV header
        return report
    monkeypatch.setattr(adapters, 'baseline', baseline)
    state['clock_reads'] = []
    real_open = Path.open
    def open_clock(candidate, *args, **kwargs):
        mode = args[0] if args else kwargs.get('mode', 'r')
        if candidate == path and 'r' in mode:
            assert len(state['analysis']) == len(state['render']) == 2
            for label in ('baseline', 'candidate'):
                saved = tmp_path / 'diagnostic' / 'predictions' / (label + '.json')
                value = json.loads(saved.read_bytes())
                assert value['plan_sha256'] == q.f.digest(value['plan'])
                assert value['rendered']['output_sha256'] == q.f.identity(value['rendered']['path'])['sha256']
            state['clock_reads'].append('after-two-frozen-predictions')
        return real_open(candidate, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', open_clock)
    return case, descriptor, path


def test_connected_clock_evidence_is_deferred_and_actual_saved_report_rate_is_retained(tmp_path, monkeypatch):
    case, descriptor, path = connected_clock_case(tmp_path, monkeypatch)
    result = q.f.run(case, tmp_path)
    assert result['status'] == 'complete_technical_diagnostic', result.get('error')
    assert case[-1]['clock_reads'] and set(case[-1]['clock_reads']) == {'after-two-frozen-predictions'}
    provenance = result['reference_provenance']
    assert provenance['clock_metadata_reference'] == descriptor['clock_metadata_reference'] == q.f.identity(path)
    assert [(row['analysis_duration_seconds'], row['analysis_sample_rate_hz'])
            for row in provenance['source_clocks']] == [(40., 8000), (40., 8000)]
    assert json.loads(Path(result['summary_path']).read_bytes()) == result


def test_terminal_clock_metadata_change_retracts_scores_after_two_genuine_renders(tmp_path, monkeypatch):
    case, descriptor, path = connected_clock_case(tmp_path, monkeypatch)
    state = case[-1]
    reached = []
    def change(summary_path, value):
        assert len(state['analysis']) == len(state['render']) == 2
        assert set(value['scores']) == {'baseline', 'candidate'}
        assert value['reference_provenance']['descriptor_sha256'] == q.f.digest(descriptor)
        assert q.f.identity(path) == descriptor['clock_metadata_reference']
        path.write_bytes(path.read_bytes() + b'\n')
        reached.append('terminal-clock-metadata-change')
    state['after_publication'] = change
    result = q.f.run(case, tmp_path)
    assert reached == ['terminal-clock-metadata-change']
    assert result['status'] == 'failed' and result['evaluated_transitions'] == 0 and result['scores'] == {}
    assert json.loads(Path(result['summary_path']).read_bytes())['status'] == 'failed'
