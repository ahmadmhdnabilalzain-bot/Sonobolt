"""Prospective source controls; real PCM/proof/adapter, software model boundaries."""
import hashlib
from pathlib import Path
import time

import numpy as np
import pytest

import conditioned_front as F


@pytest.mark.parametrize('peak', [.0001, .001, .01, .25, 1.])
def test_fixed_gain_uses_full_stereo_peak_without_channel_cancellation(peak):
    original = np.array([[peak, -peak], [0., 0.]], dtype='float32')
    row = F.choose_gain(original)
    assert row['gain'] == min(256., max(1., .25/float(np.max(np.abs(original)))))
    assert 1 <= row['gain'] <= 256 and row['conditioning_uses_gold_or_score'] is False
    assert row['input_sample_peak'] > 0
    scaled = F.scale_input(original, row['gain'])
    assert np.array_equal(scaled, (original.astype('float64')*row['gain']).astype('float32'))
    assert np.array_equal(scaled[:, 0], -scaled[:, 1])


@pytest.mark.parametrize('kind', ['silence', 'nonfinite', 'nonfloat'])
def test_invalid_input_refuses_without_model_or_fitted_factor(kind):
    value = np.zeros((8, 2), dtype='float32')
    if kind == 'nonfinite': value[0, 1] = np.nan
    if kind == 'nonfloat': value = value.astype('float64')
    with pytest.raises(ValueError, match='silence|FLOAT32'):
        F.choose_gain(value)


def test_all_four_outputs_use_one_exact_reciprocal_and_float32_rounding():
    value = np.array([[.001, -.002], [1.e-8, -0.]], dtype='float32')
    heads = {name: value*np.float32(i+1) for i, name in enumerate(F.BROAD)}
    restored = F.restore_broad(heads, 7., 2)
    assert set(restored) == set(F.BROAD)
    for name in F.BROAD:
        expected = (heads[name].astype('float64')/7).astype('float32')
        assert restored[name].tobytes() == expected.tobytes()
    with pytest.raises(ValueError, match='All four'):
        F.restore_broad({'drums': value}, 7., 2)


def setup_control(tmp_path, monkeypatch, *, fail=None):
    I, R, C, T, original_code_proofs = F.dependencies()
    source = np.zeros((64, 2), dtype='float32')
    source[4:24] = [.001, -.0005]
    source[32:48] = [.00025, .000125]
    original, record = T._save_float(tmp_path/'source.wav', source)
    record['decoded_pcm_sha256'] = R.pcm_sha(original)
    proof = R.hold(record)
    record['physical'] = list(proof[1])
    calls = {'broad': 0, 'kit': 0, 'loads': 0, 'closes': 0, 'checks': []}
    state = {'proofs': [], 'record': {'software_control': True},
             'bsr_source': {'software_control': True}, 'mdx_source': {'software_control': True},
             'original_document': {}, 'document': {}}
    monkeypatch.setattr(F, 'dependencies', lambda: (I, R, C, T, original_code_proofs))
    monkeypatch.setattr(I, 'admit_assets', lambda *args: state)
    monkeypatch.setattr(I, 'environment_unchanged', lambda *args: None)
    started = time.monotonic()
    original_budget = I.check_budget
    def check(Rarg, value):
        assert value == started
        calls['checks'].append(value)
        if fail == 'deadline' and calls['broad']:
            raise TimeoutError('controlled original shared900 exhausted')
        original_budget(Rarg, value)
    monkeypatch.setattr(I, 'check_budget', check)
    def broad(Rarg, scaled, state_arg):
        calls['broad'] += 1
        gain = F.choose_gain(original)['gain']
        expected = (original.astype('float64')*gain).astype('float32')
        assert scaled.tobytes() == expected.tobytes()
        if fail == 'source_owner':
            path = proof[0]
            path.rename(tmp_path/'preserved-owner.wav')
            path.write_bytes((tmp_path/'preserved-owner.wav').read_bytes())
        return {name: (scaled*np.float32(part)).astype('float32')
                for name, part in zip(F.BROAD, [.5, .25, .125, .125])}
    monkeypatch.setattr(I, 'broad_forward', broad)
    class Session:
        status = 'new'
        model_name = 'drumsep-6stem'
        def load(self):
            calls['loads'] += 1
            if fail == 'load': raise RuntimeError('controlled load failure')
            self.status = 'ready'
        def infer(self, drums, **kwargs):
            assert kwargs == {'sample_rate': 44100, 'batch_size': 1, 'overlap': 4, 'progress': False}
            assert R.pcm_sha(drums) == calls['drums_pcm']
            assert drums.tobytes() == calls['restored_drums'].tobytes()
            return {name: drums.copy() if name == 'kick' else np.zeros_like(drums)
                    for name in ('kick', 'snare', 'toms', 'hh', 'ride', 'crash')}
        def close(self):
            calls['closes'] += 1
            self.status = 'closed'
    def kit(Rarg, canonical, restored, state_arg, drums_record, drums_proof, original_started):
        calls['kit'] += 1
        assert canonical.tobytes() == original.tobytes() and original_started == started
        assert Path(drums_record['path']).name == 'restored-broad-drums.wav'
        gain = F.choose_gain(original)['gain']
        expected = (((original.astype('float64')*gain).astype('float32')*np.float32(.5)).astype('float64')/gain).astype('float32')
        assert restored['drums'].tobytes() == expected.tobytes()
        calls['restored_drums'] = restored['drums'].copy()
        calls['drums_pcm'] = drums_record['decoded_pcm_sha256']
        return R.use_session(canonical, restored, session=Session(), drums_record=drums_record,
                             drums_proof=drums_proof, started=original_started, clock=time.monotonic)
    monkeypatch.setattr(I, 'kit_forward', kit)
    if fail == 'result':
        original_record = C.record
        def record_then_replace(path, value):
            original_record(path, value)
            if path.name == 'CONDITIONED-INFERENCE.json':
                source_path = proof[0]
                source_path.rename(tmp_path/'preserved-before-result.wav')
                source_path.write_bytes((tmp_path/'preserved-before-result.wav').read_bytes())
        monkeypatch.setattr(C, 'record', record_then_replace)
    return original, record, proof, started, calls


