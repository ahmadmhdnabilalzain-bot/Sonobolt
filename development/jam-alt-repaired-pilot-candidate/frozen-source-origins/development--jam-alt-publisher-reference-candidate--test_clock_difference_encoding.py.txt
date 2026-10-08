"""Original preparation subtraction encoding, with no duration epsilon."""
import importlib.util
from pathlib import Path
import sys

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('_jam_clock_encoding_fixture', HERE / 'test_clock_quantization.py')
c = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = c
spec.loader.exec_module(c)


def direct_difference_case(tmp_path):
    api, descriptor, sources, geometry, _ = c.q.pure_case(tmp_path)
    path, prepared = c.clock_evidence(tmp_path, descriptor, sources, geometry, c.PUBLISHED_CLOCKS)
    for item in prepared['items']:
        value = item['canonical']
        value['decoded_minus_container_seconds'] = value['decoded_duration_seconds'] - value['container_header']['duration_seconds']
    assert [item['canonical']['decoded_minus_container_seconds'] for item in prepared['items']] == [
        1.1999999998124622e-05, 3.000000000952241e-05]
    descriptor['clock_metadata_reference'] = c.q.f.write(path, prepared)
    return api, descriptor, sources, geometry, path, prepared


def test_original_unrounded_subtraction_encoding_preserves_exact_source_frame_proof(tmp_path):
    api, descriptor, sources, geometry, path, prepared = direct_difference_case(tmp_path)
    result = api.admit_reference(descriptor, source_rows=sources, source_geometry=geometry)
    assert result['provenance']['clock_metadata_reference'] == c.q.f.identity(path)
    for row, item, numbers in zip(result['provenance']['source_clocks'], prepared['items'], c.PUBLISHED_CLOCKS):
        native, rate, inferred, retained, frames = numbers
        assert row['source_sha256'] == item['original']['sha256']
        assert row['analysis_duration_seconds'] == native and row['analysis_sample_rate_hz'] == rate
        assert row['inferred_native_frames'] == inferred and row['retained_frames'] == frames
        assert row['retained_duration_seconds'] == retained
        assert row['unknown_tail'] == {'start_seconds': native, 'end_seconds': retained, 'status': 'unknown'}


def test_unrelated_nearby_recorded_difference_is_not_accepted_by_numeric_tolerance(tmp_path):
    api, descriptor, sources, geometry, path, prepared = direct_difference_case(tmp_path)
    prepared['items'][0]['canonical']['decoded_minus_container_seconds'] += 1e-10
    descriptor['clock_metadata_reference'] = c.q.f.write(path, prepared)
    assert prepared['items'][0]['canonical']['decoded_minus_container_seconds'] not in (
        c.PUBLISHED_CLOCKS[0][3] - c.PUBLISHED_CLOCKS[0][0],
        round(c.PUBLISHED_CLOCKS[0][3] - c.PUBLISHED_CLOCKS[0][0], 6))
    with pytest.raises(ValueError, match='clock|frame|quantization|difference'):
        api.admit_reference(descriptor, source_rows=sources, source_geometry=geometry)
