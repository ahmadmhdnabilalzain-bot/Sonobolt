"""``lead_level`` on made sound: the answer is known from how the sound was made."""
import types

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


def made(share_db, drums=None, voice=None, dull=False, level=0.0):
    """A score and parts where the lead stands ``share_db`` over the drums above 500 Hz. ``dull``: most of it lies below
    500 Hz (a thin lead)."""
    drums = noise(1200, 3000) if drums is None else drums
    tone = np.sin(2 * np.pi * 2000 * T)
    tone *= np.sqrt(above(drums) / above(tone) * 10 ** (share_db / 10))
    if dull:
        tone = tone + 6 * tone.std() * np.sqrt(2) * np.sin(2 * np.pi * 200 * T)
    score = {"sections": [DROP], "tracks": [{"name": "hook", "sound": "x.lead", "role": "lead", "level": level,
                                             "play": [{"tune": "hook", "from": 1, "to": 17}]},
                                            {"name": "clap", "sound": "x.clap", "role": "snare"}]}
    parts = {"hook": np.repeat(tone[:, None], 2, 1), "clap": np.repeat(drums[:, None], 2, 1)}
    if voice is not None:
        score["tracks"].append({"name": "voice", "part": "voice"})
        parts["voice"] = parts["hook"] * voice
    return score, parts


@pytest.fixture
def partner(monkeypatch):
    """The chooser offers one recorded instrument; alone it sounds as a 3 kHz tone."""
    monkeypatch.setattr(ll.instrument_fit, "best", lambda material, *a, **k: [
        {"sound": "zither.qanun", "values": {}, "play": {"under": "melody", "song": [1, 9]}}])
    return {"material": object(), "play_alone": lambda track: np.repeat(0.5 * np.sin(2 * np.pi * 3000 * T)[:, None], 2, 1)}


def share_after(score, parts, answer, partner=None):
    """The share when the answer's moves are made on the parts themselves."""
    parts, leads = dict(parts), ["hook"]
    for move in answer["moves"]:
        if added := move.get("add"):
            parts[added["name"]] = partner["play_alone"](added) * 10 ** (added["level"] / 20)
            leads.append(added["name"])
            continue
        x = parts[move["track"]]
        if bell := move.get("bell"):
            parts[move["track"]] = sosfilt(ll.rbj("bell", bell["hz"], bell["q"], bell["db"], R)[None], x, axis=0)
        else:
            parts[move["track"]] = x * 10 ** (move["level_db"] / 20)
    return 10 * np.log10(above(sum(parts[n] for n in leads).mean(1)) / above(parts["clap"].mean(1)))


def test_a_lead_that_stands_high_enough_is_not_moved():
    for share in (3.5, 8.0, 10.0):
        score, parts = made(share)
        got = ll.lead_level(score, parts, R, DROP)
        assert got["moves"] == [] and not got["fault"] and got["share_db"] == pytest.approx(share, abs=0.1)


def test_a_lead_far_over_the_drums_is_brought_down_unless_the_style_lets_it_stand_alone(monkeypatch):
    for share, down in ((14.0, 4.2), (19.0, 9.2)):
        score, parts = made(share)
        got = ll.lead_level(score, parts, R, DROP)
        assert got["moves"] == [{"step": "level", "track": "hook", "level_db": -down}] and not got["fault"]
        assert share_after(score, parts, got) == pytest.approx(share - down, abs=0.1) and got["after_db"] <= 10.0
    monkeypatch.setattr(ll, "_stands_alone", lambda score: True)
    got = ll.lead_level(*made(14.0), R, DROP)
    assert got["moves"] == [] and "stand alone" in got["say"]


def test_parts_are_read_on_both_channels_not_as_their_sum():
    score, parts = made(4.0)
    parts["hook"] = parts["hook"] * np.array([1.0, -1.0])                  # wide: its mono sum is nothing
    got = ll.lead_level(score, parts, R, DROP)
    assert got["share_db"] == pytest.approx(4.0, abs=0.1) and got["moves"] == []


