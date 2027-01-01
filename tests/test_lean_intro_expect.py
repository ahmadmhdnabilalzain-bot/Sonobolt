"""The finished file against what it was made from (DJAI-657). Synthetic songs, through the publishing limiter and MP3."""
from __future__ import annotations

import subprocess

import numpy as np
import pytest

pytest.importorskip("librosa")
sf = pytest.importorskip("soundfile")

import intro_songs  # noqa: E402

from djai.lean import audio_io, intro_expect, intro_trap, standard_level  # noqa: E402
from djai.lean.groove_types import Edit  # noqa: E402

RATE = intro_songs.RATE
EXPECT = {"clean": (), "cut": ("beat_count",), "late60": ("source_hit",), "jump6": ("source_level",),
          "jump3": ("source_level",), "melody3": ("foreign_sound",), "melody9": ("foreign_sound",),
          "voice": ("foreign_sound",)}


def _published(audio: np.ndarray, tmp) -> np.ndarray:
    """As a build delivers it: the standard loudness and limiter, then MP3 and back."""
    stereo, _ = standard_level.to_standard(np.repeat(audio[:, None], 2, axis=1).astype(np.float32), RATE)
    wav, mp3 = tmp / "a.wav", tmp / "a.mp3"
    audio_io.save_wav(wav, stereo, RATE)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-b:a", "320k", str(mp3)], check=True)
    return audio_io.load(mp3, RATE).mean(axis=1)


def _case(style, other, name: str, planned_db: float = 0.0):
    """``(the faulted file before publishing, expected)``; the fault is made after the plan."""
    audio, beat0, entry = intro_songs.finished(style)
    bar = 4 * int(round(60 * RATE / style.bpm))
    want = intro_expect.expected(audio[beat0:entry], audio[entry:entry + 4 * bar])
    audio = audio.copy()
    audio[:entry] *= 10 ** (planned_db / 20)                     # a level the plan chose is not a fault
    edit = Edit(audio[:, None], style.bpm, beat0, entry, 8, RATE, {})
    theirs = intro_songs.parts(other)
    other_bar = 4 * int(round(60 * RATE / other.bpm))
    if name.startswith("melody"):
        edit = intro_trap.second_melody(edit, style.key, theirs["music"][:4 * other_bar].astype(np.float32), other.bpm,
                                        other.key, float(name[6:]))
    elif name == "voice":
        voice = intro_songs.parts(style)["voice"][2 * bar:4 * bar].astype(np.float32)
        edit = intro_trap.voice_left_in(edit, voice)
    elif name != "clean":
        edit = {"cut": intro_trap.beat_cut, "late60": lambda e: intro_trap.late_beat(e, 0.060),
                "jump6": lambda e: intro_trap.level_jump(e, 6.0), "jump3": lambda e: intro_trap.level_jump(e, 3.0)}[name](edit)
    return edit.audio[:, 0], want


def _found(style, other, name, tmp, planned_db=0.0):
    audio, want = _case(style, other, name, planned_db)
    got = _published(audio, tmp)[441:]
    return intro_expect.findings(got, want, RATE, style.bpm, 8, planned_db), got, want


@pytest.mark.parametrize("name", list(EXPECT))
@pytest.mark.parametrize("number", range(len(intro_songs.JUDGING)))
def test_a_made_fault_is_named_and_a_clean_published_file_is_silent(number, name, tmp_path):
    songs = intro_songs.JUDGING
    (found, unexplained), got, want = _found(songs[number], songs[(number + 1) % len(songs)], name, tmp_path)
    checks = [f["check"] for f in found]
    assert set(EXPECT[name]) <= set(checks), (found, unexplained)
    if name == "clean":
        assert not found and not intro_expect.lost(got, want, RATE, songs[number].bpm, 8), found


@pytest.mark.parametrize("bars, named", [(4, True), (3, True), (2, False), (1, False)])
def test_a_deep_line_is_named_when_it_goes_on_and_a_moment_of_it_is_not(bars, named, tmp_path):
    """A tune too deep or too soft to reach the share of one bar: three bars of it in a row are a line."""
    style = intro_songs.JUDGING[0]
    audio, want = _case(style, intro_songs.JUDGING[1], "clean")
    bar = 4 * int(round(60 * RATE / style.bpm))
    t = np.arange(bars * bar) / RATE
    freq = 261.63 * 2 ** ((style.key + 6) / 12)
    shares = []
    for loud in (0.012, 0.014, 0.016, 0.018, 0.02):
        made = audio.copy()
        made[441 + 2 * bar:441 + (2 + bars) * bar] += loud * np.sin(2 * np.pi * freq * t).astype(np.float32)
        got = _published(made, tmp_path)[441:]
        read = [intro_expect._foreign(got[k * bar:(k + 1) * bar], want[k * bar:(k + 1) * bar], RATE)[0] for k in range(7)]
        shares = sorted(read[2:2 + bars])
        if shares[0] > intro_expect.CLEAN_SHARE:
            break
    assert intro_expect.CLEAN_SHARE < shares[0] and shares[-1] < intro_expect.FOREIGN_SHARE, shares
    found, _ = intro_expect.findings(got, want, RATE, style.bpm, 8, 0.0)
    assert ([f["bar"] for f in found if f["check"] == "foreign_sound"] == [3]) is named


@pytest.mark.parametrize("planned", [-2.5, 2.0])
def test_a_level_the_plan_chose_is_not_a_fault(planned, tmp_path):
    songs = intro_songs.JUDGING
    (found, _), _, _ = _found(songs[0], songs[1], "clean", tmp_path, planned)
    assert not found, found


def test_a_dull_source_is_not_muffled_and_an_edit_that_dulls_it_is():
    from scipy.signal import butter, sosfiltfilt

    style = intro_songs.JUDGING[0]
    audio, beat0, entry = intro_songs.finished(style)
    low = butter(6, 3000, "lowpass", fs=RATE, output="sos")
    dull = audio.copy()
    dull[:entry] = sosfiltfilt(low, audio[:entry])                  # the song's own opening is dull
    want = intro_expect.expected(dull[beat0:entry], dull[entry:entry + 4 * 4 * RATE * 60 // int(style.bpm)])
    assert not intro_expect.lost(dull[beat0:], want, RATE, style.bpm, 8)
    bright = intro_expect.expected(audio[beat0:entry], want[entry - beat0:])
    assert [f["check"] for f in intro_expect.lost(dull[beat0:], bright, RATE, style.bpm, 8)] == ["muffled"]


def test_another_songs_plan_is_said_not_to_match_and_claims_nothing():
    a, b = intro_songs.JUDGING[0], intro_songs.JUDGING[1]
    audio, beat0, entry = intro_songs.finished(a)
    other, start, end = intro_songs.finished(b)
    want = intro_expect.expected(other[start:end], other[end:end + 300000])
    found, unexplained = intro_expect.findings(audio[beat0:], want, RATE, a.bpm, 8, 0.0)
    assert found == [] and unexplained > intro_expect.MISMATCH
