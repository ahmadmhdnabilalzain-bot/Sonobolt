"""groove_finish on synthetic audio: layout, shapes, level, peak and the join."""
import numpy as np
import pytest

from djai.lean import file_check, loudness
from djai.lean import groove_finish as gf
from djai.lean.groove_types import Groove, Song

RATE = 44100
BPM = 120.0
BAR = 4 * 60 * RATE // 120            # 88200 frames
BEAT = BAR // 4


def _hit(n: int, freq: float, amp: float, decay: float) -> np.ndarray:
    t = np.arange(n) / RATE
    return amp * np.sin(2 * np.pi * freq * t) * np.exp(-t / decay) * np.minimum(1.0, t / 0.001)


def _bars(bars: int, drum=0.4, bass=0.15) -> dict:
    """Kick on every beat, a noise snare on 2 and 4, a steady bass."""
    rng = np.random.default_rng(1)
    d = np.zeros(bars * BAR)
    n = BEAT // 2
    for k in range(bars * 4):
        d[k * BEAT:k * BEAT + n] += _hit(n, 60.0, drum, 0.05)
        if k % 2:
            d[k * BEAT:k * BEAT + n] += 0.5 * drum * rng.standard_normal(n) * np.exp(-np.arange(n) / (0.03 * RATE))
    b = bass * np.sin(2 * np.pi * 55.0 * np.arange(bars * BAR) / RATE)
    two = lambda x: np.repeat(x[:, None], 2, axis=1).astype(np.float32)  # noqa: E731
    return {"drums": two(d), "bass": two(b), "vocals": two(0 * d), "other": two(0 * d)}


def _song(bars=12, **kw) -> Song:
    stems = _bars(bars, **kw)
    mix = sum(stems.values()).astype(np.float32)
    return Song(mix, stems, BPM, 0, bars)


def _groove(n_bars=8, gain=1.0, entry=4, **report) -> Groove:
    stems = _bars(n_bars)
    layers = {k: (v * gain).astype(np.float32) for k, v in stems.items() if k != "vocals"}
    audio = sum(layers.values()).astype(np.float32)
    return Groove(audio, n_bars, entry, "stems", 0, 4, layers, dict(report))


@pytest.fixture
def unlevelled(monkeypatch):
    """``finish`` without its last stage, the published loudness (DJAI-496): for tests of what it builds before that,
    which compare one finished file with another or with the song's own samples."""
    def keep(audio, rate):
        return audio, {"gain_db": 0.0, "reason": None, "capped": False, "true_peak_dbtp": round(gf.true_peak_db(audio), 2)}

    monkeypatch.setattr(gf, "to_standard", keep)


def test_layout_level_peak_and_untouched_song(unlevelled):
    song = _song()
    e = gf.finish(_groove(gain=0.75), song, shape="straight")
    assert e.beat0 == 441 and e.entry == 441 + 8 * BAR and e.intro_bars == 8
    assert abs(e.audio[0]).max() == 0.0
    assert -3.0 <= e.report["level"]["after_db"]["rms"] <= 0.0
    assert gf.true_peak_db(e.audio) <= -1.0
    g = 10 ** (e.report["level"]["file_gain_db"] / 20)
    np.testing.assert_allclose(e.audio[e.entry:], song.mix[song.at(4):] * g, atol=2e-3)
    assert e.report["join"]["click_ratio"] <= 1.2
    assert abs(e.report["level"]["last_bar_change_db"]) < 0.5


def test_hot_master_gets_one_gain_and_no_limiting_after_entry():
    song = _song(drum=0.9, bass=0.3)
    e = gf.finish(_groove(), song, shape="straight")
    assert e.report["level"]["file_gain_db"] < 0
    assert e.report["peak"]["max_gain_reduction_after_entry_db"] < 0.05
    assert e.report["peak"]["max_gain_reduction_db"] <= 3.1
    assert gf.true_peak_db(e.audio) <= -1.0


