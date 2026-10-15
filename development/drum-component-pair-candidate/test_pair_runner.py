"""Prospective model-free controls; execute on Ubicloud only, never qualification of audio taste."""
import copy
import hashlib
import importlib.util
import inspect
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

SPEC = importlib.util.spec_from_file_location('component_pair_control_subject', Path(__file__).with_name('pair_runner.py'))
P = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(P)


def pcm(value):
    return hashlib.sha256(value.astype('<f4', copy=False).tobytes()).hexdigest()


def session(names, *, mutate=False):
    calls = []
    def infer(audio, **options):
        calls.append((audio, dict(options)))
        if mutate:
            audio[0, 0] += 1
        return {n: np.full(audio.shape, (i+1)/64, dtype=np.float32) for i, n in enumerate(names)}
    return SimpleNamespace(status='ready', model_name='drumsep-5stem' if names == P.FIVE else 'drumsep-6stem',
                           infer=infer, calls=calls)


def criteria():
    return {'positive_group_raw_snr_db_min': 10,
            'positive_group_absent_energy_fraction_of_reference_max': .01,
            'kick_attack_crossing_absolute_error_seconds_max': .01,
            'kick_improvement_vs_current_broad_drums_db_min': 3}


def metric(snr=15):
    return {'latency_or_gain_fitted': False, 'reference_energy': 1., 'error_energy': .01,
            'target_absent_energy': .001, 'snr_status': 'finite', 'snr_db': snr,
            'sample_rate_hz': 44100, 'events': [{'reference_attack_crossing_frame': 100,
                'estimate_attack_crossing_frame': 101, 'attack_delay_frames': 1}]}


def baseline_inference(expected):
    records = {'broad-drums': {'decoded_pcm_sha256': expected['output_pcm_sha256']['broad-drums']}}
    for n, digest in expected['output_pcm_sha256'].items():
        if n != 'broad-drums':
            records['old_six-'+n] = {'decoded_pcm_sha256': digest}
    normal = copy.deepcopy(expected['normalization'])
    normal['normalized_input'] = {'decoded_pcm_sha256': expected['normalized_pcm_sha256']}
    return {'provenance': {'input': {'decoded_pcm_sha256': expected['original_pcm_sha256']},
                           'normalization': normal}, 'output_records': records}


def test_exact_paired_config_order_and_geometry_refuse_forgery():
    expected = P.pin()['new_config']
    document = {k: copy.deepcopy(expected[k]) for k in ('audio', 'model', 'inference')}
    document['training'] = {'instruments': list(P.FIVE), 'target_instrument': None}
    assert P.five_config(document) == document
    for section, key, value in [('training', 'instruments', list(reversed(P.FIVE))),
                                ('audio', 'n_fft', 4096), ('inference', 'normalize', True)]:
        changed = copy.deepcopy(document)
        changed[section][key] = value
        with pytest.raises(ValueError, match='five-head'):
            P.five_config(changed)


def test_five_component_real_named_sum64_owned_input_and_residual():
    audio = np.full((64, 2), .25, np.float32)
    original = audio.copy()
    s = session(P.FIVE)
    got = P.infer_components(audio, session=s, expected_heads=P.FIVE, R=SimpleNamespace(pcm_sha=pcm))
    assert np.array_equal(audio, original) and not np.shares_memory(s.calls[0][0], audio)
    assert s.calls[0][1] == {'sample_rate': 44100, 'batch_size': 1, 'overlap': 4, 'progress': False}
    assert list(got['heads']) == list(P.FIVE)
    assert got['groups']['nonkick_percussion'].dtype == np.float64
    assert np.array_equal(got['groups']['nonkick_percussion'], np.full(audio.shape, 14/64, np.float64))
    assert np.array_equal(got['groups']['kick'], np.full(audio.shape, 1/64, np.float32))
    assert np.array_equal(got['residual'], audio.astype(np.float64)-15/64)
    assert got['consumed_pcm_sha256'] == pcm(audio)


