"""The booth's turntable: written record moves and fader openings become audio, and the receipt says what really happened.

A synthetic noise "word": these show the hands do what was written, nothing about how a scratch sounds.
"""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean import scratch as S  # noqa: E402
from djai.lean.booth import turntable as T  # noqa: E402

RATE, BPM = 44100, 96
BEAT = 60 / BPM


def _word(seed=1):
    rng = np.random.default_rng(seed)
    x = np.zeros((int(2.5 * RATE), 2))
    x[int(0.5 * RATE):] = rng.standard_normal((len(x) - int(0.5 * RATE), 2)) * 0.2
    return x


def _move(at, beats, a, b, shape="hand"):
    return {"at": at, "beats": beats, "from_ms": a, "to_ms": b, "shape": shape}


CHIRPS = {"beats": 4, "cue_s": 0.5,
          "moves": [_move(1.0, .25, 0, 100), _move(1.25, .25, 100, 0), _move(1.5, .25, 0, 100), _move(1.75, .25, 100, 0),
                    _move(3.0, .5, 0, 250), _move(3.5, .15, 250, 170), _move(3.65, .05, 170, 170, "stop"),
                    _move(3.7, .22, 170, -24.5), _move(3.92, 1.08, -24.5, 600, "motor")],
          "fader": [[1.0, 1.125], [1.27, 1.5], [1.5, 1.625], [3.0, 3.9], [4.0, 5.0]]}


def _do(spec, **kw):
    return T.perform({**spec, **kw}, _word(), RATE, BPM)


def _checks(receipt):
    return {c["name"]: c for c in receipt["measured"]}


def test_a_written_bar_is_exactly_one_bar_and_every_note_and_fader_is_on_time():
    out, r = _do(CHIRPS)
    assert r["refused"] is None and out.shape == (int(round(4 * BEAT * RATE)), 2) and out.dtype == np.float32
    checks = _checks(r)
    starts = [c for n, c in checks.items() if n.startswith("note_start") and c["judged"]]
    assert len(starts) >= 3 and all(c["passed"] for c in starts), starts
    assert all(c["passed"] for n, c in checks.items() if n.startswith("fader") and c["judged"])
    assert checks["record_position"]["passed"] and checks["peak_speed"]["passed"]
    assert r["version"] and r["did"]["moves"]


def test_the_record_lead_is_added_said_and_is_what_keeps_the_attack_on_the_beat():
    _, led = _do(CHIRPS)
    _, bare = _do(CHIRPS, lead_ms=0)
    assert any(d.startswith("record lead") for d in led["differs"]) and not any("lead" in d for d in bare["differs"])
    late = _checks(bare)["note_start_1"]
    assert _checks(led)["note_start_1"]["value"] < 3 and (not late["judged"] or late["value"] > 5)


def test_a_record_that_has_to_get_back_is_re_cued_silently_and_said():
    spec = {"beats": 2, "cue_s": 0.5, "moves": [_move(1.0, .5, 0, 200), _move(2.0, .5, -20, 100)], "fader": [[1.0, 1.5], [2.0, 2.5]]}
    _, r = _do(spec, lead_ms=0)
    assert any(d.startswith("silent re-cue before move 2") for d in r["differs"])
    assert [m["added"] for m in r["did"]["moves"]] == [False, True, False]


@pytest.mark.parametrize("spec, rule", [
    ({"beats": 2, "cue_s": .5, "moves": [_move(1, .5, 0, 200), _move(2, .5, -20, 100)], "fader": [[1.0, 2.5]]}, "no_unwritten_sound"),
    ({"beats": 2, "cue_s": .5, "moves": [_move(1, .5, 0, 200), _move(1.5, .5, 0, 100)], "fader": [[1.0, 2.0]]}, "no_jump"),
    ({"beats": 2, "cue_s": .5, "moves": [_move(1, 1, 0, 200), _move(1.5, .5, 200, 0)], "fader": [[1.0, 2.0]]}, "one_hand"),
    ({"beats": 2, "cue_s": .5, "moves": [_move(2.5, 1, 0, 200)], "fader": [[1.0, 2.0]]}, "ends_on_the_one"),
    ({"beats": 2, "cue_s": .5, "moves": [_move(1, .5, 0, 200)], "fader": []}, "format"),
    ({"beats": 2, "cue_s": 9.0, "moves": [_move(1, .5, 0, 200)], "fader": [[1, 2]]}, "format"),
    ({"beats": 2, "cue_s": .5, "moves": [_move(1, .5, 0, "x")], "fader": [[1, 2]]}, "format"),
    ({"beats": 4, "cue_s": .5, "pattern": "nothing"}, "format")])
