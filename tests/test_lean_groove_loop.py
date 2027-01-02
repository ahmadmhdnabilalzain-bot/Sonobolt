"""The groove loop on synthetic songs: entry bar, window and source choice, exact length, a clean wrap."""

from types import SimpleNamespace


import numpy as np
import pytest

from djai.lean import groove_loop as gl
from djai.lean import stem_clean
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


def test_an_opening_shorter_than_the_intro_is_extended_with_its_own_bars():
    song = make_song(32, lambda k: FULL + (("vocals",) if k >= 6 else ()))
    groove = gl.build(song)
    assert groove.entry_bar == 6 and groove.report["tier"] == "o" and groove.report["continuous"]
    assert sum(k for _, k, _ in groove.report["segments"]) == 8
    assert all(w + k <= 6 for w, k, _ in groove.report["segments"])      # nothing from later in the song
    end = int(round(2 * song.bar))
    np.testing.assert_allclose(groove.audio[end + 2000 :], song.mix[2000 : len(groove.audio) - end], atol=1e-6)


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


def sung_from_the_start(first=8, last=16):
    return lambda k: FULL + (() if first <= k < last else ("vocals",))


def test_a_longer_opening_gives_its_last_eight_bars_untouched():
    song = make_song(32, thin_opening, beat0=1000)
    groove = gl.build(song)
    a = song.at(8)
    assert groove.report["continuous"] and groove.report["segments"] == [[8, 8, "lead"]]
    np.testing.assert_allclose(groove.audio, song.mix[a : a + len(groove.audio)], atol=1e-6)
    assert groove.report["needs_beat_bars"] == []


def test_an_opening_without_drums_is_kept_and_says_which_bars_need_a_beat():
    song = make_song(32, lambda k: ("other",) if k < 8 else FULL + ("vocals",))
    groove = gl.build(song, entry_bar=8)
    assert groove.report["tier"] == "o" and groove.report["usable"]
    assert groove.report["needs_beat_bars"] == list(range(8))


def test_a_verse_without_drums_says_until_when_it_needs_a_beat():
    song = make_song(40, lambda k: FULL if k < 8 else (("other", "vocals") if k < 16 else FULL + ("vocals",)))
    groove = gl.build(song, verse_bar=8)
    assert groove.report["entry"]["verse_source"] == "section map"
    assert groove.report["verse_needs_beat_bars"] == list(range(8, 16))


def test_a_song_that_starts_with_the_voice_loops_a_later_phrase_at_its_own_level():
    song = make_song(32, sung_from_the_start(), beat0=1000)
    groove = gl.build(song)
    assert groove.entry_bar == 0 and not groove.report["continuous"]
    assert len(groove.audio) == int(round(8 * song.bar))
    assert groove.source == "mix" and groove.report["usable"]
    assert 8 <= groove.window_bar < 16 and groove.window_bar % 4 == 0
    np.testing.assert_allclose(sum(groove.layers.values()), groove.audio, atol=1e-6)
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
        for bar in (3.75, 7.75, 15.75):
            a, b = song.at(bar), song.at(bar + 0.25)
            x[a:b] += (0.3 * rng.standard_normal(b - a)).astype(np.float32)[:, None]
    groove = gl.build(song, entry_bar=0)
    assert groove.window_bar + groove.window_bars not in (4, 8, 16)      # the loop never ends on a fill and crash


def test_a_window_without_the_songs_drums_is_reported_unusable_but_still_returns_audio():
    song = make_song(16, lambda k: ("other", "bass") if k < 8 else FULL)
    groove = gl.build(song, entry_bar=12, window={"window_bar": 0, "window_bars": 4})
    assert not groove.report["usable"]
    assert "no drums" in groove.report["why"]
    assert len(groove.audio) == int(round(8 * BAR))


def test_report_is_json_and_too_short_a_song_is_refused():
    import json

    json.dumps(gl.build(make_song(12, lambda k: FULL)).report)
    with pytest.raises(gl.NoLoop):                       # the sheet tells it apart from a crash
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
    other = gl.build(song, entry_bar=0).report["candidates"][1]
    groove = gl.build(song, entry_bar=0, window=other)
    assert (groove.window_bar, groove.window_bars, groove.source) == (
        other["window_bar"], other["window_bars"], other["source"])
    assert groove.report["why"] == "window given by the caller"
    forced = gl.build(song, entry_bar=0, window={"window_bar": 5, "window_bars": 4, "source": "stems"})
    np.testing.assert_allclose(forced.audio, sum(forced.layers[s] for s in FULL), atol=1e-6)
    assert forced.window_bar == 5
    with pytest.raises(ValueError):
        gl.build(song, entry_bar=0, window={"window_bar": 15, "window_bars": 4})


