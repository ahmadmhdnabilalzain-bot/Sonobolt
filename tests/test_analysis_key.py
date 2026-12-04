"""analysis/key.py: Camelot <-> traditional round trip, spelling rule, ambiguity, synthetic tonal signals.
Audio is synthetic and made here, never committed."""
from __future__ import annotations

import json

import numpy as np
import pytest

from djai.lean import setplan
from djai.lean.analysis import key, record, schema

RATE = 22050


def _all_keys():
    return [(pc, mode) for mode in ("major", "minor") for pc in range(12)]


def test_camelot_round_trip_all_24_keys():
    seen = set()
    for pc, mode in _all_keys():
        code = key.camelot_from_key(pc, mode)
        assert code == setplan.camelot_code(pc, mode)       # agrees with the planner's own table
        assert key.key_from_camelot(code) == (pc, mode)
        d = key.describe(code)
        assert d["camelot"] == code and d["mode"] == mode and d["traditional"] == f"{d['tonic']} {mode}"
        seen.add(code)
    assert len(seen) == 24


def test_known_pairs_and_spelling_rule():
    assert key.describe("8A")["traditional"] == "A minor"
    assert key.describe("8B")["traditional"] == "C major"
    assert key.describe("9B")["traditional"] == "G major"
    assert key.describe("6A")["traditional"] == "G minor"
    assert key.describe("3B")["traditional"] == "Db major"      # 5 flats beat C# major (7 sharps)
    assert key.describe("1A")["traditional"] == "G# minor"      # 5 sharps beat Ab minor (7 flats)
    assert key.describe("3A")["traditional"] == "Bb minor"      # 5 flats beat A# minor (7 sharps)
    assert key.describe("2B")["traditional"] == "F# major"      # six each: sharps win
    assert key.describe("2A")["traditional"] == "D# minor"
    with pytest.raises(ValueError):
        key.key_from_camelot("13A")
    with pytest.raises(ValueError):
        key.key_from_camelot("8C")


def _est(camelot, runner, conf):
    return {"camelot": camelot, "confidence": conf, "runner_up": {"camelot": runner}}


def test_ambiguity_relative_and_fifth_within_margin():
    rel = key.from_estimate(_est("8A", "8B", 0.07))
    assert rel["ambiguous"] is True and rel["runner_up"]["relation"] == "relative"
    assert rel["runner_up"]["traditional"] == "C major" and rel["margin"] == 0.07
    fifth = key.from_estimate(_est("8A", "9A", 0.03))
    assert fifth["ambiguous"] is True and fifth["runner_up"]["relation"] == "fifth"
    assert key.from_estimate(_est("8A", "8B", 0.25))["ambiguous"] is False          # clear margin
    assert key.from_estimate(_est("8A", "3B", 0.01))["ambiguous"] is False          # distant runner-up


def test_block_passes_schema_and_is_not_a_probability(tmp_path):
    prof = {"camelot": "8A", "key": "A minor", "key_conf": 0.07, "key_detail": {"runner_up": {"camelot": "8B"}}}
    d = tmp_path / "01"
    d.mkdir()
    (d / "profile.json").write_text(json.dumps(prof), encoding="utf-8")
    rec = record.assemble(d, check=False)
    assert rec["key"]["camelot"] == "8A"
    assert not [e for e in schema.validate(rec) if "key" in e], schema.validate(rec)
    assert "heuristic" in rec["key"]["method"] and "not a probability" in rec["key"]["method"]


def test_missing_profile_and_silence_are_not_run():
    assert key.build(record.TrackContext(track_dir=None, track_id="x", caches={"profile": None}))["status"] == "not_run"
    silent = key.estimate(np.zeros(RATE * 2, np.float32), RATE)
    assert silent["status"] == "not_run"


def test_build_reads_profile_json():
    prof = {"camelot": "8A", "key_conf": 0.2, "key_detail": {"runner_up": {"camelot": "8B"}}}
    block = key.build(record.TrackContext(track_dir=None, track_id="x", caches={"profile": prof}))
    assert block["traditional"] == "A minor" and block["ambiguous"] is False


