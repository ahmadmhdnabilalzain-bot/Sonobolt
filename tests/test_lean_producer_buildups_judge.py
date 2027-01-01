"""The build judge: a build swapped into a whole remix, and measured the way the released ones were."""
import json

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
    assert any("centre" in line for line in said) is (abs(got["centroid_hz"][1] - 1600) > 500)
    assert not any("hole" in line for line in said)
    assert any("under 120 Hz at the start" in line for line in said)


def test_the_drop_s_low_end_is_reported_beside_the_build_s():
    bar = 240 / 128
    body = np.concatenate([tone(6 * bar, 1600, 0.3) + tone(6 * bar, 60, 0.01), tone(bar, 1600, 0.15),
                           tone(bar, 60, 0.5) + tone(bar, 1600, 0.3), np.zeros(RATE // 10)])
    got = judge.figures(np.stack([body, body], axis=1).astype(np.float32), RATE, 128, bars=7, hole=1, after=1)
    assert got["lows_db"][1] < -25 and got["lows_drop_db"] > -4


def test_the_listening_set_is_at_one_loudness_with_every_pair_in_both_orders(tmp_path):
    import soundfile as sf

    noise = np.random.default_rng(0).standard_normal((RATE * 4, 2)) * 0.1
    for name, gain in (("toms", 1.0), ("loop", 0.2)):
        sf.write(tmp_path / f"{name}.wav", noise * gain, RATE, subtype="PCM_24")
    sf.write(tmp_path / "released.wav", noise * 0.5, RATE)
    listed = judge.listening_set(tmp_path, ["toms", "loop"], [tmp_path / "released.wav"])
    assert listed == json.loads((tmp_path / "clips.json").read_text(encoding="utf-8"))
    assert {(p["first"], p["second"]) for p in listed["pairs"]} == {
        ("toms.wav", "reference_1.wav"), ("reference_1.wav", "toms.wav"), ("loop.wav", "reference_1.wav"), ("reference_1.wav", "loop.wav")}
    assert "pull" in listed["ask"] and "second" in listed["ask"]
    levels = [np.sqrt(np.mean(sf.read(tmp_path / f)[0] ** 2)) for f in ("toms.wav", "loop.wav", "reference_1.wav")]
    assert max(levels) / min(levels) < 1.02
    assert "missing" in judge.listening_set(tmp_path, ["toms"], [])


def test_the_quiet_build_is_not_held_against_the_driving_builds_ranges():
    found = {"lows_db": [-3, -4], "mid_rise_db": 1, "centroid_hz": [300, 400], "level_span_db": 1, "hole_db": 1, "drop_jump_db": 8}
    assert judge.outside(found) and judge.outside(found, "widen_then_alone") == []
    assert judge.outside(found, "toms") == judge.outside(found)


def test_a_known_bad_passage_is_heard_against_the_released_ones_and_against_every_build(tmp_path):
    import soundfile as sf

    noise = np.random.default_rng(1).standard_normal((RATE * 4, 2)) * 0.1
    for name in ("toms", "loop", "released", "refused"):
        sf.write(tmp_path / f"{name}.wav", noise, RATE, subtype="PCM_24")
    listed = judge.listening_set(tmp_path, ["toms", "loop"], [tmp_path / "released.wav"], [tmp_path / "refused.wav"])
    assert listed["bad"] == ["bad_1.wav"] and (tmp_path / "bad_1.wav").is_file()
    asked = {}
    for pair in listed["pairs"]:
        asked.setdefault(pair["against"], []).append((pair["first"], pair["second"]))
    assert len(asked["released"]) == 4 and len(asked["bad"]) == 4 and len(asked["bad_against_released"]) == 2
    for pairs in asked.values():                                        # every pair once each way round
        assert sorted(pairs) == sorted((b, a) for a, b in pairs) and len(set(pairs)) == len(pairs)
    assert ("toms.wav", "bad_1.wav") in asked["bad"] and ("bad_1.wav", "reference_1.wav") in asked["bad_against_released"]
    assert not judge.listening_set(tmp_path, ["toms"], [tmp_path / "released.wav"])["bad"]
