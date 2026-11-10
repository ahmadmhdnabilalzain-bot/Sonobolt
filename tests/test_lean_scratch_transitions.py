"""Scratch transitions (``scratch_transitions``) on short synthesized songs: the golden rule, B on the grid, the dead 16th, the
pocket, the contrast and energy rules. Synthetic songs only; nothing here says a transition sounds good."""
import numpy as np
import pytest

from djai.lean import scratch_demo as D
from djai.lean import scratch_transitions as X

SR = X.SR


@pytest.fixture(scope="module")
def songs():
    return dict(a=D.song("A", 96, 3), a_outro=D.song("A", 96, 3, outro_last=True), b=D.song("B", 96, 3, intro_bars=1),
                b125=D.song("B", 125, 3))


def short(fn, *args, **kw):
    return fn(*args, context_bars=1, b_bars=1, **kw)


def test_power_in_obeys_the_golden_rule_and_lands_b_on_the_grid(songs):
    tr = short(X.power_in, songs["a_outro"], 2, songs["b"])
    r = tr.report
    assert not r["busy"]
    assert r["golden_ok"] and 60.0 <= r["gap_ms_measured"] <= 66.0
    assert r["b_on_grid"] and abs(r["b_beat1_error_ms"]) <= 1.0
    assert r["pocket_ok"] and r["level_ok"]
    assert -6.1 <= r["scratch_vs_music_db"] <= 0.1
    assert (1.0 <= r["pocket_db"] <= 2.0) or not r["pocket_applied"]
    assert r["energy_ok"]
    assert r["true_peak_db"] <= -1.0
    scratch = np.abs(tr.parts["scratch"]).max(axis=1)
    i = int(round((tr.tb - 0.060) * SR))
    assert scratch[i:int(round(tr.tb * SR))].max() < 10 ** (-60 / 20)     # the crackle bed stops there too
    assert tr.parts["a"][int(round(tr.tb * SR)):].max() == 0.0


@pytest.mark.parametrize("gap", [30.0, 120.0])
def test_the_gap_is_a_parameter(songs, gap):
    tr = short(X.power_in, songs["a_outro"], 2, songs["b"], rules=X.Rules(gap_ms=gap))
    assert tr.report["golden_ok"] and gap <= tr.report["gap_ms_measured"] <= gap + 20.0


def test_contrast_rule_makes_a_busy_outgoing_song_minimal_and_dry(songs):
    tr = short(X.power_in, songs["a"], 2, songs["b"])
    r = tr.report
    assert r["busy"] and r["sends"] == dict(reverb=False, throw=False)
    assert r["scratch"]["tones"] == 3
    assert not tr.parts["scratch_reverb"].any() and not tr.parts["throw"].any()
    with pytest.raises(ValueError, match="contrast"):
        short(X.throw_fade, songs["a"], 2, songs["b"])


def test_backspin_leaves_one_dead_sixteenth_then_b_on_the_grid(songs):
    for b in (songs["b125"], songs["b"]):
        tr = short(X.backspin, songs["a"], 2, b)
        r = tr.report
        T = 60 / 96 / 4
        m = np.abs(tr.audio).max(axis=1)
        assert m[int(round((tr.tb - T) * SR)):int(round(tr.tb * SR))].max() == 0.0
        assert m[int(round((tr.tb - T) * SR)) - int(0.05 * SR):int(round((tr.tb - T) * SR))].max() > 0
        assert r["silent_16th"] and r["b_on_grid"] and r["pocket_ok"] and r["level_ok"]
        assert -5.0 <= r["scratch"]["start_speed"] <= -4.0
        assert m[int(round(tr.tb * SR)):int(round(tr.tb * SR)) + 50].max() > 0.05
    with pytest.raises(ValueError):
        short(X.backspin, songs["a"], 2, songs["b"], start_speed=-7.0)


def test_cut_bridge_cuts_with_a_fade_and_ramps_to_b(songs):
    tr = short(X.cut_bridge, songs["a"], 2, songs["b125"])
    r = tr.report
    assert r["golden_ok"] and r["b_on_grid"] and r["demo_only"]
    a = np.abs(tr.parts["a"]).max(axis=1)
    cut = 1 * 2.5 + 3 * 60 / 96
    i = int(round(cut * SR))
    assert a[i:].max() == 0.0
    tail = a[i - int(0.004 * SR):i]
    assert tail[-5:].max() < 0.1 * max(a[i - int(0.05 * SR):i - int(0.004 * SR)].max(), 1e-9)
    bridge = tr.tb - cut
    k = (125 - 96) / 16
    assert bridge == pytest.approx(15 / k * np.log(125 / 96), abs=1 / SR)


def test_tape_stop_and_throw_fade(songs):
    tr = short(X.tape_stop, songs["a"], 2, songs["b"])
    assert tr.report["golden_ok"] and tr.report["b_on_grid"] and tr.report["spin_end_speed"] >= 1.8
    tr = short(X.throw_fade, songs["a_outro"], 2, songs["b"])
    r = tr.report
    assert r["golden_ok"] and r["b_on_grid"] and r["pocket_ok"] and r["level_ok"]
    assert tr.parts["throw"][int(round(tr.tb * SR)):].any()          # the echo runs into B
    assert r["throw_tail_bars_to_minus60dB"] > 0.5


def test_power_in_needs_matched_tempos(songs):
    with pytest.raises(ValueError, match="same tempo"):
        short(X.power_in, songs["a"], 2, songs["b125"])


def test_onset_density_is_absolute_not_normalised(songs):
    bar = songs["a"].audio[:int(2.5 * SR)]
    assert X.onset_density(bar) > 4.5
    assert X.onset_density(bar * 1e-4) == 0.0
    assert X.onset_density(songs["a_outro"].audio[int(5 * SR):int(7.5 * SR)]) < 2.0


def test_crash_and_sweep_are_made_here():
    c = X.synth_crash()
    assert c.shape[1] == 2 and np.abs(c).max() == pytest.approx(1.0)
    x = np.random.default_rng(0).standard_normal((SR, 2))
    y = X.sweep_hpf(x, 200.0, 2500.0)
    f = np.fft.rfftfreq(4410, 1 / SR)
    low = lambda s: np.sum(np.abs(np.fft.rfft(s[:, 0]))[(f > 100) & (f < 400)] ** 2)   # noqa: E731
    assert low(y[-4410:]) < 0.05 * low(y[:4410])


def test_level_rule_keeps_the_scratch_inside_the_music(songs):
    rules = X.Rules(pocket_db=1.5)
    for fn, a in ((X.power_in, songs["a_outro"]), (X.power_in, songs["a"]), (X.tape_stop, songs["a"])):
        r = short(fn, a, 2, songs["b"], rules=rules).report
        assert -6.1 <= r["scratch_vs_music_db"] <= 0.1
        assert r["pocket_applied"] == (1.0 <= r["pocket_db"] <= 2.0) or not r["pocket_applied"]