def test_what_cannot_be_played_is_refused_with_its_reason_and_gives_silence(spec, rule):
    out, r = T.perform(spec, _word(), RATE, BPM)
    assert r["refused"]["rule"] == rule and r["refused"]["reason"] and r["did"] is None and not out.any()


def test_a_move_too_fast_for_the_needle_is_clipped_and_said():
    spec = {"beats": 1, "cue_s": .5, "moves": [_move(1, .25, 0, 900)], "fader": [[1.0, 1.5]]}
    _, r = _do(spec, lead_ms=0)
    assert any(d.startswith("clipped speed") for d in r["differs"])
    assert _checks(r)["peak_speed"]["value"] <= S.MAX_SPEED and r["did"]["moves"][0]["to_ms"] < 900


def test_variation_is_seeded_keeps_the_accents_and_is_off_at_zero():
    plain, _ = _do(CHIRPS)
    again, _ = _do(CHIRPS, human=0.0, seed=7)
    a, ra = _do(CHIRPS, human=1.0, seed=3)
    b, _ = _do(CHIRPS, human=1.0, seed=3)
    c, rc = _do(CHIRPS, human=1.0, seed=4)
    assert np.array_equal(plain, again) and np.array_equal(a, b) and not np.array_equal(a, c) and not np.array_equal(a, plain)
    assert any(d.startswith("variation (seed 3)") for d in ra["differs"])
    assert [f[0] for f in rc["did"]["fader"]] == [f[0] for f in CHIRPS["fader"]]
    assert all(x["passed"] for n, x in _checks(ra).items() if n.startswith("note_start") and x["judged"])


@pytest.mark.parametrize("name", ["chirp", "baby", "transformer", "combo"])
def test_the_existing_patterns_play_through_the_same_door(name):
    beats = 4
    out, r = T.perform({"pattern": name, "beats": beats, "cue_s": 0.5}, _word(), RATE, BPM)
    assert r["refused"] is None and len(out) == int(round(beats * BEAT * RATE)) and np.abs(out).max() > 0.01
    assert r["did"]["pattern"] == name and _checks(r)["peak_speed"]["passed"]


def test_a_note_he_wrote_late_is_reported_late_not_repaired():
    spec = {"beats": 2, "cue_s": 0.5, "moves": [_move(1.0, .5, -40, 200, "motor")], "fader": [[1.0, 2.0]]}
    _, r = _do(spec)
    start = _checks(r)["note_start_1"]
    assert start["judged"] and not start["passed"] and start["value"] > T.START_LIMIT_MS


@pytest.mark.parametrize("change", [{"beats": 1e9}, {"beats": -1}, {"moves": 5}, {"moves": [1]}, {"fader": "a"}, {"seed": -1},
                                    {"pattern": {}}, {"cue_s": None}])
def test_a_malformed_request_is_refused_never_a_crash_or_a_hang(change):
    out, r = T.perform({**CHIRPS, **change}, _word(), RATE, BPM)
    assert r["refused"]["rule"] == "format" and r["refused"]["reason"] and not out.any()


# ---------------------------------------------------------------- the hand that varies (wish list 6)