def test_a_lead_with_notes_that_stays_short_takes_the_next_card_that_would_reach(monkeypatch):
    def tone(low, high):                              # the renderer evens loudness: what differs is where it lies
        def make(events, rate, values):
            t = np.arange(rate) / rate
            return np.repeat((low * np.sin(2 * np.pi * 200 * t) + high * np.sin(2 * np.pi * 2000 * t))[:, None], 2, 1)
        return make

    sounds = {name: ll.sound_registry.Sound(name, "notes", "lead", "a stand-in", tone(*parts_), "own synth")
              for name, parts_ in (("lead.now", (0.5, 0.05)), ("lead.dull", (0.5, 0.06)), ("synth.bright", (0.0, 0.5)))}
    sounds["zither.qanun"] = ll.sound_registry.Sound("zither.qanun", "notes", "lead", "a recording", tone(0.0, 0.7), "CC0")
    monkeypatch.setattr(ll.sound_registry, "sounds", lambda: sounds)
    monkeypatch.setattr(ll.instrument_fit, "best", lambda material, *a, **k: [])
    score, parts = made(-5.0, drums=noise(8000, 14000))
    score |= {"bpm": 124, "style": "club"}
    score["tracks"][0] |= {"sound": "lead.now", "play": [{"notes": [[1, 1, 4, "C4", 0.8]], "bars": 1, "from": 5, "to": 9}]}
    got = ll.lead_level(score, parts, R, DROP, types.SimpleNamespace(figure=None, tunes={}))
    assert [c["sound"] for c in got["cards"]] == ["synth.bright", "zither.qanun"]      # a made lead: made first
    assert got["cards"][0]["share_db"] > 3.5 and not got["fault"]
    assert "lead.dull" not in [c["sound"] for c in got["cards"]] and got["double"] is None
    hook = ll.apply(score, got)["tracks"][0]
    assert hook["sound"] == "synth.bright" and hook["play"] == score["tracks"][0]["play"]


def test_first_the_covering_drums_give_way_then_the_lead_comes_up_to_3_db():
    score, parts = made(1.0)
    got = ll.lead_level(score, parts, R, DROP)
    bell, level = got["moves"]
    assert bell["track"] == "clap" and bell["bell"] == {"hz": 2000.0, "db": -2.0, "q": 1.0}
    assert level["track"] == "hook" and 0 < level["level_db"] < 2.5 and not got["thin"]
    assert got["after_db"] == pytest.approx(3.2, abs=0.15) and share_after(score, parts, got) == pytest.approx(3.2, abs=0.15)


def test_the_raise_is_up_to_4_db_on_top_of_what_the_score_has():
    score, parts = made(0.0, drums=noise(8000, 14000), level=3.0)
    got = ll.lead_level(score, parts, R, DROP)
    assert got["moves"] == [{"step": "level", "track": "hook", "level_db": 3.2}] and not got["fault"]
    score["tracks"][0]["moves"] = {"level": [[1, 0.0], [5, 3.0, "hold"], [9, 0.0, "hold"]]}       # 3 dB of the 4 are used
    got = ll.lead_level(score, parts, R, DROP)
    assert got["moves"] == [{"step": "level", "track": "hook", "level_db": 1.0}] and got["fault"]


def test_still_short_after_the_raise_a_second_instrument_is_added_and_measured(partner):
    score, parts = made(-2.5, drums=noise(8000, 14000))
    got = ll.lead_level(score, parts, R, DROP, **partner)
    level, add = got["moves"]
    assert level == {"step": "level", "track": "hook", "level_db": 4.0} and got["double"] == "zither.qanun" and "(a recording)" in got["say"]
    assert add["add"]["name"] == "lead double drop 1" and add["add"]["play"] == [{"tune": "hook", "from": 5, "to": 9}]
    assert not got["fault"] and got["after_db"] >= 3.0 and got["after_db"] == pytest.approx(share_after(score, parts, got, partner), abs=0.1)


