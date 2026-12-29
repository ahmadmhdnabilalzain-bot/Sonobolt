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


def test_an_unclean_second_part_is_suspected_never_built_on_its_tempo_alone():
    spans = np.concatenate([np.full(160, 60 / 110.0), np.full(192, 60 / 127.0)])
    for k in (200, 260, 320):                             # stretches where the tracker counts 10 % slow
        spans[k : k + 8] *= 1.1
    beats = np.concatenate([[0.0], np.cumsum(spans)])
    found = two_tempo.find(beats, beats[::4])
    assert found is not None and not found.sure and abs(found.bpm - 110) < 0.5


def test_a_run_of_half_length_beats_near_the_end_does_not_hide_the_jump():
    spans = np.concatenate([np.full(160, 60 / 110.0), np.full(192, 60 / 127.0)])
    spans[320:325] /= 2                                   # a tracker doubling over a quiet stretch
    beats = np.concatenate([[0.0], np.cumsum(spans)])
    found = two_tempo.find(beats, beats[::4])
    assert found is not None and found.sure and abs(found.at_s - 160 * 60 / 110) < 2 and abs(found.then_bpm - 127) < 0.5


def test_uneven_beats_right_after_the_change_do_not_move_the_cut_a_bar_late():
    spans = np.concatenate([np.full(160, 60 / 110.0), np.full(192, 60 / 127.0)])
    spans[161], spans[163] = 0.58, 0.62                   # two odd readings just after the change
    beats = np.concatenate([[0.0], np.cumsum(spans)])
    found = two_tempo.find(beats, beats[::4])
    assert found is not None and abs(found.at_s - 160 * 60 / 110) < 0.1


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
        assert kwargs["split"] is False and kwargs["keep_source"]             # a part is never cut again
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


def test_an_ending_at_its_own_tempo_is_heard_from_the_hits_without_a_tracker():
    found = two_tempo.heard(hits((180, 122.5), (50, 142.8)), 8000, None, np.zeros(0))
    assert found is not None and abs(found.at_s - 180) < 4 and abs(found.bpm - 122.5) < 0.3 and abs(found.then_bpm - 142.8) < 0.5
    assert two_tempo.heard(hits((230, 122.5)), 8000, None, np.zeros(0)) is None


def test_an_ordered_new_phase_cuts_at_the_named_bar_and_keeps_the_tempo():
    source = 0.5 * np.arange(400)
    one = Built(np.zeros(1), {}, 120.0, 0, 100, RATE, {"source_s": list(source)})
    change = two_tempo.at_bar(one, 41)
    assert change.ordered and change.at_s == source[160] and change.bpm == change.then_bpm == 120.0
    for bar in (1, 95):
        with pytest.raises(ValueError, match="new_phase"):
            two_tempo.at_bar(one, bar)


def test_the_seam_is_found_near_the_ordered_bar():
    hz, bpm = 200.0, 120.0                                   # a beat is 100 frames, a bar 400
    curve = np.zeros(400 * 64)
    for beat in range(4 * 64):
        late = 30 if beat >= 4 * 40 else 0                   # from bar 41 the hits sit 0.3 beat later
        curve[beat * 100 + late] = 1.0
    for ordered in (39, 41, 43):
        assert two_tempo.seam(curve, hz, 0.0, bpm, ordered) == 41
    assert two_tempo.seam(curve, hz, 0.0, bpm, 20) == 20     # nothing changes there: the order stands


def test_after_an_ordered_phase_the_second_part_keeps_the_first_parts_tempo():
    asked = []

    def build(mix, stems, beats_s, downs_s, rate, **kwargs):
        asked.append(kwargs.get("tempo"))
        return Built(mix.copy(), {k: v.copy() for k, v in stems.items()}, 105.0 if not asked[:-1] else kwargs.get("tempo") or 104.0,
                     0, int(len(mix) / rate * 105 / 240), rate,
                     {"source_s": list(np.arange(0, len(mix) / rate, 60 / 105)), "reasons": [], "confidence": "high",
                      "bar_check": {"verdict": "ok"}})

    mix = np.zeros(200 * RATE, dtype=np.float32)
    beats = np.arange(0, 200, 60 / 104.5)
    change = two_tempo.Change(60 * 240 / 105, 105.0, 105.0, ordered=True)
    song = two_tempo.make(build, mix, {"drums": mix}, beats, beats[::4], RATE, change)
    assert asked == [None, 105.0] and song.report["new_phase"]["bpm"] == 105.0


def test_a_trackers_change_that_the_hits_do_not_keep_is_dropped():
    steady = hits((230, 122.5))
    jumped = hits((180, 122.5), (50, 142.8))
    claimed = two_tempo.Change(180.0, 122.5, 142.8)
    assert two_tempo.confirmed(claimed, steady, 8000) is None
    assert two_tempo.confirmed(claimed, jumped, 8000) == claimed
    assert two_tempo.confirmed(None, steady, 8000) is None
