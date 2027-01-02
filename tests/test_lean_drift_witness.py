"""A second reading of the song's drift where the drum windows fail it or cannot read it: the single attacks, the kick first
(DJAI-538, 662). Made-up drums and notes with known hit times; no recordings."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
import test_lean_grid_view
from test_lean_grid_view import BARS, BEAT1, BPM, R, T, _drums, _hit

from djai.lean import drift_witness, file_check, grid_view, groove_build


def late(bar):                      # bars 17 to 32 come 13 ms early
    return -13.0 if 16 <= bar < 32 else 0.0


def _song(drums, **parts):
    two = lambda x: np.stack([x, x], 1).astype(np.float32)          # noqa: E731
    silent = np.zeros_like(drums)
    stems = {"drums": two(drums), **{name: two(parts.get(name, silent)) for name in ("bass", "other", "vocals")}}
    return SimpleNamespace(report={}, stems=stems, rate=R, bpm=BPM, beat0=int(BEAT1 * R))


def _notes(shift=lambda bar: 0.0, every=1):
    """A low note on every ``every``-th beat."""
    x = np.zeros(int((BEAT1 + BARS * 4 * T + 0.5) * R), np.float32)
    t = np.arange(int(0.2 * R)) / R
    note = (np.sin(2 * np.pi * 90 * t) * np.minimum(t / 0.002, 1) * np.exp(-t / 0.05)).astype(np.float32)
    for beat in range(0, BARS * 4, every):
        _hit(x, BEAT1 + beat * T + shift(beat // 4) / 1000, note)
    return x


def _plain(song):
    """The drum windows alone, as the build read them before."""
    view = grid_view.measure(song.stems["drums"], bpm=BPM, beat1_s=song.beat0 / R, intro_bars=0, drums=song.stems["drums"], rate=R)
    return next(c for c in grid_view.verdict(view) if c.name == "grid_drift")


def _one_kick_a_bar(hats_shift):
    return _drums(kick_beats=(0,), hats=False, voice=False) + _drums(shift=hats_shift, kick_beats=(), voice=False, seed=1)


def test_hats_that_come_early_over_a_steady_kick_are_said_and_are_no_fault():
    song = _song(_one_kick_a_bar(late))
    assert _plain(song).judged and not _plain(song).passed                       # the drum windows read the hats
    check = groove_build.song_drift(song)
    assert check.passed and check.judged and check.value <= grid_view.DRUMS_DRIFT_LIMIT_MS
    assert "hats early over a steady kick" in check.why and "bars 17-32" in check.why          # said, never hidden


def test_a_kick_that_moves_stays_a_fault():
    song = _song(_drums(shift=late, voice=False))
    check = groove_build.song_drift(song)
    assert check.judged and not check.passed and check.value > 10


def test_without_drums_the_notes_are_read_and_a_move_of_theirs_is_a_fault():
    nothing = _notes() * 0
    moved = groove_build.song_drift(_song(nothing, bass=_notes(late)))
    assert moved.judged and not moved.passed and 11 < moved.value < 15 and "bass" in moved.why
    still = groove_build.song_drift(_song(nothing, bass=_notes()))
    assert still.judged and still.passed and "bass" in still.why


def test_nothing_readable_is_not_read_and_holds_the_song():
    nothing = _notes() * 0
    check = groove_build.song_drift(_song(nothing))
    assert not check.judged and check.value is None and "needed" in check.why


def _windows(offsets):
    return [{"bar": 1 + 8 * i, "bars": 16, "offset_ms": v} for i, v in enumerate(offsets)]


def _attacks(shift=lambda bar: 0.0):
    times = np.array([BEAT1 + beat * T + shift(beat // 4) / 1000 for beat in range(BARS * 4)])
    return times, np.ones(len(times))


def test_a_window_the_single_attacks_do_not_confirm_is_not_read():
    """One band says a stretch lies 9 ms early where the attacks themselves keep their place: the kick cannot be read."""
    nothing = (np.zeros(0), np.zeros(0))
    found = drift_witness.weigh(_windows([0.0, -9.0, 0.5, 0.0]), 4.5, [("kick", *nothing), ("drums", *_attacks())], BPM, BEAT1)
    assert found.passed and found.value <= 4.5 and "not read" in found.why and "bars 9-24" in found.why


def test_a_window_the_single_attacks_confirm_stays_as_read():
    nothing = (np.zeros(0), np.zeros(0))
    drums = _attacks(lambda bar: -13.0 if 8 <= bar < 24 else 0.0)
    assert drift_witness.weigh(_windows([0.0, -13.0, -6.0, 0.0]), 4.5, [("kick", *nothing), ("drums", *drums)], BPM, BEAT1) is None


def test_a_kick_that_moves_is_a_fault_even_where_it_cannot_be_read_in_every_stretch():
    """On a real song the map bent the kick to follow the hats; the kick was silent in one stretch and the drums' own
    attacks, mostly hats, lay flat."""
    times, strengths = _attacks(lambda bar: 20.0 if bar >= 24 else 0.0)
    there = (times < BEAT1 + 8 * 4 * T - 0.1) | (times >= BEAT1 + 24 * 4 * T - 0.1)           # no kick in bars 9 to 24
    found = drift_witness.weigh(_windows([-4.0, 5.0, 0.0, 0.0]), 4.5,
                                [("kick", times[there], strengths[there]), ("drums", *_attacks())], BPM, BEAT1)
    assert not found.passed and 18 < found.value < 22 and "kick moves" in found.why


def test_stretches_are_not_dropped_over_drum_attacks_that_move():
    nothing = (np.zeros(0), np.zeros(0))
    drums = _attacks(lambda bar: 12.0 if bar >= 32 else 0.0)                         # they move, though not where it fails
    assert drift_witness.weigh(_windows([0.0, -9.0, 0.5, 0.0]), 4.5, [("kick", *nothing), ("drums", *drums)], BPM, BEAT1) is None


def test_unreadable_stretches_ask_the_kick_then_the_bass_then_the_melody_before_the_drum_hits():
    nothing = (np.zeros(0), np.zeros(0))
    loose_drums = _attacks(lambda bar: 12.0 if bar % 16 < 8 else 0.0)                # hats about; the melody keeps its place
    found = drift_witness.weigh(_windows([None, None, None, None]), 4.5,
                                [("kick", *nothing), ("drums", *loose_drums), ("bass", *nothing), ("other", *_attacks())], BPM, BEAT1)
    assert found.passed and "melody" in found.why


def _kick_and_hats(kick_shift=lambda bar: 0.0):
    """One kick a bar under hats that keep the grid: the drum stretches read the hats."""
    return _drums(shift=kick_shift, kick_beats=(0,), hats=False, voice=False) + _drums(kick_beats=(), voice=False, seed=1)


def test_a_kick_that_moves_under_passing_stretches_is_a_fault():
    song = _song(_kick_and_hats(late))
    assert _plain(song).judged and _plain(song).passed                      # the hats hold the stretches
    check = groove_build.song_drift(song)
    assert check.judged and not check.passed and 11 < check.value < 15 and "kick moves" in check.why and "bars" in check.why


def test_a_steady_kick_under_passing_stretches_is_one_more_ok():
    song = _song(_kick_and_hats())
    plain = _plain(song)
    check = groove_build.song_drift(song)
    assert check.passed and check.value == plain.value and "kick keeps its place" in check.why


def test_where_there_is_no_kick_the_passing_line_stays_as_it_was():
    song = _song(_drums(kick_beats=(), voice=False, seed=1))
    check = groove_build.song_drift(song)
    assert check.passed and "kick" not in check.why


def test_a_kick_whose_hits_are_scattered_overrules_nothing_and_the_line_says_why():
    """Hits 6 to 14 ms apart inside one stretch cannot judge 4.5 ms: the drum part's own attacks are asked instead."""
    rng = np.random.default_rng(5)
    times, strengths = _attacks(lambda bar: 10.0 if bar >= 24 else 0.0)
    scattered = times + rng.normal(0, 0.014, len(times))                   # half of them over 9 ms from their middle
    found = drift_witness.weigh(_windows([-4.0, 5.0, 0.0, 0.0]), 4.5, [("kick", scattered, strengths), ("drums", *_attacks())], BPM, BEAT1)
    assert found.passed and "not read" in found.why and "scattered" in found.why


