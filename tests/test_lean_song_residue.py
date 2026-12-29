"""Hits the finished file has over the recording, also right beside a kick (DJAI-660). Made-up songs, planted hits: the cases of two real songs whose doubled hits no sheet named."""
from __future__ import annotations

import subprocess

import numpy as np
import pytest

pytest.importorskip("librosa")

from djai.lean.one_tempo import keyframe_stretch, one_ratio  # noqa: E402
from djai.lean.song_check import plain, residue, sheet  # noqa: E402
from djai.lean.tempo_grid import Anchor, TempoGrid  # noqa: E402
from made_songs import SONGS, make  # noqa: E402

RATE = 44100
FAST = 1.008


def _mp3(x, tmp_path):
    made = tmp_path / "a.mp3"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "-", "-b:a", "320k", str(made)], input=x.astype("<f4").tobytes(), check=True)
    return plain.decode(made, trimmed=True)


@pytest.fixture(scope="module")
def song():
    parts = make(SONGS["c09"])
    bar = 240 / 122
    kicks, _ = plain.low_hits(parts["drums"].mean(axis=1))
    n = int(len(parts["mix"]) / FAST)
    first = int(kicks[3] * RATE)
    return {"mono": parts["mix"].mean(axis=1), "drums": parts["drums"].mean(axis=1), "bar": bar, "kicks": kicks, "file": one_ratio(parts["mix"], FAST, RATE, n),
            "beat": one_ratio(parts["drums"], FAST, RATE, n), "kick": parts["drums"][first - 200:first + int(0.16 * RATE)] * np.linspace(1, 0, 200 + int(0.16 * RATE))[:, None]}


def _near(song, bar):
    """Second of the file of the kick nearest to the start of file bar ``bar``."""
    k = song["kicks"]
    return float(k[np.argmin(np.abs(k - (bar - 1) * song["bar"]))]) / FAST


def _read(song, file, tmp_path, runs=()):
    grid = TempoGrid((Anchor(0, 0.0, 122.0 * FAST),))
    made = _mp3(0.8 * np.tanh(1.1 * file), tmp_path)
    found = plain.compare_song(made, song["mono"], song["drums"], grid=grid, from_bar=8, natives=[122.0], about_s=8 * song["bar"], placed=True)
    report = {"entry_bar": 8, "groove": {"beat_under": {"runs": [{"bars": list(r)} for r in runs]}}}
    return sheet._added(report, [song["mono"], song["drums"]], made, found.walk, grid)[0]


def _plant(song, bars, late_s, db):
    file = song["file"].copy()
    for bar in bars:
        a = int((_near(song, bar) + late_s) * RATE)
        file[a:a + len(song["kick"])] += song["kick"] * 10 ** (db / 20)
    return file


def test_a_song_left_as_it_is_has_nothing_added(song, tmp_path):
    line = _read(song, song["file"], tmp_path)
    assert line.state == sheet.OK and line.bars == () and "can be seen" in line.says


@pytest.mark.parametrize("late_s", [0.03, 0.06, 0.09])
@pytest.mark.parametrize("db", [-6, -10])
def test_a_second_hit_beside_a_kick_is_named_in_its_bar(song, tmp_path, late_s, db):
    line = _read(song, _plant(song, (10, 21, 40), late_s, db), tmp_path)
    assert line.state == sheet.UNSURE and line.bars == (10, 21, 40) and "beside its own" in line.says


def test_a_softer_one_is_told_as_unsure(song, tmp_path):
    line = _read(song, _plant(song, (10, 21), 0.06, -14), tmp_path)
    assert line.state == sheet.UNSURE and line.bars == (10, 21)


def test_a_kick_laid_onto_the_songs_own_kick_is_named(song, tmp_path):
    line = _read(song, _plant(song, (9, 10), 0.008, 0), tmp_path, runs=[(0, 9)])
    assert line.state == sheet.UNSURE and line.bars == (9, 10) and "put onto the song's own hit" in line.says


