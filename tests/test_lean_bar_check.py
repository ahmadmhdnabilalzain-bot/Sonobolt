"""``lean/bar_check.py`` and ``lean/bar_mend.py`` on made-up drums: bars moved on purpose are found, named and put back."""

from __future__ import annotations

import shutil
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

from djai.lean import bar_check, bar_mend
from djai.lean import one_tempo as ot
from test_lean_one_tempo import RATE, song, tracked

BEAT = 0.5
MOVED = range(9, 13)


def made(late_s=0.0, bars=32, **kw):
    """Drums at 120 BPM with bar 1 at 1 s; bars in ``MOVED`` played ``late_s`` late."""
    beats = 1.0 + np.arange(4 * bars) * BEAT
    for bar in MOVED:
        beats[4 * (bar - 1) : 4 * bar] += late_s
    mix, stems = song(beats, **kw)
    return beats, mix, stems


def heard_beats(path):
    """A stand-in for the tracker: where each loud hit of the finished file starts (kick and snare, not the hat)."""
    x, rate = sf.read(path)
    low = sosfiltfilt(butter(4, 800, "low", fs=rate, output="sos"), x[:, 0])
    loud = np.flatnonzero(np.abs(low) > 0.1)
    starts = loud[np.diff(loud, prepend=-rate) > 0.15 * rate]
    return starts / rate, np.zeros(0)


def checked(built):
    return bar_mend.checked(built, heard_beats)


def check(stems, bars=32, **kw):
    return bar_check.check_bars(stems, RATE, 120.0, 1.0, bars, **kw)


def off(verdicts):
    return {v["bar"]: v["off_ms"] for v in verdicts if v["state"] == "off"}


@pytest.mark.parametrize("swing", [0.0, 0.08])
def test_a_song_on_its_grid_has_no_bar_off(swing):
    beats, _, stems = made(swing=swing)
    assert off(check(stems, tracked=beats)) == {}


@pytest.mark.parametrize("late_ms", [60, -90])
def test_moved_bars_are_named_with_their_distance(late_ms):
    beats, _, stems = made(late_ms / 1000)
    found = off(check(stems, tracked=beats))
    assert set(found) == set(MOVED)
    assert all(abs(v - late_ms) < 12 for v in found.values())


def test_one_witness_alone_neither_marks_a_bar_off_nor_passes_it():
    _, _, stems = made(0.06)
    states = {v["bar"]: v["state"] for v in check(stems)}
    assert {states[b] for b in MOVED} == {"disputed"} and states[8] == "ok"


def test_silence_is_not_judged_rather_than_passed():
    zero = np.zeros((40 * RATE, 2), np.float32)
    states = {v["state"] for v in check({"drums": zero, "bass": zero, "other": zero}, bars=16)}
    assert states == {"not judged"}


def verdict(bar, off_ms=None, state=None, tracker=True):
    return {"bar": bar, "state": state or ("off" if off_ms is not None else "ok"), "off_ms": off_ms or 0.0,
            "lags_ms": {"tracker": off_ms} if tracker and off_ms is not None else {}}


def test_a_drift_past_half_a_beat_is_followed_from_the_right_side():
    lags = [-200.0, -240.0, 200.0, 100.0, 40.0]      # an intro, read from the right bar 6 leftwards
    late = bar_mend.bar_shifts([verdict(i + 1, v) for i, v in enumerate(lags)] + [verdict(6)], 0.69)
    assert np.allclose(late[:5] * 690, [490, 450, 200, 100, 40], atol=1)
    assert late[5] == 0


def test_unjudged_bars_between_two_equal_shifts_move_with_them():
    seen = [verdict(1), verdict(2, 50.0), verdict(3, state="not judged"), verdict(4, 50.0), verdict(5)]
    assert np.allclose(bar_mend.bar_shifts(seen, 0.5) * 500, [0, 50, 50, 50, 0])


