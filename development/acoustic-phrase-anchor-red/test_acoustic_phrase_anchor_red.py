"""Model-free tests of the REAL vocal-phrase consumer, not an anchor implementation.

The two literal clocks/spans/scores reproduce observed case02/case05 geometry.
English placeholder words isolate temporal behavior; no reference timestamps,
lyrics, recordings or model inference are included. Binding fixture bytes are
explicitly not audio. Production waveform/origin validation stays elsewhere.
Only an opt-in may change the returned anchor; legacy behavior must remain.
"""
from copy import deepcopy
import hashlib
import inspect

import pytest

from djai import intro_selection as subject


RATE = 44100
POLICY = 'acoustic_phrase_start_v1'
FIXTURES = {
    'observed_case02': {
        'frames': 11036287,
        'voice': (992880, 1090530),
        'words': ((944622, 1006362, .8525171875953674),
                  (1006362, 1029294, .9972175359725952),
                  (1029294, 1084860, .9713303744792938)),
    },
    'observed_case05': {
        'frames': 8625750,
        'voice': (379260, 490140),
        'words': ((330750, 385434, .8771634697914124),
                  (385434, 397782, .929144561290741),
                  (397782, 425124, .9929760098457336)),
    },
}


def evidence(tmp_path, case='observed_case02'):
    literal = FIXTURES[case]
    path = tmp_path / 'unchanged-binding.fixture'
    path.write_bytes(b'controlled evidence binding bytes; NOT audio')
    words = [dict(start_frame=start, end_frame=end, score=score,
                  text=text, segment_text='one two three')
             for (start, end, score), text in zip(literal['words'], ('one', 'two', 'three'))]
    data = {
        'status': 'estimated', 'evidence_kind': 'corroborated_vocal_phrase',
        'sample_rate_hz': RATE, 'frames': literal['frames'], 'time_origin_seconds': 0,
        'vocals_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'method': 'controlled original-source evidence on unchanged native frame clock',
        'intervals': [dict(start_frame=literal['voice'][0], end_frame=literal['voice'][1])],
        'transcription': {'method': 'controlled unchanged original-script word estimates',
                          'coverage_start_frame': 0, 'coverage_end_frame': 120 * RATE,
                          'words': words},
    }
    return data, path, literal['frames']


def consume(data, path, frames, *, opt_in):
    # Before the API exists, exercise the existing REAL consumer. This makes
    # RED an observed timing refusal, rather than an unexpected-keyword error.
    # No implementation, result fabrication, monkeypatch, skip or xfail here.
    options = {}
    if opt_in and 'vocal_anchor_policy' in inspect.signature(subject._bound_vocal_phrase).parameters:
        options['vocal_anchor_policy'] = POLICY
    return subject._bound_vocal_phrase(data, path, frames, RATE, .5, **options)


@pytest.mark.parametrize('case', tuple(FIXTURES))
def test_opt_in_acoustic_anchor_from_early_span(tmp_path, case):
    data, path, frames = evidence(tmp_path, case)
    original = deepcopy(data)
    result = consume(data, path, frames, opt_in=True)
    assert 'vocal_anchor_policy' in inspect.signature(subject._bound_vocal_phrase).parameters
    assert result['onset_frame'] == FIXTURES[case]['voice'][0]
    assert result['evidence_kind'] == 'acoustic_phrase_anchor'
    assert result['onset_basis'] == 'independent_voice_onset_within_first_lexical_span'
    assert result['first_word'] == original['transcription']['words'][0]
    assert result['phrase_anchor_words'] == original['transcription']['words'][:3]
    assert result['minimum_first_word_score'] == .5
    assert result['lead_phrase_established'] is False
    assert result['earlier_voice_completeness']['quiet_or_undetected_voice_absence_established'] is False
    assert data == original


@pytest.mark.parametrize('case', tuple(FIXTURES))
def test_default_policy_retains_original_750ms_refusal(tmp_path, case):
    data, path, frames = evidence(tmp_path, case)
    original = deepcopy(data)
    with pytest.raises(ValueError, match='onset estimates disagree beyond the bounded timing tolerance'):
        consume(data, path, frames, opt_in=False)
    assert data == original


def test_existing_supported_default_word_anchor_is_unchanged(tmp_path):
    data, path, frames = evidence(tmp_path)
    data['intervals'][0]['start_frame'] = data['transcription']['words'][0]['start_frame']
    original = deepcopy(data)
    result = consume(data, path, frames, opt_in=False)
    assert result['onset_frame'] == original['transcription']['words'][0]['start_frame']
    assert result['evidence_kind'] == 'corroborated_vocal_phrase'
    assert result['onset_basis'] == 'corroborated_word_timestamp'
    assert result['onset_disagreement_bound_frames'] == round(.75 * RATE)
    assert result['first_word'] == original['transcription']['words'][0]
    assert data == original


def test_case06_voice_outside_first_span_still_refuses(tmp_path):
    data, path, frames = evidence(tmp_path)
    data['intervals'] = [{'start_frame': 862470, 'end_frame': 3376170}]
    data['transcription']['words'] = [
        {'start_frame': 817614, 'end_frame': 860832, 'score': .979466438293457,
         'text': 'one', 'segment_text': 'one two three'},
        {'start_frame': 860832, 'end_frame': 882882, 'score': .9709019064903259,
         'text': 'two', 'segment_text': 'one two three'},
        {'start_frame': 882882, 'end_frame': 895230, 'score': .966107964515686,
         'text': 'three', 'segment_text': 'one two three'},
    ]
    original = deepcopy(data)
    with pytest.raises(ValueError):
        consume(data, path, frames, opt_in=True)
    assert data == original


@pytest.mark.parametrize('defect', (
    'earlier_sustained', 'earlier_short_unknown', 'isolated_3s_then_6s_gap',
    'low_first_score', 'low_second_score', 'third_outside_voice',
    'overlapping_anchor_words', 'changed_binding_hash', 'changed_native_origin',
    'changed_native_rate', 'changed_native_frames', 'uncovered_opening',
))
def test_opt_in_adverse_evidence_is_not_repaired_by_later_words(tmp_path, defect):
    data, path, frames = evidence(tmp_path)
    words = data['transcription']['words']
    if defect == 'earlier_sustained':
        data['intervals'].insert(0, {'start_frame': RATE, 'end_frame': 2 * RATE})
    elif defect == 'earlier_short_unknown':
        data['intervals'].insert(0, {'start_frame': RATE, 'end_frame': RATE + 1000})
    elif defect == 'isolated_3s_then_6s_gap':
        start = words[0]['start_frame'] - 9 * RATE
        data['intervals'].insert(0, {'start_frame': start, 'end_frame': start + 3 * RATE})
    elif defect == 'low_first_score':
        words[0]['score'] = .05
    elif defect == 'low_second_score':
        words[1]['score'] = .49
    elif defect == 'third_outside_voice':
        words[2]['start_frame'] = 1090800
        words[2]['end_frame'] = 1095800
    elif defect == 'overlapping_anchor_words':
        words[1]['start_frame'] = words[0]['end_frame'] - 1
    elif defect == 'changed_binding_hash':
        data['vocals_sha256'] = '0' * 64
    elif defect == 'changed_native_origin':
        data['time_origin_seconds'] = 1
    elif defect == 'changed_native_rate':
        data['sample_rate_hz'] = 16000
    elif defect == 'changed_native_frames':
        data['frames'] -= 1
    elif defect == 'uncovered_opening':
        data['transcription']['coverage_start_frame'] = 1
    original = deepcopy(data)
    with pytest.raises(ValueError):
        consume(data, path, frames, opt_in=True)
    assert data == original
