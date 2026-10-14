"""Independent saved-output controls; hand-built PCM, no production renderer."""
import hashlib
import importlib.util
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf


def observer():
    path = Path(__file__).resolve().parents[1] / 'independent_audit.py'
    spec = importlib.util.spec_from_file_location('independent_uniform_gain_observer', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def packet(tmp_path, gain=1.):
    phrase = np.zeros((400, 2), dtype=np.float32)
    phrase[[3, 29, 112, 188, 277, 310, 391]] = [.2, -.1]
    prefix = np.concatenate((phrase, phrase))
    prefix[700:] *= np.linspace(1, 0, 100, dtype=np.float32)[:, None]
    canonical = np.linspace(-.3, .3, 40000, dtype=np.float32).reshape(20000, 2)
    prefix = (prefix.astype(np.float64) * gain).astype(np.float32)
    body = (canonical[23:].astype(np.float64) * gain).astype(np.float32)
    full = np.concatenate((prefix, body))
    paths = [tmp_path / name for name in ('full.wav', 'intro.wav', 'canonical.wav')]
    for path, pcm in zip(paths, (full, prefix, canonical)):
        sf.write(path, pcm, 8000, subtype='FLOAT')
    return paths, full, prefix, canonical


def test_default_preserves_original_identity_and_existing_geometry(tmp_path):
    paths, _, _, _ = packet(tmp_path)
    result = observer().audit_intro(*paths, 23, 400, 700)
    assert result['technical_contract_passed'] is True
    assert result['evidence']['post_cue_float32_pcm_identity'] is True
    assert result['evidence']['body_uniform_gain_equivalence'] is True
    assert result['evidence']['body_gain_linear'] == 1
    assert result['evidence']['source_body_pcm_sha256'] == result['evidence']['saved_body_pcm_sha256']
    assert result['evidence']['intro_matches_full_prefix'] is True
    assert result['evidence']['repeated_pre_effect_pcm_identity'] is True
    assert result['professional_qualified'] is False


def test_one_declared_attenuation_passes_with_honest_distinct_body_hashes(tmp_path):
    paths, _, _, canonical = packet(tmp_path, .67)
    before = [path.read_bytes() for path in paths]
    result = observer().audit_intro(*paths, 23, 400, 700, body_gain_linear=.67)
    assert result['technical_contract_passed'] is True
    evidence = result['evidence']
    assert evidence['post_cue_float32_pcm_identity'] is False
    assert evidence['body_uniform_gain_equivalence'] is True
    assert evidence['source_body_pcm_sha256'] == hashlib.sha256(canonical[23:].astype('<f4').tobytes()).hexdigest()
    assert evidence['expected_gained_body_pcm_sha256'] == evidence['saved_body_pcm_sha256']
    assert evidence['source_body_pcm_sha256'] != evidence['saved_body_pcm_sha256']
    assert [path.read_bytes() for path in paths] == before


@pytest.mark.parametrize('defect', ['wrong_gain', 'wrong_offset', 'one_byte', 'right_channel_gain'])
def test_gain_does_not_hide_wrong_gain_offset_or_single_byte_change(tmp_path, defect):
    paths, full, _, canonical = packet(tmp_path, .67)
    declared = .68 if defect == 'wrong_gain' else .67
    if defect == 'wrong_offset':
        full[800:] = (canonical[22:-1].astype(np.float64) * .67).astype(np.float32)
    elif defect == 'one_byte':
        # Toggle one low byte inside a finite nonzero FLOAT32 body sample.
        full.view(np.uint8).reshape(-1, 8)[900, 0] ^= 1
    elif defect == 'right_channel_gain':
        full[800:, 1] = (canonical[23:, 1].astype(np.float64) * .65).astype(np.float32)
    sf.write(paths[0], full, 8000, subtype='FLOAT')
    result = observer().audit_intro(*paths, 23, 400, 700, body_gain_linear=declared)
    assert result['technical_contract_passed'] is False
    assert 'post_cue_body_mismatch' in result['reasons']


@pytest.mark.parametrize('gain', [True, False, 0, -1, 1.001, float('nan'), float('inf'), '.67', np.float64(.67)])
def test_gain_requires_a_finite_typed_nonboosting_scalar(tmp_path, gain):
    paths, _, _, _ = packet(tmp_path)
    result = observer().audit_intro(*paths, 23, 400, 700, body_gain_linear=gain)
    assert result['technical_contract_passed'] is False
    assert 'invalid_body_gain' in result['reasons']


@pytest.mark.parametrize('defect, reason', [('gap', 'full_frame_count_mismatch'),
    ('repeat', 'repeat_phrase_mismatch'), ('prefix', 'intro_prefix_mismatch')])
def test_uniform_gain_preserves_existing_gap_repeat_and_prefix_gates(tmp_path, defect, reason):
    paths, full, prefix, _ = packet(tmp_path, .67)
    if defect == 'gap':
        full = np.concatenate((full[:800], np.zeros((10, 2), dtype=np.float32), full[800:]))
    elif defect == 'repeat':
        prefix[405, 0] += .01
        full[:800] = prefix
    else:
        prefix[80, 1] += .01
    sf.write(paths[0], full, 8000, subtype='FLOAT')
    sf.write(paths[1], prefix, 8000, subtype='FLOAT')
    result = observer().audit_intro(*paths, 23, 400, 700, body_gain_linear=.67)
    assert result['technical_contract_passed'] is False
    assert reason in result['reasons']