def test_a_far_jump_the_tracker_reads_in_place_is_disputed_not_off():
    syncopated = {"high": 0.204, "notes": 0.204, "tracker": 0.002}
    assert bar_check.verdict(syncopated)["state"] == "disputed"
    assert bar_check.verdict({**syncopated, "tracker": 0.19})["state"] == "off"
    assert bar_check.verdict({"high": 0.04, "notes": 0.04, "tracker": 0.002})["state"] == "off"  # small: tracker may miss it


def test_a_far_jump_only_the_patterns_see_is_named_but_not_moved():
    seen = [verdict(1), verdict(2, 200.0, tracker=False), verdict(3), verdict(4, 40.0, tracker=False)]
    assert np.allclose(bar_mend.bar_shifts(seen, 0.5) * 500, [0, 0, 0, 40])


def test_a_remake_with_fewer_bars_off_but_further_off_is_refused():
    before = [verdict(1, -50.0), verdict(2, 100.0), verdict(3)]
    further = [verdict(1), verdict(2, 220.0), verdict(3)]
    assert not bar_mend._better(further, before)
    assert bar_mend._better([verdict(1), verdict(2, 40.0), verdict(3)], before)


@pytest.mark.parametrize("states, word", [
    (["ok"] * 20, "steady, beat one not proven"),
    (["ok"] * 19 + ["not judged"], "steady, beat one not proven"),
    (["ok"] * 18 + ["not judged"] * 2, "not proven"),
    (["ok"] * 39 + ["disputed"], "not proven"),
    (["ok"] * 39 + ["off"], "off"),
    (["not judged"] * 8, "not proven"),
])
def test_a_song_is_called_steady_only_with_nearly_every_bar_confirmed_and_never_proven(states, word):
    seen = [{"bar": i + 1, "state": state, "off_ms": 0.0} for i, state in enumerate(states)]
    assert bar_mend.summary(seen, 0)["verdict"] == word


def test_bar_names_join_neighbours():
    assert bar_mend.bar_names([9, 3, 4, 5]) == "bars 3-5, 9"


@pytest.mark.skipif(shutil.which("rubberband") is None, reason="needs rubberband")
def test_a_build_that_leaves_the_drums_is_put_back_and_one_that_cannot_be_is_said():
    beats, mix, stems = made(bars=40)

    def build(nudges):      # a step after the time map that plays bars 9-12 60 ms late, whatever the map
        built = ot.remake(mix, stems, tracked(beats), tracked(beats)[::4], RATE, nudges=nudges, clock=True)
        now = np.arange(len(built.mix)) / RATE
        first = built.beat0 / RATE + 32 * BEAT
        late = np.interp(now, (first - 0.06, first, first + 16 * BEAT - 0.06, first + 16 * BEAT), (0, 0.06, 0.06, 0))
        for name, x in built.stems.items():
            built.stems[name] = ot.read_at(x, (now - late) * RATE, RATE)
        built.mix = ot.read_at(built.mix, (now - late) * RATE, RATE)
        return built

    assert set(off(checked(build(())))) == set(MOVED)
    fixed = bar_mend.mend(build, checked)
    assert fixed.report["bar_check"]["off"] == [] and fixed.report["bar_check"]["mended_rounds"] >= 1
    assert "source_s" not in fixed.report

    kept = bar_mend.mend(build, checked, rounds=0)
    assert kept.report["confidence"] == "low"
    assert any(r.startswith("per-bar check: off the grid in bars 9-12") for r in kept.report["reasons"])