def test_a_thin_lead_is_doubled_before_it_is_raised(partner):
    score, parts = made(0.0, drums=noise(8000, 14000), dull=True)
    got = ll.lead_level(score, parts, R, DROP, **partner)
    assert got["thin"] and "add" in got["moves"][0] and "thin" in got["say"] and not got["fault"]
    assert all("level_db" not in m for m in got["moves"])                # the second instrument was enough


def test_what_even_the_second_instrument_cannot_mend_stays_an_open_fault(partner):
    score, parts = made(-14.0, drums=noise(8000, 14000))
    got = ll.lead_level(score, parts, R, DROP, **partner)
    assert got["double"] and got["fault"] and "Open fault" in got["say"]
    assert ll.lead_level(score, parts, R, DROP)["fault"]                 # no song to choose from: no partner


def test_nothing_is_raised_where_the_singer_sings(partner):
    score, parts = made(0.0, drums=noise(8000, 14000), voice=0.5)
    got = ll.lead_level(score, parts, R, DROP, **partner)
    assert got["moves"] == [] and got["fault"] and "the singer sings" in got["say"]          # no drum covers: nothing at all
    score, parts = made(0.0, voice=0.5)
    assert [m["step"] for m in ll.lead_level(score, parts, R, DROP, **partner)["moves"]] == ["level"]      # only the cut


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


def test_the_second_instrument_is_written_into_the_score_once(partner):
    score, parts = made(-2.5, drums=noise(8000, 14000))
    got = ll.lead_level(score, parts, R, DROP, **partner)
    out = ll.apply(ll.apply(score, got), got | {"moves": [m for m in got["moves"] if "add" in m]})
    assert [t["name"] for t in out["tracks"]] == ["hook", "clap", "lead double drop 1"]


def test_a_track_that_moves_its_level_its_own_way_keeps_that_move():
    score, parts = made(1.0, drums=noise(8000, 14000))
    own = [[1, -3.0], [9, 0.0, "linear"]]
    score["tracks"][0]["moves"] = {"level": own}
    got = ll.lead_level(score, parts, R, DROP)
    hook = ll.apply(score, got)["tracks"][0]
    assert hook["moves"]["level"] == own and hook["level"] == got["moves"][0]["level_db"]


class _Render:
    rate, mix = R, np.zeros((len(T), 2))

    def __init__(self, parts, limiting):
        self.tracks, self.report = parts, {"master": {"max_limiting_db": limiting}}

    def at(self, bar):
        return int((bar - DROP["from"]) / (DROP["to"] - DROP["from"]) * len(T))


@pytest.mark.parametrize("before, after, kept", [(5.01, 4.8, True), (5.01, 5.4, False), (1.0, 4.9, True), (1.0, 5.2, False)])
def test_the_change_is_kept_where_the_limiter_allows_it(before, after, kept):
    score, parts = made(1.0, drums=noise(8000, 14000))
    first = _Render(parts, before)
    out, got, answers = ll.settle(score, first, None, render_it=lambda s, m: _Render(parts, after))
    assert (out is not score) == kept == answers[0]["kept"] and (got is first) != kept
    assert out["tracks"][0].get("moves", {}).get("level") is not None if kept else out == score
    if not kept:
        assert answers[0]["fault"] and "Undone" in answers[0]["say"]
        assert (ll.AT_CAP in answers[0]["say"]) == (before >= 5.0)