def test_six_components_preserve_original_five_member_sum_order():
    audio = np.ones((32, 2), np.float32)
    s = session(P.SIX)
    got = P.infer_components(audio, session=s, expected_heads=P.SIX, R=SimpleNamespace(pcm_sha=pcm))
    assert got['nonkick_members'] == ['snare', 'toms', 'hh', 'ride', 'crash']
    assert np.array_equal(got['groups']['nonkick_percussion'], np.full(audio.shape, 20/64, np.float64))
    assert len(s.calls) == 1


def test_component_head_geometry_dtype_and_nonfinite_refused():
    audio = np.zeros((16, 2), np.float32)
    for fault in ('missing', 'extra', 'dtype', 'frames', 'nonfinite'):
        s = session(P.FIVE)
        real = s.infer
        def broken(value, _fault=fault, **kw):
            result = real(value, **kw)
            if _fault == 'missing':
                result.pop('hh')
            elif _fault == 'extra':
                result['ride'] = result['hh'].copy()
            elif _fault == 'dtype':
                result['kick'] = result['kick'].astype(np.float64)
            elif _fault == 'frames':
                result['kick'] = result['kick'][:-1]
            else:
                result['kick'][0, 0] = np.nan
            return result
        s.infer = broken
        with pytest.raises(ValueError):
            P.infer_components(audio, session=s, expected_heads=P.FIVE, R=SimpleNamespace(pcm_sha=pcm))


def test_mutating_session_or_wrong_named_session_refused():
    audio = np.zeros((16, 2), np.float32)
    with pytest.raises(ValueError, match='mutated'):
        P.infer_components(audio, session=session(P.FIVE, mutate=True), expected_heads=P.FIVE,
                           R=SimpleNamespace(pcm_sha=pcm))
    s = session(P.FIVE)
    s.model_name = 'drumsep-6stem'
    with pytest.raises(ValueError, match='session'):
        P.infer_components(audio, session=s, expected_heads=P.FIVE, R=SimpleNamespace(pcm_sha=pcm))
    assert not s.calls


def test_safe_tensor_state_has_no_unsafe_or_nontensor_fallback():
    token = object()
    is_tensor = lambda v: v is token
    assert P.tensor_state({'state_dict': {'weight': token}}, is_tensor) == {'weight': token}
    assert P.tensor_state({'model_state_dict': {'weight': token}}, is_tensor) == {'weight': token}
    for package in ({}, {'weight': object()}, {1: token}, {'state_dict': {'weight': None}}):
        with pytest.raises(ValueError, match='tensor-only'):
            P.tensor_state(package, is_tensor)


def test_all_six_component_thresholds_are_real_nonvacuous_checks():
    metrics = {'kick': metric(), 'nonkick_percussion': metric()}
    proxy = {'snr_status': 'finite', 'snr_db': 11., 'estimate_is_isolated_kick': False}
    result = P.component_screen(metrics, proxy, criteria())
    assert len(result['checks']) == 6 and result['component_engineering_screen_pass'] is True
    assert result['five_group_or_bass_quality_claimed'] is False
    for fault, expected in [('snr', 'nonkick_percussion_snr'), ('outside', 'nonkick_percussion_outside_support'),
                            ('attack', 'kick_crossings'), ('improvement', 'kick_improvement')]:
        changed = copy.deepcopy(metrics)
        if fault == 'snr':
            changed['nonkick_percussion']['snr_db'] = 9.99
        elif fault == 'outside':
            changed['nonkick_percussion']['target_absent_energy'] = .01001
        elif fault == 'attack':
            changed['kick']['events'][0].update(estimate_attack_crossing_frame=542, attack_delay_frames=442)
        else:
            changed['kick']['snr_db'] = 13.99
        result = P.component_screen(changed, proxy, criteria())
        assert result['component_engineering_screen_pass'] is False and result['checks'][expected] is False


