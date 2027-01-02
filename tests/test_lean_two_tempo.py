"""A song that changes its tempo and keeps each one is built as straight parts joined on bar lines (DJAI-538, 662)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pytest

from djai.lean import tempo_grid, two_tempo

RATE = 8000


def beat_times(*parts):
    """``(beats s, bar lines s)`` of parts given as ``(bars, bpm)``, one after the other."""
    spans = np.concatenate([np.full(4 * bars, 60.0 / bpm) for bars, bpm in parts])
    beats = np.concatenate([[0.0], np.cumsum(spans)])
    return beats, beats[::4]


def played(beats, length_s=None, claps=True):
    """A kick on every beat and a clap on the second and fourth."""
    x = np.zeros(int((beats[-1] if length_s is None else length_s) * RATE), np.float32)
    n = int(0.05 * RATE)
    for k, t in enumerate(beats):
        for gain, hz in ((1.0, 60.0), (0.6, 2500.0)) if claps and k % 2 else ((1.0, 60.0),):
            at = int(round(t * RATE))
            piece = x[at : at + n]
            piece += (gain * np.sin(2 * np.pi * hz * np.arange(n) / RATE) * np.hanning(n))[: len(piece)].astype(np.float32)
    return x


def heard(beats, downs, **kwargs):
    """``plan`` of a made-up song whose tracker reads it right."""
    return two_tempo.plan(played(beats, **kwargs), None, RATE, beats[:-1], downs[:-1])


FOUR = [(48, 122.45), (16, 95.24), (32, 122.45), (24, 142.86)]


def test_every_part_of_its_own_tempo_is_found_and_joined_on_its_bar_line():
    beats, downs = beat_times(*FOUR)
    found = heard(beats, downs)
    assert [round(r.bpm, 1) for r in found.runs] == [122.4, 95.2, 122.4, 142.9]
    changes = np.cumsum([bars * 240.0 / bpm for bars, bpm in FOUR])[:-1]
    for step, at in zip(found.steps, changes):
        assert step.read and not step.beats
        assert abs(step.end_s - at) < 0.05 and abs(step.start_s - at) < 0.05


def test_a_steady_song_a_slide_and_a_short_ending_are_one_tempo():
    assert heard(*beat_times((96, 110.0))) is None
    slide = [(2, bpm) for bpm in np.linspace(152, 136, 48)]
    assert heard(*beat_times(*slide)) is None
    assert heard(*beat_times((64, 110.0), (3, 127.0))) is None


def test_the_same_tempo_counted_otherwise_is_one_tempo():
    beats, downs = beat_times((96, 120.0))
    thin = np.concatenate([beats[beats < 60], beats[(beats >= 60) & (beats < 100)][::2], beats[beats >= 100]])      # half time for a while
    assert two_tempo.plan(played(thin, beats[-1]), None, RATE, beats[:-1], downs[:-1]) is None


def ramped(first, ramp, then):
    """Bars at ``first``'s tempo, the beats of ``ramp`` seconds each, bars at ``then``'s."""
    spans = np.concatenate([np.full(4 * first[0], 60.0 / first[1]), ramp, np.full(4 * then[0], 60.0 / then[1])])
    beats = np.concatenate([[0.0], np.cumsum(spans)])
    return beats, beats[np.concatenate([np.arange(0, 4 * first[0], 4), np.arange(4 * first[0] + len(ramp), len(beats), 4)])]


RAMP = [0.48, 0.47, 0.46, 0.46, 0.46, 0.46, 0.46, 0.44, 0.44, 0.44, 0.44, 0.44, 0.43, 0.43]      # 14 beats: half a bar more than three


def test_a_ramp_between_two_tempos_is_counted_beat_by_beat_on_whole_bars():
    beats, downs = ramped((64, 122.45), RAMP, (32, 142.86))
    found = heard(beats, downs)
    (step,) = found.steps
    assert step.read and len(step.beats) >= 9
    first_bar_s, then_bar_s = 240.0 / found.runs[0].bpm, 240.0 / found.runs[1].bpm
    keep, drop = step.counts                                   # beats counted at the first tempo; first beat counted at the second
    assert keep % 4 == 0 and (len(step.beats) - 1 - drop) % 4 == 0 and 0 <= drop - keep < 4
    spans = np.diff(step.beats)
    speed = [abs(s / (first_bar_s / 4) - 1) for s in spans[:keep]] + [abs(s / (then_bar_s / 4) - 1) for s in spans[drop:]]
    assert max(speed) <= two_tempo.SPEED


def test_a_passage_that_holds_no_beat_is_not_known():
    rubato = np.random.default_rng(5).uniform(0.15, 0.85, 40)
    beats, downs = ramped((64, 110.0), rubato, (32, 127.3))
    found = heard(beats, downs)
    (step,) = found.steps
    assert not step.read and not step.beats


@dataclass
class Built:
    mix: np.ndarray
    stems: dict
    bpm: float
    beat0: int
    bars: int
    rate: int
    report: dict


def straight(mix, stems, beats_s, downs_s, rate, **kwargs):
    """The builder of a part that is straight already: it counts from its first bar line and moves nothing."""
    assert kwargs["split"] is False and kwargs["keep_source"]             # a part is never cut again
    bpm = 60.0 / float(np.median(np.diff(beats_s)))
    first = float(downs_s[0])
    bars = int((len(mix) / rate - first) * bpm / 240 + 0.02)
    source = first + np.arange(4 * bars) * 60.0 / bpm
    return Built(mix.copy(), {k: v.copy() for k, v in stems.items()}, bpm, int(round(first * rate)), bars, rate,
                 {"source_s": list(source), "reasons": [], "confidence": "high", "bar_check": {"verdict": "ok", "off": [], "disputed": [], "not_judged": [], "bars": bars}})


def stereo(x):
    return np.repeat(x[:, None], 2, axis=1)


def joined(beats, downs):
    x = stereo(played(beats))
    return two_tempo.make(straight, x, {"drums": x}, beats[:-1], downs[:-1], RATE, heard(beats, downs))


def off_grid_ms(song):
    """How far the made-up kicks of a finished song lie from the beats its report claims."""
    grid = tempo_grid.of_song(song.bpm, song.beat0 / song.rate, song.report)
    level = np.abs(song.mix[:, 0])
    n = int(0.05 * RATE)
    worst = []
    for k in range(1, song.bars * 4):                      # the first hit has nothing before it to be told from
        at = int(round(grid.time_of(k / 4) * RATE))
        piece = level[max(at - int(0.05 * RATE), 0) : at + n + int(0.05 * RATE)]
        if not len(piece) or piece.max() < 0.3:
            worst.append(999.0)
            continue
        first = np.flatnonzero(piece > 0.5 * piece.max())
        middle = (first[0] + first[-1]) / 2 - int(0.05 * RATE)        # of a hit 50 ms long, shaped alike on both sides
        worst.append(abs(middle - n / 2) * 1000 / RATE)
    return np.array(worst)


def test_the_joined_song_has_every_beat_on_the_grid_it_reports():
    song = joined(*beat_times(*FOUR))
    after = song.report["tempo_after"]
    assert after["bar"] == 49 and abs(after["bpm"] - 95.24) < 0.3 and [m["bar"] for m in after["more"]] == [65, 97]
    assert song.bars == 48 + 16 + 32 + 24
    assert np.max(off_grid_ms(song)) < 15
    assert any("leave before it" in r for r in song.report["reasons"])


def test_a_ramp_in_the_joined_song_lies_on_the_grid_of_the_tempo_it_is_counted_in():
    song = joined(*ramped((64, 122.45), RAMP, (32, 142.86)))
    off = off_grid_ms(song)
    assert np.max(off) < 20 and np.median(off) < 6
    assert song.report["tempo_after"]["bpm"] == pytest.approx(142.86, abs=0.3)
    cut = song.report["tempo_joins"][0]["left_out_s"]
    assert 0.7 < cut < 1.1                                                   # the half bar that does not fit, two beats


def test_a_passage_not_known_is_named_and_the_song_is_not_called_right():
    rubato = np.random.default_rng(5).uniform(0.15, 0.85, 40)
    song = joined(*ramped((64, 110.0), rubato, (32, 127.3)))
    assert song.report["bar_check"]["verdict"] == "off" and song.report["confidence"] == "low"
    assert any("holds neither" in r and "not known" in r for r in song.report["reasons"])


def test_a_later_parts_bars_off_are_named_by_their_bar_in_the_song():
    beats, downs = beat_times((48, 122.45), (24, 142.86))

    def build(*args, **kwargs):
        song = straight(*args, **kwargs)
        if song.bpm > 130:
            song.report["bar_check"].update(verdict="off", off=[{"bar": 3, "off_ms": 40}], not_judged=[5])
        return song

    x = stereo(played(beats))
    song = two_tempo.make(build, x, {"drums": x}, beats[:-1], downs[:-1], RATE, heard(beats, downs))
    assert song.report["bar_check"]["off"] == [{"bar": 51, "off_ms": 40}] and song.report["bar_check"]["not_judged"] == [53]
    assert song.report["bar_check"]["verdict"] == "off"


def test_the_switch_turns_the_parts_off(monkeypatch):
    from djai.lean import bar_mend
    beats, downs = beat_times((48, 122.45), (24, 142.86))
    x = played(beats)
    asked = []
    monkeypatch.setattr(two_tempo, "make", lambda *a, **k: asked.append(1) or "parts")
    monkeypatch.setattr(bar_mend, "steadied", lambda *a: (_ for _ in ()).throw(RuntimeError("one tempo, as before")))
    monkeypatch.setenv(two_tempo.SWITCH, "1")
    assert bar_mend.remake_mended(x, {"drums": x}, beats, downs, RATE) == "parts" and asked == [1]
    monkeypatch.setenv(two_tempo.SWITCH, "0")
    with pytest.raises(RuntimeError, match="as before"):
        bar_mend.remake_mended(x, {"drums": x}, beats, downs, RATE)


def test_unset_builds_a_song_of_four_tempos_as_off_does(monkeypatch):
    """The parts wait to be switched on: with nothing set, a song like 71 goes the one-tempo way with the very same things as with "0"."""
    from djai.lean import bar_mend
    beats, downs = beat_times(*FOUR)
    x = played(beats)
    assert two_tempo.plan(x, None, RATE, beats[:-1], downs[:-1])                      # it is a song the parts would take
    asked, given = [], []
    monkeypatch.setattr(two_tempo, "make", lambda *a, **k: asked.append(1) or "parts")
    monkeypatch.setattr(bar_mend, "steadied", lambda *a: given.append(a) or (_ for _ in ()).throw(RuntimeError("one tempo, as before")))
    for value in (None, "0"):
        monkeypatch.delenv(two_tempo.SWITCH, raising=False) if value is None else monkeypatch.setenv(two_tempo.SWITCH, value)
        with pytest.raises(RuntimeError, match="as before"):
            bar_mend.remake_mended(x, {"drums": x}, beats, downs, RATE)
    assert not asked and len(given) == 2
    assert all(a is b or np.array_equal(a, b) for a, b in zip(given[0][2:], given[1][2:])) and given[0][0].keys() == given[1][0].keys()


def hits(*parts, rate=8000):
    """A kick on every beat and a clap on the second and fourth, parts given as ``(seconds, bpm)``."""
    out = []
    for seconds, bpm in parts:
        x = np.zeros(int(seconds * rate), np.float32)
        for first, every, gain, hz in ((0, 1, 1.0, 60.0), (1, 2, 0.6, 2500.0)):
            for t in np.arange(first * 60 / bpm, seconds - 0.1, every * 60 / bpm):
                n = int(0.05 * rate)
                x[int(t * rate) : int(t * rate) + n] += gain * np.sin(2 * np.pi * hz * np.arange(n) / rate) * np.hanning(n)
        out.append(x)
    return np.concatenate(out)


def test_an_ending_at_its_own_tempo_is_found_without_a_tracker():
    found = two_tempo.plan(hits((180, 122.5), (50, 142.8)), None, 8000, np.zeros(0), np.zeros(0))
    assert [round(r.bpm, 1) for r in found.runs] == [122.5, 142.8] and abs(found.steps[0].start_s - 180) < 240 / 122.5      # within a bar of the change


def test_the_seam_is_found_near_the_ordered_bar():
    hz, bpm = 200.0, 120.0                                   # a beat is 100 frames, a bar 400
    curve = np.zeros(400 * 64)
    for beat in range(4 * 64):
        late = 30 if beat >= 4 * 40 else 0                   # from bar 41 the hits sit 0.3 beat later
        curve[beat * 100 + late] = 1.0
    for ordered in (39, 41, 43):
        assert two_tempo.seam(curve, hz, 0.0, bpm, ordered) == 41
    assert two_tempo.seam(curve, hz, 0.0, bpm, 20) == 20     # nothing changes there: the order stands


def more_than_once():
    """A report of a song at 120 BPM from bar 1, 100 BPM from bar 9 and 150 BPM from bar 17, its beat 1 at 0 s."""
    return {"native_bpm": 120.0, "second_part": {"native_bpm": 100.02}, "more_parts": [{"native_bpm": 150.1}],
            "tempo_after": {"bar": 9, "bpm": 100.0, "at_s": 16.0, "more": [{"bar": 17, "bpm": 150.0, "at_s": 35.2}]}}


def test_every_change_is_told_to_whoever_reads_the_bars():
    grid = tempo_grid.of_song(120.0, 0.0, more_than_once())
    assert [(a.bar, a.bpm) for a in grid.anchors] == [(0, 120.0), (8, 100.0), (16, 150.0)]
    assert tempo_grid.natives(more_than_once(), grid) == [120.0, 100.02, 150.1]
    assert [c["at_s"] for c in tempo_grid.changes(more_than_once())] == [16.0, 35.2]
    assert tempo_grid.changes({}) == [] and tempo_grid.natives({"native_bpm": 97.0}, tempo_grid.of_song(97.0, 0.0, {})) == [97.0]


def test_a_count_moved_by_a_beat_moves_every_change_by_a_beat_of_its_own_tempo():
    from djai.lean import song_repair
    from djai.lean.groove_types import Song
    rate = 100
    silence = np.zeros((64 * rate, 2), np.float32)
    song = Song(mix=silence, stems={"drums": silence, "bass": silence, "other": silence}, bpm=120.0, beat0=0, bars=28, rate=rate, report=more_than_once())
    moved = song_repair.move_count(song, 1.0)
    first, second = tempo_grid.changes(moved.report)
    assert first["at_s"] == pytest.approx(16.0 + 60 / 100) and second["at_s"] == pytest.approx(35.2 + 60 / 150)
    assert [a.bpm for a in moved.grid.anchors] == [120.0, 100.0, 150.0]
    half = song_repair.recount(song, 0.5)
    assert [c["bpm"] for c in tempo_grid.changes(half.report)] == [50.0, 75.0]


def test_a_tempo_that_comes_back_is_built_at_the_same_number_again():
    """Half way between two whole tempos a song is built at whichever reads better: the next part of that tempo must not choose again."""
    beats, downs = beat_times(*FOUR)
    asked = []

    def build(mix, stems, beats_s, downs_s, rate, **kwargs):
        song = straight(mix, stems, beats_s, downs_s, rate, **{k: v for k, v in kwargs.items() if k != "bpm"})
        asked.append(kwargs.get("bpm"))
        song.bpm = kwargs.get("bpm") or (123.0 if abs(song.bpm - 122.45) < 0.5 else round(song.bpm))
        return song

    x = stereo(played(beats))
    song = two_tempo.make(build, x, {"drums": x}, beats[:-1], downs[:-1], RATE, heard(beats, downs))
    assert asked == [None, None, 123.0, None]
    assert [c["bpm"] for c in tempo_grid.changes(song.report)] == [95, 123.0, 143]


def test_the_other_maps_of_the_first_part_are_offered_as_whole_joined_songs():
    """``map_retry`` builds a song again on another map where the file breaks a grid limit: a song of parts must offer that too."""
    beats, downs = beat_times((48, 122.45), (24, 142.86))

    def build(mix, stems, beats_s, downs_s, rate, **kwargs):
        others = kwargs.pop("others", None)
        song = straight(mix, stems, beats_s, downs_s, rate, **kwargs)
        if others is not None:
            def candidate():
                again = straight(mix, stems, beats_s, downs_s, rate, **kwargs)
                again.report["reasons"] = ["on the other map"]
                return again
            others.append(("smooth", candidate))
        return song

    x = stereo(played(beats))
    offered = []
    song = two_tempo.make(build, x, {"drums": x}, beats[:-1], downs[:-1], RATE, heard(beats, downs), others=offered)
    ((name, candidate),) = offered
    other = candidate()
    assert name == "smooth" and "on the other map" in other.report["reasons"] and "on the other map" not in song.report["reasons"]
    assert other.bars == song.bars and other.report["tempo_after"] == song.report["tempo_after"]
    np.testing.assert_array_equal(other.mix, song.mix)


def test_another_map_of_the_first_part_takes_its_number_to_where_the_tempo_comes_back():
    """The other map may read 122 where the chosen one read 123: the part that returns to that tempo is built again at it."""
    beats, downs = beat_times(*FOUR)

    def build(mix, stems, beats_s, downs_s, rate, **kwargs):
        others = kwargs.pop("others", None)
        song = straight(mix, stems, beats_s, downs_s, rate, **{k: v for k, v in kwargs.items() if k != "bpm"})
        song.bpm = kwargs.get("bpm") or (123.0 if abs(song.bpm - 122.45) < 0.5 else round(song.bpm))
        if others is not None:
            def candidate():
                again = straight(mix, stems, beats_s, downs_s, rate, **{k: v for k, v in kwargs.items() if k != "bpm"})
                again.bpm = 122.0
                return again
            others.append(("smooth", candidate))
        return song

    x = stereo(played(beats))
    offered = []
    two_tempo.make(build, x, {"drums": x}, beats[:-1], downs[:-1], RATE, heard(beats, downs), others=offered)
    other = offered[0][1]()
    assert other.bpm == 122.0
    assert [c["bpm"] for c in tempo_grid.changes(other.report)] == [95, 122.0, 143]


# --------------------------------------------------------------------------- the tracker's word does not decide (promises of the tests of find, heard and confirmed)
TWO = [(40, 110.0), (48, 127.0)]          # 160 beats, then 192


def flawed(kind):
    """Beats of ``TWO`` as a poor tracker reads them: wrong in places, right again after each; the hits stay where they are."""
    beats, _ = beat_times(*TWO)
    if kind == "on_frames":                                       # a 20 ms frame: single beats read 0.46 or 0.48 s
        return np.round(beats * 50) / 50
    if kind == "two_missed":
        return np.delete(beats, [200, 260])
    if kind == "slow_stretches":                                  # here and there 8 beats are counted as 7, slower
        for k in (320, 260, 200):
            beats = np.concatenate([beats[:k], np.linspace(beats[k], beats[k + 8], 8)[:-1], beats[k + 8 :]])
        return beats
    if kind == "doubled_near_the_end":
        return np.sort(np.concatenate([beats, (beats[320:325] + beats[321:326]) / 2]))
    beats = beats.copy()                                          # two odd readings just after the change
    beats[[162, 164]] += (0.11, 0.15)
    return beats


@pytest.mark.parametrize("kind", ["on_frames", "two_missed", "slow_stretches", "doubled_near_the_end", "uneven_after_the_change"])
def test_a_trackers_errors_do_not_hide_move_or_retime_the_change(kind):
    clean, downs = beat_times(*TWO)                               # the bar starts are the tracker's own word, and right here
    found = two_tempo.plan(played(clean), None, RATE, flawed(kind), downs)
    assert [round(r.bpm) for r in found.runs] == [110, 127]
    (step,) = found.steps
    change = 40 * 240.0 / 110.0
    assert step.read and not step.beats and abs(step.end_s - change) < 0.1 and abs(step.start_s - change) < 0.1


def test_a_change_only_the_tracker_claims_is_no_change():
    steady, _ = beat_times((96, 122.5))
    claimed, downs = beat_times((72, 122.5), (28, 142.8))
    assert two_tempo.plan(played(steady), None, RATE, claimed[:-1], downs[:-1]) is None
    assert two_tempo.plan(hits((230, 122.5)), None, 8000, np.zeros(0), np.zeros(0)) is None


def test_nothing_is_stretched_or_moved_either_side_of_a_join_on_a_bar_line():
    beats, downs = beat_times((16, 120.0), (16, 150.0))          # the change at 32 s, on both grids
    x = stereo(played(beats))
    song = two_tempo.make(straight, x, {"drums": x}, beats[:-1], downs[:-1], RATE, heard(beats, downs))
    assert song.bpm == pytest.approx(120.0, abs=0.05) and song.report["tempo_after"]["bar"] == 17
    np.testing.assert_allclose(song.mix[: 31 * RATE], x[: 31 * RATE], atol=1e-3)
    assert abs(len(song.mix) - len(x)) <= RATE // 2
    shift = len(x) - len(song.mix)
    np.testing.assert_allclose(song.mix[34 * RATE - shift : 55 * RATE - shift], x[34 * RATE : 55 * RATE], atol=1e-3)


# --------------------------------------------------------------------------- each part's lines lie on its kick
def ticks(times, hz, gain, length_s, seconds=0.05):
    x = np.zeros(int(length_s * RATE), np.float32)
    n = int(seconds * RATE)
    for t in times:
        at = int(round(t * RATE))
        piece = x[at : at + n]
        piece += (gain * np.sin(2 * np.pi * hz * np.arange(n) / RATE) * np.hanning(n))[: len(piece)].astype(np.float32)
    return x


def straight_song(kick_late=0.025, bass_late=None, bars=24, bpm=120.0, first=1.0, hat_late=None):
    """A part as a build gives it: lines from ``first`` on, a hat, the kick and the bass beside them. ``hat_late``: where the hat lies,
    with the kick unless said."""
    beat = 60.0 / bpm
    lines = first + beat * np.arange(4 * bars)
    length = lines[-1] + 2 * beat
    hats = ticks(lines + ((kick_late or 0.0) if hat_late is None else hat_late), 2500.0, 0.5, length)
    drums = hats if kick_late is None else hats + ticks(lines + kick_late, 60.0, 1.0, length)
    bass = np.zeros_like(hats) if bass_late is None else ticks(lines + bass_late, 80.0, 1.0, length)
    mix = stereo(drums + bass)
    source = 100.0 + beat * np.arange(4 * bars)                 # second of the recording at every line
    return Built(mix, {"drums": stereo(drums), "bass": stereo(bass)}, bpm, int(round(first * RATE)), bars, RATE, {"source_s": list(source)})


def kick_off_the_lines_ms(mono, beat0, bpm, late_s):
    """The loudest place of each low hit against the nearest line, ms; ``late_s``: where the made-up hit was put."""
    n = int(0.05 * RATE)
    out = []
    for k in range(1, 40):
        line = beat0 / RATE + k * 60.0 / bpm
        at = int(round(line * RATE))
        piece = np.abs(mono[at - 2 * n : at + 2 * n])
        first = np.flatnonzero(piece > 0.5 * piece.max())
        out.append(((first[0] + first[-1]) / 2 - 2 * n - n / 2) * 1000 / RATE)
    return np.array(out)


def test_lines_early_of_a_steady_kick_are_moved_onto_it():
    song = straight_song(kick_late=0.025)
    moved, by, what = two_tempo.on_the_kick(song)
    assert what == "kick" and by == pytest.approx(0.025, abs=0.004)
    assert moved.beat0 == song.beat0 + round(by * RATE)
    np.testing.assert_array_equal(moved.mix, song.mix)                                  # the lines move, not the sound
    assert moved.report["source_s"][5] == pytest.approx(song.report["source_s"][5] + by, abs=1e-6)  # what plays on the line
    kicks = stereo(ticks(1.0 + 0.5 * np.arange(96) + 0.025, 60.0, 1.0, 50.0))[:, 0]
    assert np.abs(kick_off_the_lines_ms(kicks, moved.beat0, moved.bpm, 0.025)).max() < 5


@pytest.mark.parametrize("case", [{"kick_late": 0.0}, {"kick_late": 0.003}, {"kick_late": None}, {"kick_late": 0.025, "bars": 6}])
def test_lines_on_the_kick_and_a_part_without_a_steady_one_stay(case):
    song = straight_song(**case)
    moved, by, _ = two_tempo.on_the_kick(song)
    assert by == 0 and moved is song


def test_without_a_kick_the_bass_places_the_lines_and_no_part_moves_far():
    moved, by, what = two_tempo.on_the_kick(straight_song(kick_late=None, bass_late=-0.02, hat_late=-0.02))
    assert what == "bass" and by == pytest.approx(-0.02, abs=0.004)
    _, far, _ = two_tempo.on_the_kick(straight_song(kick_late=0.055))
    assert far == pytest.approx(two_tempo.MOVE_MOST_S)


def test_a_kick_that_jumps_about_places_nothing():
    song = straight_song(kick_late=None)
    lines = 1.0 + 0.5 * np.arange(96)
    late = np.repeat(np.resize([-0.03, 0.03, 0.0, 0.045, -0.045], 24), 4)             # a new place every bar
    drums = song.stems["drums"][:, 0] + ticks(lines + late, 60.0, 1.0, len(song.mix) / RATE)
    song.stems["drums"] = stereo(drums)
    assert two_tempo.on_the_kick(song)[1] == 0


def test_every_part_of_a_joined_song_has_its_lines_on_its_kick():
    def early(mix, stems, beats_s, downs_s, rate, **kwargs):                              # a map whose lines lie 25 ms before the hits
        song = straight(mix, stems, beats_s, downs_s, rate, **kwargs)
        song.beat0 -= int(0.025 * rate)
        song.report["source_s"] = [s - 0.025 for s in song.report["source_s"]]
        return song

    beats, downs = beat_times((24, 120.0), (24, 150.0))
    x = stereo(played(beats + 0.05, claps=False))
    song = two_tempo.make(early, x, {"drums": x}, beats[:-1] + 0.05, downs[:-1] + 0.05, RATE,
                          heard(beats + 0.05, downs + 0.05))
    assert len(song.report["lines_moved_ms"]) == 2 and min(song.report["lines_moved_ms"]) > 10      # both parts' lines lay early
    assert np.max(off_grid_ms(song)) < 8


def test_a_part_whose_other_drums_lie_on_its_lines_keeps_them():
    """Low hits in two groups, on the line and 45 ms after it, the hats on the line: the late group is not the beat (71, bar 93:
    the lines were moved 40 ms off the hats)."""
    rate, bpm, first = 44100, 120.0, 1.0
    lines = first + 60.0 / bpm * np.arange(4 * 24)
    length = lines[-1] + 1.0
    n = int(0.05 * rate)
    x = np.zeros(int(length * rate), np.float32)
    for i, line in enumerate(lines):
        for at, hz, gain in ((line, 5000.0, 0.5), (line + (0.045 if i % 4 >= 2 else 0.0), 60.0, 1.0)):
            a = int(round(at * rate))
            piece = (gain * np.sin(2 * np.pi * hz * np.arange(n) / rate) * np.hanning(n)).astype(np.float32)
            x[a : a + n] += piece[: len(x) - a]
    song = Built(stereo(x), {"drums": stereo(x), "bass": stereo(np.zeros_like(x))}, bpm, int(first * rate), 24, rate,
                 {"source_s": list(100 + lines - first)})
    moved, by, _ = two_tempo.on_the_kick(song)
    assert by == 0 and moved is song


def test_a_part_that_lies_late_in_every_band_is_moved():
    moved, by, what = two_tempo.on_the_kick(straight_song(kick_late=0.012))
    assert what == "kick" and by == pytest.approx(0.012, abs=0.004)


def test_a_part_whose_drums_cannot_be_read_keeps_its_lines():
    """Only the bass says the lines lie off, and no drum confirms it: what cannot be read stays."""
    song = straight_song(kick_late=None, bass_late=-0.02)
    song.stems["drums"] = np.zeros_like(song.stems["drums"])
    moved, by, _ = two_tempo.on_the_kick(song)
    assert by == 0 and moved is song


def beside_the_lines(at, rate=44100, bpm=120.0, first=1.0, bars=24):
    """A part with lines from ``first`` on and on every beat the sounds of ``at``: ``(s after the line, Hz, gain)``."""
    lines = first + 60.0 / bpm * np.arange(4 * bars)
    x = np.zeros(int((lines[-1] + 1.0) * rate), np.float32)
    n = int(0.05 * rate)
    for line in lines:
        for late, hz, gain in at:
            a = int(round((line + late) * rate))
            piece = (gain * np.sin(2 * np.pi * hz * np.arange(n) / rate) * np.hanning(n)).astype(np.float32)
            x[a : a + n] += piece[: len(x) - a]
    return Built(stereo(x), {"drums": stereo(x), "bass": stereo(np.zeros_like(x))}, bpm, int(first * rate), bars, rate,
                 {"source_s": list(100 + lines - first)})


def test_a_line_is_moved_though_the_reader_cannot_read_it_there():
    """A second sound 73 ms after every beat lies outside what the reader looks at on the old line and inside it on the moved one,
    where it then reads nothing (71, bar 103). Moving a line moves no sound: what was read on the old line, less the move, is the answer."""
    song = beside_the_lines([(at, hz, gain * loud) for at, loud in ((0.012, 1.0), (0.073, 0.93)) for hz, gain in ((60.0, 1.0), (800.0, 0.4), (5000.0, 0.5))])
    assert two_tempo._read_line(song.stems["drums"], song.beat0 + int(0.012 * 44100), song.bpm, 44100) is None     # the case itself
    _, by, what = two_tempo.on_the_kick(song)
    assert what == "kick" and by == pytest.approx(0.012, abs=0.004)


def test_a_late_low_end_beside_hats_on_the_line_moves_nothing():
    song = beside_the_lines([(0.030, 60.0, 1.0), (0.0, 5000.0, 0.5)])
    moved, by, _ = two_tempo.on_the_kick(song)
    assert by == 0 and moved is song


def test_only_the_part_whose_line_lies_early_in_every_band_is_moved():
    def second_early(mix, stems, beats_s, downs_s, rate, **kwargs):             # the part at 150 is mapped with its lines 16 ms early
        song = straight(mix, stems, beats_s, downs_s, rate, **kwargs)
        if round(song.bpm) == 150:                       # the made map's own bar line already lies 9 ms after this part's hits
            song.beat0 -= int(0.025 * rate)
            song.report["source_s"] = [s - 0.025 for s in song.report["source_s"]]
        return song

    beats, downs = beat_times((24, 120.0), (24, 150.0))
    x = stereo(played(beats + 0.05))
    song = two_tempo.make(second_early, x, {"drums": x}, beats[:-1] + 0.05, downs[:-1] + 0.05, RATE,
                          heard(beats + 0.05, downs + 0.05))
    first, second = song.report["lines_moved_ms"]
    assert first == 0 and second == pytest.approx(16, abs=4)


def test_where_the_cap_bites_the_whole_figure_is_written():
    """A part whose kick lies further off than the lines may go is not clean, and the report says by how much."""
    moved, by, _ = two_tempo.on_the_kick(straight_song(kick_late=0.055))
    assert by == pytest.approx(two_tempo.MOVE_MOST_S)
    (remark,) = moved.report["reasons"]
    assert 52 <= int(remark.split("lies +")[1].split(" ms")[0]) <= 58
    assert "moved 40 ms" in remark and "left" in remark
    assert two_tempo.on_the_kick(straight_song(kick_late=0.025))[0].report.get("reasons") in (None, [])


def test_the_intro_is_laid_on_the_moved_lines_so_it_and_the_song_share_one_grid():
    """Only the lines move. The intro is cut from the song at them, so its kicks and the song's lie on one grid."""
    from djai.lean import groove_loop
    from djai.lean.one_tempo import Song

    rate, bpm, first = 44100, 120.0, 1.0
    beat = 60.0 / bpm
    lines = first + beat * np.arange(4 * 24)
    x = np.zeros(int((lines[-1] + 2 * beat) * rate), np.float32)
    n = int(0.05 * rate)
    for t in lines + 0.025:                                            # every kick 25 ms after its line
        a = int(round(t * rate))
        x[a : a + n] += (np.sin(2 * np.pi * 60 * np.arange(n) / rate) * np.hanning(n)).astype(np.float32)[: len(x) - a]
    mix = stereo(x)
    silent = np.zeros_like(mix)
    song = Song(mix=mix, stems={"drums": mix, "bass": silent, "other": silent, "vocals": silent}, bpm=bpm, beat0=int(first * rate), bars=24,
                rate=rate, report={"source_s": list(100 + lines - first)})
    moved, by, what = two_tempo.on_the_kick(song)
    assert what == "kick" and by == pytest.approx(0.025, abs=0.004)
    intro = groove_loop.render_loop(moved.mix, moved, 0, 4, 8)           # eight bars of the song's opening
    file = np.concatenate((intro, moved.mix[moved.at(0) :]))[:, 0]
    for k in range(1, 12 * 4):                                           # the intro's kicks and the song's after it
        at = int(round(k * beat * rate))
        piece = np.abs(file[at - 2 * n : at + 2 * n])
        loud = np.flatnonzero(piece > 0.5 * piece.max())
        assert abs((loud[0] + loud[-1]) / 2 - 2 * n - n / 2) < 0.006 * rate, k
