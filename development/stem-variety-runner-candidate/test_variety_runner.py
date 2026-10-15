"""Prospective cloud-only scalar acceptance controls, no model dependencies."""
import json
from pathlib import Path

import pytest

from variety_runner import GROUPS, screen

CRITERIA = json.loads(Path(__file__).with_name('CRITERIA.json').read_bytes())


def positive(snr=20.):
    return {'reference_energy': 1., 'error_energy': 10**(-snr/10),
            'target_absent_energy': .001, 'snr_status': 'finite', 'snr_db': snr,
            'latency_or_gain_fitted': False, 'sample_rate_hz': 44100,
            'events': [{'reference_attack_crossing_frame': 100,
                        'estimate_attack_crossing_frame': 100, 'attack_delay_frames': 0}]}


def absent(leak=0.):
    return {'reference_energy': 0., 'error_energy': leak, 'target_absent_energy': leak,
            'snr_status': 'zero_reference_energy', 'snr_db': None,
            'latency_or_gain_fitted': False, 'sample_rate_hz': 44100, 'events': []}


def test_measured_positive_five_groups_and_real_kick_improvement():
    metrics = {name: positive() for name in GROUPS}
    proxy = {**positive(12), 'estimate_is_isolated_kick': False}
    passed = screen(metrics, proxy, 5., CRITERIA)
    assert passed['engineering_screen_pass'] and len(passed['checks']) == 13
    assert passed['professional_or_general_music_quality_accepted'] is False
    # Adequate absolute SNR does not erase a failed source-separation benefit.
    metrics['kick'] = positive(14)
    failed = screen(metrics, proxy, 5., CRITERIA)
    assert not failed['engineering_screen_pass'] and failed['checks']['kick_snr']
    assert failed['checks']['kick_improvement'] is False


def test_negative_vocal_and_kick_leakage_combines_against_actual_mixture():
    metrics = {name: absent() for name in GROUPS}
    metrics['nonkick_percussion'] = positive()
    metrics['vocals'] = absent(.006)
    metrics['kick'] = absent(.006)
    failed = screen(metrics, {'estimate_is_isolated_kick': False}, 1., CRITERIA)
    assert not failed['engineering_screen_pass']
    assert failed['combined_zero_target_energy_fraction'] == .012
    assert 'kick_improvement' not in failed['checks']
    assert set(failed['zero_target_groups']) == {'vocals', 'melodic', 'bass', 'kick'}


def test_single_kick_retention_never_claims_removal_of_nonexistent_snare():
    metrics = {name: absent() for name in GROUPS}
    metrics['kick'] = positive(25)
    proxy = {**positive(40), 'estimate_is_isolated_kick': False}
    result = screen(metrics, proxy, 1., CRITERIA)
    assert result['engineering_screen_pass'] and 'kick_improvement' not in result['checks']
    metrics['kick']['events'][0]['estimate_attack_crossing_frame'] = 1000
    metrics['kick']['events'][0]['attack_delay_frames'] = 900
    assert not screen(metrics, proxy, 1., CRITERIA)['checks']['kick_crossings']
    metrics['kick']['events'][0]['estimate_attack_crossing_frame'] = None
    assert not screen(metrics, proxy, 1., CRITERIA)['checks']['kick_crossings']


def test_fitted_and_empty_infinite_snr_are_rejected_not_promoted():
    metrics = {name: absent() for name in GROUPS}
    metrics['bass'] = positive()
    metrics['bass']['latency_or_gain_fitted'] = True
    with pytest.raises(ValueError, match='Fitted metrics'):
        screen(metrics, {}, 1., CRITERIA)
    metrics['bass']['latency_or_gain_fitted'] = False
    metrics['vocals']['snr_status'] = 'exact_zero_error'
    with pytest.raises(ValueError, match='empty reference'):
        screen(metrics, {}, 1., CRITERIA)