def test_actual_baseline_join_preserves_all_six_pcm_and_metrics():
    expected = P.pin()['baseline_actual']['V03']
    inferred = baseline_inference(expected)
    got = P.baseline_check('V03', inferred, expected['metrics'], expected['drums_as_kick_proxy'], expected['criteria_sha256'])
    assert got['baseline_reproduced'] is True
    assert got['prior_full_five_group_failure_retained'] is True
    inferred['output_records']['old_six-head-snare']['decoded_pcm_sha256'] = '0'*64
    got = P.baseline_check('V03', inferred, expected['metrics'], expected['drums_as_kick_proxy'], expected['criteria_sha256'])
    assert got['baseline_reproduced'] is False
    assert got['checks']['drums_and_all_six_head_and_two_group_pcm'] is False
    changed = copy.deepcopy(expected['metrics'])
    changed['kick']['snr_db'] += .001
    assert P.baseline_check('V03', baseline_inference(expected), changed,
        expected['drums_as_kick_proxy'], expected['criteria_sha256'])['checks']['old_six_metrics_exact'] is False


def test_raw_api_rejects_ground_truth_and_has_one_shared_original_start():
    parameters = inspect.signature(P.run_inference).parameters
    assert list(parameters) == ['original', 'input_record', 'input_proof', 'admitted', 'work_root', 'started']
    with pytest.raises(TypeError):
        P.run_inference(None, input_record={}, input_proof=None, admitted={}, work_root=None, started=0,
                        group_references={}, group_support={})
    assert P.PROFILE == {'name': 'COMPONENT_PAIR900', 'timeout_seconds': 900,
        'process_tree_memory_mib': 3072, 'floor_mib': 256, 'minimum_launch_mib': 1536, 'cpu_threads': 2}


def test_component_forward_uses_same_owned_input_safe_strict_loader_and_releases(monkeypatch, tmp_path):
    calls = []
    p = tmp_path/'config.yaml'
    p.write_text('{}')
    config = SimpleNamespace()
    class Engine:
        def __init__(self, **kw):
            calls.append(('engine', kw))
            self.model = self
            self.stem_names = list(P.FIVE)
        def load_state_dict(self, values, strict):
            calls.append(('strict', strict))
        def float(self):
            return self
        def cpu(self):
            return self
        def eval(self):
            return self
    class Session:
        def __init__(self, **kw):
            self.status, self.model_name = 'ready', kw['model_name']
        def load(self):
            return self
        def infer(self, audio, **kw):
            calls.append(('infer', pcm(audio), kw))
            return {n: np.zeros_like(audio) for n in P.FIVE}
        def close(self):
            calls.append(('closed',))
    tensor = np.ones(1)
    def safe_load(path, **kw):
        calls.append(('load', kw))
        return {'weight': tensor}
    monkeypatch.setitem(sys.modules, 'torch', SimpleNamespace(Tensor=np.ndarray,
        set_num_threads=lambda n: calls.append(('threads', n)), load=safe_load))
    monkeypatch.setitem(sys.modules, 'yaml', SimpleNamespace(safe_load=lambda b: {}))
    monkeypatch.setitem(sys.modules, 'mdxnet_infer', SimpleNamespace(MDX23CInference=Engine, MDXNetSession=Session))
    monkeypatch.setitem(sys.modules, 'mdxnet_infer.config', SimpleNamespace(MDX23CConfig=SimpleNamespace(from_mapping=lambda v: config)))
    monkeypatch.setattr(P, 'five_config', lambda v: v)
    monkeypatch.setattr(P, 'unchanged', lambda *a: None)
    R = SimpleNamespace(reprove=lambda proof: calls.append(('proof', proof)), pcm_sha=pcm)
    I = SimpleNamespace(check_budget=lambda *a: calls.append(('budget',)))
    audio = np.zeros((64, 2), np.float32)
    proof = (tmp_path/'once.wav', [1], 'digest')
    row = {'sha256': 'digest', 'decoded_pcm_sha256': pcm(audio)}
    state = {'record': {'new_five': {'checkpoint': {'path': 'checkpoint'}, 'config': {'path': str(p)}}}}
    got = P.component_forward(audio, row=row, proof=proof, state=state, variant='new_five',
        started=1, ft=None, I=I, R=R, C=None)
    assert got['consumed_pcm_sha256'] == pcm(audio)
    assert ('load', {'map_location': 'cpu', 'weights_only': True, 'mmap': True}) in calls
    assert ('strict', True) in calls and ('closed',) in calls
    assert len([v for v in calls if v[0] == 'infer']) == 1
    row['decoded_pcm_sha256'] = 'changed'
    count = len([v for v in calls if v[0] == 'engine'])
    with pytest.raises(ValueError, match='same once-saved'):
        P.component_forward(audio, row=row, proof=proof, state=state, variant='new_five',
            started=1, ft=None, I=I, R=R, C=None)
    assert len([v for v in calls if v[0] == 'engine']) == count


