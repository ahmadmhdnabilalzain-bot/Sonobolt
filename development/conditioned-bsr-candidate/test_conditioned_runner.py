"""Prospective driver controls with explicit software-only inference fixtures."""
import json
from pathlib import Path
import types

import numpy as np
import pytest

import conditioned_runner as D


def gold_data():
    zero = np.zeros((64, 2), dtype='float32')
    kick = zero.copy(); kick[4:8] = [.2, .1]
    snare = zero.copy(); snare[20:24] = [.05, -.025]
    bass = zero.copy(); bass[32:48] = [.01, .005]
    refs = {'vocals': zero.copy(), 'melodic': zero.copy(), 'bass': bass,
            'kick': kick, 'nonkick_percussion': snare}
    original = (kick.astype('float64')+snare+bass).astype('float32')
    support = {'vocals': [], 'melodic': [], 'bass': [[32, 48]], 'kick': [[4, 8]], 'nonkick_percussion': [[20, 24]]}
    return {'original': original, 'group_references': refs, 'group_support': support}


def test_original_gold_and_screen_preserve_three_db_current_proxy_requirement():
    F, E, I, R, C, T, _ = D.helpers()
    data = gold_data()
    criteria = json.loads((E.HERE/'CRITERIA.json').read_bytes())
    inferred = {'kit': {'groups': {k: v.copy() for k, v in data['group_references'].items()}},
                'broad': {'drums': data['group_references']['kick']+data['group_references']['nonkick_percussion']}}
    metrics, proxy, assessment = D.score(data, inferred, teacher=T, evaluator=E, criteria=criteria, energy=F.energy)
    assert set(metrics) == set(E.GROUPS) and assessment['engineering_screen_pass']
    assert assessment['checks']['kick_improvement']
    inferred['kit']['groups']['kick'] = inferred['broad']['drums'].copy()
    _, _, failed = D.score(data, inferred, teacher=T, evaluator=E, criteria=criteria, energy=F.energy)
    assert failed['checks']['kick_snr'] and not failed['checks']['kick_improvement']
    assert not failed['engineering_screen_pass']
    assert metrics['vocals']['snr_status'] == 'zero_reference_energy'
    assert proxy['estimate_is_isolated_kick'] is False


def test_driver_passes_only_original_owned_input_to_raw_api_and_keeps_original_metrics(tmp_path, monkeypatch):
    F, E, I, R, C, T, proofs = D.helpers()
    data = gold_data()
    acquisition = tmp_path/'ACQUISITION.json'
    acquisition.write_text(json.dumps({'assets': []}), encoding='utf8')
    calls = []
    def build(work, case, *, acquisition_path):
        assert case == 'V03' and acquisition_path == acquisition
        original, row = T._save_float(work/'software-original.wav', data['original'])
        row['decoded_pcm_sha256'] = R.pcm_sha(original)
        proof = R.hold(row); row['physical'] = list(proof[1])
        freeze = work/'SOFTWARE-FIXTURE.json'
        C.record(freeze, {'software_only': True, 'case': case})
        return {**data, 'original': original, 'input_record': row, 'input_proof': proof,
                'frozen_file_proofs': [proof], 'freeze': {'software_only': True}, 'freeze_path': freeze}
    controlled_fixture = types.SimpleNamespace(build_fixture=build, energy=F.energy)
    monkeypatch.setattr(D, 'helpers', lambda: (controlled_fixture, E, I, R, C, T, proofs))
    monkeypatch.setattr(I, 'load_admission', lambda path: {'software_only': True})
    def separated(original, **kwargs):
        calls.append(kwargs)
        assert set(kwargs) == {'input_record', 'input_proof', 'admitted', 'work_root', 'started'}
        assert original.tobytes() == data['original'].tobytes()
        path = kwargs['work_root']/'SOFTWARE-INFERENCE.json'
        C.record(path, {'software_only': True})
        proof = R.hold({'path': str(path), 'sha256': R.sha(path)})
        return {'kit': {'groups': {k: v.copy() for k, v in data['group_references'].items()}},
                'broad': {'drums': data['group_references']['kick']+data['group_references']['nonkick_percussion']},
                'original_proofs': [proof], 'provenance': {'software_only': True}, 'provenance_path': path,
                'conditioning': {'policy': 'explicit software-only fixture'}, 'output_records': {}}
    monkeypatch.setattr(D.FRONT, 'run_inference', separated)
    work = tmp_path/'trial'
    D.measure(work, 'V03', acquisition, tmp_path/'unused-model-fixture')
    result = json.loads((work/'CONDITIONED-VARIETY-RESULT.json').read_bytes())
    assert len(calls) == 1 and result['status'] == 'measured'
    assert result['assessment']['engineering_screen_pass'] and result['assessment']['checks']['kick_improvement']
    assert result['quality_acceptance_claimed'] is result['posthoc_gain_or_delay_fit'] is False
    assert result['model_inference_calls'] == {'bs_roformer': 1, 'drumsep': 1, 'hdemucs': 0}
    assert result['input_mix_energy'] == F.energy(data['original'])


def test_outside_fixed_cases_refuses_before_any_helper_or_model(tmp_path, monkeypatch):
    def unexpected():
        pytest.fail('No helper or model should be reached')
    monkeypatch.setattr(D, 'helpers', unexpected)
    with pytest.raises(ValueError, match='Only original V01/V03'):
        D.measure(tmp_path/'not-created', 'V07', tmp_path/'unused.json', tmp_path/'unused-models')
    assert not (tmp_path/'not-created').exists()