def _quieten(song, first, last, gain):
    a, b = song.at(first), song.at(last)
    for x in (song.mix, *song.stems.values()):
        x[a:b] *= gain


def test_a_thin_first_verse_keeps_the_entry_and_says_how_thin_it_is():
    song = make_song(48, lambda k: FULL + (("vocals",) if k >= 8 else ()))
    _quieten(song, 0, 16, 0.35)
    entry = gl.choose_entry(song)
    assert entry["entry_bar"] == 8
    assert entry["entry_under_fullest_db"] > 4.0


def test_the_loop_is_taken_from_the_full_part_not_from_beside_a_thin_entry():
    song = make_song(48, lambda k: FULL)
    _quieten(song, 0, 24, 0.35)
    groove = gl.build(song, entry_bar=0)
    assert groove.window_bar >= 24
    assert groove.report["under_fullest_db"] < 3.5


def test_an_unsung_full_window_beats_a_nearer_sung_one():
    song = make_song(40, sung_from_the_start(24, 28))
    groove = gl.build(song)
    assert groove.source == "mix" and groove.window_bar == 24


def test_render_like_lays_another_array_out_as_the_intro():
    song = make_song(32, lambda k: FULL + (("vocals",) if k >= 6 else ()))
    groove = gl.build(song)
    np.testing.assert_allclose(gl.render_like(song.mix, song, groove), groove.audio, atol=1e-6)


def test_quiet_voice_before_the_first_phrase_does_not_count():
    song = make_song(32, lambda k: FULL + (("vocals",) if k >= 12 else ()))
    a, b = song.at(1), song.at(4)                                       # three bars of murmur, 13 dB down
    for x in (song.stems["vocals"], song.mix):
        x[a:b] += _tone(700.0, b - a, 0.033)[:, None]
    assert gl.choose_entry(song)["entry_bar"] == 12


def test_beat_under_covers_the_opening_and_the_verse_until_the_drums_enter():
    song = make_song(40, lambda k: ("other",) if k < 8 else (("other", "vocals") if k < 16 else FULL + ("vocals",)))
    groove = gl.build(song, verse_bar=8)
    beat = gl.beat_under(gl.match_stems(song)[0], groove)
    assert np.abs(beat["intro"]).max() > 0.05 and beat["intro"].shape == groove.audio.shape
    assert np.abs(beat["song"][song.at(9) : song.at(10)]).max() > 0.05
    assert np.abs(beat["song"][song.at(17) :]).max() == 0


def test_an_own_opening_stays_the_mix_except_where_a_voice_is_heard():
    song = make_song(32, lambda k: FULL + (("vocals",) if k >= 8 else ()))
    a, b = song.at(3), song.at(4)
    for x in (song.stems["vocals"], song.mix):
        x[a:b] += _tone(700.0, b - a, 0.15)[:, None]
    groove = gl.build(song, verse_bar=8)
    assert groove.report["voice_replaced_bars"] == [3] and groove.source == "stems"
    np.testing.assert_allclose(groove.audio[: song.at(2)], song.mix[: song.at(2)], atol=1e-6)
    np.testing.assert_allclose(groove.audio[song.at(3) + 500 : song.at(4) - 500],
                               song.instrumental[song.at(3) + 500 : song.at(4) - 500], atol=1e-6)


def _opening(gain):
    song = make_song(40, lambda k: ("other",) if k < 8 else FULL + (("vocals",) if k >= 20 else ()))
    _quieten(song, 0, 8, gain)
    return song


def test_a_quiet_opening_is_raised_and_given_the_songs_own_music():
    groove = gl.build(_opening(0.08), verse_bar=8)
    info = groove.report["quiet_opening"]
    assert info["action"] == "raised+bed" and info["gain_db"] == gl.QUIET_LIFT_DB
    assert sum(v > gl.QUIET_UNDER_DB for v in info["under_before_db"]) == 8
    assert sum(v > gl.QUIET_UNDER_DB for v in info["under_after_db"]) <= 4
    np.testing.assert_allclose(sum(groove.layers.values()), groove.audio, atol=1e-5)