def test_riser_ends_at_switch_and_stays_under_the_groove():
    song, groove = _song(), _groove(gain=0.7)
    plain = gf.finish(groove, song, shape="straight")
    rise = gf.finish(groove, song, shape="riser")
    assert rise.report["added"]["riser"]["from_bar"] in (6, 7, 8)
    for k in range(8):
        a, b = rise.beat0 + k * BAR, rise.beat0 + (k + 1) * BAR
        step = gf._db(rise.audio[a:b]) - gf._db(plain.audio[a:b])
        assert step <= 1.5
    diff = rise.audio[rise.beat0:rise.entry] - plain.audio[plain.beat0:plain.entry]
    assert gf._db(diff[-BAR // 4:]) > gf._db(diff[-2 * BAR:-7 * BAR // 4]) + 6      # it rises
    assert gf._db(diff[:4 * BAR]) < -80


def test_fill_keeps_the_beat():
    song, groove = _song(), _groove()
    plain = gf.finish(groove, song, shape="straight")
    fill = gf.finish(groove, song, shape="fill")
    last = slice(fill.entry - BAR, fill.entry)
    assert gf._db(fill.audio[last]) >= gf._db(plain.audio[last]) - 0.3
    assert np.abs(fill.audio[last] - plain.audio[last]).max() > 0.01


def test_auto_leads_in_with_the_songs_own_bar_else_a_riser():
    e = gf.finish(_groove(gain=0.7), _song())
    assert e.report["shape"] == "lead_in" and e.report["added"]["lead_beats"] == 4 and e.report["ending"]
    drumless = _song()
    drumless.stems["drums"][3 * BAR : 4 * BAR] = 0.0
    drumless.stems["other"][3 * BAR : 4 * BAR] = 0.2 * np.sin(2 * np.pi * 700 * np.arange(BAR) / RATE)[:, None]
    drumless.mix = sum(drumless.stems.values()).astype(np.float32)
    e = gf.finish(_groove(), drumless)
    assert e.report["shape"] == "lead_in" and e.report["added"]["beat_under"]
    bare = _song()
    for x in bare.stems.values():
        x[3 * BAR : 4 * BAR] *= 0.02
    bare.mix = sum(bare.stems.values()).astype(np.float32)
    e = gf.finish(_groove(), bare)
    assert e.report["shape"] == "straight" and not {"riser", "tail_beats", "fill"} & set(e.report["added"])
    beat_only = _groove()
    beat_only.source = "beat"
    e = gf.finish(beat_only, bare)
    assert e.report["shape"] == "riser" and "riser" in e.report["ending"]


def test_a_bar_in_which_the_song_stops_does_not_lead_in():
    stops = _song()
    for x in stops.stems.values():
        x[4 * BAR - BEAT : 4 * BAR] = 0.0
    stops.mix = sum(stops.stems.values()).astype(np.float32)
    e = gf.finish(_groove(gain=0.7), stops)
    assert e.report["shape"] == "straight"
    last = [gf._db(e.audio[e.entry - k * BEAT : e.entry - (k - 1) * BEAT]) for k in (4, 3, 2, 1)]
    assert max(last) - min(last) < 6                               # the groove plays on to the switch


def test_a_pickup_comes_with_the_songs_own_music():
    song = _song()
    tone = (0.2 * np.sin(2 * np.pi * 440 * np.arange(2 * BEAT) / RATE)).astype(np.float32)
    song.stems["vocals"][4 * BAR - 2 * BEAT : 4 * BAR] = tone[:, None]
    song.stems["other"][3 * BAR : 4 * BAR] = 0.05 * np.sin(2 * np.pi * 700 * np.arange(BAR) / RATE)[:, None]
    song.mix = sum(song.stems.values()).astype(np.float32)
    groove = _groove(pickup_beats=1.5)
    e = gf.finish(groove, song, shape="straight")
    assert e.report["added"]["lead_beats"] == 2
    g = 10 ** (e.report["level"]["file_gain_db"] / 20)
    own = song.mix[4 * BAR - BEAT // 2 : 4 * BAR] * g
    got = e.audio[e.entry - BEAT // 2 : e.entry]
    assert gf._db(got - own) < gf._db(own) - 20  # by the line it is the song itself, voice and music


def test_bad_input_names_the_reason():
    song, groove = _song(), _groove()
    groove.audio = groove.audio[:-10]
    with pytest.raises(ValueError, match="frames"):
        gf.finish(groove, song)
    with pytest.raises(ValueError, match="shape"):
        gf.finish(_groove(), song, shape="boom")


def test_preroll_is_what_leads_into_the_window():
    """A bass note alone: any step at beat 1 is the join's own."""
    n = 16 * BAR
    note = (0.3 * np.sin(2 * np.pi * 82.4 * np.arange(n) / RATE)).astype(np.float32)
    bass = np.repeat(note[:, None], 2, axis=1)
    silent = np.zeros_like(bass)
    song = Song(bass.copy(), {"drums": silent, "bass": bass, "vocals": silent, "other": silent}, BPM, 13230, 12)
    a = song.at(3)
    audio = np.resize(bass[a : a + 4 * BAR], (8 * BAR, 2))
    audio[4 * BAR :] = audio[: 4 * BAR]
    for source in ("mix", "stems"):
        e = gf.finish(Groove(audio, 8, 8, source, 3, 4, {}, {}), song, shape="straight")
        step = np.abs(np.diff(e.audio[:, 0]))
        assert step[e.beat0 - 2 : e.beat0 + 2].max() <= 1.5 * np.percentile(step[1000:40000], 99.9)


def test_heavy_bass_is_shelved_until_the_file_check_passes():
    song, groove = _song(), _groove()
    tone = (0.3 * np.sin(2 * np.pi * 1000 * np.arange(12 * BAR) / RATE)).astype(np.float32)
    song.stems["other"] = np.repeat(tone[:, None], 2, axis=1)
    song.mix = sum(song.stems.values()).astype(np.float32)
    groove.layers["other"] = song.stems["other"][: 8 * BAR]
    groove.layers["bass"] = groove.layers["bass"] * 5.0
    groove.audio = sum(groove.layers.values()).astype(np.float32)
    own = gf.finish(groove, song, shape="straight")  # the song's own music: left alone and said so
    assert own.report["level"]["bass_shelf_db"] == 0.0 and "bass" in own.report["level"]["cannot_meet"]
    groove.source = "beat"
    e = gf.finish(groove, song, shape="straight")
    assert -6.5 <= e.report["level"]["bass_shelf_db"] < -1.0
    assert -3.0 <= e.report["level"]["bass_off_db"] <= 3.0
    assert "bass" not in e.report["level"]["cannot_meet"]
    assert -3.0 <= e.report["level"]["after_db"]["rms"] <= 0.0


def _beat(**kw) -> Groove:
    """A beat-only intro: the one kind still set against the song's fullest part."""
    g = _groove(**kw)
    g.source = "beat"
    return g


def _quiet_entry(db: float) -> Song:
    """Bars 4 to 11 (the entry on) are ``db`` quieter than the rest; the fuller part follows."""
    song = _song(bars=24)
    for x in song.stems.values():
        x[4 * BAR : 12 * BAR] *= 10 ** (db / 20)
    song.mix = sum(song.stems.values()).astype(np.float32)
    return song


def test_level_follows_the_fullest_part(unlevelled):
    e = gf.finish(_beat(), _quiet_entry(-4.0), shape="straight")
    lv = e.report["level"]
    assert -2.5 <= lv["under_fullest_db"] <= -1.5 and abs(lv["after_db"]["rms"]) <= 3.0
    assert not lv["cannot_meet"] and not e.report["warnings"]


def test_very_quiet_entry_keeps_the_intro_up_and_says_so():
    e = gf.finish(_beat(), _quiet_entry(-12.0), shape="straight")
    lv = e.report["level"]
    assert -2.5 <= lv["under_fullest_db"] <= -1.5
    assert abs(lv["bass_shelf_db"]) <= 6.5 and lv["bass_reference"] == "fullest" and abs(lv["bass_off_db"]) <= 3.0
    assert any("fullest" in w for w in e.report["warnings"])


def test_a_continuous_groove_is_left_as_the_song_and_glides_to_its_level(unlevelled):
    song = _song(bars=20)
    a, b = 0, 8 * BAR
    layers = {k: np.array(v[a:b]) for k, v in song.stems.items() if k != "vocals"}
    groove = Groove(np.array(song.mix[a:b]), 8, 8, "mix", 0, 8, layers, {"continuous": True, "pickup_beats": 1.0})
    e = gf.finish(groove, song)
    assert e.report["shape"] == "continuous" and not {"riser", "fill", "tail_beats", "lead_beats"} & set(e.report["added"])
    g = 10 ** (e.report["level"]["file_gain_db"] / 20)
    own = song.mix[8 * BAR - 200 : 8 * BAR + 200] * g
    np.testing.assert_allclose(e.audio[e.entry - 200 : e.entry + 200], own, atol=3e-3)
    np.testing.assert_allclose(e.audio[e.beat0 + BAR : e.beat0 + 2 * BAR] / g,
                               song.mix[BAR : 2 * BAR] * 10 ** (e.report["level"]["intro_gain_db"] / 20), atol=3e-3)
    step = np.abs(np.diff(e.audio[e.entry - BAR - 100 : e.entry + 100, 0]))
    assert step.max() <= 1.3 * np.abs(np.diff(song.mix[:, 0])).max()


def test_no_step_where_the_lead_in_starts_or_at_the_switch():
    e = gf.finish(_groove(gain=0.5), _song())
    step = np.abs(np.diff(e.audio[:, 0]))
    usual = step[e.beat0 : e.entry - BAR].max()
    for at in (e.entry - BAR, e.entry):
        assert step[at - RATE // 20 : at + RATE // 20].max() <= 1.5 * usual


def test_thin_bass_entry_is_judged_against_the_entry_like_the_file_check(unlevelled):
    song = _song(bars=24)
    song.stems["bass"][4 * BAR : 12 * BAR] *= 0.3
    song.mix = sum(song.stems.values()).astype(np.float32)
    e = gf.finish(_beat(), song, shape="straight")
    checks = {c.name: c for c in file_check.check(e.audio, bpm=BPM, intro_bars=8)}
    assert checks["intro_level"].passed and checks["intro_bass"].passed
    assert e.report["level"]["bass_reference"] == "after"


def test_the_file_check_agrees_on_level_and_bass():
    for db, ref in ((-4.0, "after"), (-12.0, "fullest")):
        e = gf.finish(_beat(), _quiet_entry(db), shape="straight")
        checks = {c.name: c for c in file_check.check(e.audio, bpm=BPM, intro_bars=8)}
        assert checks["intro_level"].passed, checks["intro_level"].why
        assert checks["intro_bass"].passed, checks["intro_bass"].why
        assert e.report["level"]["bass_reference"] == ref


def test_an_entry_with_no_bass_does_not_gut_the_intro():
    song = _song(bars=24)
    for x in song.stems.values():  # from the entry on for 8 bars: a high tone only
        x[4 * BAR : 12 * BAR] = 0.0
    song.stems["other"][4 * BAR : 12 * BAR] = 0.3 * np.sin(2 * np.pi * 900 * np.arange(8 * BAR) / RATE)[:, None]
    song.mix = sum(song.stems.values()).astype(np.float32)
    e = gf.finish(_groove(), song, shape="straight")
    lv = e.report["level"]
    assert abs(lv["bass_shelf_db"]) < 0.5 and -3.0 <= lv["under_fullest_db"] <= -1.0
    assert "bass" in lv["cannot_meet"] and any("left as the song has it" in w for w in e.report["warnings"])


def test_the_preroll_carries_the_beat_laid_on_top():
    song, groove = _song(bars=20), _groove(entry=12)
    groove.source, groove.window_bar = "mix", 4
    groove.layers["beat"] = np.full((8 * BAR, 2), 0.1, np.float32)
    lead = gf.preroll(groove, song, 100)
    np.testing.assert_allclose(lead, song.mix[4 * BAR - 100 : 4 * BAR] + 0.1, atol=1e-6)


def test_the_songs_own_music_is_shelved_only_when_the_bass_is_far_out(monkeypatch):
    song, groove = _song(), _groove()
    tone = (0.3 * np.sin(2 * np.pi * 1000 * np.arange(12 * BAR) / RATE)).astype(np.float32)
    song.stems["other"] = np.repeat(tone[:, None], 2, axis=1)
    song.mix = sum(song.stems.values()).astype(np.float32)
    groove.layers["other"] = song.stems["other"][: 8 * BAR]
    groove.audio = sum(groove.layers.values()).astype(np.float32)
    real = gf.level_checks
    for off, shelved in ((3.6, False), (5.0, True)):

        def fake(audio, rate, bpm, bars, off=off):
            level, bass = real(audio, rate, bpm, bars)
            tilt = [(v := gf.levels(x, rate))["bass"] - v["rms"] for x in (audio[500 : 8 * BAR], groove.audio[: 7 * BAR])]
            value = off + 4 * (tilt[0] - tilt[1])  # ``off`` plus what a shelf has moved (the gain cancels), magnified
            return level, gf.file_check.Check("intro_bass", abs(value) <= 3.0, value, 3.0, "")

        monkeypatch.setattr(gf, "level_checks", fake)
        e = gf.finish(groove, song, shape="straight")
        assert (e.report["level"]["bass_shelf_db"] < -0.3) == shelved


def test_the_songs_own_intro_within_3_db_gets_no_gain():
    song = _song(bars=20)
    e = gf.finish(_groove(gain=0.75), song, shape="straight")
    assert e.report["level"]["intro_gain_db"] == 0.0


def test_the_songs_own_intro_is_matched_to_the_bars_it_runs_into_not_the_fullest():
    song = _quiet_entry(-9.0)
    g = 10 ** (-9.0 / 20)
    e = gf.finish(_groove(gain=g * 1.2), song, shape="straight")
    assert -1.5 <= e.report["level"]["intro_gain_db"] < 0.0  # lowered to the verse; the fuller part later asks nothing
    e = gf.finish(_groove(gain=1.0), song, shape="straight")
    assert e.report["level"]["intro_gain_db"] <= -3.9


def test_no_gain_of_ours_makes_the_intro_end_over_the_first_bar():
    groove = _groove(gain=0.5)  # quiet enough to be turned up, but its last bar is already loud
    groove.audio[-BAR:] *= 1.9
    e = gf.finish(groove, _song(bars=20), shape="straight")
    lv = e.report["level"]
    assert lv["turned_down_for_the_end_db"] > 0 and lv["intro_gain_db"] >= 0.0
    loud = _groove()
    loud.audio[-BAR:] *= 1.6  # the song's own music at its own level is left as it is
    assert gf.finish(loud, _song(bars=20), shape="straight").report["level"]["intro_gain_db"] == 0.0


def test_a_preroll_that_does_not_meet_beat_one_is_bent_to_it():
    groove = _groove()
    groove.window_bar, groove.source = 0, "beat"
    groove.audio[:200] += 0.5
    e = gf.finish(groove, _song(), shape="straight")
    assert np.abs(np.diff(e.audio[: e.beat0 + 2, 0])).max() < 0.1


def _song_with_tail(tail: np.ndarray) -> Song:
    song = _song()
    empty = np.zeros_like(tail)
    stems = {k: np.concatenate([v, tail if k == "other" else empty]) for k, v in song.stems.items()}
    return Song(np.concatenate([song.mix, tail]), stems, BPM, 0, song.bars)


def test_dead_silence_at_the_end_is_cut_to_one_second():
    song = _song_with_tail(np.zeros((8 * RATE, 2), np.float32))
    e = gf.finish(_groove(), song, shape="straight")
    music_end = e.entry + 8 * BAR
    assert abs((len(e.audio) - music_end) / RATE - gf.END_KEEP_S) < 0.1
    assert abs(e.report["end_cut_s"] - 7.0) < 0.1
    assert not e.audio[-1].any()


def test_a_quiet_fade_out_is_kept_whole():
    n = 8 * RATE
    fade = 0.2 * np.sin(2 * np.pi * 220 * np.arange(n) / RATE) * 10 ** (-50 * np.arange(n) / n / 20)
    song = _song_with_tail(np.repeat(fade[:, None], 2, axis=1).astype(np.float32))
    e = gf.finish(_groove(), song, shape="straight")
    assert e.report["end_cut_s"] == 0.0
    assert len(e.audio) - e.entry == len(song.mix) - song.at(4)


def test_a_song_that_ends_on_its_music_is_not_cut():
    song = _song()
    e = gf.finish(_groove(), song, shape="straight")
    assert e.report["end_cut_s"] == 0.0 and len(e.audio) - e.entry == len(song.mix) - song.at(4)


def test_a_continuous_intro_louder_than_its_verse_is_the_songs_own_and_stays():
    song = _quiet_entry(-9.0)
    e = gf.finish(_groove(gain=10 ** (-9.0 / 20) * 1.2, continuous=True), song)
    assert e.report["level"]["intro_gain_db"] == 0.0


def test_an_intro_well_under_its_verse_is_raised_close_to_it():
    e = gf.finish(_groove(gain=0.7), _song(), shape="straight")
    assert 1.5 <= e.report["level"]["intro_gain_db"] <= 2.6


def _scaled(gains: dict, **report) -> Groove:
    """An 8-bar intro of the song's own music with ``{bar: dB}`` turned on some bars."""
    groove = _groove(continuous=True, segments=[[0, 8, "lead"]], **report)
    env = np.ones(len(groove.audio), np.float32)
    for k, db in gains.items():
        env[k * BAR:(k + 1) * BAR] = 10 ** (db / 20)
    groove.audio *= env[:, None]
    groove.layers = {name: x * env[:, None] for name, x in groove.layers.items()}
    return groove


def _bar_db(e, k):
    return gf.levels(e.audio[e.beat0 + k * BAR:e.beat0 + (k + 1) * BAR], RATE)["rms"]


def test_one_bar_that_falls_out_is_raised_and_a_rise_over_several_bars_is_left():
    e = gf.finish(_scaled({5: -5.0}), _song())
    assert abs(_bar_db(e, 5) - _bar_db(e, 1)) < 1.5 and list(e.report["bars_raised_db"]) == ["bar 6"]
    for gains in ({4: -6.0, 5: -6.0, 6: -6.0, 7: -6.0}, {5: 5.0}, {0: -3.0, 5: -5.0}):
        assert gf.finish(_scaled(gains), _song()).report["bars_raised_db"] == {}


def test_bars_left_quieter_by_taking_their_voice_out_are_raised():
    groove = _scaled({4: -4.5, 5: -4.5, 6: -4.5, 7: -4.5}, voice_replaced_bars=[4, 5, 6, 7])
    e = gf.finish(groove, _song())
    assert all(abs(_bar_db(e, k) - _bar_db(e, 1)) < 2.0 for k in (4, 5, 6))
    assert set(e.report["bars_raised_db"]) == {"bar 5", "bar 6", "bar 7"}      # the last bar may break down


def test_silence_inside_the_intro_gets_the_same_beat_of_another_bar():
    groove = _groove(continuous=True)
    a, b = 4 * BAR + 2 * BEAT, 4 * BAR + 3 * BEAT + BEAT // 2
    for x in (groove.audio, *groove.layers.values()):
        x[a:b] = 0.0
    e = gf.finish(groove, _song())
    assert np.abs(e.audio[e.beat0 + a:e.beat0 + a + BEAT // 4]).max() > 0.05
    assert [bar for bar, _ in e.report["holes_filled"]] == [5]
    assert gf.finish(_groove(continuous=True), _song()).report["holes_filled"] == []


def test_an_own_intro_the_file_check_finds_too_quiet_is_raised_to_pass_it():
    song = _song(bars=16)
    song.mix[song.at(8):] *= 10 ** (4.5 / 20)     # near the 4 bars it runs into, far under the 8 the check reads
    groove = _groove(gain=10 ** (-1.0 / 20), continuous=True)
    assert not gf.level_checks(np.concatenate([groove.audio, song.mix[song.at(4):]]), RATE, BPM, 8)[0].passed
    e = gf.finish(groove, song)
    assert e.report["level"]["intro_gain_db"] > 0.2
    assert gf.level_checks(e.audio, RATE, BPM, 8)[0].passed


def test_two_neighbouring_bars_that_fall_out_are_raised_together():
    e = gf.finish(_scaled({2: -2.6, 3: -1.8}), _song())
    assert list(e.report["bars_raised_db"]) == ["bar 3", "bar 4"]


def test_a_file_without_a_fault_is_levelled_as_before_the_listeners_ways(monkeypatch):
    """DJAI-680: heard for every song, they moved an approved file: the ramp between two raised bars was gone."""
    monkeypatch.setattr(gf, "_file_checks", lambda edit, song: [])                  # no alarm
    turn, on_line = gf.turn_bars, []

    def watched(groove, song, gains):
        out = turn(groove, song, gains)
        if {2, 3} <= set(gains):
            on_line.append(gf._db(out.audio[3 * BAR - 20:3 * BAR + 20]) - gf._db(groove.audio[3 * BAR - 20:3 * BAR + 20]))
        return out

    monkeypatch.setattr(gf, "turn_bars", watched)
    e = gf.finish(_scaled({2: -2.6, 3: -1.8}), _song())
    assert list(e.report["bars_raised_db"]) == ["bar 3", "bar 4"]
    assert on_line and max(map(abs, on_line)) < 0.1                                 # back to nothing on the line


@pytest.mark.parametrize("old, new, taken", [((), (), False), (("intro_level",), (), True), (("intro_level",), ("intro_level",), False),
                                             ((), ("intro_level",), False), (("intro_level",), ("intro_end",), False),
                                             (("true_peak",), (), False)])
def test_the_listeners_ways_are_taken_only_on_a_fault_and_only_when_they_rank_better(monkeypatch, old, new, taken):
    made = []

    def build(groove, song, shape, seed, level_nudge_db):
        made.append(gf._NEW_WAYS.get())
        return gf.Edit(groove.audio, BPM, 0, len(groove.audio), 8, RATE, {"way": gf._NEW_WAYS.get()})

    def checks(edit, song):
        return [file_check.Check(name, False, 3.0, 2.0, "bar 3") for name in (new if edit.report["way"] else old)]

    monkeypatch.setattr(gf, "_made", build)
    monkeypatch.setattr(gf, "_file_checks", checks)
    e = gf.finish(_groove(continuous=True), _song())
    assert e.report["way"] is taken and ("listener_ways" in e.report) is taken
    assert made == ([False, True] if old and old != ("true_peak",) else [False])   # nothing more is built without a fault
    assert gf._NEW_WAYS.get()                                                     # left as it was found


def test_a_hole_that_no_other_bar_can_fill_gets_the_ring_of_the_beat_before():
    groove = _groove(continuous=True)
    groove.layers.pop("drums")
    groove.audio = sum(groove.layers.values()).astype(np.float32)
    a, b = 4 * BAR + 2 * BEAT, 4 * BAR + 3 * BEAT
    for k in range(8):                                                    # the same rest in every bar
        for x in (groove.audio, *groove.layers.values()):
            x[k * BAR + 2 * BEAT:k * BAR + 3 * BEAT] = 0.0
    e = gf.finish(groove, _song())
    hole = e.audio[e.beat0 + a + 1000:e.beat0 + b - 1000]
    assert -45.0 < gf._db(hole) - gf._db(e.audio[e.beat0:e.entry]) < -20.0


def test_a_borrowed_beat_takes_the_level_of_the_bar_it_goes_into():
    a, b = 4 * BAR + 2 * BEAT, 4 * BAR + 3 * BEAT

    def filled_level(groove):
        for x in (groove.audio, *groove.layers.values()):
            x[a:b] = 0.0
        out, filled = gf.fill_holes(groove, _song())
        assert filled
        return gf._db(out.audio[a + 500:b - 500])

    assert abs(filled_level(_scaled({})) - filled_level(_scaled({4: -8.0})) - 8.0) < 1.5


def test_an_opening_that_falls_apart_is_handed_over_not_patched():
    groove = _scaled({k: -7.0 for k in (4, 5, 6, 7)})
    groove.report["quiet_opening"] = {"fallen_bars": [4, 5, 6, 7], "fallen_bed_bar": 8}
    out, bars = gf.hand_over(groove, _song())
    assert bars == [5, 6, 7, 8] and out.report["handed_over"]
    assert gf._db(out.audio[5 * BAR:6 * BAR]) - gf._db(groove.audio[5 * BAR:6 * BAR]) > 4.0
    np.testing.assert_allclose(out.audio[:4 * BAR - BEAT], groove.audio[:4 * BAR - BEAT])
    assert all(name.endswith("held") for name in gf.finish(groove, _song()).report.get("bars_raised_db", {}))


def test_a_repair_that_makes_a_file_check_worse_is_left_out_and_named(monkeypatch):
    def harmful(groove, song):
        return gf.turn_bars(groove, song, {2: 8.0}), {"bar 3": 8.0}

    monkeypatch.setattr(gf, "even_bars", harmful)
    e = gf.finish(_groove(continuous=True), _song())
    assert any(line.startswith("even_bars") and "intro_steady" in line for line in e.report["repairs_dropped"])
    assert _bar_db(e, 2) - _bar_db(e, 1) < 2.0


def test_a_level_nudge_moves_the_intro_only():
    loud = gf.nudge_intro(np.ones((100000, 2), np.float32), 50000, RATE / 2, 1.5)
    assert loud[0, 0] == pytest.approx(10 ** (1.5 / 20), rel=1e-4) and np.all(loud[50000:] == 1.0)


def test_the_finished_file_is_measured_and_reported_at_its_final_level():
    e = gf.finish(_groove(), _song(), shape="straight")
    level, peak = e.report["loudness"], e.report["peak"]["true_peak_dbtp"]
    assert level["after_lufs"] == pytest.approx(loudness._lufs(e.audio, RATE), abs=0.01)
    assert peak == level["true_peak_dbtp"] == pytest.approx(gf.true_peak_db(e.audio), abs=0.01) and peak <= -1.0
    assert level["capped"] and level["shortfall_lu"] > 0       # drum hits far above the loudness: the cap binds
    assert any(w.startswith("loudness: ") for w in e.report["warnings"])
    assert e.report["level"]["file_gain_db"] == pytest.approx(level["gain_db"], abs=0.01)


def test_without_limiting_the_song_is_untouched_but_for_one_gain():
    song = _song(drum=0.02, bass=0.3)                          # a steady bass under small drums: room for the gain
    layers = {k: v for k, v in _bars(8, drum=0.02, bass=0.3).items() if k != "vocals"}
    e = gf.finish(Groove(sum(layers.values()), 8, 4, "stems", 0, 4, layers, {}), song, shape="straight")
    level = e.report["loudness"]
    assert level["max_limiter_reduction_db"] == 0.0 and level["after_lufs"] == pytest.approx(-14.0, abs=0.1)
    gain = 10 ** (e.report["level"]["file_gain_db"] / 20)
    np.testing.assert_allclose(e.audio[e.entry:], song.mix[song.at(4):] * gain, atol=2e-3)


def _checks(**failed):
    """Three judged checks; the ones named in ``failed`` fail with that value against a limit of 1."""
    names = ("intro_bass", "intro_steady", "intro_gaps")
    return [file_check.Check(n, n not in failed, failed.get(n, 0.0), 1.0, "") for n in names]


def test_a_repair_that_cures_more_than_it_worsens_is_kept():
    assert gf.lost_by(_checks(intro_bass=1.5), _checks(intro_bass=1.2, intro_steady=4.0, intro_gaps=2.0)) == []
    assert gf.lost_by(_checks(intro_bass=1.5), _checks(intro_steady=4.0)) == ["intro_bass"]     # one fault for another
    assert gf.lost_by(_checks(intro_steady=5.0), _checks(intro_steady=4.0)) == ["intro_steady"]


def test_an_advisory_check_does_not_decide_a_repair():
    note = file_check.Check("loudness", True, -14.0, -14.0, "", advisory=True)
    off = file_check.Check("loudness", False, -20.0, -14.0, "", advisory=True)
    assert gf.lost_by([*_checks(), off], [*_checks(), note]) == []


def _sub_heavy_intro() -> tuple[Groove, Song]:
    """An intro whose deep bass is as loud as the verse's while everything above it is 5 dB down."""
    song = _song(bars=16)
    groove = _groove(continuous=True)
    sub = (0.4 * np.sin(2 * np.pi * 35.0 * np.arange(len(groove.audio)) / RATE)).astype(np.float32)[:, None]
    groove.audio = (groove.audio * 10 ** (-5 / 20) + sub).astype(np.float32)
    at = song.at(4)
    song.mix[at:] += np.resize(sub, song.mix[at:].shape)
    return groove, song


def test_an_intro_heard_far_under_its_verse_is_raised_though_its_full_band_level_is_not():
    groove, song = _sub_heavy_intro()
    line = song.at(4)
    assert gf.own_gain(groove, song, line)[0] == 0.0
    extra, facts = gf.heard_raise(groove, song, line, 0.0)
    assert facts["intro_heard_under_next_bars_db"] > gf.HEARD_UNDER_DB
    assert 1.0 < extra <= gf.OWN_MAX_GAIN_DB
    assert facts["intro_heard_under_next_bars_db"] - extra >= gf.HEARD_RAISED_TO_DB - 0.01   # never over the verse


def test_an_intro_near_its_verse_gets_no_raise_whatever_comes_later():
    song = _song(bars=20)
    song.mix[song.at(12):] *= 2.0                                                     # a chorus after the verse
    assert gf.heard_raise(_groove(continuous=True), song, song.at(4), 0.0)[0] == 0.0


def test_a_cut_made_for_deep_bass_is_taken_back_as_far_as_the_intro_is_heard_under_its_verse():
    song = _song(bars=16)
    groove = _groove(continuous=False)
    groove.audio = (groove.audio * 10 ** (1 / 20)).astype(np.float32)          # as heard: 1 dB over its verse
    extra, facts = gf.heard_raise(groove, song, song.at(4), -3.5)
    under = facts["intro_heard_under_next_bars_db"]
    assert extra > 0.5 and under - (-3.5 + extra) == pytest.approx(gf.HEARD_RAISED_TO_DB, abs=0.05)


def test_a_drum_intro_does_not_hold_the_whole_song_down():
    """Sharp hits in the intro only: they come down to the ceiling, the intro keeps its level, and the song's
    samples are the same. An intro already under it is not touched."""
    rate, rng = 44100, np.random.default_rng(3)
    song = (0.05 * rng.standard_normal((4 * rate, 2))).clip(-0.2, 0.2).astype(np.float32)
    intro = (0.02 * rng.standard_normal((2 * rate, 2))).astype(np.float32)
    for at in range(0, 2 * rate, rate // 4):
        intro[at : at + 400] += (0.28 * np.exp(-np.arange(400) / 80) * np.cos(np.arange(400) / 6))[:, None].astype(np.float32)
    audio = np.concatenate([intro, song])
    out, over = gf.tame_hits(audio, len(intro), rate, gf.true_peak_db(song))
    assert over > 1.0
    assert gf.true_peak_db(out[: len(intro)]) <= gf.true_peak_db(song) + 0.05
    assert abs(gf._db(out[: len(intro)]) - gf._db(intro)) < 0.5
    np.testing.assert_array_equal(out[len(intro) :], song)
    same, none = gf.tame_hits(np.concatenate([song[:rate] * 0.5, song]), rate, rate, gf.true_peak_db(song))
    assert none == 0.0 and same.shape == (5 * rate, 2)


def test_hits_are_tamed_only_when_the_file_gets_louder_by_it(monkeypatch):
    calls = []

    def standard(audio, rate):
        calls.append(audio)
        return audio, {"capped": len(calls) == 1, "gain_db": 0.0, "before_lufs": -20.0, "after_lufs": -17.0 if len(calls) == 1 else second}

    monkeypatch.setattr(gf, "to_standard", standard)
    monkeypatch.setattr(gf, "loses_low_hits", lambda *_: False)        # its own test; here no low hit is lost
    audio = np.concatenate([_noise(2, 0.8), _noise(2, 0.1)])
    for second, kept in ((-16.8, False), (-14.0, True)):
        calls.clear()
        out, level, over = gf._to_standard(audio, len(audio) // 2, 44100, 120.0)
        assert len(calls) == 2 and (over > 0) is kept
        assert level["after_lufs"] == (second if kept else -17.0)
        assert np.array_equal(out, audio) is not kept


def _noise(seconds: int, peak: float) -> np.ndarray:
    x = np.random.default_rng(8).standard_normal((seconds * 44100, 2)).astype(np.float32)
    return x * (peak / np.abs(x).max())


def test_bars_just_out_of_level_are_turned_gently():
    loud = gf.gentle_bars([-18.0, -18.0, -18.0, -18.0, -18.0, -15.7, -18.0], 0.0)
    assert list(loud) == [5] and -0.5 < loud[5] < -0.3                               # the loud bar comes down
    soft = gf.gentle_bars([-16.2, -13.5, -13.5, -13.5, -13.5, -13.5, -13.5], 0.0)
    assert list(soft) == [0] and 0.7 < soft[0] < 0.9                                 # the soft one comes up
    assert gf.gentle_bars([-18.0] * 7, 0.0) == {}                                    # level already
    assert gf.gentle_bars([-13.0, -13.0, -13.0, -13.0, -19.0, -20.0, -19.0], 0.0) == {}  # the song's own fall
    assert gf.gentle_bars([-18.0] * 5 + [-15.2, -15.2], 0.0)[5] < 0                  # 0.9 dB: still gentle
    assert gf.gentle_bars([-18.0] * 5 + [-14.5, -18.0], 0.0) == {}                   # 1.6 dB: not


def test_a_level_just_short_comes_from_the_bars_that_are_not_loud():
    bars = np.array([-18.2, -17.6, -17.3, -18.2, -18.2, -15.8, -14.4])
    turned = gf.gentle_bars(list(bars), 0.1)
    after = bars + [turned.get(k, 0.0) for k in range(7)]
    mean = lambda x: 10 * np.log10(np.mean(10 ** (x / 10)))  # noqa: E731
    assert mean(after) - mean(bars) >= 0.1
    assert np.max(np.abs(after[:6] - np.median(after[:6]))) <= gf.STEADY_LIMIT_DB
    assert max(abs(v) for v in turned.values()) <= gf.EVEN_MOST_DB and turned.get(6, 0.0) == 0.0


def test_one_bar_just_over_the_steadiness_limit_is_brought_inside_it():
    song, groove = _song(), _scaled({5: 2.4})
    e = gf.finish(groove, song)
    steady = {c.name: c for c in file_check.check(e.audio, bpm=BPM, intro_bars=8, rate=RATE)}["intro_steady"]
    assert steady.passed and list(e.report["bars_raised_db"]) == ["bar 6 evened"]
    assert -gf.EVEN_MOST_DB <= e.report["bars_raised_db"]["bar 6 evened"] < 0
    assert gf.finish(_scaled({5: 1.0}), song).report["bars_raised_db"] == {}         # inside the limit: untouched


def _thin_bass(share: float) -> Groove:
    """An intro as loud as the verse with only ``share`` of its bass; a mid tone makes up the level."""
    groove = _groove(continuous=True, segments=[[0, 8, "lead"]])
    stems = _bars(8, drum=0.2, bass=0.15 * share)
    tone = 0.15 * (1 - share ** 2) ** 0.5 * np.sin(2 * np.pi * 440.0 * np.arange(8 * BAR) / RATE)
    stems["other"] = np.repeat(tone[:, None], 2, axis=1).astype(np.float32)
    groove.layers = {k: v for k, v in stems.items() if k != "vocals"}
    groove.audio = sum(groove.layers.values()).astype(np.float32)
    return groove


def test_bass_a_little_short_in_the_finished_file_is_restored_by_a_light_shelf(monkeypatch):
    song = _song(drum=0.2)
    base = gf._repaired(_thin_bass(0.6), song, "auto", 0)
    plain = gf.publish(base)
    assert not gf.level_checks(plain.audio, RATE, BPM, 8)[1].passed
    monkeypatch.setattr(gf, "OWN_SHELF_FROM_DB", 3.0)
    e = gf.keep_bass(base, plain, song)
    fixed = e.report["intro_bass_repair"]
    assert fixed["was_db"] < -gf.BASS_WINDOW_DB < fixed["now_db"] and 0.0 < fixed["shelf_db"] <= 3.0
    assert gf.level_checks(e.audio, RATE, BPM, 8)[1].passed
    gain = 10 ** ((gf._db(e.audio[e.entry:]) - gf._db(plain.audio[plain.entry:])) / 20)
    np.testing.assert_allclose(e.audio[e.entry:], plain.audio[plain.entry:] * gain, atol=2e-3)    # the song: one gain


def test_bass_far_short_is_left_as_the_song_has_it():
    e = gf.finish(_thin_bass(0.2), _song(drum=0.2))
    assert "intro_bass_repair" not in e.report and not gf.level_checks(e.audio, RATE, BPM, 8)[1].passed


def test_a_recording_that_begins_inside_its_first_beat_gets_that_beat_from_another_bar():
    groove, cut = _groove(continuous=True), int(0.05 * RATE)
    want = groove.audio[BAR:BAR + BEAT // 2].copy()
    for x in (groove.audio, *groove.layers.values()):
        x[:cut] = 0.0
    out, begun = gf.first_beat(groove, _song())
    assert begun[0] == 2 and begun[1] >= 45.0
    assert np.allclose(out.audio[:BEAT // 2], want)
    assert np.array_equal(out.audio[BEAT:], groove.audio[BEAT:])
    assert np.allclose(sum(out.layers.values()), out.audio, atol=1e-5)


@pytest.mark.parametrize("silent_beats", [0.0, 0.75])
def test_a_first_beat_that_sounds_or_is_a_rest_is_left_alone(silent_beats):
    groove = _groove(continuous=True)
    for x in (groove.audio, *groove.layers.values()):
        x[:int(silent_beats * BEAT)] = 0.0
    out, begun = gf.first_beat(groove, _song())
    assert out is groove and begun == []


@pytest.mark.parametrize("raised_db, shelved", [(2.0, True), (0.0, False)])
def test_bass_a_little_over_is_shelved_only_when_our_own_raise_put_it_there(raised_db, shelved):
    song = _song(drum=0.2, bass=0.09)
    base = gf._repaired(_thin_bass(0.95), song, "auto", 0)
    base.report["level"]["intro_gain_db"] = raised_db
    plain = gf.publish(base)
    over = gf.level_checks(plain.audio, RATE, BPM, 8)[1]
    assert not over.passed and 0.0 < over.value < gf.OWN_SHELF_FROM_DB
    e = gf.keep_bass(base, plain, song)
    assert ("intro_bass_repair" in e.report) is shelved
    assert gf.level_checks(e.audio, RATE, BPM, 8)[1].passed is shelved


def _sung_from(seconds_before: float, under: float = 0.0) -> tuple[Song, int]:
    """A song whose voice starts so long before bar 4 after near silence (``under``: its level before that)."""
    song = _song()
    line = song.at(4)
    voice = np.full_like(song.mix, under)
    a = line - int(seconds_before * song.rate)
    voice[a:] = 0.2 * np.sin(2 * np.pi * 300 * np.arange(len(voice) - a) / song.rate)[:, None]
    song.stems["vocals"] = voice.astype(np.float32)
    song.mix = sum(song.stems.values())
    return song, line


def test_a_word_that_starts_just_before_the_entry_is_taken_from_its_start():
    song, line = _sung_from(0.040)
    assert 0.038 * song.rate <= line - gf.voice_attack(song, line) <= 0.052 * song.rate
    intro = np.zeros((song.rate, 2), np.float32)
    out, _ = gf.join(intro, song, line)
    n = int(0.030 * song.rate)
    assert np.allclose(out[-n:], song.mix[line - n:line], atol=1e-4)          # the song itself, whole, before the line


@pytest.mark.parametrize("before, under", [(0.0, 0.0), (0.5, 0.0)])
def test_a_voice_that_starts_on_the_line_or_sings_through_it_moves_nothing(before, under):
    song, line = _sung_from(before, under)
    assert gf.voice_attack(song, line) == line


def test_a_bass_three_to_four_db_under_is_lifted_when_the_peak_ceiling_has_room():
    song = _song(drum=0.2)
    base = gf._repaired(_thin_bass(0.6), song, "auto", 0)
    plain = gf.publish(base)
    was = gf.level_checks(plain.audio, RATE, BPM, 8)[1]
    assert not was.passed and -gf.OWN_SHELF_FROM_DB <= was.value < -gf.BASS_WINDOW_DB
    e = gf.keep_bass(base, plain, song)
    fixed = e.report["intro_bass_repair"]
    assert fixed["shelf_db"] > 0 and gf.level_checks(e.audio, RATE, BPM, 8)[1].passed
    assert e.report["peak"]["true_peak_dbtp"] <= gf.CEILING_DBTP


@pytest.mark.parametrize("nudge, room_db, added", [(0.0, 3.0, 1.0), (0.0, 0.5, 0.45), (-1.0, 3.0, None)])
def test_an_intro_still_quiet_after_publishing_is_raised_once_within_the_peak_room(monkeypatch, nudge, room_db, added):
    monkeypatch.setattr(gf, "LIFT_SQUASH_DB", room_db)  # this song's peaks are at the ceiling: the room is this much
    song = _song(drum=0.2)
    base = gf._repaired(_groove(continuous=True), song, "auto", 0)
    quiet = base.audio.copy()
    quiet[: base.entry] *= 10 ** (-5.0 / 20)
    base = gf.replace(base, audio=quiet)
    plain = gf.publish(base, nudge)
    was = gf.level_checks(plain.audio, RATE, BPM, 8)[0]
    assert not was.passed and was.value < 0
    _, out = gf.raise_quiet(base, plain, song, nudge)
    if added is None:  # a listener who asked for quieter is not overruled
        assert out is plain
        return
    assert added <= out.report["intro_level_repair"]["added_db"] <= room_db + 0.05
    now = gf.level_checks(out.audio, RATE, BPM, 8)[0]
    assert now.value > was.value + 0.3 and (now.passed or room_db < 1.0)
    assert out.report["peak"]["true_peak_dbtp"] <= gf.CEILING_DBTP


def test_a_loop_of_a_recording_that_starts_late_has_no_hole_on_each_repeat():
    groove = _groove(continuous=False, segments=[(0, 2, "open")] * 3 + [(0, 2, "lead")])
    cut, two = int(0.2 * RATE), 2 * BAR
    for x in (groove.audio, *groove.layers.values()):
        for k in range(4):
            x[k * two : k * two + cut] = 0.0
    out, begun = gf.first_beat(groove, _song())
    assert begun
    for k in range(4):  # bars 1, 3, 5 and 7
        assert np.abs(out.audio[k * two : k * two + cut]).max() > 0.05
    assert np.allclose(sum(out.layers.values()), out.audio, atol=1e-5)


def test_an_intro_ending_louder_than_the_song_begins_is_turned_down_on_the_finished_sound():
    song = _song()
    done = gf.publish(gf._repaired(_groove(), song, "auto", 0))
    assert gf.end_level(done, song) is done  # an intro that passes is not touched
    loud = done.audio.copy()
    loud[: done.entry] *= 10 ** (3.0 / 20)
    out = gf.end_level(gf.replace(done, audio=loud), song)
    end = file_check.check_intro_end(out.audio.mean(axis=1)[:: RATE // file_check.ASR], BPM, 8)
    assert out.report["intro_end_turned_down_db"] > 0 and end.value <= file_check.END_STEP_DB + 0.1
    np.testing.assert_array_equal(out.audio[out.entry:], loud[done.entry:])  # the song is untouched


@pytest.mark.parametrize("hit_db, lost", [(0.0, False), (-6.0, True)])
def test_the_hits_are_held_only_where_the_sheets_reading_says_one_was_lost(hit_db, lost):
    made = _song().mix
    done = made * 0.7                                                    # one gain for all loses nothing
    done[10 * BAR : 10 * BAR + BEAT // 2] *= 10 ** (hit_db / 20)         # one hit of the song pushed down
    assert gf.loses_low_hits(made, done, 8 * BAR, RATE, BPM) is lost


def test_the_limiters_question_is_read_at_the_fit_alone_as_before_the_sheet_read_two_places(monkeypatch):
    """This answer changes the file that is built. The sheet's line reads every kick at a second place (``clock``) and knows the made beat's kicks
    (``made``); the build's question gives neither, and without them ``compare_kicks`` reads as it did."""
    from djai.lean.song_check import plain

    asked, real = [], plain.compare_kicks
    monkeypatch.setattr(plain, "compare_kicks", lambda *a, **k: (asked.append(k), real(*a, **k))[1])
    made = _song().mix
    gf.loses_low_hits(made, made * 0.7, 8 * BAR, RATE, BPM)
    assert len(asked) == 1 and set(asked[0]) == {"entry_s", "bar_s", "their_bar_s", "about_s", "intro_bars"}