def test_live_admission_association_refuses_transplanted_ft_state(tmp_path):
    record = {'source': {'revision': 'official'}, 'mdx_source': {'revision': 'old'},
              'ft_drums': {'path': 'one-drums-checkpoint'}}
    p = tmp_path/'admission.json'
    p.write_text(json.dumps(record))
    proofs = [(p, [1], 'digest')]
    state = {'record': record, 'source': record['source'], 'mdx_source': record['mdx_source'],
             'proofs': proofs, 'ft_state': {'record': {'ft_assets': {'drums': record['ft_drums']}},
                'source': record['source'], 'mdx_source': record['mdx_source'], 'proofs': proofs}}
    ft = SimpleNamespace(environment_unchanged=lambda *a: None)
    R = SimpleNamespace(reprove=lambda *a: None)
    P.unchanged(state, ft, R, None)
    state['ft_state']['record'] = {'ft_assets': {'drums': {'path': 'wrong-checkpoint'}}}
    with pytest.raises(ValueError, match='association'):
        P.unchanged(state, ft, R, None)


def test_helpers_refuse_altered_resource_profile_before_any_model_import(monkeypatch):
    source = copy.deepcopy(P.pin())
    source['profile']['timeout_seconds'] = 901
    monkeypatch.setattr(P, 'pin', lambda: source)
    with pytest.raises(ValueError, match='resource profile'):
        P.helpers()


def diagnostic_measure(reference, estimate, support, *, rate):
    """Independent tiny-array energy oracle for diagnostic plumbing, no audio/model calls."""
    r = np.asarray(reference, dtype=np.float64)
    e = np.asarray(estimate, dtype=np.float64)
    active = np.zeros(len(r), dtype=bool)
    for lo, hi in support:
        active[lo:hi] = True
    re = float(np.vdot(r, r))
    error = e-r
    ee = float(np.vdot(error, error))
    return {'reference_energy': re, 'error_energy': ee,
            'target_absent_energy': float(np.vdot(e[~active], e[~active])),
            'snr_db': None if ee == 0 else float(10*np.log10(re/ee)),
            'snr_status': 'exact_zero_error' if ee == 0 else 'finite',
            'latency_or_gain_fitted': False, 'events': [], 'sample_rate_hz': rate}


def diagnostic_arrays():
    kick = np.array([[.125, .125], [0, 0], [.25, .25], [0, 0]], dtype=np.float32)
    nonkick = np.array([[0, 0], [.5, .5], [0, 0], [.25, .25]], dtype=np.float32)
    drums = kick+nonkick
    n = nonkick.astype(np.float64)*.5
    variant = {'groups': {'kick': kick.copy(), 'nonkick_percussion': n},
               'residual': drums.astype(np.float64)-(n+kick.astype(np.float64))}
    return drums, variant, kick, nonkick