def test_a_near_empty_opening_is_not_raised_only_given_music():
    info = gl.build(_opening(0.005), verse_bar=8).report["quiet_opening"]
    assert info["action"] == "bed" and info["gain_db"] == 0.0
    assert all(8.0 <= v <= gl.QUIET_UNDER_DB for v in info["under_after_db"][1:6])


def test_a_faint_voice_far_under_the_other_stem_is_leak_and_the_mix_stays():
    song = make_song(32, lambda k: FULL + (("vocals",) if k >= 8 else ()))
    a, b = song.at(3), song.at(4)
    for name, amp in (("vocals", 0.05), ("other", 0.5)):
        x = _tone(700.0 if name == "vocals" else 500.0, b - a, amp)[:, None]
        song.stems[name][a:b] += x
        song.mix[a:b] += x
    assert gl.build(song, verse_bar=8).report["voice_replaced_bars"] == []


def _sung_from(entry):
    return make_song(40, lambda k: FULL + (("vocals",) if k >= entry else ()))


def test_a_two_bar_opening_is_repeated_and_a_three_bar_one_plays_its_first_bar_twice():
    two = gl.build(_sung_from(2), verse_bar=2).report
    assert two["tier"] == "o"
    assert [(w, k) for w, k, _ in two["segments"]] == [(0, 2)] * 4
    three = gl.build(_sung_from(3), verse_bar=3).report
    assert [w + i for w, k, _ in three["segments"] for i in range(k)] == [0, 0, 1, 2, 0, 0, 1, 2]


def test_a_one_bar_opening_becomes_a_loop_of_bars_nobody_sings_on():
    song = make_song(40, lambda k: FULL + (("vocals",) if 1 <= k < 16 or k >= 24 else ()))
    groove = gl.build(song, verse_bar=1)
    assert groove.report["tier"] != "o"
    assert all(16 <= w and w + k <= 24 for w, k, _ in groove.report["segments"])


def test_without_a_free_four_bar_phrase_two_unsung_bars_are_repeated():
    song = make_song(40, lambda k: FULL + (() if k in (20, 21) else ("vocals",)))
    groove = gl.build(song)
    assert groove.report["segments"] == [[20, 2, "mix"]] * 4 or groove.report["segments"] == [[20, 2, "stems"]] * 4


def test_after_a_scene_only_bars_from_verse_one_on_are_used():
    song = make_song(48, lambda k: FULL + (("vocals",) if k >= 18 else ()))
    groove = gl.build(song, verse_bar=18, opening_from=18)
    assert groove.report["opening_bars"] == 0
    assert all(w >= 18 for w, *_ in groove.report["segments"])


def test_a_silent_bar_left_after_the_raise_gets_the_songs_music_only_there():
    song = _opening(0.08)
    _quieten(song, 3, 4, 0.001)
    info = gl.build(song, verse_bar=8).report["quiet_opening"]
    assert info["under_after_db"][3] <= gl.QUIET_UNDER_DB and 3 in info["filled_bars"]


def test_an_opening_that_is_not_quiet_keeps_its_own_silent_bar():
    song = make_song(32, lambda k: FULL + (("vocals",) if k >= 8 else ()))
    _quieten(song, 3, 4, 0.001)
    groove = gl.build(song, verse_bar=8)
    assert groove.report["quiet_opening"]["action"] == "none"
    np.testing.assert_allclose(groove.audio, song.mix[: len(groove.audio)], atol=1e-6)


def _voice(levels):
    """A 40-bar song whose voice level per beat is ``levels(bar, beat)`` (a factor; 0 is silence)."""
    song = make_song(40, lambda k: FULL + ("vocals",))
    for k in range(40):
        for beat in range(4):
            a, b = (int(round(song.at(k) + x * song.bar / 4)) for x in (beat, beat + 1))
            song.stems["vocals"][a:b] *= levels(k, beat)
    song.mix[:] = sum(song.stems.values())
    return song


def test_a_quiet_but_continuous_verse_is_verse_one():
    song = _voice(lambda k, b: 0.0 if k < 8 else 0.4 if k < 16 else 1.0)
    assert gl.vocal_onset(song, gl.features(song)) == 8.0


def test_called_out_words_with_gaps_are_not_verse_one():
    song = _voice(lambda k, b: 1.0 if k >= 20 or (k >= 8 and b in (0, 3)) else 0.0)
    assert 19.5 <= gl.vocal_onset(song, gl.features(song)) <= 20.0


