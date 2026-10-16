"""Automatic short-opening regression controls; execute only in cloud CI."""
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

import test_reference_handoff as H
import test_runner as B

D = B.D


def passing_audit(*args):
    return {'status': 'passed_engineering_policy', 'momentary_delta_lu': 0.,
            'short_term_delta_lu': 0., 'maximum_boundary_delta_lu': 3.,
            'meter': {'summary': {'true_peak_dbfs': -6.}}, 'software_seam': True}


def short_seam(tmp_path, monkeypatch):
    import djai.intro_preparation as IP
    job, arrays, state = B.render_seam(tmp_path, monkeypatch)
    state['cue'].update(cue_source_frame=38808, onset_frame=38808)
    monkeypatch.setattr(D, 'load_reference', lambda repo: H.R)
    monkeypatch.setattr(IP, 'audit_intro_handoff', passing_audit)
    return job, arrays, state


def test_real_meter_old_50ms_exit_fails_but_measured_prefix_adapts_without_body_edit(tmp_path, monkeypatch):
    import djai.intro_audio as IA
    import djai.intro_preparation as IP
    rate = 8000
    frames = 16 * rate
    phase = np.arange(frames, dtype=np.float64) / rate
    tone = np.sin(2 * np.pi * 250 * phase)
    base = np.column_stack((.2 * tone, .2 * tone)).astype(np.float32)
    effect = np.zeros_like(base)
    preroll = (.02 / .2 * base[:round(.8 * rate)]).astype(np.float32)
    count = round(3.2 * rate)
    reference = base[:count].copy()
    reference *= np.float32(.13 / .2)
    reference[:round(.4 * rate)] *= np.float32(.06 / .13)
    frozen = [x.tobytes() for x in (base, effect, preroll, reference)]
    old, _ = IA.assemble_prefix(base, effect, preroll, 14 * rate,
                               base_fade_frames=round(.05 * rate))
    old_path = tmp_path / 'old-50ms.wav'
    sf.write(old_path, np.concatenate((old, reference)), rate, subtype='FLOAT')
    old_audit = IP.audit_intro_handoff(old_path, len(base))
    assert old_audit['status'] == 'failed'
    assert old_audit['momentary_delta_lu'] < -3.
    original_audit = IP.audit_intro_handoff
    attempts = []
    def measured(path, cue):
        report = original_audit(path, cue)
        attempts.append({'candidate': Path(path).name, 'status': report['status'],
                         'M': report.get('momentary_delta_lu'), 'S': report.get('short_term_delta_lu')})
        return report
    monkeypatch.setattr(IP, 'audit_intro_handoff', measured)
    # This abrupt fixture was confirmed unsupported by all nine unchanged
    # candidates in cloud run38900598547. Retain it as a fail-closed negative.
    with pytest.raises(ValueError, match='No bounded groove fade passes'):
        IP.prepare_prefix_with_level_review(base, effect, preroll, rate,
            14 * rate, 4, reference, defer_output_headroom=True)
    assert len(attempts) == 9
    assert frozen == [x.tobytes() for x in (base, effect, preroll, reference)]
    # A separate analytic opening rises over two seconds. Its first three
    # seconds have the reversed amplitude envelope of the preceding three
    # seconds with a full final-bar fade; no renderer output defines this source.
    preroll = np.empty((0, 2), np.float32)
    rise = 2 * rate
    envelope = np.ones(count, np.float64)
    envelope[:rise] = np.sin(np.linspace(0., np.pi / 2, rise))
    reference = (base[:count].astype(np.float64) * envelope[:, None]).astype(np.float32)
    frozen = [x.tobytes() for x in (base, effect, preroll, reference)]
    old, _ = IA.assemble_prefix(base, effect, preroll, 14 * rate,
                               base_fade_frames=round(.05 * rate))
    old_path = tmp_path / 'joinable-old-50ms.wav'
    sf.write(old_path, np.concatenate((old, reference)), rate, subtype='FLOAT')
    assert original_audit(old_path, len(base))['status'] == 'failed'
    attempts.clear()
    try:
        prefix, junction = IP.prepare_prefix_with_level_review(base, effect, preroll, rate,
            14 * rate, 4, reference, defer_output_headroom=True)
    except ValueError:
        pytest.fail('Analytic joinable fixture failed unchanged real meter: ' + repr(attempts))
    new_path = tmp_path / 'measured.wav'
    sf.write(new_path, np.concatenate((prefix, reference)), rate, subtype='FLOAT')
    fresh = IP.audit_intro_handoff(new_path, len(base))
    assert fresh['status'] == 'passed_engineering_policy'
    assert abs(fresh['momentary_delta_lu']) <= 3. and abs(fresh['short_term_delta_lu']) <= 3.
    assert junction['level_review']['accepted_base_fade_frames'] > round(.05 * rate)
    assert np.array_equal(prefix[:14 * rate], base[:14 * rate])
    saved, saved_rate = sf.read(new_path, dtype='float32', always_2d=True)
    assert saved_rate == rate and np.array_equal(saved[len(base):], reference)
    assert frozen == [x.tobytes() for x in (base, effect, preroll, reference)]


