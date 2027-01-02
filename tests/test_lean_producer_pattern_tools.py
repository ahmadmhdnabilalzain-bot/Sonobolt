"""The producer's writing tools (DJAI-683): every result is put into a score and must pass ``score.check``."""
import numpy as np
import pytest

from djai.lean.producer import pattern_tools as pt
from djai.lean.producer import score, sound_registry

def _stand_in(name: str, kind: str, role: str) -> sound_registry.Sound:
    return sound_registry.Sound(name, kind, role, "stand-in", lambda events, rate, values: np.zeros((1, 2), np.float32), "own synth")


@pytest.fixture(autouse=True)
def stand_ins(monkeypatch):
    """In the registry for one test only: other tests read every sound there is."""
    every = sound_registry.sounds()
    for sound in (_stand_in("stand.tone", "notes", "lead"), _stand_in("stand.drum", "drum", "kick"),
                  _stand_in("hat.closed", "drum", "hats"), _stand_in("hat.open", "drum", "hats")):
        monkeypatch.setitem(every, sound.name, sound)


def playable(play: dict, bars: int = 16) -> list[str]:
    sound = "stand.drum" if "pattern" in play or "hits" in play else "stand.tone"
    play = {"from": 1, "to": 1 + play.get("bars", 1), **play}
    return score.check({"bpm": 120, "bars": bars, "sections": [{"name": "a", "kind": "drop", "from": 1, "to": bars + 1, "energy": 1}],
                        "tracks": [{"name": "t", "sound": sound, "play": [play]}]})


def midis(notes: list) -> list[float]:
    return [score.midi(n[3]) for n in notes]


def places(play: dict) -> list[tuple[int, float]]:
    return [(n[0], n[1]) for n in play["notes"]]


CHORDS = [[1, "Am7"], [2, "Fmaj7"], [3, "C"], [4, "G7"]]
TRIAD = {"bars": 1, "notes": [[1, 1, 8, "C4"], [1, 1, 8, "E4"], [1, 1, 8, "G4"]]}


# ---- pitches -------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("number, written", [(60, "C4"), (61, "C#4"), (63.5, "E4-50"), (64.5, "F4-50"), (64.3, "E4+30"), (33, "A1")])
def test_name_writes_what_midi_reads_back(number, written):
    assert pt.name(number) == written
    assert score.midi(pt.name(number)) == pytest.approx(number)


# ---- chords --------------------------------------------------------------------------------------------------------------

def test_voicings_of_one_chord():
    in_range = dict(low="C2", high="C6")
    close = [score.midi(p) for p in pt.voice_chord("Cmaj7", "close", **in_range)]
    assert sorted(p % 12 for p in close) == [0, 4, 7, 11] and max(close) - min(close) < 12
    drop2 = [score.midi(p) for p in pt.voice_chord("Cmaj7", "drop2", **in_range)]
    assert sorted(p % 12 for p in drop2) == [0, 4, 7, 11] and 12 < max(drop2) - min(drop2) < 24
    spread = [score.midi(p) for p in pt.voice_chord("Cmaj7", "spread", **in_range)]
    assert spread[0] % 12 == 0 and spread[1] - spread[0] == 7 and max(spread) - min(spread) > 12
    open_ = [score.midi(p) for p in pt.voice_chord("C", "open", **in_range)]
    assert sorted(p % 12 for p in open_) == [0, 4, 7] and max(open_) - min(open_) > 12


def test_a_slash_chord_puts_its_bass_at_the_bottom():
    assert score.midi(pt.voice_chord("C/E", low="C2", high="C6")[0]) % 12 == 4
    assert score.midi(pt.voice_chord("Am7/G", "spread", low="C2", high="C6")[0]) % 12 == 7


def test_the_limits_hold_and_too_narrow_limits_are_said():
    got = [score.midi(p) for p in pt.voice_chord("Fm9", low="C3", high="C5")]
    assert min(got) >= 48 and max(got) <= 72
    with pytest.raises(ValueError, match="no room"):
        pt.voice_chord("Cmaj7", low="C4", high="E4")
    with pytest.raises(ValueError, match="chord"):
        pt.voice_chord("Hm")


