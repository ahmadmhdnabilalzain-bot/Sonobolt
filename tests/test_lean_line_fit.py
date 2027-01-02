"""The straight line's tempo, and the places where the recording was cut, are read off the played hits (DJAI-538, 662)."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import line_fit

BEAT, BEATS = 60.0 / 73.0, 448                      # a machine's tempo, five and a half minutes
OFF = 1.00012                                        # the line a hundredth of a per cent slow, as a fold reads it


def song(seed=0, late=lambda k: 0.0 * k, upto=BEATS):
    """A hit on every beat (2 ms of jitter, ``late(beat)`` s after its place) and two loose ones between the beats."""
    rng = np.random.default_rng(seed)
    k = np.arange(upto, dtype=float)
    on = 1.0 + k * BEAT + late(k) + 0.002 * rng.standard_normal(len(k))
    loose = 1.0 + (rng.integers(0, upto, 2 * upto) + rng.uniform(0.2, 0.8, 2 * upto)) * BEAT
    times = np.concatenate([on, loose])
    order = np.argsort(times)
    return times[order], np.concatenate([np.ones(len(on)), 0.9 * np.ones(len(loose))])[order]


def line(beat=BEAT * OFF, place_at=BEATS // 2):
    """The grid a coarse tempo lays: on the hits in the middle of the song, running off towards both ends."""
    return 1.0 + place_at * BEAT + (np.arange(BEATS) - place_at) * beat


def place(found, times_s):
    """Where the fitted grid, with its cuts, puts the beat that lies at ``times_s`` of the straight line."""
    beats, cuts = found
    if cuts is None:
        return times_s
    at, late = cuts
    return times_s + np.interp(times_s, at, late) * (beats[1] - beats[0])


def misses(found, late=lambda k: 0.0 * k):
    """Largest less smallest distance of the song's beats from the fitted grid, away from a cut's own beats."""
    beats, _ = found
    k = np.arange(8, BEATS - 8)
    gap = (1.0 + k * BEAT + late(k.astype(float))) - place(found, beats[k])
    return float(np.percentile(gap, 97) - np.percentile(gap, 3))


def test_the_tempo_comes_from_the_hits_and_the_line_keeps_its_place_in_the_middle():
    found = line_fit.fitted([song()], line())
    beats, cuts = found
    beat = np.diff(beats)
    assert np.ptp(beat) < 1e-9 and cuts is None                                   # one straight line, no cut
    assert abs(beat[0] / BEAT - 1.0) * BEATS * BEAT < 0.002                        # under 2 ms over the song
    assert abs(beats[BEATS // 2] - line()[BEATS // 2]) < 0.002


@pytest.mark.parametrize("step", [-0.019, 0.027])
def test_a_recording_cut_and_joined_apart_gets_a_step_there_and_keeps_its_tempo(step):
    def late(k):
        return np.where(k >= 288, step, 0.0)

    found = line_fit.fitted([song(late=late)], line(BEAT))
    beats, cuts = found
    assert abs(np.diff(beats)[0] / BEAT - 1.0) * BEATS * BEAT < 0.003
    assert misses(found, late) < 0.005
    at, moved = cuts
    turn = at[np.flatnonzero(np.diff(moved))[0]]
    assert abs(turn - (1.0 + 288 * BEAT)) <= 4 * BEAT                             # at the cut, not spread over sections


def test_a_wrong_tempo_and_two_cuts_are_both_read():
    def late(k):
        return np.where(k >= 320, -0.012, np.where(k >= 128, 0.015, 0.0))

    found = line_fit.fitted([song(late=late)], line())
    assert misses(found, late) < 0.006


def test_where_the_kick_cannot_be_read_the_part_that_reads_best_is_used():
    loose = np.sort(np.random.default_rng(3).uniform(1.0, 1.0 + BEATS * BEAT, 1500))
    found = line_fit.fitted([(loose, np.ones(len(loose))), song()], line())
    assert found is not None and misses(found) < 0.004


def test_a_step_the_kick_does_not_take_is_no_cut():
    def late(k):
        return np.where(k >= 288, -0.019, 0.0)                     # another layer comes early from there on

    found = line_fit.fitted([song(), song(1, late)], line())          # the kick first, and it stays
    beats, cuts = found
    assert cuts is None and misses(found) < 0.004


def test_a_line_that_is_already_right_is_left_alone():
    assert line_fit.fitted([song()], line(BEAT)) is None


def test_a_player_who_wanders_is_not_taken_for_a_machine():
    def late(k):
        return 0.020 * np.sin(2 * np.pi * k / 160)

    assert line_fit.fitted([song(late=late)], line()) is None


def test_hits_in_too_little_of_the_song_say_nothing():
    assert line_fit.fitted([song(upto=BEATS // 4)], line()) is None
    assert line_fit.fitted([(np.zeros(0), np.zeros(0))], line()) is None
    assert line_fit.fitted([], line()) is None


@pytest.mark.parametrize("seed", [1, 2])
def test_loose_playing_with_no_tempo_in_it_says_nothing(seed):
    rng = np.random.default_rng(seed)
    times = np.sort(rng.uniform(1.0, 1.0 + BEATS * BEAT, 1200))
    assert line_fit.fitted([(times, np.ones(len(times)))], line()) is None


def _stub_builds(monkeypatch, fitted):
    """``remake_mended`` with every reading stubbed: a steady song whose line map is the only first candidate."""
    from types import SimpleNamespace

    from djai.lean import bar_mend
    asked = []

    def remake(mix, stems, beats, downs, rate, **kwargs):
        asked.append((np.asarray(beats, float).tolist(), np.asarray(downs, float).tolist(), kwargs["one_line"],
                      kwargs["nudges"], kwargs.get("splice")))
        return SimpleNamespace(bpm=120.0, rate=100, beat0=0, bars=1, stems={"drums": np.zeros((100, 2))},
                               report={"source_s": [0.0, 0.5], "reasons": [], "confidence": "high"})

    monkeypatch.setattr(bar_mend, "remake", remake)
    monkeypatch.setattr(bar_mend, "checked", lambda song, track=None: [])
    monkeypatch.setattr(bar_mend, "summary", lambda v, n: {"off": [], "disputed": [], "not_judged": [], "verdict": "ok"})
    monkeypatch.setattr(bar_mend, "steadied", lambda *a: (np.arange(8.0), np.arange(8.0)[1::4],
                        {"used": True, "steady": True, "score": 2.0, "bpm": 120.0, "tracked_bpm": 120.0}))
    monkeypatch.setattr(bar_mend.two_tempo, "plan", lambda *a: None)
    monkeypatch.setattr(bar_mend.line_fit, "heard", lambda stems, rate: [])
    monkeypatch.setattr(bar_mend.line_fit, "fitted", lambda parts, beats: fitted)
    monkeypatch.setattr(bar_mend, "_drift", lambda song: 0.0)
    monkeypatch.setattr(bar_mend, "damage", lambda *a: (0, 0))
    monkeypatch.setattr(bar_mend, "eased_start", lambda *a: None)
    monkeypatch.setattr(bar_mend.quantise, "read", lambda *a: SimpleNamespace(p95_ms=0.0, missed_bars=()))
    monkeypatch.setattr(bar_mend.pulse, "score_at", lambda *a: 2.0)
    monkeypatch.setattr(bar_mend.pulse, "same_tempo", lambda *a: True)
    monkeypatch.setattr(bar_mend.half_beat, "read", lambda *a: SimpleNamespace(verdict="on", leans={}))
    monkeypatch.setattr(bar_mend.beat_one, "read", lambda *a: SimpleNamespace(shift=0, margin=0.3, known=True, first_choices={}))
    return bar_mend, asked


def test_the_fitted_line_is_the_first_map_a_retry_builds_and_the_first_build_is_as_before(monkeypatch):
    cuts = np.array([-1e9, 3.0, 3.5, 1e9]), np.array([0.0, 0.0, 0.04, 0.04])
    bar_mend, asked = _stub_builds(monkeypatch, (np.arange(8.0) * 1.001, cuts))
    others: list = []
    song = bar_mend.remake_mended(None, {"drums": None}, [], [], 100, others=others)
    assert len(asked) == 1 and song.report["pulse"]["map"] == "line"          # nothing more is built for a song with no fault
    assert others[0][0] == "fitted"
    again = others[0][1]()
    assert again.report["pulse"]["map"] == "fitted"
    assert not asked[0][4]                                                     # the first build: no splice asked
    beats, downs, one_line, nudges, splice = asked[-1]
    assert splice                                                             # the cut is cut again, not stretched over
    assert beats == (np.arange(8.0) * 1.001).tolist() and downs == (np.arange(8.0) * 1.001)[1::4].tolist() and one_line
    assert nudges == (cuts,)
    told = again.report["fitted_line"]                    # the report says what the map did: the tempo, and where it steps
    assert told["bpm"] == round(60.0 / 1.001, 4) and told["cuts"] == [[3.5, 40.0]]


def test_where_the_hits_do_not_ask_for_another_line_none_is_offered(monkeypatch):
    bar_mend, asked = _stub_builds(monkeypatch, None)
    others: list = []
    bar_mend.remake_mended(None, {"drums": None}, [], [], 100, others=others)
    assert "fitted" not in [name for name, _ in others] and len(asked) == 1


def test_the_parts_are_heard_kick_first_and_the_kick_is_the_drums_low_end():
    rate = 44100
    t = np.arange(8 * rate) / rate
    thump = np.sin(2 * np.pi * 60 * t[:4410]) * np.exp(-t[:4410] / 0.03)
    hiss = np.random.default_rng(0).standard_normal(2205) * np.exp(-t[:2205] / 0.01)
    drums = np.zeros((len(t), 2), np.float32)
    for k in range(16):
        drums[k * 22050:k * 22050 + 4410] += thump[:, None].astype(np.float32)
        drums[k * 22050 + 11025:k * 22050 + 13230] += 0.5 * hiss[:, None].astype(np.float32)
    parts = line_fit.heard({"drums": drums, "other": drums, "vocals": drums}, rate)
    assert len(parts) == 3                                            # the kick, the drums, the other notes: no voice

    def at(part, when):
        times, strengths = part
        return strengths[np.abs(times - when) < 0.03].max(initial=0.0)

    for k in range(1, 16):
        assert at(parts[0], k * 0.5) > 1.5 * at(parts[0], k * 0.5 + 0.25)           # the kick: the thumps
        assert at(parts[1], k * 0.5) < at(parts[1], k * 0.5 + 0.25)                 # the whole drums: the hiss is louder
