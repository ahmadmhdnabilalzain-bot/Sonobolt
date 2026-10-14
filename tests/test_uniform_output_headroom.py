"""Staged headroom regressions: actual FLOAT32 WAVs and EBU meters, no models."""
import hashlib
import importlib.util
import json
from pathlib import Path

import djai
import numpy as np
import pytest
import soundfile as sf

# Overlay only this separate candidate's two owned modules.
_baseline = Path(djai.__file__).resolve().parents[2]
djai.__path__.insert(0, str(Path(__file__).resolve().parents[1] / 'src' / 'djai'))
from djai import intro_audio, intro_preparation


def _hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _packet(tmp_path, *, hot):
    fixture = _baseline / 'tests' / 'test_intro_preparation.py'
    spec = importlib.util.spec_from_file_location('_headroom_source_fixture', fixture)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    source, separation, grid, record = module.packet(tmp_path)
    if hot:
        original, rate = sf.read(source, dtype='float32', always_2d=True)
        gain = .98 / float(np.max(np.abs(original)))
        sf.write(source, (original.astype(np.float64) * gain).astype(np.float32), rate, subtype='FLOAT')
        for row in record['stems']:
            pcm, _ = sf.read(row['path'], dtype='float32', always_2d=True)
            sf.write(row['path'], (pcm.astype(np.float64) * gain).astype(np.float32), rate, subtype='FLOAT')
            row['sha256'] = _hash(row['path'])
        record['source_sha256'] = record['canonical_sha256'] = _hash(source)
        separation.write_text(json.dumps(record))
        timing = json.loads(grid.read_text())
        timing['source_sha256'] = _hash(source)
        grid.write_text(json.dumps(timing))
    return source, separation, grid


def test_uniform_gain_is_one_constant_for_every_stereo_sample():
    pcm = np.array([[.99, -.4], [-.8, .3], [0., -.0]], dtype=np.float32)
    observed = intro_audio.apply_uniform_output_gain(pcm, .75)
    expected = (pcm.astype(np.float64) * .75).astype(np.float32)
    np.testing.assert_array_equal(observed, expected)
    np.testing.assert_array_equal(pcm, np.array([[.99, -.4], [-.8, .3], [0., -.0]], dtype=np.float32))


@pytest.mark.parametrize('gain', [0., -1., 1.01, float('nan'), float('inf'), True])
def test_uniform_gain_rejects_invalid_or_boosting_gain(gain):
    with pytest.raises(ValueError):
        intro_audio.apply_uniform_output_gain(np.ones((4, 2), dtype=np.float32), gain)


def test_hot_source_preparation_trims_whole_output_and_verifies_gain_equivalence(tmp_path):
    from djai.quality import loudness
    source, separation, grid = _packet(tmp_path, hot=True)
    identity = _hash(source)
    original, rate = sf.read(source, dtype='float32', always_2d=True)
    assert loudness(source, len(original) / rate)['true_peak_dbfs'] > -1.15
    result = intro_preparation.prepare_from_evidence(
        source, separation, grid, tmp_path / 'uniform', cue_policy='opening',
        headroom_policy='uniform_output_gain')
    saved, observed_rate = sf.read(result['audio']['full'], dtype='float32', always_2d=True)
    report = result['uniform_output_headroom']
    gain = report['applied_gain_linear']
    assert 0. < gain < 1.
    assert report['applied_gain_db'] < 0.
    assert report['limiting_applied'] is False
    assert report['compression_applied'] is False
    assert observed_rate == rate
    expected = (original[result['cue_source_frame']:].astype(np.float64) * gain).astype(np.float32)
    np.testing.assert_array_equal(saved[result['cue_output_frame']:], expected)
    assert not np.array_equal(saved[result['cue_output_frame']:], original[result['cue_source_frame']:])
    assert result['verification']['body_float32_pcm_identity'] is False
    assert result['verification']['body_uniform_gain_equivalence'] is True
    assert result['verification']['inserted_gap_frames'] == 0
    assert result['output_loudness']['true_peak_dbfs'] <= -1.15
    assert result['handoff_levels']['status'] == 'passed_engineering_policy'
    assert abs(result['construction']['level_matching']['matched_reference_delta_lu']) <= .3
    assert result['professional_qualified'] is False
    assert _hash(source) == identity


def test_legacy_default_keeps_its_existing_headroom_refusal(tmp_path):
    source, separation, grid = _packet(tmp_path, hot=True)
    with pytest.raises(intro_preparation.IntroHeadroomError):
        intro_preparation.prepare_from_evidence(
            source, separation, grid, tmp_path / 'legacy', cue_policy='opening')


def test_uniform_policy_does_not_attenuate_an_already_safe_output(tmp_path):
    source, separation, grid = _packet(tmp_path, hot=False)
    result = intro_preparation.prepare_from_evidence(
        source, separation, grid, tmp_path / 'safe', cue_policy='opening',
        headroom_policy='uniform_output_gain')
    assert result['uniform_output_headroom']['applied_gain_linear'] == 1.
    assert result['verification']['body_float32_pcm_identity'] is True
    assert result['verification']['body_uniform_gain_equivalence'] is True


def test_unknown_headroom_policy_is_rejected_before_output(tmp_path):
    source, separation, grid = _packet(tmp_path, hot=False)
    output = tmp_path / 'invalid'
    with pytest.raises(ValueError, match='headroom policy'):
        intro_preparation.prepare_from_evidence(source, separation, grid, output,
                                               cue_policy='opening', headroom_policy='limiter')
    assert not output.exists()
