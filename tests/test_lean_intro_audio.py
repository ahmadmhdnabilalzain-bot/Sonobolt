"""Observable PCM assembly contracts, not professional listening acceptance."""
import importlib
import importlib.util

import numpy as np
import pytest


def subject():
    # Missing production assembly is a test failure, not a collection error.
    assert importlib.util.find_spec('djai.lean.intro_audio') is not None
    return importlib.import_module('djai.lean.intro_audio')


def phrase():
    """Four unequal bars with syncopated, asymmetric original drum attacks."""
    drums = np.zeros((400, 2), dtype=np.float32)
    drums[[5, 38, 103, 177, 254, 321, 379]] = [.25, -.125]
    bass = np.full((400, 2), [.04, -.02], dtype=np.float32)
    other = np.full((400, 2), [.1, -.2], dtype=np.float32)
    return drums, bass, other


def test_irregular_original_groove_is_repeated_without_new_kicks():
    api = subject()
    drums, bass, other = phrase()
    before = [a.copy() for a in (drums, bass, other)]
    base, effect, info = api.make_intro(drums, bass, other, 8000, [0, 97, 204, 301, 400],
                                      accompaniment_policy='legacy_broad_gain_v1')
    assert base.shape == effect.shape == (800, 2)
    assert base.dtype == effect.dtype == np.float32
    assert np.array_equal(base[:400], base[400:])
    # Gains are hand-derived: bass+.08*other on non-drums frames, then .8*drums.
    assert base[0] == pytest.approx([.048, -.036])
    assert base[5] == pytest.approx([.248, -.136])
    assert np.flatnonzero(np.abs(base[:400, 0] - base[0, 0]) > .01).tolist() == [5, 38, 103, 177, 254, 321, 379]
    assert info['final_bar_start_frame'] == 701
    assert info['source_bar_offsets_frames'] == [0, 97, 204, 301, 400]
    assert info['repeated_phrase_sample_identity'] is True
    assert all(np.array_equal(old, new) for old, new in zip(before, (drums, bass, other)))


def test_new_intro_preserves_source_drums_and_bass_when_accompaniment_is_absent():
    api = subject()
    drums, bass, other = phrase()
    other.fill(0.)
    base, _, info = api.make_intro(drums, bass, other, 8000, [0,97,204,301,400])
    expected = (drums.astype(np.float64) + bass).astype(np.float32)
    assert np.array_equal(base[:400], expected)
    assert np.array_equal(base[:400], base[400:])
    assert info['accompaniment_policy'] == 'restrained_midband_v2'
    assert info['stem_gains']['drums'] == info['stem_gains']['bass'] == 1.


def test_quiet_accompaniment_is_preserved_instead_of_blanket_suppressed():
    api = subject()
    rate, frames = 8000, 8000
    clock = np.arange(frames)/rate
    other = np.repeat((.002*np.sin(2*np.pi*1000*clock))[:,None], 2, axis=1).astype(np.float32)
    drums = np.repeat((.1*np.sin(2*np.pi*1400*clock))[:,None], 2, axis=1).astype(np.float32)
    bass = np.zeros_like(other)
    base, _, info = api.make_intro(drums,bass,other,rate,[0,2000,4000,6000,8000])
    expected = (drums.astype(np.float64)+other).astype(np.float32)
    assert np.array_equal(base[:frames], expected)
    assert info['accompaniment_treatment']['mid_gain'] == 1.


