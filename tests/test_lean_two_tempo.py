"""A song that jumps to a second tempo is built as two straight grids (DJAI-538, 662)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pytest

from djai.lean import two_tempo

RATE = 1000


def beats_at(*parts):
    """``(beats, downbeats)`` of parts given as ``(how many, bpm)``."""
    spans = np.concatenate([np.full(n, 60.0 / bpm) for n, bpm in parts])
    beats = np.concatenate([[0.0], np.cumsum(spans)])
    return beats, beats[::4]


def test_a_jump_that_stays_is_found_on_its_downbeat():
    found = two_tempo.find(*beats_at((256, 110.0), (64, 127.0)))
    assert abs(found.at_s - 256 * 60 / 110) < 1e-6 and round(found.bpm) == 110 and round(found.then_bpm) == 127


def test_beats_read_on_a_trackers_frames_still_show_the_jump():
    beats, _ = beats_at((400, 110.0), (64, 127.0))
    framed = np.round(beats * 50) / 50                    # a 20 ms frame: single beats read 0.54 or 0.56 s
    found = two_tempo.find(framed, framed[::4])
    assert found is not None and abs(found.bpm - 110) < 0.5 and abs(found.then_bpm - 127) < 1.0


def test_a_few_missed_beats_in_a_short_second_part_do_not_hide_the_jump():
    beats, _ = beats_at((160, 110.0), (192, 127.0))
    thinned = np.delete(beats, [200, 260])                # the tracker missed two
    found = two_tempo.find(thinned, beats[::4])
    assert found is not None and abs(found.at_s - 160 * 60 / 110) < 0.01 and abs(found.then_bpm - 127) < 0.5


def test_a_slide_a_steady_song_and_a_short_ending_are_not_jumps():
    assert two_tempo.find(*beats_at((320, 110.0))) is None
    assert two_tempo.find(*beats_at(*[(8, bpm) for bpm in np.linspace(148, 138, 40)])) is None
    assert two_tempo.find(*beats_at((256, 110.0), (12, 127.0))) is None


@dataclass
class Built:
    mix: np.ndarray
    stems: dict
    bpm: float
    beat0: int
    bars: int
    rate: int
    report: dict


def test_the_parts_are_joined_on_the_bar_line_and_named():
    beats, downs = beats_at((64, 120.0), (40, 150.0))

    def build(mix, stems, beats_s, downs_s, rate, **kwargs):
        bpm = round(60.0 / float(np.median(np.diff(beats_s))), 1)
        first = float(downs_s[0])
        return Built(mix.copy(), {k: v.copy() for k, v in stems.items()}, bpm, int(round(first * rate)), int((len(mix) / rate - first) * bpm / 240),
                     rate, {"source_s": list(beats_s), "reasons": [], "confidence": "high"})

    mix = np.arange(int(beats[-1] * RATE), dtype=np.float32)
    change = two_tempo.find(beats, downs)
    song = two_tempo.make(build, mix, {"drums": mix}, beats, downs, RATE, change)
    assert song.bpm == 120.0 and song.report["tempo_after"] == {"bar": 17, "bpm": 150.0, "at_s": 32.0}
    assert song.bars == 16 + 10 or song.bars == 16 + 9
    np.testing.assert_allclose(song.mix[:31000], mix[:31000])
    np.testing.assert_allclose(song.mix[32000:], mix[32000:])                    # nothing stretched or moved across it
    assert "120 BPM until bar 17, then 150: leave before it" in song.report["reasons"]


def test_two_grids_are_built_only_with_the_switch_on(monkeypatch):
    from djai.lean import bar_mend
    beats, downs = beats_at((64, 120.0), (40, 150.0))
    asked = []
    monkeypatch.setattr(two_tempo, "make", lambda *a, **k: asked.append(1) or "two")
    monkeypatch.setattr(bar_mend, "steadied", lambda *a: (_ for _ in ()).throw(RuntimeError("one tempo, as before")))
    monkeypatch.delenv(two_tempo.SWITCH, raising=False)
    with pytest.raises(RuntimeError, match="as before"):
        bar_mend.remake_mended(np.zeros(9), {}, beats, downs, RATE)
    monkeypatch.setenv(two_tempo.SWITCH, "1")
    assert bar_mend.remake_mended(np.zeros(9), {}, beats, downs, RATE) == "two" and asked == [1]
