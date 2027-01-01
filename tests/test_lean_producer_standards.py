"""The standards desk and the engineer's loop: every target has a range, a source and a sureness; a made fault is named
with its trouble word; a move is kept only when the render comes out better, and it is written down."""
import copy
import types

import numpy as np
import pytest

from djai.lean.producer import engineer, mix, passage, score as sc, standards

RATE = 44_100
NEEDED = {"slope", "low_mid", "sub", "peak_over_average", "loudness", "limiting", "clip", "true_peak", "low_side", "correlation",
          "mono_loss", "verse_under_drop", "voice_over_music", "voice_masked", "kick_over_bass", "reverb_predelay", "reverb_highpass"}


def test_every_standard_has_a_range_a_source_and_a_sureness():
    rows = standards.table()["standard"]
    assert {r["id"] for r in rows} == NEEDED
    for r in rows:
        assert ("low" in r or "high" in r) and r["source"] and r["sure"] in standards.WEIGHT and r["scale"] > 0, r["id"]
        for word in (r.get("low_trouble"), r.get("high_trouble")):
            assert word is None or word in mix.words(), f"{r['id']}: no trouble word {word}"
        for low, high in r.get("by_style", {}).values():
            assert low < high
    assert standards.standard("loudness", "afro_house")["high"] < standards.standard("loudness", "club")["high"]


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
        role = {"kick": "kick", "bass": "bass", "bed": "chords", "voice": "voice"}[t["name"]]
        x = material[t["name"]].copy()
        for step in t.get("strip") or []:
            if step["kind"] == "eq":
                spec = np.fft.rfft(x, axis=0)
                hz = np.fft.rfftfreq(len(x), 1 / RATE) + 1e-3
                for centre, db, _ in step.get("bands", []):
                    spec *= (10 ** (db * np.exp(-0.5 * (np.log2(hz / centre) / 0.6) ** 2) / 20))[:, None]
                x = np.fft.irfft(spec, len(x), axis=0).astype(np.float32)
        x *= 10 ** (float(t.get("level", 0)) / 20)
        tracks[t["name"]], rows[t["name"]] = x, {"role": role}
    mixed = sum(tracks.values())
    return types.SimpleNamespace(rate=RATE, mix=mixed, tracks=tracks, at=lambda bar: int((bar - 1) * RATE * seconds / 8),
                                 report={"tracks": rows, "master": {"max_limiting_db": 1.0, "true_peak_dbtp": -1.0}})


SCORE = {"style": "club", "sections": [{"name": "drop 1", "kind": "drop", "from": 1, "to": 5},
                                       {"name": "verse 1", "kind": "verse", "from": 5, "to": 9}],
         "tracks": [{"name": "kick"}, {"name": "bass"}, {"name": "bed"}, {"name": "voice", "part": "voice"}],
         "master": {"lufs": -8.5}}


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
    assert got["notes"] and all(n.startswith("round ") for n in got["notes"])
    assert got["score"]["master"]["why"] and score == SCORE, "the score given is left as it was"
    bed = next(t for t in got["score"]["tracks"] if t["name"] == "bed")
    eq = [s for s in bed["strip"] if s.get("why") == engineer.MARK]
    assert eq and any(db < 0 and 1800 <= hz < 5700 for hz, db, _ in eq[0]["bands"])


def test_a_round_that_is_no_better_is_taken_back():
    score, material = copy.deepcopy(SCORE), _material(harsh_db=12.0)
    calls = []

    def deaf(s, m):                       # a renderer on which no move does anything
        calls.append(s)
        return _desk(copy.deepcopy(SCORE), m)

    got = engineer.improve(score, material, render_it=deaf)
    assert got["notes"] == [] and got["score"] == SCORE and len(calls) <= 3


def test_the_master_is_not_asked_louder_when_the_limiter_is_already_at_work():
    quiet = [{"id": "loudness", "off": -2.0, "severity": 2.0}]
    score = {"style": "club", "master": {"lufs": -8.5}}
    assert engineer._master_move(score, quiet, {"master": {"max_limiting_db": 4.6}}) is None
    move = engineer._master_move(score, quiet, {"master": {"max_limiting_db": 1.0}})
    changed = engineer.apply(score, [(move[0], move[1], move[2], move[3])])
    assert changed["master"]["lufs"] > -8.5
    hard = engineer._master_move(score, [{"id": "limiting", "off": 2.0, "severity": 2.0}], {"master": {"max_limiting_db": 7.0}})
    assert engineer.apply(score, [hard])["master"]["lufs"] < -10


@pytest.mark.parametrize("kind", ["eq", "width"])
def test_the_strip_the_engineer_writes_is_one_the_score_takes(kind):
    score = {"style": "club", "tracks": [{"name": "bed", "sound": "pad.warm"}]}
    step = engineer._device(score, "bed", "chords", kind)
    assert step["why"] == engineer.MARK and len(score["tracks"][0]["strip"]) > 1, "the usual chain stays"
    assert engineer._device(score, "bed", "chords", kind) is step, "one device of a kind"
    if kind == "eq":
        engineer._bell(score, "bed", "chords", 2540, -3.0)
        engineer._bell(score, "bed", "chords", 2540, -3.0)
        assert step["bands"] == [[2540, -6.0, 1.0]]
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


def test_a_peaky_mix_gets_its_drum_peaks_clipped():
    score = {"style": "club", "tracks": [{"name": "kick", "sound": "kick.punch"}, {"name": "bed", "sound": "pad.warm"}]}
    got = {"roles": {"kick": "kick", "bed": "chords"}, "peaks": {"kick": -2.0, "bed": -1.0}, "master": {"max_limiting_db": 7.0},
           "passages": []}
    moves = engineer.propose(score, [{"id": "limiting", "where": "the master", "off": 2.0, "severity": 2.0, "value": 7.0}], got)
    assert {m[0] for m in moves} == {"master", "density"}
    changed = engineer.apply(score, moves)
    clip = [d for d in changed["tracks"][0]["strip"] if d.get("why") == engineer.MARK]
    assert clip and clip[0]["kind"] == "clip" and "strip" not in changed["tracks"][1]
    again = [{"id": "limiting", "where": "the master", "off": 1.0, "severity": 1.0, "value": 6.0}]
    deeper = engineer.apply(changed, [m for m in engineer.propose(changed, again, got) if m[0] == "density"])
    assert [d["ceiling_db"] for d in deeper["tracks"][0]["strip"] if d.get("why") == engineer.MARK] == [engineer.CLIP_LAST]
    assert not [m for m in engineer.propose(deeper, again, got) if m[0] == "density"], "no deeper than that"
    assert sc._strip(changed["tracks"][0]) == []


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
