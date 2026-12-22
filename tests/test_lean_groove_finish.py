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
        return audio, {"gain_db": 0.0, "reason": None, "true_peak_dbtp": round(gf.true_peak_db(audio), 2)}

    monkeypatch.setattr(gf, "to_standard", keep)


def test_layout_level_peak_and_untouched_song(unlevelled):
    song = _song()
    e = gf.finish(_groove(gain=0.4), song, shape="straight")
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


def test_riser_ends_at_switch_and_stays_under_the_groove(unlevelled):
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


def test_fill_keeps_the_beat(unlevelled):
    song, groove = _song(), _groove()
    plain = gf.finish(groove, song, shape="straight")
    fill = gf.finish(groove, song, shape="fill")
    last = slice(fill.entry - BAR, fill.entry)
    assert gf._db(fill.audio[last]) >= gf._db(plain.audio[last]) - 0.3
    assert np.abs(fill.audio[last] - plain.audio[last]).max() > 0.01


def test_auto_picks_drop_riser_straight():
    groove = _groove()
    assert gf.finish(groove, _song()).report["shape"] == "straight"
    thin = _song()
    for k in ("drums", "bass"):
        thin.stems[k][4 * BAR:8 * BAR] *= 0.05
    thin.mix = sum(thin.stems.values()).astype(np.float32)
    e = gf.finish(groove, thin)
    assert e.report["shape"] == "drop" and e.report["reason"]
    assert gf.finish(groove, _song(drum=0.7, bass=0.3)).report["shape"] == "riser"


def test_vocal_pickup_is_kept():
    song = _song()
    voice = (0.2 * np.sin(2 * np.pi * 440 * np.arange(BEAT) / RATE)).astype(np.float32)
    song.stems["vocals"][4 * BAR - BEAT:4 * BAR] = voice[:, None]
    song.mix = sum(song.stems.values()).astype(np.float32)
    with_it = gf.finish(_groove(pickup_beats=1.0), song, shape="straight")
    without = gf.finish(_groove(), song, shape="straight")
    d = with_it.audio[:with_it.entry] - without.audio[:without.entry]
    assert gf._db(d[-BEAT:-BEAT // 8]) > -30 and gf._db(d[:-BEAT]) < -60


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
    e = gf.finish(groove, song, shape="straight")
    assert -6.5 <= e.report["level"]["bass_shelf_db"] < -1.0
    assert -3.0 <= e.report["level"]["bass_off_db"] <= 3.0
    assert "bass" not in e.report["level"]["cannot_meet"]
    assert -3.0 <= e.report["level"]["after_db"]["rms"] <= 0.0


def _quiet_entry(db: float) -> Song:
    """Bars 4 to 11 (the entry on) are ``db`` quieter than the rest; the fuller part follows."""
    song = _song(bars=24)
    for x in song.stems.values():
        x[4 * BAR : 12 * BAR] *= 10 ** (db / 20)
    song.mix = sum(song.stems.values()).astype(np.float32)
    return song


def test_level_follows_the_fullest_part(unlevelled):
    e = gf.finish(_groove(), _quiet_entry(-4.0), shape="straight")
    lv = e.report["level"]
    assert -2.5 <= lv["under_fullest_db"] <= -1.5 and abs(lv["after_db"]["rms"]) <= 3.0
    assert not lv["cannot_meet"] and not e.report["warnings"]


def test_very_quiet_entry_keeps_the_intro_up_and_says_so():
    e = gf.finish(_groove(), _quiet_entry(-12.0), shape="straight")
    lv = e.report["level"]
    assert -2.5 <= lv["under_fullest_db"] <= -1.5
    assert abs(lv["bass_shelf_db"]) <= 6.5 and lv["bass_reference"] == "fullest" and abs(lv["bass_off_db"]) <= 3.0
    assert any("fullest" in w for w in e.report["warnings"])


def test_last_bar_rises_at_most_a_little():
    song = _song()
    voice = (0.6 * np.sin(2 * np.pi * 440 * np.arange(BAR) / RATE)).astype(np.float32)
    song.stems["vocals"][3 * BAR : 4 * BAR] = voice[:, None]
    song.mix = sum(song.stems.values()).astype(np.float32)
    e = gf.finish(_groove(pickup_beats=4.0), song, shape="riser")
    assert e.report["level"]["last_bar_change_db"] <= 1.5
    assert e.report["added"]["last_bar_held_db"] < 0


def test_thin_bass_entry_is_judged_against_the_entry_like_the_file_check(unlevelled):
    song = _song(bars=24)
    song.stems["bass"][4 * BAR : 12 * BAR] *= 0.3
    song.mix = sum(song.stems.values()).astype(np.float32)
    e = gf.finish(_groove(), song, shape="straight")
    checks = {c.name: c for c in file_check.check(e.audio, bpm=BPM, intro_bars=8)}
    assert checks["intro_level"].passed and checks["intro_bass"].passed
    assert e.report["level"]["bass_reference"] == "after"


def test_the_file_check_agrees_on_level_and_bass():
    for db, ref in ((-4.0, "after"), (-12.0, "fullest")):
        e = gf.finish(_groove(), _quiet_entry(db), shape="straight")
        checks = {c.name: c for c in file_check.check(e.audio, bpm=BPM, intro_bars=8)}
        assert checks["intro_level"].passed, checks["intro_level"].why
        assert checks["intro_bass"].passed, checks["intro_bass"].why
        assert e.report["level"]["bass_reference"] == ref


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
