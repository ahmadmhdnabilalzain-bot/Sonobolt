"""The standards desk and the engineer's loop: every target has a range, a source and a sureness; a made fault is named
with its trouble word; a move is kept only when the render comes out better, and it is written down."""
import copy
import json
import types

import numpy as np
import pytest
from scipy.signal import sosfilt

from djai.lean.daw.devices import rbj

from djai.lean.producer import engineer, gate, mix, passage, recorded, score as sc, standards

RATE = 44_100
NEEDED = {"slope", "low_mid", "sub", "peak_over_average", "loudness", "limiting", "clip", "true_peak", "low_side", "correlation",
          "mono_loss", "verse_under_drop", "voice_over_music", "voice_masked", "kick_over_bass", "reverb_predelay", "reverb_highpass",
          "attack", "lead_over_drums", "leader_loudest", "drop_over_build", "bass_out", "one_track_peaks", "later_drop", "third_mono_loss",
          "between_kicks"}


def test_every_standard_has_a_range_a_source_and_a_sureness():
    rows = standards.table()["standard"]
    assert {r["id"] for r in rows} == NEEDED
    for r in rows:
        assert ("low" in r or "high" in r) and r["source"] and r["sure"] in standards.WEIGHT and r["scale"] > 0, r["id"]
        assert r["how"] and r["ours"] and r["recordings"] >= 0 and "unit" in r, r["id"]
        assert r["recordings"] in (0, 7, standards.releases()["recordings"]), "the releases, the seven read remixes, or none"
        for word in (r.get("low_trouble"), r.get("high_trouble")):
            assert word is None or word in mix.words(), f"{r['id']}: no trouble word {word}"
        for low, high in r.get("by_style", {}).values():
            assert low < high
    assert standards.standard("loudness", "club")["aim"] == -9.0


def test_the_range_of_the_tone_comes_from_many_releases_not_from_one_remix():
    assert standards.releases()["recordings"] >= 100
    low, high = standards.third_range()
    assert len(low) == len(high) == len(passage.CENTRES) and all(b - a >= 2 * standards.table()["tone"]["tolerance_db"]
                                                                 for a, b in zip(low, high))
    assert all(w in mix.words() for pair in standards.REGION_WORDS.values() for w in pair)


# ------------------------------------------------------------------------------------------------ a made mix
def _noise_of(levels, seed, seconds):
    """Noise with the third-octave levels ``levels`` (dB of its whole power), the same in both channels."""
    n = int(seconds * RATE)
    spec = np.fft.rfft(np.random.default_rng(seed).standard_normal(n))
    hz = np.fft.rfftfreq(n, 1 / RATE)
    shape = np.zeros(len(hz))
    for centre, level in zip(passage.CENTRES, levels):
        here = (hz >= centre * 2 ** (-1 / 6)) & (hz < centre * 2 ** (1 / 6))
        shape[here] = 10 ** (level / 20) / max(np.sqrt(np.mean(np.abs(spec[here]) ** 2)) * np.sqrt(here.sum()), 1e-9)
    x = np.fft.irfft(spec * shape, n)
    x = (0.15 * x / np.sqrt(np.mean(x ** 2))).astype(np.float32)
    return np.stack((x, x), axis=1)


MIDDLE = [row[1] for row in standards.releases()["thirds_db"]]


def _desk(score, material):
    """A stand-in renderer: a drop of a bed shaped like the releases' middle and a voice, a verse of the same, quieter.
    Levels, level moves and the engineer's bells act; the master only says what it was asked."""
    seconds = 16.0
    rows, tracks = {}, {}
    for t in score["tracks"]:
        role = {"kick": "kick", "bass": "bass", "bed": "chords", "voice": "voice", "hook": "lead"}[t["name"]]
        x = material[t["name"]].copy()
        for step in t.get("strip") or []:
            if step["kind"] == "eq":
                spec = np.fft.rfft(x, axis=0)
                hz = np.fft.rfftfreq(len(x), 1 / RATE) + 1e-3
                for centre, db, _ in step.get("bands", []):
                    spec *= (10 ** (db * np.exp(-0.5 * (np.log2(hz / centre) / 0.6) ** 2) / 20))[:, None]
                x = np.fft.irfft(spec, len(x), axis=0).astype(np.float32)
        gain = np.full((len(x), 1), 10 ** (float(t.get("level", 0)) / 20), np.float32)
        for bar, db, *_ in (t.get("moves") or {}).get("level") or []:           # each point holds from its bar on
            gain[int((bar - 1) * RATE * seconds / 8):] = 10 ** ((float(t.get("level", 0)) + db) / 20)
        x *= gain
        for step in t.get("strip") or []:
            if step["kind"] == "midside":                                       # the engineer's bells on the sides
                mid, side = (x[:, 0] + x[:, 1]) / 2, (x[:, 0] - x[:, 1]) / 2
                for hz, db, q in step.get("side_bands", []):
                    side = sosfilt(rbj("bell", hz, q, db, RATE)[None], side)
                for hz, db, q in step.get("mid_bands", []):                    # and what is given back to the middle
                    mid = sosfilt(rbj("bell", hz, q, db, RATE)[None], mid)
                x = np.stack((mid + side, mid - side), axis=1).astype(np.float32)
        tracks[t["name"]], rows[t["name"]] = x, {"role": role}
    mixed = sum(tracks.values())
    return types.SimpleNamespace(rate=RATE, mix=mixed, tracks=tracks, at=lambda bar: int((bar - 1) * RATE * seconds / 8),
                                 report={"tracks": rows, "master": {"max_limiting_db": 1.0, "true_peak_dbtp": -1.0}})


SCORE = {"style": "club", "sections": [{"name": "drop 1", "kind": "drop", "from": 1, "to": 5},
                                       {"name": "verse 1", "kind": "verse", "from": 5, "to": 9}],
         "tracks": [{"name": "kick", "sound": "kick.punch"}, {"name": "bass", "sound": "bass.sub"}, {"name": "bed", "sound": "pad.warm"},
                    {"name": "voice", "part": "voice"}],
         "master": {"lufs": -9.0}}


def _material(harsh_db=0.0):
    levels = [v + (harsh_db if 2000 <= c <= 5000 else 0) for c, v in zip(passage.CENTRES, MIDDLE)]
    gain = np.ones((16 * RATE, 1), np.float32)
    gain[8 * RATE:] = 0.7
    t = np.arange(16 * RATE) / RATE
    tone = lambda hz, a: np.repeat((a * np.sin(2 * np.pi * hz * t)).astype(np.float32)[:, None], 2, axis=1) * gain
    return {"kick": tone(56, 0.03), "bass": tone(84, 0.02), "bed": _noise_of(levels, 1, 16) * gain,
            "voice": _noise_of([v - 6 for v in MIDDLE], 2, 16) * gain}


def test_a_made_fault_is_named_where_it_is():
    score, material = copy.deepcopy(SCORE), _material(harsh_db=12.0)
    got = standards.measure(score, _desk(score, material))
    faults = standards.judge(score, got)
    harsh = [f for f in faults if f["id"] == "tone" and f["region"] == "2 to 5 kHz"]
    assert harsh and harsh[0]["off"] > 0 and harsh[0]["trouble"] == "harsh" and harsh[0]["where"] == "drop 1"
    assert not any(f["id"] == "clip" for f in faults), "the club chain clips 3 dB, which is allowed"
    assert "-> harsh" in standards.line(harsh[0])
    assert "standards:" in standards.report(score, _desk(score, material))
    assert "no drop" in standards.report({"sections": [], "tracks": score["tracks"]}, _desk(score, material))


def test_the_loop_moves_measures_again_and_writes_it_down():
    score, material = copy.deepcopy(SCORE), _material(harsh_db=12.0)
    got = engineer.improve(score, material, render_it=_desk)
    assert got["weights"][-1] < got["weights"][0] and len(got["weights"]) <= engineer.ROUNDS + 1
    assert got["weights"] == sorted(got["weights"], reverse=True), "only rounds that got better are kept"
    assert any(n.startswith("round ") for n in got["notes"]) and all(n.startswith(("round ", "not kept: ")) for n in got["notes"])
    assert got["score"]["master"]["why"] and score == SCORE, "the score given is left as it was"
    bed = next(t for t in got["score"]["tracks"] if t["name"] == "bed")
    eq = [s for s in bed["strip"] if s.get("why") == engineer.MARK and s["kind"] == "eq"]
    assert eq and any(db < 0 and 1800 <= hz < 5700 for hz, db, _ in eq[0]["bands"])


def test_a_round_that_is_no_better_is_taken_back():
    score, material = copy.deepcopy(SCORE), _material(harsh_db=12.0)
    calls = []

    def deaf(s, m):                       # a renderer on which no move does anything
        calls.append(s)
        return _desk(copy.deepcopy(SCORE), m)

    got = engineer.improve(score, material, render_it=deaf)
    assert got["notes"] == [] and got["score"] == SCORE and len(calls) <= 4      # the floor's own step, then the round


def test_the_master_is_not_asked_louder_when_the_limiter_is_already_at_work():
    quiet = [{"id": "loudness", "off": -2.0, "severity": 2.0}]
    score = {"style": "club", "master": {"lufs": -10.5}}
    assert engineer._master_move(score, quiet, {"master": {"max_limiting_db": 4.6}}) is None
    move = engineer._master_move(score, quiet, {"master": {"max_limiting_db": 1.0}})
    changed = engineer.apply(score, [(move[0], move[1], move[2], move[3])])
    assert -10.5 < changed["master"]["lufs"] <= -9.0, "up, and never past the aim"
    assert engineer._master_move(score, quiet, {"master": {"max_limiting_db": 1.0, "reached": False}}) is None, "held back already"
    hard = engineer._master_move(score, [{"id": "limiting", "off": 2.0, "severity": 2.0}], {"master": {"max_limiting_db": 7.0}})
    assert engineer.apply(score, [hard])["master"]["lufs"] < -12


@pytest.mark.parametrize("kind", ["eq", "width"])
def test_the_strip_the_engineer_writes_is_one_the_score_takes(kind):
    score = {"style": "club", "tracks": [{"name": "bed", "sound": "pad.warm"}]}
    step = engineer._device(score, "bed", "chords", kind)
    assert step["why"] == engineer.MARK and len(score["tracks"][0]["strip"]) > 1, "the usual chain stays"
    assert engineer._device(score, "bed", "chords", kind) is step, "one device of a kind"
    if kind == "eq":
        engineer._bell(score, "bed", "chords", 2540, -3.0)
        engineer._bell(score, "bed", "chords", 2540, -3.0)
        assert step["bands"] == [[2540, -6.0, 0.7]], "one wide bell, added up"
    assert sc._strip(score["tracks"][0]) == []


def test_the_limiters_cap_is_a_rule_the_last_round_keeps():
    score, material = copy.deepcopy(SCORE), _material()

    def limited(s, m):                    # a limiter that takes 7 dB at -8.5 and 1 dB for each dB louder
        out = _desk(s, m)
        out.report["master"]["max_limiting_db"] = 7.0 + (s["master"]["lufs"] + 8.5)
        return out

    got = engineer.improve(score, material, render_it=limited)
    assert got["measured"]["master"]["max_limiting_db"] <= standards.standard("limiting")["high"]
    assert got["score"]["master"]["lufs"] < -10 and len(got["weights"]) <= engineer.ROUNDS + 1


def test_peaks_are_clipped_only_when_the_limiter_is_over_its_cap():
    score = {"style": "club", "tracks": [{"name": "kick", "sound": "kick.punch"}, {"name": "bed", "sound": "pad.warm"}]}
    got = {"roles": {"kick": "kick", "bed": "chords"}, "peaks": {"kick": -2.0, "bed": -1.0}, "master": {"max_limiting_db": 7.0},
           "passages": []}
    over = [{"id": "limiting", "where": "the master", "off": 2.0, "severity": 2.0, "value": 7.0}]
    moves = engineer.propose(score, over, got)
    assert {m[0] for m in moves} == {"master", "density"}
    changed = engineer.apply(score, moves)
    clip = [d for d in changed["tracks"][0]["strip"] if d.get("why") == engineer.MARK]
    assert clip and clip[0]["kind"] == "clip" and "strip" not in changed["tracks"][1]
    assert not [m for m in engineer.propose(changed, over, got) if m[0] == "density"], "once"
    assert sc._strip(changed["tracks"][0]) == []
    quiet = [{"id": "loudness", "where": "drop", "off": -3.0, "severity": 3.0, "value": -12.5}]
    assert "density" not in {m[0] for m in engineer.propose(score, quiet, got)}, "never for loudness: loudness gives way"


def test_soft_hits_and_a_build_that_keeps_its_bass_are_named():
    got = {"roles": {}, "peaks": {}, "master": {}, "masked_bars": 0, "passages": [
        {"kind": "build", "name": "build", "lufs": -10.0, "mix": {}, "tracks": {}},
        {"kind": "drop", "name": "drop", "lufs": -9.0, "tracks": {}, "attack": 2.5, "bass_out_db": 1.0,
         "mix": {"thirds_db": MIDDLE, "slope_db_oct": -0.8, "low_mid_db": -6.0, "sub_db": -20.0, "peak_over_average_db": 11.0,
                 "low_side_db": -20.0, "correlation": 0.8, "mono_loss_db": -0.5}}]}
    faults = {f["id"]: f for f in standards.judge({"style": "club", "tracks": []}, got)}
    assert faults["attack"]["value"] == 2.5 and faults["drop_over_build"]["value"] == 1.0 and faults["bass_out"]["value"] == 1.0
    assert faults["bass_out"]["trouble"] == "the drop is weaker than the break"


