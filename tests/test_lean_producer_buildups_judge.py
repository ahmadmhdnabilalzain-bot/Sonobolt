"""The build judge: a build swapped into a whole remix, and measured the way the released ones were."""
import numpy as np

from djai.lean.producer import buildups as bu, buildups_judge as judge, score

RATE = 44100
SONG = {"bars": 80, "parts": ["voice", "music", "melody"], "tunes": ["hook", "riff"]}


def remix():
    return {"bpm": 128, "bars": 40, "key": "A minor", "sections": [{"name": "all", "kind": "drop", "from": 1, "to": 41, "energy": 1}],
            "tracks": [
                {"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 33}]},
                {"name": "roll", "sound": "snare.tight", "play": [{"pattern": "xxxx............", "from": 9, "to": 17}]},
                {"name": "voice", "part": "voice", "play": [{"take": [1, 5], "at": 5}, {"take": [9, 17], "at": 9},
                                                            {"take": [17, 25], "at": 17}]}],
            "fx": [{"kind": "riser", "from": 9, "to": 17}, {"kind": "silence", "from": 16.75, "to": 17},
                   {"kind": "crash", "at": 17}, {"kind": "downlifter", "from": 33, "to": 35}]}


def test_a_build_takes_the_place_of_what_stood_in_its_bars():
    built = bu.build("toms", 9, 8)
    out = judge.into(remix(), built)
    assert score.check(out, SONG) == []
    by_name = {t["name"]: t for t in out["tracks"]}
    assert [(p["from"], p["to"]) for p in by_name["kick"]["play"]] == [(1, 9), (17, 33)]
    assert "roll" not in by_name                                              # nothing of it is left
    assert [p["at"] for p in by_name["voice"]["play"]] == [5, 17]             # the take inside the build is gone
    assert {t["name"] for t in built["tracks"]} <= set(by_name)
    kinds = [(f["kind"], f.get("at", f.get("from"))) for f in out["fx"] if "why" not in f]
    assert kinds == [("crash", 17), ("downlifter", 33)]                       # the old riser and silence are gone
    assert remix()["tracks"][0]["play"][0]["to"] == 33                        # the score given is not changed


def tone(seconds, hz, level):
    t = np.arange(int(seconds * RATE)) / RATE
    return level * np.sin(2 * np.pi * hz * t)


def test_the_figures_follow_the_released_ones_and_name_what_leaves_the_range():
    bar = 240 / 128
    body = np.concatenate([tone(3 * bar, 60, 0.3) + tone(3 * bar, 300, 0.3), tone(3 * bar, 60, 0.03) + tone(3 * bar, 1600, 0.42),
                           tone(1 * bar, 60, 0.015) + tone(1 * bar, 1600, 0.21),        # the hole: 6 dB down
                           tone(bar, 60, 0.6) + tone(bar, 1600, 0.6), np.zeros(RATE // 10)])
    mix = np.stack([body, body], axis=1).astype(np.float32)
    got = judge.figures(mix, RATE, 128, bars=7, hole=1, after=1)
    assert got["lows_db"][0] > -4 and got["lows_db"][1] < -18
    assert got["centroid_hz"][0] < 250 < 1200 < got["centroid_hz"][1]
    assert -7 < got["hole_db"] < -5
    assert got["drop_jump_db"] > 5
    said = judge.outside(got)
    assert not any("centre at the end" in line for line in judge.outside({**got, "centroid_hz": [300, 400]}))
    assert not any("hole" in line for line in said)
    assert not any("bass" in line for line in said)


def test_the_drop_s_low_end_is_reported_beside_the_build_s():
    bar = 240 / 128
    body = np.concatenate([tone(6 * bar, 1600, 0.3) + tone(6 * bar, 60, 0.01), tone(bar, 1600, 0.15),
                           tone(bar, 60, 0.5) + tone(bar, 1600, 0.3), np.zeros(RATE // 10)])
    got = judge.figures(np.stack([body, body], axis=1).astype(np.float32), RATE, 128, bars=7, hole=1, after=1)
    assert got["lows_db"][1] < -25 and got["lows_drop_db"] > -4


def test_the_quiet_build_is_not_held_against_the_driving_builds_ranges():
    found = {"lows_db": [-3, -4], "bass_under_drop_db": 2, "mid_rise_db": 1, "centroid_hz": [300, 400], "level_span_db": 1, "hole_db": 1, "drop_jump_db": 8}
    assert judge.outside(found) and judge.outside(found, "widen_then_alone") == []
    assert judge.outside(found, "toms") == judge.outside(found)


def test_a_build_whose_bass_stays_is_not_asked_to_lose_it():
    found = {"lows_db": [-3, -4], "bass_under_drop_db": 2, "mid_rise_db": 4, "centroid_hz": [300, 1600], "level_span_db": 1, "hole_db": -6, "drop_jump_db": 8.5}
    assert judge.outside(found)
    assert judge.outside(found, "toms", ["toms", "lows_stays"]) == []


def test_the_bass_is_measured_against_the_drop_s():
    bar = 240 / 128
    body = np.concatenate([tone(6 * bar, 1600, 0.3) + tone(6 * bar, 60, 0.03), tone(bar, 1600, 0.15),
                           tone(bar, 60, 0.3) + tone(bar, 1600, 0.3), np.zeros(RATE // 10)])
    got = judge.figures(np.stack([body, body], axis=1).astype(np.float32), RATE, 128, bars=7, hole=1, after=1)
    assert 18 < got["bass_under_drop_db"] < 22                                   # a tenth of the drop's low tone: 20 dB
    assert not any("bass" in line for line in judge.outside(got))
    assert any("bass" in line for line in judge.outside({**got, "bass_under_drop_db": 2.0}))
    assert not any("bass" in line for line in judge.outside({**got, "bass_under_drop_db": 2.0}, "toms", ["lows_stays"]))


def test_the_style_may_be_left_to_the_chooser(monkeypatch):
    from djai.lean.producer import styles

    monkeypatch.setattr(styles, "fits", lambda material: [("reggaeton", 0.9, "tempo"), ("club", 0.5, "")])
    assert judge.chosen_style(object(), "auto") == "reggaeton" and judge.chosen_style(object(), "house") == "house"
