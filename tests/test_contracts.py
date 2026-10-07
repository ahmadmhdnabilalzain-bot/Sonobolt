import pytest
from djai.contracts import AdapterEvidence, timestamps


def test_timestamp_contract_rejects_bad_order_and_nan():
    for points in ([1, 1], [2, 1], [float('nan')], [-1], [11], [True]):
        with pytest.raises(ValueError):
            timestamps(points, 10, 'test')
    assert timestamps([0, 1, 10], 10, 'test') == [0, 1, 10]


def test_provenance_cannot_call_heuristic_a_probability():
    evidence = AdapterEvidence('rhythm', 'test', '1', 'estimated', 'a'*64, 10, 22050,
                               'uncalibrated_heuristic', {})
    assert evidence.to_dict()['time_origin_seconds'] == 0
    with pytest.raises(ValueError):
        AdapterEvidence('rhythm', 'test', '1', 'estimated', 'a'*64, 10, 22050,
                        'guaranteed_correct', {}).to_dict()
