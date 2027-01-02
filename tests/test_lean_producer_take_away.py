"""The step between the extra score and giving up: exactly the part a fault names is silenced in exactly its bars."""
import copy

from djai.lean.producer import engineer


def _score():
    return {"style": "house", "bpm": 124, "bars": 32, "key": "A minor",
            "sections": [{"name": "verse 1", "kind": "verse", "from": 1, "to": 9}, {"name": "build", "kind": "build", "from": 9, "to": 17},
                         {"name": "drop 1", "kind": "drop", "from": 17, "to": 33}],
            "fx": [{"kind": "riser", "from": 9, "to": 17}, {"kind": "crash", "at": 17}],
            "tracks": [{"name": "kick", "sound": "kick.punch", "play": [{"pattern": "x...x...x...x...", "from": 1, "to": 33}]},
                       {"name": "bass", "sound": "bass.sub", "play": [{"pattern": "x.......x.......", "from": 9, "to": 33}]},
                       {"name": "pad", "sound": "pad.warm", "play": [{"pattern": "x...............", "from": 1, "to": 33}]},
                       {"name": "stabs", "sound": "pluck.stab", "role": "chords", "play": [{"pattern": "..x.............", "from": 17, "to": 33}]},
                       {"name": "hook", "sound": "lead.supersaw", "role": "lead", "play": [{"pattern": "x...............", "from": 17, "to": 33}]},
                       {"name": "old beat", "part": "music", "play": [{"take": [9, 17], "at": 17}]},
                       {"name": "voice", "part": "voice", "play": [{"take": [1, 9], "at": 1}]}]}


def line(name, bar, state="fault"):
    return {"name": name, "state": state, "bar": bar, "text": ""}


class Material:
    def take_drums(self, part, a, b, highpass=None):
        return {"state": "fault" if part == "music" else "ok"}


def track(score, name):
    return next((t for t in score["tracks"] if t["name"] == name), None)


def test_the_track_over_the_singer_is_silenced_in_his_section_only():
    got = engineer.take_away(_score(), Material(), [line("voice_masked", 3)])
    assert got["out"] == [{"track": "pad", "from": 1, "to": 9, "why": "voice_masked"}]
    pad = track(got["score"], "pad")
    assert pad["play"] == [{"pattern": "x...............", "from": 9, "to": 33}] and "moves" not in pad, "a rest, never a level"
    assert got["notes"] and "pad" in got["notes"][0] and _score()["tracks"][2]["play"][0]["from"] == 1


def test_the_take_that_still_holds_the_old_drums_goes_and_the_beat_stays():
    got = engineer.take_away(_score(), Material(), [line("flam", 19)])
    assert got["out"] == [{"track": "old beat", "from": 17, "to": 25, "why": "flam"}]
    assert track(got["score"], "old beat") is None, "its only play went: so does the track"
    assert track(got["score"], "kick") == track(_score(), "kick")


def test_an_effect_thin_in_mono_is_taken_out_of_its_section():
    got = engineer.take_away(_score(), Material(), [line("low_mono", 11)])
    assert got["out"] == [{"track": "fx riser", "from": 9, "to": 17, "why": "low_mono"}]
    assert [f["kind"] for f in got["score"]["fx"]] == ["crash"]


def test_what_cannot_be_taken_away_says_so_and_changes_nothing():
    for lines in ([line("loudness", 17)], [line("voice_masked", None)], [line("flam", 3)], [line("voice_masked", 3, "unsure")], []):
        got = engineer.take_away(_score(), Material(), lines)
        assert got["out"] == [] and got["score"] == _score(), lines


def test_the_singer_the_beat_and_the_bass_are_never_muted_and_a_drop_keeps_its_lead():
    score = _score()
    score["tracks"] = [t for t in score["tracks"] if t["name"] not in ("pad", "stabs", "old beat")]
    got = engineer.take_away(copy.deepcopy(score), Material(), [line("voice_masked", 19), line("pitch_clash", 19)])
    assert got["out"] == [] and got["score"] == score


def test_a_take_the_check_heard_old_drums_in_goes_though_the_song_read_calls_it_clean():
    class Clean(Material):
        def take_drums(self, part, a, b, highpass=None):
            return {"state": "unsure"}

    said = {"name": "old_drums", "state": "fault", "bar": 19, "text": "bar 19: drums of the song are heard in the take at bar 17 (track 'old beat', song bars 1 to 9)"}
    got = engineer.take_away(_score(), Clean(), [said])
    assert got["out"] == [{"track": "old beat", "from": 17, "to": 25, "why": "old_drums"}]
    unnamed = said | {"text": "bar 19: drums of the song are heard"}
    assert [o["track"] for o in engineer.take_away(_score(), Clean(), [unnamed])["out"]] == ["old beat"], "the recorded part at that bar"


def test_a_rest_cut_out_of_a_take_leaves_the_rest_of_it_where_it_stood():
    score = _score()
    score["tracks"][2] = {"name": "pad", "part": "music", "role": "texture", "play": [{"take": [1, 25], "at": 1, "fade": [1, 2]}]}
    score["sections"][0:2] = [{"name": "intro", "kind": "intro", "from": 1, "to": 9},
                              {"name": "verse 1", "kind": "verse", "from": 9, "to": 17}]
    got = engineer.take_away(score, Material(), [line("voice_masked", 11)])
    assert track(got["score"], "pad")["play"] == [{"take": [1, 9], "at": 1, "fade": [1, 0]},
                                                  {"take": [17, 25], "at": 17, "fade": [0, 2]}]


def test_a_rest_cut_out_of_a_clip_keeps_its_bars_in_step_and_leaves_no_empty_bus():
    score = _score()
    score["tracks"][2] = {"name": "pad", "sound": "pad.warm", "play": [{"pattern": "x...|..x.|...x|.x..", "from": 2, "to": 18},
                                                                      {"notes": [[1, 1, 4, "A3"], [4, 1, 4, "C4"]], "bars": 4,
                                                                       "from": 18, "to": 33}]}
    score["buses"] = {"bed": {"tracks": ["pad"]}, "keys": {"tracks": ["pad", "stabs"]}}
    got = engineer.take_away(score, Material(), [line("voice_masked", 3)])
    assert track(got["score"], "pad")["play"][0] == {"pattern": ".x..|x...|..x.|...x", "from": 9, "to": 18}, "seven bars in: its fourth bar next"
    silent = copy.deepcopy(score)
    silent["tracks"][2]["play"] = [{"notes": [[1, 1, 4, "A3"]], "bars": 4, "from": 1, "to": 9}]
    gone = engineer.take_away(silent, Material(), [line("voice_masked", 3)])
    assert track(gone["score"], "pad") is None and gone["score"]["buses"] == {"keys": {"tracks": ["stabs"]}}