def test_the_next_chord_moves_as_little_as_it_can():
    first = pt.voice_chord("C", low="C3", high="C6")
    then = pt.voice_chord("F", low="C3", high="C6", prev=first)
    moved = sum(abs(a - b) for a, b in zip(sorted(map(score.midi, first)), sorted(map(score.midi, then))))
    assert moved == 3                                       # C E G -> C F A: one voice by a semitone, one by a tone


def test_chords_clip_follows_the_scores_chords():
    play = pt.chords_clip(CHORDS, 1, 5)
    assert (play["from"], play["to"], play["bars"]) == (1, 5, 4) and not playable(play)
    assert sorted({n[0] for n in play["notes"]}) == [1, 2, 3, 4]
    assert {n[2] for n in play["notes"]} == {16}
    stabs = pt.chords_clip(CHORDS, 2.5, 4, rhythm="..x...x...x...x.")
    assert not playable(stabs) and stabs["bars"] == 2
    assert places(stabs)[0] == (1, 3)                       # positions count from "from"
    assert all(n[2] <= 4 for n in stabs["notes"])


def test_chords_clip_rests_on_no_chord():
    play = pt.chords_clip([[1, "N"], [2, "C"]], 1, 3)
    assert {n[0] for n in play["notes"]} == {2}


# ---- arpeggio, strum, humanise -------------------------------------------------------------------------------------------

def test_arpeggio_orders():
    def line(order, **kw):
        return [score.midi(n[3]) for n in pt.arpeggio(TRIAD, order, **kw)["notes"]]
    assert line("up")[:4] == [60, 64, 67, 60]
    assert line("down")[:4] == [67, 64, 60, 67]
    assert line("updown")[:5] == [60, 64, 67, 64, 60]
    assert line("up", octaves=2)[:6] == [60, 64, 67, 72, 76, 79]
    listed = {"bars": 1, "notes": [[1, 1, 4, "G4"], [1, 1, 4, "C4"], [1, 1, 4, "E4"]]}
    assert midis(pt.arpeggio(listed, "played")["notes"])[:3] == [67, 60, 64]
    assert len(line("up", step=2)) == 4 and not playable(pt.arpeggio(TRIAD, "up", step=2))


def test_arpeggio_takes_a_rhythm():
    got = pt.arpeggio(TRIAD, "up", rhythm="X..x..o.")
    assert places(got) == [(1, 1), (1, 4), (1, 7)]          # the rhythm is read from the clip's start, the chord holds 8 steps
    assert got["notes"][0][4] > got["notes"][1][4] > got["notes"][2][4]


def test_strum_spreads_a_chord():
    got = pt.strum(TRIAD, spread=0.5, order="low_first")
    assert [n[1] for n in got["notes"]] == [1, 1.5, 2] and midis(got["notes"]) == [60, 64, 67]
    assert [n[1] + n[2] for n in got["notes"]] == [9, 9, 9]          # they all still end together
    high = pt.strum(TRIAD, spread=0.5, order="high_first")
    assert midis(high["notes"]) == [67, 64, 60]
    assert not playable(got)


def test_humanise_is_small_seeded_and_playable():
    clip = {"bars": 2, "notes": [[b, s, 2, "C4", 0.8] for b in (1, 2) for s in (1, 5, 9, 13)]}
    one, again, other = pt.humanise(clip, seed=3), pt.humanise(clip, seed=3), pt.humanise(clip, seed=4)
    assert one == again and one != other and not playable(one)
    moved = [abs((n[0] - 1) * 16 + n[1] - ((o[0] - 1) * 16 + o[1])) for n, o in zip(one["notes"], clip["notes"])]
    assert max(moved) <= 0.15 and max(abs(n[4] - 0.8) for n in one["notes"]) <= 0.08
    assert one["notes"][0][1] >= 1
    last = {"bars": 1, "notes": [[1, 16.99, 0.1, "C4", 1.0]]}
    for seed in range(8):
        assert not playable(pt.humanise(last, seed=seed))