def test_a_song_is_remade_a_bounded_number_of_times(monkeypatch):
    from types import SimpleNamespace
    made = []

    def remake(*args, **kwargs):
        made.append(1)
        return SimpleNamespace(bpm=120.0, rate=100, beat0=0, bars=1, stems={"drums": np.zeros((100, 2))},
                               report={"source_s": [0.0, 0.5], "reasons": [], "confidence": "high"})

    bad = [{"bar": 1, "state": "off", "off_ms": 50.0}]
    monkeypatch.setattr(bar_mend, "remake", remake)
    monkeypatch.setattr(bar_mend, "MAX_BUILDS", 2)
    monkeypatch.setattr(bar_mend, "checked", lambda song, track=None: bad)
    monkeypatch.setattr(bar_mend, "nudge", lambda *a: None)
    monkeypatch.setattr(bar_mend, "_better", lambda new, old: True)      # every round would be kept: only the bound ends it
    monkeypatch.setattr(bar_mend, "summary", lambda v, n: {"off": [], "disputed": [], "not_judged": [], "verdict": "off"})
    monkeypatch.setattr(bar_mend, "steadied", lambda *a: (np.zeros(2), np.zeros(1),
                        {"used": False, "steady": False, "score": 0.0, "bpm": 120.0, "tracked_bpm": 120.0}))
    monkeypatch.setattr(bar_mend, "_drift", lambda song: 0.0)
    monkeypatch.setattr(bar_mend.quantise, "read", lambda *a: SimpleNamespace(p95_ms=0.0, missed_bars=()))
    monkeypatch.setattr(bar_mend.pulse, "score_at", lambda *a: 2.0)
    monkeypatch.setattr(bar_mend.half_beat, "read", lambda *a: SimpleNamespace(verdict="on", leans={}))
    monkeypatch.setattr(bar_mend.beat_one, "read", lambda *a: SimpleNamespace(shift=0, margin=0.3, known=True,
                                                                              first_choices={}))
    monkeypatch.setattr(bar_mend, "damage", lambda *a: (0, 0))
    song = bar_mend.remake_mended(None, {"drums": None}, [], [], 100)
    assert len(made) == 2 and song.report["builds"] == {"made": 2, "bound_hit": True}
    monkeypatch.setattr(bar_mend.half_beat, "read", lambda *a: SimpleNamespace(verdict="off", leans={}))
    monkeypatch.setattr(bar_mend, "summary", lambda v, n: {"off": [], "disputed": [], "not_judged": [], "verdict": "not proven"})
    failed = bar_mend.remake_mended(None, {"drums": None}, [], [], 100).report
    assert failed["bar_check"]["verdict"] == "off" and "the followed map sits between the beats, half a beat off" in failed["reasons"]


def test_a_drift_of_the_patterns_is_read_over_stretches_of_bars():
    bars = [{"lags_ms": {"high": -10.0 if i < 32 else 8.0, "notes": 1.0, "tracker": 90.0}} for i in range(64)]
    assert bar_check.pattern_drift(bars) == 18.0
    assert bar_check.pattern_drift([{"lags_ms": {"high": 0.0}}] * 8) is None
    one = [{"lags_ms": {"high": 0.0} if i % 16 else {}} for i in range(64)]
    one[3] = {"lags_ms": {"high": 300.0}}                                # one odd bar is not a drift
    assert bar_check.pattern_drift(one) == 0.0


def test_drum_strokes_beside_a_beat_that_is_on_the_grid_are_said_in_words(monkeypatch):
    from types import SimpleNamespace
    said = "the drums are off the grid in bars 1-16 (worst 19.8 ms)"
    for worst, words in ((0.0, "in bars 1-16 the drum strokes lie 19.8 ms beside the bass; the beat with bass is within 0 ms, "
                               "and the grid follows it"), (22.0, said)):
        monkeypatch.setattr(bar_mend, "measure_grid", lambda *a, worst=worst: {"measured": 1, "lost": 0, "worst_ms": worst})
        song = SimpleNamespace(report={"reasons": [said]}, stems={"beat_bass": None}, rate=1, bpm=92.0, beat0=0, bars=16)
        bar_mend.say_where_drums_lie(song)
        assert song.report["reasons"] == [words]


def test_the_last_ring_of_a_song_is_its_ending_not_a_bar():
    rate, bar_s = 1000, 2.0
    x = np.zeros(10 * rate, np.float32)
    x[: 8 * rate] = np.sin(np.arange(8 * rate) * 0.3)
    x[8 * rate :] = 0.001 * np.sin(np.arange(2 * rate) * 0.3)                        # -60 dB: a ring
    assert bar_check.ending({"drums": x}, rate, 0.0, bar_s, 5) == [4]
    x[8 * rate :] *= 100                                                              # -20 dB: played
    assert bar_check.ending({"drums": x}, rate, 0.0, bar_s, 5) == []
    assert bar_check.ending({"drums": np.zeros(10 * rate)}, rate, 0.0, bar_s, 5) == []


