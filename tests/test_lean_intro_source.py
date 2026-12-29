"""A finding read at the same spot of the song's own bars, and two checks decided with the song (DJAI-655, 657).
Synthetic songs. Each case has its twin: the same thing done by the build stays a fault."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

pytest.importorskip("librosa")

import intro_songs  # noqa: E402

from djai.lean import (file_check, groove_finish, intro_decide, intro_expect, intro_measured, intro_source,  # noqa: E402
                       intro_trap)
from djai.lean.groove_types import Edit, Groove, Song  # noqa: E402

RATE = intro_songs.RATE
STYLE = replace(intro_songs.JUDGING[2], bpm=100)      # a kick on every beat, beats of whole frames
BEAT = int(round(60 * RATE / STYLE.bpm))
BAR = 4 * BEAT
ENTRY = 12


def _song(change=None, style=STYLE, bars: int = 40) -> Song:
    p = intro_songs.parts(style, bars)
    voice = p["voice"].copy()
    voice[:ENTRY * BAR] = 0.0
    bass = np.zeros_like(p["music"])
    t = np.arange(BAR) / RATE
    fade = np.minimum(1.0, np.minimum(np.arange(BAR), np.arange(BAR)[::-1]) / (0.01 * RATE))
    for b in range(bars):
        root = style.key + style.chords[b % 4][0]
        bass[b * BAR:(b + 1) * BAR] = 0.08 * fade * np.sin(2 * np.pi * 65.4 * 2 ** ((root % 12) / 12) * t)
    stems = {"drums": p["drums"], "bass": bass, "other": p["music"] - bass, "vocals": voice}
    if change is not None:
        change(stems)
    stems = {k: np.repeat(v[:, None], 2, axis=1).astype(np.float32) for k, v in stems.items()}
    return Song(sum(stems.values()), stems, float(style.bpm), 0, bars, RATE)


def _groove(song: Song, segments=((4, 4, "mix"), (4, 4, "mix")), **report) -> Groove:
    held = [w + i for w, k, _ in segments for i in range(k)]

    def laid(x):
        return np.concatenate([x[b * BAR:(b + 1) * BAR] for b in held])

    layers = {k: laid(song.stems[k]) for k in ("drums", "bass", "other")}
    return Groove(laid(song.mix), len(held), ENTRY, "mix", segments[-1][0], segments[-1][1], layers,
                  {"segments": [list(s) for s in segments], **report})


def _file(song: Song, groove: Groove, lead: int = 0) -> tuple[Edit, intro_measured.Source]:
    """The plainest build: the groove (with the song's own ``lead`` last beats), the song, nothing else."""
    intro = groove.audio.copy()
    if lead:
        intro[-lead * BEAT:] = song.mix[ENTRY * BAR - lead * BEAT:ENTRY * BAR]
    after = song.mix[ENTRY * BAR:]
    plan = np.concatenate([intro, after[:4 * BAR]]).mean(axis=1)
    audio = np.concatenate([np.zeros((441, 2), np.float32), intro, after])
    edit = Edit(audio, song.bpm, 441, 441 + len(intro), 8, RATE, {"added": {"lead_beats": lead}}, plan)
    return edit, intro_measured.Source(plan, 0.0, intro_source.taken(song, groove, lead, groove.audio))


def _alarms(edit: Edit, source) -> list[tuple]:
    found = intro_measured.measured(edit.audio, edit, None, source)
    return [(f["check"], f["bar"]) for f in found if not f.get("advisory")]


def _mute(x: np.ndarray, at: int, ms: int = 260) -> None:
    x[at:at + ms * RATE // 1000] *= 1e-4


def test_the_places_are_the_songs_own_and_the_entry_follows():
    song = _song()
    groove = _groove(song, ((2, 4, "mix"), (6, 4, "mix")))
    own = intro_source.taken(song, groove, lead_beats=2)
    assert [r[2] // BAR for r in own.rows[:7]] == [2, 3, 4, 5, 6, 7, 8]
    assert own.rows[7:] == [(28, 2, 9 * BAR), (30, 2, ENTRY * BAR - 2 * BEAT), (32, 16, ENTRY * BAR)]
    track = own.track()
    assert np.allclose(track[:BAR], song.mix[2 * BAR:3 * BAR, 0], atol=1e-6)
    assert np.allclose(track[31 * BEAT:33 * BEAT], song.mix[ENTRY * BAR - BEAT:ENTRY * BAR + BEAT, 0], atol=1e-6)
    assert own.song_place(31 * BEAT) == ENTRY * BAR - BEAT


def test_intro_bars_tells_the_song_bar_and_the_parts_and_none_for_a_made_beat():
    song = _song()
    groove = _groove(song)
    laid = replace(groove, layers={**groove.layers, "beat": np.where(np.arange(len(groove.audio))[:, None] < BAR, 0.1, 0)})
    state = {"intro_bars": intro_source.bars_of(song, intro_source.taken(song, groove, 4),
                                                intro_source.parts(groove, laid, RATE))}
    got = intro_source.intro_bars(state)
    assert got[0] == (1, 5, ("mix", "beat")) and got[1] == (2, 6, ("mix",)) and got[4] == (5, 5, ("mix",))
    assert got[7] == (8, ENTRY, ("mix",))                                     # the song's bar before the entry
    made = Groove(groove.audio, 8, ENTRY, "beat", None, 0, {"beat": groove.audio}, {})
    state = {"intro_bars": intro_source.bars_of(song, intro_source.taken(song, made), intro_source.parts(made, made, RATE))}
    assert intro_source.intro_bars(state) == [(k, None, ("beat",)) for k in range(1, 9)]


def test_a_stop_in_the_last_bar_is_the_songs_only_when_the_songs_bar_has_it():
    at = ENTRY * BAR - BEAT                                                   # beat 4 of the bar before the entry
    def stop(stems):
        for x in stems.values():
            _mute(x, at)

    song = _song(stop)
    edit, source = _file(song, _groove(song), lead=4)
    assert ("loop_seam", 8) not in _alarms(edit, source)
    found = [f for f in intro_measured.measured(edit.audio, edit, None, source) if f["check"] == "loop_seam"]
    assert found and found[0]["song_own"] and found[0]["there"]["song"] > 200          # still told, as the song's own
    song = _song()
    edit, source = _file(song, _groove(song), lead=4)
    _mute(edit.audio, edit.entry - BEAT)                                      # the same stop, made by the edit
    assert ("loop_seam", 8) in _alarms(edit, source)


def test_an_uneven_bar_is_the_songs_only_when_the_songs_bar_is_as_uneven():
    def loud(stems):
        for x in stems.values():
            x[9 * BAR:10 * BAR] *= 10 ** (4.3 / 20)

    segments = ((4, 8, "mix"),)
    song = _song(loud)
    edit, source = _file(song, _groove(song, segments))
    assert ("intro_steady", 6) not in _alarms(edit, source)
    song = _song()
    edit, source = _file(song, _groove(song, segments))
    edit.audio[441 + 5 * BAR:441 + 6 * BAR] *= 10 ** (4.3 / 20)
    assert ("intro_steady", 6) in _alarms(edit, source)


def test_a_bar_the_edit_brought_nearer_is_no_fault_and_another_behind_it_is_found():
    def loud(stems):
        for x in stems.values():
            x[9 * BAR:10 * BAR] *= 10 ** (6.3 / 20)

    song = _song(loud)
    edit, source = _file(song, _groove(song, ((4, 8, "mix"),)))
    edit.audio[441 + 5 * BAR:441 + 6 * BAR] *= 10 ** (-2.5 / 20)              # still the loudest, less than the song has it
    assert not [a for a in _alarms(edit, source) if a[0] == "intro_steady"]
    edit.audio[441 + 2 * BAR:441 + 3 * BAR] *= 10 ** (3 / 20)                 # ours, smaller than the song's own bar 6
    assert ("intro_steady", 3) in _alarms(edit, source)


def _roll(stems) -> None:
    """In bar 11 the song plays a strong stroke of its own 55 ms after beat 3, and nothing on the beat."""
    at = 10 * BAR + 2 * BEAT
    kick = stems["drums"][at:at + BEAT // 2].copy()
    stems["drums"][at:at + BEAT // 2] = 0.0
    late = at + int(0.055 * RATE)
    stems["drums"][late:late + len(kick)] += 2.0 * kick


def test_a_stroke_the_song_plays_late_is_its_own_and_ours_is_not_hidden_behind_it():
    song = _song(_roll)
    groove = _groove(song, ((4, 8, "mix"),))
    edit, source = _file(song, groove)
    assert not [a for a in _alarms(edit, source) if a[0] == "off_beat"]
    at, n = 441 + 3 * BAR + BEAT, int(0.04 * RATE)                            # one beat of ours 40 ms late, less than the song's
    edit.audio[at + n:at + BEAT] = edit.audio[at:at + BEAT - n].copy()
    edit.audio[at:at + n] = 0.0
    assert ("off_beat", 4) in _alarms(edit, source)


def test_a_laid_beat_that_comes_late_once_is_ours_though_the_song_is_steady():
    song = _song()
    groove = _groove(song, ((4, 8, "mix"),))
    edit, source = _file(song, groove)
    kick = 2.0 * song.stems["drums"][:BEAT // 2]
    for k in range(32):
        at = 441 + k * BEAT + (int(0.05 * RATE) if k == 21 else 0)
        edit.audio[at:at + len(kick)] += kick
    assert ("off_beat", 6) in _alarms(edit, source)


@pytest.mark.parametrize("moved_ms, named", [(0, False), (-25, True)])
def test_a_laid_hit_on_the_line_is_no_early_beat_where_the_songs_note_is_missing(moved_ms, named):
    """The song plays its stroke 35 ms behind beat 2, but not in one bar: there only the soft laid hit is left."""
    def behind(stems):
        kick, late = stems["drums"][:BEAT // 2].copy(), int(0.035 * RATE)
        for b in range(len(stems["drums"]) // BAR):
            at = b * BAR + BEAT
            stems["drums"][at:at + BEAT // 2] = 0.0
            if b != 6:
                stems["drums"][at + late:at + late + len(kick)] += kick

    song = _song(behind)
    groove = _groove(song, ((4, 8, "mix"),))
    layer = np.zeros_like(groove.audio)
    hit = 0.4 * intro_songs.parts(STYLE, 1)["drums"][:BEAT // 2]
    for b in range(8):
        at = b * BAR + BEAT + (int(moved_ms * RATE / 1000) if b == 2 else 0)
        layer[at:at + len(hit)] += hit[:, None].astype(np.float32)
    laid = replace(groove, audio=groove.audio + layer, layers={**groove.layers, "beat": layer})
    edit, _ = _file(song, laid)
    source = intro_measured.Source(edit.plan, 0.0, intro_source.taken(song, groove, 0, laid.audio))
    assert (("off_beat", 3) in _alarms(edit, source)) is named


def test_a_click_is_the_songs_only_at_the_very_spot():
    def crackle(stems):
        stems["other"][6 * BAR + BEAT // 3] += 0.5

    segments = ((4, 8, "mix"),)
    song = _song(crackle)
    edit, source = _file(song, _groove(song, segments))
    assert not {"click", "clicks", "loop_seam"} & {c for c, _ in _alarms(edit, source)}
    edit.audio[441 + 5 * BAR + BEAT // 3] += 0.5                              # one of ours, elsewhere: the song's hides nothing
    edit.audio[441 + 2 * BAR + BEAT // 3] -= 0.5
    assert {"click", "clicks"} & {c for c, _ in _alarms(edit, source)}


def test_what_finishing_repairs_is_in_the_reference():
    song = _song()
    groove = _groove(song, ((4, 8, "mix"),))
    low = groove.audio.copy()
    low[2 * BAR:3 * BAR] *= 10 ** (-6 / 20)                                   # one bar has fallen out: finishing raises it
    fallen = replace(groove, audio=low, layers={k: np.concatenate([x[:2 * BAR], x[2 * BAR:3 * BAR] * 10 ** (-6 / 20),
                                                                   x[3 * BAR:]]) for k, x in groove.layers.items()})
    edit = groove_finish.finish(fallen, song)
    assert "bar 3" in edit.report["bars_raised_db"]
    got = edit.audio.mean(axis=1)[edit.beat0:]
    gain = edit.report["level"]["intro_gain_db"]
    assert intro_expect.same_file(got, edit.plan, RATE, song.bpm, 8)
    assert intro_expect.findings(got, edit.plan, RATE, song.bpm, 8, gain)[0] == []

    def bar(x, k):
        return 20 * np.log10(np.sqrt(np.mean(np.square(x[k * BAR:(k + 1) * BAR]))))

    assert bar(edit.plan, 2) - bar(low.mean(axis=1), 2) > 3                   # the groove as laid would say it was changed


def test_the_plan_of_another_build_is_told_from_this_files_own():
    song = _song()
    edit, source = _file(song, _groove(song))
    got = edit.audio.mean(axis=1)[441:]
    assert intro_expect.same_file(got, edit.plan, RATE, song.bpm, 8)
    assert not intro_expect.same_file(got, np.roll(edit.plan, int(0.046 * RATE)), RATE, song.bpm, 8)
    other = _file(song, _groove(song, ((5, 4, "mix"), (5, 4, "mix"))))[0]
    assert not intro_expect.same_file(got, other.plan, RATE, song.bpm, 8)
    # a planted fault of the file does not read as another build: that is asked of the untouched file only
    assert intro_expect.same_file(got * 0.5, edit.plan, RATE, song.bpm, 8)


@pytest.mark.parametrize("shelf_db", [0.0, 3.0])
def test_two_rises_in_one_beat_at_another_balance_are_no_moved_hit(shelf_db):
    """A bass note 46 ms behind every kick: a shelf or limiter that favours the kick moved nothing."""
    def second(stems):
        n = int(0.12 * RATE)
        t = np.arange(n) / RATE
        note = 0.5 * np.sin(2 * np.pi * 60 * t) * np.exp(-t * 20) * np.minimum(1, t / 0.004)
        for k in range(len(stems["bass"]) // BEAT - 1):
            at = k * BEAT + int(0.046 * RATE)
            stems["bass"][at:at + n] += note

    song = _song(second)
    edit, source = _file(song, _groove(song))
    kick = np.concatenate([_groove(song).layers["drums"]])
    audio = groove_finish.low_shelf(edit.audio, RATE, shelf_db)
    audio[441:edit.entry] += 0.8 * kick                                       # the kick stands out more than in the song
    got = audio.mean(axis=1)[441:]
    assert not [f for f in intro_expect.findings(got, source.want, RATE, song.bpm, 8, 0.0)[0] if f["check"] == "source_hit"]
    late = intro_trap.late_beat(replace(edit, audio=edit.audio), 0.100).audio.mean(axis=1)[441:]
    hit = [f for f in intro_expect.findings(late, source.want, RATE, song.bpm, 8, 0.0)[0] if f["check"] == "source_hit"]
    assert hit and hit[0]["ms"] > 20                                          # beside the note at 46 ms, the nearest one
    late = intro_trap.late_beat(edit, 0.075).audio.mean(axis=1)[441:]         # past that note: named beat for beat
    hit = [f for f in intro_expect.findings(late, source.want, RATE, song.bpm, 8, 0.0)[0] if f["check"] == "source_hit"]
    assert hit and int(hit[0]["what"].split()[0]) >= 20, hit


def test_a_second_place_beside_the_beat_is_a_new_finding():
    clean = [{"check": "source_hit", "bar": 1, "ms": -46.0, "what": ""}]
    late = {"check": "source_hit", "bar": 1, "ms": 60.0, "what": ""}
    assert intro_measured.judge("late_beat", [*clean, late], clean, 8)[0]
    assert not intro_measured.judge("late_beat", [{**late, "ms": -40.0}], clean, 8)[0]


# --------------------------------------------------------------------------- the two undecided checks
def _undecided(name: str) -> file_check.Check:
    return file_check.Check(name, False, None, 5.0, "not judged", judged=False)


def _steps(song: Song, groove: Groove, laid: Groove, sounding: Song | None = None, *, ms: float = 0.0) -> dict:
    """Both checks' reading of a file whose song slipped by ``ms`` at the switch."""
    sounding = sounding or song
    made = replace(song, mix=sounding.mix)                                    # the file's song has its beat in it
    edit, _ = _file(made, laid)
    audio = edit.audio.copy()
    audio[edit.entry:] = np.roll(audio[edit.entry:], int(ms * RATE / 1000), axis=0)
    own = intro_source.taken(song, groove, 0, laid.audio)
    return intro_decide.steps(audio.mean(axis=1)[441:], own, edit.plan, intro_decide.laid_drums(song, sounding, laid), 8)


def _offbeat(n: int, late_ms: float = 0.0) -> np.ndarray:
    """A made beat that keeps off the beat lines, as many Gulf rhythms do: hits on sixteenths 3 and 6 of every two beats."""
    kick = intro_songs.parts(STYLE, 1)["drums"][:BEAT // 3] * 1.5
    out = np.zeros(n)
    for k in range(n // (2 * BEAT)):
        for sixteenth in (3, 6):
            at = k * 2 * BEAT + sixteenth * BEAT // 4 + int(late_ms * RATE / 1000)
            piece = kick[:max(n - at, 0)]
            out[at:at + len(piece)] += piece
    return np.repeat(out[:, None], 2, axis=1).astype(np.float32)


def _with_beat(song: Song, late_ms: float = 0.0) -> tuple[Groove, Groove, Song]:
    """``(groove, laid, sounding)``: no drums of the song's own, the same beat under the intro and under the verse."""
    groove, layer = _groove(song), _offbeat(8 * BAR, late_ms)
    laid = replace(groove, audio=groove.audio + layer, layers={**groove.layers, "beat": layer})
    verse = np.zeros_like(song.mix)
    verse[ENTRY * BAR:] = _offbeat(len(verse) - ENTRY * BAR)
    return groove, laid, replace(song, mix=song.mix + verse, stems={**song.stems, "drums": song.stems["drums"] + verse})


def _no_drums(stems) -> None:
    stems["drums"][:] = 0.0


@pytest.mark.parametrize("ms", [0, 12, -12])
def test_a_laid_beat_off_the_beat_lines_is_timed_where_the_build_put_it(ms):
    song = _song(_no_drums)
    groove, laid, sounding = _with_beat(song)
    found = _steps(song, groove, laid, sounding, ms=ms)                       # the file moved
    assert all(abs(v - ms) < 1.0 for v in found.values()), found
    groove, laid, sounding = _with_beat(song, late_ms=ms)
    found = _steps(song, groove, laid, sounding)                              # the build put the intro's beat there
    assert all(abs(v + ms) < 1.0 for v in found.values()), found


def test_a_step_is_judged_by_each_checks_own_limit_and_a_judged_check_stays():
    was = _undecided("switch_timing")
    assert intro_decide._of_step(was, 2.0, 5.0, 9).passed and not intro_decide._of_step(was, -12.0, 5.0, 9).passed
    assert intro_decide._of_step(was, None, 5.0, 9) is was
    judged = replace(was, judged=True)
    assert intro_decide._of_step(judged, 12.0, 5.0, 9) is judged


@pytest.mark.parametrize("view, given", [(1.0, 1.0), (7.0, None), (-7.0, None), (15.0, 15.0)])
def test_a_reading_that_would_hide_a_step_the_other_way_is_not_taken(monkeypatch, view, given):
    song = _song()
    groove = _groove(song)
    monkeypatch.setattr(file_check, "switch_step", lambda *a: (None, "other hits"))
    monkeypatch.setattr(intro_decide.grid_view, "measure", lambda *a, **k: {"switch_step_ms": view})
    found = _steps(song, groove, groove)
    assert found["switch_timing"] is None
    assert found["grid_switch"] is None if given is None else abs(found["grid_switch"] - given) < 0.5


def test_only_the_open_checks_are_read_again():
    song = _song(_no_drums)
    groove, laid, sounding = _with_beat(song)
    edit, _ = _file(replace(song, mix=sounding.mix), laid)
    asked = []
    checks = [_undecided("switch_timing"), _undecided("grid_switch"), replace(_undecided("intro_phrase"), judged=True),
              _undecided("intro_end")]
    out = intro_decide.decide(checks, edit.audio, edit, song, groove, laid, lambda: asked.append(1) or sounding)
    assert [c.judged and c.passed for c in out[:2]] == [True, True] and out[2:] == checks[2:] and asked == [1]


def _phrase(song: Song, groove: Groove, bars: int = 8, phase: int | None = 0) -> file_check.Check:
    got = _file(song, groove)[0].audio.mean(axis=1)[441:]
    return intro_decide.intro_phrase(_undecided("intro_phrase"), got, song, ENTRY, phase, bars)


def _live(stems) -> None:
    """No bar is a copy of another: a little noise of its own, as every played bar has."""
    stems["other"] += 0.02 * np.random.default_rng(5).standard_normal(len(stems["other"]))


@pytest.mark.parametrize("start", [0, 1, 2, 3])
def test_a_far_loop_passes_only_on_the_phrase_and_fails_when_started_inside_it(start):
    found = _phrase(_song(_live), _groove(_song(_live), ((24 + start, 4, "mix"), (24 + start, 4, "mix"))))
    assert found.judged and found.passed is (start == 0), found.why
    if start:
        assert found.value == start and f"plays bar {25 + start} of the song" in found.why


@pytest.mark.parametrize("start", [0, 1, 2, 3])
def test_the_songs_own_opening_passes_only_at_its_place(start):
    """The report is not asked: it says bars 5 to 12 whatever the file plays."""
    song = _song(_live)
    honest = _groove(song, ((4, 8, "mix"),))
    turned = replace(honest, audio=np.roll(honest.audio, -start * BAR, axis=0))
    found = _phrase(song, turned)
    assert found.judged and found.passed is (start == 0), found.why


def test_an_opening_whose_entry_is_off_the_songs_phrase_line_is_not_passed():
    song = _song(_live)
    repeated = _groove(song, ((8, 4, "mix"), (8, 4, "mix")))
    assert _phrase(song, repeated, phase=0).passed
    assert not _phrase(song, repeated, phase=1).judged and not _phrase(song, repeated, phase=None).judged
    assert _phrase(song, _groove(song, ((4, 8, "mix"),)), phase=1).passed      # nothing repeated, 12 bars from bar 1


def test_a_far_loop_is_not_passed_where_the_chords_cannot_tell_a_bar():
    """One chord all through: every start fits, so a wrong one could not be told. No verdict, whatever the count says."""
    def drone(stems):
        _live(stems)
        stems["bass"][:] = 0.08 * np.sin(2 * np.pi * 65.4 * np.arange(len(stems["bass"])) / RATE)
        stems["other"][:] = stems["other"] * 0.02 + 0.02 * np.random.default_rng(6).standard_normal(len(stems["other"]))

    song = _song(drone)
    assert not _phrase(song, _groove(song, ((24, 4, "mix"), (24, 4, "mix")))).judged


def test_chords_no_bar_of_the_song_plays_are_a_fault_for_the_dj():
    def elsewhere(stems):                                                      # tones no chord of the song has as its root
        _live(stems)
        t = np.arange(BAR) / RATE
        for b, step in zip(range(48, 52), (4, 5, 16, 17)):
            tone = 65.4 * 2 ** ((STYLE.key % 12 + step - 12) / 12)
            stems["bass"][b * BAR:(b + 1) * BAR] = 0.16 * np.sin(2 * np.pi * tone * t)
            stems["other"][b * BAR:(b + 1) * BAR] *= 0.05

    song = _song(elsewhere, bars=56)                                            # further on than the 32 bars read
    found = _phrase(song, _groove(song, ((48, 4, "mix"), (48, 4, "mix"))))
    assert found.judged and not found.passed and not found.advisory and "other chords" in found.why, found.why


def test_a_judged_phrase_is_left_alone_and_a_made_beat_is_not_judged():
    song = _song(_live)
    judged = replace(_undecided("intro_phrase"), judged=True)
    assert intro_decide.intro_phrase(judged, np.zeros(9 * BAR), song, ENTRY, 0, 8) is judged
    drums = np.repeat(np.tile(intro_songs.parts(intro_songs.JUDGING[0], 8)["drums"], 2)[:8 * BAR, None], 2, axis=1)
    made = Groove(drums.astype(np.float32), 8, ENTRY, "beat", None, 0, {"beat": drums}, {})
    assert not _phrase(song, made).judged


def test_the_explanation_gives_both_readings_and_the_build_steps():
    row = {"song": 1, "was": "untouched_1", "passed": False, "advisory": [], "checks": [
        {"check": "loop_seam", "bar": 8, "what": "260 ms hole", "at_s": 19.4,
         "there": {"file": 260.0, "song": 0.0, "unit": "ms of silence", "own": False}}]}
    text = intro_measured.explain({"rows": [row], "steps": {"1": {"8": ["the song's own last beats"], "all": ["level +1.0 dB"]}}})
    assert "ALARM: loop_seam, bar 8" in text and "file 260, source 0" in text and "last beats; level +1.0 dB" in text


def test_what_a_bass_shelf_takes_off_a_lowered_intro_is_given_back():
    """A full loop before a thin entry: turned down to the entry once, not once by the level and again by the shelf. Where
    that would leave the intro too heavy in the bass for the file check, the old way still passes it."""
    def finished(loud: float) -> tuple[float, dict, Groove, Edit]:
        def thin_entry(stems):
            stems["bass"][:] *= loud
            for name, x in stems.items():
                x[ENTRY * BAR:] *= 0.45 if name in ("bass", "drums") else 1.1

        song = _song(thin_entry)
        groove = _groove(song, ((2, 4, "mix"), (2, 4, "mix")))
        edit = groove_finish.finish(groove, song)
        return groove_finish.own_gain(groove, song, ENTRY * BAR)[0], edit.report["level"], groove, edit

    asked, level, groove, edit = finished(2.0)
    assert asked < -0.5 and level["bass_shelf_db"] < -0.5, (asked, level)
    body = groove.audio[:7 * BAR]
    cost = groove_finish._db(body) - groove_finish._db(groove_finish.low_shelf(body, RATE, level["bass_shelf_db"]))
    assert abs(level["intro_gain_db"] - min(asked + cost, 0.0)) < 0.1 and cost > 0.3
    assert -(level["intro_gain_db"] + level["bass_shelf_db"]) <= -asked + 3.0 + 0.1       # the bass is not cut further for it
    for one in (edit, finished(1.5)[3]):
        assert groove_finish.level_checks(one.audio, RATE, one.bpm, 8)[1].passed


def test_a_soft_first_beat_is_the_songs_only_when_the_song_starts_as_softly():
    n = int(0.16 * RATE)

    def soft(stems):
        for x in stems.values():
            x[4 * BAR:4 * BAR + n] *= 0.03

    song = _song(soft)
    edit, source = _file(song, _groove(song, ((4, 8, "mix"),)))
    found = [f for f in intro_measured.measured(edit.audio, edit, None, source) if f["check"] == "beat_one"]
    assert found and "near silence" in found[0]["what"] and found[0]["song_own"]
    song = _song()
    edit, source = _file(song, _groove(song, ((4, 8, "mix"),)))
    edit.audio[:441 + n] *= 0.03                                              # the edit starts late, the song does not
    assert ("beat_one", 1) in _alarms(edit, source)


def test_bars_turned_side_by_side_keep_their_gain_over_the_line():
    song = _song()
    groove = _groove(song, ((4, 8, "mix"),))
    ones = replace(groove, audio=np.ones_like(groove.audio), layers={})
    env = groove_finish.turn_bars(ones, song, {0: 6.0, 1: 4.0, 4: 5.0}).audio[:, 0]
    db = 20 * np.log10(env)
    ramp = int(song.bar / 32)
    assert np.allclose(db[:BAR - ramp], 6.0, atol=1e-3)                       # from the first frame on
    assert db[BAR - ramp:BAR].min() > 3.99 and np.allclose(db[BAR:2 * BAR - ramp], 4.0, atol=1e-3)     # no dip at the line
    assert abs(db[2 * BAR - 1]) < 1e-3 and np.allclose(db[2 * BAR:4 * BAR], 0.0)      # and into a bar left alone as before
    assert abs(db[4 * BAR]) < 1e-3 and np.allclose(db[4 * BAR + ramp:5 * BAR - ramp], 5.0, atol=1e-3)


@pytest.mark.parametrize("over_db, cut_db, named", [(8.0, 5.7, False), (8.0, 10.0, True), (0.0, 5.0, True), (2.0, 3.5, False)])
def test_bass_is_lost_only_below_what_the_intro_may_have(over_db, cut_db, named):
    """A loop with far more bass than the song it enters has to give some; a bass that is gone is named all the same."""
    t = np.arange(12 * BAR) / RATE
    bass, tune = 0.1 * np.sin(2 * np.pi * 60 * t), 0.05 * np.sin(2 * np.pi * 500 * t)
    env = np.where(np.arange(len(t)) < 8 * BAR, 10 ** (over_db / 20), 1.0)
    want = (bass * env + tune).astype(np.float32)
    cut = np.where(np.arange(len(t)) < 8 * BAR, 10 ** (-cut_db / 20), 1.0)
    got = (bass * env * cut + tune).astype(np.float32)
    found = [f["check"] for f in intro_expect.lost(got, want, RATE, STYLE.bpm, 8)]
    assert ("weak_bass" in found) is named, found