def test_humanise_of_a_pattern_moves_only_soft_accents():
    pattern = "X...x...X...x.x."
    got = pt.humanise(pattern, seed=1, velocity=1.0)
    assert got != pattern and got == pt.humanise(pattern, seed=1, velocity=1.0)
    assert [c == "." for c in got] == [c == "." for c in pattern]
    assert got[0] == got[8] == "X" and not playable({"pattern": got})


# ---- patterns ------------------------------------------------------------------------------------------------------------

def test_fill_changes_only_the_end_of_every_nth_bar():
    base = "x...x...x...x..."
    got = pt.fill(base, every=4, kind="roll")
    bars = got.split("|")
    assert len(bars) == 4 and bars[:3] == [base] * 3 and bars[3][:12] == base[:12] and bars[3][12:] == "goxX"
    assert pt.fill(base, every=4, kind="stop").split("|")[3][12:] == "...."
    assert pt.fill(base, every=8, beats=2, kind="double").split("|")[7][8:] == "x.x.x.x."
    assert not playable({"pattern": got}, 16)
    two = pt.fill(base + "|" + "x...............", every=8, kind="roll").split("|")
    assert len(two) == 8 and two[1] == "x..............." and two[7] == "x...........goxX"
    assert pt.fill(base, every=16, kind="random", seed=5) == pt.fill(base, every=16, kind="random", seed=5)


def test_drop_hits_keeps_the_one():
    base = "X...x...x...x..."
    got = pt.drop_hits(base, count=2, seed=2)
    assert got[0] == "X" and got.count("x") == 1 and got == pt.drop_hits(base, count=2, seed=2)
    assert pt.drop_hits(base, at=[[1, 5], [1, 13]]) == "X.......x......."
    assert pt.drop_hits(base, count=9).strip(".") == "X"


def test_ghost_notes_go_where_nothing_plays():
    base = "....X.......X..."
    got = pt.ghost_notes(base, count=3, seed=1)
    assert got.count("g") == 3 and got.replace("g", ".") == base and not playable({"pattern": got})


def test_ratchet_of_a_pattern_and_of_notes():
    fast = pt.ratchet("x.......x.......", at=[[1, 9]], repeats=4)         # faster than a pattern holds: a clip of hits
    assert places_of_hits(fast) == [(1, 1), (1, 9), (1, 9.25), (1, 9.5), (1, 9.75)] and not playable(fast)
    assert fast["hits"][1][2] < fast["hits"][4][2] == 0.8
    wide = pt.ratchet(fast, at=[[1, 1]], repeats=3, over=3, climb=12)
    assert places_of_hits(wide)[:3] == [(1, 1), (1, 2), (1, 3)] and [h[3] for h in wide["hits"][1:3]] == [6, 12] and not playable(wide)
    clip = {"bars": 1, "notes": [[1, 1, 4, "C4", 0.8], [1, 9, 2, "E4", 0.8]]}
    got = pt.ratchet(clip, at=[[1, 9]], repeats=4)
    assert places(got) == [(1, 1), (1, 9), (1, 9.5), (1, 10), (1, 10.5)] and not playable(got)


@pytest.mark.parametrize("hits, steps, bar", [(3, 8, "x..x..x.x..x..x."), (4, 16, "x...x...x...x...")])
def test_euclid_spreads_hits_evenly(hits, steps, bar):
    assert pt.euclid(hits, steps) == bar


def test_euclid_turns_and_runs_over_bars():
    assert pt.euclid(4, 16, rotate=2) == "..x...x...x...x."
    got = pt.euclid(5, 12)
    assert len(got.split("|")) == 3 and got.count("x") == 20 and not playable({"pattern": got})
    with pytest.raises(ValueError):
        pt.euclid(9, 8)