def test_a_song_half_way_between_two_whole_tempos_is_built_at_both(monkeypatch):
    from types import SimpleNamespace
    asked = []

    def remake(*args, **kwargs):
        asked.append(kwargs.get("bpm"))
        return SimpleNamespace(bpm=kwargs.get("bpm") or 104.0, rate=100, beat0=0, bars=1, stems={"drums": np.zeros((100, 2))},
                               report={"source_s": [0.0, 0.5], "reasons": [], "confidence": "high", "native_bpm": 104.5})

    monkeypatch.setattr(bar_mend, "remake", remake)
    monkeypatch.setattr(bar_mend, "lined", lambda *a: (np.zeros(2), np.zeros(1)))
    monkeypatch.setattr(bar_mend, "checked", lambda song, track=None: [])
    monkeypatch.setattr(bar_mend, "summary", lambda v, n: {"off": [], "disputed": [], "not_judged": [], "verdict": "ok"})
    monkeypatch.setattr(bar_mend, "steadied", lambda *a: (np.zeros(2), np.zeros(1),
                        {"used": True, "steady": True, "score": 2.0, "bpm": 104.5, "tracked_bpm": 104.5}))
    monkeypatch.setattr(bar_mend, "_drift", lambda song: 0.0)
    monkeypatch.setattr(bar_mend, "damage", lambda song, mix, drums: (0, 0 if song.bpm == 105.0 else 3))   # the other is cleaner
    monkeypatch.setattr(bar_mend, "eased_start", lambda *a: None)
    monkeypatch.setattr(bar_mend.quantise, "read", lambda *a: SimpleNamespace(p95_ms=0.0, missed_bars=()))
    monkeypatch.setattr(bar_mend.pulse, "score_at", lambda *a: 2.0)
    monkeypatch.setattr(bar_mend.pulse, "same_tempo", lambda *a: True)
    monkeypatch.setattr(bar_mend.half_beat, "read", lambda *a: SimpleNamespace(verdict="on", leans={}))
    monkeypatch.setattr(bar_mend.beat_one, "read", lambda *a: SimpleNamespace(shift=0, margin=0.3, known=True, first_choices={}))
    song = bar_mend.remake_mended(None, {"drums": None}, [], [], 100)
    assert asked == [None, 105.0] and song.bpm == 105.0 and song.report["pulse"]["map"] == "line_other"


def _with_intro(mono, kind, level=1.0):
    """Eight bars of ``kind`` (seconds of hits within a beat, their strength) in front of 32 bars of song that start on a bar line."""
    n, rng = int(8 * 4 * BEAT * RATE), np.random.default_rng(7)
    out, hit = np.zeros(n), rng.standard_normal(int(0.05 * RATE)) * np.exp(-np.arange(int(0.05 * RATE)) / (0.01 * RATE))
    thump = np.sin(2 * np.pi * 60 * np.arange(int(0.1 * RATE)) / RATE) * np.exp(-np.arange(int(0.1 * RATE)) / (0.03 * RATE))
    for beat in range(32):
        for late, strength in kind:
            at = int((beat * BEAT + late) * RATE)
            for sound in (hit, thump):
                out[at:at + len(sound)] += level * strength * sound[: max(0, n - at)]
    return np.concatenate((out, mono)).astype(np.float32)


PLAIN, BUSY = [(0.0, 0.5)], [(0.0, 0.3), (0.04, 1.0), (0.17, 1.0), (0.29, 1.0), (0.41, 1.0)]


GRID_BEATS = np.arange(160) * BEAT


def _apart(mono, late=0.0, intro_late=0.0):
    """With a tracker that hears what is played: these drums have one pattern witness, and one alone never says "off"."""
    beats = GRID_BEATS.copy()
    for bar in MOVED:
        beats[4 * (bar + 7): 4 * (bar + 8)] += late
    beats[:32] += intro_late
    return bar_check.check_song_apart(mono, RATE, 120.0, 0.0, 40, 8, beats, beats[beats > 15.5])


