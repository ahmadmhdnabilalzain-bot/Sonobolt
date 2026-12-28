"""The close look at a scratch, proved with faults planted one at a time and with clean controls, whose false alarms are
counted. Made-up sounds: nothing here says how a scratch sounds."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean.booth import closelook, score as sc  # noqa: E402
from djai.lean.booth.song import DeckSong  # noqa: E402
from booth_three import three  # noqa: E402

RATE = 44100
BEAT = RATE // 2
BAR = 4 * BEAT
BARS = 16


def _song(no: str, cents: float = 0.0) -> DeckSong:
    """A kick on every beat, a held chord, and one word on beat 1 of every bar (0.6 s of a buzzy tone, then rest)."""
    n = BARS * BAR + RATE
    t = np.arange(n) / RATE
    hit = np.arange(int(0.2 * RATE)) / RATE
    drums = np.zeros(n)
    for k in range(BARS * 4):
        drums[k * BEAT:k * BEAT + len(hit)] += 0.4 * np.sin(2 * np.pi * 55 * hit) * np.exp(-hit / 0.05)
    u = np.arange(int(0.6 * RATE)) / RATE
    word = sum(0.15 / h * np.sin(2 * np.pi * 330 * h * u) for h in (1, 2, 3, 4, 5)) * np.clip(u / 0.003, 0, 1) * np.clip(
        u[::-1] / 0.02, 0, 1)
    voice = np.zeros(n)
    for bar in range(BARS):
        voice[bar * BAR:bar * BAR + len(word)] = word
    parts = {"drums": drums, "bass": np.zeros(n), "vocals": voice,
             "other": 0.03 * sum(np.sin(2 * np.pi * hz * t) for hz in (220.0, 277.2, 329.6))}
    parts = {k: np.repeat(v[:, None], 2, 1).astype(np.float32) for k, v in parts.items()}
    song = DeckSong(no, 120.0, 0, BARS, {**parts, **three(parts), "mix": sum(parts.values())}, fixed_trim=0.0)
    song.__dict__["mode"] = {"kind": "major or minor", "tuning_cents": cents, "stands": 1.0, "notes": [0, 400, 700]}
    return song


SONGS = {"01": _song("01"), "02": _song("02"), "03": _song("03", 35.0)}


def _score(at=5.0, spec=None, cue_bar=3.0, song="02", part="voice", deck=None, more=(), **score):
    spec = spec or {"beats": 2, "pattern": "chirp"}
    play = {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 10, **(deck or {})}
    return {"bars": 12, "tempo": [[1, 120]], "plays": [play, *more],
            "scratches": [{"at": at, "song": song, "part": part, "cue_bar": cue_bar, "spec": spec}], **score}


def _found(score) -> dict:
    refused, _ = sc.check(score, SONGS, RATE)
    assert not refused, refused
    return {c["name"]: c for c in closelook.look(score, SONGS, 0)}


def _failed(score) -> set:
    return {n for n, c in _found(score).items() if c["judged"] and not c["passed"] and not c["advisory"]}


def _moves(end_beat: float) -> dict:
    """Hand-written: one slow push under a fader that opens on beat 1 and shuts on ``end_beat``."""
    return {"beats": 2, "moves": [{"at": 1, "beats": 2, "from_ms": 0, "to_ms": 500, "shape": "motor"}], "fader": [[1, end_beat]]}


# name of the fault, the score with it planted, what must catch it
PLANTED = [
    ("starts 60 ms late", _score(at=5.03), "scratch_start"),
    ("cut off between the lines", _score(spec=_moves(1.8)), "scratch_end"),
    ("cue inside the word", _score(cue_bar=3.1), "scratch_sample"),
    ("cue on silence before the word", _score(cue_bar=2.9), "scratch_sample"),
    ("songs 35 cents apart", _score(deck={"song": "03", "tune_off": "planted"}), "scratch_tune"),
    ("the deck drops 12 dB under it", _score(deck={"moves": {"level": [[5, 0], [5, -12], [5.5, -12], [5.5, 0]]}}), "scratch_level"),
    ("the deck is gone under it", _score(spec={"beats": 4, "pattern": "chirp_out"},
                                          deck={"moves": {"level": [[5.25, 0], [5.25, -60], [6, -60], [6, 0]]}}), "scratch_level"),
    ("the scratch 14 dB up", _score(), "scratch_level"),
    ("the scratch buried 30 dB down", _score(), "scratch_level"),
    ("the new song comes without its drums", _score(deck={"bars": 4.5}, more=[
        {"id": "b", "song": "02", "from": 1, "at": 5.5, "bars": 6, "moves": {"beat": [[5.5, -60]]}}]), "scratch_change"),
]
for planted, db in (("the scratch 14 dB up", 14), ("the scratch buried 30 dB down", -30)):
    next(p for p in PLANTED if p[0] == planted)[1]["scratches"][0]["level"] = db
CLEAN = [_score(), _score(spec={"beats": 4, "pattern": "chirp_out"}), _score(spec={"beats": 2, "pattern": "baby"}, at=5.0),
         _score(spec={"beats": 2, "pattern": "baby"}, at=5.5), _score(spec={"beats": 1, "pattern": "stab"}, at=6.75),
         _score(spec={"beats": 4, "pattern": "transform_out"}, at=7), _score(cue_bar=4.0, at=3),
         _score(deck={"song": "03"}),                                              # 35 cents, retuned by the booth
         _score(deck={"bars": 4.5}, more=[{"id": "b", "song": "02", "from": 1, "at": 5.5, "bars": 6}])]


@pytest.mark.parametrize("name, score, caught", PLANTED, ids=[p[0] for p in PLANTED])
def test_each_planted_fault_is_caught(name, score, caught):
    failed = _failed(score)
    assert caught in failed, (name, _found(score))


def test_a_stroke_left_late_is_flagged_and_the_fix_it_names_works():
    late = _found(_score(spec={"beats": 2, "pattern": "baby", "raw": True}))["scratch_start"]
    assert not late["passed"] and 12 < late["value"] < 22 and 'write "at": 4.99' in late["why"], late
    at = float(late["why"].split('"at": ')[1].rstrip("."))
    assert _found(_score(spec={"beats": 2, "pattern": "baby", "raw": True}, at=at))["scratch_start"]["passed"]
    assert _found(_score(spec={"beats": 2, "pattern": "baby"}))["scratch_start"]["passed"]        # not raw: on the beat


def test_a_spin_back_is_read_from_what_lies_before_its_cue():
    assert _found(_score(spec={"beats": 2, "pattern": "spin_back"}, cue_bar=3.3))["scratch_sample"]["passed"]
    silent = _found(_score(spec={"beats": 2, "pattern": "spin_back"}, cue_bar=3.0))["scratch_sample"]
    assert not silent["passed"] and "before the cue" in silent["why"]


def test_a_hand_written_scratch_of_varied_known_strokes_passes_and_is_told_what_it_is_made_of():
    moves = [{"at": 1, "beats": 0.5, "from_ms": 0, "to_ms": 240, "shape": "hand"},
             {"at": 1.5, "beats": 0.45, "from_ms": 240, "to_ms": 30, "shape": "hand"},
             {"at": 2, "beats": 0.55, "from_ms": 30, "to_ms": 300, "shape": "hand"},
             {"at": 2.6, "beats": 0.4, "from_ms": 300, "to_ms": 330, "shape": "motor"}]                 # no documented stroke
    score = _score(spec={"beats": 2, "moves": moves, "fader": [[1, 3]]})
    found = _found(score)
    said = found["scratch_pattern"]
    assert said["advisory"] and "1 forward like" in said["why"] and "like no documented stroke: 4" in said["why"], said
    assert _failed(score) == set(), found


@pytest.mark.parametrize("name, score, caught", [
    ("hand-written, cut 31 ms after the line", _score(spec=_moves(2 + 0.031 / 0.5)), "scratch_end"),
    ("hand-written, cut 28 ms before it", _score(spec=_moves(2 - 0.028 / 0.5)), "scratch_end"),
    ("hand-written, cue inside the word", _score(spec=_moves(3), cue_bar=3.1), "scratch_sample"),
    ("hand-written, first sound 12 ms late", _score(spec=_moves(3), at=5.006), "scratch_start"),
])
def test_a_hand_written_scratch_still_fails_on_its_real_faults(name, score, caught):
    assert caught in _failed(score) and "scratch_pattern" not in _failed(score), (name, _found(score))


def test_clean_scratches_raise_no_alarm():
    alarms = [(i, n, _found(score)[n]["why"]) for i, score in enumerate(CLEAN) for n in _failed(score)]
    assert alarms == [], f"{len(alarms)} false alarms in {len(CLEAN)} clean scratches: {alarms}"


def test_a_meant_drop_is_named_and_not_a_fault():
    score = _score(deck={"moves": {"level": [[5, 0], [5, -12], [5.5, -12], [5.5, 0]]}},
                   meant=[{"what": "beat_away", "from": 5, "to": 6, "why": "planned"}])
    found = _found(score)["scratch_level"]
    assert found["advisory"] and not found["passed"]


def test_the_rehearsal_and_the_run_carry_the_close_look(tmp_path, monkeypatch):
    import json

    from djai.lean.booth import rehearse, run

    for no, song in SONGS.items():
        folder = tmp_path / no
        folder.mkdir()
        for name, x in song.audio.items():
            np.save(folder / f"{name}.npy", x)
        (folder / "song.json").write_text(json.dumps({"no": no, "bpm": 120.0, "beat0": 0, "bars": BARS, "trim_db": 0.0,
                                                      "key": {"camelot": "8B"}}))
    r = rehearse.rehearse(_score(cue_bar=3.1), tmp_path, 4, 8)
    assert "cue is inside a sound" in r["text"] and "scratch 1" in r["text"].splitlines()[-1], r["text"]
    assert run.run(_score(cue_bar=3.1), tmp_path, tmp_path / "out") == run.NEEDS_ATTENTION
    seen = json.loads((tmp_path / "out" / "receipt.json").read_text())["scratches"][0]["measured"]
    assert any(c["name"] == "scratch_sample" and not c["passed"] for c in seen)
