"""A short score of some bars of a longer one, which the draft reads instead of rendering the whole remix (DJAI-683)."""
from __future__ import annotations

import pytest

from djai.lean.producer import lead_level, render, short_score

from test_lean_producer_bass_line import Song, minor_song


def score():
    return {"style": "club", "bpm": 120.0, "bars": 32, "key": "C minor", "cents": 0, "chords": [[1, "Cm"], [9, "Ab"], [19, "Eb"]],
            "sections": [{"name": "verse 1", "kind": "verse", "from": 1, "to": 17, "energy": 0.4},
                         {"name": "drop 1", "kind": "drop", "from": 17, "to": 25, "energy": 1.0},
                         {"name": "out", "kind": "outro", "from": 25, "to": 33, "energy": 0.2}],
            "tracks": [{"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 25}]},
                       {"name": "fill", "sound": "snare.tight", "play": [{"pattern": "x...............|..x.............", "from": 16, "to": 20}]},
                       {"name": "keys", "sound": "synth.pluck_bright", "role": "lead",
                        "moves": {"level": [[1, -6.0, "hold"], [21, 0.0, "hold"]]},
                        "play": [{"notes": [[1, 1, 4, "C4"], [2, 1, 4, "G4"]], "bars": 2, "from": 14, "to": 24}]},
                       {"name": "voice", "part": "vocals", "play": [{"take": [1, 13], "at": 13}]},
                       {"name": "intro only", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 5}]}],
            "fx": [{"kind": "impact", "at": 17}, {"kind": "riser", "from": 9, "to": 17}], "buses": {}, "master": {"lufs": -9.0}}


def test_the_short_score_holds_only_its_bars_moved_to_bar_one():
    got = short_score.window(score(), 17, 25)
    tracks = {t["name"]: t for t in got["tracks"]}
    assert got["bars"] == 16 and set(tracks) == {"kick", "fill", "keys", "voice"}       # the renderer plays 16 bars at least
    assert tracks["kick"]["play"] == [{"pattern": "X...X...X...X...", "from": 1, "to": 9}]
    assert tracks["fill"]["play"] == [{"pattern": "..x.............|x...............", "from": 1, "to": 4}]            # its bar stays in its place
    assert tracks["keys"]["play"] == [{"notes": [[2, 1, 4, "C4"], [1, 1, 4, "G4"]], "bars": 2, "from": 1, "to": 8}]
    assert tracks["keys"]["moves"]["level"] == [[1, -6.0, "hold"], [5, 0.0, "hold"]]
    assert tracks["voice"]["play"] == [{"take": [5, 13], "at": 1}]
    assert got["chords"] == [[1, "Ab"], [3, "Eb"]] and got["fx"] == [{"kind": "impact", "at": 1}]
    assert got["sections"] == [{"name": "drop 1", "kind": "drop", "from": 1, "to": 9, "energy": 1.0},
                               {"name": "past the window", "kind": "outro", "from": 9, "to": 17, "energy": 0.0}]
    assert render.sc.check(got, {"bars": 32, "parts": ["vocals", "drums", "bass", "other"], "tunes": [], "key": "C minor"}) == []
    assert score() == score() and got["master"] == {"lufs": -9.0}


def test_a_silence_spares_only_tracks_the_window_still_holds():
    one = score()
    one["fx"] = [{"kind": "silence", "from": 20, "to": 21, "but": ["voice", "intro only", "keys"]}]
    got = short_score.window(one, 17, 25)
    assert got["fx"] == [{"kind": "silence", "from": 4, "to": 5, "but": ["voice", "keys"]}]
    assert render.sc.check(got, {"bars": 32, "parts": ["vocals", "drums", "bass", "other"], "tunes": [], "key": "C minor"}) == []


def test_a_device_listening_to_a_track_the_window_lost_is_left_out():
    one = score()
    giving = {"kind": "dynamic_eq", "key": "intro only", "hz": 2500.0, "q": 1.0, "range_db": 2.5, "ratio": 6, "threshold_db": -18}
    keys = next(t for t in one["tracks"] if t["name"] == "keys")
    keys["strip"] = [giving, {"kind": "eq", "highpass": 100}, {**giving, "key": "kick"}]
    one["buses"] = {"tune": {"tracks": ["keys"], "strip": [giving]}}
    got = short_score.window(one, 17, 25)
    assert next(t for t in got["tracks"] if t["name"] == "keys")["strip"] == [{"kind": "eq", "highpass": 100}, {**giving, "key": "kick"}]
    assert got["buses"] == {"tune": {"tracks": ["keys"], "strip": []}}
    assert keys["strip"][0] == giving                                                   # the score given is left as it was


def test_a_play_written_for_the_short_score_goes_back_to_its_bars():
    play = [{"notes": [], "bars": 1, "from": 1, "to": 9}, {"take": [5, 9], "at": 3}]
    assert short_score.back(play, 17) == [{"notes": [], "bars": 1, "from": 17, "to": 25}, {"take": [5, 9], "at": 19}]


def test_the_lead_reads_the_same_from_the_short_score_as_from_the_whole_remix():
    song, _ = minor_song(0, sections=None)
    song.bars = 32
    song.figure = [song.figure[k % 4] for k in range(32)]
    song.facts = lambda: {"bars": 32, "parts": song.parts, "tunes": [], "key": song.key}
    whole = {"style": "club", "bpm": 120.0, "bars": 32, "key": song.key, "cents": 0, "chords": [],
             "sections": [{"name": "verse 1", "kind": "verse", "from": 1, "to": 17, "energy": 0.4},
                          {"name": "drop 1", "kind": "drop", "from": 17, "to": 25, "energy": 1.0},
                          {"name": "out", "kind": "outro", "from": 25, "to": 33, "energy": 0.2}],
             "tracks": [{"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 33}]},
                        {"name": "clap", "sound": "snare.tight", "play": [{"pattern": "....X.......X...", "from": 9, "to": 25}]},
                        {"name": "keys", "sound": "synth.pluck_bright", "role": "lead",
                         "play": [{"notes": [[1, 1, 3, "C4"], [1, 5, 3, "Eb4"], [1, 11, 2, "G4"]], "bars": 1, "from": 17, "to": 25}]}],
             "fx": [], "buses": {}, "master": {"lufs": -9.0}}
    short = short_score.window(whole, 17, 25)
    full = lead_level.for_render(whole, render.render(whole, song), song)
    part = lead_level.for_render(short, render.render(short, song), song)
    assert full[0]["share_db"] == pytest.approx(part[0]["share_db"], abs=0.5)
    assert full[0]["share_db"] is not None