def test_connected_saved_conditioned_input_all_restored_heads_and_original_unit_mdx(tmp_path, monkeypatch):
    original, row, proof, started, calls = setup_control(tmp_path, monkeypatch)
    result = F.run_inference(original, input_record=row, input_proof=proof, admitted={},
                             work_root=tmp_path/'trial', started=started)
    assert calls['broad'] == calls['kit'] == calls['loads'] == calls['closes'] == 1
    assert len(result['broad']['drums']) == 64
    assert result['conditioning']['gain'] > 1
    assert result['provenance']['bsr_actual_input']['path'] != row['path']
    assert result['provenance']['original_input'] == row
    assert set(result['output_records']) == {'conditioned-input',
        *('conditioned-broad-'+n for n in F.BROAD), *('restored-broad-'+n for n in F.BROAD),
        *('head-'+n for n in ('kick', 'snare', 'toms', 'hh', 'ride', 'crash')),
        *('group-'+n for n in ('vocals', 'melodic', 'bass', 'kick', 'nonkick_percussion')),
        'residual-drum_separation', 'residual-broad_separation'}
    assert result['provenance']['input_conditioning_applied'] is True
    assert result['provenance']['quality_acceptance_claimed'] is False


@pytest.mark.parametrize('failure', ['different_pcm', 'source_owner'])
def test_input_crossswap_and_original_owner_change_refuse(tmp_path, monkeypatch, failure):
    original, row, proof, started, calls = setup_control(tmp_path, monkeypatch, fail=failure)
    if failure == 'different_pcm':
        original = original.copy()
        original[0, 0] = -0.0
    with pytest.raises(ValueError, match='PCM differs|owner/content changed'):
        F.run_inference(original, input_record=row, input_proof=proof, admitted={},
                         work_root=tmp_path/'trial', started=started)
    assert calls['kit'] == 0 and not (tmp_path/'trial/conditioned-inference/CONDITIONED-INFERENCE.json').exists()


@pytest.mark.parametrize('failure', ['deadline', 'load'])
def test_shared900_no_restart_and_actual_session_cleanup(tmp_path, monkeypatch, failure):
    original, row, proof, started, calls = setup_control(tmp_path, monkeypatch, fail=failure)
    with pytest.raises((TimeoutError, RuntimeError), match='shared900|controlled load failure'):
        F.run_inference(original, input_record=row, input_proof=proof, admitted={},
                         work_root=tmp_path/'trial', started=started)
    assert calls['broad'] == 1
    assert calls['closes'] == (1 if failure == 'load' else 0)
    assert not (tmp_path/'trial/conditioned-inference/CONDITIONED-INFERENCE.json').exists()


def test_final_source_owner_change_revokes_owned_success_result(tmp_path, monkeypatch):
    original, row, proof, started, calls = setup_control(tmp_path, monkeypatch, fail='result')
    with pytest.raises(ValueError, match='owner/content changed'):
        F.run_inference(original, input_record=row, input_proof=proof, admitted={},
                         work_root=tmp_path/'trial', started=started)
    assert calls['closes'] == 1
    assert not (tmp_path/'trial/conditioned-inference/CONDITIONED-INFERENCE.json').exists()
