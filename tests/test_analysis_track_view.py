"""track_view: plain questions about a record. Records are built by hand; no audio."""
from __future__ import annotations

import copy
import json

import pytest

from djai.lean.analysis import record, schema, track_view as tv

PERIOD = 0.5                      # 120 BPM
START = 1.0                       # first downbeat


def _grid(bars=16, per_bar=4):
    beats = [round(START + PERIOD * i, 4) for i in range(bars * per_bar)]
    index = list(range(0, len(beats), per_bar))
    return {"mode": "static", "mode_reason": "one tempo fits", "beats_per_bar": per_bar, "beats": beats,
            "downbeats": [beats[i] for i in index], "downbeat_beat_index": index,
            "tempo_map": [{"start_s": START, "end_s": beats[-1], "bpm": 120.0, "start_beat": 0}]}


def _phrase(label, a, b, **extra):
    return {"label": label, "start_bar": a, "end_bar": b, "bars": b - a, "start_s": START + a * 2, "end_s": START + b * 2,
            "label_source": "energy", "score": 0.5, "score_kind": "heuristic", "reason": "test", **extra}


@pytest.fixture
def rec():
    return {
        "schema": schema.SCHEMA_ID, "track_id": "t1", "source": {"duration_s": 34.0},
        "bpm": {"value": 120.0}, "beat_grid": _grid(),
        "key": {"camelot": "8A", "traditional": "A minor", "margin": 0.2, "ambiguous": False, "method": "x",
                "section_keys": [{"start": 9.0, "end": 17.0, "camelot": "9A", "traditional": "E minor",
                                  "margin": 0.1}]},
        "sections": [_phrase("intro", 0, 4), _phrase("verse", 4, 8, fill={"kind": "drum_fill", "bar": 7}),
                     _phrase("chorus", 8, 16)],
        "sections_status": {"status": "ok", "mood": "mid", "flags": []},
        "vocals": {"status": "ok", "reason": "stem", "spans": [{"start_s": 9.5, "end_s": 15.0, "level": "soft"}],
                   "bar_share": [0.0] * 4 + [0.5] * 4 + [1.0] * 8},
        "cues": {"status": "ok", "reason": "grid", "hot": [{"slot": "A", "name": "Start"}], "memory": [],
                 "loops": [{"name": "intro", "bars": 8}, {"name": "tail", "bars": 4}],
                 "mix_in": {"time_s": 1.0, "bar": 0}, "mix_out": None, "fade_in": None, "fade_out": None},
        "autogain": {"status": "ok", "reason": "measured", "integrated_lufs": -10.0, "gain_db": -4.0},
    }


def test_bar_and_time_are_inverse(rec):
    assert tv.bar_count(rec) == 16
    assert tv.time_of(rec, 0) == 1.0 and tv.time_of(rec, 2, 3) == 6.0 and tv.time_of(rec, 2, 2.5) == 5.75
    assert tv.time_of(rec, 16) == 33.0                              # end of the last bar
    assert tv.bar_at(rec, 5.0) == 2 and tv.bar_at(rec, 4.999) == 1
    assert tv.bar_at(rec, 0.5) is None and tv.bar_at(rec, 33.0) is None and tv.bar_at(rec, 32.99) == 15
    assert tv.position(rec, 5.75) == (2, 2.5)
    for bad in ((16, 2.0), (-1, 1.0), (0, 5.0), (0, 0.5)):
        with pytest.raises(ValueError):
            tv.time_of(rec, *bad)


def test_an_irregular_bar_is_followed(rec):
    g = rec["beat_grid"]
    g["downbeat_beat_index"] = [0, 4, 10, 14]                        # bar 1 has six beats
    g["downbeats"] = [g["beats"][i] for i in g["downbeat_beat_index"]]
    assert tv.time_of(rec, 1, 6) == g["beats"][9] and tv.position(rec, g["beats"][9]) == (1, 6.0)
    assert tv.time_of(rec, 2) == g["beats"][10]


def test_phrases_fills_and_mood(rec):
    assert tv.phrase_at(rec, 7)["label"] == "verse" and tv.phrase_at(rec, 8)["label"] == "chorus"
    assert tv.phrase_at(rec, 99) is None
    assert tv.next_phrase(rec, 0)["label"] == "verse" and tv.next_phrase(rec, 0, "chorus")["start_bar"] == 8
    assert tv.next_phrase(rec, 8) is None
    assert tv.mood(rec) == "mid" and tv.fills(rec) == [{"kind": "drum_fill", "bar": 7}]


def test_vocals_key_tempo_cues(rec):
    assert tv.vocals_between(rec, 10.0, 12.0) == [
        {"start_s": 10.0, "end_s": 12.0, "level": "soft", "start_bar": 4, "end_bar": 6}]
    assert tv.vocals_between(rec, 0.0, 9.0) == []
    assert tv.sung_share(rec, 0, 4) == 0.0 and tv.sung_share(rec, 6, 10) == 0.75
    assert tv.key(rec)["camelot"] == "8A" and tv.key(rec, 10.0)["camelot"] == "9A"
    assert tv.tempo(rec, 5.0) == {"bpm": 120.0, "mode": "static", "beats_per_bar": 4, "bpm_at": 120.0}
    assert [c["slot"] for c in tv.cues(rec)] == ["A"] and tv.cues(rec, "memory") == []
    assert [x["name"] for x in tv.loops(rec, 8)] == ["intro"] and len(tv.loops(rec)) == 2
    assert tv.mix_points(rec)["mix_in"]["bar"] == 0 and tv.gain(rec)["gain_db"] == -4.0
    with pytest.raises(ValueError):
        tv.cues(rec, "other")


