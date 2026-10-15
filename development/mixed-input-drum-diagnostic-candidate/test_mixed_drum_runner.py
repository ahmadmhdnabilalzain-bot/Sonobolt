"""Prospective software controls; Ubicloud only, no model or quality claim."""
import hashlib
import importlib.util
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

spec = importlib.util.spec_from_file_location('mixed_input_drum_diagnostic', Path(__file__).with_name('mixed_drum_runner.py'))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def saved_input(tmp_path):
    audio = np.zeros((24, 2), dtype='float32')
    audio[2:5] = [.25, -.125]  # software kick contribution
    audio[10:20] = [.0625, .03125]  # software bass contribution; must not be removed
    path = tmp_path/'actual-full-mix.wav'
    sf.write(path, audio, 44100, subtype='FLOAT')
    actual, rate = sf.read(path, dtype='float32', always_2d=True)
    assert rate == 44100
    row = {'path': str(path.resolve()), 'sha256': M.sha(path), 'physical': M.stamp(path),
           'decoded_pcm_sha256': hashlib.sha256(actual.astype('<f4').tobytes()).hexdigest(),
           'sample_rate_hz': 44100, 'channels': 2, 'frames': len(actual)}
    return actual, row, (path, row['physical'], row['sha256'])


class Session:
    model_name = 'drumsep-6stem'
    status = 'new'
    def __init__(self, expected, mode=None):
        self.expected = expected.copy()
        self.mode = mode
        self.loads = self.calls = self.closes = 0
    def load(self):
        self.loads += 1
        if self.mode == 'load':
            raise RuntimeError('controlled load refusal')
        self.status = 'ready'
    def infer(self, audio, **kwargs):
        self.calls += 1
        assert kwargs == {'sample_rate': 44100, 'batch_size': 1, 'overlap': 4, 'progress': False}
        assert np.array_equal(audio, self.expected)
        assert audio[12, 0] == .0625  # entire mixed bass contribution still present
        outputs = {name: np.zeros_like(audio) for name in ('kick', 'snare', 'toms', 'hh', 'ride', 'crash')}
        outputs['kick'] = audio.copy()
        if self.mode == 'missing':
            outputs.pop('kick')
        if self.mode == 'nonfinite':
            outputs['kick'][0, 0] = np.nan
        return outputs
    def close(self):
        self.closes += 1
        self.status = 'closed'


def test_actual_full_saved_mix_not_gold_drums_reaches_real_head_contract(tmp_path):
    _, _, teacher, _ = M.helpers()
    audio, row, proof = saved_input(tmp_path)
    levels = M.input_levels(audio)
    assert levels['sample_peak_linear'] == .25 and levels['normalization_applied'] is False
    assert levels['rms_linear'] == float(np.sqrt(np.mean(audio.astype('float64')**2)))
    session = Session(audio)
    heads = M.run_session(audio, input_record=row, input_proof=proof, session=session,
                          teacher=teacher, started=0, clock=lambda: 0)
    assert set(heads) == {'kick', 'snare', 'toms', 'hh', 'ride', 'crash'}
    assert np.array_equal(heads['kick'], audio)
    assert session.loads == session.calls == session.closes == 1
    M.reprove(proof)


@pytest.mark.parametrize('mutation', ['different_pcm', 'signed_zero', 'same_bytes_new_owner'])
def test_foreign_or_replaced_input_refuses_before_model_load(tmp_path, mutation):
    _, _, teacher, _ = M.helpers()
    audio, row, proof = saved_input(tmp_path)
    if mutation == 'different_pcm':
        audio = audio.copy()
        audio[12, 0] += .125
    elif mutation == 'signed_zero':
        audio = audio.copy()
        audio[0, 0] = -0.0
    else:
        original_path = proof[0]
        original_path.rename(tmp_path/'original-preserved.wav')
        original_path.write_bytes((tmp_path/'original-preserved.wav').read_bytes())
    session = Session(audio)
    with pytest.raises(ValueError, match='PCM differs|owner/content changed'):
        M.run_session(audio, input_record=row, input_proof=proof, session=session,
                      teacher=teacher, started=0, clock=lambda: 0)
    assert session.loads == session.calls == 0 and session.closes == 1


@pytest.mark.parametrize('phase', ['before', 'after', 'load'])
def test_one_original600_clock_and_session_cleanup(tmp_path, phase):
    _, _, teacher, _ = M.helpers()
    audio, row, proof = saved_input(tmp_path)
    session = Session(audio, mode=phase)
    ticks = iter([600] if phase == 'before' else [0, 0, 600])
    with pytest.raises((TimeoutError, RuntimeError), match='Original600|controlled load refusal'):
        M.run_session(audio, input_record=row, input_proof=proof, session=session,
                      teacher=teacher, started=0, clock=lambda: next(ticks))
    assert session.closes == 1
    assert session.loads == (0 if phase == 'before' else 1)
    assert session.calls == (1 if phase == 'after' else 0)
    M.reprove(proof)


@pytest.mark.parametrize('mode', ['missing', 'nonfinite'])
def test_real_original_six_head_validator_rejects_bad_result(tmp_path, mode):
    _, _, teacher, _ = M.helpers()
    audio, row, proof = saved_input(tmp_path)
    session = Session(audio, mode)
    with pytest.raises(ValueError, match='Exact six|Invalid direct drum head'):
        M.run_session(audio, input_record=row, input_proof=proof, session=session,
                      teacher=teacher, started=0, clock=lambda: 0)
    assert session.loads == session.calls == session.closes == 1


@pytest.mark.parametrize('failure', ['snr', 'leakage', 'attack'])
def test_original_kick_screen_refuses_each_measured_failure_without_fitting(failure):
    metric = {'reference_energy': 1., 'error_energy': .1, 'target_absent_energy': .01,
              'snr_status': 'finite', 'snr_db': 10., 'sample_rate_hz': 44100,
              'latency_or_gain_fitted': False, 'events': [{'reference_attack_crossing_frame': 10,
               'estimate_attack_crossing_frame': 451, 'attack_delay_frames': 441}]}
    assert M.kick_screen(metric)['kick_engineering_screen_pass']
    if failure == 'snr': metric['snr_db'] = 9.99
    if failure == 'leakage': metric['target_absent_energy'] = .010001
    if failure == 'attack':
        metric['events'][0]['estimate_attack_crossing_frame'] = 452
        metric['events'][0]['attack_delay_frames'] = 442
    assert not M.kick_screen(metric)['kick_engineering_screen_pass']
    assert not M.kick_screen(metric)['professional_or_general_music_quality_accepted']
