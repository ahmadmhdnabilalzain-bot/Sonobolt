"""Small causal parser and genuine deferred-reference lifecycle tests."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sys

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('_jam_deferred_reference_fixture', HERE / 'reference_fixture.py')
q = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = q
spec.loader.exec_module(q)


def test_all_original_ordered_lines_map_without_text_or_blank_line_selection(tmp_path):
    api, descriptor, sources, geometry, _ = q.pure_case(tmp_path)
    result = api.admit_reference(descriptor, source_rows=sources, source_geometry=geometry)
    ref = result['reference']
    assert ref['schema_version'] == 'jam-alt-line-envelope-reference-v1'
    assert [row['source_sha256'] for row in ref['sources']] == [row['sha256'] for row in sources]
    assert ref['sources'][0]['lines'] == [
        {'line_id': 'fixture-out:line-000000', 'start_seconds': .5, 'end_seconds': 3.},
        {'line_id': 'fixture-out:line-000001', 'start_seconds': 3., 'end_seconds': 3.2},
        {'line_id': 'fixture-out:line-000002', 'start_seconds': 20., 'end_seconds': 20.5}]
    assert ref['sources'][1]['lines'] == [
        {'line_id': 'fixture-in:line-000000', 'start_seconds': 1., 'end_seconds': 39.}]
    def has_text_key(value):
        if isinstance(value, dict):
            return 'text' in value or any(has_text_key(child) for child in value.values())
        return isinstance(value, list) and any(has_text_key(child) for child in value)
    assert not has_text_key(result)
    assert not any(words in json.dumps(result) for words in (
        'invented first', 'invented last', 'invented incoming', 'not selected'))
    assert ref['scope'] == descriptor['scope'] and ref['scope']['unannotated_time'] == 'unknown'
    provenance = result['provenance']
    assert provenance['metadata_reference'] == descriptor['metadata_reference']
    assert provenance['descriptor_sha256'] == q.f.digest(descriptor)
    assert provenance['reference_sha256'] == q.f.digest(ref)
    assert provenance['mapping_policy'] == api.MAPPING_POLICY
    assert provenance['implementation_reference'] == q.f.identity(Path(api.__file__))
    assert [(row['source_id'], row['source_sha256'], row['duration_seconds'], row['line_count'])
            for row in provenance['source_mapping']] == [
                ('fixture-out', sources[0]['sha256'], 40., 3),
                ('fixture-in', sources[1]['sha256'], 40., 1)]


@pytest.mark.parametrize('damage', ['nonfinite', 'duplicate-publisher-row'])
def test_bound_publisher_buffer_semantics_reject_invalid_lines_or_duplicate_identity(tmp_path, damage):
    api, descriptor, sources, geometry, content = q.pure_case(tmp_path)
    if damage == 'nonfinite':
        content[0]['lines'][0]['start'] = float('nan')
    else:
        content.append(deepcopy(content[0]))
        descriptor['metadata_row_count'] += 1
    descriptor['metadata_reference'] = q.save_rows(Path(descriptor['metadata_reference']['path']), content)
    with pytest.raises(ValueError, match='finite|constant|duplicate|Duplicate|publisher'):
        api.admit_reference(descriptor, source_rows=sources, source_geometry=geometry)


@pytest.mark.parametrize('damage', ['source-sha', 'full-source-duration'])
def test_publisher_mapping_must_match_original_source_identity_and_full_clock(tmp_path, damage):
    api, descriptor, sources, geometry, _ = q.pure_case(tmp_path)
    if damage == 'source-sha':
        descriptor['sources'][0]['source_sha256'] = 'f' * 64
    else:
        geometry[0]['duration_seconds'] = 39.
    with pytest.raises(ValueError, match='source|Source|duration|clock|geometry'):
        api.admit_reference(descriptor, source_rows=sources, source_geometry=geometry)


def test_original_raw_metadata_hash_cannot_be_rebased_to_changed_bytes(tmp_path):
    api, descriptor, sources, geometry, _ = q.pure_case(tmp_path)
    path = Path(descriptor['metadata_reference']['path'])
    path.write_bytes(path.read_bytes() + b'\n')
    with pytest.raises(ValueError, match='metadata|identity|hash|changed'):
        api.admit_reference(descriptor, source_rows=sources, source_geometry=geometry)


def test_connected_original_jsonl_read_occurs_only_after_both_actual_frozen_predictions(tmp_path, monkeypatch):
    case, descriptor, _ = q.connected(tmp_path, monkeypatch)
    result = q.f.run(case, tmp_path)
    state = case[-1]
    assert len(state['analysis']) == len(state['render']) == 2
    assert result['status'] == 'complete_technical_diagnostic', result.get('error')
    assert state['raw_reads'] and set(state['raw_reads']) == {'after-two-frozen-predictions'}
    assert result['evaluated_transitions'] == 1 and set(result['scores']) == {'baseline', 'candidate'}
    provenance = result['reference_provenance']
    assert provenance['metadata_reference'] == descriptor['metadata_reference']
    assert provenance['descriptor_sha256'] == q.f.digest(descriptor)
    assert [(row['source_id'], row['line_count']) for row in provenance['source_mapping']] == [('fixture-out', 3), ('fixture-in', 1)]
    assert all(score['reference_scope']['unannotated_time'] == 'unknown' for score in result['scores'].values())
    assert json.loads(Path(result['summary_path']).read_bytes()) == result


@pytest.mark.parametrize('damage', ['raw-metadata', 'parser-code'])
def test_terminal_change_retracts_scores_after_genuine_deferred_admission(tmp_path, monkeypatch, damage):
    case, descriptor, private = q.connected(tmp_path, monkeypatch)
    state = case[-1]
    reached = []
    def change(path, value):
        assert state['raw_reads'] and len(state['render']) == 2
        assert set(value['scores']) == {'baseline', 'candidate'}
        assert value['reference_provenance']['metadata_reference'] == descriptor['metadata_reference']
        target = Path(descriptor['metadata_reference']['path']) if damage == 'raw-metadata' else private / 'publisher_reference.py'
        target.write_bytes(target.read_bytes() + b'\n')
        reached.append(damage)
    state['after_publication'] = change
    result = q.f.run(case, tmp_path)
    assert reached == [damage]
    assert result['status'] == 'failed' and result['evaluated_transitions'] == 0 and result['scores'] == {}
    assert json.loads(Path(result['summary_path']).read_bytes())['status'] == 'failed'


def test_original_derived_json_reference_route_remains_compatible(tmp_path, monkeypatch):
    case, _, _ = q.connected(tmp_path, monkeypatch, legacy=True)
    result = q.f.run(case, tmp_path)
    assert result['status'] == 'complete_technical_diagnostic' and result['evaluated_transitions'] == 1
    assert case[-1]['reference_open'] == 1 and case[-1]['raw_reads'] == []
    assert len(case[-1]['analysis']) == len(case[-1]['render']) == 2
