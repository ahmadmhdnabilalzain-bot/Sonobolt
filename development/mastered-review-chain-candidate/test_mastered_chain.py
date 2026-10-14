"""Saved PCM defects and forged identity controls, not production audio."""
import importlib.util
from pathlib import Path
import numpy as np
import pytest
import soundfile as sf

spec = importlib.util.spec_from_file_location('master_chain_controls', Path(__file__).with_name('review_mastered_chain.py'))
reviewer = importlib.util.module_from_spec(spec); spec.loader.exec_module(reviewer)
GAIN = 0.8035261221856173


@pytest.fixture
def saved(tmp_path):
    random = np.random.default_rng(731)
    original = random.uniform(-.7, .7, size=(100003, 2))
    parent = (original * 0.6025595860743577).astype(np.float32)
    master = (parent.astype(np.float64) * GAIN).astype(np.float32)
    paths = tmp_path / 'parent.wav', tmp_path / 'master.wav'
    sf.write(paths[0], parent, 44100, subtype='FLOAT'); sf.write(paths[1], master, 44100, subtype='FLOAT')
    return paths, original, parent, master


def test_complete_valid_second_rounding_preserved(saved):
    paths, _, _, _ = saved
    result = reviewer.compare_master_pcm(*paths, GAIN)
    assert result['status'] == 'passed_two_stage_rounding_equivalence'
    assert result['frames'] == 100003 and result['mismatched_sample_words'] == 0
    assert result['parent_gain_collapsed'] is False


def test_actual_inserted_frame_gap_rejected(saved):
    paths, _, _, master = saved
    changed = np.concatenate((master[:50101], np.zeros((1, 2), np.float32), master[50101:]))
    sf.write(paths[1], changed, 44100, subtype='FLOAT')
    with pytest.raises(ValueError, match='frames/channels'):
        reviewer.compare_master_pcm(*paths, GAIN)


def test_same_length_mid_file_gap_and_removed_frame_detected(saved):
    paths, _, _, master = saved
    changed = np.concatenate((master[:50101], np.zeros((1, 2), np.float32), master[50101:-1]))
    sf.write(paths[1], changed, 44100, subtype='FLOAT')
    assert reviewer.compare_master_pcm(*paths, GAIN)['mismatched_sample_words'] > 1000


def test_variable_gain_in_late_block_detected(saved):
    paths, _, _, master = saved
    changed = master.copy(); changed[-233:] *= .97
    sf.write(paths[1], changed, 44100, subtype='FLOAT')
    assert reviewer.compare_master_pcm(*paths, GAIN)['status'] == 'failed_uniform_gain_equivalence'


def test_wrong_parent_same_geometry_detected(saved):
    paths, _, parent, _ = saved
    changed = np.roll(parent, 1, axis=0)
    sf.write(paths[0], changed, 44100, subtype='FLOAT')
    assert reviewer.compare_master_pcm(*paths, GAIN)['mismatched_sample_words'] > 1000


def test_false_declared_gain_detected(saved):
    paths, _, _, _ = saved
    assert reviewer.compare_master_pcm(*paths, .81)['status'] == 'failed_uniform_gain_equivalence'


def test_collapsed_original_gain_is_not_second_rounding(saved):
    paths, original, _, master = saved
    collapsed = (original * (0.6025595860743577 * GAIN)).astype(np.float32)
    assert np.count_nonzero(collapsed != master) > 1000
    sf.write(paths[1], collapsed, 44100, subtype='FLOAT')
    assert reviewer.compare_master_pcm(*paths, GAIN)['status'] == 'failed_uniform_gain_equivalence'


def test_native_rate_change_rejected(saved):
    paths, _, _, master = saved
    sf.write(paths[1], master, 48000, subtype='FLOAT')
    with pytest.raises(ValueError, match='native rate'):
        reviewer.compare_master_pcm(*paths, GAIN)


def test_quantized_master_rejected(saved):
    paths, _, _, master = saved
    sf.write(paths[1], master, 44100, subtype='PCM_24')
    with pytest.raises(ValueError, match='FLOAT32'):
        reviewer.compare_master_pcm(*paths, GAIN)


def receipt():
    return {'status': 'passed_engineering_peak_copy', 'source_sha256': 'a'*64,
            'output_sha256': {'mastered.wav': 'b'*64, 'mastered.mp3': 'c'*64},
            'export': {'source_wav_sha256': 'b'*64, 'encoded_sha256': 'c'*64},
            'true_peak_ceiling_dbfs': -3., 'meter_guard_db': .1, 'applied_gain_linear': GAIN}


def test_wrong_encoded_receipt_rejected():
    claimed = receipt(); claimed['export']['encoded_sha256'] = 'd'*64
    with pytest.raises(ValueError, match='receipt identity'):
        reviewer.receipt_binding('a'*64, 'b'*64, 'c'*64, claimed)


def test_wrong_parent_receipt_rejected():
    with pytest.raises(ValueError, match='receipt identity'):
        reviewer.receipt_binding('d'*64, 'b'*64, 'c'*64, receipt())


def test_complete_peak_scan_finds_last_frame_spike(saved):
    paths, _, _, master = saved
    master[-1] = .99
    sf.write(paths[1], master, 44100, subtype='FLOAT')
    observed = reviewer.decoded_peak(paths[1])
    assert observed['frames'] == 100003 and observed['sample_peak_dbfs'] > -.1
    assert observed['complete_decode'] is True
