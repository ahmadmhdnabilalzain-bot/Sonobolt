"""``lead_level`` on made sound: the answer is known from how the sound was made."""
import numpy as np
import pytest
from scipy.signal import butter, sosfilt

from djai.lean.producer import lead_level as ll

R = 44_100
DROP = {"name": "drop 1", "kind": "drop", "from": 5, "to": 9}
T = np.arange(2 * R) / R


def above(x):
    return float(np.mean(sosfilt(butter(4, 500, "highpass", fs=R, output="sos"), x) ** 2))


def noise(low, high, seed=3):
    return sosfilt(butter(4, [low, high], "bandpass", fs=R, output="sos"), np.random.default_rng(seed).standard_normal(len(T)))


def made(share_db, drums=None, voice=None, level=0.0):
    """A score and parts where the lead (a 2 kHz tone) stands ``share_db`` over the drums above 500 Hz."""
    drums = noise(1200, 3000) if drums is None else drums
    tone = np.sin(2 * np.pi * 2000 * T)
    tone *= np.sqrt(above(drums) / above(tone) * 10 ** (share_db / 10))
    score = {"sections": [DROP], "tracks": [{"name": "hook", "sound": "x.lead", "role": "lead", "level": level},
                                            {"name": "clap", "sound": "x.clap", "role": "snare"}]}
    parts = {"hook": np.repeat(tone[:, None], 2, 1), "clap": np.repeat(drums[:, None], 2, 1)}
    if voice is not None:
        score["tracks"].append({"name": "voice", "part": "voice"})
        parts["voice"] = parts["hook"] * voice
    return score, parts


def share_after(score, parts, answer):
    """The share when the answer's moves are made on the parts themselves."""
    parts = dict(parts)
    for move in answer["moves"]:
        x = parts[move["track"]]
        if bell := move.get("bell"):
            parts[move["track"]] = sosfilt(ll.rbj("bell", bell["hz"], bell["q"], bell["db"], R)[None], x, axis=0)
        else:
            parts[move["track"]] = x * 10 ** (move["level_db"] / 20)
    return 10 * np.log10(above(parts["hook"].mean(1)) / above(parts["clap"].mean(1)))


def test_a_lead_that_stands_high_enough_is_not_moved():
    for share in (3.5, 8.0, 14.0):
        score, parts = made(share)
        got = ll.lead_level(score, parts, R, DROP)
        assert got["moves"] == [] and not got["thin"] and got["share_db"] == pytest.approx(share, abs=0.1)
    assert "only a remark" in got["say"]


def test_first_the_covering_drums_give_way_then_the_lead_comes_up_to_4_db():
    score, parts = made(1.0)
    got = ll.lead_level(score, parts, R, DROP)
    bell, level = got["moves"]
    assert bell["track"] == "clap" and bell["bell"] == {"hz": 2000.0, "db": -2.0, "q": 1.0}
    assert level["track"] == "hook" and 0 < level["level_db"] < 3.0        # the cut did part of the 3 dB
    assert got["after_db"] == pytest.approx(4.0, abs=0.15) and share_after(score, parts, got) == pytest.approx(4.0, abs=0.15)


def test_drums_that_do_not_cover_are_left_and_only_the_lead_comes_up():
    score, parts = made(1.0, drums=noise(8000, 14000))
    got = ll.lead_level(score, parts, R, DROP)
    assert [m["track"] for m in got["moves"]] == ["hook"] and got["moves"][0]["level_db"] == pytest.approx(3.0, abs=0.11)


def test_a_lead_is_never_raised_past_4_and_a_thin_one_is_said():
    score, parts = made(-9.0, drums=noise(8000, 14000))
    got = ll.lead_level(score, parts, R, DROP)
    assert got["moves"] == [{"track": "hook", "level_db": 4.0}] and got["thin"] and "too thin" in got["say"]
    score, parts = made(-1.0, drums=noise(8000, 14000), level=3.0)
    got = ll.lead_level(score, parts, R, DROP)
    assert got["moves"] == [{"track": "hook", "level_db": 1.0}] and got["thin"]


def test_a_drop_the_singer_leads_is_left_alone():
    score, parts = made(-6.0, voice=1.5)
    got = ll.lead_level(score, parts, R, DROP)
    assert got["leader"] == "voice" and got["moves"] == [] and "left alone" in got["say"]


def test_the_answer_is_written_into_the_score_once_and_only_in_its_drop():
    score, parts = made(1.0)
    got = ll.lead_level(score, parts, R, DROP)
    out = ll.apply(score, got)
    hook, clap = out["tracks"][0], out["tracks"][1]
    up = got["moves"][1]["level_db"]
    assert hook["moves"]["level"] == [[1, 0.0], [5, up, "hold"], [9, 0.0, "hold"]]
    assert [b[1] for s in clap["strip"] if s["kind"] == "eq" for b in s.get("bands", []) if b[0] == 2000.0] == [-2.0]
    again = ll.apply(out, got | {"moves": got["moves"][:1]})
    assert again["tracks"][1]["strip"] == clap["strip"] and score["tracks"][0].get("moves") is None
    assert ll._level_now(hook, 5) == up and ll._level_now(hook, 9) == 0.0


def test_a_lead_track_that_is_silent_in_the_drop_is_not_touched():
    score, parts = made(1.0, drums=noise(8000, 14000))
    score["tracks"].append({"name": "tease", "sound": "x.lead", "role": "lead"})
    parts["tease"] = np.zeros_like(parts["hook"])
    assert [m["track"] for m in ll.lead_level(score, parts, R, DROP)["moves"]] == ["hook"]


def test_a_track_that_moves_its_level_its_own_way_keeps_that_move():
    score, parts = made(1.0, drums=noise(8000, 14000))
    own = [[1, -3.0], [9, 0.0, "linear"]]
    score["tracks"][0]["moves"] = {"level": own}
    got = ll.lead_level(score, parts, R, DROP)
    hook = ll.apply(score, got)["tracks"][0]
    assert hook["moves"]["level"] == own and hook["level"] == got["moves"][0]["level_db"]