def test_a_repeated_opening_bar_does_not_play_verse_ones_pickup_early():
    song = _sung_from(2)
    a, b = song.at(1.75), song.at(2)                                     # one beat of pickup into verse 1
    for x in (song.stems["vocals"], song.mix):
        x[a:b] += _tone(700.0, b - a, 0.15)[:, None]
    groove = gl.build(song, verse_bar=2)
    assert groove.report["entry"]["pickup_beats"] == pytest.approx(1.0, abs=0.2)
    voice = gl.render_like(song.stems["vocals"], song, groove)
    for bar in (1, 3, 5):                                                # the same song bar, repeated
        x, y = song.at(bar + 0.75) + 500, song.at(bar + 1) - 500
        assert np.abs(voice[x:y]).max() > 0.1                            # the voice is on that stretch of the song
        np.testing.assert_allclose(groove.audio[x:y], gl.render_like(song.instrumental, song, groove)[x:y], atol=1e-6)
    x, y = song.at(7.75) + 500, song.at(8) - 500                         # ... and the run into verse 1 keeps it
    np.testing.assert_allclose(groove.audio[x:y], gl.render_like(song.mix, song, groove)[x:y], atol=1e-6)
    assert set(groove.report["voice_replaced_bars"]) == {1, 3, 5}


def test_a_voice_left_in_the_other_stem_is_cleaned_out_of_the_bar_it_was_taken_from():
    song = make_song(32, lambda k: FULL + (("vocals",) if k >= 8 else ()))
    a, b = song.at(3), song.at(4)
    voice = np.random.default_rng(5).normal(0.0, 0.12, b - a).astype(np.float32)[:, None]
    for x, amp in ((song.stems["vocals"], 1.0), (song.stems["other"], 0.6), (song.mix, 1.6)):
        x[a:b] += amp * voice                                            # 0.6 of it stayed with the instruments
    groove = gl.build(song, verse_bar=8)
    assert groove.report["voice_replaced_bars"] == [3]
    heard = gl.render_like(song.stems["vocals"], song, groove)
    assert stem_clean.residue_db(groove.audio[a:b], heard[a:b], song.rate) <= -20.0
    assert stem_clean.residue_db(song.instrumental[a:b], heard[a:b], song.rate) > -20.0   # the plain sum would fail


def _faint(shared):
    """A voice 15 dB under the instruments in opening bar 3; ``shared``: half of the same sound is in ``other`` too."""
    song = make_song(32, lambda k: FULL + (("vocals",) if k >= 8 else ()))
    a, b = song.at(3), song.at(4)
    voice = np.random.default_rng(5).normal(0.0, 0.03, b - a).astype(np.float32)[:, None]
    pad = _tone(500.0, b - a, 0.1)[:, None]                               # loud instruments: the voice is far under them
    song.stems["other"][a:b] += pad
    song.mix[a:b] += pad
    for name in ("vocals", "other") if shared else ("vocals",):
        song.stems[name][a:b] += voice
    song.mix[a:b] += (2.0 if shared else 1.0) * voice
    return song, a, b


def test_a_faint_voice_over_the_limit_is_taken_out_and_an_instrument_split_between_the_stems_stays():
    song, a, b = _faint(shared=False)
    assert -20.0 < stem_clean.residue_db(song.mix[a:b], song.stems["vocals"][a:b], song.rate) < -8.0
    groove = gl.build(song, verse_bar=8)
    assert groove.report["voice_replaced_bars"] == [3]
    assert stem_clean.residue_db(groove.audio[a:b], song.stems["vocals"][a:b], song.rate) <= -20.0
    song, a, b = _faint(shared=True)
    groove = gl.build(song, verse_bar=8)
    assert groove.report["voice_replaced_bars"] == []
    np.testing.assert_allclose(groove.audio[a:b], song.mix[a:b], atol=1e-6)


def test_only_an_opening_whose_last_bars_fall_away_counts_as_fallen():
    assert gl.fallen_bars(np.array([-17.0, -14, -12, -13, -18, -20, -20, -20])) == [4, 5, 6, 7]
    assert gl.fallen_bars(np.array([-14.0, -14, -14, -14, -14, -14, -14, -22])) == []   # one bar: the song's own stop
    assert gl.fallen_bars(np.array([-20.0, -19, -15, -15, -14, -14, -14, -14])) == []   # it rises
    assert gl.fallen_bars(np.array([-14.0, -14, -14, -14, -14, -14, -17, -17])) == []   # not far enough


