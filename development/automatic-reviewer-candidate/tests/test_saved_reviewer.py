"""Frozen physical controls; synthetic fixtures are not expert musical labels."""
import hashlib
import importlib.util
from pathlib import Path
import subprocess

import numpy as np
import pytest
import soundfile as sf


@pytest.fixture(scope='module')
def reviewer():
    path = Path(__file__).resolve().parents[1]/'review_saved_audio.py'
    spec = importlib.util.spec_from_file_location('saved_review_candidate', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def audio(tmp_path):
    rate = 8000
    clock = np.arange(rate*12, dtype=np.float64)/rate
    tone = .025*np.sin(2*np.pi*997*clock)+.02*np.sin(2*np.pi*60*clock)
    canonical = np.column_stack((tone, tone*.8)).astype(np.float32)
    phrase = canonical[:rate*4]
    intro = np.concatenate((phrase, phrase))
    cue = rate*2
    full = np.concatenate((intro, canonical[cue:]))
    paths = {name: tmp_path/(name+'.wav') for name in ('full', 'intro', 'canonical')}
    for name, pcm in (('full', full), ('intro', intro), ('canonical', canonical)):
        sf.write(paths[name], pcm, rate, subtype='FLOAT')
    return {'paths': paths, 'pcm': {'full': full, 'intro': intro, 'canonical': canonical},
            'rate': rate, 'cue': cue, 'phrase': rate*4, 'final_bar': rate*7}


def _request(audio):
    paths = audio['paths']
    return dict(full=paths['full'], intro=paths['intro'], canonical=paths['canonical'],
                expected_file_sha256={name: hashlib.sha256(path.read_bytes()).hexdigest()
                                      for name, path in paths.items()},
                cue_source_frame=audio['cue'], phrase_frames=audio['phrase'],
                final_bar_start_frame=audio['final_bar'])


def _write(audio, name, pcm):
    sf.write(audio['paths'][name], pcm, audio['rate'], subtype='FLOAT')


def test_unchanged_control_has_no_hard_fail_but_is_not_professionally_approved(reviewer, audio):
    result = reviewer.review_saved_intro(**_request(audio))
    assert not result['hard_fail_reasons']
    assert result['status'] == 'uncertain' and result['release_decision'] == 'hold'
    assert result['professional_qualified'] is False
    assert result['musical_acceptance_claimed'] is False


@pytest.mark.parametrize('defect', ['inserted_gap', 'gain_jump', 'drum_shift'])
def test_actual_saved_body_corruption_is_hard_failure(reviewer, audio, defect):
    full = audio['pcm']['full'].copy()
    first = 9*audio['rate']
    last = first+audio['rate']//4
    if defect == 'inserted_gap':
        full[first:last] = 0
    elif defect == 'gain_jump':
        full[first:last] *= np.float32(10**(12/20))
    else:
        full[first:last] = np.roll(full[first:last], audio['rate']//20, axis=0)
    _write(audio, 'full', full)
    result = reviewer.review_saved_intro(**_request(audio))
    assert result['status'] == 'hard_fail'
    assert 'pcm_contract:post_cue_body_mismatch' in result['hard_fail_reasons']


@pytest.mark.parametrize('offset', [-8000, 8000])
def test_early_or_late_declared_cue_cannot_match_actual_saved_body(reviewer, audio, offset):
    request = _request(audio)
    request['cue_source_frame'] += offset
    result = reviewer.review_saved_intro(**request)
    assert result['status'] == 'hard_fail'
    assert 'pcm_contract:full_frame_count_mismatch' in result['hard_fail_reasons']


def test_matching_but_semantically_wrong_cue_still_has_no_musical_approval(reviewer, audio):
    shifted_cue = audio['cue']+audio['rate']
    _write(audio, 'full', np.concatenate((audio['pcm']['intro'], audio['pcm']['canonical'][shifted_cue:])))
    audio['cue'] = shifted_cue
    result = reviewer.review_saved_intro(**_request(audio))
    assert result['status'] == 'uncertain'
    assert 'first_vocal_cue' in result['uncertain_dimensions']
    assert result['release_decision'] == 'hold'


def test_different_first_and_second_phrase_is_rejected(reviewer, audio):
    intro = audio['pcm']['intro'].copy()
    intro[:audio['rate']] *= .5
    _write(audio, 'intro', intro)
    _write(audio, 'full', np.concatenate((intro, audio['pcm']['canonical'][audio['cue']:])))
    result = reviewer.review_saved_intro(**_request(audio))
    assert result['status'] == 'hard_fail'
    assert 'pcm_contract:repeat_phrase_mismatch' in result['hard_fail_reasons']


@pytest.mark.parametrize('dimension', ['voice_leakage', 'melody_abruptness', 'drum_identity_and_timing', 'codec_fidelity'])
def test_unqualified_acoustic_dimension_cannot_be_silently_cleared(reviewer, audio, dimension):
    result = reviewer.review_saved_intro(**_request(audio))
    assert dimension in result['uncertain_dimensions']
    assert result['release_decision'] == 'hold'


def test_loud_handoff_with_intact_body_is_rejected_by_actual_meter(reviewer, audio):
    intro = audio['pcm']['intro']*.125
    _write(audio, 'intro', intro)
    _write(audio, 'full', np.concatenate((intro, audio['pcm']['canonical'][audio['cue']:])))
    result = reviewer.review_saved_intro(**_request(audio))
    assert result['status'] == 'hard_fail'
    assert 'saved_handoff_level_step_policy_violation' in result['hard_fail_reasons']


def test_exact_uniform_body_gain_retains_original_identity_distinction(reviewer, audio):
    for name in ('full', 'intro'):
        _write(audio, name, (audio['pcm'][name].astype(np.float64)*.5).astype(np.float32))
    request = _request(audio)
    request['body_gain_linear'] = .5
    result = reviewer.review_saved_intro(**request)
    assert not result['hard_fail_reasons']
    evidence = result['evidence']['independent_pcm_audit']['evidence']
    assert evidence['body_uniform_gain_equivalence']
    assert not evidence['post_cue_float32_pcm_identity']


def test_wrong_saved_file_hash_is_rejected_before_model_opinion(reviewer, audio):
    request = _request(audio)
    request['expected_file_sha256']['full'] = '0'*64
    result = reviewer.review_saved_intro(**request)
    assert result['status'] == 'hard_fail'
    assert 'saved_audio_identity_mismatch' in result['hard_fail_reasons']


def test_high_pq_on_correct_actual_clip_has_no_release_authority(reviewer, audio):
    request = _request(audio)
    clip = audio['pcm']['full'][:audio['rate']]
    request['diagnostic_receipt'] = {'status': 'diagnostic_scored',
        'source_sha256': request['expected_file_sha256']['full'],
        'model_sha256': reviewer.MODEL_SHA256, 'professional_qualified': False,
        'segments': [{'id': 'opaque', 'source_start_frame': 0, 'source_end_frame': audio['rate'],
                      'native_pcm_sha256': hashlib.sha256(np.ascontiguousarray(clip).tobytes()).hexdigest(),
                      'scores': {name: 9. for name in ('CE', 'CU', 'PC', 'PQ')}}]}
    result = reviewer.review_saved_intro(**request)
    assert result['status'] == 'uncertain' and result['release_decision'] == 'hold'
    assert result['evidence']['diagnostic_model_observations'][0]['decision_authority'] is False


def test_model_report_for_other_audio_is_not_admitted(reviewer, audio):
    request = _request(audio)
    request['diagnostic_receipt'] = {'status': 'diagnostic_scored', 'source_sha256': '0'*64,
                                   'model_sha256': reviewer.MODEL_SHA256,
                                   'professional_qualified': False, 'segments': []}
    result = reviewer.review_saved_intro(**request)
    assert result['status'] == 'hard_fail'
    assert 'review_input_or_provenance_failure' in result['hard_fail_reasons']


def test_prior_human_accepted_song_is_not_a_request_override(reviewer, audio):
    with pytest.raises(TypeError):
        reviewer.review_saved_intro(**_request(audio), human_accepted_reference=True)


def test_actual_encoded_delivery_can_pass_technical_gates_without_musical_approval(reviewer, audio):
    from djai.audio import executable, _hidden
    mp3 = audio['paths']['full'].with_suffix('.mp3')
    process = subprocess.run([executable('ffmpeg'), '-nostdin', '-hide_banner', '-v', 'error',
                              '-xerror', '-protocol_whitelist', 'file,pipe', '-i', str(audio['paths']['full']),
                              '-map', '0:a:0', '-vn', '-map_metadata', '-1', '-c:a', 'libmp3lame',
                              '-b:a', '32k', '-n', str(mp3)], capture_output=True, timeout=30, **_hidden())
    assert process.returncode == 0
    request = _request(audio)
    request['encoded_path'] = mp3
    request['expected_file_sha256']['encoded'] = hashlib.sha256(mp3.read_bytes()).hexdigest()
    result = reviewer.review_saved_intro(**request)
    assert result['technical_classification'] == 'technical_pass'
    assert result['technical_contract_passed']
    assert result['evidence']['fresh_encoded_levels']['true_peak_dbfs'] <= -1.15
    assert result['status'] == 'uncertain' and result['release_decision'] == 'hold'
    assert 'codec_fidelity' in result['uncertain_dimensions']


def test_actual_hot_source_peak_is_rejected_with_otherwise_exact_pcm(reviewer, audio):
    for name, pcm in audio['pcm'].items():
        _write(audio, name, pcm*20)
    result = reviewer.review_saved_intro(**_request(audio))
    assert result['status'] == 'hard_fail'
    assert 'saved_wav_peak_policy_violation' in result['hard_fail_reasons']