def test_the_attack_of_a_hit_is_measured_as_the_standard_says():
    click = np.zeros((2 * RATE, 2), np.float32)
    n = RATE // 50
    for at in range(RATE // 4, 2 * RATE - n, RATE // 2):
        click[at:at + n] = (0.8 * np.exp(-np.arange(n) / (RATE * 0.004)) * np.sin(2 * np.pi * 200 * np.arange(n) / RATE))[:, None]
    click += (0.002 * np.random.default_rng(0).standard_normal((2 * RATE, 1))).astype(np.float32)
    at = passage.hits(click, RATE)
    assert len(at) == 4 and all(abs(a - (250 + 500 * k)) <= 6 for k, a in enumerate(at))
    sharp = passage.attack(click, at, RATE)
    dulled = passage.attack(np.clip(click, -0.05, 0.05) + 0.05 * np.random.default_rng(1).standard_normal((2 * RATE, 1)).astype(np.float32),
                            at, RATE)
    assert sharp > 20 and dulled < sharp - 10
    assert passage.attack(click, [], RATE) is None and passage.hits(np.zeros((RATE, 2), np.float32), RATE) == []


def test_the_one_who_leads_the_drop_stands_over_the_drums():
    score, material = copy.deepcopy(SCORE), _material()
    material["kick"] = material["kick"] + _noise_of(MIDDLE, 3, 16) * 0.5            # drums with a middle and a top
    got = standards.measure(score, _desk(score, material))
    drop = next(p for p in got["passages"] if p["kind"] == "drop")
    assert standards.leader(drop, got["roles"]) == "voice", "no lead track: the singer leads"
    material["voice"] = material["voice"] * 0.1
    got = standards.measure(score, _desk(score, material))
    faults = {f["id"]: f for f in standards.judge(score, got)}
    assert faults["lead_over_drums"]["off"] < 0 or faults["leader_loudest"]["off"] < 0
    moves = engineer.propose(score, list(faults.values()), got)
    raised = engineer.apply(score, [m for m in moves if m[0] == ("leader", "drops")])
    voice = next(t for t in raised["tracks"] if t["name"] == "voice")
    assert voice["moves"]["level"][1][1] > 0 and voice["moves"]["level"][2] == [5, 0.0, "hold"], "in the drops only"


def test_a_tune_that_leads_under_the_drums_is_lifted_as_lead_level_answers():
    score = {"style": "club", "sections": [{"name": "drop 1", "kind": "drop", "from": 1, "to": 5}], "master": {"lufs": -8.5},
             "tracks": [{"name": "kick", "sound": "kick.punch"}, {"name": "hook", "sound": "lead.supersaw", "role": "lead"}]}
    drums = _noise_of([v if 1000 <= c <= 4000 else -80 for c, v in zip(passage.CENTRES, MIDDLE)], 3, 16)
    tune = _noise_of([v if 1250 <= c <= 2500 else -80 for c, v in zip(passage.CENTRES, MIDDLE)], 4, 16)
    material = {"kick": drums, "hook": tune * 10 ** (1 / 20)}                   # the tune stands 1 dB over the drums
    got = engineer.improve(score, material, rounds=4, render_it=_desk)
    told = " ".join(got["notes"])
    assert "the lead stands +1.0 dB over the drums" in told and got["lead"][0]["leader"] == "lead", got["report"]
    assert not [f for f in got["faults"] if f["id"] == "lead_over_drums"], got["report"]


WIDE_HZ = passage.CENTRES[22]                                                   # the 8 kHz third


def _wide_third(seed):
    """Noise in the 8 kHz third only whose side is as loud as its middle and half again."""
    only = [0 if c == WIDE_HZ else -80 for c in passage.CENTRES]
    mid, side = _noise_of(only, seed, 16)[:, 0] * 0.3, _noise_of(only, seed + 1, 16)[:, 0] * 0.45
    return np.stack((mid + side, mid - side), axis=1).astype(np.float32)


def test_each_third_octave_has_its_loss_in_mono_and_a_silent_one_has_none():
    wide = passage.figures(_noise_of(MIDDLE, 7, 4) + _wide_third(8)[:4 * RATE], RATE)["mono_thirds_db"]
    assert wide[22] < -1.0 and all(v > -0.1 for k, v in enumerate(wide) if k < 19 and v is not None)
    alone = passage.figures(_wide_third(8), RATE)["mono_thirds_db"]
    assert alone[22] == pytest.approx(-5.1, abs=0.6) and alone[3] is None


def test_the_track_that_loses_a_third_in_mono_is_named_and_narrowed_there_until_it_holds():
    score = {"style": "club", "sections": [{"name": "build", "kind": "build", "from": 1, "to": 5}], "master": {"lufs": -8.5},
             "tracks": [{"name": "kick", "sound": "kick.punch"}, {"name": "bed", "sound": "pad.warm"}]}
    material = {"kick": _noise_of(MIDDLE, 3, 16), "bed": _wide_third(11)}
    got = standards.measure(score, _desk(score, material))
    faults = [f for f in standards.judge(score, got) if f["id"] == "third_mono_loss"]
    assert [f["where"] for f in faults] == ["build"] and faults[0]["hz"] == 8063 and faults[0]["value"] < -1.0
    assert "8063 Hz" in standards.line(faults[0])
    moves = engineer.propose(score, faults, got)
    assert [m[0] for m in moves] == [("mono third", "bed", 8063)] and "bed" in moves[0][2] and "8063 Hz" in moves[0][2]
    narrowed = engineer.apply(score, moves)
    step = next(d for d in narrowed["tracks"][1]["strip"] if d["kind"] == "midside")
    assert step["side_bands"] == [[8063.0, -6.0, 4.32]] and "width" not in step
    (hz, given, q), = step["mid_bands"]
    assert hz == 8063.0 and 0.5 < given <= 6.0 and q == 4.32, "the level taken there is given back to the middle"
    was, now = _desk(score, material).tracks["bed"], _desk(narrowed, material).tracks["bed"]
    assert abs(10 * np.log10(np.mean(now ** 2) / np.mean(was ** 2))) < 0.6
    held = engineer.improve(score, material, rounds=5, render_it=_desk)
    assert not [f for f in held["faults"] if f["id"] == "third_mono_loss"], held["report"]


def test_a_loss_that_no_track_holds_is_said_and_nothing_is_moved():
    score = {"style": "club", "sections": [{"name": "drop 1", "kind": "drop", "from": 1, "to": 5}], "master": {"lufs": -8.5},
             "tracks": [{"name": "kick", "sound": "kick.punch"}]}
    material = {"kick": _noise_of(MIDDLE, 3, 16)}

    def returns(s, m):
        out = _desk(s, m)
        out.mix = out.mix + _wide_third(11)                                     # a return: in the mix, in no track
        return out

    got = standards.measure(score, returns(score, material))
    faults = [f for f in standards.judge(score, got) if f["id"] == "third_mono_loss"]
    assert faults and engineer.propose(score, faults, got) == []


def test_a_clipper_gone_too_deep_is_held():
    got = {"roles": {}, "peaks": {}, "master": {"clip_db": 4.0, "max_limiting_db": 4.9}, "passages": []}
    score = {"style": "house", "sections": [], "tracks": [], "master": {"lufs": -9.0}}
    faults = standards.judge(score, got | {"masked_bars": 0})
    assert [f["id"] for f in faults] == ["clip"]
    assert engineer.apply(score, engineer.propose(score, faults, got))["master"] == {"lufs": -9.0, "clip_db": 3.0}
    assert sc.CLIP_DB[0] <= 3.0 <= sc.CLIP_DB[1]


def test_the_finish_line_of_the_board_is_said_line_by_line():
    score, material = copy.deepcopy(SCORE), _material(harsh_db=12.0)
    got = standards.measure(score, _desk(score, material))
    told = engineer.summary(got)
    assert len(told["finish_line"]) == 6 and told["thirds_beyond_the_range_db"] > 0
    assert told["finish_line"]["third octaves within 3 dB of the releases' range"] is False
    assert engineer.summary({"passages": []}) == {}


def test_a_squashed_mix_with_an_idle_limiter_gets_less_clipping_not_less_loudness():
    got = {"roles": {"kick": "kick"}, "peaks": {"kick": -1.0}, "master": {"clip_db": 3.0, "max_limiting_db": 0.2}, "passages": []}
    score = {"style": "club", "tracks": [{"name": "kick", "sound": "kick.punch"}], "master": {"lufs": -8.5}}
    faults = [{"id": "attack_loss", "where": "drop", "off": 2.0, "severity": 2.0, "value": 3.0},
              {"id": "peak_over_average", "where": "drop", "off": -1.5, "severity": 1.5, "value": 7.5}]
    moves = engineer.propose(score, faults, got)
    assert [m[0] for m in moves] == ["clip"]
    assert engineer.apply(score, moves)["master"] == {"lufs": -8.5, "clip_db": 2.0}
    assert engineer.propose(score, faults[:1], got) == [], "the attack figure drives nothing by itself"
    at_work = got | {"master": {"clip_db": 0.0, "max_limiting_db": 4.0}}
    assert [m[0] for m in engineer.propose(score, faults, at_work)] == ["master"]


def test_soft_hits_take_the_clipper_back():
    got = {"roles": {}, "peaks": {}, "master": {"clip_db": 2.5, "max_limiting_db": 0.7}, "passages": []}
    soft = {"id": "attack", "where": "drop", "off": -2.0, "severity": 2.0, "value": 3.0}
    score = {"style": "club", "tracks": [], "master": {"lufs": -8.5}}
    assert engineer.apply(score, engineer.propose(score, [soft], got))["master"] == {"lufs": -8.5, "clip_db": 1.5}


def test_one_call_mends_a_score_and_says_what_it_could_not():
    score, material = copy.deepcopy(SCORE), _material(harsh_db=12.0)
    got = engineer.mend(score, material, render_it=_desk)
    assert got["score"] != score and got["notes"] and "standards:" in got["report"]
    assert [r["mark"] for r in got["table"]] == [m[0] for m in engineer.MARKS]
    assert all(r["before"] is not None and r["after"] is not None for r in got["table"] if r["mark"] != "attack of the hits on the finished mix")
    assert len(got["unmet"]) == sum(r["met"] is False for r in got["table"]) and all(line.startswith("not met: ") for line in got["unmet"])
    empty = engineer.mend({"tracks": score["tracks"], "sections": []}, material, render_it=_desk)
    assert empty["unmet"] == ["not measured: the score has no drop"]


def test_a_quiet_drop_with_room_gets_its_peakiest_bus_clipped_and_keeps_the_usual_processing():
    drop = {"kind": "drop", "name": "drop", "mix": {"peak_over_average_db": 13.0}, "tracks": {}, "bus_peaks": {"drums": 0.7, "bass": 0.2}}
    got = {"roles": {"kick": "kick", "clap": "snare", "bass": "bass"}, "peaks": {}, "master": {"max_limiting_db": 5.0}, "passages": [drop]}
    score = {"style": "house", "sections": [], "tracks": [{"name": n, "sound": "kick.punch"} for n in ("kick", "clap", "bass")]}
    quiet = [{"id": "loudness", "where": "drop", "off": -2.0, "severity": 2.0, "value": -13.0}]
    moves = engineer.propose(score, quiet, got)
    changed = engineer.apply(score, moves)
    bus = changed["buses"]["engineer drums"]
    assert bus["tracks"] == ["kick", "clap"] and [d["kind"] for d in bus["strip"]] == ["glue", "saturation", "parallel", "clip"]
    assert bus["strip"][-1]["ceiling_db"] == engineer.BUS_CLIP_DB and sc._strip(bus) == []
    again = engineer.propose(changed, quiet, got)
    assert [m[0] for m in again if m[0][0] == "bus"] == [("bus", "bass")], "once a bus, then the next that holds peaks"
    flat = got | {"passages": [drop | {"mix": {"peak_over_average_db": 9.5}}]}
    assert not [m for m in engineer.propose(score, quiet, flat) if m[0][0] == "bus"], "no room, no clip"


def test_the_clipper_goes_deeper_only_when_the_limiter_is_the_stop_and_the_hits_have_room():
    drop = {"kind": "drop", "name": "drop", "mix": {"peak_over_average_db": 13.0}, "tracks": {}, "attack": 8.0}
    got = {"roles": {}, "peaks": {}, "master": {"clip_db": 0.0, "max_limiting_db": 5.0, "reached": False}, "passages": [drop]}
    score = {"style": "house", "sections": [], "tracks": [], "master": {"lufs": -9.0}}
    quiet = [{"id": "loudness", "where": "drop", "off": -2.0, "severity": 2.0, "value": -13.0}]
    assert engineer.apply(score, engineer.propose(score, quiet, got))["master"] == {"lufs": -9.0, "clip_db": 1.5}
    for changed in ({"master": {"clip_db": 3.0, "max_limiting_db": 5.0}}, {"master": {"clip_db": 0.0, "max_limiting_db": 2.0, "reached": False}},
                    {"passages": [drop | {"attack": 5.5}]}, {"passages": [drop | {"mix": {"peak_over_average_db": 9.5}}]}):
        assert not [m for m in engineer.propose(score, quiet, got | changed) if m[0] == "clip"], changed


def _beat(spiky: str):
    """A made drop: a steady kick and a quiet clap; the one named ``spiky`` has a single millisecond far above the rest."""
    n = 8 * RATE
    t = np.arange(n) / RATE
    rng = np.random.default_rng(0)
    out = {}
    for name, level, every, wave in (("kick", 0.3, 0.5, np.sin(2 * np.pi * 60 * t)), ("clap", 0.3, 1.0, rng.standard_normal(n) / 3)):
        env = np.zeros(n)
        for at in np.arange(0.25, 7.9, every):
            here = (t >= at) & (t < at + 0.12)
            env[here] = np.exp(-(t[here] - at) / 0.04)
        x = (level * env * wave).astype(np.float32)
        if name == spiky:
            for at in np.arange(0.25, 7.9, every):
                i = int(at * RATE) + 400
                x[i:i + 2] = 0.65           # a tip of two samples over a body that holds the hit's energy
        out[name] = np.stack((x, x), axis=1)
    return out


def _beat_desk(score, material):
    """A stand-in renderer that plays the made beat and applies a track's relative clip."""
    rows, tracks = {}, {}
    for track in score["tracks"]:
        x = material[track["name"]].copy()
        for step in track.get("strip") or []:
            if step["kind"] == "clip":
                top = np.abs(x).max() * 10 ** (step["ceiling_db"] / 20)
                x = np.clip(x, -top, top)
        tracks[track["name"]], rows[track["name"]] = x, {"role": {"kick": "kick", "clap": "snare"}[track["name"]]}
    return types.SimpleNamespace(rate=RATE, mix=sum(tracks.values()), tracks=tracks, at=lambda bar: int((bar - 1) * RATE * 8),
                                 report={"tracks": rows, "master": {}})


BEAT = {"style": "house", "sections": [{"name": "drop", "kind": "drop", "from": 1, "to": 2}],
        "tracks": [{"name": "kick", "sound": "kick.punch"}, {"name": "clap", "sound": "clap.house"}]}


def _only(monkeypatch, name):
    """The loop with one standard only: the made beat has no tone to speak of."""
    real = standards.judge
    monkeypatch.setattr(standards, "judge", lambda s, g: [f for f in real(s, g) if f["id"] == name])


def _clips(score, name):
    track = next(t for t in score["tracks"] if t["name"] == name)
    return [d["ceiling_db"] for d in track.get("strip") or [] if d["kind"] == "clip" and d.get("why") == engineer.MARK]


def test_a_quiet_clap_that_makes_the_peaks_is_softened_and_named(monkeypatch):
    material = _beat("clap")
    got = standards.measure(BEAT, _beat_desk(BEAT, material))
    spike = [f for f in standards.judge(BEAT, got) if f["id"] == "one_track_peaks"]
    assert [f["track"] for f in spike] == ["clap"] and spike[0]["value"] > 0.33 and "made by clap" in standards.line(spike[0])
    _only(monkeypatch, "one_track_peaks")
    result = engineer.improve(copy.deepcopy(BEAT), material, rounds=6, render_it=_beat_desk)
    assert any("clap: its peaks softened to" in n for n in result["notes"]), result["notes"]
    assert _clips(result["score"], "clap") and not _clips(result["score"], "kick")
    after = standards.measure(result["score"], _beat_desk(result["score"], material))
    assert after["passages"][0]["drum_peaks"]["clap"]["share"] < spike[0]["value"]
    assert engineer._attack_of(after)["clap"] >= engineer._attack_of(got)["clap"] - engineer.SOFTEN_ATTACK_LOST_DB


def test_softening_that_takes_the_hits_attack_is_taken_back(monkeypatch):
    material = _beat("clap")
    _only(monkeypatch, "one_track_peaks")

    def dulling(s, m):                          # a clip on this track that also takes its front away
        out = _beat_desk(s, m)
        if _clips(s, "clap"):
            x = out.tracks["clap"] * np.float32(0.05) + np.float32(0.02) * np.random.default_rng(1).standard_normal((8 * RATE, 1)).astype(np.float32)
            out.tracks["clap"] = x.astype(np.float32)
            out.mix = sum(out.tracks.values())
        return out

    result = engineer.improve(copy.deepcopy(BEAT), material, rounds=6, render_it=dulling)
    assert result["notes"] == [] and not _clips(result["score"], "clap")


def test_peaks_that_the_kick_makes_are_left_alone():
    material = _beat("kick")
    got = standards.measure(BEAT, _beat_desk(BEAT, material))
    assert got["passages"][0]["drum_peaks"]["kick"]["share"] > 0.33
    assert not [f for f in standards.judge(BEAT, got) if f["id"] == "one_track_peaks"], "the kick is the mix, not a stray spike"
    assert not [m for m in engineer.propose(BEAT, standards.judge(BEAT, got), got) if m[0][0] == "soften"]


def test_loudness_under_its_aim_is_a_remark_and_a_hair_under_moves_nothing():
    row = standards.standard("loudness")
    near = standards._fault(row, "drop", -11.2)
    far = standards._fault(row, "drop", -13.0)
    assert near["remark"] and near["severity"] == 0 and far["remark"] and far["severity"] > 0
    assert standards.line(near).startswith("remark: ")
    assert engineer.propose({"style": "house", "tracks": [], "sections": []}, [near], {"roles": {}, "passages": [], "master": {}}) == []
    rows = engineer.table({}, {"quietest_lufs": -11.2, "masked_bars": 0})
    assert {r["met"] for r in rows if r["after"] is not None} == {"remark", True}


def test_what_counts_as_lead_when_who_leads_is_read():
    lead = standards.lead_role
    assert standards.LEAD_OVER_HZ == 500.0
    assert lead({"sound": "lead.supersaw"}, "lead") == "lead"
    assert lead({"part": "melody"}, "song") == "lead" and lead({"part": "music"}, "song") == "lead"
    for way in ({"under": "melody"}, {"hook": "lead"}, {"tune": "hook"}):             # it plays the song's own tune
        assert lead({"sound": "guitar.nylon", "play": [way]}, "chords") == "lead"
    assert lead({"sound": "pad.warm"}, "texture") == "texture"
    assert lead({"sound": "pad.warm", "role": "lead", "play": [{"pattern": "x"}]}, "lead") != "lead"   # a pad is no lead
    assert lead({"sound": "bass.house", "play": [{"tune": "riff"}]}, "bass") == "bass"
    assert lead({"part": "melody", "role": "texture"}, "texture") == "texture"


def test_the_engineer_reads_who_leads_as_the_checks_do():
    """The louder of the lead tracks and the singer: a quiet lead under the singer is not the one to lift."""
    roles = {"hook": "lead", "voice": "voice", "kick": "kick"}
    sung = {"tracks": {"hook": {"over lead": 0.1}, "voice": {"over lead": 1.0}, "kick": {"over lead": 0.3}}}
    played = {"tracks": {"hook": {"over lead": 1.0}, "voice": {"over lead": 0.1}}}
    assert standards.leader(sung, roles) == "voice" and standards.leader(played, roles) == "lead"
    assert standards.leader({"tracks": {"kick": {"over lead": 0.3}}}, roles) is None
def test_a_leader_far_over_the_drums_is_said_and_not_moved():
    over = standards._fault(standards.standard("lead_over_drums"), "drop", 12.0, leader="lead")
    assert over["remark"] and over["severity"] == 0 and standards.line(over).startswith("remark: ")
    assert engineer.propose({"style": "house", "tracks": [], "sections": []}, [over], {"roles": {}, "passages": [], "master": {}}) == []


def _drop(name, lufs, peaks=12.0, hits=9.0, **more):
    return {"kind": "drop", "name": name, "lufs": lufs, "tracks": {}, "attack": hits,
            "mix": {"thirds_db": MIDDLE, "slope_db_oct": -0.8, "low_mid_db": -6.0, "sub_db": -20.0, "peak_over_average_db": peaks,
                    "low_side_db": -20.0, "correlation": 0.8, "mono_loss_db": -0.5}, **more}


SECTIONED = {"style": "house", "bpm": 124, "master": {"lufs": -9.0},
             "sections": [{"name": "build", "kind": "build", "from": 1, "to": 9}, {"name": "drop 1", "kind": "drop", "from": 9, "to": 17},
                          {"name": "drop 2", "kind": "drop", "from": 25, "to": 33}],
             "tracks": [{"name": "kick", "sound": "kick.punch"}, {"name": "bass", "sound": "bass.sub"}, {"name": "pad", "sound": "pad.warm"},
                        {"name": "voice", "part": "voice"}]}
ROLES = {"kick": "kick", "bass": "bass", "pad": "chords", "voice": "voice"}


def _got(passages, **master):
    return {"roles": ROLES, "peaks": {}, "master": master, "masked_bars": 0, "passages": passages}


def test_loudness_goes_on_to_the_aim_until_a_floor_and_the_floor_is_named():
    got = _got([_drop("drop 1", -11.0), _drop("drop 2", -10.9)], max_limiting_db=1.0)
    faults = standards.judge(SECTIONED, got)
    aim = [f for f in faults if f.get("aim")]
    assert [f["where"] for f in aim] == ["drop 2"] and aim[0]["severity"] > 0 and aim[0]["off"] == -1.9
    under = SECTIONED | {"master": {"lufs": -11.0}}
    moved = engineer.apply(under, [m for m in engineer.propose(under, faults, got) if m[0] == "master"])
    assert -11.0 < moved["master"]["lufs"] <= -9.0
    assert "no floor" in engineer.stopped_by(got)
    flat = _got([_drop("drop 1", -11.0, peaks=9.2), _drop("drop 2", -10.9, peaks=9.3)], max_limiting_db=1.0)
    assert not [m for m in engineer.propose(SECTIONED, standards.judge(SECTIONED, flat), flat) if m[0] == "master"]
    assert "peak over average" in engineer.stopped_by(flat)
    assert "reached" in engineer.stopped_by(_got([_drop("drop 1", -9.2)]))


def test_a_drop_that_keeps_its_bass_before_it_gets_it_taken_out_build_or_not():
    got = _got([_drop("drop 1", -9.0, bass_out_db=1.0), _drop("drop 2", -9.0, bass_out_db=12.0)])
    faults = standards.judge(SECTIONED, got)
    assert [f["where"] for f in faults if f["id"] == "bass_out"] == ["drop 1"]
    changed = engineer.apply(SECTIONED, [m for m in engineer.propose(SECTIONED, faults, got) if m[0] == "bass out"])
    kick = next(t for t in changed["tracks"] if t["name"] == "kick")
    assert kick["moves"]["highpass"] == [[1, engineer.BASS_REST_HZ], [8, engineer.BASS_OUT_HZ, "hold"], [9, engineer.BASS_REST_HZ, "hold"]]
    assert "moves" not in next(t for t in changed["tracks"] if t["name"] == "pad")
    again = engineer.apply(changed, [m for m in engineer.propose(changed, standards.judge(changed, _got(
        [_drop("drop 2", -9.0, bass_out_db=0.0)])), _got([_drop("drop 2", -9.0, bass_out_db=0.0)])) if m[0] == "bass out"])
    assert len(next(t for t in again["tracks"] if t["name"] == "kick")["moves"]["highpass"]) == 5, "both bars, one move"


def test_a_quieter_second_drop_is_lifted_in_its_own_section():
    got = _got([_drop("drop 1", -9.0, bass_out_db=12.0), _drop("drop 2", -11.0, bass_out_db=12.0)])
    nothing = dict.fromkeys(("low", "voice band", "over lead", "air", "low side", "side", "sub", "square", *standards.REGIONS), 0.0)
    got["passages"][1]["tracks"] = {n: nothing | {"thirds": [-200.0] * len(passage.CENTRES)} for n in ("kick", "pad", "voice")}
    faults = standards.judge(SECTIONED, got)
    later = [f for f in faults if f["id"] == "later_drop"]
    assert [f["where"] for f in later] == ["drop 2"] and later[0]["value"] == -2.0
    changed = engineer.apply(SECTIONED, [m for m in engineer.propose(SECTIONED, faults, got) if m[0][0] == "later"])
    level = {t["name"]: (t.get("moves") or {}).get("level") for t in changed["tracks"]}
    assert level["pad"] == [[1, 0.0], [25, 1.2, "hold"], [33, 0.0, "hold"]] and level["voice"] is None and level["bass"] is None


def test_what_a_style_forbids_stays_off_a_recording():
    score = {"style": "club", "bpm": 128, "sections": [], "tracks": [{"name": "hook", "part": "melody"},
                                                                       {"name": "kick", "sound": "kick.punch"}]}
    kinds, ratio = recorded.allowed(score)
    never = {"saturation", "clip", "chorus", "doubler", "chain"}
    assert not never & kinds and ratio <= 2.5
    engineer._device(score, "hook", "song", "eq")
    strip = score["tracks"][0]["strip"]
    assert not never & {d["kind"] for d in strip} and all(d.get("ratio", 1) <= ratio for d in strip if d["kind"] == "compressor")
    got = {"roles": {"hook": "song", "kick": "kick"}, "peaks": {"hook": -1.0, "kick": -2.0}, "master": {"max_limiting_db": 7.0},
           "passages": []}
    over = [{"id": "limiting", "where": "the master", "off": 2.0, "severity": 2.0, "value": 7.0},
            {"id": "one_track_peaks", "where": "d", "off": 0.2, "severity": 2.0, "value": 0.5, "track": "hook", "level_db": -12.0}]
    changed = engineer.apply(score, engineer.propose(score, over, got))
    assert not [d for d in changed["tracks"][0]["strip"] if d["kind"] == "clip"]
    fresh = {"style": "club", "bpm": 128, "tracks": [{"name": "hook", "part": "melody", "role": "lead"}]}
    told = recorded.clean_takes(fresh)
    assert told and "strip" in fresh["tracks"][0] and not never & {d["kind"] for d in fresh["tracks"][0]["strip"]}
    assert recorded.clean_takes({"style": "club", "tracks": [{"name": "v", "part": "voice"}]}) == [], "the singer's chain is not mine"


def test_a_build_too_close_under_its_drop_is_lowered_as_a_whole_and_the_drop_never_raised():
    got = _got([{"kind": "build", "name": "build", "lufs": -11.0, "mix": {}, "tracks": {}}, _drop("drop 1", -9.0)])
    changed, told = engineer.build_step(SECTIONED, got)
    assert changed["sections"][0]["level"] == -3.0, "it stood 2 dB under and takes 1 more, by its section's own level"
    assert changed["tracks"] == SECTIONED["tracks"] and "level" not in SECTIONED["sections"][0] and "level" not in changed["sections"][1]
    assert len(told) == 1 and "1 dB down" in told[0]
    deep, said = engineer.build_step(SECTIONED, _got([got["passages"][0] | {"lufs": -9.2}, _drop("drop 1", -9.0)]))
    assert deep["sections"][0]["level"] == -0.2 - engineer.BUILD_MOST_DB and said[1].startswith("remark, the arrangement")
    held = _got([got["passages"][0], got["passages"][1]], lufs=-9.0, sections=[{"name": "build", "lufs": -11.4}])
    assert engineer.build_step(SECTIONED, held)[0]["sections"][0]["level"] == -3.4, "from where the desk put it, as measured"
    assert engineer.build_step(SECTIONED, _got([got["passages"][0] | {"lufs": -13.0}, _drop("drop 1", -9.0)]))[1] == []


@pytest.mark.parametrize("build_level", [-2.0, None])
def test_the_build_step_holds_on_a_rendered_mix(monkeypatch, build_level):
    """The desk levels every section, so a build lowered by its tracks comes back up: only the section's own level holds."""
    import test_lean_producer_render as made
    from djai.lean.producer import render as renderer
    from djai.lean.producer import sound_registry as reg

    reg.sounds()
    for s in made.SOUNDS:
        monkeypatch.setitem(reg._SOUNDS, s.name, s)
    made.bare(monkeypatch)
    score = made.score(sections=[{"name": "up", "kind": "build", "from": 1, "to": 9, "energy": 0.7},
                                 {"name": "down", "kind": "drop", "from": 9, "to": 17, "energy": 0.9}])
    if build_level is not None:
        score["sections"][0]["level"] = build_level

    def step(s):
        got = standards.measure(s, renderer.render(s, made.SONG))
        loud = {p["name"]: p["lufs"] for p in got["passages"]}
        return loud["down"] - loud["up"], got

    before, got = step(score)
    assert 0.5 < 3.0 - before <= 1.5, f"the made score must stand a little under the mark, not {before:.2f} dB"
    lowered, said = engineer.build_step(score, got)
    after, _ = step(lowered)
    assert said and after == pytest.approx(3.0, abs=0.25), (before, after, said)
    assert lowered["sections"][0]["level"] < (build_level or 0.0) and "level" not in lowered["sections"][1]


def test_a_round_that_breaks_a_floor_is_not_kept_however_much_else_it_gains(monkeypatch):
    """A lift that cures the tone and dulls the hits under their floor: the floor wins, the other moves are still tried."""
    def judge(score, got):
        marks = score.get("marks", [])
        out = [{"id": "tone", "where": "drop", "severity": 1.0 if "lift" in marks else 9.0},
               {"id": "slope", "where": "drop", "severity": 0.0 if "shelf" in marks else 1.0}]
        if "lift" in marks:
            out.append({"id": "attack", "where": "drop", "severity": 2.0, "off": -1.7})
        return out

    def move(key, mark):
        return (key, 1.0, mark, lambda s: s.setdefault("marks", []).append(mark))

    monkeypatch.setattr(standards, "measure", lambda s, rendered: {"passages": [], "master": {}})
    monkeypatch.setattr(standards, "judge", judge)
    monkeypatch.setattr(standards, "line", lambda f: f["id"])
    monkeypatch.setattr(standards, "notes", lambda got: [])
    monkeypatch.setattr(engineer, "propose", lambda s, faults, got: [move(("lead", "drop"), "lift"), move(("slope", "hat"), "shelf"),
                                                        move((("tone", "400 to 1600 Hz"), "drops"), "lift"), move(("leader", "drops"), "lift")]
                        if "shelf" not in s.get("marks", []) else [])
    got = engineer.improve({"tracks": [], "sections": []}, None, rounds=6, render_it=lambda s, m: None)
    assert got["score"]["marks"] == ["shelf"], got["report"]


def test_a_loss_the_tracks_do_not_hold_is_called_so_and_no_track_is_narrowed_for_it():
    """On song 99 the build's loss was the score's noise riser, an effect item: the hats' own sides were 30 dB under the mix's."""
    score = {"style": "club", "sections": [{"name": "build", "kind": "build", "from": 1, "to": 5}], "master": {"lufs": -8.5},
             "tracks": [{"name": "bed", "sound": "pad.warm"}]}
    only = [0 if c == WIDE_HZ else -80 for c in passage.CENTRES]
    narrow = _noise_of(only, 11, 16) * 0.3
    narrow[:, 1] *= 0.97                                                        # a hair of side: nothing to narrow
    material = {"bed": narrow}

    def riser(s, m):
        out = _desk(s, m)
        out.mix = out.mix + _wide_third(13)
        return out

    got = standards.measure(score, riser(score, material))
    faults = [f for f in standards.judge(score, got) if f["id"] == "third_mono_loss"]
    assert faults and engineer.propose(score, faults, got) == []
    assert "not from a track" in standards.line(faults[0])


def test_after_a_broken_floor_the_lifts_go_first_and_the_tone_moves_stay_if_they_can(monkeypatch):
    def judge(score, got):
        marks = score.get("marks", [])
        out = [{"id": "tone", "where": "drop", "severity": 1.0 if "tone" in marks else 9.0},
               {"id": "slope", "where": "drop", "severity": 0.0 if "lift" in marks else 1.0}]
        if "lift" in marks:
            out.append({"id": "attack", "where": "drop", "severity": 2.0, "off": -1.7})
        return out

    def move(key, mark):
        return (key, 1.0, mark, lambda s: s.setdefault("marks", []).append(mark))

    monkeypatch.setattr(standards, "measure", lambda s, rendered: {"passages": [], "master": {}})
    monkeypatch.setattr(standards, "judge", judge)
    monkeypatch.setattr(standards, "line", lambda f: f["id"])
    monkeypatch.setattr(standards, "notes", lambda got: [])
    monkeypatch.setattr(engineer, "propose", lambda s, faults, got: [move(("lead", "drop"), "lift"), move((("tone", "x"), "drops"), "tone")]
                        if "tone" not in s.get("marks", []) else [])
    got = engineer.improve({"tracks": [], "sections": []}, None, rounds=6, render_it=lambda s, m: None)
    assert got["score"]["marks"] == ["tone"], got["report"]


def test_the_order_is_drum_peaks_first_the_lead_second_loudness_last(monkeypatch):
    from djai.lean.producer import lead_level

    def judge(score, got):
        marks = score.get("marks", [])
        out = []
        if "peaks" not in marks:
            out.append({"id": "one_track_peaks", "where": "drop", "severity": 2.0, "off": 0.2})
        if "lead" not in marks:
            out.append({"id": "lead_over_drums", "where": "drop", "severity": 2.0, "off": -2.0, "leader": "lead"})
        if "loud" not in marks:
            out.append({"id": "loudness", "where": "drop", "severity": 2.0, "off": -2.0})
        return out

    def propose(score, faults, got):
        marks = score.get("marks", [])
        moves = [("master", 9.0, "loud", lambda s: s.setdefault("marks", []).append("loud")),
                 (("soften", "clap"), 1.0, "peaks", lambda s: s.setdefault("marks", []).append("peaks"))]
        return [m for m in moves if m[2] not in marks]

    def settle(score, rendered, material, **_):
        new = copy.deepcopy(score)
        new.setdefault("marks", []).append("lead")
        return new, "render", [{"drop": "drop", "kept": True, "moves": [1], "fault": False, "say": "lifted"}]

    monkeypatch.setattr(standards, "measure", lambda s, rendered: {"passages": [], "master": {}})
    monkeypatch.setattr(standards, "judge", judge)
    monkeypatch.setattr(standards, "line", lambda f: f["id"])
    monkeypatch.setattr(standards, "notes", lambda got: [])
    monkeypatch.setattr(engineer, "propose", propose)
    monkeypatch.setattr(lead_level, "settle", settle)
    got = engineer.improve({"tracks": [], "sections": []}, None, rounds=6, render_it=lambda s, m: None)
    assert got["score"]["marks"] == ["peaks", "lead", "loud"], got["report"]


def test_a_low_end_lost_before_the_kick_is_said():
    """The devices part's reading: on seven releases the 100 ms before a kick held -6.5 to +1.7 dB of the drop's own low end."""
    score = {"sections": [{"name": "drop 1", "kind": "drop", "from": 1, "to": 5}], "tracks": [{"name": "kick", "sound": "kick.punch"}]}
    t = np.arange(8 * RATE) / RATE
    beat = t % 0.5
    thump = (np.sin(2 * np.pi * 55 * t) * np.exp(-beat / 0.05)).astype(np.float32)
    bass = (0.4 * np.sin(2 * np.pi * 55 * t) * (beat < 0.3)).astype(np.float32)            # gone before the next kick
    mix = np.repeat((thump + bass)[:, None], 2, axis=1)
    rendered = types.SimpleNamespace(rate=RATE, mix=mix, tracks={"kick": np.repeat(thump[:, None], 2, axis=1)},
                                     at=lambda bar: int((bar - 1) * 2 * RATE), report={"tracks": {"kick": {"role": "kick"}}})
    said = engineer.low_before_kicks(score, rendered)
    assert said and "before each kick" in said and "-6.5" in said
    full = types.SimpleNamespace(**{**vars(rendered), "mix": np.repeat((thump + 0.4 * np.sin(2 * np.pi * 55 * t))[:, None], 2, axis=1).astype(np.float32)})
    assert engineer.low_before_kicks(score, full) is None


def test_a_hit_far_into_a_song_is_found_where_it_is():
    x = np.zeros((200 * RATE, 2), np.float32)
    at_ms = [1000, 60_000, 199_000]
    for ms in at_ms:
        a = ms * RATE // 1000
        x[a:a + 2000] = (0.8 * np.exp(-np.arange(2000) / 200) * np.sin(2 * np.pi * 200 * np.arange(2000) / RATE))[:, None]
    assert all(abs(a - b) <= 6 for a, b in zip(passage.hits(x, RATE), at_ms)) and len(passage.hits(x, RATE)) == 3


def test_a_part_silent_in_a_build_is_never_moved_and_no_level_leaves_the_scores_range():
    """Found on song 66: the build tool writes -60 for a part silent in the build, and a lowering made it -60.1."""
    floor = sc.MOVES["level"][0]
    silent = [[1, 0.0], [1, floor, "hold"], [9, 0.0, "hold"]]
    score = {"style": "club", "bpm": 128, "sections": [{"name": "build", "kind": "build", "from": 1, "to": 9},
                                                       {"name": "drop 1", "kind": "drop", "from": 9, "to": 17}],
             "tracks": [{"name": "pad", "sound": "pad.warm", "moves": {"level": copy.deepcopy(silent)}},
                        {"name": "off", "sound": "pad.warm", "level": sc.TRACK_LEVEL[0]},
                        {"name": "low", "sound": "pad.warm", "level": -35.0},
                        {"name": "bass", "sound": "bass.sub"}]}
    got = _got([{"kind": "build", "name": "build", "lufs": -10.0, "mix": {}, "tracks": {}}, _drop("drop 1", -9.0)])
    changed, _ = engineer.build_step(score, got)
    for span in ((1, 9), (8, 9)):                                   # the same bars, and the bar before the drop inside them
        assert engineer._section_level(changed, "pad", [span], -1.0)
    assert changed["tracks"][0]["moves"]["level"] == silent
    for name in ("off", "low"):
        engineer._level(changed, name, -2.0)
    assert [t.get("level") for t in changed["tracks"][1:3]] == [sc.TRACK_LEVEL[0], -37.0], "silent stays; a low part is not raised"
    for db in (-18.0, -30.0, -30.0):
        engineer._section_level(changed, "bass", [(8, 9)], db)
    engineer._level(changed, "bass", -99.0)
    assert changed["tracks"][3]["moves"]["level"][1][1] == floor and changed["tracks"][3]["level"] == sc.TRACK_LEVEL[0]
    assert not [line for line in sc.check(changed) if "level" in line]
    assert not engineer._section_level(score, "pad", [(5, 13)], -1.0), "half over the silent bars: left as it is"


def test_a_louder_master_that_dulls_the_hits_is_dropped_and_the_other_moves_are_kept(monkeypatch):
    """On song 100 every round carried the master's step, which broke the attack floor: nothing else was ever kept."""
    def judge(score, got):
        marks = score.get("marks", [])
        out = [{"id": "third_mono_loss", "where": "drop", "severity": 0.0 if "narrow" in marks else 6.0},
               {"id": "loudness", "where": "drop", "severity": 1.0 if "loud" in marks else 9.0}]
        if "loud" in marks:
            out.append({"id": "attack", "where": "drop", "severity": 1.0, "off": -0.3})
        return out

    def move(key, mark):
        return (key, 1.0, mark, lambda s: s.setdefault("marks", []).append(mark))

    monkeypatch.setattr(standards, "measure", lambda s, rendered: {"passages": [], "master": {}})
    monkeypatch.setattr(standards, "judge", judge)
    monkeypatch.setattr(standards, "line", lambda f: f["id"])
    monkeypatch.setattr(standards, "notes", lambda got: [])
    monkeypatch.setattr(engineer, "propose", lambda s, f, g: [m for m in [move("master", "loud"), move(("mono third", "hat", 8063), "narrow")]
                                                              if m[2] not in s.get("marks", [])])
    got = engineer.improve({"tracks": [], "sections": []}, None, rounds=4, render_it=lambda s, m: None)
    assert got["score"]["marks"] == ["narrow"], got["report"]


def test_a_lift_that_dulls_the_hits_is_tried_again_with_the_levels_alone(monkeypatch):
    from djai.lean.producer import lead_level

    def judge(score, got):
        marks = score.get("marks", [])
        out = [] if "level" in marks else [{"id": "lead_over_drums", "where": "drop", "severity": 2.0, "off": -2.0, "leader": "lead"}]
        if "partner" in marks:
            out.append({"id": "attack", "where": "drop", "severity": 2.0, "off": -1.0})
        return out

    def apply(score, answer, steps=("level", "band", "partner")):
        return score | {"marks": score.get("marks", []) + [s for s in ("level", "partner") if s in steps]}

    monkeypatch.setattr(standards, "measure", lambda s, rendered: {"passages": [], "master": {}})
    monkeypatch.setattr(standards, "judge", judge)
    monkeypatch.setattr(standards, "line", lambda f: f["id"])
    monkeypatch.setattr(standards, "notes", lambda got: [])
    monkeypatch.setattr(engineer, "propose", lambda *a: [])
    monkeypatch.setattr(lead_level, "apply", apply)
    monkeypatch.setattr(lead_level, "settle", lambda score, *a, **k: (apply(score, {}), None,
                                                                    [{"drop": "drop", "kept": True, "fault": False, "moves": [1], "say": "lifted"}]))
    got = engineer.improve({"tracks": [], "sections": []}, None, rounds=6, render_it=lambda s, m: None)
    assert got["score"]["marks"] == ["level"] and "levels alone" in " ".join(got["notes"]), got["report"]


def test_what_is_not_met_names_the_next_hand_and_where():
    score = {"sections": [{"name": "build", "kind": "build", "from": 9, "to": 17}, {"name": "drop 1", "kind": "drop", "from": 17, "to": 33}],
             "tracks": []}
    fault = lambda i, where, sev, **more: {"id": i, "where": where, "severity": sev, "off": -1.0, "value": 3.3, "low": 5.0, "high": None,
                                           "unit": "dB", "sure": "low", "trouble": None, **more}
    got = engineer.next_hand(score, [fault("attack", "drop 1", 4.0), fault("lead_over_drums", "drop 1", 3.0),
                                     fault("third_mono_loss", "build", 2.0, elsewhere=True, hz=8063), fault("tone", "drop 1", 1.0, hz=635, region="400 to 1600 Hz"),
                                     fault("slope", "drop 1", 0.0)])
    assert [(n["hand"], n["bars"]) for n in got] == [("kick", [17, 33]), ("lead sound", [17, 33]), ("effect", [9, 17]), ("arrangement", [17, 33])]
    assert "attack" in got[0]["why"] and "8063" in got[2]["why"] and "400 to 1600 Hz" in got[3]["why"]


def test_what_covers_the_tune_is_cut_in_the_tunes_own_thirds_before_anything_is_raised():
    score = {"style": "club", "sections": [{"name": "drop 1", "kind": "drop", "from": 1, "to": 5}], "master": {"lufs": -8.5},
             "tracks": [{"name": "kick", "sound": "kick.punch"}, {"name": "hook", "sound": "lead.supersaw", "role": "lead"},
                        {"name": "bed", "sound": "pad.warm"}]}
    at = lambda *hz: [0 if round(c) in hz else -80 for c in passage.CENTRES]
    material = {"kick": _noise_of(at(63, 100, 2016, 2540), 3, 16), "hook": _noise_of(at(1600, 2016, 2540), 4, 16) * 0.5,
                "bed": _noise_of(at(400, 2016, 2540), 5, 16)}
    got = standards.measure(score, _desk(score, material))
    faults = [{"id": "lead_over_drums", "where": "drop 1", "severity": 2.0, "off": -2.0, "leader": "lead"}]
    (key, _, note, _), = engineer.uncover(score, faults, got)
    assert key == ("uncover", "drop 1") and "bed" in note and "2016" in note
    cut = engineer.apply(score, engineer.uncover(score, faults, got))
    bands = next(d for d in cut["tracks"][2]["strip"] if d["kind"] == "eq" and d.get("why") == engineer.MARK)["bands"]
    assert bands and all(db == -3.0 and q == 4.32 and 1000 <= hz <= 4100 for hz, db, q in bands)
    assert {round(b[0]) for b in bands} <= {1600, 2016, 2540} and "strip" not in cut["tracks"][1], "the tune is not touched"
    assert "strip" not in cut["tracks"][0], "nor the kick"
    assert engineer.uncover(cut, faults, standards.measure(cut, _desk(cut, material))) == [], "3 dB at most, once"
    assert engineer.uncover(score, [], got) == []


def test_an_asked_loudness_that_was_not_reached_is_not_left_to_come_through_at_the_hits_cost(monkeypatch):
    """Song 100 asks -6 LUFS and stands at -10: a louder verse freed the master, and every round broke the attack floor."""
    def freed(score):
        return "verse" in score.get("marks", []) and score["master"]["lufs"] > -9.5

    def measure(score, rendered):
        return {"passages": [], "master": {"reached": False, "lufs": -10.0}, "score": score}

    def judge(score, got):
        out = [{"id": "verse_under_drop", "where": "verse", "severity": 0.0 if "verse" in score.get("marks", []) else 3.0}]
        if freed(score):
            out.append({"id": "attack", "where": "drop", "severity": 2.0, "off": -0.3})
        return out

    move = ("verses", 3.0, "verse up", lambda s: s.setdefault("marks", []).append("verse"))
    monkeypatch.setattr(standards, "measure", measure)
    monkeypatch.setattr(standards, "judge", judge)
    monkeypatch.setattr(standards, "line", lambda f: f["id"])
    monkeypatch.setattr(standards, "notes", lambda got: [])
    monkeypatch.setattr(engineer, "propose", lambda s, f, g: [] if "verse" in s.get("marks", []) else [move])
    got = engineer.improve({"tracks": [], "sections": [], "master": {"lufs": -6.0}}, None, rounds=4, render_it=lambda s, m: None)
    assert got["score"]["marks"] == ["verse"] and got["score"]["master"]["lufs"] == -10.0, got["report"]
    assert "-6" in " ".join(got["notes"])


def test_a_bus_that_is_clipped_already_gets_no_second_clip_from_the_engineer():
    """The lead's rule: clip depth has one owner and no stage over 2 dB. Amapiano's drum bus table clips 2 dB."""
    drop = {"kind": "drop", "name": "drop", "mix": {"peak_over_average_db": 13.0}, "tracks": {}, "bus_peaks": {"drums": 0.9}}
    got = {"roles": {"kick": "kick", "clap": "snare"}, "peaks": {"kick": -2.0, "clap": -3.0}, "master": {"max_limiting_db": 7.0},
           "passages": [drop]}
    faults = [{"id": "loudness", "where": "drop", "off": -2.0, "severity": 2.0, "value": -13.0},
              {"id": "limiting", "where": "the master", "off": 2.0, "severity": 2.0, "value": 7.0}]
    tracks = [{"name": n, "sound": "kick.punch"} for n in ("kick", "clap")]
    clipped = {"style": "amapiano", "sections": [], "tracks": tracks}
    own = {"style": "house", "sections": [], "tracks": tracks,
           "buses": {"mine": {"tracks": ["kick", "clap"], "strip": [{"kind": "clip", "relative": True, "ceiling_db": -2}]}}}
    for score in (clipped, own):
        kinds = {m[0] if isinstance(m[0], str) else m[0][0] for m in engineer.propose(score, faults, got)}
        assert not kinds & {"bus", "density"}, (score["style"], kinds)


def test_the_engineer_takes_the_masters_clipper_no_deeper_than_2_db():
    drop = {"kind": "drop", "name": "drop", "mix": {"peak_over_average_db": 13.0}, "tracks": {}, "attack": 8.0}
    got = {"roles": {}, "peaks": {}, "master": {"clip_db": 1.5, "max_limiting_db": 5.0, "reached": False}, "passages": [drop]}
    score = {"style": "house", "sections": [], "tracks": [], "master": {"lufs": -9.0}}
    quiet = [{"id": "loudness", "where": "drop", "off": -2.0, "severity": 2.0, "value": -13.0}]
    assert engineer.apply(score, engineer.propose(score, quiet, got))["master"]["clip_db"] == 2.0
    assert not engineer.propose(score, quiet, got | {"master": {"clip_db": 2.0, "max_limiting_db": 5.0, "reached": False}})


def test_the_lead_is_read_as_the_shared_function_reads_the_summed_parts():
    """Two copies of one tune add up to four times the power, not two: per-track sums miss what plays together."""
    score = {"style": "club", "sections": [{"name": "drop 1", "kind": "drop", "from": 1, "to": 5}], "master": {"lufs": -8.5},
             "tracks": [{"name": "kick", "sound": "kick.punch"}, {"name": "hook", "sound": "lead.supersaw", "role": "lead"},
                        {"name": "voice", "part": "voice"}]}
    tune = _noise_of(MIDDLE, 4, 16) * 0.5
    rendered = _desk(score, {"kick": _noise_of(MIDDLE, 3, 16), "hook": tune, "voice": tune.copy()})
    rendered.report["tracks"]["voice"]["role"] = "lead"                          # a second voice on the same tune
    got = standards.measure(score, rendered)
    drop = got["passages"][0]
    a, b = drop["frames"]
    both = rendered.tracks["hook"][a:b] + rendered.tracks["voice"][a:b]
    assert standards.over_lead(drop, got["roles"])["lead"] == pytest.approx(standards.part_power(both, RATE), rel=1e-3)


def test_a_pass_that_lowers_the_lead_against_the_drums_gives_it_back(monkeypatch):
    score = {"style": "club", "sections": [{"name": "drop 1", "kind": "drop", "from": 1, "to": 5}], "master": {"lufs": -8.5},
             "tracks": [{"name": "kick", "sound": "kick.punch"}, {"name": "hook", "sound": "lead.supersaw", "role": "lead"}]}
    material = {"kick": _noise_of(MIDDLE, 3, 16) * 0.3, "hook": _noise_of(MIDDLE, 4, 16) * 0.75}   # stays 3 dB over
    louder_drums = ("drums", 9.0, "drums up", lambda s: s["tracks"][0].__setitem__("level", 3.0))
    monkeypatch.setattr(engineer, "propose", lambda s, f, g: [] if s["tracks"][0].get("level") else [louder_drums])
    monkeypatch.setattr(standards, "judge", lambda s, got: [] if s["tracks"][0].get("level") else
                        [{"id": "tone", "where": "drop 1", "severity": 9.0, "region": "x", "hz": 1, "value": 0, "low": 0, "high": 1,
                          "sure": "low", "unit": "", "trouble": None, "off": 1.0}])
    got = engineer.improve(score, material, rounds=4, render_it=_desk)
    share = lambda s: engineer.lead_shares(standards.measure(s, _desk(s, material)))["drop 1"]
    assert share(got["score"]) == pytest.approx(share(score), abs=0.6) and got["score"]["tracks"][0]["level"] == 3.0
    assert any("given back" in n for n in got["notes"]), got["report"]


def test_too_much_at_63_hz_is_named_as_the_kicks_or_the_basss_before_anything_moves():
    third = min(range(len(passage.CENTRES)), key=lambda i: abs(passage.CENTRES[i] - 63))
    at = lambda db: [db if k == third else -60.0 for k in range(len(passage.CENTRES))]
    drop = _drop("drop 1", -9.0) | {"tracks": {"kick": {"thirds": at(-6.0)}, "bass": {"thirds": at(-16.0)}}}
    got = _got([drop])
    fault = {"id": "tone", "where": "drop 1", "severity": 2.0, "off": 2.0, "value": -4.0, "hz": 63, "region": "50 to 100 Hz",
             "low": -20.0, "high": -6.0, "sure": "medium", "unit": "dB", "trouble": None}
    score = copy.deepcopy(SECTIONED)
    (key, _, note, change), = engineer.propose(score, [fault], got)
    assert "kick 91 %" in note and "bass 9 %" in note
    change(score)
    assert score["tracks"][0]["level"] < 0 and "level" not in score["tracks"][1], "the one that holds it moves, not both"


def _shared(voice_db, voice_bars=(1, 5)):
    """A drop with drums, a soft lead (6 dB under them) and the singer ``voice_db`` over the drums in ``voice_bars``."""
    score = {"style": "club", "bpm": 120, "sections": [{"name": "drop 1", "kind": "drop", "from": 1, "to": 5}],
             "tracks": [{"name": "kick", "sound": "kick.punch"}, {"name": "hook", "sound": "lead.supersaw", "role": "lead"},
                        {"name": "voice", "part": "voice"}]}
    drums, voice = _noise_of(MIDDLE, 3, 16) * 0.5, _noise_of(MIDDLE, 5, 16) * 0.5 * 10 ** (voice_db / 20)
    a, b = (int((bar - 1) * 2 * RATE) for bar in voice_bars)
    only = np.zeros_like(voice)
    only[a:b] = voice[a:b]
    material = {"kick": drums, "hook": _noise_of(MIDDLE, 4, 16) * 0.25, "voice": only}
    rendered = _desk(score, material)
    got = standards.measure(score, rendered)
    return [f for f in standards.judge(score, got) if f["id"] == "lead_over_drums" and f["severity"] > 0], got


def test_a_singer_over_the_drums_carries_the_drop_though_the_lead_is_soft():
    faults, got = _shared(6.0)
    assert faults == [] and got["passages"][0]["lead_share"] == pytest.approx(6.0, abs=0.6)


def test_where_nobody_sings_a_soft_lead_is_under_the_drums():
    faults, got = _shared(6.0, voice_bars=(1, 1))
    assert faults and faults[0]["value"] == pytest.approx(-6.0, abs=0.6) and faults[0]["leader"] == "lead"


def test_half_sung_reads_the_singer_in_his_bars_and_the_lead_in_the_others():
    _, got = _shared(6.0, voice_bars=(1, 3))
    want = 10 * np.log10((10 ** 0.6 + 10 ** -0.6) / 2)
    assert got["passages"][0]["lead_share"] == pytest.approx(want, abs=0.6)


def test_a_hair_under_the_peak_floor_is_given_back_at_the_master(monkeypatch):
    """Song 99 ended at 8.93 dB of peak over average against 9: a tenth less asked of the master passes it."""
    def measure(score, rendered):
        asked = score["master"]["lufs"]
        peaks = 8.93 + (-9.7 - asked)
        return {"passages": [{"kind": "drop", "name": "drop", "lufs": asked, "mix": {"peak_over_average_db": peaks}, "tracks": {}}],
                "master": {"lufs": asked, "reached": True}, "peaks": peaks, "roles": {}}

    def judge(score, got):
        return [] if got["peaks"] >= 9.0 else [{"id": "peak_over_average", "where": "drop", "severity": 0.07, "off": round(got["peaks"] - 9.0, 2)}]

    monkeypatch.setattr(standards, "measure", measure)
    monkeypatch.setattr(standards, "judge", judge)
    monkeypatch.setattr(standards, "line", lambda f: f["id"])
    monkeypatch.setattr(standards, "notes", lambda got: [])
    monkeypatch.setattr(engineer, "propose", lambda *a: [])
    got = engineer.improve({"tracks": [], "sections": [], "master": {"lufs": -9.7}}, None, rounds=4, render_it=lambda s, m: None)
    assert got["faults"] == [] and got["score"]["master"]["lufs"] == -9.9, got["report"]


def test_no_score_asks_the_master_for_more_than_the_aim():
    score, material = copy.deepcopy(SCORE), _material()
    score["master"] = {"lufs": -6.0}
    got = engineer.improve(score, material, rounds=2, render_it=_desk)
    assert got["score"]["master"]["lufs"] <= standards.standard("loudness")["aim"] and "-6" in " ".join(got["notes"])
    quiet = [{"id": "loudness", "off": -2.0, "severity": 2.0}]
    move = engineer._master_move({"style": "club", "master": {"lufs": -9.0}}, quiet, {"master": {"max_limiting_db": 1.0}})
    assert move is None, "at the aim already: never past it"


def test_tone_is_cured_by_taking_away_never_by_adding():
    bands = {"thirds": [-20.0] * len(passage.CENTRES), "air": 1.0, "voice band": 1.0}
    drop = _drop("drop 1", -9.0) | {"tracks": {"pad": bands, "kick": bands}}
    got = _got([drop])
    base = {"where": "drop 1", "severity": 2.0, "sure": "medium", "unit": "dB", "trouble": None, "low": -20.0, "high": -6.0, "value": -4.0}
    thin = base | {"id": "tone", "off": -3.0, "hz": 635, "region": "400 to 1600 Hz"}
    low = base | {"id": "low_mid", "off": -2.0}
    dark = base | {"id": "slope", "off": -1.0}
    assert engineer.propose(SECTIONED, [thin, low, dark], got) == [], "nothing is boosted"
    for fault in (base | {"id": "tone", "off": 3.0, "hz": 635, "region": "400 to 1600 Hz"}, base | {"id": "slope", "off": 1.0}):
        (_, _, note, change), *_ = engineer.propose(SECTIONED, [fault], got)
        score = copy.deepcopy(SECTIONED)
        change(score)
        assert "+" not in note.split("(")[0], note


def test_when_the_hits_are_tight_the_sustained_layers_give_way_at_2_to_5_khz_while_the_kick_hits():
    bands = {"thirds": [-20.0] * len(passage.CENTRES), "air": 1.0, "voice band": 1.0}
    drop = _drop("drop 1", -11.0, hits=5.3) | {"tracks": {n: bands for n in ("kick", "bass", "pad", "voice")}}
    got = _got([drop], max_limiting_db=1.0)
    quiet = [{"id": "loudness", "where": "drop 1", "off": -2.0, "severity": 2.0, "value": -11.0}]
    moves = {m[0] if isinstance(m[0], str) else m[0][0]: m for m in engineer.propose(SECTIONED, quiet, got)}
    assert "duck hits" in moves and "pad" in moves["duck hits"][2]
    score = engineer.apply(SECTIONED, [moves["duck hits"]])
    steps = {t["name"]: [d for d in t.get("strip") or [] if d["kind"] == "dynamic_eq"] for t in score["tracks"]}
    assert steps["pad"] and all(d["key"] == "kick" and (d["hz"], d["top_hz"]) == (2000.0, 5000.0) and d["range_db"] == 3.0
                                for d in steps["pad"])
    assert not steps["kick"] and not steps["bass"] and not steps["voice"]
    assert "duck hits" not in {m[0] if isinstance(m[0], str) else m[0][0] for m in engineer.propose(score, quiet, got)}, "once"
    roomy = _got([_drop("drop 1", -11.0, hits=9.0) | {"tracks": drop["tracks"]}], max_limiting_db=1.0)
    assert "duck hits" not in {m[0] if isinstance(m[0], str) else m[0][0] for m in engineer.propose(SECTIONED, quiet, roomy)}


def test_softening_stops_at_6_db_and_then_asks_for_another_clap():
    assert engineer.SOFTEN_MOST_DB == 6.0
    fault = {"id": "one_track_peaks", "where": "drop 1", "severity": 2.0, "off": 0.1, "value": 0.45, "track": "kick", "level_db": -14.0,
             "low": None, "high": 0.33, "sure": "medium", "unit": "of 1", "trouble": None}
    (hand,) = engineer.next_hand(SECTIONED, [fault])
    assert hand["hand"] == "drums" and "take another" in hand["why"]


def _balanced():
    return {"style": "club", "bpm": 128, "sections": [{"name": "verse 1", "kind": "verse", "from": 1, "to": 9},
                                                     {"name": "drop 1", "kind": "drop", "from": 9, "to": 17}],
            "tracks": [{"name": "voice", "part": "voice", "play": [{"take": [1, 9], "at": 1}]},
                       {"name": "song", "part": "music", "level": -9, "play": [{"take": [1, 9], "at": 1}]},
                       {"name": "kick", "sound": "kick.punch", "play": [{"pattern": "x...", "from": 1, "to": 17}]}]}


class _Song:
    parts = ("voice", "music", "drums")


def test_the_pass_gives_back_what_it_took_from_the_songs_takes_under_the_singer():
    """Craft's 66: after the pass the song's own takes lay 15 dB under the singer where the style asks 8 to 10."""
    from djai.lean.producer import style_rules, styles

    start = _balanced()
    passed = copy.deepcopy(start)
    engineer._section_level(passed, "voice", [(1, 9)], 4.0)                      # the pass raised the singer in the verse
    held, told = engineer.keep_balance(start, passed, _Song())
    balance = styles.style("club").balance
    under = lambda s: (style_rules._level(s["tracks"][0], s, balance, 1, 9) - style_rules._level(s["tracks"][1], s, balance, 1, 9))
    assert under(passed) == pytest.approx(under(start) + 4) and under(held) == pytest.approx(under(start))
    assert told and "song" in told[0] and "verse 1" in told[0]
    assert engineer.keep_balance(start, copy.deepcopy(start), _Song()) == (start, []), "nothing moved, nothing given back"


def test_a_singer_raised_in_a_verse_takes_the_songs_takes_up_with_him():
    score = _balanced()
    roles = {"voice": "voice", "song": "song", "kick": "kick"}
    passages = {"verse 1": {"tracks": {n: {} for n in roles}}}
    moves = {}
    engineer._verse_move(score, [{"id": "verse_under_drop", "where": "verse 1", "off": 2.0, "value": 6.0, "severity": 2.0}], passages,
                         roles, lambda key, f, note, change: moves.update({key: change}))
    moved = engineer.apply(score, [("verses", 1.0, "", moves["verses"])])
    assert all(next(t for t in moved["tracks"] if t["name"] == n)["moves"]["level"][1][1] > 0 for n in ("voice", "song"))
    moves.clear()
    engineer._verse_move(score, [{"id": "verse_under_drop", "where": "verse 1", "off": -2.0, "value": 0.0, "severity": 2.0}], passages,
                         roles, lambda key, f, note, change: moves.update({key: change}))
    moved = engineer.apply(score, [("verses", 1.0, "", moves["verses"])])
    assert "moves" not in moved["tracks"][1] and "moves" in moved["tracks"][2], "the bed goes down, the song's takes stay"


def _chopped(chop_db):
    """A drop of drums with a chop ``chop_db`` over them in every second bar and nothing leading in the others."""
    score = {"style": "club", "bpm": 120, "sections": [{"name": "drop 1", "kind": "drop", "from": 1, "to": 9}], "master": {"lufs": -9.0},
             "tracks": [{"name": "kick", "sound": "kick.punch"}, {"name": "voice", "part": "voice"}]}
    drums, chop = _noise_of(MIDDLE, 3, 16) * 0.5, _noise_of(MIDDLE, 5, 16) * 0.5 * 10 ** (chop_db / 20)
    only = np.zeros_like(chop)
    for bar in range(0, 8, 2):
        only[bar * 2 * RATE:(bar + 1) * 2 * RATE] = chop[bar * 2 * RATE:(bar + 1) * 2 * RATE]
    material = {"kick": drums, "voice": only}
    return score, material, standards.measure(score, _desk(score, material))


def test_a_chop_in_every_second_bar_is_read_only_where_it_sounds():
    score, _, got = _chopped(6.0)
    drop = got["passages"][0]
    assert drop["lead_share"] == pytest.approx(6.0, abs=0.6) and drop["lead_top"] == pytest.approx(6.0, abs=1.0)
    assert drop["bare_bars"] == 4 and not [f for f in standards.judge(score, got) if f["id"] == "lead_over_drums" and f["severity"] > 0]
    hands = engineer.next_hand(score, standards.judge(score, got), got)
    assert any(h["hand"] == "arrangement" and "nothing leads in 4 of 8 bars" in h["why"] for h in hands), hands


def test_a_soft_chop_is_raised_to_the_near_edge_and_no_bar_past_10_over_the_drums():
    score, material, got = _chopped(-1.0)
    faults = [f for f in standards.judge(score, got) if f["id"] == "lead_over_drums"]
    (_, _, note, change), = engineer.propose(score, faults, got)
    changed = copy.deepcopy(score)
    change(changed)
    after = standards.measure(changed, _desk(changed, material))["passages"][0]
    assert 2.9 <= after["lead_share"] <= 4.0 and after["lead_top"] <= 10.0, (note, after["lead_share"])
    loud_score, loud_material, loud = _chopped(16.0)
    held, told = engineer.cap_the_lead(loud_score, loud)
    assert told and standards.measure(held, _desk(held, loud_material))["passages"][0]["lead_top"] == pytest.approx(10.0, abs=0.7)


def test_the_engineer_reads_a_drops_attack_with_the_gates_own_function_and_gets_the_same_number():
    """Style-afro's song 100: the mend read 5.5 dB where the gate read 4.6 in the same file and called it a fault."""
    from djai.lean.producer import gate

    score = {"style": "club", "bpm": 120, "sections": [{"name": "build", "kind": "build", "from": 1, "to": 3},
                                                       {"name": "drop 1", "kind": "drop", "from": 3, "to": 9}],
             "tracks": [{"name": "kick", "sound": "kick.punch"}, {"name": "bed", "sound": "pad.warm"}]}
    t = np.arange(16 * RATE) / RATE
    beat = t % 0.5
    thump = (0.7 * np.sin(2 * np.pi * 55 * t) * np.exp(-beat / 0.08)).astype(np.float32)
    thump[: 4 * RATE] *= 0.2
    material = {"kick": np.repeat(thump[:, None], 2, 1), "bed": _noise_of(MIDDLE, 3, 16) * 0.5}
    rendered = _desk(score, material)
    got = standards.measure(score, rendered)
    song = gate.Song(rendered.mix, bpm=120.0, scored=True)
    (d, e), = song.drops(gate.drops_of(score))
    want = gate.hit_rise(song.mono, list(song.kicks), (song.span(d, e).start / RATE, song.span(d, e).stop / RATE))
    drop = next(p for p in got["passages"] if p["kind"] == "drop")
    assert want is not None and drop["attack"] == pytest.approx(want, abs=0.01)


def test_a_tune_with_nothing_in_the_cut_band_has_nothing_to_uncover():
    silent = {"thirds": [-200.0] * len(passage.CENTRES), "air": 0.0, "voice band": 0.0}
    loud = {"thirds": [-10.0] * len(passage.CENTRES), "air": 1.0, "voice band": 1.0}
    got = _got([_drop("drop 1", -9.0) | {"tracks": {"kick": loud, "pad": loud}}])
    got["roles"] = got["roles"] | {"hook": "lead"}
    faults = [{"id": "lead_over_drums", "where": "drop 1", "severity": 2.0, "off": -2.0, "leader": "lead"}]
    assert engineer.uncover(SECTIONED, faults, got) == []
    got["passages"][0]["tracks"]["hook"] = silent
    assert engineer.uncover(SECTIONED, faults, got) == []


def test_a_mono_track_beside_a_stereo_one_goes_through_the_whole_mend():
    """The full mend of song 99 died on "operands could not be broadcast together with shapes (16384,2) (16384,)"."""
    from djai.lean.producer import lead_level

    score = {"style": "club", "bpm": 120, "sections": [{"name": "drop 1", "kind": "drop", "from": 1, "to": 5}], "master": {"lufs": -9.0},
             "tracks": [{"name": "kick", "sound": "kick.punch"}, {"name": "hook", "sound": "lead.supersaw", "role": "lead"}]}
    material = {"kick": _noise_of(MIDDLE, 3, 16) * 0.5, "hook": _noise_of(MIDDLE, 4, 16) * 0.2}

    def mono_hook(s, m):
        out = _desk(s, m)
        out.tracks["hook"] = out.tracks["hook"][:, 0]                            # one part arrives mono
        return out

    got = engineer.mend(score, material, rounds=3, render_it=mono_hook)
    assert got["table"] and "next" in got
    stereo = _noise_of(MIDDLE, 5, 16)
    assert lead_level._tone(stereo) == pytest.approx(lead_level._tone(stereo[:, 0]), abs=0.5)


def test_a_drop_that_carries_on_from_a_drop_asks_for_no_bass_out_in_the_middle_of_it():
    score = {"sections": [{"name": "build", "kind": "build", "from": 1, "to": 3}, {"name": "drop 1", "kind": "drop", "from": 3, "to": 5},
                          {"name": "drop 1b", "kind": "drop", "from": 5, "to": 7}], "tracks": [{"name": "kick", "sound": "kick.punch"}]}
    t = np.arange(12 * RATE) / RATE
    mix = np.repeat((0.5 * np.sin(2 * np.pi * 55 * t))[:, None], 2, axis=1).astype(np.float32)
    rendered = types.SimpleNamespace(rate=RATE, mix=mix, tracks={"kick": mix}, at=lambda bar: int((bar - 1) * 2 * RATE),
                                     report={"tracks": {"kick": {"role": "kick"}}})
    got = {p["name"]: p for p in standards.measure(score, rendered)["passages"]}
    assert "bass_out_db" in got["drop 1"] and "bass_out_db" not in got["drop 1b"]


CHOPPED = [{"name": "build", "kind": "build", "from": 1, "to": 3}, {"name": "drop chops", "kind": "drop", "from": 3, "to": 5},
           {"name": "drop sung", "kind": "drop", "from": 5, "to": 7}, {"name": "pause", "kind": "break", "from": 7, "to": 8},
           {"name": "drop 2", "kind": "drop", "from": 8, "to": 10}]


def test_neighbouring_drop_sections_are_one_drop():
    assert [[s["name"] for s in run] for run in gate.drop_runs({"sections": CHOPPED})] == [["drop chops", "drop sung"], ["drop 2"]]
    assert gate.drop_runs({}) == []


def test_nothing_is_asked_at_the_seam_inside_a_drop_and_the_later_drop_is_read_whole():
    t = np.arange(20 * RATE) / RATE
    level = np.where(t < 8, 0.5, np.where(t < 12, 0.2, 0.5))                    # the sung half of drop 1 is quieter
    mix = np.repeat((level * np.sin(2 * np.pi * 300 * t))[:, None], 2, axis=1).astype(np.float32)
    rendered = types.SimpleNamespace(rate=RATE, mix=mix, tracks={"kick": mix}, at=lambda bar: int((bar - 1) * 2 * RATE),
                                     report={"tracks": {"kick": {"role": "kick"}}})
    score = {"bpm": 120, "sections": CHOPPED, "tracks": [{"name": "kick", "sound": "kick.punch"}]}
    got = standards.measure(score, rendered)
    drops = {p["name"]: p for p in got["passages"] if p["kind"] == "drop"}
    assert [n for n, p in drops.items() if "bass_out_db" in p] == ["drop chops", "drop 2"], "after the pause the bar may be filtered"
    assert drops["drop sung"]["run"] == "drop chops" and drops["drop chops"]["run_lufs"] > drops["drop sung"]["lufs"] + 3
    assert not [f for f in standards.judge(score, got) if f["id"] == "later_drop"], "a sung drop is no later drop"


def test_a_later_drop_weaker_than_the_first_is_raised_over_all_its_sections():
    got = _got([_drop("drop chops", -9.0, run="drop chops", run_lufs=-9.0), _drop("drop sung", -12.0, run="drop chops"),
                _drop("drop 2", -11.0, run="drop 2", run_lufs=-11.0), _drop("drop 2 sung", -8.0, run="drop 2")])
    faults = [f for f in standards.judge({"style": "house"}, got) if f["id"] == "later_drop"]
    assert [(f["where"], f["value"]) for f in faults] == [("drop 2", -2.0)]
    score = {"sections": CHOPPED[:4] + [{"name": "drop 2", "kind": "drop", "from": 8, "to": 10},
                                        {"name": "drop 2 sung", "kind": "drop", "from": 10, "to": 12}],
             "tracks": [{"name": "kick", "sound": "kick.punch"}]}
    for p in got["passages"]:
        p["tracks"] = {"kick": {}}
    moves: list = []
    engineer._later_drop_move(score, faults, {p["name"]: p for p in got["passages"]}, {"kick": "kick"},
                              lambda *a: moves.append(a))
    changed = copy.deepcopy(score)
    moves[0][-1](changed)
    assert changed["tracks"][0]["moves"]["level"][1][0] == 8 and changed["tracks"][0]["moves"]["level"][2][0] == 12


def test_a_step_is_taken_back_when_one_of_the_five_gets_worse():
    before = {"five": {"attack": 6.7, "peak over average": 9.8, "loudest 8 bars": -10.3, "singer clarity": 0.55, "drop over build": 3.2}}
    after = {"five": before["five"] | {"attack": 5.5, "loudest 8 bars": -11.2}}
    assert engineer.worse(before, after) == "attack 1.2 dB, loudest 8 bars 0.9 dB"
    near = {"five": {"attack": 6.3, "peak over average": 9.4, "loudest 8 bars": -10.55, "singer clarity": 0.53, "drop over build": 2.95}}
    assert engineer.worse(before, near) == "", "inside each margin"
    assert engineer.worse(before, {"five": before["five"] | {"singer clarity": 0.5}}) == "singer clarity 0.05"
    assert engineer.worse(before, {"five": before["five"] | {"singer clarity": None}}) == "", "nothing read, nothing said"


def _low_end(kick: float, bass: float):
    thirds = lambda db: [db if c <= 100 else -200.0 for c in passage.CENTRES]
    got = _got([_drop("drop 1", -9.0, bass_out_db=12.0)])
    got["passages"][0]["tracks"] = {"kick": {"thirds": thirds(kick)}, "bass": {"thirds": thirds(bass)}}
    fault = {"id": "tone", "region": "50 to 100 Hz", "hz": 63, "off": 1.5, "value": -5.0, "severity": 2.0, "where": "drop 1"}
    return got, [fault]


def test_kick_and_bass_give_way_to_each_other_in_time_then_one_of_them_by_3_db_at_most():
    score = copy.deepcopy(SECTIONED)
    got, faults = _low_end(-10.0, -10.5)
    moves = engineer.propose(score, faults, got | {"start_levels": {}})
    assert [m[0] for m in moves] == [("tone", "low room")]
    ducked = engineer.apply(score, moves)
    bass = next(t for t in ducked["tracks"] if t["name"] == "bass")
    duck = next(d for d in bass["strip"] if d["kind"] == "dynamic_eq")
    assert duck["key"] == "kick" and duck["shape"] == "low" and "level" not in bass
    assert "level" not in next(t for t in ducked["tracks"] if t["name"] == "kick"), "nothing is cut yet"
    cut = engineer.apply(ducked, engineer.propose(ducked, faults, got | {"start_levels": {}}))
    level = {t["name"]: t.get("level", 0.0) for t in cut["tracks"]}
    assert level["kick"] < 0 and level["bass"] == 0.0, "one part, the one that holds the most"
    again = engineer.apply(cut, engineer.propose(cut, faults, got | {"start_levels": {"kick": 0.0}}))
    twice = engineer.apply(again, engineer.propose(again, faults, got | {"start_levels": {"kick": 0.0}}))
    assert next(t for t in twice["tracks"] if t["name"] == "kick")["level"] >= -3.0, "never more than 3 dB off one part"


def test_a_refused_duck_leaves_the_one_cut():
    got, faults = _low_end(-10.0, -10.5)
    moves = engineer.propose(SECTIONED, faults, got | {"start_levels": {}, "refused": {("tone", "low room")}})
    assert [m[0][:2] for m in moves] == [("tone", "50 to 100 Hz")]


@pytest.mark.parametrize("clear, kept", [(0.5, True), (0.4, False)])
def test_the_singer_s_s_hold_is_one_step_under_the_same_rule(monkeypatch, clear, kept):
    monkeypatch.setattr(engineer.voice_chain, "held_s", lambda score, material: ({**score, "held": True}, ["voice: its lift of the top is held"]))
    monkeypatch.setattr(engineer, "figures", lambda score, got, rendered: {"singer clarity": clear if score.get("held") else 0.5})
    got = engineer.improve(copy.deepcopy(SCORE), _material(harsh_db=12.0), render_it=_desk)
    assert got["score"].get("held", False) is kept
    said = next(n for n in got["notes"] if "lift of the top" in n)
    assert ("singer clarity 0.10" in said) is not kept


def _mono_case(voice_plays, voice_side=0.9):
    k = min(range(len(passage.CENTRES)), key=lambda i: abs(passage.CENTRES[i] - 2000))
    score = {"sections": [{"name": "build 2", "kind": "build", "from": 9, "to": 17}, {"name": "drop 2", "kind": "drop", "from": 17, "to": 25}],
             "tracks": [{"name": "voice", "part": "voice", "strip": [], "play": voice_plays},
                        {"name": "pad", "sound": "pad.warm", "strip": [], "play": [{"hold": 1, "from": 9, "to": 25}]}]}
    thirds = lambda v: [v if i == k else 0.0 for i in range(len(passage.CENTRES))]
    got = {"roles": {"voice": "voice", "pad": "chords"}, "passages": [{"name": "build 2", "kind": "build", "tracks": {
        "voice": {"side thirds": thirds(voice_side), "thirds": [0.0] * len(passage.CENTRES)},
        "pad": {"side thirds": thirds(1.0 - voice_side), "thirds": [0.0] * len(passage.CENTRES)}}}]}
    fault = {"id": "third_mono_loss", "where": "build 2", "severity": 1.0, "off": -0.3, "lost": [(passage.CENTRES[k], -1.3)]}
    moves: list = []
    engineer._mono_move(score, [fault], got, lambda key, f, note, change: moves.append((key, note, change)))
    changed = copy.deepcopy(score)
    moves[0][2](changed)
    narrowed = {t["name"]: t for t in changed["tracks"] if any(d["kind"] == "midside" for d in t["strip"])}
    return changed, narrowed, moves[0][1]


def test_the_singer_who_holds_a_third_that_folds_badly_is_narrowed_there_and_only_there():
    plays = [{"take": [1, 5], "at": 11}, {"take": [5, 13], "at": 17}]
    changed, narrowed, note = _mono_case(plays)
    assert list(narrowed) == ["voice in build 2"] and "voice" in note and "2000" not in note.split()[0]
    assert narrowed["voice in build 2"]["play"] == plays[:1] and changed["tracks"][0]["play"] == plays[1:]


def test_a_take_that_runs_over_the_section_s_border_is_not_cut_for_it():
    changed, narrowed, note = _mono_case([{"take": [1, 13], "at": 11}])
    assert list(narrowed) == ["voice"] and len(changed["tracks"]) == 2 and "all through" in note


def test_the_singer_who_holds_little_of_it_is_left_alone():
    _, narrowed, _ = _mono_case([{"take": [1, 5], "at": 11}], voice_side=0.2)
    assert list(narrowed) == ["pad in build 2"] or list(narrowed) == ["pad"]


def test_a_render_already_measured_is_not_made_again():
    material = _material(harsh_db=12.0)
    seen: list = []

    def counted(s, m):
        seen.append(1)
        return _desk(s, m)

    plain = engineer.mend(copy.deepcopy(SCORE), material, render_it=counted)
    renders = len(seen)
    first = json.loads(json.dumps(engineer.measured(copy.deepcopy(SCORE), material, _desk(copy.deepcopy(SCORE), material))))
    seen.clear()
    reused = engineer.mend(copy.deepcopy(SCORE), material, render_it=counted, first=first)
    assert len(seen) == renders - 1
    assert reused["score"] == plain["score"] and reused["table"] == plain["table"] and reused["unmet"] == plain["unmet"]
    seen.clear()
    engineer.mend(copy.deepcopy(SCORE) | {"bpm": 125}, material, render_it=counted, first=first)
    assert len(seen) == renders, "another score: rendered afresh"


def test_a_batch_that_costs_is_tried_again_by_kind_the_safe_kinds_first(monkeypatch):
    move = lambda key, mark: (key, 1.0, mark, lambda s, m=mark: s.setdefault("marks", []).append(m))
    batch = [move(("bus", "drums"), "clip"), move(("leader", "drops"), "lift"), move(("mono third", "pad", 400), "narrow"),
             move(("soften", "clap"), "soften")]
    monkeypatch.setattr(engineer, "propose", lambda score, faults, got: [m for m in batch if m[2] not in score.get("marks", [])])
    monkeypatch.setattr(standards, "judge", lambda s, got: [{"id": "tone", "where": "drop 1", "severity": 9.0 - len(s.get("marks", []))}])
    monkeypatch.setattr(engineer, "figures", lambda s, got, rendered: {"attack": 5.0 if {"clip", "soften"} & set(s.get("marks", [])) else 7.0})
    monkeypatch.setattr(standards, "penalty", lambda faults: sum(f["severity"] for f in faults))
    monkeypatch.setattr(standards, "line", lambda f: "")
    tried: list = []
    monkeypatch.setattr(engineer.style_rules, "faults", lambda *a, **k: [], raising=False)

    def render(s, m):
        tried.append(tuple(s.get("marks", [])))
        return _desk(copy.deepcopy(SCORE), m)

    got = engineer.improve(copy.deepcopy(SCORE), _material(harsh_db=12.0), rounds=8, render_it=render)
    assert got["score"]["marks"] == ["narrow", "lift"], "the safe kinds are kept, the two that cost the hits are not"
    assert len(tried[1]) == 4 and tried[2] == ("narrow",) and tried[3] == ("narrow", "lift")


def test_a_singer_who_leads_a_drop_under_the_drums_is_lifted_first_and_on_its_own():
    got = _got([_drop("drop 1", -9.0, lead_top=-0.4), _drop("drop 2", -9.0, lead_top=9.0)])
    for p in got["passages"]:
        p["tracks"] = {"kick": {}, "voice": {}, "pad": {}}
    under = lambda where, value: {"id": "lead_over_drums", "where": where, "leader": "voice", "value": value, "off": value - 3.0, "severity": 2.0}
    moves = engineer.voice_first(SECTIONED, [under("drop 1", -1.3), under("drop 2", 2.0)], got)
    changed = engineer.apply(SECTIONED, moves)
    level = {t["name"]: (t.get("moves") or {}).get("level") for t in changed["tracks"]}
    assert level["voice"] == [[1, 0.0], [9, 4.6, "hold"], [17, 0.0, "hold"], [25, 1.0, "hold"], [33, 0.0, "hold"]]
    assert level["pad"] is None and level["kick"] is None, "nothing else is touched"
    assert engineer.voice_first(SECTIONED, [under("drop 1", -1.3) | {"leader": "lead"}], got) == []


def test_curing_a_floor_may_cost_loudness_and_nothing_else():
    before = {"five": {"loudest 8 bars": -9.0, "singer clarity": 0.7, "drop over build": 3.0}}
    after = {"five": {"loudest 8 bars": -10.0, "singer clarity": 0.6, "drop over build": 3.0}}
    assert engineer.worse(before, after, free=("loudest 8 bars",)) == "singer clarity 0.10"
    assert engineer.worse(before, after) == "loudest 8 bars 1.0 dB, singer clarity 0.10"


def test_the_singer_still_short_of_the_drums_after_one_lift_gets_a_second(monkeypatch):
    calls: list = []

    def lift(score, faults, got):
        calls.append(len(calls))
        return [(("voice", "drop 1"), 2.0, f"lift {len(calls)}", lambda s: s.setdefault("marks", []).append("lift"))]

    monkeypatch.setattr(engineer, "voice_first", lift)
    monkeypatch.setattr(engineer, "propose", lambda score, faults, got: [])
    monkeypatch.setattr(standards, "judge", lambda s, got: [{"id": "tone", "where": "drop 1", "severity": 9.0 - len(s.get("marks", []))}])
    monkeypatch.setattr(standards, "penalty", lambda faults: sum(f["severity"] for f in faults))
    monkeypatch.setattr(standards, "line", lambda f: "")
    monkeypatch.setattr(engineer, "figures", lambda s, got, rendered: {})
    got = engineer.improve(copy.deepcopy(SCORE), _material(harsh_db=12.0), rounds=8, render_it=lambda s, m: _desk(copy.deepcopy(SCORE), m))
    assert got["score"]["marks"] == ["lift", "lift"] and len(calls) == 2, "twice at most"


def test_clarity_read_by_sections_agrees_with_the_whole_and_reads_only_what_changed(monkeypatch):
    rng = np.random.default_rng(5)
    n = 40 * RATE
    t = np.arange(n) / RATE
    singer = np.repeat((np.sin(2 * np.pi * 440 * t) * (np.sin(2 * np.pi * 0.4 * t) > 0) * 0.3 + rng.normal(0, 0.002, n))[:, None], 2, 1).astype(np.float32)
    rest = np.repeat(rng.normal(0, 0.05, n)[:, None], 2, 1).astype(np.float32)
    rest[20 * RATE:] *= 4
    spans = [(0, 10 * RATE), (10 * RATE, 20 * RATE), (20 * RATE, 30 * RATE), (30 * RATE, n)]
    engineer._BANDS.clear()
    assert engineer.clear_by_sections(singer, rest, spans) == pytest.approx(engineer.voice_out.clarity(singer, rest), abs=0.005)
    read: list = []
    real = engineer.voice_out._bands
    monkeypatch.setattr(engineer.voice_out, "_bands", lambda x: read.append(len(x)) or real(x))
    engineer.clear_by_sections(singer, rest, spans)
    assert read == [], "nothing changed, nothing filtered"
    changed = rest.copy()
    changed[32 * RATE:34 * RATE] *= 0.5
    assert engineer.clear_by_sections(singer, changed, spans) == pytest.approx(engineer.voice_out.clarity(singer, changed), abs=0.005)
    assert len([r for r in read if r < n]) == 1, "only the last section's rest"


def test_a_track_that_did_not_change_is_not_read_again(monkeypatch):
    score, material = copy.deepcopy(SCORE), _material(harsh_db=12.0)
    standards._READ.clear()
    first = standards.measure(score, _desk(score, material))
    read: list = []
    real = standards._track_bands
    monkeypatch.setattr(standards, "_track_bands", lambda x, rate: read.append(1) or real(x, rate))
    again = standards.measure(score, _desk(score, material))
    assert read == [] and again["passages"][0]["tracks"] == first["passages"][0]["tracks"]
    changed = copy.deepcopy(score)
    next(t for t in changed["tracks"] if t["name"] == "bed")["level"] = -6.0
    standards.measure(changed, _desk(changed, material))
    assert 0 < len(read) <= len(first["passages"]), "the changed track, once for each passage it sounds in"


def test_a_broken_floor_is_cured_first_by_clipping_the_drum_bus_less_and_only_then_by_the_master():
    got = _got([_drop("drop 1", -9.0, peaks=8.4), _drop("drop 2", -9.0, peaks=9.5)])
    score = SECTIONED | {"master": {"lufs": -9.0}, "buses": {"drums": {"tracks": ["kick"], "strip": [{"kind": "clip", "ceiling_db": -8.0}]},
                                                             "music": {"tracks": ["pad"], "strip": [{"kind": "clip", "ceiling_db": -7.0}]}}}
    faults = standards.judge(score, got)
    moves = engineer.floor_first(score, faults, got["roles"])
    changed = engineer.apply(score, moves)
    assert changed["buses"]["drums"]["strip"][0]["ceiling_db"] == -5.0 and changed["buses"]["music"] == score["buses"]["music"]
    assert changed["master"] == score["master"], "the gain is not where the peaks are lost"
    bare = {k: v for k, v in score.items() if k != "buses"}
    assert engineer.apply(bare, engineer.floor_first(bare, faults, got["roles"]))["master"]["lufs"] == -9.8, "no clip to ease"
    assert engineer.floor_first(score, standards.judge(score, _got([_drop("drop 1", -9.0, peaks=9.2)])), got["roles"]) == []
    weak = _got([_drop("drop 1", -9.0, hits=4.5)])
    assert engineer.floor_first(score, standards.judge(score, weak), weak["roles"]), "the hits' floor too"



def test_a_round_with_one_move_that_breaks_a_floor_keeps_the_other_three(monkeypatch):
    move = lambda key, mark: (key, 1.0, mark, lambda s, m=mark: s.setdefault("marks", []).append(m))
    batch = [move(("tone", "a"), "trim"), move(("tone", "b"), "bad"), move(("slope", "c"), "shelf"), move(("voice",), "lift")]
    monkeypatch.setattr(engineer, "propose", lambda score, faults, got: [m for m in batch if m[2] not in score.get("marks", [])
                                                                         and m[0] not in got.get("refused", ())])
    floor = {"id": "attack", "where": "drop 1", "severity": 2.0, "off": -2.0}
    monkeypatch.setattr(standards, "judge", lambda s, got: [{"id": "tone", "where": "drop 1", "severity": 9.0 - len(s.get("marks", []))},
                                                            *([floor] if "bad" in s.get("marks", []) else [])])
    monkeypatch.setattr(standards, "penalty", lambda faults: sum(f["severity"] for f in faults))
    monkeypatch.setattr(standards, "line", lambda f: "")
    monkeypatch.setattr(engineer, "figures", lambda s, got, rendered: {})
    got = engineer.improve(copy.deepcopy(SCORE), _material(harsh_db=12.0), rounds=6, render_it=lambda s, m: _desk(copy.deepcopy(SCORE), m))
    assert sorted(got["score"]["marks"]) == ["lift", "shelf", "trim"], got["notes"]
    assert any(n.startswith("not kept: bad would have broken a floor (attack)") for n in got["notes"]), got["notes"]


def test_the_level_between_the_kicks_against_on_them_over_the_loudest_8_bars():
    bpm, bars = 120, 16
    t = np.arange(int(bars * 240 / bpm * RATE)) / RATE
    beat = t % (60 / bpm)
    kick = np.sin(2 * np.pi * 60 * t) * np.exp(-beat / 0.04) * (beat < 0.12)
    bed = 0.1 * np.sin(2 * np.pi * 330 * t)
    quiet_half = np.where(t < bars * 240 / bpm / 2, 0.2, 1.0)                  # the loudest 8 bars are the last
    dry = (kick * quiet_half).astype(np.float32)
    full = ((kick + bed) * quiet_half).astype(np.float32)
    mono = lambda x: np.repeat(x[:, None], 2, 1)
    assert standards.between_kicks(mono(dry), RATE, bpm) < -30
    assert standards.between_kicks(mono(full), RATE, bpm) == pytest.approx(standards.between_kicks(mono(full[len(t) // 2:]), RATE, bpm), abs=0.5)
    assert -20 < standards.between_kicks(mono(full), RATE, bpm) < -8
    assert standards.between_kicks(mono(bed.astype(np.float32)), RATE, bpm) is None, "no kick, nothing to read"
    got = standards.measure({"bpm": bpm, "sections": [{"name": "drop 1", "kind": "drop", "from": 1, "to": 17}],
                             "tracks": [{"name": "kick", "sound": "kick.punch"}]},
                            types.SimpleNamespace(rate=RATE, mix=mono(full), tracks={"kick": mono(full)}, at=lambda b: int((b - 1) * 2 * RATE),
                                                  report={"tracks": {"kick": {"role": "kick"}}}))
    assert any("between the kicks" in n for n in standards.notes(got))


@pytest.mark.parametrize("style, value, said", [("house", -5.2, True), ("house", -3.0, False), ("afro_house", -1.8, False),
                                                ("future_rave", -3.5, True), ("reggaeton", -9.0, False)])
def test_too_little_between_the_kicks_is_a_remark_by_the_style_s_own_figure(style, value, said):
    got = _got([_drop("drop 1", -9.0, between_kicks_db=value)])
    found = [f for f in standards.judge({"style": style}, got) if f["id"] == "between_kicks"]
    assert bool(found) is said and all(f["remark"] and f["severity"] > 0 for f in found), found


def test_what_sustains_comes_up_ducked_under_the_kick_before_anything_else_is_raised():
    got = _got([_drop("drop 1", -9.0, between_kicks_db=-6.0)])
    silent = dict.fromkeys(("low", "voice band", "over lead", "air", "low side", "side", "sub", "square", *standards.REGIONS), 0.0)
    got["passages"][0]["tracks"] = {n: silent | {"thirds": [-200.0] * len(passage.CENTRES)} for n in ("kick", "bass", "pad", "voice")}
    faults = [f for f in standards.judge(SECTIONED, got) if f["id"] == "between_kicks"]
    moves = engineer.propose(SECTIONED, faults, got)
    assert [m[0] for m in moves] == [("between", "drop 1")]
    changed = engineer.apply(SECTIONED, moves)
    tracks = {t["name"]: t for t in changed["tracks"]}
    assert tracks["pad"]["duck"] == {"by": "kick", "depth_db": 5.0, "beats": 0.5} and tracks["pad"]["moves"]["level"][1][1] == 1.5
    assert "moves" not in tracks["bass"] and "moves" not in tracks["voice"] and "master" not in changed or changed["master"] == SECTIONED["master"]


@pytest.mark.parametrize("style, lufs, said", [("afro_house", -11.1, []), ("afro_house", -9.9, []), ("afro_house", -11.8, ["remark"]),
                                               ("house", -11.1, ["remark"]), ("house", -9.9, ["remark"])])
def test_afro_house_is_accepted_quieter_without_a_remark(style, lufs, said):
    found = [f for f in standards.judge({"style": style}, _got([_drop("drop 1", lufs)])) if f["id"] == "loudness"]
    assert ["remark" if f.get("remark") else "fault" for f in found] == said


@pytest.mark.parametrize("clear, kept", [(0.62, True), (0.45, False)])
def test_a_singer_far_over_the_drums_is_brought_down_while_his_words_stay_clear(monkeypatch, clear, kept):
    monkeypatch.setattr(engineer, "cap_the_lead", lambda score, got: ({**score, "capped": True}, ["drop 1: voice -3 dB"]) if not score.get("capped") else (score, []))
    monkeypatch.setattr(engineer, "figures", lambda score, got, rendered: {"singer clarity": clear if score.get("capped") else 0.8})
    got = engineer.improve(copy.deepcopy(SCORE), _material(harsh_db=12.0), render_it=_desk)
    assert got["score"].get("capped", False) is kept, got["notes"]


def test_a_mend_that_was_killed_goes_on_from_what_it_had_read(tmp_path):
    material, seen = _material(harsh_db=12.0), []

    def counted(s, m):
        seen.append(1)
        return _desk(s, m)

    first = engineer.mend(copy.deepcopy(SCORE), material, render_it=counted, kept=tmp_path)
    renders = len(seen)
    assert renders > 1 and len(list(tmp_path.glob("*.json"))) >= 1
    seen.clear()
    again = engineer.mend(copy.deepcopy(SCORE), material, render_it=counted, kept=tmp_path)
    assert again["score"] == first["score"] and again["notes"] == first["notes"] and again["table"] == first["table"]
    assert len(seen) <= 1, "only what has to hear the audio"
    for file in sorted(tmp_path.glob("*.json"))[1:]:                   # killed half way: the rest is rendered as before
        file.unlink()
    seen.clear()
    assert engineer.mend(copy.deepcopy(SCORE), material, render_it=counted, kept=tmp_path)["score"] == first["score"]
    assert 0 < len(seen) <= renders


def test_where_the_cut_on_one_low_part_is_refused_the_other_low_part_is_offered():
    got, faults = _low_end(-10.0, -10.5)
    duck = {("tone", "low room")}
    first = engineer.propose(SECTIONED, faults, got | {"start_levels": {}, "refused": duck})
    assert "kick" in first[0][2]
    second = engineer.propose(SECTIONED, faults, got | {"start_levels": {}, "refused": duck | {first[0][0]}})
    assert second and second[0][0] != first[0][0]
    assert engineer.apply(SECTIONED, second)["tracks"][1]["level"] < 0, "the bass, once the kick was refused"


def test_after_a_floor_s_cure_the_loudness_is_measured_from_there(monkeypatch):
    monkeypatch.setattr(engineer, "floor_first", lambda score, faults, roles: [] if "eased" in score.get("marks", []) else [
        (("floor",), 2.0, "eased", lambda s: s.setdefault("marks", []).append("eased"))])
    monkeypatch.setattr(engineer, "propose", lambda score, faults, got: [(("tone", "a"), 1.0, "trim", lambda s: s.setdefault("marks", []).append("trim"))]
                        if "trim" not in score.get("marks", []) else [])
    monkeypatch.setattr(standards, "judge", lambda s, got: [{"id": "tone", "where": "drop 1", "severity": 9.0 - len(s.get("marks", []))}])
    monkeypatch.setattr(standards, "penalty", lambda faults: sum(f["severity"] for f in faults))
    monkeypatch.setattr(standards, "line", lambda f: "")
    monkeypatch.setattr(engineer, "figures", lambda s, got, rendered: {"loudest 8 bars": -10.5 if s.get("marks") else -9.0})
    got = engineer.improve(copy.deepcopy(SCORE), _material(harsh_db=12.0), rounds=6, render_it=lambda s, m: _desk(copy.deepcopy(SCORE), m))
    assert got["score"]["marks"] == ["eased", "trim"], got["notes"]


def test_a_thin_third_is_lifted_a_little_on_the_part_that_fills_it_and_the_next_one_where_that_is_refused():
    k = min(range(len(passage.CENTRES)), key=lambda i: abs(passage.CENTRES[i] - 4032))
    thirds = lambda share: [10 * np.log10(share) if i == k else -200.0 for i in range(len(passage.CENTRES))]
    got = _got([_drop("drop 1", -9.0, bass_out_db=12.0)])
    got["passages"][0]["tracks"] = {n: {"thirds": thirds(v)} for n, v in (("kick", 0.26), ("pad", 0.26), ("voice", 0.48))}
    fault = {"id": "tone", "region": "2 to 5 kHz", "hz": 4032, "off": -3.0, "value": -29.0, "severity": 3.0, "where": "drop 1"}
    moves = engineer.propose(SECTIONED, [fault], got)
    assert [m[0] for m in moves] == [("thin", "2 to 5 kHz", "pad")], "the instrument first, though the singer fills more; never the kick"
    again = engineer.propose(SECTIONED, [fault], got | {"refused": {moves[0][0]}})
    assert [m[0] for m in again] == [("thin", "2 to 5 kHz", "voice")], "the singer last"
    voice = next(t for t in engineer.apply(SECTIONED, again)["tracks"] if t["name"] == "voice")
    assert next(d for d in voice["strip"] if d["kind"] == "eq" and d.get("why") == engineer.MARK)["bands"] == [[4032, 3.0, 0.7]], "3 dB at most"
    assert engineer.propose(SECTIONED, [fault | {"hz": 63, "region": "50 to 100 Hz"}], got) == [], "the low end is never boosted"


def test_the_score_s_why_says_what_was_changed_not_what_was_refused():
    got = engineer.improve(copy.deepcopy(SCORE), _material(harsh_db=12.0), render_it=_desk)
    assert any(n.startswith("not kept") for n in got["notes"]), "something was refused on this one"
    why = got["score"]["master"]["why"]
    assert "not kept" not in why and "round 1:" in why


def test_the_chords_give_way_under_the_singer_where_they_cover_him():
    got = _got([_drop("drop 1", -9.0), _drop("drop 2", -9.0)])
    got["passages"][0]["tracks"] = {"kick": {"voice band": 5.0}, "pad": {"voice band": 0.6}, "voice": {"voice band": 1.0}}
    got["passages"][1]["tracks"] = {"kick": {"voice band": 5.0}, "pad": {"voice band": 0.6}}          # nobody sings here
    moves = engineer.voice_room(SECTIONED, got)
    changed = engineer.apply(SECTIONED, moves)
    pad = next(t for t in changed["tracks"] if t["name"] == "pad")
    duck = next(d for d in pad["strip"] if d["kind"] == "dynamic_eq")
    assert (duck["hz"], duck["top_hz"], duck["key"]) == (1000.0, 5000.0, "voice") and duck["range_db"] == 3.0
    assert "strip" not in next(t for t in changed["tracks"] if t["name"] == "kick")
    got["passages"][0]["tracks"]["pad"] = {"voice band": 0.1}
    assert engineer.voice_room(SECTIONED, got) == [], "what covers little of him stays as it is"
    assert engineer.voice_room(changed, _got([_drop("drop 1", -9.0) | {"tracks": {"pad": {"voice band": 0.6}, "voice": {"voice band": 1.0}}}])) == [], "once"


def test_the_loop_stops_when_two_kept_rounds_in_a_row_bring_little(monkeypatch):
    move = lambda i: (("tone", str(i)), 1.0, f"m{i}", lambda s, m=i: s.setdefault("marks", []).append(m))
    monkeypatch.setattr(engineer, "propose", lambda score, faults, got: [move(len(score.get("marks", [])))])
    monkeypatch.setattr(standards, "judge", lambda s, got: [{"id": "tone", "where": "drop 1",
                                                            "severity": [9.0, 6.0, 5.9, 5.8, 3.0, 1.0][len(s.get("marks", []))]}])
    monkeypatch.setattr(standards, "penalty", lambda faults: sum(f["severity"] for f in faults))
    monkeypatch.setattr(standards, "line", lambda f: "")
    monkeypatch.setattr(engineer, "figures", lambda s, got, rendered: {})
    got = engineer.improve(copy.deepcopy(SCORE), _material(harsh_db=12.0), rounds=8, render_it=lambda s, m: _desk(copy.deepcopy(SCORE), m))
    assert got["score"]["marks"] == [0, 1, 2], "9 -> 6, then 0.1 and 0.1: stopped"
    assert "after each kept round: 6, 5.9, 5.8" in got["report"]


def _verse(lufs, *parts):
    silent = dict.fromkeys(("low", "voice band", "over lead", "air", "low side", "side", "sub", "square", *standards.REGIONS), 0.0)
    return {"kind": "verse", "name": "verse 1", "lufs": lufs, "tracks": {n: silent for n in parts}}


@pytest.mark.parametrize("lufs, parts, said", [(-18.6, ("voice", "kick"), True), (-15.5, ("voice", "kick"), False),
                                               (-18.6, ("voice", "pad"), False)])
def test_a_verse_with_a_beat_is_remarked_only_beyond_7_db_under_the_drop(lufs, parts, said):
    got = _got([_verse(lufs, *parts), _drop("drop 1", -9.0)])
    found = [f for f in standards.judge({"style": "house"}, got) if f["id"] == "verse_under_drop"]
    assert bool(found) is said and all(f["remark"] and f["severity"] > 0 for f in found), found


@pytest.mark.parametrize("second, severity", [(-9.8, None), (-10.4, 0.0), (-11.8, 1.0)])
def test_a_later_drop_is_weaker_only_beyond_1_db_and_is_a_remark(second, severity):
    got = _got([_drop("drop 1", -9.0), _drop("drop 2", second)])
    found = [f for f in standards.judge({"style": "house"}, got) if f["id"] == "later_drop"]
    assert (found == []) if severity is None else (found[0]["remark"] and (found[0]["severity"] > 0) == (severity > 0)), found


def test_a_verse_nearly_as_loud_as_the_drop_is_a_remark_under_3_db():
    found = [f for f in standards.judge({"style": "house"}, _got([_verse(-11.0, "voice", "kick"), _drop("drop 1", -9.0)]))
             if f["id"] == "verse_under_drop"]
    assert found and found[0]["remark"] and found[0]["low"] == 3.0


def test_the_build_s_step_is_taken_though_finding_a_bad_move_used_up_the_rounds(monkeypatch):
    move = lambda i: (("tone", str(i)), 1.0, f"m{i}", lambda s, m=i: s.setdefault("marks", []).append(m))
    monkeypatch.setattr(engineer, "propose", lambda score, faults, got: [move(i) for i in range(6)])
    floor = {"id": "attack", "where": "drop 1", "severity": 2.0, "off": -2.0}
    monkeypatch.setattr(standards, "judge", lambda s, got: [floor] if s.get("marks") else [])
    monkeypatch.setattr(standards, "penalty", lambda faults: 5.0)
    monkeypatch.setattr(standards, "line", lambda f: "")
    monkeypatch.setattr(engineer, "figures", lambda s, got, rendered: {})
    monkeypatch.setattr(engineer, "build_step", lambda s, got: ({**s, "built": True}, ["build down"]) if not s.get("built") else (s, []))
    got = engineer.improve(copy.deepcopy(SCORE), _material(harsh_db=12.0), rounds=3, render_it=lambda s, m: _desk(copy.deepcopy(SCORE), m))
    assert got["score"].get("built"), got["notes"]


def test_the_cap_on_the_singer_takes_the_build_down_with_it_where_that_is_what_it_cost(monkeypatch):
    monkeypatch.setattr(engineer, "cap_the_lead", lambda s, got: ({**s, "capped": True}, ["voice -2.5 dB"]) if not s.get("capped") else (s, []))
    monkeypatch.setattr(engineer, "build_step", lambda s, got: ({**s, "built": True}, ["build down"]) if s.get("capped") and not s.get("built") else (s, []))
    monkeypatch.setattr(engineer, "figures", lambda s, got, rendered: {"drop over build": 1.8 if s.get("capped") and not s.get("built") else 3.0})
    got = engineer.improve(copy.deepcopy(SCORE), _material(harsh_db=12.0), render_it=lambda s, m: _desk(copy.deepcopy(SCORE), m))
    assert got["score"].get("capped") and got["score"].get("built"), got["notes"]


def _shares(*values):
    got = _got([_drop(f"drop {i + 1}", -9.0, lead_share=v, lead_top=v + 2) for i, v in enumerate(values)])
    got["roles"] = {"kick": "kick", "hats": "hats", "clap": "snare", "shaker": "percussion", "bass": "bass", "voice": "voice"}
    for p in got["passages"]:
        p["tracks"] = {n: {"over lead": 2.0 if n == "voice" else 0.5} for n in got["roles"]}
    return got


def test_no_step_may_take_the_lead_back_under_the_drums():
    assert engineer.lost_lead(_shares(3.4, 5.0), _shares(2.4, 5.0)) == "the lead under the drums in drop 1"
    assert engineer.lost_lead(_shares(2.4, 5.0), _shares(2.0, 3.2)) == "", "it was already short, and the other stays over"


def test_where_the_lead_ends_short_the_top_drums_come_down_first_then_the_lead_up():
    score = SECTIONED | {"tracks": [{"name": n, "sound": "kick.punch"} for n in ("kick", "hats", "clap", "shaker", "bass")] + [{"name": "voice", "part": "voice"}]}
    got = _shares(2.4, 4.0)
    down = engineer.apply(score, engineer.drums_under(score, got))
    levels = {t["name"]: (t.get("moves") or {}).get("level") for t in down["tracks"]}
    assert levels["hats"] == levels["clap"] == levels["shaker"] == [[1, 0.0], [9, -1.1, "hold"], [17, 0.0, "hold"]]
    assert levels["kick"] is None and levels["bass"] is None and levels["voice"] is None
    up = engineer.apply(score, engineer.lead_over(score, got))
    assert (next(t for t in up["tracks"] if t["name"] == "voice")["moves"]["level"])[1] == [9, 0.9, "hold"]
    assert engineer.drums_under(score, _shares(3.0, 3.5)) == [] and engineer.lead_over(score, _shares(3.0)) == []


def test_a_loudness_the_limiter_holds_clips_the_drum_and_bass_buses_once():
    score = {"style": "house", "tracks": [{"name": "kick", "sound": "kick.punch"}, {"name": "low", "sound": "bass.sub"}],
             "master": {"lufs": -9.8}}
    got = {"roles": {"kick": "kick", "low": "bass"}, "peaks": {}, "passages": [],
           "master": {"lufs": -10.7, "max_limiting_db": 5.0, "reached": True}}
    moves = engineer.held_clip(score, got)
    assert len(moves) == 1
    changed = engineer.apply(score, moves)
    assert changed["master"]["lufs"] == -9.0, "asked for the aim again"
    for bus in ("drums", "bass"):
        there = changed["buses"][f"{engineer.MARK} {bus}"]
        assert there["strip"][-1]["kind"] == "clip" and there["strip"][-1]["ceiling_db"] == engineer.BUS_CLIP_DB
    assert engineer.held_clip(changed, got) == [], "once a bus"
    for master in ({"lufs": -10.7, "max_limiting_db": 2.0}, {"lufs": -9.2, "max_limiting_db": 5.0},
                   {"lufs": -10.7, "max_limiting_db": 5.0, "held_by_the_hits": True}):
        assert engineer.held_clip(score, got | {"master": master}) == [], f"not the limiter's cap: {master}"


def test_the_loop_frees_a_loudness_the_limiter_holds():
    score, material = copy.deepcopy(SCORE) | {"style": "house"}, _material()

    def held(s, m):                       # the limiter at its cap: 1 dB louder only once the buses go in clipped
        out = _desk(s, m)
        clipped = any(d["kind"] == "clip" for b in (s.get("buses") or {}).values() for d in b.get("strip") or [])
        out.mix = out.mix * (1.122 if clipped else 1.0)
        out.report["master"] = {"lufs": -9.7 if clipped else -10.7, "max_limiting_db": 5.0, "true_peak_dbtp": -1.0, "reached": False}
        return out

    got = engineer.improve(score, material, render_it=held)
    buses = got["score"].get("buses") or {}
    assert {f"{engineer.MARK} drums", f"{engineer.MARK} bass"} <= set(buses), got["notes"]
