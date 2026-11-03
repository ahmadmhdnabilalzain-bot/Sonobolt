"""Synthetic checks of the transition-FX bank (djai.lean.fx).

These establish software behaviour (exact lengths, clean edges, level rule,
deterministic choice), not how the effects sound.
"""
import numpy as np
import pytest

from djai.lean import fx

RATE = 44100
FRAMES = RATE  # 1 s keeps the 40-preset sweep fast


@pytest.mark.parametrize("preset", fx.PRESETS, ids=lambda p: p.name)
def test_every_preset_renders_exact_clean_and_normalized(preset):
    frames = FRAMES + 37                      # odd length: exact count, not a hop multiple
    y = fx.render_fx(preset, frames, RATE, seed=3)
    assert y.shape == (frames, 2) and y.dtype == np.float32
    assert np.isfinite(y).all()
    peak = np.abs(y).max()
    assert peak <= 1.0 + 1e-6 and peak > 0.99
    first = np.sqrt(np.mean(y[: int(0.005 * RATE)] ** 2))
    assert first < 0.01                       # fades in from silence
    assert np.abs(y[-1]).max() < 1e-6        # ends exactly on the last frame
    if preset.family in ("uplifter", "whoosh", "reverse_swell", "tonal_riser", "combo", "sucker"):
        # risers stay up to the boundary: the end fade is <= 10 ms, not a long tail-off
        assert np.sqrt(np.mean(y[-int(0.020 * RATE):-int(0.010 * RATE)] ** 2)) > 0.05


def test_render_is_seeded_and_half_bar_lengths_work():
    a = fx.render_fx("up_white_bp_classic", 22050, RATE, seed=1)
    b = fx.render_fx("up_white_bp_classic", 22050, RATE, seed=1)
    c = fx.render_fx("up_white_bp_classic", 22050, RATE, seed=2)
    assert np.array_equal(a, b) and not np.array_equal(a, c)
    r = fx.render_fx("roll_snare_build", 11025, RATE, seed=0, beats=2)
    assert r.shape == (11025, 2) and np.abs(r[-1]).max() < 1e-6


def test_top_end_is_gentle_and_no_bass():
    y = fx.render_fx("up_white_bp_tight", FRAMES, RATE, seed=0).mean(axis=1)
    spec = np.abs(np.fft.rfft(y)) ** 2
    f = np.fft.rfftfreq(len(y), 1 / RATE)
    total = spec.sum()
    assert spec[f > 16000].sum() / total < 0.02
    assert spec[f < 60].sum() / total < 0.01


def _music(rng, frames, crest_spiky=True):
    x = rng.standard_normal((frames, 2)) * 0.1
    if crest_spiky:                           # kick-like spikes: high crest factor
        x[:: RATE // 4] += 0.9
    return x


@pytest.mark.parametrize("name", ["up_white_bp_classic", "whoosh_pass_by", "roll_snare_build",
                                  "rev_cluster_fifths", "down_tone_drop"])
def test_place_fx_level_relation_within_1db(name):
    rng = np.random.default_rng(0)
    music = _music(rng, 2 * RATE)
    y = fx.place_fx(fx.render_fx(name, 2 * RATE, RATE, seed=0), music, RATE, level_db=-14.0)
    rel = 20 * np.log10(fx.loudest_window_rms(y, RATE) / np.sqrt(np.mean(music ** 2)))
    assert abs(rel - (-14.0)) <= 1.0
    assert np.abs(y).max() <= 0.5 * np.abs(music).max() + 1e-6


def test_place_fx_peak_cap_wins_over_level():
    rng = np.random.default_rng(1)
    music = np.tile(np.sin(2 * np.pi * 220 * np.arange(RATE) / RATE)[:, None], (1, 2)) * 0.3
    y = fx.place_fx(fx.render_fx("roll_16th_steady", RATE, RATE, seed=0), music, RATE, level_db=0.0)
    assert np.abs(y).max() <= 0.5 * np.abs(music).max() + 1e-6
    rel = 20 * np.log10(fx.loudest_window_rms(y, RATE) / np.sqrt(np.mean(music ** 2)))
    assert rel < -1.0                         # cap reduced it below the requested 0 dB
    silent = fx.place_fx(fx.render_fx("whoosh_air", RATE, RATE, 0), np.zeros((RATE, 2)), RATE)
    assert np.isfinite(silent).all() and np.abs(silent).max() <= 0.5


def test_choose_fx_deterministic_varied_and_context_appropriate():
    for ctx in fx.CONTEXTS:
        picks = [fx.choose_fx(ctx, s) for s in range(30)]
        assert [p.name for p in picks] == [fx.choose_fx(ctx, s).name for s in range(30)]
        assert len({p.name for p in picks}) >= 5
        assert {p.family for p in picks} <= set(fx.CONTEXT_FAMILIES[ctx])
    assert {fx.choose_fx("outro_end", s).family for s in range(30)} <= {"reverse_swell", "downlifter"}
    with pytest.raises(ValueError):
        fx.choose_fx("bogus", 0)


def test_choose_fx_prefers_dark_presets_for_dark_songs():
    dark = [fx.choose_fx(c, s, brightness=900.0) for c in fx.CONTEXTS for s in range(25)]
    assert all(p.bright <= 0.5 for p in dark)
    bright = [fx.choose_fx("mix_last_bar", s, brightness=4000.0) for s in range(40)]
    assert max(p.bright for p in bright) > 0.5


def test_bank_size_and_families():
    assert len(fx.PRESETS) >= 32
    assert len(set(p.name for p in fx.PRESETS)) == len(fx.PRESETS)
    assert len(fx.FAMILIES) >= 6
    for fam in ("uplifter", "whoosh", "reverse_swell", "tonal_riser", "combo", "sucker", "roll",
                "downlifter"):
        assert fam in fx.FAMILIES
    assert all(0.0 <= p.bright <= 1.0 and 12000 <= p.lp_hz <= 14000 for p in fx.PRESETS)


def test_sweep_for_lengths_and_level():
    rng = np.random.default_rng(2)
    bar = 4 * RATE // 2                       # 120 BPM bar
    music = _music(rng, bar)
    y, p = fx.sweep_for("intro_end", bar, RATE, music, seed=4)
    assert y.shape == (bar // 2, 2)
    y2, p2 = fx.sweep_for("mix_last_bar", bar, RATE, music, seed=4)
    assert y2.shape == (bar, 2) and p2.family in fx.CONTEXT_FAMILIES["mix_last_bar"]
    assert np.abs(y2).max() <= 0.5 * np.abs(music).max() + 1e-6
    y3, _ = fx.sweep_for("outro_start", bar, RATE, music, seed=4, half_bar=True)
    assert y3.shape == (bar // 2, 2)