def test_adaptive_mid_reduction_preserves_low_high_texture_and_stereo_polarity():
    api = subject()
    rate, frames = 16000, 16000
    clock = np.arange(frames)/rate
    low = .04*np.sin(2*np.pi*100*clock)
    middle = .12*np.sin(2*np.pi*1200*clock)
    high = .03*np.sin(2*np.pi*7000*clock)
    other = np.column_stack((low+middle+high, -(low+middle+high))).astype(np.float32)
    rhythm = np.column_stack((.02*np.sin(2*np.pi*1600*clock), .02*np.sin(2*np.pi*1600*clock))).astype(np.float32)
    shaped, info = api.restrain_accompaniment(other, rhythm, rate)
    spectrum = np.fft.rfft(shaped[:,0])
    control = np.fft.rfft(other[:,0])
    assert abs(spectrum[100]/control[100]) == pytest.approx(1., abs=1e-6)
    assert abs(spectrum[7000]/control[7000]) == pytest.approx(1., abs=1e-6)
    assert abs(spectrum[1200]/control[1200]) == pytest.approx(10**(-6/20), abs=1e-6)
    assert shaped[:,0] == pytest.approx(-shaped[:,1], abs=1e-8)
    assert info['mid_gain_db'] == pytest.approx(-6.)
    assert info['scope'] == 'broad_other_midband_not_isolated_melody'


@pytest.mark.parametrize('policy', ['invented', None, False, [], {}])
def test_unknown_accompaniment_policy_never_silently_uses_legacy_gain(policy):
    with pytest.raises(ValueError, match='accompaniment policy'):
        subject().make_intro(*phrase(),8000,[0,100,200,300,400],
                             accompaniment_policy=policy)


def test_legacy_policy_reproduces_historical_formula_only_when_explicit():
    api = subject()
    drums, bass, other = phrase()
    offsets = [0,100,200,300,400]
    legacy, _, info = api.make_intro(drums,bass,other,8000,offsets,
                                    accompaniment_policy='legacy_broad_gain_v1')
    expected = (.8*drums.astype(np.float64)+bass.astype(np.float64)
                +.08*other.astype(np.float64)).astype(np.float32)
    assert np.array_equal(legacy[:400],expected)
    assert info['accompaniment_policy'] == 'legacy_broad_gain_v1'
    current, _, _ = api.make_intro(drums,bass,other,8000,offsets)
    assert not np.array_equal(current,legacy)


def test_band_comparison_reports_absent_energy_as_unknown():
    api = subject()
    zero = np.zeros((8000,2),dtype=np.float32)
    info = api.instrumental_band_changes(zero,zero,8000)
    assert all(value is None for value in info['band_changes_db'].values())


def test_final_bar_effect_is_local_and_uses_original_drums():
    api = subject()
    drums, bass, other = phrase()
    base, effect, info = api.make_intro(drums, bass, other, 8000, [0, 100, 200, 300, 400])
    assert not np.any(effect[:700])
    assert np.any(effect[700:])
    silent_drums = np.zeros_like(drums)
    _, no_roll, _ = api.make_intro(silent_drums, bass, other, 8000, [0, 100, 200, 300, 400])
    assert not np.any(no_roll)
    assert info['effect_source'] == 'same_song_drums'


def test_intro_peak_scaling_preserves_repeat_and_stem_relative_levels():
    api = subject()
    drums, bass, other = phrase()
    base, _, info = api.make_intro(drums * 20, bass, other, 8000, [0, 100, 200, 300, 400])
    assert np.max(np.abs(base)) <= .800001
    assert np.array_equal(base[:400], base[400:])
    assert 0 < info['intro_gain'] < 1


@pytest.mark.parametrize('offsets', [[1,100,200,300,400], [0,100,100,300,400], [0,100,200,400], [0,100,200,300,399], [0,100,200,300,True]])
def test_invalid_bar_offsets_fail_before_assembly(offsets):
    api = subject()
    with pytest.raises(ValueError):
        api.make_intro(*phrase(), 8000, offsets)


@pytest.mark.parametrize('kind', ['mono', 'int', 'nan', 'mismatch', 'empty'])
def test_invalid_or_unaligned_stem_pcm_is_rejected(kind):
    api = subject()
    drums, bass, other = phrase()
    if kind == 'mono':
        drums = drums[:, 0]
    elif kind == 'int':
        drums = drums.astype(np.int16)
    elif kind == 'nan':
        drums[0, 0] = np.nan
    elif kind == 'mismatch':
        bass = bass[:-1]
    else:
        drums = drums[:0]
    with pytest.raises(ValueError):
        api.make_intro(drums, bass, other, 8000, [0,100,200,300,400])


