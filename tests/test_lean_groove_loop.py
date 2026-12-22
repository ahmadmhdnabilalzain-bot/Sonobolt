"""The groove loop on synthetic songs: entry bar, window and source choice, exact length, a clean wrap."""

import numpy as np
import pytest

from djai.lean import groove_loop as gl
from djai.lean.groove_types import STEMS, Song

RATE = 22050
BPM = 128  # a bar is 41343.75 frames here: positions must be rounded one by one
BAR = 4 * 60.0 * RATE / BPM


def _tone(freq, n, amp):
    return (amp * np.sin(2 * np.pi * freq * np.arange(n) / RATE)).astype(np.float32)


def _bar_audio(stem, frames, rng):
    out = np.zeros(frames, np.float32)
    beat = BAR / 4
    if stem == "drums":
        for i in range(8):
            a = int(round(i * beat / 2))
            n = min(int(0.1 * RATE), frames - a)
            env = np.exp(-np.arange(n) / (0.02 * RATE))
            hit = 0.1 * rng.standard_normal(n)
            if i % 2 == 0:
                hit = hit + _tone(60.0, n, 0.6)
            out[a : a + n] += (hit * env).astype(np.float32)
    elif stem == "bass":
        out += _tone(55.0, frames, 0.2)
    elif stem == "other":
        out += _tone(261.6, frames, 0.08) + _tone(329.6, frames, 0.08)
    elif stem == "vocals":
        out += _tone(700.0, frames, 0.15)
    return out


def make_song(bars, layers, *, beat0=0, seed=1):
    """``layers(bar) -> names of the stems that play in that bar``."""
    total = beat0 + int(round(bars * BAR))
    stems = {s: np.zeros(total, np.float32) for s in STEMS}
    for k in range(bars):
        a, b = beat0 + int(round(k * BAR)), beat0 + int(round((k + 1) * BAR))
        rng = np.random.default_rng(seed)  # the same hits in every bar
        for s in STEMS:
            if s in layers(k):
                stems[s][a:b] = _bar_audio(s, b - a, rng)
    stereo = {s: np.repeat(x[:, None], 2, axis=1) for s, x in stems.items()}
    mix = sum(stereo.values()).astype(np.float32)
    return Song(
        mix=mix, stems=stereo, bpm=float(BPM), beat0=beat0, bars=bars, rate=RATE
    )


FULL = ("drums", "bass", "other")


def thin_opening(k):
    if k < 8:
        return ("other",)
    return FULL + (("vocals",) if k >= 16 else ())


def test_entry_skips_the_thin_opening_to_the_first_sung_phrase():
    entry = gl.choose_entry(make_song(32, thin_opening))
    assert entry["entry_bar"] == 16
    assert entry["vocal_onset_bar"] == pytest.approx(16.0, abs=0.1)
    assert entry["drums_at_entry"] and entry["pickup_beats"] == 0.0


def test_entry_keeps_a_pickup_before_the_bar_line():
    song = make_song(32, thin_opening)
    a, b = song.at(15.75), song.at(16)
    for x in (song.stems["vocals"], song.mix):
        x[a:b] += _tone(700.0, b - a, 0.15)[:, None]
    entry = gl.choose_entry(song)
    assert entry["entry_bar"] == 16
    assert entry["pickup_beats"] == pytest.approx(1.0, abs=0.3)


def test_a_full_groove_opening_before_the_singing_is_cut_and_can_feed_the_loop():
    song = make_song(32, lambda k: FULL + (("vocals",) if k >= 6 else ()))
    groove = gl.build(song)
    entry = groove.report["entry"]
    assert entry["entry_bar"] == 6 and entry["opening_bars_cut"] == 6
    assert groove.window_bar + groove.window_bars <= 6                  # the song's own opening


def test_instrumental_enters_on_the_first_full_phrase_line():
    entry = gl.choose_entry(make_song(32, lambda k: FULL if k >= 8 else ("other",)))
    assert entry["entry_bar"] == 8
    assert entry["vocal_onset_bar"] is None


def test_a_forty_bar_opening_is_skipped_whole():
    song = make_song(56, lambda k: FULL + (("vocals",) if k >= 40 else ()))
    entry = gl.choose_entry(song)
    assert entry["entry_bar"] == 40 and entry["opening_bars_cut"] == 40


def test_an_ad_lib_long_before_the_first_phrase_does_not_count():
    song = make_song(28, lambda k: FULL + (("vocals",) if k >= 12 else ()))
    a, b = song.at(1), song.at(1.5)                                     # two beats of voice in bar 1
    for x in (song.stems["vocals"], song.mix):
        x[a:b] += _tone(700.0, b - a, 0.15)[:, None]
    entry = gl.choose_entry(song)
    assert entry["entry_bar"] == 12
    assert entry["earlier_voice_bar"] == pytest.approx(1.0, abs=0.1)


def test_an_instrumental_never_loses_more_than_thirty_two_bars():
    song = make_song(64, lambda k: FULL)
    _quieten(song, 0, 40, 0.05)
    assert gl.choose_entry(song)["entry_bar"] <= gl.MAX_SKIP_BARS


def test_build_loops_the_mix_at_its_own_level_when_no_one_sings():
    song = make_song(32, thin_opening, beat0=1000)
    groove = gl.build(song)
    assert len(groove.audio) == int(round(8 * song.bar))
    assert groove.source == "mix" and groove.report["usable"]
    assert groove.window_bars == 4
    assert 8 <= groove.window_bar <= 12  # full groove, before the singing
    np.testing.assert_allclose(sum(groove.layers.values()), groove.audio, atol=1e-6)
    assert abs(groove.report["level_db"]["total_vs_song"]) < 1.5
    assert np.abs(groove.audio).max() <= np.abs(song.mix).max() + 1e-3


