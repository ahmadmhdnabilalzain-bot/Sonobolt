"""Contradiction preservation and abstention controls for a diagnostic adapter."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location('first_voice_candidate', Path(__file__).with_name('first_vocal_acoustic.py'))
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)


@pytest.fixture
def inputs():
    source = {'source_sha256': 'a'*64, 'canonical_sha256': 'b'*64, 'sample_rate_hz': 44100,
              'time_origin_seconds': 0, 'origin_result_sha256': 'e'*64, 'coverage_frames': [0, 44100*60],
              'intervals': [{'start_frame': 44100*20, 'end_frame': 44100*24}, {'start_frame': 44100*30, 'end_frame': 44100*36}]}
    windows = [{'id': view, 'view': view, 'source_sha256': ('a' if view == 'original' else 'c')*64,
                'model_sha256': module.CHECKPOINT_SHA, 'sample_rate_hz': 44100, 'start_frame': 44100*15,
                'end_frame': 44100*25, 'native_pcm_sha256': 'f'*64, 'guard_receipt_sha256': 'd'*64,
                'target_class_raw_scores': {name: 0. for name in module.TARGET_CLASSES}}
               for view in ('original', 'separated_vocals')]
    return {'source_voice': source, 'classifier_windows': windows, 'asr_evidence': {'retained_words': []},
            'source_sha256': 'a'*64, 'canonical_sha256': 'b'*64, 'vocals_sha256': 'c'*64, 'sample_rate_hz': 44100, 'source_frames': 44100*90}


def test_missing_lyrics_does_not_discard_first_voice_proposal(inputs):
    observed = module.propose_first_vocal_acoustic(**inputs)
    assert observed['status'] == 'acoustic_candidate_unqualified'
    assert observed['first_voice_candidate']['start_frame'] == 44100*20
    assert not observed['lyric_recognition_required_for_proposal']
    assert not observed['cue_admissible'] and observed['release_decision'] == 'hold'


def test_zero_raw_scores_never_promote_to_acceptance(inputs):
    observed = module.propose_first_vocal_acoustic(**inputs)
    assert not observed['cue_admissible'] and observed['model_score_cutoff'] is None
    assert observed['professional_qualified'] is False


def test_later_transcription_does_not_skip_earlier_svd(inputs):
    word = {'start_frame': 44100*31, 'end_frame': 44100*32, 'score': .99, 'text': 'later'}
    inputs['asr_evidence'] = {'retained_words': [word], 'raw_words': [word], 'caption_exclusions': []}
    observed = module.propose_first_vocal_acoustic(**inputs)
    assert observed['candidate_seconds'] == 20
    assert any(row['kind'] == 'asr_has_no_retained_word_in_first_source_svd_interval' for row in observed['observations'])
    assert observed['preserved_asr_evidence'] == inputs['asr_evidence']


def test_low_first_word_score_is_preserved(inputs):
    first = {'start_frame': 44100*20+3, 'end_frame': 44100*21, 'score': .001, 'text': 'first'}
    later = {'start_frame': 44100*31, 'end_frame': 44100*32, 'score': .999, 'text': 'later'}
    inputs['asr_evidence']['retained_words'] = [first, later]
    observed = module.propose_first_vocal_acoustic(**inputs)
    assert observed['observations'][0]['word_evidence_unfiltered'] == first
    assert observed['word_score_cutoff'] is None and not observed['cue_admissible']


def test_earlier_word_contradiction_remains(inputs):
    inputs['asr_evidence']['retained_words'] = [{'start_frame': 44100*10, 'end_frame': 44100*11, 'text': 'earlier'}]
    observed = module.propose_first_vocal_acoustic(**inputs)
    assert any(row['kind'] == 'retained_asr_word_precedes_first_source_svd_interval' for row in observed['observations'])
    assert not observed['cue_admissible']


def test_missing_earlier_scan_cannot_claim_first_voice(inputs):
    inputs['source_voice']['coverage_frames'][0] = 1
    assert module.propose_first_vocal_acoustic(**inputs)['status'] == 'unsupported'


def test_unsorted_svd_intervals_refused_without_sorting_away_evidence(inputs):
    inputs['source_voice']['intervals'].reverse()
    observed = module.propose_first_vocal_acoustic(**inputs)
    assert observed['status'] == 'unsupported'
    assert observed['preserved_source_voice']['intervals'] == inputs['source_voice']['intervals']


def test_wrong_vocal_stem_identity_refused(inputs):
    inputs['classifier_windows'][1]['source_sha256'] = '1'*64
    assert module.propose_first_vocal_acoustic(**inputs)['status'] == 'unsupported'


def test_cross_view_frame_mismatch_refused(inputs):
    inputs['classifier_windows'][1]['end_frame'] -= 1
    assert module.propose_first_vocal_acoustic(**inputs)['status'] == 'unsupported'


def test_source_clock_change_refused(inputs):
    inputs['source_voice']['time_origin_seconds'] = .1
    assert module.propose_first_vocal_acoustic(**inputs)['status'] == 'unsupported'


@pytest.mark.parametrize('value', [float('nan'), True, -0.1, 1.1])
def test_invalid_raw_scores_refused(inputs, value):
    inputs['classifier_windows'][0]['target_class_raw_scores']['Speech'] = value
    assert module.propose_first_vocal_acoustic(**inputs)['status'] == 'unsupported'


def test_input_and_preserved_evidence_do_not_alias(inputs):
    before = deepcopy(inputs); observed = module.propose_first_vocal_acoustic(**inputs)
    observed['preserved_classifier_windows'][0]['target_class_raw_scores']['Speech'] = .95
    assert inputs == before
