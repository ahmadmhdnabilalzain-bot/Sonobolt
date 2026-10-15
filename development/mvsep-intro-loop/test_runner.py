"""Prospective cloud controls; importing this file locally is not authorized."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

spec = importlib.util.spec_from_file_location('saved_pair_adapter', Path(__file__).with_name('runner.py'))
D = importlib.util.module_from_spec(spec)
spec.loader.exec_module(D)


def pair(bars=4, width=128):
    x = np.linspace(0, 20, bars*width, dtype=np.float32)
    drums = np.column_stack((.1*np.sin(x), .08*np.sin(x))).astype(np.float32)
    return drums, np.zeros_like(drums), [i*width for i in range(bars+1)]


def test_four_bars_repeat_exactly_with_no_fake_bass():
    drums, other, offsets = pair()
    base, report = D.pair_intro(drums, other, 8000, offsets)
    assert np.array_equal(base, np.concatenate((drums, drums)))
    assert report['input_roles'] == ['drums', 'other']
    assert report['repeat_sample_identity'] and report['no_placeholder_stems']
    assert report['final_bar_start_frame'] == 7*128


def test_eight_stable_bars_copy_once_in_order():
    drums, other, offsets = pair(8)
    base, report = D.pair_intro(drums, other, 8000, offsets)
    assert np.array_equal(base, drums)
    assert report['method'] == 'single_supplied_stable_eight_bar_phrase'
    assert report['repeat_sample_identity'] is None


def test_unstable_eight_uses_only_stable_first_four_twice():
    drums, other, offsets = pair(8)
    offsets[-2] += 20
    base, report = D.pair_intro(drums, other, 8000, offsets)
    assert np.array_equal(base, np.concatenate((drums[:512], drums[:512])))
    assert report['eight_bar_donor_geometrically_stable'] is False


def test_unstable_four_and_malformed_offsets_refuse():
    drums, other, offsets = pair()
    for bad in ([0, 100, 256, 384, 512], [0, 128, 256, 384, 511],
                [0, 128, 128, 384, 512], [0, True, 256, 384, 512]):
        with pytest.raises(ValueError):
            D.pair_intro(drums, other, 8000, bad)


def test_wrong_native_geometry_and_dtype_refuse_without_crop_pad():
    drums, other, offsets = pair()
    for bad in (other[:-1], other[:, :1], other.astype(np.float64)):
        with pytest.raises(ValueError):
            D.pair_intro(drums, bad, 8000, offsets)


def test_nonfinite_or_excessive_PCM_refuses():
    drums, other, offsets = pair()
    for invalid in (np.nan, np.inf, 1e7):
        bad = other.copy(); bad[0, 0] = invalid
        with pytest.raises(ValueError):
            D.pair_intro(drums, bad, 8000, offsets)


def test_other_midband_reuses_six_dB_ceiling_not_legacy_broad_gain():
    frames = 8000
    t = np.arange(frames)/8000
    other = np.column_stack((.4*np.sin(2*np.pi*1000*t),)*2).astype(np.float32)
    drums = np.zeros_like(other)
    base, report = D.pair_intro(drums, other, 8000, [0,2000,4000,6000,8000])
    treatment = report['accompaniment_treatment']
    assert -6.000001 <= treatment['mid_gain_db'] <= 0
    assert treatment['maximum_mid_attenuation_db'] == 6
    assert treatment['mid_gain'] > .5 and np.max(np.abs(base)) > .19


def test_nonrhythmic_effect_is_only_final_bar_and_zero_at_cue():
    t = np.linspace(0, 10, 200, dtype=np.float32)
    whoosh = np.column_stack((np.sin(t), np.sin(t))).astype(np.float32)
    effect, report = D.fit_whoosh(whoosh, 48000, 800, 700)
    assert not np.any(effect[:700])
    assert not np.any(effect[700]) and not np.any(effect[-1])
    assert np.any(effect[701:-1]) and np.max(np.abs(effect)) <= .025001
    assert report['target_frames'] == 100 and report['source_BPM'] is None
    assert report['beatlocked_roll_activated'] is False


def test_silent_effect_or_invalid_final_bar_refuses():
    with pytest.raises(ValueError):
        D.fit_whoosh(np.zeros((200,2), np.float32), 48000, 800, 700)
    with pytest.raises(ValueError):
        D.fit_whoosh(np.ones((200,2), np.float32), 48000, 800, 800)


def test_join_preserves_whole_body_and_accepted_pickup_clock():
    drums, other, offsets = pair()
    base, report = D.pair_intro(drums, other, 8000, offsets)
    source = np.arange(4000, dtype=np.float32).reshape(2000,2)/10000
    output, junction = D.join_pair(base, np.zeros_like(base), source,
        np.zeros_like(source), 800, report['final_bar_start_frame'], 32)
    assert np.array_equal(output[len(base):], source[800:])
    assert np.array_equal(output[len(base)-1], source[799])
    assert len(output) == len(base)+len(source)-800
    assert junction['source_preroll_start_frame'] == 672
    assert junction['inserted_gap_frames'] == 0
    assert junction['original_mix_pickup_separate_from_two_stem_base']


def test_join_rejects_effect_outside_last_bar_or_unavailable_pickup():
    drums, other, offsets = pair()
    base, report = D.pair_intro(drums, other, 8000, offsets)
    source = np.zeros((2000,2), np.float32)
    effect = np.zeros_like(base); effect[0] = .1
    with pytest.raises(ValueError):
        D.join_pair(base, effect, source, source.copy(), 800, 896, 32)
    with pytest.raises(ValueError):
        D.join_pair(base, np.zeros_like(base), source, source.copy(), 100, 896, 32)


def test_release_checks_every_body_sample_after_one_constant_gain():
    source = np.linspace(-.5,.5,4000, dtype=np.float32).reshape(2000,2)
    body = (source[500:].astype(np.float64)*.7).astype(np.float32)
    saved = np.concatenate((np.zeros((400,2),np.float32),body))
    report = D.verify_release(source, saved, 400, 500, .7)
    assert report['every_body_frame_verified'] and report['inserted_gap_frames'] == 0
    assert report['body_saved_PCM_sha256'] == report['body_expected_PCM_sha256']
    saved[-1,0] += .001
    with pytest.raises(ValueError):
        D.verify_release(source, saved, 400, 500, .7)


def test_release_refuses_sample_peak_above_minus3():
    source = np.ones((2000,2),np.float32)*.9
    with pytest.raises(ValueError):
        D.verify_release(source, source[500:].copy(), 0, 500, 1.)


def test_private_URL_relationships_origin_roles_and_queries():
    base = '20000101000000-aabbccddee-controlled'
    urls = {'source': 'https://de2.mvsep.com/storage/temp/aa/'+base+'.mp3',
        **{role:'https://de2.mvsep.com/storage/processed/aa/'+base+'_bs6stem_mt_0_'+role+'.mp3?dl=local.mp3'
           for role in ('drums','other')}}
    assert D.validate_urls(urls) == urls
    for role, bad in [('source', urls['source'].replace('https:', 'http:')),
                      ('source', urls['source'].replace('de2.mvsep.com', 'attacker.invalid')),
                      ('drums', urls['other']), ('other', urls['other']+'&token=secret'),
                      ('source', urls['source'].replace('/aa/', '/bb/'))]:
        changed = dict(urls); changed[role] = bad
        with pytest.raises(ValueError):
            D.validate_urls(changed)


def test_real_saved_levels_preserve_existing_point3LU_and_3LU_handoff(tmp_path):
    rate = 44100
    t = np.arange(rate*14)/rate
    source = np.column_stack((.12*np.sin(2*np.pi*440*t),)*2).astype(np.float32)
    base = np.tile(source[:rate*4]*np.float32(.5), (2,1))
    effect = np.zeros_like(base)
    base, effect, levels = D.match_intro_levels(base, effect, source[rate*2:rate*6], rate,
                                               defer_output_headroom=True)
    raw, _ = D.join_pair(base, effect, source, np.zeros_like(source), rate*2, rate*7, rate//4)
    path = tmp_path/'handoff.wav'; sf.write(path, raw, rate, subtype='FLOAT')
    report = D.audit_intro_handoff(path, len(base))
    assert abs(levels['matched_reference_delta_lu']) <= .3
    assert report['status'] == 'passed_engineering_policy'
    assert abs(report['momentary_delta_lu']) <= 3 and abs(report['short_term_delta_lu']) <= 3


def test_real_WAV_and_encoded_MP3_peak_copy_meet_minus3_without_dynamics(tmp_path):
    rate = 44100
    t = np.arange(rate*4)/rate
    original = np.column_stack((.95*np.sin(2*np.pi*997*t),)*2).astype(np.float32)
    path = tmp_path/'raw.wav'; sf.write(path, original, rate, subtype='FLOAT')
    result = D.master_peak_copy(path, tmp_path/'master', ceiling_dbfs=-3., export_mp3=True)
    assert 0 < result['applied_gain_linear'] <= 1
    assert result['limiting_or_compression'] is False
    assert result['wav_levels']['true_peak_dbfs'] <= -3
    assert result['mp3_levels']['true_peak_dbfs'] <= -3
    assert result['mp3_decoded_sample_peak']['sample_peak_linear'] <= 10**(-3/20)
    saved, saved_rate = sf.read(result['wav_path'], dtype='float32', always_2d=True)
    assert saved_rate == rate
    expected = (original.astype(np.float64)*result['applied_gain_linear']).astype(np.float32)
    assert np.array_equal(saved, expected)


def test_opt_in_quiet_peak_normalization_boosts_WAV_MP3_and_preserves_every_body_frame(tmp_path):
    from djai.quality import peak_copy_gain, audit_peak_copy_pcm
    rate = 44100
    t = np.arange(rate*4)/rate
    original = np.column_stack((.01*np.sin(2*np.pi*997*t),
                                .007*np.sin(2*np.pi*997*t))).astype(np.float32)
    path = tmp_path/'quiet.wav'; sf.write(path, original, rate, subtype='FLOAT')
    before = path.read_bytes()
    assert peak_copy_gain(-40.)['gain_linear'] == 1.
    assert peak_copy_gain(-40., normalize_peak=True)['gain_linear'] > 1
    with pytest.raises(ValueError):
        D.apply_uniform_output_gain(original, 2.)
    with pytest.raises(ValueError):
        audit_peak_copy_pcm(path, path, 2.)
    for bad in (1, 0, None, 'yes'):
        with pytest.raises(ValueError):
            peak_copy_gain(-40., normalize_peak=bad)
        with pytest.raises(ValueError):
            D.apply_uniform_output_gain(original, 2., allow_boost=bad)
        with pytest.raises(ValueError):
            audit_peak_copy_pcm(path, path, 2., allow_boost=bad)
        with pytest.raises(ValueError):
            D.master_peak_copy(path, tmp_path/'invalid-flag', normalize_peak=bad)
    for invalid in (0., -1., float('inf'), float('nan'), True):
        with pytest.raises(ValueError):
            D.apply_uniform_output_gain(original, invalid, allow_boost=True)
    result = D.master_peak_copy(path, tmp_path/'normalized', normalize_peak=True)
    gain = result['applied_gain_linear']
    assert result['normalize_peak'] is True and gain > 1
    assert result['method'] == 'whole_file_constant_peak_normalization'
    assert result['lufs_normalization'] is False and result['limiting_or_compression'] is False
    for key in ('wav_levels', 'mp3_levels'):
        assert -3.5 <= result[key]['true_peak_dbfs'] <= -3.
    assert result['mp3_decoded_sample_peak']['sample_peak_linear'] <= 10**(-3/20)
    saved, actual_rate = sf.read(result['wav_path'], dtype='float32', always_2d=True)
    expected = (original.astype(np.float64)*gain).astype(np.float32)
    assert actual_rate == rate and np.array_equal(saved, expected)
    assert result['pcm_audit']['uniform_gain_equivalence']
    assert not result['pcm_audit']['source_float32_pcm_identity']
    audit = D.verify_release(original, saved, 0, 0, gain)
    assert audit['every_body_frame_verified'] and audit['body_gain_linear'] > 1
    assert path.read_bytes() == before