@pytest.mark.parametrize('rate', [True, 0, 8000.0, float('nan')])
def test_invalid_sample_rate_is_rejected(rate):
    api = subject()
    with pytest.raises(ValueError):
        api.make_intro(*phrase(), rate, [0,100,200,300,400])


def test_nonzero_cue_puts_pickup_under_final_bar_and_keeps_body_bitidentical():
    api = subject()
    base = np.full((80, 2), .1, dtype=np.float32)
    effect = np.zeros_like(base)
    effect[72:78] = .02
    original = np.column_stack((np.arange(23)/100, -np.arange(23)/200)).astype(np.float32)
    before = [a.copy() for a in (base, effect, original)]
    output, info = api.join_on_cue(base, effect, original, 7, 70)
    assert output.shape == (96, 2)
    assert output.dtype == np.float32
    assert np.array_equal(output[:70], base[:70])
    assert np.array_equal(output[80:], original[7:])
    assert output[79] == pytest.approx(original[6])
    assert info['cue_output_frame'] == 80
    assert info['source_entry_frame'] == 7
    assert info['preroll_start_output_frame'] == 73
    assert info['post_cue_sample_identity'] is True
    assert info['inserted_gap_frames'] == 0
    assert all(np.array_equal(old,new) for old,new in zip(before,(base,effect,original)))


def test_zero_cue_retains_all_original_frames():
    api = subject()
    base = np.full((80, 2), .1, dtype=np.float32)
    original = np.full((13, 2), -.2, dtype=np.float32)
    output, info = api.join_on_cue(base, np.zeros_like(base), original, 0, 70)
    assert output.shape == (93, 2)
    assert np.array_equal(output[80:], original)
    assert info['preroll_frames'] == 0


def test_prefix_only_assembly_equals_full_join_prefix():
    api = subject()
    base = np.full((80, 2), .1, dtype=np.float32)
    effect = np.zeros_like(base)
    original = np.linspace(-.1,.1,46,dtype=np.float32).reshape(23,2)
    full, _ = api.join_on_cue(base, effect, original, 7, 70)
    prefix, info = api.assemble_prefix(base, effect, original[:7], 70)
    assert np.array_equal(prefix, full[:80])
    assert info['preroll_start_output_frame'] == 73


def test_long_source_pickup_keeps_its_last_bar_and_maps_cue_exactly():
    api = subject()
    base = np.full((80, 2), .1, dtype=np.float32)
    original = np.linspace(-.1,.1,46,dtype=np.float32).reshape(23,2)
    output, info = api.join_on_cue(base,np.zeros_like(base),original,11,70)
    assert output.shape == (92,2)
    assert info['preroll_frames'] == 10
    assert info['preroll_source_start_frame'] == 1
    assert info['preroll_start_output_frame'] == 70
    assert np.array_equal(output[80:],original[11:])
    assert output[79] == pytest.approx(original[10])


def test_non_float32_original_cannot_claim_bitidentical_float32_body():
    api = subject()
    base = np.full((80,2),.1,dtype=np.float32)
    original = np.full((23,2),.123456789123,dtype=np.float64)
    with pytest.raises(ValueError):
        api.join_on_cue(base,np.zeros_like(base),original,7,70)


@pytest.mark.parametrize('kind', ['outside_effect', 'cue_negative', 'cue_bool', 'cue_past_end', 'cue_at_end', 'bad_final_bar', 'nonfinite_original'])
def test_invalid_join_never_inserts_or_truncates_frames(kind):
    api = subject()
    base = np.full((80, 2), .1, dtype=np.float32)
    effect = np.zeros_like(base)
    original = np.full((23, 2), .2, dtype=np.float32)
    cue, start = 7, 70
    if kind == 'outside_effect':
        effect[69] = .001
    elif kind == 'cue_negative':
        cue = -1
    elif kind == 'cue_bool':
        cue = True
    elif kind == 'cue_past_end':
        cue = 24
    elif kind == 'cue_at_end':
        cue = 23
    elif kind == 'bad_final_bar':
        start = 80
    else:
        original[-1,0] = np.inf
    with pytest.raises(ValueError):
        api.join_on_cue(base,effect,original,cue,start)