def test_the_second_instrument_is_the_one_that_suits_first(monkeypatch, partner):
    offered = [{"sound": s, "values": {}, "play": {"under": "melody", "song": [1, 9]}} for s in ("guitar.nylon", "zither.qanun")]
    monkeypatch.setattr(ll.instrument_fit, "best", lambda material, *a, **k: offered)
    score, parts = made(-2.5, drums=noise(8000, 14000))
    assert ll.lead_level(score, parts, R, DROP, **partner)["double"] == "guitar.nylon"          # the chooser's order
    score["tracks"].append({"name": "tease", "sound": "zither.qanun", "play": [{"tune": "hook"}]})
    assert ll.lead_level(score, parts, R, DROP, **partner)["double"] == "zither.qanun"          # the score chose it


def take(share_db, state, level=0.0):
    """As ``made``, but what leads is a take of the song's melody; ``state``: what is known of its notes."""
    score, parts = made(share_db, drums=noise(8000, 14000), level=level)
    score["chords"] = [[1, "Am"]]
    score["tracks"][0] = {"name": "hook", "part": "melody", "role": "lead", "level": level,
                          "play": [{"take": [1, 5], "at": 5}, {"take": [1, 5], "at": 21}]}
    return score, parts, types.SimpleNamespace(figure={"state": state})


@pytest.fixture
def heard(partner):
    """Every second layer, alone, is a 3 kHz tone."""
    return partner["play_alone"]


def test_a_take_is_raised_then_doubled_by_its_own_upper_band_in_its_drop_only(heard):
    score, parts, material = take(-2.0, "unsure")
    got = ll.lead_level(score, parts, R, DROP, material, play_alone=heard)
    assert [s["step"] for s in got["steps"]] == ["level", "band"] and got["double"] == "band" and got["unsure"]
    band, pad = [m["add"] for m in got["moves"] if m["step"] == "band"]
    assert band["play"] == [{"take": [1, 5], "at": 5}] and band["strip"][0]["highpass"] == 500.0
    assert pad["sound"] == "pad.warm" and all(5 <= p["from"] and p["to"] <= 9 for p in pad["play"])
    assert not got["fault"] and "notes are unsure" in got["say"]
    assert [t["name"] for t in ll.apply(score, got, ("level",))["tracks"]] == ["hook", "clap"]
    assert [t["name"] for t in ll.apply(score, got)["tracks"]] == ["hook", "clap", "hook band drop 1", "hook pad drop 1"]


def test_no_instrument_plays_a_take_whose_notes_are_unsure(partner):
    for state, asked in (("unsure", False), ("sure", True)):
        score, parts, material = take(-14.0, state)
        got = ll.lead_level(score, parts, R, DROP, material, play_alone=partner["play_alone"])
        assert got["fault"] and (("partner" in [s["step"] for s in got["steps"]]) == asked), state


def test_a_thin_take_gets_its_band_before_it_is_turned_up(heard):
    score, parts, material = take(0.0, "sure")
    parts["hook"] = parts["hook"] + 8 * parts["hook"].std() * np.sin(2 * np.pi * 200 * T)[:, None]
    got = ll.lead_level(score, parts, R, DROP, material, play_alone=heard)
    assert got["thin"] and got["steps"][0]["step"] == "band"


def test_the_band_takes_only_what_of_a_take_sounds_inside_the_drop():
    track = {"name": "hook", "part": "melody", "play": [{"take": [1, 9], "at": 1}, {"take": [11, 19], "at": 7},
                                                        {"take": [1, 3], "at": 9}]}
    score = {"chords": [], "tracks": [track]}
    band = ll._band_layers(score, track, DROP)[0]                       # the drop is bars 5 to 9
    assert band["play"] == [{"take": [5, 9], "at": 5}, {"take": [11, 13], "at": 7}]
    track["play"] = [{"take": [1, 5], "at": 1, "stretch": 2}]
    assert ll._band_layers(score, track, DROP)[0]["play"] == [{"take": [3, 5], "at": 5, "stretch": 2}]