def test_bars_that_only_lie_a_hair_beside_are_not_accused(song, tmp_path):
    """As on a real song: the same sound, as loud as in the recording, but its waves do not fit: nothing was added."""
    at = np.arange(len(song["file"])) / RATE
    late = 0.012 * np.sin(np.pi * np.clip((at - 12 * song["bar"]) / (8 * song["bar"]), 0, 1)) ** 2 - 0.012 * np.sin(np.pi * np.clip((at - 30 * song["bar"]) / (6 * song["bar"]), 0, 1)) ** 2
    file = np.stack([np.interp(at - late, at, song["file"][:, c]) for c in range(2)], axis=1).astype(np.float32)
    line = _read(song, file, tmp_path)
    assert "beside its own" not in line.says and "put onto" not in line.says


def test_a_soft_place_far_over_the_recording_is_named(song):
    """A real song: the low end 12 dB over the recording for 160 ms, where the recording has nearly none."""
    source = np.concatenate((song["mono"][:int(20 * song["bar"] * RATE)], np.zeros(int(0.5 * song["bar"] * RATE), np.float32), song["mono"][int(20.5 * song["bar"] * RATE):]))
    hum = 0.05 * np.sin(2 * np.pi * 60 * np.arange(len(source)) / RATE).astype(np.float32)
    source = source + 0.1 * hum
    file = source.copy()
    a = int(20.2 * song["bar"] * RATE)
    file[a:a + int(0.16 * RATE)] += hum[a:a + int(0.16 * RATE)]
    walk = tuple((k * song["bar"], k * song["bar"], song["bar"], 1.0) for k in range(8, 55))
    assert any(abs(h.file_s - a / RATE) < 0.05 and h.rise_db > 6 for h in residue.standing_out(file, source, walk, RATE, song["drums"])[0])


def test_weaker_and_missing_kicks_are_told(song, tmp_path):
    file = song["file"].copy()
    for bar, share in ((12, 0.35), (30, 1.0)):
        a = int((_near(song, bar) - 0.005) * RATE)
        ramp = np.clip(np.minimum(np.arange(int(0.2 * RATE)), np.arange(int(0.2 * RATE))[::-1]) / 100, 0, 1)[:, None]
        file[a:a + len(ramp)] -= share * song["beat"][a:a + len(ramp)] * ramp
    line = _read(song, file, tmp_path)
    assert line.state == sheet.UNSURE and "weaker" in line.says and 30 in line.bars


def test_the_borrowed_drums_of_a_laid_beat_beside_the_songs_own_kick_are_named(song, tmp_path):
    """As on a real song: a beat laid under bars 9 and 10, and its low attack a sixteenth after the song's kick."""
    file = _plant(song, (9, 10), 0.25 * 60 / 122, -4)
    line = _read(song, file, tmp_path, runs=[(0, 9)])
    assert line.state == sheet.UNSURE and line.bars == (9, 10) and "where the build laid a beat" in line.says and "beat 1.25 (" in line.says


def test_a_laid_beat_where_the_song_has_no_hit_is_what_it_is_for(song, tmp_path):
    line = _read(song, _plant(song, (9, 10), 0.5 * 60 / 122, -4), tmp_path, runs=[(0, 9)])
    assert line.state == sheet.OK and "as a laid beat does" in line.says
    assert _read(song, _plant(song, (30,), 0.5 * 60 / 122, -4), tmp_path, runs=[(0, 9)]).state == sheet.UNSURE            # nothing was laid in bar 30


def test_a_stretched_song_is_not_accused_and_says_how_little_can_be_seen(song):
    source = np.repeat(song["mono"][:, None], 2, axis=1)
    n = int(len(source) / 1.02)
    file = keyframe_stretch(source, [], RATE, n).mean(axis=1)
    walk = tuple((k * song["bar"] / 1.02, k * song["bar"], song["bar"], 1.0) for k in range(8, 55))
    hits, far = residue.standing_out(file, song["mono"], walk, RATE)
    assert hits == () and "no longer fit" in far
    quiet = file.copy()
    a = int(20.5 * song["bar"] / 1.02 * RATE)                                                      # a loud low hit where the recording has little
    piece = 1.5 * song["kick"].mean(axis=1)
    quiet[a + 4000:a + 4000 + len(piece)] += piece
    assert any(abs(h.file_s - a / RATE) < 0.3 for h in residue.risen(quiet, song["mono"], walk, RATE).hits)