def test_a_song_without_drums_loops_its_own_music_with_a_beat_under_it():
    song = make_song(40, lambda k: ("bass", "other") + (("vocals",) if k >= 1 else ()))
    groove = gl.build(song)
    assert groove.report["usable"], groove.report["why"]
    assert groove.layers["other"].any() and groove.report["needs_beat_bars"] == list(range(8))
    under = gl.beat_under(gl.match_stems(song)[0], groove)
    assert under["intro"].any() and {r["source"] for r in under["report"]["runs"]} == {"made"}
    # verse 1 gets the beat, not the whole song
    assert groove.report["verse_needs_beat_bars"][-1] == groove.entry_bar + gl.DRUMLESS_VERSE_BARS - 1
    sections = [{"label": "verse", "start_bar": 0}, {"label": "chorus", "start_bar": 12}]
    song.report["song_map"] = {"sections": sections, "verse1_confidence": 0.7}
    assert gl.build(song).report["verse_needs_beat_bars"][-1] == 11
    song.report["song_map"] = {"sections": sections, "verse1_confidence": 0.28}       # doubted: it may shorten ...
    assert gl.build(song).report["verse_needs_beat_bars"][-1] == 11
    far = [{"label": "verse", "start_bar": 0}, {"label": "chorus", "start_bar": 36}]      # ... and never lengthens
    song.report["song_map"] = {"sections": far, "verse1_confidence": 0.28}
    assert gl.build(song).report["verse_needs_beat_bars"][-1] == groove.entry_bar + gl.DRUMLESS_VERSE_BARS - 1


def test_the_made_beat_ends_where_the_songs_own_drums_come_in_and_stay():
    late = make_song(40, lambda k: ("bass", "other") + (("vocals",) if k >= 1 else ()) + (("drums",) if k >= 32 else ()))
    built = gl.build(late, entry_bar=16)
    assert built.report["verse_needs_beat_bars"][-1] == 31
    early = make_song(40, lambda k: ("bass", "other") + (("vocals",) if k >= 1 else ()) + (("drums",) if k >= 12 else ()))
    early.report["song_map"] = {"sections": [{"label": "chorus", "start_bar": 20}], "verse1_confidence": 0.9}
    assert gl.build(early, entry_bar=8).report["verse_needs_beat_bars"] == [8, 9, 10, 11]


def test_a_drumless_song_that_starts_in_silence_gets_the_intros_music_until_it_sounds():
    song = make_song(40, lambda k: ("bass", "other") + (("vocals",) if k >= 1 else ()))
    for x in (song.mix, *song.stems.values()):
        x[: int(BAR / 2)] = 0.0
    groove = gl.build(song, entry_bar=0)
    under = gl.beat_under(gl.match_stems(song)[0], groove)
    assert under["report"]["music_carried_s"] == pytest.approx((BAR / 2 + BAR / 8) / RATE, abs=0.05)
    quarter = under["song"][: int(BAR / 2)].reshape(2, -1)
    assert np.sqrt((quarter**2).mean(axis=1)).min() > 0.02                  # no hole before the song starts


def test_the_carried_music_is_under_way_at_the_entry():
    song = make_song(40, lambda k: ("bass", "other") + (("vocals",) if k >= 5 else ()))
    for x in (song.mix, *song.stems.values()):
        x[song.at(4) : song.at(4) + int(BAR / 2)] = 0.0
    n = np.arange(int(2 * BAR))
    music = np.repeat((0.2 * np.cos(2 * np.pi * 220 * n / RATE)).astype(np.float32)[:, None], 2, axis=1)     # loud at frame 0
    layer, report, at = np.zeros_like(song.mix), {}, song.at(4)
    gl._carry_music(layer, song, SimpleNamespace(audio=music, entry_bar=4), report)
    lead = int(gl.CARRY_LEAD_S * RATE)
    assert np.array_equal(layer[at - lead : at], music[-lead:]) and np.array_equal(layer[at : at + 100], music[:100])
    assert not layer[: at - lead].any()