def test_a_tight_kick_is_still_judged_at_its_own_spread():
    rng = np.random.default_rng(5)
    times, strengths = _attacks(lambda bar: 20.0 if bar >= 24 else 0.0)
    tight = times + rng.normal(0, 0.005, len(times))                       # half of them within 3.4 ms of their middle
    found = drift_witness.weigh(_windows([-4.0, 5.0, 0.0, 0.0]), 4.5, [("kick", tight, strengths), ("drums", *_attacks())], BPM, BEAT1)
    assert not found.passed and "kick moves" in found.why


# The recording against our render (the lead's rule): what the render adds is the fault, what the record has is a remark.
# The map here is one resampling that changes nothing: a beat's second in the recording is its second in the song.
ONE_RATIO = [BEAT1 + beat * T for beat in range(BARS * 4)]
# what a build keeps of its map: [second of the song, second of the recording] of every bar line, and not every beat
AS_KEPT = [[BEAT1 + bar * 4 * T, BEAT1 + bar * 4 * T] for bar in range(BARS)]


def _shifted(by, first=16, last=32):
    return lambda bar: by if first <= bar < last else 0.0


def _kept(made):
    """``AS_KEPT`` for a made song of any length."""
    bars = int(round((len(made) / R - BEAT1 - 0.5) / (4 * T)))
    return [[BEAT1 + bar * 4 * T, BEAT1 + bar * 4 * T] for bar in range(bars)]