@pytest.mark.parametrize("block", [None, {"status": "failed", "reason": "broke"},
                                   {"status": "not_run", "reason": "no stem"}])
def test_unknown_is_none_never_empty(rec, block):
    for name in ("beat_grid", "key", "vocals", "cues", "autogain", "bpm"):
        if block is None:
            rec.pop(name)
        else:
            rec[name] = block
    rec["sections_status"] = {"status": "failed", "reason": "broke"}
    assert tv.bar_at(rec, 5.0) is None and tv.time_of(rec, 0) is None and tv.bar_count(rec) is None
    assert tv.tempo(rec) is None and tv.key(rec) is None and tv.phrases(rec) is None and tv.fills(rec) is None
    assert tv.vocals_between(rec, 0, 30) is None and tv.sung_share(rec, 0, 4) is None
    assert tv.cues(rec) is None and tv.loops(rec) is None and tv.mix_points(rec) is None and tv.gain(rec) is None
    assert tv.status(rec, "vocals")["status"] == (block or {}).get("status", "not_run")
    assert tv.summary(rec)["phrases"] is None


def test_the_questions_do_not_change_the_record(rec):
    before = copy.deepcopy(rec)
    tv.summary(rec), tv.phrases(rec)[0].update(label="x"), tv.cues(rec)[0].update(name="x")
    assert rec == before


# ------------------------------------------------------------------ record: statuses, old records, one bad block
def test_every_block_has_a_status_and_a_reason(tmp_path):
    d = tmp_path / "01"
    d.mkdir()
    built = record.assemble(d)
    assert set(built["block_status"]) >= {"bpm", "beat_grid", "key", "waveform", "sections", "vocals", "cues",
                                          "autogain", "genre", "lyrics"}
    assert all(s["reason"] and s["status"] in ("ok", "uncertain", "failed", "not_run")
               for s in built["block_status"].values())
    assert schema.validate(built) == []


@pytest.mark.parametrize("bad", [{"status": "ok", "reason": "x", "gain_db": "loud"},
                                 {"status": "ok", "reason": "x", "integrated_lufs": float("nan"), "gain_db": 0.0,
                                  "method": "m"}])
def test_one_bad_new_block_does_not_lose_the_rest(tmp_path, monkeypatch, bad):
    from djai.lean.analysis import autogain, vocal_activity

    def boom(ctx):
        raise RuntimeError("/private/path")

    monkeypatch.setattr(autogain, "build", lambda ctx: bad)
    monkeypatch.setattr(vocal_activity, "build", boom)
    d = tmp_path / "01"
    d.mkdir()
    built = record.assemble(d)
    assert built["autogain"]["status"] == "failed" and built["vocals"]["status"] == "failed"
    assert "/private" not in json.dumps(built)
    assert built["metadata"] and "vocals_failed" in built["qa"]["flags"]


def test_an_old_record_still_loads_and_answers(tmp_path, rec):
    for name in ("vocals", "cues", "autogain"):
        rec.pop(name)
    path = tmp_path / record.RECORD_NAME
    path.write_text(json.dumps(rec))
    old = record.load(tmp_path)
    assert tv.bar_at(old, 5.0) == 2 and tv.cues(old) is None
    assert old["block_status"]["vocals"]["status"] == "not_run"
    path.write_text(json.dumps({"schema": "analysis_record/2"}))
    with pytest.raises(ValueError):
        record.load(path)


def test_clipped_vocal_spans_carry_the_bars_of_the_clipped_times(rec):
    rec["vocals"]["spans"] = [{"start_s": 0.2, "end_s": 40.0, "level": "normal", "start_bar": 0, "end_bar": 16}]
    part = tv.vocals_between(rec, 5.0, 9.0)[0]
    assert (part["start_bar"], part["end_bar"]) == (2, 4)
    assert tv.vocals_between(rec, 0.2, 0.9)[0]["start_bar"] is None          # pickup: no bar


def test_fills_are_unknown_when_the_waveform_was_missing(rec):
    rec["sections_status"]["flags"] = ["no_energy_features"]
    assert tv.fills(rec) is None


def test_a_loop_with_one_sung_bar_is_not_called_instrumental(rec):
    from types import SimpleNamespace

    from djai.lean.analysis import cues

    share = [0.0] * 16
    share[8] = 1.0
    ctx = SimpleNamespace(caches={}, audio_path=None)
    got = cues.build(ctx, beat_grid=_grid(16), sections=[_phrase("outro", 0, 16)], vocals={"bar_share": share})
    assert got["loops"]
    for loop in got["loops"]:
        sung = loop["start_bar"] <= 8 < loop["start_bar"] + loop["bars"]
        assert ("no vocals" in loop["reason"]) is not sung, loop


def test_a_pickup_or_later_vocal_gets_no_bar_number():
    import numpy as np

    from djai.lean.analysis import vocal_activity as va

    step = va.HOP / va.RATE
    mask = np.zeros(int(30 / step), bool)
    mask[int(1 / step):int(4 / step)] = True
    mask[int(25 / step):int(29 / step)] = True
    block = va._block(mask, np.zeros(len(mask)), np.ones(len(mask)), [10.0, 12.0, 14.0, 16.0], 30.0,
                      source="vocal_stem", status="ok", reason="t")
    assert [(s["start_bar"], s["end_bar"]) for s in block["spans"]] == [(None, None), (None, None)]
