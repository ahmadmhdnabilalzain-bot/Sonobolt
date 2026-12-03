"""Synthetic tests for the analysis waveform block (PR-5): band placement, exact column counts, size cap.
They check signal arithmetic and file size, not how the picture looks to a DJ."""
import json

import jsonschema
import numpy as np
import pytest

from djai.lean import waveform as W
from djai.lean.analysis import schema, waveform_record as WR
from djai.lean.analysis.record import TrackContext

RATE = 22050


def _tone(f, dur, amp=0.5):
    t = np.arange(int(dur * RATE)) / RATE
    return amp * np.sin(2 * np.pi * f * t)


def _bands(rec, level):
    q = W.decode_level(rec, level).astype(float)       # (n, 6)
    return {b: float(np.median(q[:, 2 * i])) for i, b in enumerate(W.BANDS)}


@pytest.mark.parametrize("f,band", [(60, "low"), (800, "mid"), (8000, "high")])
def test_band_energy_in_expected_band(f, band):
    rec = WR.make(_tone(f, 4.0), RATE, high_res=True)
    for level in ("detail", W.HIGH_RES_LEVEL):
        r = _bands(rec, level)
        others = [v for b, v in r.items() if b != band]
        assert r[band] > 5 * max(others) + 5, (f, level, r)


@pytest.mark.parametrize("dur", [3.0, 4.0, 10.0, 12.345])
def test_column_counts_exact(dur):
    x = _tone(200, dur)
    true_dur = len(x) / RATE                            # whole samples: the exact duration the columns span
    rec = WR.make(x, RATE, high_res=True)
    assert rec["levels"]["overview"]["columns"] == 1200
    assert rec["levels"]["detail"]["columns"] == W.column_count(true_dur, 150) == round(true_dur * 150)
    assert rec["levels"][W.HIGH_RES_LEVEL]["columns"] == round(true_dur * 300)
    assert abs(rec["levels"]["detail"]["cols_per_s"] - 150) < 0.2
    assert abs(rec["levels"][W.HIGH_RES_LEVEL]["cols_per_s"] - 300) < 0.2
    # decoded data has exactly that many 6-byte columns
    assert len(W.decode_level(rec, "detail")) == round(true_dur * 150)


def test_standard_has_no_high_res_level():
    rec = WR.make(_tone(200, 3.0), RATE)
    assert set(rec["levels"]) == {"overview", "detail"}
    assert rec["meta"]["high_res"] is False


def test_size_within_cap_and_per_second_cost():
    x = _tone(100, 20.0) + _tone(3000, 20.0, 0.1)
    std, hi = WR.make(x, RATE), WR.make(x, RATE, high_res=True)
    for rec, flag in ((std, False), (hi, True)):
        assert W.payload_bytes(rec) <= W.size_cap_bytes(20.0, flag)
        # base64 JSON is 4/3 of the raw columns plus a small header
        assert len(json.dumps(rec, separators=(",", ":"))) < W.payload_bytes(rec) * 4 / 3 + 1500
    assert W.payload_bytes(hi) - W.payload_bytes(std) == 6 * 300 * 20
    # the spec's figure: a 4 min standard track is about 216 kB raw
    assert 210_000 < W.size_cap_bytes(240.0) < 225_000


def test_high_res_dropped_for_very_long_tracks(monkeypatch):
    monkeypatch.setattr(W, "HIGH_RES_MAX_S", 2.0)
    rec = WR.make(_tone(200, 3.0), RATE, high_res=True)
    assert W.HIGH_RES_LEVEL not in rec["levels"] and rec["meta"]["high_res"] is False


def test_block_validates_and_reports_bytes(tmp_path):
    rec = WR.make(_tone(800, 5.0), RATE, high_res=True)
    block = WR.describe(rec)
    assert block["bytes"] == W.payload_bytes(rec) <= block["size_cap_bytes"]
    assert [l["name"] for l in block["levels"]] == ["overview", "detail", W.HIGH_RES_LEVEL]
    jsonschema.validate({"waveform": block}, {"type": "object", "properties": {
        "waveform": schema.SCHEMA["properties"]["waveform"]}, "$defs": schema.SCHEMA["$defs"]})
    ctx = TrackContext(track_dir=tmp_path, track_id="t", caches={"waveform": rec})
    assert WR.build(ctx) == block and ctx.flags == []


def test_build_missing_and_malformed(tmp_path):
    assert WR.build(TrackContext(track_dir=tmp_path, track_id="t"))["status"] == "not_run"
    bad = TrackContext(track_dir=tmp_path, track_id="t", caches={"waveform": {"format": "x", "levels": {"a": 1}}})
    assert WR.build(bad)["status"] == "failed"
    broken = TrackContext(track_dir=tmp_path, track_id="t",
                          caches={"waveform": {"format": "djai-waveform-3band", "levels": {"a": {}}}})
    assert WR.build(broken)["status"] == "failed"