# --------------------------------------------------------------------------- the low end, a sixteenth at a time: this decides
SIXTEENTH = 60 / 122 / 4
QUIET = 0.45 * 60 / 122                                                                    # from here to the next kick the made-up song has little low end


def _sixteenths(song, file, tmp_path, runs=((0, 9),)):
    grid = TempoGrid((Anchor(0, 0.0, 122.0 * FAST),))
    made = _mp3(0.8 * np.tanh(1.1 * file), tmp_path)
    found = plain.compare_song(made, song["mono"], song["drums"], grid=grid, from_bar=8, natives=[122.0], about_s=8 * song["bar"], placed=True)
    report = {"entry_bar": 8, "groove": {"beat_under": {"runs": [{"bars": list(r)} for r in runs]}}}
    return sheet._low_sixteenths(report, song["mono"], song["drums"], made, found.walk)


def _put(monkeypatch, *places, entry=8, runs=((0, 15),), plays=True):
    """What the sheet says of sixteenths read as ``(file bar, beat, sixteenth, file dB, song dB)``."""
    read = [residue.Sixteenth(b - 9, 4 * (q - 1) + p - 1, f, s) for b, q, p, f, s in places] + [residue.Sixteenth(30, 0, -1.0, -1.0)]
    monkeypatch.setattr(sheet.residue, "sixteenths", lambda *_, **__: read)
    monkeypatch.setattr(sheet, "_drums_play", lambda *_: dict.fromkeys(range(40), plays))
    return sheet._low_sixteenths({"entry_bar": entry, "groove": {"beat_under": {"runs": [{"bars": list(r)} for r in runs]}}}, None, None, None, ())


def test_the_same_sound_differs_by_less_than_half_a_decibel(song, tmp_path):
    line = _sixteenths(song, song["file"], tmp_path, runs=())
    assert line.state == sheet.OK and line.bars == ()


def test_the_doubled_places_of_three_real_songs_are_faults(monkeypatch):
    """Read by hand on 29 December 2026: a laid beat's soft low hits beside the song's own, and the song's own hits made weaker."""
    line = _put(monkeypatch, (10, 2, 2, -21, -31), (10, 2, 4, -20, -12), (11, 2, 2, -16, -33), (12, 1, 2, -18, -24), (12, 2, 2, -18, -31), (12, 2, 4, -17, -12), (12, 3, 2, -17, -23),
                (12, 3, 3, -12, -15), (13, 2, 2, -21, -29), (14, 2, 4, -18, -12))
    assert line.state == sheet.FAULT and line.bars == (10, 11, 12, 13, 14) and "bar 11 beat 2.2 +17 dB (-16, the song -33) laid" in line.says and "1 a little: bar 12 beat 3.3 +3 dB" in line.says
    line = _put(monkeypatch, (9, 2, 3, -8, -14), (9, 3, 1, -3, -1), (9, 3, 2, -7, -12))
    assert line.state == sheet.FAULT and line.bars == (9,) and "beat 2.3 +6" in line.says and "beat 3.2 +5" in line.says and "beat 3.1" not in line.says.split("Beat 2.3 is")[0]
    assert _put(monkeypatch, (9, 3, 1, -7, -11), (9, 3, 2, -13, -22), (9, 4, 1, -18, -13)).state == sheet.FAULT


def test_a_made_beat_with_its_own_kicks_where_the_song_has_none_is_no_fault(monkeypatch):
    """The laid kicks of an approved real song, each with its tail in the next sixteenth."""
    kicks = [(9, 3, 1, -3, -26), (9, 3, 2, -11, -36), (10, 3, 1, -3, -38), (10, 3, 2, -11, -31), (11, 3, 1, -3, -39), (11, 3, 2, -11, -33)]
    assert _put(monkeypatch, *kicks).state == sheet.OK
    line = _put(monkeypatch, *kicks, (10, 4, 4, -10, -13))
    assert line.state == sheet.UNSURE and line.bars == (10,)                                # 3 dB on a hit of the song: told, not accused
    assert _put(monkeypatch, *kicks, runs=()).state == sheet.FAULT                           # nobody laid a beat there