def test_default_renderer_uses_measured_short_prefix_and_preserves_body_and_geometry(tmp_path, monkeypatch):
    import djai.intro_preparation as IP
    job, arrays, state = short_seam(tmp_path, monkeypatch)
    actual = IP.prepare_prefix_with_level_review
    calls = []
    def measured(base, effect, preroll, rate, final_bar, beats, reference, **kwargs):
        calls.append((preroll.copy(), rate, final_bar, beats, reference.copy(), kwargs))
        return actual(base, effect, preroll, rate, final_bar, beats, reference, **kwargs)
    monkeypatch.setattr(IP, 'prepare_prefix_with_level_review', measured)
    before = {name: value.tobytes() for name, value in arrays.items()}
    result = D.render_saved(job, tmp_path / 'render', review_policy='reference_engineering')
    assert len(calls) == 1
    preroll, rate, final_bar, beats, reference, kwargs = calls[0]
    assert np.array_equal(preroll, arrays['source'][:38808])
    assert np.array_equal(reference, arrays['source'][38808:38808 + 705600])
    assert (rate, final_bar, beats, kwargs) == (44100, 617400, 4, {'defer_output_headroom': True})
    junction = result['junction']
    assert junction['method'] == 'actual_short_opening_pickup_no_fabricated_source_preroll'
    assert junction['cue_output_frame'] == 705600 and junction['source_cue_frame'] == 38808
    assert junction['inserted_gap_frames'] == 0 and junction['source_pickup_available_frames'] == 38808
    assert junction['original_body_PCM_identity_before_global_gain'] is True
    assert junction['level_review']['status'] == 'passed_relative_levels_pending_output_headroom'
    assert result['short_opening_handoff']['fresh_saved_WAV_required'] is True
    assert result['short_opening_handoff']['saved_M_S_passed'] is True
    assert result['handoffs']['intro']['status'] == 'passed_engineering_policy'
    raw = state['masters'][0]['raw']
    body_end = state['selection']['previous_bar_frame']
    assert np.array_equal(raw[705600:705600 + body_end - 38808], arrays['source'][38808:body_end])
    assert len(state['masters']) == 1
    assert before == {name: value.tobytes() for name, value in arrays.items()}
    assert result['single_uniform_gain_no_compression'] is True
    assert result['musical_acceptance'] is result['professional_audio_review_passed'] is False


def test_no_measured_choice_refuses_before_master_without_50ms_fallback(tmp_path, monkeypatch):
    import djai.intro_preparation as IP
    job, _, state = short_seam(tmp_path, monkeypatch)
    def refuse(*args, **kwargs):
        raise ValueError('No bounded groove fade passes the local loudness and peak policies.')
    monkeypatch.setattr(IP, 'prepare_prefix_with_level_review', refuse)
    with pytest.raises(ValueError, match='short_opening_measured_prefix_refused'):
        D.render_saved(job, tmp_path / 'refused', review_policy='reference_engineering')
    assert state['masters'] == []
    assert not (tmp_path / 'refused/export/RESULT.json').exists()


@pytest.mark.parametrize('bad', [-3.01, 3.01, float('nan'), float('inf'), True, None])
def test_fresh_saved_short_handoff_cannot_publish_bad_numeric_measurements(tmp_path, monkeypatch, bad):
    import djai.intro_preparation as IP
    job, _, state = short_seam(tmp_path, monkeypatch)
    def audit(path, cue):
        result = passing_audit()
        if Path(path).name == 'full.wav':
            result['momentary_delta_lu'] = bad
        return result
    monkeypatch.setattr(IP, 'audit_intro_handoff', audit)
    with pytest.raises(ValueError, match='short_opening_saved_handoff_failed'):
        D.render_saved(job, tmp_path / 'bad-saved', review_policy='reference_engineering')
    assert len(state['masters']) == 1
    assert not (tmp_path / 'bad-saved/export/RESULT.json').exists()


def test_long_source_preroll_branch_keeps_existing_adapter_and_advisory_semantics(tmp_path, monkeypatch):
    import djai.intro_preparation as IP
    job, _, state = B.render_seam(tmp_path, monkeypatch, handoff_failure=True)
    monkeypatch.setattr(D, 'load_reference', lambda repo: H.R)
    def unexpected(*args, **kwargs):
        raise AssertionError('Long-opening branch must retain its existing adapter.')
    monkeypatch.setattr(IP, 'prepare_prefix_with_level_review', unexpected)
    result = D.render_saved(job, tmp_path / 'long', review_policy='reference_engineering')
    assert 'level_review' not in result['junction']
    assert 'short_opening_handoff' not in result
    assert result['handoffs']['intro']['status'] == 'failed_engineering_policy'
    assert result['cue']['cue_source_frame'] == 176400 and len(state['masters']) == 1
