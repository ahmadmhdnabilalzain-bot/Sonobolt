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
def test_a_second_hit_beside_a_kick_is_a_fault_in_its_bar(song, tmp_path, late_s, db):
    line = _read(song, _plant(song, (10, 21, 40), late_s, db), tmp_path)
    assert line.state == sheet.FAULT and line.bars == (10, 21, 40)


def test_a_softer_one_is_told_as_unsure(song, tmp_path):
    line = _read(song, _plant(song, (10, 21), 0.06, -14), tmp_path)
    assert line.state == sheet.UNSURE and line.bars == (10, 21)


def test_a_kick_laid_onto_the_songs_own_kick_is_a_fault(song, tmp_path):
    line = _read(song, _plant(song, (9, 10), 0.008, 0), tmp_path, runs=[(0, 9)])
    assert line.state == sheet.FAULT and line.bars == (9, 10) and "put onto the song's own hit" in line.says


def test_bars_that_only_lie_a_hair_beside_are_not_accused(song, tmp_path):
    """As on a real song: the same sound, as loud as in the recording, but its waves do not fit: nothing was added."""
    at = np.arange(len(song["file"])) / RATE
    late = 0.012 * np.sin(np.pi * np.clip((at - 12 * song["bar"]) / (8 * song["bar"]), 0, 1)) ** 2 - 0.012 * np.sin(np.pi * np.clip((at - 30 * song["bar"]) / (6 * song["bar"]), 0, 1)) ** 2
    file = np.stack([np.interp(at - late, at, song["file"][:, c]) for c in range(2)], axis=1).astype(np.float32)
    line = _read(song, file, tmp_path)
    assert line.state != sheet.FAULT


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


def test_the_borrowed_drums_of_a_laid_beat_beside_the_songs_own_kick_are_a_fault(song, tmp_path):
    """As on a real song: a beat laid under bars 9 and 10, and its low attack a sixteenth after the song's kick."""
    file = _plant(song, (9, 10), 0.25 * 60 / 122, -4)
    line = _read(song, file, tmp_path, runs=[(0, 9)])
    assert line.state == sheet.FAULT and line.bars == (9, 10) and "where the build laid a beat" in line.says and "beat 1.25 (" in line.says


def test_a_laid_beat_where_the_song_has_no_hit_is_what_it_is_for(song, tmp_path):
    line = _read(song, _plant(song, (9, 10), 0.5 * 60 / 122, -4), tmp_path, runs=[(0, 9)])
    assert line.state == sheet.OK and "as a laid beat does" in line.says
    assert _read(song, _plant(song, (30,), 0.5 * 60 / 122, -4), tmp_path, runs=[(0, 9)]).state == sheet.FAULT            # nothing was laid in bar 30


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