def test_a_made_lead_with_notes_gets_the_synth_builder_s_double(monkeypatch):
    monkeypatch.setattr(ll.instrument_fit, "best", lambda material, *a, **k: [])
    score, _ = made(0.0)
    score |= {"bpm": 124, "style": "club"}
    score["tracks"][0] |= {"sound": "lead.supersaw", "play": [{"notes": [[1, 1, 2, "C4", 0.8], [1, 5, 2, "E4", 0.8]], "bars": 1,
                                                               "from": 5, "to": 9}]}
    found = ll._partners(score, score["tracks"][:1], DROP, types.SimpleNamespace(figure=None, tunes={}))
    assert [t["sound"] for t in found] == ["synth.pluck_bright", "synth.reed_loud"]          # plucked: the pluck first
    assert [n[3] for n in found[0]["play"][0]["notes"]] == [72, 76] and found[0]["name"] == "lead double drop 1"   # an octave up


def test_the_band_stops_at_the_aim_unless_the_tone_still_falls_clearly():
    share = lambda g: 5.5 + g                                       # each dB of the band is a dB of the share
    gain, why = ll._band_gain(share, lambda g: 30.0)                # the tone does not care
    assert gain == pytest.approx(-2.3, abs=0.11) and why == "stopped at the aim"
    gain, why = ll._band_gain(share, lambda g: 30.0 - 2 * g)       # a louder band mends it: 2 dB a step
    assert gain == 0.0 and "still fell" in why
    gain, why = ll._band_gain(share, lambda g: 30.0 - 0.5 * g)     # too little to pay for it
    assert gain == pytest.approx(-2.3, abs=0.11)
    assert ll._band_gain(lambda g: 2.0 + g, lambda g: 30.0) == (0.0, "at the synth builder's level")


def test_a_drop_without_a_lead_says_so_and_moves_nothing():
    score, parts = made(1.0)
    score["tracks"][0] |= {"role": "chords", "play": [{"pattern": "x", "from": 5, "to": 9}]}
    got = ll.lead_level(score, parts, R, DROP)
    assert got["moves"] == [] and "no lead in this drop" in got["say"] and not got["fault"]


def test_the_made_lead_this_song_gets_is_tried_first(monkeypatch):
    monkeypatch.setattr(ll.instrument_fit, "best", lambda material, *a, **k: [])
    monkeypatch.setattr(ll.tone_sets, "card", lambda material: ll.tone_sets.Card(7, low=60, high=64))
    monkeypatch.setattr(ll.tone_sets, "choose", lambda style, card: {"lead": "synth.reed_loud", "pad": "pad.atmos"})
    score, _ = made(0.0)
    score |= {"bpm": 124, "style": "club"}
    score["tracks"][0] |= {"sound": "lead.supersaw", "play": [{"notes": [[1, 1, 2, "C4", 0.8], [1, 5, 2, "E4", 0.8]], "bars": 1,
                                                               "from": 5, "to": 9}]}
    found = ll._partners(score, score["tracks"][:1], DROP, types.SimpleNamespace(figure=None, tunes={}))
    assert [t["sound"] for t in found][:2] == ["synth.reed_loud", "synth.pluck_bright"]


def test_with_an_aim_a_lead_over_the_floor_is_raised_to_it_and_nothing_else_is_touched(partner):
    """The draft aims over the floor, for what later steps take. Over the floor no drum is cut and nothing is added."""
    score, parts = made(3.5)                                              # the drums cover the lead's band
    got = ll.lead_level(score, parts, R, DROP, aim=4.5, **partner)
    assert [(m["step"], m["track"]) for m in got["moves"]] == [("level", "hook")] and not got["fault"] and got["want_db"] == 4.5
    assert got["moves"][0]["level_db"] == pytest.approx(1.0, abs=0.11)
    assert ll.lead_level(*made(4.6), R, DROP, aim=4.5)["moves"] == []
    sung = made(3.5, voice=0.5)
    assert ll.lead_level(*sung, R, DROP, aim=4.5)["moves"] == []          # the singer sings: what stands is enough