def test_complement_actual_cross_terms_are_linear_energy_units_not_snr_sums():
    drums, variant, kick, nonkick = diagnostic_arrays()
    got = P.residual_complement_diagnostic(drums, variant, kick, nonkick,
        [[0, 1], [2, 3]], [[1, 2], [3, 4]], criteria(), diagnostic_measure)
    energies = got['energies']
    # Both stereo channels counted: half-error and residual each have0.15625 energy.
    assert energies['headsum_reference_error'] == .15625
    assert energies['drum_residual'] == .15625
    assert energies['headsum_reference_error_dot_residual'] == -.15625
    assert energies['twice_headsum_reference_error_dot_residual'] == -.3125
    assert energies['residual_dot_nonkick_reference'] == .3125
    assert energies['complement_reference_error'] == energies['complement_error_from_decomposition'] == 0
    assert got['headsum_nonkick']['snr_db'] < 10
    assert got['complement_nonkick']['snr_status'] == 'exact_zero_error'
    assert got['fullband_drums_vs_total_drums_reference']['error_energy'] == 0
    assert got['assessment']['nonkick_diagnostic_screen_pass'] is True
    assert got['original_component_gate_statuses_replaced'] is False


def test_exact_complete_kit_reconstruction_does_not_imply_clean_nonkick():
    drums, variant, kick, nonkick = diagnostic_arrays()
    drums[0] += np.float32(.5)  # Broad-stage contamination outside nonkick support.
    variant['groups']['kick'] = np.zeros_like(kick)
    variant['groups']['nonkick_percussion'] = drums.astype(np.float64)
    variant['residual'] = np.zeros(drums.shape, np.float64)
    got = P.residual_complement_diagnostic(drums, variant, kick, nonkick,
        [[0, 1], [2, 3]], [[1, 2], [3, 4]], criteria(), diagnostic_measure)
    assert got['algebra']['kick_plus_complement_minus_broad_max_abs'] == 0
    assert got['algebra']['complement_minus_headsum_plus_residual_max_abs'] == 0
    assert got['off_support']['complement_energy'] > .01*got['energies']['nonkick_reference']
    assert got['assessment']['checks']['nonkick_percussion_outside_support'] is False
    assert got['assessment']['nonkick_diagnostic_screen_pass'] is False
    assert got['assessment']['clean_or_professional_quality_accepted'] is False


def test_signed_off_support_cross_term_can_cancel_headsum_leakage():
    drums, variant, kick, nonkick = diagnostic_arrays()
    variant['groups']['nonkick_percussion'] = nonkick.astype(np.float64)
    variant['groups']['nonkick_percussion'][0] = .5
    variant['residual'] = drums.astype(np.float64)-(
        variant['groups']['nonkick_percussion']+kick.astype(np.float64))
    got = P.residual_complement_diagnostic(drums, variant, kick, nonkick,
        [[0, 1], [2, 3]], [[1, 2], [3, 4]], criteria(), diagnostic_measure)
    off = got['off_support']
    assert off['headsum_energy'] == off['residual_energy'] == .5
    assert off['headsum_dot_residual'] == -.5 and off['twice_headsum_dot_residual'] == -1
    assert off['complement_energy'] == off['complement_energy_from_decomposition'] == 0
    assert off['actual_minus_decomposed_energy'] == 0


def test_diagnostic_preserves_input_and_refuses_bad_native_geometry_or_support():
    drums, variant, kick, nonkick = diagnostic_arrays()
    before = [a.copy() for a in (drums, variant['groups']['kick'],
        variant['groups']['nonkick_percussion'], variant['residual'], kick, nonkick)]
    P.residual_complement_diagnostic(drums, variant, kick, nonkick,
        [[0, 1], [2, 3]], [[1, 2], [3, 4]], criteria(), diagnostic_measure)
    after = (drums, variant['groups']['kick'], variant['groups']['nonkick_percussion'],
             variant['residual'], kick, nonkick)
    assert all(np.array_equal(a, b) for a, b in zip(before, after))
    for support in ([[0, 5]], [[True, 2]], [[2, 1]]):
        with pytest.raises(ValueError, match='support'):
            P.residual_complement_diagnostic(drums, variant, kick, nonkick,
                [[0, 1], [2, 3]], support, criteria(), diagnostic_measure)
    invalid = copy.deepcopy(variant)
    invalid['residual'] = invalid['residual'][:-1]
    with pytest.raises(ValueError, match='geometry'):
        P.residual_complement_diagnostic(drums, invalid, kick, nonkick,
            [[0, 1], [2, 3]], [[1, 2], [3, 4]], criteria(), diagnostic_measure)