def test_a_long_near_silent_start_is_replaced_by_full_bars_of_the_song():
    song = make_song(40, lambda k: () if k < 13 else (("other",) if k < 16 else FULL + ("vocals",)))
    groove = gl.build(song, verse_bar=16)
    assert "opening_replaced" in groove.report and groove.entry_bar == 16
    assert groove.report["tier"] != "o" and not groove.report["continuous"]
    assert all(w >= 16 for w, *_ in groove.report["segments"]) and groove.report["needs_beat_bars"] == []
    assert groove.report["under_fullest_db"] < 3.0                       # at the song's level


def test_a_long_start_that_holds_its_music_and_a_short_silent_one_stay_the_songs_own():
    quiet = make_song(40, lambda k: ("other",) if k < 16 else FULL + ("vocals",))
    assert "opening_replaced" not in gl.build(quiet, verse_bar=16).report
    short = make_song(40, lambda k: () if k < 5 else (("other",) if k < 8 else FULL + ("vocals",)))
    assert "opening_replaced" not in gl.build(short, verse_bar=8).report


def test_an_opening_of_music_then_bare_drums_gives_way_to_bars_with_both():
    verse = lambda k: FULL + (("vocals",) if not 24 <= k < 28 else ())     # noqa: E731
    split = make_song(40, lambda k: ("other",) if k < 4 else (("drums",) if k < 8 else verse(k)))
    groove = gl.build(split, verse_bar=8)
    assert "take turns" in groove.report["opening_replaced"] and groove.entry_bar == 8
    assert groove.report["needs_beat_bars"] == [] and groove.report["usable"]
    assert {w for w, *_ in groove.report["segments"]} == {24} and groove.source == "mix"      # the bars nobody sings on


@pytest.mark.parametrize("opening", [
    lambda k: ("other",),                                                  # music alone: a beat goes under it
    lambda k: ("drums",),                                                  # drums alone: a DJ intro
    lambda k: ("other",) if k < 4 else FULL,                               # a build-up
    lambda k: ("drums",) if k < 4 else ("drums", "bass")])
def test_an_opening_that_holds_or_builds_stays_the_songs_own(opening):
    song = make_song(40, lambda k: opening(k) if k < 8 else FULL + ("vocals",))
    assert "opening_replaced" not in gl.build(song, verse_bar=8).report


def test_the_replacement_keeps_to_what_the_verse_plays():
    verse = ("drums", "other", "vocals")                                  # a verse without a bass line
    song = make_song(40, lambda k: () if k < 13 else (("other",) if k < 16 else (verse if k < 24 else FULL)))
    groove = gl.build(song, verse_bar=16)
    assert "opening_replaced" in groove.report and groove.report["usable"]
    assert all(16 <= w < 24 for w, *_ in groove.report["segments"])       # not the louder, bassier part after it


@pytest.mark.parametrize("sung,line,held", [
    (range(8, 32), 10.0, 8.0),       # sung from the entry, the lyrics' line starts two bars in
    (range(12, 32), 12.0, None),     # nobody sings before the line
    (range(8, 32), 8.0, None),       # the line starts at the entry: nothing to add
])
def test_a_voice_held_from_the_entry_to_a_late_line_is_found(sung, line, held):
    song = make_song(32, lambda k: FULL + (("vocals",) if k in sung else ()))
    found = gl.held_voice(song, 8, line)
    assert found is None if held is None else found == pytest.approx(held, abs=0.1)


def test_a_call_and_a_long_wait_are_not_held_singing():
    song = make_song(32, lambda k: FULL + (("vocals",) if k == 8 or k >= 16 else ()))
    assert gl.held_voice(song, 8, 16.0) is None


def test_a_bar_of_the_own_opening_can_be_asked_for_without_its_voice():
    song = make_song(32, lambda k: FULL + (("vocals",) if k == 3 or k >= 8 else ()))
    faint = song.at(3), song.at(4)
    song.stems["vocals"][faint[0] : faint[1]] *= 0.1
    song.mix[:] = sum(song.stems.values())
    kept = gl.build(song, entry_bar=8)
    gone = gl.build(song, entry_bar=8, unvoiced=[3])
    assert kept.report["voice_replaced_bars"] == [] and gone.report["voice_replaced_bars"] == [3]
    a, b = int(round(3 * song.bar)) + 4000, int(round(4 * song.bar)) - 4000
    voice = song.stems["vocals"][faint[0] + 4000 : faint[1] - 4000]
    assert np.sum(gone.audio[a:b] * voice) < 0.25 * np.sum(kept.audio[a:b] * voice)