def test_where_the_song_has_no_drums_the_laid_beat_is_named_without_blame(monkeypatch):
    places = [(9, 3, 1, -7, -16), (10, 1, 1, -5, -12)]
    assert _put(monkeypatch, *places).state == sheet.FAULT
    line = _put(monkeypatch, *places, plays=False)
    assert line.state == sheet.OK and line.bars == () and "are our beat, by the rule" in line.says and "bar 9 beat 3.1 +9 dB" in line.says
    assert _put(monkeypatch, *places, plays=False, runs=()).state == sheet.FAULT            # nobody laid a beat there: the song itself was changed


def test_a_hit_the_file_has_lost_is_a_fault_and_a_place_silent_in_both_is_not_read(monkeypatch, song):
    assert _put(monkeypatch, (24, 2, 4, -40, -11), runs=()).state == sheet.FAULT             # the recording has it, 11 dB under a kick
    walk = tuple((k * song["bar"], k * song["bar"], song["bar"], 1.0) for k in range(8, 55))
    assert all(max(x.file_db, x.song_db) > -30 for x in residue.sixteenths(song["mono"], song["mono"], walk, RATE))


def test_the_songs_drums_play_by_their_low_strokes_and_not_by_their_level():
    t = np.arange(int(0.12 * RATE)) / RATE
    kick, drums = np.sin(2 * np.pi * 55 * t) * np.exp(-t / 0.04), 0.0005 * np.random.default_rng(1).standard_normal(RATE * 20)
    for bar in range(10):
        for beat in {0: (), 1: (), 6: (2,)}.get(bar, range(4)):                         # bar 7 has one kick, bars 1 and 2 only a loud shaker
            drums[int((bar * 2 + beat * 0.5) * RATE):][:len(kick)] += kick
    drums[:RATE * 4] += 0.2 * np.diff(np.random.default_rng(2).standard_normal(RATE * 4 + 1))
    walk = tuple((k * 2.0, k * 2.0, 2.0, 1.0) for k in range(10))
    assert [k for k, plays in sheet._drums_play(drums.astype(np.float32), walk).items() if not plays] == [0, 1]
    assert sheet._drums_play(None, walk) == {} and sheet._drums_play(np.zeros(RATE * 20, np.float32), walk) == {}


def test_a_soft_low_hit_of_a_laid_beat_is_read_from_the_sound(song, tmp_path):
    line = _sixteenths(song, _plant(song, (9, 10), QUIET, -8), tmp_path)
    assert line.state == sheet.FAULT and line.bars == (9, 10)
    assert _sixteenths(song, _plant(song, (9, 10), 2 * SIXTEENTH, 0), tmp_path).state == sheet.OK           # as strong as a kick, on the half beat: a beat of its own


def test_a_beat_is_laid_beside_its_own_sound_and_not_beside_the_louder_hit_after_it():
    """On two real songs the placement went by loudness and slid 20 to 25 ms toward the next kick: exact copies read 3 to 30 dB apart."""
    beat, n = 0.5, int(0.5 * RATE)
    t, rng = np.arange(int(0.12 * RATE)) / RATE, np.random.default_rng(4)
    kick = np.sin(2 * np.pi * 55 * t) * np.exp(-t / 0.04)
    x = 0.004 * rng.standard_normal(20 * 4 * n)
    for k in range(20 * 4):
        x[k * n:][:len(kick)] += (0.05 if k % 2 else 1.0) * kick                       # a soft beat right before every loud one
    walk = tuple((k * 4 * beat, k * 4 * beat, 4 * beat, 1.0) for k in range(1, 18))
    assert max(abs(r.over) for r in residue.sixteenths(x, x, walk, RATE)) < 0.1


def test_a_stroke_is_counted_with_the_bar_it_opens():
    from djai.lean.song_check import plain
    t, drums = np.arange(int(0.12 * RATE)) / RATE, np.zeros(RATE * 40, np.float32)
    for k in range(18):
        drums[int((k * 2.0 + (0.98 if k % 2 else 1.0)) * RATE):][:len(t)] += np.sin(2 * np.pi * 55 * t) * np.exp(-t / 0.04)       # some 20 ms early
    assert plain.strikes_in(drums, [(1.0 + 2 * k, 2.0 + 2 * k) for k in range(18)]) == dict.fromkeys(range(18), True)
    assert not any(plain.strikes_in(drums, [(2.0 + 2 * k, 3.0 + 2 * k) for k in range(17)]).values())