def test_half_and_double_time():
    clip = {"bars": 1, "from": 1, "to": 3, "notes": [[1, 1, 2, "C4", 0.8], [1, 9, 4, "E4", 0.8]]}
    half = pt.half_time(clip)
    assert half["bars"] == 2 and places(half) == [(1, 1), (2, 1)] and [n[2] for n in half["notes"]] == [4, 8]
    double = pt.double_time(half)
    assert double["bars"] == 1 and places(double) == [(1, 1), (1, 9)]
    once = pt.double_time(clip)
    assert once["bars"] == 1 and places(once) == [(1, 1), (1, 5), (1, 9), (1, 13)] and not playable(once)
    assert pt.half_time("x...x...x...x...") == "x.......x.......|x.......x......."
    assert pt.double_time("x.......x.......") == "x...x...x...x..."


def test_double_time_of_a_pattern_goes_to_thirty_seconds_rather_than_lose_a_hit():
    got = pt.double_time("xX..............")
    assert len(got) == 32 and got[:2] == got[16:18] == "xX" and not playable({"pattern": got})


# ---- scales --------------------------------------------------------------------------------------------------------------

def test_transpose_goes_by_degrees_of_the_scale():
    clip = {"bars": 1, "notes": [[1, 1, 2, "A3"], [1, 3, 2, "C4"], [1, 5, 2, "G4"]]}
    assert [n[3] for n in pt.transpose(clip, 2, "A minor")["notes"]] == ["C4", "E4", "B4"]
    assert [n[3] for n in pt.transpose(clip, -1, "A minor")["notes"]] == ["G3", "B3", "F4"]
    assert [n[3] for n in pt.transpose(clip, semitones=12)["notes"]] == ["A4", "C5", "G5"]


def test_transpose_inside_a_maqam_keeps_the_quarter_tones():
    clip = {"bars": 1, "notes": [[1, 1, 2, "D4"], [1, 3, 2, "E4-50"], [1, 5, 2, "F4"]]}
    got = pt.transpose(clip, 1, "D bayati")
    assert [n[3] for n in got["notes"]] == ["E4-50", "F4", "G4"] and not playable(got)
    rast = pt.transpose({"bars": 1, "notes": [[1, 1, 2, "D4"]]}, 1, "C rast")
    assert rast["notes"][0][3] == "E4-50"


def test_a_note_off_the_scale_keeps_its_distance_from_the_degree_below():
    assert pt.transpose({"bars": 1, "notes": [[1, 1, 2, "C#4"]]}, 2, "C major")["notes"][0][3] == "F4"


def test_snap_puts_notes_on_the_scale():
    clip = {"bars": 1, "notes": [[1, 1, 2, "C#4"], [1, 3, 2, "E4"]]}
    assert [n[3] for n in pt.snap(clip, "C major")["notes"]] == ["C4", "E4"]
    assert pt.snap(clip, "D bayati")["notes"][1][3] == "E4-50"
    with pytest.raises(ValueError, match="scale"):
        pt.snap(clip, "C nonsense")


# ---- bass, call and answer -----------------------------------------------------------------------------------------------

def test_bass_follows_the_chords():
    play = pt.bass_follow(CHORDS, 1, 5, rhythm="x...x...x...x...")
    assert not playable(play) and [score.midi(n[3]) % 12 for n in play["notes"]][::4] == [9, 5, 0, 7]
    assert all(28 <= m <= 52 for m in midis(play["notes"]))
    walked = pt.bass_follow(CHORDS, 1, 2, rhythm="x...x...x...x...", degrees=["1", "3", "5", "8"])
    low = score.midi(walked["notes"][0][3])
    assert [m - low for m in midis(walked["notes"])] == [0, 3, 7, 12]
    led = pt.bass_follow(CHORDS, 1, 3, rhythm="x...x...x...x...", approach=True)
    assert abs(score.midi(led["notes"][3][3]) - score.midi(led["notes"][4][3])) == 1
    slash = pt.bass_follow([[1, "C/E"]], 1, 2)
    assert score.midi(slash["notes"][0][3]) % 12 == 4


