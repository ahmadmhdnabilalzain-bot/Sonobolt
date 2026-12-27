"""Bar-line shifts that repetition confirms or refuses (``one_tempo.bar_edits``), on synthetic per-beat features."""

from __future__ import annotations

import numpy as np
import pytest

from djai.lean import one_tempo as ot

RATE = 8000


def material(seed, beats):
    """One passage: harmony and drum features that only repeat where the passage is used again."""
    rng = np.random.default_rng(seed)
    return rng.random((beats, 12)), rng.random((beats, 2))


def song(*passages):
    return tuple(np.concatenate([p[k] for p in passages]) for k in (0, 1))


def downs_with_shift(n, at, extra):
    """What a tracker hears: a bar every 4 beats, ``extra`` beats later from beat ``at``."""
    return np.concatenate((np.arange(0, at, 4), np.arange(at + extra, n, 4)))


def inserted(extra):
    """16 bars, ``extra`` beats that belong to nothing, then the same 16 bars again."""
    verse = material(1, 64)
    chroma, _ = song(verse, material(2, extra), verse)
    return chroma, flat_drums(len(chroma))


def flat_drums(n):
    """A four-on-the-floor kick: the drums cannot say where the bar is."""
    return np.tile([1.0, 0.2], (n, 1))


@pytest.mark.parametrize("extra", [1, 2, 3])
def test_repetition_confirms_extra_beats_the_drums_cannot_see(extra):
    chroma, feat = inserted(extra)
    downs = downs_with_shift(len(chroma), 64, extra)
    edits, shifts, phase, _ = ot.bar_edits(downs, feat, chroma)
    assert phase == 0 and shifts[0]["applied"] and shifts[0]["repetition"]["confirms"]
    assert edits[0][1] == (1 if extra == 3 else -extra)
    assert abs(edits[0][0] - (64 + extra)) <= 8
    assert not ot.bar_edits(downs, feat)[0]  # the drums alone leave it as played


@pytest.mark.parametrize("extra", [1, 2, 3])
def test_a_tracker_that_only_changes_its_mind_cuts_nothing(extra):
    verse = material(1, 64)
    chroma, _ = song(verse, verse)
    feat = flat_drums(len(chroma))
    edits, shifts, _, _ = ot.bar_edits(downs_with_shift(len(chroma), 64, extra), feat, chroma)
    assert not edits and shifts[0]["repetition"]["contradicts"]


def test_a_shift_into_music_unlike_anything_before_cuts_nothing():
    chroma, _ = song(material(1, 64), material(7, 66))
    edits, shifts, _, _ = ot.bar_edits(downs_with_shift(len(chroma), 64, 2), flat_drums(len(chroma)), chroma)
    said = shifts[0]["repetition"]
    assert not edits and not said["confirms"] and not said["contradicts"]


def test_drums_that_confirm_cut_where_they_always_did():
    bar = np.array([[1.0, 0.1], [0.1, 1.0], [0.6, 0.1], [0.1, 1.0]])
    feat = bar[np.concatenate((np.arange(66), np.arange(64))) % 4]
    downs = downs_with_shift(130, 64, 2)
    chroma, _ = song(material(1, 64), material(7, 66))  # repetition has no say
    assert ot.bar_edits(downs, feat, chroma)[0] == ot.bar_edits(downs, feat)[0] == [(66, -2)]


def test_the_joint_is_never_inside_a_word():
    beat = 0.5 * RATE
    mix = np.random.default_rng(0).standard_normal((int(40 * beat), 2)).astype(np.float32) * 0.1
    vocals = np.zeros_like(mix)
    vocals[int(10 * beat) : int(20.5 * beat)] = mix[int(10 * beat) : int(20.5 * beat)]
    cut = ot.quiet_joint(mix, vocals, RATE, 0.0, beat, (16, 26), -2, 0)
    assert cut is not None and cut - 2 > 20 and cut <= 26
    assert ot.quiet_joint(mix, mix.copy(), RATE, 0.0, beat, (16, 26), -2, 0) is None


def test_drums_that_clearly_name_another_lag_stop_a_repetition_cut(monkeypatch):
    bar = np.array([[1.0, 0.1], [0.1, 1.0], [0.6, 0.1], [0.1, 1.0]])
    chroma, _ = inserted(2)
    n = len(chroma)
    said = {"windows_by_lag": [0, 0, 8, 0], "confirms": True, "contradicts": False}
    monkeypatch.setattr(ot, "repeat_shift", lambda *a: said)
    feat = bar[np.concatenate((np.arange(66), np.arange(n - 66) - 1)) % 4]  # the drums say one beat, not two
    edits, shifts, _, _ = ot.bar_edits(downs_with_shift(n, 64, 2), feat, chroma)
    assert not edits and shifts[0]["note"].endswith("the drums contradict it: left as played")


def test_drums_that_hit_every_beat_alike_do_not_veto(monkeypatch):
    chroma, _ = inserted(2)
    n = len(chroma)
    feat = flat_drums(n) * (1 + 0.01 * np.random.default_rng(3).random((n, 2)))
    monkeypatch.setattr(ot, "repeat_shift", lambda *a: {"windows_by_lag": [0, 0, 8, 0], "confirms": True, "contradicts": False})
    monkeypatch.setattr(ot, "drum_shift", lambda *a: False)
    edits, shifts, _, _ = ot.bar_edits(downs_with_shift(n, 64, 2), feat, chroma)
    assert shifts[0]["applied"] and edits[0][1] == -2


def test_a_break_without_drums_does_not_veto(monkeypatch):
    bar = np.array([[1.0, 0.1], [0.1, 1.0], [0.6, 0.1], [0.1, 1.0]])
    chroma, _ = inserted(1)
    n = len(chroma)
    feat = bar[np.concatenate((np.arange(65), np.arange(n - 65))) % 4]  # one extra beat in the drums too
    feat[40:96] = np.random.default_rng(2).random((56, 2)) * 0.05  # nothing but bleed around the shift
    said = {"windows_by_lag": [0, 8, 0, 0], "confirms": True, "contradicts": False}
    monkeypatch.setattr(ot, "repeat_shift", lambda *a: said)
    monkeypatch.setattr(ot, "drum_shift", lambda *a: False)
    edits, shifts, _, _ = ot.bar_edits(downs_with_shift(n, 64, 1), feat, chroma)
    assert shifts[0]["applied"] and edits[0][1] == -1
