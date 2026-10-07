import pytest
from djai.passages import compare_passages


def report(step, level):
    return {'source': {'duration_seconds': 10., 'sha256': 'a'*64}, 'analysis': {
        'rhythm': {'beats_seconds': [i*step for i in range(10)]},
        'timbre': {'frames': [{'time_seconds': i, 'rms_dbfs': level, 'low_band_ratio': .4} for i in range(10)]}}}


def test_tempo_direction_and_unknown_voice():
    result = compare_passages(report(.5,-20),report(.6,-18),first_start=0,first_end=5,second_start=0,second_end=5)
    assert result['second_tempo_multiplier_to_match_first'] == pytest.approx(1.2)
    assert result['both_have_vocal_evidence_score'] is None
    assert result['second_minus_first_level_db'] == 2
    with pytest.raises(ValueError):
        compare_passages(report(.5,-20),report(.6,-18),first_start=-1,first_end=5,second_start=0,second_end=5)