def test_a_bass_note_stops_where_the_chord_changes():
    play = pt.bass_follow([[1, "C"], [1.5, "F"]], 1, 2, rhythm="x...............")
    assert play["notes"][0][2] <= 8


def test_sung_reads_where_the_voice_sings_in_the_remix():
    voice = {"name": "voice", "part": "voice", "play": [{"take": [17, 21], "at": 33}, {"take": [21, 22], "at": 41, "stretch": 2}]}
    words = [[17, 17.5], [17.55, 18], [20, 21.5], [30, 31]]
    assert pt.sung(voice, words) == [[33, 34], [36, 37], [41, 42]]


def test_gaps_are_what_the_voice_leaves():
    assert pt.gaps([[2, 3], [3.5, 4]], 1, 5) == [[1, 2], [3, 3.5], [4, 5]]
    assert pt.gaps([[2, 3], [3.0625, 4]], 1, 5, least=0.5) == [[1, 2], [4, 5]]


def test_answer_keeps_a_part_to_the_gaps():
    clip = {"bars": 1, "from": 1, "to": 5, "notes": [[1, 1, 4, "C4"], [1, 13, 4, "E4"]]}
    got = pt.answer(clip, [[2, 3.25]], gap=0)
    assert got["bars"] == 4 and not playable(got)
    assert places(got) == [(1, 1), (1, 13), (3, 13), (4, 1), (4, 13)]        # bar 3 begins while the voice still sings
    tight = pt.answer({"bars": 1, "from": 1, "to": 2, "notes": [[1, 1, 16, "C4"]]}, [[1.5, 2]], gap=0)
    assert tight["notes"][0][2] == 8
    drum = pt.answer({"pattern": "x...x...x...x...", "from": 1, "to": 3}, [[1.5, 2]], gap=0)
    assert drum["pattern"] == "x...x...........|x...x...x...x..." and not playable(drum)


# ---- clashes -------------------------------------------------------------------------------------------------------------

def test_clashes_names_the_rubbing_note():
    play = {"bars": 1, "from": 3, "to": 4, "notes": [[1, 1, 8, "F4"], [1, 9, 8, "E4"]]}
    found = pt.clashes(play, [[1, "C"]])
    assert len(found) == 1 and found[0][0] == 3 and "F4" in found[0][1] and "100 cents above E" in found[0][1]
    quarter = pt.clashes({"bars": 1, "from": 1, "to": 2, "notes": [[1, 1, 8, "E4-50"]]}, [[1, "C"]])
    assert quarter and "50 cents below E" in quarter[0][1]


def test_short_passing_notes_and_chord_tones_do_not_clash():
    run = {"bars": 1, "from": 1, "to": 2, "notes": [[1, 2, 1, "F4"], [1, 5, 8, "G4"], [1, 13, 4, "D4"]]}
    assert pt.clashes(run, [[1, "C"]]) == []


def test_a_held_note_is_read_against_every_chord_under_it():
    held = {"bars": 2, "from": 1, "to": 3, "notes": [[1, 1, 32, "C4"]]}
    found = pt.clashes(held, [[1, "C"], [2, "E"]])
    assert [bar for bar, _ in found] == [2]


def test_manual_names_every_tool():
    text = pt.manual()
    assert all(name in text for name in pt.TOOLS) and len(pt.TOOLS) >= 15
    assert all(f.__doc__ for f in pt.TOOLS.values())


# ---- what is asked wrongly is said in words ------------------------------------------------------------------------------

def test_a_place_that_is_not_there_is_said():
    for call in (lambda: pt.drop_hits("x...............", at=[[2, 1]]), lambda: pt.drop_hits("x...............", at=[[1, 17]]),
                 lambda: pt.ratchet("x...............", at=[[1, 5]]), lambda: pt.ratchet("x...............", at=[[3, 1]])):
        with pytest.raises(ValueError, match="bar"):
            call()