@pytest.mark.parametrize("late", [0.0, 0.04])
def test_a_bar_of_the_song_reads_the_same_beside_any_intro(late):
    _, mix, stems = made(late)
    drums = stems["drums"].mean(axis=1)[RATE:]                                      # the song from its bar 1
    seen = [_apart(_with_intro(drums, kind, level), late) for kind, level in ((PLAIN, 0.3), (BUSY, 0.3), (BUSY, 3.0))]
    assert len(seen[0]) == 40 and seen[0][8:] == seen[1][8:] == seen[2][8:]
    assert set(off(seen[0][8:])) == ({bar + 8 for bar in MOVED} if late else set())


def test_an_intro_beside_the_songs_beat_is_still_named():
    _, mix, stems = made(0.0)
    drums = stems["drums"].mean(axis=1)[RATE:]
    n, late = int(8 * 4 * BEAT * RATE), int(0.05 * RATE)
    intro = np.concatenate((np.zeros(late), drums[: n - late]))
    found = _apart(np.concatenate((intro, drums)).astype(np.float32), intro_late=0.05)
    assert set(range(2, 8)) <= set(off(found[:8])) and off(found[8:]) == {}


def test_a_song_bar_off_by_the_whole_and_in_place_by_its_own_half_is_disputed(monkeypatch):
    _, mix, stems = made(0.0)
    drums = stems["drums"].mean(axis=1)[RATE:]
    calls = []

    def lags(t, s, beat0, beat, bars, against=None):
        calls.append(1)
        whole = (len(calls) - 1) // 3 == 0                                          # three witnesses a reading; the first reading is by the whole song
        return [0.04 if whole and k == 3 else 0.0 if k == 3 else None for k in range(bars)]
    monkeypatch.setattr(bar_check, "bar_lags", lags)
    assert [v["bar"] for v in _apart(_with_intro(drums, PLAIN)) if v["state"] == "disputed"] == [12]


def sliding_in(bars: int = 32, slid: int = 9, step: float = 0.05):
    """A song that runs in at another pace: bar 1 ``slid * step`` early, each bar ``step`` less, on the grid from bar ``slid + 1``. The map is the steady one."""
    steady = 1.0 + np.arange(4 * bars) * BEAT
    played = steady - step * np.clip(slid - np.arange(4 * bars) / 4, 0.0, None)
    mix, stems = song(played)

    def build(nudges):
        return ot.remake(mix, stems, tracked(steady), tracked(steady)[::4], RATE, nudges=nudges, clock=True, one_line=True)
    return build


@pytest.mark.skipif(shutil.which("rubberband") is None, reason="needs rubberband")
def test_a_slide_that_passes_half_a_beat_is_one_ease_and_not_a_zigzag():
    build = sliding_in()
    fixed = bar_mend.mend(build, checked, keep_source=True)
    assert fixed.report["bar_check"]["off"] == []
    bars = np.diff(np.asarray(fixed.report["source_s"])[::4])
    assert np.abs(bars / np.median(bars) - 1.0).max() < 0.035
    assert fixed.report["max_speed_change_pct"] < 4.0


def heard_only(k, ms, state="disputed"):
    return {"bar": k, "state": state, "off_ms": ms if state == "off" else 0.0, "lags_ms": {"tracker": ms}}


def test_readings_that_climb_steadily_are_one_slide_wrapped_at_half_a_beat():
    wrapped = [(ms + 250.0) % 500.0 - 250.0 for ms in np.arange(-452.0, 0.0, 50.0)]      # bars 1-10: -452 climbing to -2
    seen = [heard_only(k + 1, ms, "off" if k % 2 == 0 else "disputed") for k, ms in enumerate(wrapped[:-1])]
    seen += [heard_only(k, wrapped[-1], "ok") for k in range(10, 21)]
    late = bar_mend.bar_shifts(seen, 0.5) * 500
    assert np.allclose(late[:9], np.arange(-452.0, -2.0, 50.0), atol=1.0)
    assert np.allclose(late[9:], 0.0, atol=3.0)
    backwards = [{**v, "bar": k + 1} for k, v in enumerate(reversed(seen))]             # the same at a song's end
    assert np.allclose(bar_mend.bar_shifts(backwards, 0.5)[::-1] * 500, late, atol=1.0)