def test_a_voice_before_the_entry_counts_only_as_far_as_the_pickup_the_file_keeps():
    song = make_song(32, lambda k: FULL + (("vocals",) if k >= 6 else ()))
    assert gl.held_voice(song, 8, 10.0) == pytest.approx(8.0, abs=0.1)
    assert gl.held_voice(song, 8, 10.0, pickup_beats=2.0) == pytest.approx(7.5, abs=0.1)


@pytest.mark.parametrize("bar, onset, phase, scene, entry", [
    (7, 7.1, 0, False, 8),      # the singer leads into bar 8, where the song's phrase starts
    (3, 3.3, 0, False, 4),
    (7, 7.1, 3, False, 7),      # the phrase does start at bar 7
    (6, 6.1, 3, False, 6),      # not an opening one bar short of whole phrases
    (7, 5.2, 0, False, 7),      # sung for longer than the last bar: verse 1 has begun
    (7, 7.1, 0, True, 7),       # after a scene the bars before the entry are not the opening
    (7, None, 0, False, 7),
])
def test_an_opening_the_singer_enters_a_bar_early_keeps_its_last_bar(bar, onset, phase, scene, entry):
    song = SimpleNamespace(report={"scene": {}} | ({"scene": {"end_bar": 0}} if scene else {}))
    assert gl._phrase_line(song, bar, onset, phase) == entry


def _leaked(song, bars):
    """The voice of ``bars`` is also in their melody stem."""
    for k in bars:
        a, b = song.at(k), song.at(k + 1)
        song.stems["other"][a:b] += song.stems["vocals"][a:b]
    return song


def test_a_donor_bar_has_the_chords_and_none_of_the_voice_in_its_melody():
    song = _leaked(make_song(32, lambda k: FULL + ("vocals",)), range(8))
    found = gl.donor_bar(song, 3, -20.0)
    assert found is not None and found >= 8                          # it may be sung: its melody stem holds none of it
    assert gl.donor_bar(_leaked(make_song(16, lambda k: FULL + ("vocals",)), range(16)), 3, -20.0) is None


def silent_before(first, sung=6, layers=FULL):
    """A song whose first ``first`` bars are silence (store song 145 starts with 5.2 s of it) and that sings from bar ``sung``."""
    return make_song(32, lambda k: () if k < first else layers + (("vocals",) if k >= sung else ()))


def bars_played(groove):
    return [b for w, k, source in groove.report["segments"]
            for b in range(groove.entry_bar - k if source == "lead" else w, (groove.entry_bar if source == "lead" else w + k))]


@pytest.mark.parametrize("first, played", [(1, [2, 3, 4, 1, 2, 3, 4, 5]),         # five sounding bars: as any opening of five, in step
                                           (2, [2, 3, 4, 5, 2, 3, 4, 5]),         # a phrase of four, twice
                                           (3, [3, 3, 4, 5, 3, 3, 4, 5]),         # three: 1 1 2 3
                                           (4, [4, 5, 4, 5, 4, 5, 4, 5])])        # two, repeated
def test_silence_before_the_music_is_not_the_opening(first, played):
    groove = gl.build(silent_before(first))
    assert groove.entry_bar == 6 and bars_played(groove) == played
    assert groove.report["opening_bars"] == 6 - first


def test_a_bar_that_is_all_but_silent_before_the_music_is_not_played_either():
    song = silent_before(1)
    _quieten(song, 1, 2, 0.01)                                                     # bar 1: 40 dB under the next
    assert bars_played(gl.build(song)) == [2, 3, 4, 5, 2, 3, 4, 5]


def test_an_opening_of_silence_alone_or_of_one_sounding_bar_takes_a_loop_of_sounding_bars():
    for first in (5, 6):
        assert min(bars_played(gl.build(silent_before(first)))) >= first


def test_a_quiet_start_that_is_not_silent_stays_the_opening():
    song = silent_before(0)
    _quieten(song, 0, 2, 0.08)                                                     # 22 dB under
    assert bars_played(gl.build(song)) == [0, 1, 0, 1, 2, 3, 4, 5]           # as without the repair


def test_the_opening_offered_beside_the_default_has_no_silent_bar():
    song = silent_before(2)
    for intro in gl.list_intros(song):
        if intro["what"] in ("default", "opening"):
            assert min(intro["bars"]) >= 3                                         # counted from 1