def test_a_play_without_notes_is_said():
    with pytest.raises(ValueError, match="notes"):
        pt.strum({"tune": "hook", "from": 1, "to": 5})


def test_the_leading_note_of_a_bass_stays_over_its_floor():
    play = pt.bass_follow([[1, "Am"], [2, "E"]], 1, 3, rhythm="x...x...x...x...", degrees=["8"], approach=True)
    assert min(midis(play["notes"])) >= 28
    low = pt.bass_follow([[1, "C"], [2, "E"]], 1, 3, rhythm="x...x...x...x...", approach=True)
    assert midis(low["notes"])[3] >= 28


def test_sus_alone_is_sus4():
    assert pt.voice_chord("Gsus") == pt.voice_chord("Gsus4")


def test_every_chord_has_room_in_the_default_range():
    for root in pt.NAMES:
        for kind in pt.CHORD_KINDS:
            for over in ("", "/E", "/B"):
                for style in pt.VOICINGS:
                    assert pt.voice_chord(root + kind + over, style)


def test_a_double_fill_also_thickens_a_line_of_eighths():
    got = pt.fill("x.x.x.x.x.x.x.x.", every=4, kind="double")
    assert got.split("|")[3] == "x.x.x.x.x.x.xoxo"


# ---- triplets, thirty-seconds and clips of hits --------------------------------------------------------------------------

ODD = "x..x..x..x..|X.......x.......X.......x......."          # a bar of triplets, a bar of thirty-seconds
HITS_CLIP = {"bars": 2, "hits": [[1, 1, 1.0], [1, 9, 0.8, 3], [2, 4.5, 0.6]]}


def places_of_hits(clip: dict) -> list[tuple[int, float]]:
    return [(h[0], h[1]) for h in clip["hits"]]


def test_pattern_tools_take_bars_of_12_24_and_32():
    for got in (pt.fill(ODD, every=4, kind="roll"), pt.drop_hits(ODD, count=2), pt.ghost_notes(ODD), pt.half_time(ODD),
                pt.double_time(ODD.split("|")[0]), pt.humanise(ODD, velocity=1.0)):
        assert not playable({"pattern": got}), got
    assert pt.fill(ODD, every=4, kind="roll").split("|")[3][-8:] == "ggooxxXX"
    assert pt.drop_hits(ODD, at=[[2, 9]]).split("|")[1] == "X.......x...............x......."
    with pytest.raises(ValueError, match="bar"):
        pt.drop_hits("x..x..x..x..", at=[[1, 2]])
    drum = pt.answer({"pattern": ODD, "from": 1, "to": 3}, [[1.5, 2]], gap=0)
    assert drum["pattern"] == "x..x........|X.......x.......X.......x......." and not playable(drum)


def test_a_fast_fill_is_thirty_seconds():
    got = pt.fill("x...x...x...x...", every=4, kind="fast").split("|")
    assert got[3] == "x.......x.......x......." + "ggooxxXX" and not playable({"pattern": "|".join(got)})


def test_a_rhythm_may_be_any_bar_of_the_score():
    got = pt.bass_follow([[1, "C"]], 1, 2, rhythm="x..x..x..x..")
    assert [n[1] for n in got["notes"]] == [1, 5, 9, 13] and not playable(got)


def test_clips_of_hits_keep_their_form():
    for got in (pt.humanise(HITS_CLIP, seed=2), pt.half_time(HITS_CLIP), pt.double_time(HITS_CLIP),
                pt.drop_hits(HITS_CLIP, at=[[1, 9]]), pt.answer({**HITS_CLIP, "from": 1, "to": 5}, [[2, 3]], gap=0)):
        assert "hits" in got and "notes" not in got and not playable(got), got
    assert places_of_hits(pt.half_time(HITS_CLIP)) == [(1, 1), (2, 1), (3, 8)]
    assert pt.drop_hits(HITS_CLIP, at=[[1, 9]])["hits"] == [[1, 1, 1.0], [2, 4.5, 0.6]]
    assert places_of_hits(pt.drop_hits(HITS_CLIP, count=9)) == [(1, 1)]
    kept = places_of_hits(pt.answer({**HITS_CLIP, "from": 1, "to": 5}, [[2, 3]], gap=0))
    assert (2, 4.5) not in kept and (4, 4.5) in kept and (3, 1) in kept