def offbeat_bars(first: int, last: int, bars: int = 32):
    """A steady song whose bars ``first``..``last`` are played half a beat late: the map is the steady one the tracker counts."""
    steady = 1.0 + np.arange(4 * bars) * BEAT
    played = steady.copy()
    played[4 * (first - 1) : 4 * last] += BEAT / 2 - 0.01        # a hair under half: read as late, not as early
    mix, stems = song(played)

    def build(nudges):
        return ot.remake(mix, stems, tracked(steady), tracked(steady)[::4], RATE, nudges=nudges, clock=True)
    return build


@pytest.mark.skipif(shutil.which("rubberband") is None, reason="needs rubberband")
def test_one_bar_played_wholly_off_the_beat_leaves_the_map_straight():
    build = offbeat_bars(17, 17)
    assert 17 in off(checked(build(())))                 # the bar check does read it off
    kept = bar_mend.mend(build, checked)
    assert kept.report["bar_check"]["mended_rounds"] == 0
    assert kept.report["max_speed_change_pct"] < 2.0
    assert any("bars 17" in r for r in kept.report["reasons"])     # still named


@pytest.mark.skipif(shutil.which("rubberband") is None, reason="needs rubberband")
def test_a_real_half_beat_step_is_still_followed():
    build = offbeat_bars(25, 32)
    fixed = bar_mend.mend(build, checked)
    assert fixed.report["bar_check"]["mended_rounds"] >= 1
    assert len(fixed.report["bar_check"]["off"]) <= 2


def test_a_lone_bar_far_off_is_moved_only_between_two_different_lines():
    beat = 0.638
    alone = [verdict(1), verdict(2), verdict(3, 280.0), verdict(4), verdict(5)]              # one line on both sides
    assert not bar_mend.bar_shifts(alone, beat).any()
    zigzag = [verdict(1, 177.0), verdict(2, state="disputed"), verdict(3, 283.0), verdict(4, state="disputed"),
              verdict(5, -264.0), verdict(6, state="disputed"), verdict(7, -149.0), verdict(8, state="disputed")]
    late = bar_mend.bar_shifts(zigzag, beat)                                 # lone readings that no side confirms
    assert np.flatnonzero(late).tolist() == [6]                              # bar 7 is under a quarter beat: moved as before
    returns = [verdict(1), verdict(2), verdict(3), verdict(4, -300.0), verdict(5, -300.0), verdict(6), verdict(7), verdict(8)]
    assert not bar_mend.bar_shifts(returns, beat).any()                      # the same line before and after
    short = [verdict(1), verdict(2), verdict(3, -300.0), verdict(4, -300.0), verdict(5), verdict(6)]
    assert np.allclose(bar_mend.bar_shifts(short, beat)[2:4] * beat * 1000, [-300, -300])    # two right bars are no line
    step = [verdict(1), verdict(2), verdict(3, -300.0), verdict(4, -300.0), verdict(5, -300.0)]
    assert np.allclose(bar_mend.bar_shifts(step, beat) * beat * 1000, [0, 0, -300, -300, -300])
    small = [verdict(1), verdict(2), verdict(3, 100.0), verdict(4), verdict(5)]              # a quarter beat or less: as before
    assert np.allclose(bar_mend.bar_shifts(small, beat) * beat * 1000, [0, 0, 100, 0, 0])


@pytest.mark.parametrize("sides, said", [("disputed", True), ("ok", False)])
def test_a_lone_bar_left_because_a_side_cannot_be_read_is_said_to_be_not_known(sides, said):
    seen = [verdict(k, state=sides) for k in (1, 2)] + [verdict(3, 300.0)] + [verdict(k, state=sides) for k in (4, 5)]
    if sides == "ok":                                                        # three right bars in a row are a line
        seen = [verdict(1), verdict(2), verdict(6), verdict(3, 300.0), verdict(4), verdict(5), verdict(7)]

    def build(nudges):
        return SimpleNamespace(bpm=120.0, report={"source_s": list(np.arange(28) * BEAT), "reasons": []})

    kept = bar_mend.mend(build, lambda song_: seen)
    assert kept.report["bar_check"]["mended_rounds"] == 0
    assert any("not known" in r and "bars 3" in r for r in kept.report["reasons"]) is said