def _against(made, record):
    """``song_drift`` of the drums ``made``, told what the recording's drums do."""
    song = _song(made)
    song.report["source_map"] = _kept(made)
    return groove_build.song_drift(song, record=np.stack([record, record], 1).astype(np.float32))


@pytest.fixture
def long_song(monkeypatch):
    """64 bars, 7 stretches: the comparison with the recording asks for 5 in common."""
    monkeypatch.setattr(test_lean_grid_view, "BARS", 64)
    return 64


def test_the_kick_has_its_own_limit_from_what_is_heard():
    assert drift_witness.KICK_LIMIT_MS == 2.5 / 100 * 60000 / 130 - 2.45        # 11.5 ms heard, less the reading's noise
    assert groove_build.song_drift(_song(_drums(shift=_shifted(7.0), voice=False))).passed
    over = groove_build.song_drift(_song(_drums(shift=_shifted(12.0), voice=False)))
    assert not over.passed and over.limit == drift_witness.KICK_LIMIT_MS


def test_a_recording_with_its_own_five_ms_passes_and_is_said():
    drums = _drums(shift=_shifted(5.0), voice=False)
    check = _against(drums, drums)
    assert check.passed and "as in the recording" in check.why


def test_the_recordings_own_move_over_the_limit_is_a_remark():
    drums = _drums(shift=_shifted(13.0), voice=False)
    check = _against(drums, drums)
    assert check.judged and check.passed and "kick moves" in check.why and "as in the recording" in check.why
    assert check.value <= 1.0                                                    # what the render added


def test_a_bend_the_render_adds_is_a_fault(long_song):
    check = _against(_drums(shift=late, voice=False), _drums(voice=False))
    assert check.judged and not check.passed and 11 < check.value < 15 and "the untouched recording 0" in check.why


def test_a_wrong_tempo_of_ours_is_not_the_recordings(long_song):
    slide = lambda bar: 30.0 * bar / long_song                                   # noqa: E731
    check = _against(_drums(shift=slide, voice=False), _drums(voice=False))
    assert check.judged and not check.passed and "the untouched recording 0" in check.why


def test_hats_that_lead_the_kick_in_the_recording_are_said_with_how_far_and_from_where():
    drums = _one_kick_a_bar(_shifted(-13.0, 16, BARS))
    check = _against(drums, drums)
    assert check.passed and "hats early over a steady kick" in check.why
    assert "From the stretch at bar 17 on they lead it by 13 ms more than before, as in the recording" in check.why