# ---------------------------------------------------------------- synthetic tonal signals
def _tone(midi, dur):
    t = np.arange(int(RATE * dur)) / RATE
    f = 440.0 * 2 ** ((midi - 69) / 12)
    return sum(np.sin(2 * np.pi * f * h * t) / h for h in (1, 2, 3, 4)).astype(np.float32)


def _song(tonic_pc, mode):
    """Scale-weighted melody + I-IV-V-I chords in the key (tonic held longest)."""
    scale = (0, 2, 4, 5, 7, 9, 11) if mode == "major" else (0, 2, 3, 5, 7, 8, 10)
    base = 48 + tonic_pc
    parts = []
    for deg in (0, 3, 4, 0):                      # I IV V I
        root = base + scale[deg]
        third = base + scale[(deg + 2) % 7] + (12 if deg + 2 >= 7 else 0)
        fifth = base + scale[(deg + 4) % 7] + (12 if deg + 4 >= 7 else 0)
        dur = 4.0 if deg == 0 else 2.0
        parts.append(sum(_tone(m, dur) for m in (root, third, fifth)))
    y = np.concatenate(parts * 2)
    return (y / np.abs(y).max()).astype(np.float32)


@pytest.fixture(scope="module")
def librosa_ok():
    pytest.importorskip("librosa")


@pytest.mark.parametrize("pc,mode", _all_keys())
def test_synthetic_signal_in_known_key(librosa_ok, pc, mode):
    block = key.estimate(_song(pc, mode), RATE)
    assert block["camelot"] == key.camelot_from_key(pc, mode), block
    assert block["traditional"] == key.traditional_name(pc, mode)
    assert isinstance(block["margin"], float) and block["margin"] > 0


# ---------------------------------------------------------------- section_keys
def _two_key_audio():
    c, g = (np.tile(_song(pc, "major"), 3)[:60 * RATE] for pc in (0, 7))                  # each song is 24 s
    return np.concatenate([c, g])                                                          # 120 s: C then G


def _loader(y):
    return lambda a, b: (y[int(a * RATE):int(b * RATE)], RATE)


def test_spans_fixed_windows_and_sections():
    basis, spans = key.spans_for(None, 100.0)
    assert basis == "fixed_30s" and spans == [(0.0, 30.0), (30.0, 60.0), (60.0, 90.0), (90.0, 100.0)]
    assert key.spans_for(None, 65.0)[1] == [(0.0, 30.0), (30.0, 60.0)]          # a 5 s tail is dropped
    st = {"sections": [{"start_s": 0, "end_s": 20.0}, {"start_s": 20.0, "end_s": 25.0}, {"label": "x"}]}
    assert key.spans_for(st, 100.0) == ("sections", [(0.0, 20.0)])              # short/incomplete ones ignored
    assert key.spans_for({}, None) == ("fixed_30s", [])


def test_section_keys_follow_a_key_change(librosa_ok):
    y = _two_key_audio()
    out = key.section_keys(_loader(y), key.spans_for(None, 120.0)[1], "fixed_30s")
    assert [r["camelot"] for r in out["section_keys"]] == ["8B", "8B", "9B", "9B"]
    assert out["section_keys_basis"] == "fixed_30s" and "thin" in out["section_keys_note"]


def test_build_adds_section_keys_only_with_a_loader_and_passes_schema(librosa_ok, tmp_path):
    d = tmp_path / "01"
    d.mkdir()
    (d / "profile.json").write_text(json.dumps({"camelot": "8B", "key_conf": 0.2,
                                                "key_detail": {"runner_up": {"camelot": "8A"}}}))
    (d / "analysis.json").write_text(json.dumps({"source": {"duration_s": 120.0}}))
    assert "section_keys" not in record.assemble(d, check=False)["key"]            # no loader: left out
    ctx = record.load_context(d)
    ctx.audio_loader = _loader(_two_key_audio())
    block = key.build(ctx)
    assert block["camelot"] == "8B" and len(block["section_keys"]) == 4
    rec = record.assemble(d, check=False)
    rec["key"] = block
    assert not [e for e in schema.validate(rec) if "key" in e], schema.validate(rec)
    bad = {**rec, "key": {**block, "section_keys": [{"start": 0.0}]}}
    assert any("section_keys" in e for e in schema.validate(bad))
