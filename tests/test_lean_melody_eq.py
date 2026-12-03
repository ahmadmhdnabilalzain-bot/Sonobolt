"""Melody taming in the overlaps (DJAI-113): measured per band and bar, dipped where it
collides, gone by the end of the transition; the critic's peak band collision check.
Synthetic tones: these tests establish the rule's behaviour, not how it sounds."""
import numpy as np
import pytest

from djai.lean.ears.clashes import COLLIDE_DB, band_collision
from djai.lean.mix import MEL_BAND_HZ, Deck, key_rule, melody_dips, plan, render

RATE = 22050
BAR = 2 * RATE
BARS = np.arange(9) * BAR


def tone(hz, amp, n=8 * BAR):
    t = np.arange(n) / RATE
    return (amp * np.sin(2 * np.pi * hz * t))[:, None].repeat(2, 1).astype(np.float32)


def band_of(hz):
    return int(np.searchsorted(MEL_BAND_HZ, hz)) - 1


def pow_at(x, hz):
    x = np.asarray(x, np.float64)
    if x.ndim == 2:
        x = x.mean(axis=1)
    X = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    k = int(round(hz * len(x) / RATE))
    return float(X[k - 3:k + 4].sum())


def dips(mel, out, dist=2, **kw):
    return melody_dips(mel, BARS, out, BARS, dist, RATE, **kw)


def _clashing():
    """Melody: strong 1 kHz over a quiet 250 Hz; outgoing: a quieter 1 kHz and a loud 250 Hz."""
    return tone(1000, 0.3) + tone(250, 0.02), tone(1000, 0.1) + tone(250, 0.3)


def test_dips_the_clashing_peak_and_leaves_the_rest():
    mel, out = _clashing()
    cut, row = dips(mel, out)
    by_band = row["dip_db_by_band"]
    assert by_band[band_of(1000)] > 3.0
    assert by_band[band_of(250)] == 0.0 and by_band[band_of(5000)] == 0.0
    res = mel[:len(cut)] - cut
    mid = slice(2 * BAR, 6 * BAR)
    assert pow_at(res[mid], 1000) < pow_at(mel[mid], 1000) * 10 ** (-3.0 / 10)
    assert pow_at(res[mid], 250) == pytest.approx(pow_at(mel[mid], 250), rel=0.15)


def test_no_clash_no_dip():
    mel, out = tone(1000, 0.01), tone(1000, 0.3) + tone(250, 0.3)     # masked
    cut, row = dips(mel, out)
    assert row["max_dip_db"] == 0.0 and row["bands_dipped"] == 0
    assert np.abs(cut).max() < 1e-6


def test_nothing_to_meet_no_dip():
    mel = tone(1000, 0.3) + tone(250, 0.02)
    assert dips(mel, tone(4000, 0.3))[1]["dip_db_by_band"][band_of(1000)] == 0.0


def test_empty_melody_is_harmless():
    cut, row = dips(np.zeros((8 * BAR, 2), np.float32), tone(1000, 0.3))
    assert row["max_dip_db"] == 0.0 and np.abs(cut).max() == 0.0


def test_more_key_distance_more_dip():
    mel, out = _clashing()
    got = [dips(mel, out, d)[1]["dip_db_by_band"][band_of(1000)] for d in (1, 2, 5)]
    assert got[0] < got[1] < got[2]


def test_dip_follows_the_outgoing_song_and_is_gone_by_the_end():
    mel, out = _clashing()
    out[4 * BAR:] = 0.0                             # outgoing gone after bar 4
    cut, row = dips(mel, out)
    by_bar = row["dip_db_by_bar"]
    assert by_bar[1] > 3.0 and by_bar[6] == 0.0 and by_bar[7] == 0.0
    still = np.ones_like(out)
    cut2, _ = dips(mel, _clashing()[1] * still)
    end = 8 * BAR - RATE // 20
    assert np.abs(cut2[end:]).max() < 0.15 * np.abs(cut2[3 * BAR:4 * BAR]).max()


def _deck(name, cam, **ov):
    nb, t = 30, np.arange(30 * BAR) / RATE
    other = (0.2 * np.sin(2 * np.pi * 1000 * t))[:, None].repeat(2, 1).astype(np.float32)
    x = other + (0.1 * np.sin(2 * np.pi * 60 * t))[:, None].repeat(2, 1).astype(np.float32)
    return Deck(name, x, np.zeros_like(x), [k * BAR for k in range(nb + 1)], 120.0, 4,
                info={"camelot": cam, "choruses": [], "overrides": ov}, intro_other=other[:8 * BAR].copy())


def _render(tmp_path, cam_a, cam_b, **ov):
    a, b = _deck("A", cam_a), _deck("B", cam_b, **ov)
    a.exit_bar = 20
    p = plan([a, b], overlap=8, rate=RATE)
    rep = render([a, b], p, tmp_path, rate=RATE)
    o0 = int(round(rep["bar_bounds_s"][p["starts"][1]] * RATE))
    return rep, np.load(tmp_path / "deck_tracks.npy")[1], o0, b