def _written(name, clean):
    """A technique or phrase written out as a DJ writes it: a move for each stroke that is heard, over a bar (a phrase as
    long as it is), the way back over an unheard stroke left to the turntable. ``clean``: forward strokes only, the fader
    open over exactly each."""
    parts = S.PHRASES.get(name) or (S.Part(name, max(1, int(16 // S.TECHNIQUES[name].steps))),)
    step = BEAT / 4
    moves, fader, at, here = [], [], 0.0, 0.0
    for p in parts:
        t = S.TECHNIQUES[p.technique]
        for r in range(p.repeats):
            start = at + r * t.steps * p.scale
            moved, home = start, here
            opened = [(start + a * p.scale, start + b * p.scale) for a, b in t.open]
            for s in t.strokes:
                length = s.steps * p.scale
                to = home if s.speed is None else here + S._travel(S.Stroke(s.steps, s.speed, s.shape), length * step)
                if any(a < moved + length - 1e-9 and b > moved + 1e-9 for a, b in opened):
                    shape = "stop" if s.speed == 0 else "hand" if s.shape == "fall" else s.shape
                    moves.append(_move(moved / 4 + 1, length / 4, round(here * 1000, 3), round(to * 1000, 3), shape))
                here, moved = to, moved + length
            fader += [[a / 4 + 1, b / 4 + 1] for a, b in opened]
        at += t.steps * p.scale * p.repeats
    if clean:
        moves = [m for m in moves if m["to_ms"] > m["from_ms"]]
        fader = [[m["at"], m["at"] + m["beats"]] for m in moves]
    return {"beats": at / 4, "cue_s": 0.5, "moves": moves, "fader": fader}


EVERY = [(n, clean) for n in (*S.TECHNIQUES, *S.PHRASES) for clean in (False, True) if _written(n, clean)["moves"]]


@pytest.mark.parametrize("name, clean", EVERY)
def test_no_technique_or_phrase_is_refused_because_the_hand_varies(name, clean):
    spec, audio = _written(name, clean), _word()
    for human, seed in ((0.0, 0), (0.2, 1), (0.4, 2), (1.0, 3)):
        _, r = T.perform({**spec, "human": human, "seed": seed}, audio, RATE, BPM)
        assert r["refused"] is None, (human, r["refused"]["reason"])


def test_the_variation_is_in_the_record_and_the_fader_follows_it():
    spec = _written("chirp", True)
    plain, r0 = _do(spec)
    varied, r1 = _do(spec, human=0.4, seed=5)
    moved = [abs(a["beats"] - b["beats"]) * BEAT * 1000 for a, b in zip(r0["did"]["moves"], r1["did"]["moves"])
             if not b["added"]]
    assert max(moved) > 3 and not np.array_equal(plain, varied)                  # ms the record really differs by
    early = [(w[1] - p[1]) * BEAT * 1000 for w, p in zip(spec["fader"], r1["did"]["fader"])]
    assert max(early) > 3 and all(x > -0.01 for x in early)
    assert all(c["passed"] for n, c in _checks(r1).items() if n.startswith("fader") and c["judged"])


# ---------------------------------------------------------------- the fader part open (wish list 18)

def test_an_opening_with_a_level_is_that_much_quieter_and_still_checked():
    move = [_move(1.0, 1, 0, 600, "motor")]
    full, _ = _do({"beats": 2, "cue_s": .5, "moves": move, "fader": [[1.0, 2.0]]})
    half, r = _do({"beats": 2, "cue_s": .5, "moves": move, "fader": [[1.0, 2.0, 0.5]]})
    assert np.allclose(half, 0.5 * full, atol=1e-4) and r["did"]["fader"] == [[1.0, 2.0, 0.5]]
    assert all(c["passed"] for n, c in _checks(r).items() if n.startswith("fader") and c["judged"])
    stepped, r = _do({"beats": 2, "cue_s": .5, "moves": move, "fader": [[1.0, 1.5], [1.5, 2.0, 0.25]]})
    at = int(1.75 * BEAT * RATE) - int(BEAT * RATE)
    assert r["refused"] is None and np.abs(stepped[at:at + 200]).max() < 0.3 * np.abs(full[at:at + 200]).max()


@pytest.mark.parametrize("level", [0, -0.5, 1.5, "half", True])
def test_a_level_outside_nought_to_one_is_refused(level):
    _, r = _do({"beats": 2, "cue_s": .5, "moves": [_move(1, 1, 0, 300)], "fader": [[1.0, 2.0, level]]})
    assert r["refused"]["rule"] == "format"
