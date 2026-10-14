"""Model-free scope controls; no waveforms, inference, scores changed or words dropped."""
from copy import deepcopy
import importlib.util
from pathlib import Path

import pytest


@pytest.fixture
def subject(monkeypatch):
    path = Path(__file__).resolve().parents[1]/'src/djai/intro_selection.py'
    spec = importlib.util.spec_from_file_location('djai._vocal_phrase_scope_candidate', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'file_hash', lambda _: 'f'*64)
    return module


def evidence():
    rate = 8000
    def word(start, end, text, score=.85):
        return {'start_frame': round(start*rate), 'end_frame': round(end*rate),
                'text': text, 'score': score, 'language': 'en', 'segment_text': 'one two three'}
    return {'status': 'estimated', 'evidence_kind': 'corroborated_vocal_phrase', 'time_origin_seconds': 0,
            'sample_rate_hz': rate, 'frames': rate*130, 'vocals_sha256': 'f'*64,
            'method': 'frozen source clock control',
            'intervals': [{'start_frame': round(4.95*rate), 'end_frame': 8*rate}],
            'transcription': {'method': 'unchanged original-source ASR', 'coverage_start_frame': 0,
                              'coverage_end_frame': rate*120,
                              'words': [word(5., 5.3, 'one'), word(5.3, 5.5, 'two'),
                                        word(5.5, 5.7, 'three'), word(54., 54.68, 'later'),
                                        word(54.68, 55.38, 'phrase'), word(55.36, 56.06, 'tail')]}}


def call(subject, data):
    return subject._bound_vocal_phrase(data, Path('/owned/unchanged-vocals.wav'),
                                      data['frames'], data['sample_rate_hz'], .6)


def test_later_overlap_is_retained_without_invalidating_supported_earliest_phrase(subject):
    data = evidence()
    before = deepcopy(data)
    result = call(subject, data)
    assert data == before
    assert result['onset_frame'] == 5*8000
    assert result['first_word'] == data['transcription']['words'][0]
    assert result['phrase_anchor_words'] == data['transcription']['words'][:3]
    assert result['overlapping_word_spans'] == [{'previous_word_index': 4, 'word_index': 5,
                                                 'overlap_frames': 160}]
    assert result['word_span_validation_scope']['all_original_word_rows_preserved']
    assert result['minimum_first_word_score'] == .6
    assert result['onset_disagreement_bound_frames'] == .75*8000
    assert result['lead_phrase_established'] is False


def test_same_overlap_in_earliest_anchors_remains_refused(subject):
    data = evidence()
    data['transcription']['words'][1]['start_frame'] -= 160
    with pytest.raises(ValueError, match='first lexical phrase contains overlapping'):
        call(subject, data)


def test_later_word_cannot_reorder_before_earliest_phrase(subject):
    data = evidence()
    data['transcription']['words'][-1]['start_frame'] = 4*8000
    with pytest.raises(ValueError, match='ordered contained'):
        call(subject, data)


@pytest.mark.parametrize('mutation', ['zero_duration', 'negative_time', 'outside_coverage',
                                     'bool_score', 'nan_score', 'negative_score', 'empty_text'])
def test_malformed_later_row_still_refuses_entire_input(subject, mutation):
    data = evidence()
    row = data['transcription']['words'][-1]
    if mutation == 'zero_duration': row['end_frame'] = row['start_frame']
    elif mutation == 'negative_time': row['start_frame'] = -1
    elif mutation == 'outside_coverage': row['end_frame'] = data['frames']
    elif mutation == 'bool_score': row['score'] = True
    elif mutation == 'nan_score': row['score'] = float('nan')
    elif mutation == 'negative_score': row['score'] = -.01
    else: row['text'] = ' '
    with pytest.raises(ValueError, match='ordered contained'):
        call(subject, data)


@pytest.mark.parametrize('index', [0, 1, 2])
def test_uncertain_earliest_word_is_never_replaced_with_a_later_strong_word(subject, index):
    data = evidence()
    data['transcription']['words'][index]['score'] = .59
    with pytest.raises(ValueError, match='score minimum'):
        call(subject, data)


def test_earliest_word_without_voice_corroboration_is_not_skipped(subject):
    data = evidence()
    data['intervals'][0] = {'start_frame': 60*8000, 'end_frame': 63*8000}
    with pytest.raises(ValueError, match='earliest lexical word does not overlap'):
        call(subject, data)


def test_source_voice_and_word_onset_tolerance_is_unchanged(subject):
    data = evidence()
    data['transcription']['words'][0]['start_frame'] = 4*8000
    with pytest.raises(ValueError, match='onset estimates disagree'):
        call(subject, data)


def test_three_words_split_across_voice_intervals_are_not_newly_admitted(subject):
    data = evidence()
    data['intervals'] = [{'start_frame': round(4.95*8000), 'end_frame': round(5.35*8000)},
                         {'start_frame': round(5.4*8000), 'end_frame': 8*8000}]
    with pytest.raises(ValueError, match='first three lexical words do not share'):
        call(subject, data)
