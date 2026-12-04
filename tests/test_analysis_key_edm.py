"""analysis/key.py second method (estimate_edm): synthetic chord progressions in known keys, detuned by +-30 cents,
stems vs a drum-laden mix, bass weight 0, agreement flag, record integration. Audio is synthetic and made here."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.analysis import key, record, schema

RATE = 22050
MAJOR_SCALE = (0, 2, 4, 5, 7, 9, 11)
MINOR_SCALE = (0, 2, 3, 5, 7, 8, 10)
ALL = [(pc, mode) for mode in ("major", "minor") for pc in range(12)]


def _tone(midi, dur, cents=0.0, harmonics=(1, 2, 3, 4)):
    t = np.arange(int(RATE * dur)) / RATE
    f = 440.0 * 2 ** ((midi - 69 + cents / 100.0) / 12)
    return sum(np.sin(2 * np.pi * f * h * t) / h for h in harmonics)


def _chords(pc, mode, cents=0.0, progression=None, repeats=3, bass=True):
    """Triads on a progression (I IV V I / i VI VII i by default); tonic chord held twice as long."""
    scale = MAJOR_SCALE if mode == "major" else MINOR_SCALE
    progression = progression or ((0, 3, 4, 0) if mode == "major" else (0, 5, 6, 0))
    base, parts = 48 + pc, []
    for deg in progression:
        dur = 4.0 if deg == 0 else 2.0
        notes = [base + scale[(deg + s) % 7] + (12 if deg + s >= 7 else 0) for s in (0, 2, 4)]
        y = sum(_tone(m, dur, cents) for m in notes)
        if bass:
            y = y + _tone(base + scale[deg] - 12, dur, cents)
        parts.append(y)
    y = np.concatenate(parts * repeats)
    return (y / np.abs(y).max()).astype(np.float32)


def _drums(n, bpm=126.0, seed=0):
    rng = np.random.default_rng(seed)
    y = np.zeros(n, np.float32)
    step = int(RATE * 60.0 / bpm)
    t = np.arange(int(0.12 * RATE)) / RATE
    kick = (np.sin(2 * np.pi * (50 + 110 * np.exp(-t * 40)) * t) * np.exp(-t * 18)).astype(np.float32)
    hat = (rng.standard_normal(int(0.03 * RATE)) * np.exp(-np.arange(int(0.03 * RATE)) / (0.006 * RATE))).astype(np.float32)
    for i, s in enumerate(range(0, n - len(kick), step)):
        y[s:s + len(kick)] += kick
        h = s + step // 2
        if h + len(hat) < n:
            y[h:h + len(hat)] += 0.5 * hat
    return y


def _camelot(pc, mode):
    return key.camelot_from_key(pc, mode)


# ------------------------------------------------------------------ accuracy on known keys
@pytest.mark.parametrize("cents", [0.0, 30.0, -30.0])
def test_all_24_keys_clean_and_detuned_stems(cents):
    wrong = []
    for pc, mode in ALL:
        y = _chords(pc, mode, cents, bass=False)
        blk = key.estimate_edm({"other": y, "bass": np.zeros_like(y)}, RATE)
        if blk.get("camelot") != _camelot(pc, mode):
            wrong.append((pc, mode, blk.get("traditional")))
    assert not wrong, wrong                    # stated floor: all 24 keys exact on clean synthetic chords


@pytest.mark.parametrize("cents", [30.0, -30.0])
def test_tuning_offset_is_estimated_and_removed(cents):
    blk = key.estimate_edm(_chords(2, "minor", cents), RATE)
    assert abs(blk["tuning_cents"] - cents) < 10, blk["tuning_cents"]
    assert blk["tuning_strength"] > key.EDM_MIN_TUNING_STRENGTH
    assert blk["camelot"] == _camelot(2, "minor")
    assert abs(key.estimate_edm(_chords(2, "minor", 0.0), RATE)["tuning_cents"]) < 8


@pytest.mark.slow
def test_relative_pairs_with_the_same_notes_are_told_apart():
    """Minor-key and major-key songs that share a scale (A minor / C major) over a vi-IV-I-V style loop."""
    hits = 0
    for pc in range(12):
        major = key.estimate_edm(_chords(pc, "major", progression=(0, 4, 5, 3, 0)), RATE)
        minor = key.estimate_edm(_chords((pc + 9) % 12, "minor", progression=(0, 5, 2, 6, 0)), RATE)
        hits += major["camelot"] == _camelot(pc, "major")
        hits += minor["camelot"] == _camelot((pc + 9) % 12, "minor")
    # rate reported, not hidden: relative-key confusion is this method's known weak spot (hand-built profiles)
    assert hits >= 20, f"{hits}/24"


def test_mix_with_drums_uses_the_harmonic_mask():
    ok = 0
    for pc, mode in [(0, "major"), (9, "minor"), (6, "major"), (3, "minor"), (10, "major"), (1, "minor")]:
        y = _chords(pc, mode)
        mix = (0.6 * y + 0.5 * _drums(len(y))).astype(np.float32)
        ok += key.estimate_edm(mix, RATE)["camelot"] == _camelot(pc, mode)
    assert ok >= 5, f"{ok}/6"


# ------------------------------------------------------------------ bass weight 0 and the block
def test_bass_chroma_has_weight_zero_by_default():
    assert key.EDM_BASS_WEIGHT == 0.0
    y = _chords(0, "major", bass=False)
    sub = _tone(42, len(y) / RATE, harmonics=(1,))[:len(y)].astype(np.float32)        # F#2 sub drone, out of key
    stems = {"other": y, "bass": 2.0 * sub}
    blk = key.estimate_edm(stems, RATE)
    assert blk["bass_weight"] == 0.0 and blk["camelot"] == _camelot(0, "major")
    mag = key._stft_mag(y + 2.0 * sub)
    c0, _, _ = key.edm_chroma(mag)
    c1, _, _ = key.edm_chroma(mag, bass_weight=1.0)
    assert not np.allclose(c0, c1)                       # the bass chroma exists and changes things when switched on
    assert c0[6] / c0.max() < c1[6] / c1.max()           # ... by lifting the sub's pitch class (F#)


def test_block_fields_and_limits_are_stated():
    blk = key.estimate_edm(_chords(7, "major"), RATE)
    assert blk["camelot"] == "9B" and blk["traditional"] == "G major" and blk["mode"] == "major"
    assert isinstance(blk["margin"], float) and blk["margin"] > 0 and "runner_up" in blk
    assert "not a probability" in blk["method"] and "not voted" in blk["note"]


def test_silence_is_not_run():
    assert key.estimate_edm(np.zeros(RATE * 3, np.float32), RATE)["status"] == "not_run"
    assert key.estimate_edm(np.zeros(0, np.float32), RATE)["status"] == "not_run"


def test_profiles_are_normalised_shapes():
    assert key.EDM_MAJOR.shape == key.EDM_MINOR.shape == (12,)
    assert key.EDM_MAJOR.argmax() == 0 and key.EDM_MINOR.argmax() == 0


# ------------------------------------------------------------------ agreement
def test_method_agreement_flag():
    assert key.method_agreement("8A", "8A") == {"agrees": True, "relation": "same", "voted": False}
    assert key.method_agreement("8A", "8B")["relation"] == "relative" and not key.method_agreement("8A", "8B")["agrees"]
    assert key.method_agreement("8A", "9A")["relation"] == "fifth"
    assert key.method_agreement("8A", "3B")["relation"] == "other"


def _ctx(y, camelot="8A", **extra):
    prof = {"camelot": camelot, "key_conf": 0.2, "key_detail": {"runner_up": {"camelot": "8B"}}}
    caches = {"profile": prof, "analysis": {"source": {"duration_s": len(y) / RATE}}}
    loader = lambda a, b: (y[int(a * RATE):int(b * RATE)], RATE)       # noqa: E731
    return record.TrackContext(track_dir=None, track_id="x", caches=caches, audio_loader=loader, **extra)


def test_build_reports_second_method_and_does_not_vote():
    y = _chords(9, "minor")
    block = key.build(_ctx(y, "8A"))
    assert block["camelot"] == "8A" and block["margin"] == 0.2          # primary untouched
    assert block["second_method"]["camelot"] == "8A"
    assert block["method_agreement"] == {"agrees": True, "relation": "same", "voted": False}
    # a primary that disagrees stays as it is; only the flag says so
    other = key.build(_ctx(y, "9A"))
    assert other["camelot"] == "9A" and other["method_agreement"]["agrees"] is False
    assert other["method_agreement"]["relation"] == "fifth" and other["second_method"]["camelot"] == "8A"


def test_build_without_audio_loader_omits_second_method():
    prof = {"camelot": "8A", "key_conf": 0.2}
    block = key.build(record.TrackContext(track_dir=None, track_id="x", caches={"profile": prof}))
    assert "second_method" not in block and "method_agreement" not in block


def test_failing_loader_does_not_break_the_primary_key():
    def boom(a, b):
        raise RuntimeError("decode failed")
    fields = key.second_opinion(boom, 30.0, "8A")
    assert fields["second_method"]["status"] == "failed" and "method_agreement" not in fields


def test_block_with_second_method_passes_schema(tmp_path):
    import json
    y = _chords(9, "minor")
    d = tmp_path / "01"
    d.mkdir()
    (d / "profile.json").write_text(json.dumps({"camelot": "8A", "key_conf": 0.2}), encoding="utf-8")
    rec = record.assemble(d, check=False)
    rec["key"] = key.build(_ctx(y))
    assert "second_method" in rec["key"] and "method_agreement" in rec["key"]
    errs = [e for e in schema.validate(rec) if ".key" in e]
    assert not errs, errs
    bad = {**rec["key"]["second_method"], "camelot": "13A"}
    rec["key"]["second_method"] = bad
    assert [e for e in schema.validate(rec) if ".key" in e]            # the new fields are really checked


@pytest.mark.parametrize("a4,expected", [(430.0, -39.9), (440.0, 0.0), (450.0, 38.9)])
def test_tuning_recovered_for_a430_a440_a450(a4, expected):
    cents = 1200 * np.log2(a4 / 440.0)
    assert abs(cents - expected) < 0.1
    blk = key.estimate_edm(_chords(9, "minor", cents), RATE)
    assert abs(blk["tuning_cents"] - cents) <= 8, (a4, blk["tuning_cents"])
    assert blk["camelot"] == "8A"


def test_tuning_cents_is_a_top_level_key_field():
    block = key.build(_ctx(_chords(9, "minor", 20.0)))
    assert abs(block["tuning_cents"] - 20.0) <= 8 and block["tuning_cents"] == block["second_method"]["tuning_cents"]


def test_key_segments_pass_through_with_camelot_labels():
    music_key = {"segments": [{"start_bar": 0, "end_bar": 32, "key": "A minor", "camelot": "8A"},
                              {"start_bar": 32, "end_bar": 48, "key": "C major", "camelot": "8B"},
                              {"start_bar": 48, "end_bar": 50, "camelot": "99Z"}, {"bad": 1}]}
    assert key.key_segments(music_key) == [
        {"start_bar": 0, "end_bar": 32, "camelot": "8A", "traditional": "A minor"},
        {"start_bar": 32, "end_bar": 48, "camelot": "8B", "traditional": "C major"}]
    assert key.key_segments(None) == [] and key.key_segments({}) == []
    prof = {"camelot": "8A", "key_conf": 0.2}
    block = key.build(record.TrackContext(track_dir=None, track_id="x", caches={"profile": prof, "music": {"key": music_key}}))
    assert block["camelot"] == "8A" and len(block["key_segments"]) == 2 and "key_segments_note" in block
    rec = {"key": block}
    assert not [e for e in schema.validate(rec) if "key_segments" in e or "tuning" in e]


def test_record_assemble_fills_key_segments_from_music_json(tmp_path):
    import json
    d = tmp_path / "01"
    d.mkdir()
    (d / "profile.json").write_text(json.dumps({"camelot": "8A", "key_conf": 0.2}), encoding="utf-8")
    (d / "music.json").write_text(json.dumps({"key": {"segments": [
        {"start_bar": 0, "end_bar": 16, "camelot": "8A"}, {"start_bar": 16, "end_bar": 24, "camelot": "9A"}]}}),
        encoding="utf-8")
    rec = record.assemble(d, check=False)
    assert [s["camelot"] for s in rec["key"]["key_segments"]] == ["8A", "9A"]
    assert not [e for e in schema.validate(rec) if "key_segments" in e]
    (d / "music.json").unlink()
    assert "key_segments" not in record.assemble(d, check=False)["key"]