def test_a_kick_the_render_moves_under_steady_hats_is_a_fault(long_song):
    check = _against(_kick_and_hats(late), _kick_and_hats())
    assert check.judged and not check.passed and "kick moves" in check.why and "the untouched recording 0" in check.why


def test_the_record_reading_says_what_the_map_adds_in_every_stretch():
    kicks = _attacks()
    plain = drift_witness.record_places(kicks, ONE_RATIO, BPM, _windows([0.0] * 4))
    assert max(plain.added) - min(plain.added) < 0.5
    bent = [t + (0.013 if 16 * 4 <= k < 32 * 4 else 0.0) for k, t in enumerate(ONE_RATIO)]       # the map reads 13 ms later there
    found = drift_witness.record_places(kicks, bent, BPM, _windows([0.0] * 4))
    assert 11 < max(found.added) - min(found.added) < 14


def _silent_kick_bars_9_to_24(added):
    """Kick steady, but silent in bars 9 to 24, where the drum part and its stretch move."""
    times, strengths = _attacks()
    there = (times < BEAT1 + 8 * 4 * T - 0.1) | (times >= BEAT1 + 24 * 4 * T - 0.1)
    drums = _attacks(lambda bar: 12.0 if 8 <= bar < 24 else 0.0)
    recorded = drift_witness.Recording([0.0, None, 0.0, 0.0], added)
    return drift_witness.weigh(_windows([0.0, 12.0, 0.0, 0.0]), 4.5, [("kick", times[there], strengths[there]), ("drums", *drums)],
                               BPM, BEAT1, recorded)


def test_where_the_kick_is_silent_and_the_render_adds_nothing_the_kick_still_decides():
    found = _silent_kick_bars_9_to_24([0.0, 0.0, 0.0, 0.0])
    assert found.passed and "the render adds nothing" in found.why


def test_where_the_kick_is_silent_and_the_render_bends_there_it_does_not():
    assert _silent_kick_bars_9_to_24([0.0, 12.0, 0.0, 0.0]) is None


# The rule (2 January 2027): a fault only where the file reads more than 2.0 ms worse than the untouched recording does
# through the same map, both read on the stretches both can time, 5 at least.
def _drag(bar):                     # a player who drags 13 ms from bar 41 to bar 56: over the kick's limit, under 15
    return 13.0 if 40 <= bar < 56 else 0.0


def test_a_loose_player_alone_is_no_fault_and_the_line_says_both_figures(long_song):
    drums = _drums(shift=_drag, voice=False)
    check = _against(drums, drums)
    assert check.judged and check.passed and check.value <= check.limit
    assert "kick moves 13 ms" in check.why and "the players' own, 13 ms" in check.why


def test_a_kick_the_first_comparison_cannot_read_is_compared_alike(long_song, monkeypatch):
    """The kick's own reading of the recording can fail where the file's does not: both are then read the same way."""
    monkeypatch.setattr(drift_witness, "record_places", lambda *a, **k: None)
    drums = _drums(shift=_drag, voice=False)
    check = _against(drums, drums)
    assert check.judged and check.passed and check.value <= check.limit
    assert "the file moves 13" in check.why and "the untouched recording 13" in check.why and "the players' own, 13 ms" in check.why


def test_a_true_ten_ms_slip_of_ours_is_a_fault_beside_a_loose_player(monkeypatch):
    """The slip falls where the player is on the grid, so the file's whole spread is no wider than the recording's."""
    monkeypatch.setattr(test_lean_grid_view, "BARS", 96)          # a stretch that straddles a step is not timed
    slipped = lambda bar: _drag(bar) + (10.0 if bar < 16 else 0.0)              # noqa: E731
    check = _against(_drums(shift=slipped, voice=False), _drums(shift=_drag, voice=False))
    assert check.judged and not check.passed and 9 < check.value < 11 and "where the recording holds its place" in check.why


def test_fewer_than_five_stretches_in_common_is_not_known():
    check = _against(_drums(shift=late, voice=False), _drums(voice=False))          # 40 bars: 4 stretches
    assert not check.judged and not check.passed and check.value is None and "5 needed" in check.why