def test_note_tools_say_they_need_notes():
    for call in (lambda: pt.transpose(HITS_CLIP, semitones=1), lambda: pt.arpeggio(HITS_CLIP), lambda: pt.clashes(HITS_CLIP, [[1, "C"]])):
        with pytest.raises(ValueError, match="notes"):
            call()


# ---- rolls, flams, open and closed hats ----------------------------------------------------------------------------------

def test_a_roll_climbs_grows_and_speeds_up():
    got = pt.roll(beats=2, per_beat=[4, 8], climb=12)
    assert got["bars"] == 1 and places_of_hits(got)[:5] == [(1, 9), (1, 10), (1, 11), (1, 12), (1, 13)]
    assert places_of_hits(got)[5] == (1, 13.5) and len(got["hits"]) == 12 and not playable(got)
    loud = [h[2] for h in got["hits"]]
    assert loud == sorted(loud) and loud[0] == 0.4 and loud[-1] == 1.0
    assert len(got["hits"][0]) == 3 and got["hits"][-1][3] == 12
    triplets = pt.roll(beats=1, per_beat=6, bars=2)
    assert places_of_hits(triplets)[0] == (2, 13) and len(triplets["hits"]) == 6 and not playable(triplets)
    with pytest.raises(ValueError):
        pt.roll(beats=2, per_beat=[4])


def test_a_flam_puts_a_softer_hit_just_before():
    got = pt.flam("....X.......X...", at=[[1, 5]], gap=0.25, softer=0.5)
    assert got["hits"] == [[1, 4.75, 0.5], [1, 5, 1.0], [1, 13, 1.0]] and not playable(got)
    first = pt.flam(HITS_CLIP, at=[[1, 1]], gap=0.5)               # before the one: at the end of the clip, which repeats
    assert places_of_hits(first)[-1] == (2, 16.5) and not playable(first)
    with pytest.raises(ValueError, match="bar"):
        pt.flam("....X...........", at=[[1, 1]])


def test_a_triplet_fill_writes_a_bar_of_24():
    got = pt.fill("x.x.x.x.x.x.x.x.", every=4, kind="triplet").split("|")
    assert got[3] == "x..x..x..x..x..x..ggoxxX" and len(got[0]) == 16 and not playable({"pattern": "|".join(got)})
    with pytest.raises(ValueError, match="triplet"):
        pt.fill(".x..x...x...x...", every=1, kind="triplet")


def test_open_and_closed_hats_share_a_choke_group():
    closed, opened = pt.hat_tracks("xoxoxoxoxoxoxoxo", [3, 11], from_bar=1, to_bar=17)
    assert closed["choke"] == opened["choke"] == "hat" and (closed["sound"], opened["sound"]) == ("hat.closed", "hat.open")
    assert closed["play"][0]["pattern"] == "xo.oxoxoxo.oxoxo"
    assert opened["play"][0]["pattern"] == "..x.......x....."
    assert not score.check({"bpm": 120, "bars": 16, "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 17, "energy": 1}],
                            "tracks": [closed, opened]})
    assert pt.open_hats("xoXoxoxoxoxoxoxo", [3, 7]) == "xoXoxoXoxoxoxoxo"
    assert pt.open_hats("X...x...........", [5]) == "x...X..........."


def test_sung_with_no_words_says_why_it_has_nothing():
    voice = {"name": "voice", "part": "voice", "play": [{"take": [1, 9], "at": 1}]}
    with pytest.raises(ValueError, match="no words"):
        pt.sung(voice, [])
