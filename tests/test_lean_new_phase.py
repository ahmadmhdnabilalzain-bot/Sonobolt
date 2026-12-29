"""The rest of a song laid again from a named bar (DJAI-538, 660), on plain arrays and a stand-in for the build."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import new_phase
from djai.lean.groove_types import Song
from djai.lean.song_check import dj, sheet

RATE, BPM, BARS = 8000, 120.0, 40
BEAT = 60 / BPM


def _recording(moved_beats: float, from_bar: int = 21) -> np.ndarray:
    """A click on every beat; from ``from_bar`` on everything comes ``moved_beats`` later than the count before it."""
    x = np.zeros((int((BARS + 1) * 4 * BEAT * RATE), 2), np.float32)
    for beat in range(4 * BARS):
        at = int((beat + (moved_beats if beat >= 4 * (from_bar - 1) else 0)) * BEAT * RATE)
        x[at:at + 80] = 1.0 if beat % 4 == 0 else 0.5
    return x


def _clock(first_s: float, bars: int, beat0_s: float = 0.0) -> list:
    return [[beat0_s + k * 4 * BEAT, first_s + k * 4 * BEAT] for k in range(bars)]


def _song(x: np.ndarray, **report) -> Song:
    return Song(x.copy(), {"drums": x.copy()}, BPM, 0, BARS, RATE, {"source_map": _clock(0.0, BARS), "reasons": [], **report})


def _build(bpm: float = BPM):
    """Finds the first full click of a piece, as a build with a right beat one would."""
    def build(mix, stems, beats, downs, rate, extra=None):
        first = int(np.flatnonzero(mix[:, 0] == 1.0)[0])
        bars = int((len(mix) - first) / rate / BEAT / 4)
        return Song(mix.copy(), {k: v.copy() for k, v in stems.items()}, bpm, first, bars, rate, {"source_map": _clock(first / rate, bars, first / rate), "reasons": ["odd"], "confidence": "ok"})
    return build


def _lay(x: np.ndarray, song: Song, bar: int, **more) -> new_phase.Phased:
    beats = np.arange(0, len(x) / RATE, BEAT)
    return new_phase.lay(song, bar, _build(**more), x, {"drums": x}, beats, beats[::4])


@pytest.mark.parametrize("moved", [0.3, -0.3])
def test_the_rest_comes_onto_our_bar_lines_and_nothing_before_it_changes(moved):
    x = _recording(moved)
    song = _song(x)
    done = _lay(x, song, 21)
    line = song.at(20)
    assert done.bar == 21 and len(done.before.mix) == len(done.after.mix)
    fade = int(new_phase.two_tempo.JOIN_S * RATE)
    assert np.array_equal(done.after.mix[:line - fade], song.mix[:line - fade]) and np.array_equal(done.before.mix[:len(song.mix)], song.mix)
    assert all(done.after.mix[song.at(k) + 5, 0] == 1.0 for k in range(20, 38))
    row = done.after.report["new_phases"][-1]
    assert row["done"] and row["moved_beats"] == pytest.approx(moved, abs=0.02)
    assert done.after.source_at(30 * 4 * BEAT) == pytest.approx((120 + moved) * BEAT, abs=0.002) and done.after.source_at(10 * 4 * BEAT) == pytest.approx(40 * BEAT, abs=0.002)
    assert "from bar 21: odd" in done.after.report["reasons"]


def test_what_is_no_new_phase_is_refused():
    x = _recording(0.3)
    song = _song(x)
    for done, why in ((_lay(x, song, 21, bpm=126.0), "a second tempo"), (_lay(x, song, 35), "from 2 to 33"), (_lay(x, _song(x, source_map=None), 21), "no clock"),
                      (_lay(_recording(0.0), _song(_recording(0.0)), 21), "lies where ours does")):
        assert done.bar is None and done.after.mix is done.before.mix and why in done.after.report["new_phases"][-1]["why"] and not done.after.report["new_phases"][-1]["done"]


def test_bars_laid_by_hand_stay_before_the_seam_and_go_after_it():
    x = _recording(0.3)
    song = _song(x, laid_bars=[{"bars": (3, 4), "done": True}, {"bars": (30, 31), "done": True}])
    done = _lay(x, song, 21)
    by_hand = _song(x)
    by_hand.mix[song.at(2):song.at(4)] = 0.25
    by_hand.mix[song.at(29):song.at(31)] = 0.25
    both = new_phase.with_rest(by_hand, done)
    assert (both["mix"][song.at(2):song.at(4)] == 0.25).all() and np.array_equal(both["mix"][song.at(29):song.at(31)], done.after.mix[song.at(29):song.at(31)])
    assert len(both["mix"]) == len(done.after.mix) and [r["bars"] for r in done.after.report["laid_bars"]] == [(3, 4)]


def test_the_order_has_a_bar_in_its_name():
    assert new_phase.bar_of(new_phase.name(41)) == 41 and new_phase.bar_of("lay_bars_4-5") is None and new_phase.bar_of("new_phase") is None


def test_the_dj_names_one_bar():
    paper = sheet.Sheet("1", "", BPM, 60, ())
    assert dj._bars([[41, 41]], paper, new_phase.ORDER) == ((41, 41),)
    for told in ([[41, 44]], [[41, 41], [50, 50]], [[3, 3]], None):
        with pytest.raises(ValueError):
            dj._bars(told, paper, new_phase.ORDER)


def _verdicts(*runs) -> list[dict]:
    rows = [(state, off) for state, off, n in runs for _ in range(n)]
    return [{"bar": k + 1, "state": state, "off_ms": off} for k, (state, off) in enumerate(rows)]


def test_a_new_phase_is_suspected_only_when_the_rest_lies_beside_the_beat_by_the_same():
    line, = sheet._beside_from(_verdicts(("ok", 0, 30), ("off", 150, 6), ("not judged", 0, 3), ("off", 145, 9)), "")
    assert line.state == sheet.UNSURE and line.bars == (31,) and "+145 ms" in line.says
    for runs in ((("ok", 0, 30), ("off", 150, 5)), (("ok", 0, 30), ("off", 150, 12), ("ok", 0, 1)), (("ok", 0, 30), ("off", 150, 5), ("off", -90, 5)), (("ok", 0, 40),)):
        assert sheet._beside_from(_verdicts(*runs), "") == []


def test_the_comparison_goes_on_at_the_seams_place_in_the_recording():
    from djai.lean import tempo_grid
    from djai.lean.song_check import plain
    rate, rng, beat = plain.RATE, np.random.default_rng(3), 0.5
    t = np.arange(int(0.2 * rate)) / rate
    kick = np.sin(2 * np.pi * 55 * t) * np.exp(-t / 0.05)
    source = 0.02 * rng.standard_normal(int(33 * 4 * beat * rate)).astype(np.float32)
    for k in range(4 * 32):
        at = int((k * beat + (0.15 if k >= 64 else 0.0)) * rate)                  # from bar 17 on everything comes 0.15 s later
        source[at:at + len(t)] += (1.0 if k % 4 == 0 else 0.6) * kick.astype(np.float32)
    cut, late = int(64 * beat * rate), int(0.15 * rate)
    file = np.concatenate((source[:cut], source[cut + late:]))
    grid = tempo_grid.TempoGrid((tempo_grid.Anchor(0, 0.0, 120.0),))
    found = plain.compare_song(file, source, None, grid=grid, from_bar=0, natives=[120.0], about_s=0.0, placed=True, seams={16: 64 * beat + 0.15})
    assert len(found.walk) >= 32 and found.walk[16][1] == pytest.approx(64 * beat + 0.15, abs=0.02) and found.walk[15][1] == pytest.approx(60 * beat, abs=0.02)
    assert not (found.gone or found.weak or found.extra or found.odd)