def sliding_truth(bars: int = 10, step: float = -0.10):
    """Beats late of bars 1.. of a song that runs in at another pace, on the line from the bar after ``bars``."""
    return np.array([step * (bars - k) for k in range(bars)])


def tracker_seen(truth: np.ndarray, off: float = 0.0, after: int = 10):
    """The verdicts of such a song where only the beat tracker reads, ``off`` beats beside the truth, then ``after`` bars right on the line."""
    wrapped = (truth + off + 0.5) % 1.0 - 0.5
    seen = [heard_only(k + 1, 500.0 * float(x)) for k, x in enumerate(wrapped)]
    return seen + [verdict(len(truth) + k + 1) for k in range(after)]


def struck_of(truth: np.ndarray, first: int = 0, after: int = 10) -> np.ndarray:
    """Where the drums of that song strike, in beats of the file: on every beat from bar ``first + 1``."""
    late = np.concatenate([truth, np.zeros(after)])
    return np.array([4 * k + j + (late[k] % 1.0) for k in range(first, len(late)) for j in range(4)])


def test_a_slide_takes_its_place_from_the_struck_hits_and_not_from_the_tracker():
    truth = sliding_truth()
    seen = tracker_seen(truth, off=0.05)                                      # the tracker is 25 ms late all along
    assert np.allclose(bar_mend.bar_shifts(seen, 0.5)[:10], truth + 0.05, atol=1e-6)
    assert np.allclose(bar_mend.bar_shifts(seen, 0.5, struck_of(truth))[:10], truth, atol=1e-6)


def test_under_silent_drums_a_confirmed_slide_goes_on_at_the_pace_the_drums_show():
    truth = sliding_truth()
    late = bar_mend.bar_shifts(tracker_seen(truth, off=0.05), 0.5, struck_of(truth, first=4))
    assert np.allclose(late[:10], truth, atol=1e-6)


@pytest.mark.parametrize("silent_bars, carried", [
    ({}, 0),                                                            # sound, and it agrees: back to the first bar
    ({0: {"notes": 150.0, "tracker": 150.0}, 1: {"notes": 150.0, "tracker": 150.0}}, 2),   # bars 1-2 say something else: held from bar 3
    ({0: {}, 1: {}, 2: {}}, 3),                                          # silence: held from where there is sound
])
def test_a_slide_goes_back_over_silent_drums_only_as_far_as_a_second_witness_goes(silent_bars, carried):
    truth = sliding_truth()
    seen = tracker_seen(truth)
    for i, lags in silent_bars.items():
        seen[i] = {"bar": i + 1, "state": "disputed" if lags else "not judged", "off_ms": 0.0, "lags_ms": lags}
    late = bar_mend.bar_shifts(seen, 0.5, struck_of(truth, first=6))
    assert np.allclose(late[carried:10], truth[carried:], atol=1e-6)
    assert np.allclose(late[:carried], truth[carried], atol=1e-6)


def test_one_bar_in_four_without_a_second_witness_does_not_stop_the_slide():
    truth = sliding_truth()
    seen = tracker_seen(truth)
    seen[3] = {"bar": 4, "state": "not judged", "off_ms": 0.0, "lags_ms": {}}
    assert np.allclose(bar_mend.bar_shifts(seen, 0.5, struck_of(truth, first=6))[:10], truth, atol=1e-6)


def test_one_right_bar_where_a_slide_crosses_the_beat_is_no_line():
    beat = 0.638
    crossing = [heard_only(1, 200.0), verdict(2), heard_only(3, -250.0)]                     # one bar reads right between two that do not
    run = [verdict(4, -305.0), verdict(5, -250.0), verdict(6, -200.0), verdict(7, -140.0)]
    seen = [*crossing, *run, verdict(8), verdict(9), verdict(10)]
    assert np.allclose(bar_mend.bar_shifts(seen, beat)[3:7] * beat * 1000, [-305, -250, -200, -140])