@pytest.mark.slow
def test_render_reports_dips_and_the_song_ends_at_its_normal_sound(tmp_path):
    rep, on, o0, b = _render(tmp_path / "on", "8A", "9A")
    row = rep["melody_dips"][0]
    assert (row["from"], row["to"], row["key_distance"]) == ("A", "B", 1)
    assert not b.info["key_rule"]["other_applied"]
    assert row["applied"] and row["max_dip_db"] > 0 and row["band_hz"]
    _, off, _, _ = _render(tmp_path / "off", "8A", "9A", melody_eq="off")
    assert pow_at(on[o0 + 2 * BAR:o0 + 6 * BAR], 1000) < pow_at(off[o0 + 2 * BAR:o0 + 6 * BAR], 1000)
    # past the transition the deck is untouched by the EQ
    assert np.allclose(on[o0 + 8 * BAR + 2048:o0 + 12 * BAR], off[o0 + 8 * BAR + 2048:o0 + 12 * BAR], atol=1e-3)


@pytest.mark.slow
def test_melody_eq_off_is_reported(tmp_path):
    rep, *_ = _render(tmp_path, "8A", "9A", melody_eq="off")
    assert rep["melody_dips"][0]["applied"] is False and rep["melody_dips"][0]["reason"] == "melody_eq off"


@pytest.mark.slow
def test_force_keeps_the_hard_key_rule(tmp_path):
    rep, *_, b = _render(tmp_path, "8A", "9A", key_rule="force")
    assert b.info["key_rule"]["other_applied"]
    assert rep["melody_dips"][0]["reason"] == "key rule: drums + bass intro"


def test_key_rule_marks_force_as_hard():
    def deck(cam, **ov):
        return Deck("x", np.zeros((8, 2)), np.zeros((8, 2)), [0, 8], 120.0, 4, info={"camelot": cam, "overrides": ov})
    assert key_rule(deck("8A"), deck("8A", key_rule="force"))["hard"]
    assert not key_rule(deck("8A"), deck("9A"))["hard"]


@pytest.mark.slow
def test_hard_cut_takes_the_melody_out_of_a_stretched_overlap(tmp_path):
    """Rubber Band is not linear: a stretched stem would not cancel in the stretched mix."""
    a = _deck("A", "3A")
    a.exit_bar = 20
    frames = [int(round(k * BAR * 1.08)) for k in range(31)]         # 8 % slower than the meet tempo
    t = np.arange(frames[-1]) / RATE
    other = (0.2 * np.sin(2 * np.pi * 1000 * t))[:, None].repeat(2, 1).astype(np.float32)
    b = Deck("B", other.copy(), np.zeros_like(other), frames, 120.0 / 1.08, 4,
             info={"camelot": "9A", "choruses": []}, intro_other=other[:frames[8]].copy())
    p = plan([a, b], overlap=8, rate=RATE)
    rep = render([a, b], p, tmp_path, rate=RATE)
    assert b.info["key_rule"]["other_applied"] and rep["melody_dips"][0]["reason"].startswith("key rule")
    o0 = int(round(rep["bar_bounds_s"][p["starts"][1]] * RATE))
    tr = np.load(tmp_path / "deck_tracks.npy")[1]
    lens = np.diff(rep["bar_bounds_s"])[p["starts"][1]:p["starts"][1] + 8] * RATE
    assert abs(lens.mean() / (frames[1] - frames[0]) - 1) > 0.02           # it did stretch
    bar = int(lens.mean())
    boost = b.info["intro_fader_boost_db"]
    drop = 10 * np.log10(pow_at(tr[o0 + 2 * bar:o0 + 5 * bar], 1000) / pow_at(tr[o0 + 10 * bar:o0 + 13 * bar], 1000))
    assert drop < -9.0 + boost


def _collide(a, b):
    return band_collision(a.mean(axis=1), b.mean(axis=1), RATE, [k * 2.0 for k in range(8)])


def test_critic_sees_a_sustained_peak_over_the_outgoing_song():
    a = tone(1000, 0.05) + tone(500, 0.2) + tone(2000, 0.2) + tone(4000, 0.1)
    b = tone(1000, 0.4) + tone(500, 0.02) + tone(2000, 0.02) + tone(4000, 0.02)
    hit = _collide(a, b)
    assert hit["melody_clash_db"] > COLLIDE_DB and hit["band_hz"][0] <= 1000 <= hit["band_hz"][1]
    assert hit["bars_colliding"] == hit["bars"] == 7


def test_critic_stays_quiet_when_the_incoming_deck_sits_under():
    a = tone(1000, 0.3) + tone(500, 0.3) + tone(2000, 0.3)
    b = tone(1000, 0.05) + tone(500, 0.005) + tone(2000, 0.005)
    assert _collide(a, b)["melody_clash_db"] <= COLLIDE_DB


def test_critic_ignores_drum_hits():
    a = tone(1000, 0.05) + tone(500, 0.05)
    b = np.zeros_like(a)
    b[:: RATE // 2] = 0.9                           # clicks: loud, not sustained
    b += tone(500, 0.001)
    assert _collide(a, b)["melody_clash_db"] <= COLLIDE_DB


def test_critic_too_short_is_no_measure():
    assert band_collision(np.zeros(100), np.zeros(100), RATE, [0.0, 1.0]) is None