def test_build_uses_the_stems_when_the_singer_never_stops():
    song = make_song(24, lambda k: FULL + ("vocals",))
    groove = gl.build(song)
    assert groove.source == "stems"
    np.testing.assert_allclose(
        groove.audio, sum(groove.layers[s] for s in FULL), atol=1e-6
    )


def test_loop_positions_do_not_accumulate_rounding_and_wraps_are_clean():
    song = make_song(16, lambda k: FULL)
    x = song.mix
    out = gl.render_loop(x, song, 4, 1, 8)
    assert len(out) == int(round(8 * song.bar))
    start = song.at(4)
    for k in range(8):
        a = int(round(k * song.bar))
        np.testing.assert_allclose(
            out[a : a + 2000], x[start : start + 2000], atol=1e-6
        )  # downbeat untouched
    natural = np.abs(np.diff(x[:, 0])).max()
    assert np.abs(np.diff(out[:, 0])).max() <= natural * 1.05


def test_window_avoids_a_fill_and_crash():
    song = make_song(16, lambda k: FULL)
    rng = np.random.default_rng(5)
    for x in (song.stems["drums"], song.mix):
        for bar in (3.75, 7.75, 11.75):
            a, b = song.at(bar), song.at(bar + 0.25)
            x[a:b] += (0.3 * rng.standard_normal(b - a)).astype(np.float32)[:, None]
    groove = gl.build(song, entry_bar=0)
    assert (
        groove.window_bar % 4 == 0
        or groove.report["candidates"][0]["parts"]["steady"] < 3.0
    )
    assert not any(
        song.at(b) <= song.at(groove.window_bar) + 3.9 * song.bar < song.at(b + 0.25)
        for b in (3.75, 7.75, 11.75)
    )


def test_no_drums_is_reported_unusable_but_still_returns_audio():
    groove = gl.build(make_song(16, lambda k: ("other", "bass")))
    assert not groove.report["usable"]
    assert groove.report["why"]
    assert len(groove.audio) == int(round(8 * BAR))


def test_report_is_json_and_too_short_a_song_is_refused():
    import json

    json.dumps(gl.build(make_song(12, lambda k: FULL)).report)
    with pytest.raises(ValueError):
        gl.build(make_song(1, lambda k: FULL))


def test_stems_at_another_level_are_brought_to_the_mix():
    song = make_song(24, lambda k: FULL + ("vocals",))
    for name in STEMS:
        song.stems[name] = song.stems[name] * np.float32(0.7)
    groove = gl.build(song)
    assert groove.source == "stems"
    assert groove.report["stem_gain"] == pytest.approx(1 / 0.7, abs=0.01)
    assert groove.report["level_db"]["low"] == pytest.approx(0.0, abs=0.5)


@pytest.mark.parametrize("beat0", [0, 100, 250, 2000])
def test_a_window_at_the_start_of_the_file_leaves_no_hole_at_the_wraps(beat0):
    song = make_song(8, lambda k: ("bass", "other"), beat0=beat0)
    out = gl.render_loop(song.mix, song, 0, 4, 8)
    wrap = int(round(4 * song.bar))
    step = RATE // 500                                        # 2 ms slices around the wrap
    for a in range(wrap - 10 * step, wrap + 2 * step, step):
        assert np.sqrt(np.mean(out[a : a + step] ** 2)) > 0.005, a - wrap          # a hole is about 1e-9
    assert np.abs(np.diff(out[wrap - 400 : wrap + 400, 0])).max() < 0.05
    start = song.at(0)
    np.testing.assert_allclose(out[wrap : wrap + 2000], song.mix[start : start + 2000], atol=1e-6)


def test_build_takes_the_window_it_is_asked_for():
    song = make_song(16, lambda k: FULL if k >= 4 else ("other",))
    ranked = gl.build(song).report["candidates"]
    other = ranked[1]
    groove = gl.build(song, window=other)
    assert (groove.window_bar, groove.window_bars, groove.source) == (
        other["window_bar"], other["window_bars"], other["source"])
    assert groove.report["why"] == "window given by the caller"
    forced = gl.build(song, window={"window_bar": 5, "window_bars": 4, "source": "stems"})
    np.testing.assert_allclose(forced.audio, sum(forced.layers[s] for s in FULL), atol=1e-6)
    assert forced.window_bar == 5
    with pytest.raises(ValueError):
        gl.build(song, window={"window_bar": 15, "window_bars": 4})


def _quieten(song, first, last, gain):
    a, b = song.at(first), song.at(last)
    for x in (song.mix, *song.stems.values()):
        x[a:b] *= gain


def test_a_thin_first_verse_keeps_the_entry_and_says_how_thin_it_is():
    song = make_song(48, lambda k: FULL + (("vocals",) if k >= 8 else ()))
    _quieten(song, 0, 16, 0.25)
    entry = gl.choose_entry(song)
    assert entry["entry_bar"] == 8
    assert entry["entry_under_fullest_db"] > 4.0


def test_the_loop_is_taken_from_the_full_part_not_from_beside_a_thin_entry():
    song = make_song(48, lambda k: FULL)
    _quieten(song, 0, 24, 0.35)
    groove = gl.build(song, entry_bar=8)
    assert groove.window_bar >= 24
    assert groove.report["under_fullest_db"] < 3.5