def test_explicit_late_base_fade_retains_groove_until_its_declared_final_frames():
    api = subject()
    base = np.full((80, 2), .2, dtype=np.float32)
    effect = np.zeros_like(base)
    effect[78] = .01
    pickup = np.full((3, 2), .05, dtype=np.float32)
    originals = [value.copy() for value in (base, effect, pickup)]
    prefix, info = api.assemble_prefix(base, effect, pickup, 70, base_fade_frames=4)
    assert np.array_equal(prefix[:76], base[:76])
    # Four cosine fade positions, with the existing effect and pickup timeline.
    assert prefix[76] == pytest.approx(.2)
    assert prefix[77] == pytest.approx(.2 * np.cos(np.pi / 6))
    assert prefix[78] == pytest.approx(.2 * .5 + .01 + .05 * .5)
    assert prefix[79] == pytest.approx(.05)
    assert info['cue_output_frame'] == 80
    assert info['inserted_gap_frames'] == 0
    assert info['preroll_start_output_frame'] == 77
    assert all(np.array_equal(old, value) for old, value in zip(originals, (base, effect, pickup)))


@pytest.mark.parametrize('fade_frames', [True, 0, -1, 11, 2.0])
def test_explicit_base_fade_refuses_invalid_or_outside_final_bar_frames(fade_frames):
    api = subject()
    base = np.full((80, 2), .1, dtype=np.float32)
    with pytest.raises(ValueError):
        api.assemble_prefix(base, np.zeros_like(base), np.zeros((0, 2), dtype=np.float32),
                            70, base_fade_frames=fade_frames)


def test_melody_preroll_fades_only_other_and_preserves_the_vocal_pickup():
    """Known components let us check the mix, without a listening verdict."""
    api = subject()
    other = np.full((13, 2), [.24, -.12], dtype=np.float32)
    # Constant voice/drum residual must stay audible even at the fade start.
    residual = np.full((13, 2), [.15, .2], dtype=np.float32)
    original = (residual + other).astype(np.float32)
    originals = original.copy(), other.copy()
    shaped, info = api.fade_melody_preroll(original, other, 8000, protected_tail_frames=3)
    gains = np.ones(13)
    gains[:10] = .5 - .5 * np.cos(np.linspace(0., np.pi, 10))
    expected = (original.astype(np.float64) - other + other * gains[:, None]).astype(np.float32)
    assert shaped.dtype == np.float32
    assert shaped.shape == original.shape
    assert shaped == pytest.approx(expected, abs=4e-8)
    assert shaped[0] == pytest.approx(original[0] - other[0], abs=4e-8)
    assert np.array_equal(shaped[-3:], original[-3:])
    assert np.array_equal(shaped[9], original[9])
    assert np.array_equal(original, originals[0])
    assert np.array_equal(other, originals[1])
    assert info['melody_gain_start'] == 0.
    assert info['melody_gain_end'] == 1.
    assert info['fade_frames'] == 10
    assert info['protected_tail_frames'] == 3
    assert 'other' in info['method'].lower()
    assert 'exact_melody' not in info['method'].lower()


def test_antiphase_melody_preroll_uses_channels_without_mono_cancellation():
    api = subject()
    other = np.column_stack((np.full(17, .25), np.full(17, -.25))).astype(np.float32)
    original = other + np.float32(.05)
    shaped, info = api.fade_melody_preroll(original, other, 8000)
    assert shaped[0] == pytest.approx([.05, .05], abs=4e-8)
    assert np.array_equal(shaped[-1], original[-1])
    assert shaped[8] == pytest.approx([.175, -.075], abs=4e-8)
    assert info['fade_frames'] == 17


