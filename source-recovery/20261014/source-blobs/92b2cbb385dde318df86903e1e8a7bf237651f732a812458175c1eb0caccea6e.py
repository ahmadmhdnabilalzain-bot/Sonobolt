"""Independent saved-WAV contracts, with hand-built audio fixtures."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf


def subject():
    path = Path(__file__).parents[1]/'audit.py'
    assert path.is_file(), 'Independent saved-WAV checker is missing.'
    spec = importlib.util.spec_from_file_location('independent_intro_audit',path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fixtures(tmp_path, *, silent_body=False):
    # 4 bars of100 frames; drum hits occur offbeat, on unequal internal offsets.
    phrase = np.zeros((400,2),dtype=np.float32)
    phrase[[3,29,112,188,277,310,391]] = [.2,-.1]
    intro = np.concatenate((phrase,phrase))
    intro[700:] *= np.linspace(1,0,100,dtype=np.float32)[:,None]
    original = np.linspace(-.3,.3,2000,dtype=np.float32).reshape(1000,2)
    if silent_body:
        original[23:] = 0
    intro[777:] += original[:23]
    full = np.concatenate((intro,original[23:]))
    paths = [tmp_path/name for name in ('full.wav','intro.wav','canonical.wav')]
    for path,pcm in zip(paths,(full,intro,original)):
        sf.write(path,pcm,8000,subtype='FLOAT')
    return paths,(full,intro,original)


@pytest.mark.parametrize('silent',[False,True])
def test_exact_saved_prefix_and_body_pass_even_when_original_is_sparse(tmp_path,silent):
    api = subject()
    paths,_ = fixtures(tmp_path,silent_body=silent)
    result = api.audit_intro(*paths,23,400,700)
    assert result['technical_contract_passed'] is True
    assert result['reasons'] == []
    assert result['professional_qualified'] is False
    assert result['voice_absence_established'] is False
    assert result['evidence']['post_cue_float32_pcm_identity'] is True
    assert result['evidence']['intro_matches_full_prefix'] is True
    assert result['evidence']['repeated_pre_effect_pcm_identity'] is True
    assert result['evidence']['source_body_pcm_sha256'] == result['evidence']['saved_body_pcm_sha256']
    assert result['evidence']['full_frames'] == 1777
    assert set(result['evidence']['boundaries']) == {'repeat_seam','cue'}
    assert result['evidence']['boundaries']['cue']['frame'] == 800


@pytest.mark.parametrize('damage,reason',[
    ('gap','full_frame_count_mismatch'),('wrong_body','post_cue_body_mismatch'),
    ('intro','intro_prefix_mismatch'),('repeat','repeat_phrase_mismatch'),
    ('nonfinite','nonfinite_pcm'),('rate','sample_rate_mismatch')])
def test_actual_saved_audio_defects_fail_without_artistic_inference(tmp_path,damage,reason):
    api = subject()
    paths,(full,intro,original) = fixtures(tmp_path)
    rate = 8000
    if damage == 'gap':
        full = np.concatenate((full[:800],np.zeros((10,2),dtype=np.float32),full[800:]))
    elif damage == 'wrong_body':
        full[840,0] += .01
    elif damage == 'intro':
        intro[80,1] += .01
    elif damage == 'repeat':
        intro[405,0] += .01
        full[:800] = intro
    elif damage == 'nonfinite':
        original[900,0] = np.nan
    else:
        rate = 16000
    for path,pcm in zip(paths,(full,intro,original)):
        sf.write(path,pcm,rate if path==paths[1] else 8000,subtype='FLOAT')
    result = api.audit_intro(*paths,23,400,700)
    assert result['technical_contract_passed'] is False
    assert reason in result['reasons']
    assert result['professional_qualified'] is False


@pytest.mark.parametrize('cue',[True,-1,1000,1.5,float('nan')])
def test_invalid_source_cue_never_passes(tmp_path,cue):
    api = subject()
    paths,_ = fixtures(tmp_path)
    result = api.audit_intro(*paths,cue,400,700)
    assert result['technical_contract_passed'] is False
    assert 'invalid_source_cue' in result['reasons']


def test_antiphase_boundary_has_nonzero_channel_energy(tmp_path):
    api = subject()
    paths,(full,intro,original) = fixtures(tmp_path)
    intro[:700] = [.1,-.1]
    full[:800] = intro
    sf.write(paths[0],full,8000,subtype='FLOAT')
    sf.write(paths[1],intro,8000,subtype='FLOAT')
    result = api.audit_intro(*paths,23,400,700)
    seam = result['evidence']['boundaries']['repeat_seam']
    assert seam['left_rms_dbfs'] == pytest.approx(-20,abs=1e-5)
    assert seam['right_rms_dbfs'] > -25


def test_inputs_unchanged_after_review(tmp_path):
    api = subject()
    paths,_ = fixtures(tmp_path)
    before = [p.read_bytes() for p in paths]
    api.audit_intro(*paths,23,400,700)
    assert [p.read_bytes() for p in paths] == before