def test_the_rule_on_made_readings():
    said = drift_witness.against_record
    calm = said([9.0, 12, 12, None, 13, 11, 10, 9], [9.0, 14, None, 9, 14, 9, 9, 10], 4.5)
    assert calm.passed and "6 stretches" in calm.why                          # the file no wider than the recording
    worse = said([0.0, 0.0, 0.0, 0.0, 12.0], [0.0, 2.0, 0.0, 2.0, 5.0], 4.5)
    assert not worse.passed and worse.value == 12.0 and worse.limit == 5.0 + drift_witness.WORSE_MS
    under = said([0.0, 0.0, 0.0, 0.0, 4.0], [0.0, 0.0, 0.0, 0.0, 1.0], 4.5)
    assert under.passed                                                       # within the limit on what both read
    # what the recording has itself is a remark only up to the sheet's limit for a whole song
    wide = said([0.0, 0.0, 0.0, 8.0, 16.0, 16.0], [0.0, 0.0, 0.0, 8.0, 16.0, 16.0], 4.5)
    assert not wide.passed and wide.value == 16.0 and wide.limit == file_check.DRIFT_LIMIT_MS and "the players' own" in wide.why
    few = said([0.0, 30.0, None, None, 0.0, 0.0], [0.0, 0.0, 0.0, 0.0, None, 0.0], 4.5)
    assert few.passed is None and "3 of the same stretches" in few.why
    # a map that takes out most of a recording's wander moves every stretch against it, and is no fault for that
    straightened = said([0.0, 2.0, 4.0, 6.0, 8.0, 8.0], [0.0, 6.0, 12.0, 18.0, 24.0, 30.0], 4.5)
    assert straightened.passed
    # but a step of ours where the recording holds its place is one, also beside a recording that wanders more elsewhere
    stepped = said([0.0, 0.0, 11.0, 11.0, 12.0, 14.0], [0.0, 1.0, 0.0, 1.0, 12.0, 24.0], 4.5)
    assert not stepped.passed and stepped.value == 11.0 and stepped.limit == 4.5 and "where the recording holds its place" in stepped.why


# Which reading decides (2 January 2027). The line asks whether our beat moves: a kick that failed answers for itself,
# then the drum reading timed in the most stretches (5 at least), and only without one the bass, then the melody.
def _pair(ours_ms, its_ms, n, of=14):
    """A reading timed in ``n`` of ``of`` stretches on both sides, whose file moves ``ours_ms`` and recording ``its_ms``."""
    line = lambda spread: [spread * i / (n - 1) for i in range(n)] + [None] * (of - n)          # noqa: E731
    return line(ours_ms), line(its_ms)


def test_the_drum_reading_timed_in_the_most_stretches_decides_and_can_fault():
    found = drift_witness.decide({"stretches": _pair(9.9, 12.0, 5), "drums": _pair(18.4, 18.3, 14)}, "stretches")
    assert not found.passed and found.value == 18.4 and found.limit == file_check.DRIFT_LIMIT_MS and found.source == "drums"
    assert found.why.startswith("By the drum hits") and "drum stretches 9.9 / 12.0 ms in 5" in found.why


def test_the_fuller_drum_reading_can_settle_what_the_failing_one_cannot():
    found = drift_witness.decide({"stretches": _pair(6.9, 3.5, 4), "drums": _pair(4.8, 4.9, 11)}, "stretches")
    assert found.passed and found.source == "drums" and "drum stretches 6.9 / 3.5 ms in 4" in found.why


def test_the_drums_decide_over_a_melody_timed_in_more_places_and_over_the_part_that_failed():
    read = {"stretches": _pair(2.0, 6.0, 11, 26), "drums": _pair(9.0, 11.1, 10, 26), "bass": _pair(9.0, 1.0, 9, 26),
            "other": _pair(7.5, 4.4, 26, 26)}
    found = drift_witness.decide(read, "bass")
    assert found.passed and found.source == "stretches" and "melody 7.5 / 4.4 ms in 26" in found.why