@pytest.mark.parametrize('kind', [
    'mono', 'mismatch', 'empty', 'integer', 'float64', 'nan', 'inf_other',
    'negative_tail', 'past_tail', 'bool_tail', 'fractional_tail',
    'bool_rate', 'low_rate', 'float_rate',
])
def test_invalid_melody_fade_inputs_are_rejected(kind):
    api = subject()
    original = np.full((13, 2), .2, dtype=np.float32)
    other = np.full((13, 2), .1, dtype=np.float32)
    tail, rate = 0, 8000
    if kind == 'mono':
        original = original[:, 0]
    elif kind == 'mismatch':
        other = other[:-1]
    elif kind == 'empty':
        original, other = original[:0], other[:0]
    elif kind == 'integer':
        original = original.astype(np.int16)
    elif kind == 'float64':
        other = other.astype(np.float64)
    elif kind == 'nan':
        original[0, 0] = np.nan
    elif kind == 'inf_other':
        other[-1, 1] = np.inf
    elif kind == 'negative_tail':
        tail = -1
    elif kind == 'past_tail':
        tail = 14
    elif kind == 'bool_tail':
        tail = True
    elif kind == 'fractional_tail':
        tail = 1.5
    elif kind == 'bool_rate':
        rate = True
    elif kind == 'low_rate':
        rate = 7999
    else:
        rate = 8000.
    with pytest.raises(ValueError):
        api.fade_melody_preroll(original, other, rate, protected_tail_frames=tail)


def sweep_drums():
    # A deterministic, source stereo texture; channel polarity must survive.
    t = np.arange(1024) / 8000.
    left = (.2 * np.sin(2 * np.pi * 1900 * t) * np.hanning(1024)).astype(np.float32)
    return np.column_stack((left, -left))


def test_source_drum_sweep_is_bounded_and_final_bar_only():
    api = subject()
    drums = sweep_drums()
    before = drums.copy()
    sweep, info = api.source_drum_sweep(drums, 8000, 4096, 3072)
    assert sweep.dtype == np.float32
    assert sweep.shape == (4096, 2)
    assert not np.any(sweep[:3072])
    assert np.array_equal(sweep[3072], [0., 0.])
    assert np.array_equal(sweep[-1], [0., 0.])
    assert np.any(sweep[3073:-1])
    assert np.max(np.abs(sweep)) <= .02500001
    assert sweep[:, 0] == pytest.approx(-sweep[:, 1], abs=1e-8)
    assert np.array_equal(drums, before)
    again, _ = api.source_drum_sweep(drums, 8000, 4096, 3072)
    assert np.array_equal(sweep, again)
    assert info['effect_source'] == 'same_song_drums'
    assert 'bandpass' in info['effect_method'].lower()


@pytest.mark.parametrize('level', [0., .2])
def test_source_drum_sweep_has_no_fallback_when_drums_have_no_high_frequencies(level):
    api = subject()
    drums = np.full((1024, 2), [level, -level], dtype=np.float32)
    sweep, _ = api.source_drum_sweep(drums, 8000, 4096, 3072)
    assert not np.any(sweep)


@pytest.mark.parametrize('kind', [
    'mono', 'empty', 'integer', 'nan', 'bad_rate', 'bool_rate',
    'zero_frames', 'bool_frames', 'fractional_frames', 'negative_start',
    'past_start', 'bool_start', 'fractional_start',
])
def test_invalid_source_sweep_inputs_are_rejected(kind):
    api = subject()
    drums = sweep_drums()
    rate, frames, start = 8000, 4096, 3072
    if kind == 'mono':
        drums = drums[:, 0]
    elif kind == 'empty':
        drums = drums[:0]
    elif kind == 'integer':
        drums = drums.astype(np.int16)
    elif kind == 'nan':
        drums[0, 0] = np.nan
    elif kind == 'bad_rate':
        rate = 0
    elif kind == 'bool_rate':
        rate = True
    elif kind == 'zero_frames':
        frames = 0
    elif kind == 'bool_frames':
        frames = True
    elif kind == 'fractional_frames':
        frames = 12.5
    elif kind == 'negative_start':
        start = -1
    elif kind == 'past_start':
        start = frames
    elif kind == 'bool_start':
        start = True
    else:
        start = 1.5
    with pytest.raises(ValueError):
        api.source_drum_sweep(drums, rate, frames, start)
