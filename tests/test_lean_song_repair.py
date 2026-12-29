"""Every repair cures the fault it is for and leaves the rest alone (DJAI-660). Made-up sound only."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("librosa")

from djai.lean import file_check, groove_loop, song_repair as fix  # noqa: E402
from djai.lean.groove_types import Groove, Song  # noqa: E402
from djai.lean.tempo_grid import Anchor, TempoGrid  # noqa: E402

RATE, BPM = 44100, 120.0
BAR = 2 * RATE


def _song(bars=40, pad=(), start=0):
    """Kicks on every beat; ``pad``: (first beat, beats, Hz) of steady notes in ``other``."""
    n = start + bars * BAR + RATE
    t = np.arange(int(0.1 * RATE)) / RATE
    kick = 0.5 * np.sin(2 * np.pi * 60 * t) * np.exp(-t * 40)
    drums, other, vocals = np.zeros(n), np.zeros(n), np.zeros(n)
    for beat in range(bars * 4):
        at = start + beat * BAR // 4
        drums[at:at + len(kick)] += kick
    for first, beats, hz in pad:
        a, b = start + int(first * BAR / 4), start + int((first + beats) * BAR / 4)
        s = np.arange(b - a) / RATE
        other[a:b] += 0.1 * np.sin(2 * np.pi * hz * s) * np.clip(s / 0.01, 0, 1) * np.clip((s[-1] - s) / 0.01, 0, 1)
    stems = {k: np.repeat(x.astype(np.float32)[:, None], 2, axis=1) for k, x in (("drums", drums), ("bass", np.zeros(n)), ("other", other), ("vocals", vocals))}
    return Song(mix=sum(stems.values()), stems=stems, bpm=BPM, beat0=start, bars=bars, rate=RATE)


def _groove(song, segments, entry=16):
    layers = {s: groove_loop._assemble([(song.stems[s], song.at(w), n) for w, n, _ in segments], song) for s in ("drums", "bass", "other")}
    return Groove(audio=sum(layers.values()), n_bars=8, entry_bar=entry, source="mix", window_bar=segments[0][0], window_bars=segments[0][1], layers=layers,
                  report={"segments": [list(s) for s in segments]})


# --------------------------------------------------------------------------- the count
@pytest.mark.parametrize("action, beats", fix.COUNT.items())
def test_the_count_moves_and_the_music_does_not(action, beats):
    song = _song(start=int(-beats * BAR / 4) % BAR)                       # counted so many beats too early
    wrong = Song(**{**song.__dict__, "beat0": song.beat0 + int(round(-beats * BAR / 4)) % BAR, "report": {"beat_one": {"shift_beats": int(beats), "known": True, "margin": 0.3,
                                                                                                                 "first_choices": {"bass": int(beats)}}}})
    right = fix.move_count(wrong, beats)
    assert (right.beat0 - song.beat0) % BAR in (0, 1, BAR - 1) and right.mix is wrong.mix and right.report["moved_count"] == beats
    assert 0 <= right.beat0 < BAR and right.at(right.bars) <= len(right.mix)
    if beats >= 1:
        assert right.report["beat_one"]["shift_beats"] == 0 and right.report["beat_one"]["first_choices"] == {"bass": 0}
    else:
        assert not right.report["beat_one"]["known"]                      # what was read by whole beats says nothing of a half


# --------------------------------------------------------------------------- the loop and its joins
def test_a_longer_loop_is_one_with_fewer_joins():
    song = _song()
    groove = _groove(song, [(0, 2, "mix")] * 4)
    ranked = [{"segments": [[4, 2, "mix"]] * 4}, {"segments": [[4, 4, "mix"], [4, 4, "mix"]]}, {"segments": [[8, 4, "mix"], [12, 4, "mix"]]}, {"window_bar": 3}]
    assert fix.longer_loops(ranked, groove) == ranked[1:3]
    assert fix.runs([[8, 4, "mix"], [12, 4, "mix"]]) == [8] and fix.longer_loops(ranked, _groove(song, [(0, 8, "mix")])) == []


def _cut_db(audio_other, song, at):
    """How much of the 440 Hz note is there just after the join, against just before."""
    def tone(x):
        w = np.hanning(len(x)) * np.exp(-2j * np.pi * 440 * np.arange(len(x)) / RATE)
        return abs((x * w).sum())
    x = audio_other[:, 0]
    return 20 * np.log10(tone(x[at + 300:at + 2300]) / tone(x[at - 2300:at - 300]) + 1e-9)


def test_a_cut_note_rings_over_the_join_and_nothing_else_changes():
    song = _song(pad=[(12, 10, 440)])                                     # held from bar 4 into bar 6: a four-bar loop cuts it
    groove = _groove(song, [(0, 4, "mix"), (0, 4, "mix")])
    [(at, end, start)] = fix.joins(song, groove)
    assert (at, end, start) == (4 * BAR, 4 * BAR, 0) and _cut_db(groove.layers["other"], song, at) < -40
    done = fix.ring_over(song, groove)
    assert done.report["ring_over"] == [5] and _cut_db(done.layers["other"], song, at) > -6
    changed = np.flatnonzero(np.abs(done.audio - groove.audio).max(axis=1) > 1e-5)
    assert changed.min() >= at and changed.max() <= at + fix.RING_BEATS * BAR / 4
    assert np.allclose(sum(done.layers.values()), done.audio, atol=1e-5) and np.array_equal(done.layers["drums"], groove.layers["drums"])
    step = np.abs(np.diff(done.layers["other"][at - 200:at + 400, 0])).max()
    assert step < 1.6 * 0.1 * 2 * np.pi * 440 / RATE                      # no click where it goes on


def test_nothing_rings_where_nothing_is_cut():
    song = _song(pad=[(0, 15.5, 440)])
    assert fix.ring_over(song, _groove(song, [(0, 4, "mix"), (0, 4, "mix")])) is None
    assert fix.ring_over(song, _groove(song, [(0, 8, "mix")])) is None


def test_a_click_is_closed_and_the_rest_is_untouched():
    song = _song(pad=[(0, 40, 440)])
    groove = _groove(song, [(0, 8, "mix")])
    assert fix.declick(groove, RATE) is None
    at = int(2.3 * BAR)
    bad = Groove(**{**groove.__dict__, "audio": groove.audio.copy()})
    bad.audio[at] += 0.5
    assert file_check.spike_scores(bad.audio[:, 0].astype(float), RATE).max() > file_check.CLICK_LIMIT
    done = fix.declick(bad, RATE)
    assert file_check.spike_scores(done.audio[:, 0].astype(float), RATE)[RATE // 100:].max() <= file_check.CLICK_LIMIT
    changed = np.flatnonzero(np.abs(done.audio - bad.audio).max(axis=1) > 0)
    assert changed.min() >= at - 100 and changed.max() <= at + 100


def test_a_bar_that_is_too_soft_is_brought_to_the_others_and_only_that_one():
    song = _song(pad=[(0, 40, 440)])
    groove = _groove(song, [(0, 8, "mix")])
    assert fix.even_bars(groove, RATE, song.bar) is None
    soft = {k: v.copy() for k, v in groove.layers.items()}
    for x in soft.values():
        x[:BAR] *= 10 ** (-3.2 / 20)
        x[7 * BAR:] *= 1.5                                                # the last bar may stand out: it leads in
    bad = Groove(**{**groove.__dict__, "layers": soft, "audio": sum(soft.values())})
    done = fix.even_bars(bad, RATE, song.bar)
    assert done.report["evened_db"][0] == pytest.approx(3.2, abs=0.15) and not any(done.report["evened_db"][1:])
    assert np.allclose(done.audio[:BAR - RATE // 20], groove.audio[:BAR - RATE // 20], atol=0.01) and np.array_equal(done.audio[BAR:], bad.audio[BAR:])
    assert np.allclose(sum(done.layers.values()), done.audio, atol=1e-5)


# --------------------------------------------------------------------------- the way out
def test_a_way_out_is_a_phrase_line_nobody_sings_over():
    rate, bar = 8000, 2.0
    grid = TempoGrid((Anchor(0, 0.0, 120.0),))
    rng = np.random.default_rng(3)
    voice = np.zeros(int(48 * bar * rate))
    for a, b in ((8, 23.5), (24, 28.2), (28.6, 31.98), (32, 39)):           # bars: runs over line 28, and ends right on line 32
        voice[int(a * bar * rate):int(b * bar * rate)] = 0.2 * rng.standard_normal(int(b * bar * rate) - int(a * bar * rate))
    ways = fix.ways_out(voice, rate, grid, 8, 48)
    assert ways == [24, 40, 44, 48]                                        # 28 is sung over, 32 ends too near, 36 is in a line
    assert fix.leave(ways, 32, -1) == 24 and fix.leave(ways, 32, 1) == 40 and fix.leave(ways, 48, 1) is None
    over, ago = fix.voice_at(fix.sung(voice, rate), 40 * bar)
    assert not over and ago == pytest.approx(2.0, abs=0.03)
    assert fix.ways_out(np.zeros(rate * 80), rate, grid, 8, 32) == [24, 28, 32]


# --------------------------------------------------------------------------- a soft opening
def _intro(levels, segments, entry=16):
    bar = 400
    audio = np.concatenate([np.full((bar, 2), 0.1 * 10 ** (db / 20), np.float32) for db in levels])
    return Groove(audio, 8, entry, "mix", segments[0][0], segments[0][1], report={"segments": segments, "tier": "o"}), bar


@pytest.mark.parametrize("levels, segments, want", [
    ([-3.2, 0, 0, 0, 0, 0, 0, 0], [[2, 8, "mix"]], [[6, 2, "mix"], [4, 6, "mix"]]),                 # as on a real song: bars 6-7, then 4-9
    ([-3, -3, -3, 0, 0, 0, 0, 0], [[2, 8, "mix"]], None),                                           # half the intro soft: which is the usual bar?
    ([-4, 0, 0, 0, 0, 0, 0, 0], [[8, 8, "lead"]], [[12, 2, "mix"], [10, 6, "lead"]]),
    ([0, -4, 0, 0, 0, 0, 0, 0], [[2, 8, "mix"]], None),                                             # a soft bar inside is no soft opening
    ([-4, 0, 0, 0, -4, 0, 0, 0], [[2, 8, "mix"]], None)])                                           # four later is as soft
def test_a_soft_first_bar_gives_way_to_the_one_four_later(levels, segments, want):
    groove, bar = _intro(levels, segments)
    got = fix.four_later(groove, bar)
    if levels[:3] == [-3, -3, -3]:
        assert got is None or got["segments"][0] == [6, 4, "mix"]
        return
    assert (got and got["segments"]) == want