def test_without_a_drum_reading_of_five_stretches_the_bass_answers_and_then_the_melody():
    drums = {"stretches": _pair(1.0, 1.0, 4), "drums": _pair(1.0, 1.0, 3)}
    found = drift_witness.decide({**drums, "bass": _pair(8.0, 1.0, 8), "other": _pair(1.0, 1.0, 12)}, "other")
    assert not found.passed and found.source == "bass"
    found = drift_witness.decide({**drums, "bass": _pair(8.0, 1.0, 4), "other": _pair(1.0, 1.0, 12)}, "bass")
    assert found.passed and found.source == "other"


def test_a_kick_that_failed_is_judged_by_the_kick_and_not_by_the_hats():
    found = drift_witness.decide({"kick": _pair(16.3, 16.2, 5), "drums": _pair(0.9, 0.9, 10)}, "kick")
    assert not found.passed and found.source == "kick" and "drum hits 0.9 / 0.9 ms in 10" in found.why


def test_between_drum_readings_timed_alike_the_failing_one_decides():
    found = drift_witness.decide({"stretches": _pair(0.5, 0.5, 9), "drums": _pair(8.0, 1.0, 9)}, "drums")
    assert not found.passed and found.source == "drums"


def test_where_no_reading_has_five_stretches_in_common_it_is_not_known():
    found = drift_witness.decide({"stretches": _pair(9.0, 9.0, 4), "drums": _pair(9.0, 9.0, 3)}, "stretches")
    assert found.passed is None and "needed" in found.why


def test_a_failing_drum_stretch_reading_is_compared_by_the_fullest_drum_reading(long_song, monkeypatch):
    monkeypatch.setattr(drift_witness, "weigh", lambda *a, **k: None)          # the stretches' own reading stands
    check = _against(_drums(shift=late, voice=False), _drums(voice=False))
    assert check.judged and not check.passed and check.why.count("Also read") == 1 and "By the drum" in check.why


def test_the_recording_is_read_on_its_own_line_and_said_in_the_songs_time(long_song):
    """The map is one resampling: the recording runs 1 % longer and starts half a second later than the song."""
    first, ratio = 0.5, 1.01
    made = _drums(shift=_drag, voice=False)
    at = np.arange(int((first + ratio * len(made) / R) * R))
    record = np.interp((at / R - first) / ratio, np.arange(len(made)) / R, made, left=0).astype(np.float32)
    kept = [[s, first + ratio * s] for s, _ in _kept(made)]
    windows = grid_view.measure(made, bpm=BPM, beat1_s=BEAT1, intro_bars=0, drums=made, rate=R)["windows"]
    got = drift_witness.record_readings({"drums": record}, R, kept, BPM, BEAT1, len(made) / R, windows, "kick")
    ours = drift_witness.readings({"drums": made}, R, BPM, BEAT1, windows, "kick")
    assert len(got) == len(windows) and [v is None for v in got] == [v is None for v in ours] and sum(v is not None for v in got) >= 5
    apart = [a - b for a, b in zip(ours, got) if a is not None]
    assert max(apart) - min(apart) < 1.0
    stretches = drift_witness.record_readings({"drums": record}, R, kept, BPM, BEAT1, len(made) / R, windows, "stretches")
    assert len(stretches) == len(windows) and sum(v is not None for v in stretches) >= 5


def test_the_recordings_own_move_passes_only_up_to_the_sheets_limit_for_a_whole_song(long_song):
    """A DJ lays another record over the file: past ``one_tempo``'s limit a record's own wander is our fault too."""
    drums = _drums(shift=_shifted(20.0, 40, 56), voice=False)
    check = _against(drums, drums)
    assert check.judged and not check.passed and check.limit == file_check.DRIFT_LIMIT_MS
    assert "the untouched recording 20" in check.why and "it needs the fitted map" in check.why


def test_a_wandering_recording_that_the_render_straightens_passes():
    check = _against(_drums(voice=False), _drums(shift=_shifted(20.0, 16, BARS), voice=False))
    assert check.judged and check.passed
