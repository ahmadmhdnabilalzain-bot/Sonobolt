"""What of the song's old drums is left in a take, and where a clean repeat of it stands. Made audio only."""
from types import SimpleNamespace

import numpy as np

from djai.lean.producer import take_clean

RATE, BPM = 44100, 120                      # a bar is 2 s
BAR = 2 * RATE


def drums(bars: int) -> np.ndarray:
    """A noise hit on every beat."""
    out = np.zeros(bars * BAR, np.float32)
    rng = np.random.default_rng(1)
    for k in range(bars * 4):
        at = k * BAR // 4 + 700
        out[at:at + 900] += (rng.standard_normal(900) * np.exp(-np.arange(900) / 150) * 0.4).astype(np.float32)
    return out


def tone(bars: int) -> np.ndarray:
    t = np.arange(bars * BAR) / RATE
    return (0.2 * np.sin(2 * np.pi * 330 * t + 3 * np.sin(2 * np.pi * 5 * t))).astype(np.float32)


def test_a_take_that_holds_the_drums_is_refused_and_one_that_does_not_is_not():
    dirty = take_clean.measure(tone(4) + 0.5 * drums(4), drums(4), RATE, BPM)
    assert dirty["state"] == "fault" and dirty["share"] > 0.02 and 3 <= dirty["hits_per_bar"] <= 4
    clean = take_clean.measure(tone(4), drums(4), RATE, BPM)
    assert clean["state"] == "ok" and clean["hits_per_bar"] == 0


def test_the_drums_left_where_the_take_is_silent_are_found():
    gaps = tone(4)
    gaps[BAR:3 * BAR] = 0.0
    got = take_clean.measure(gaps + 0.15 * drums(4), drums(4), RATE, BPM)
    assert got["quiet_share"] > 0.35 and got["state"] == "fault"


def test_the_limits_are_the_checks_own(monkeypatch):
    from djai.lean.producer import checks

    seen = []
    monkeypatch.setattr(checks, "_old_drums_line", lambda r, name, quiet, fault, unsure: seen.append(name) or checks.Line(name, "ok", None, ""))
    gaps = tone(4)                                          # a take with quiet places, so both rows have something to read
    gaps[BAR:3 * BAR] = 0.0
    take_clean.measure(gaps + 0.5 * drums(4), drums(4), RATE, BPM)
    assert sorted(seen) == ["old_drums", "old_drums_quiet"]


def song(dirty_bars: set[int], bars: int = 16, **seen):
    """A made material: the voice part holds the drums in ``dirty_bars`` (from 1)."""
    voice = tone(bars)
    hit = drums(bars)
    for k in dirty_bars:
        voice[(k - 1) * BAR:k * BAR] += 0.5 * hit[(k - 1) * BAR:k * BAR]
    parts = {"voice": voice, "drums": hit}

    def take(part, a, b, bpm, stretch=1, pitch=0):
        x = parts[part][int((a - 1) * BAR):int((b - 1) * BAR)]
        return np.stack([x, x], 1)

    said = {"lyrics": {"lines": []}, "bar_groups": [], "figure": None, **seen}
    return SimpleNamespace(parts=["voice", "drums"], bars=bars, bpm=BPM, rate=RATE, take=take, **said)


def test_a_dirty_take_is_swapped_for_a_clean_repeat_of_the_same_line():
    lines = {"lines": [{"places": [[1, 3], [5, 7], [9, 11]]}]}
    material = song({1, 2, 3, 4}, lyrics=lines)
    assert take_clean.take_drums(material, "voice", 1, 3)["state"] == "fault"        # 2 bars: read with what is around them
    assert take_clean.clean_take(material, "voice", 1, 3) in {(5, 7), (9, 11)}
    assert take_clean.clean_take(material, "voice", 9.5, 10.5) == (9.5, 10.5)        # a clean take stays where it is


def test_a_dirty_take_with_no_clean_repeat_is_not_offered():
    material = song(set(range(1, 17)), lyrics={"lines": [{"places": [[1, 3], [5, 7]]}]})
    assert take_clean.clean_take(material, "voice", 1, 3) is None
    assert take_clean.clean_take(song({1, 2, 3, 4}), "voice", 1, 3) is None          # nothing known to repeat it
