import pytest
from djai.note_evaluation import evaluate_notes


def ref(start=0,end=1,midi=69):
    return {'start_seconds':start,'end_seconds':end,'continuous_midi':midi}


def est(start=0,end=1,hz=440):
    return {'start_seconds':start,'end_seconds':end,'frequency_hz':hz}


def test_duplicate_estimate_cannot_claim_two_matches():
    score=evaluate_notes([ref()],[est(),est()])
    assert score['onset_and_pitch']['tp']==1
    assert score['onset_and_pitch']['precision']==.5


def test_correct_pitch_onset_with_wrong_tail_only_passes_offset_free_metric():
    score=evaluate_notes([ref()],[est(end=.4)])
    assert score['onset_and_pitch']['f1']==1
    assert score['onset_pitch_and_offset']['f1']==0


def test_continuous_reference_pitch_is_not_rounded():
    score=evaluate_notes([ref(midi=69.6)],[est()])
    assert score['onset_and_pitch']['f1']==0


def test_polyphonic_simultaneous_notes_match_independently():
    score=evaluate_notes([ref(),ref(midi=81)],[est(hz=880),est()])
    assert score['onset_pitch_and_offset']['tp']==2


def test_empty_controls_are_not_fake_perfect_note_accuracy():
    score=evaluate_notes([],[])['onset_and_pitch']
    assert score['f1'] is None and score['negative_case_pass'] is True
    assert evaluate_notes([ref()],[])['onset_and_pitch']['recall']==0


def test_invalid_offset_rejected():
    with pytest.raises(ValueError):
        evaluate_notes([ref()],[est(end=-1)])