def heard_late(path):
    """``heard_beats`` with a tracker 25 ms behind the hits."""
    beats, downs = heard_beats(path)
    return beats + 0.025, downs


@pytest.mark.skipif(shutil.which("rubberband") is None, reason="needs rubberband")
def test_a_slide_ends_with_the_drums_on_the_grid_though_the_tracker_is_late():
    fixed = bar_mend.mend(sliding_in(), lambda built: bar_mend.checked(built, heard_late), keep_source=True)
    hits = (ot.drum_hits(fixed.stems["drums"], fixed.rate) - fixed.beat0 / fixed.rate) / BEAT
    early = hits[(hits > 4) & (hits < 36)]
    assert abs(float(np.median((early + 0.25) % 0.5 - 0.25))) * BEAT < 0.008


@pytest.mark.skipif(shutil.which("rubberband") is None, reason="needs rubberband")
def test_every_bar_of_a_long_slide_lands_on_the_grid():
    build = sliding_in(bars=40, slid=16)                              # 0.8 s, 1.6 beats: a bar is read far from where it will play
    fixed = bar_mend.mend(build, checked, keep_source=True, rounds=1)
    hits = (ot.drum_hits(fixed.stems["drums"], fixed.rate) - fixed.beat0 / fixed.rate) / BEAT
    for bar in range(1, 16):                                          # the ends of the ramp lie within a hundredth of a second
        near = hits[(hits >= 4 * bar - 0.5) & (hits < 4 * bar + 3.5)]
        off = near - np.round(near)
        assert abs(float(np.median(off[np.abs(off) < 0.2]))) * BEAT < 0.008, f"bar {bar + 1}"


def silent_run_in(second: str, bars: int = 32, slid: int = 12, step: float = 0.05, mute: int = 4):
    """``sliding_in`` with no drums in its first ``mute`` bars. ``second``: what the other parts play there: ``"agreeing"`` notes on the song's own
    beats, ``"disagreeing"`` notes on the steady map's, or ``"nothing"``."""
    steady = 1.0 + np.arange(4 * bars) * BEAT
    played = steady - step * np.clip(slid - np.arange(4 * bars) / 4, 0.0, None)
    mix, stems = song(played)
    first = int((played[4 * mute] - 0.05) * RATE)
    mix[:first] = stems["drums"][:first] = 0.0
    t = np.arange(int(0.12 * RATE)) / RATE
    note = np.repeat((0.6 * np.sin(2 * np.pi * 220 * t) * np.exp(-t / 0.04)).astype(np.float32)[:, None], 2, axis=1)
    for at in {"agreeing": played, "disagreeing": steady, "nothing": []}[second][: 4 * mute]:
        k = int(at * RATE)
        stems["other"][k : k + len(note)] += note
        mix[k : k + len(note)] += note

    def build(nudges):
        return ot.remake(mix, stems, tracked(steady), tracked(steady)[::4], RATE, nudges=nudges, clock=True, one_line=True)
    return build


@pytest.mark.skipif(shutil.which("rubberband") is None, reason="needs rubberband")
@pytest.mark.parametrize("second, goes_on", [("agreeing", True), ("disagreeing", False), ("nothing", False)])
def test_a_slide_runs_back_under_silent_drums_only_with_a_second_witness(second, goes_on):
    fixed = bar_mend.mend(silent_run_in(second), checked, keep_source=True, rounds=1)
    assert fixed.report["bar_check"]["mended_rounds"] == 1
    long = np.diff(np.asarray(fixed.report["source_s"])[::4])[:12]           # seconds of the recording in each bar of the file
    assert np.all(long[5:11] > 2.035)                                         # where the drums strike the slide is followed
    assert (abs(float(np.mean(long[1:3] - long[7:9]))) < 0.015) is goes_on    # and under silent drums only with a witness
