"""Synthetic tests for the analysis waveform block (PR-5): band placement, exact column counts, size cap.
They check signal arithmetic and file size, not how the picture looks to a DJ."""
import json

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
    errors: list[str] = []
    schema._check(block, schema.SCHEMA["properties"]["waveform"], schema.SCHEMA, "waveform", errors)
    assert errors == []
    ctx = TrackContext(track_dir=tmp_path, track_id="t", caches={"waveform": rec})
    assert WR.build(ctx) == block and ctx.flags == []


def test_build_missing_and_malformed(tmp_path):
    assert WR.build(TrackContext(track_dir=tmp_path, track_id="t"))["status"] == "not_run"
    bad = TrackContext(track_dir=tmp_path, track_id="t", caches={"waveform": {"format": "x", "levels": {"a": 1}}})
    assert WR.build(bad)["status"] == "failed"
    broken = TrackContext(track_dir=tmp_path, track_id="t",
                          caches={"waveform": {"format": "djai-waveform-3band", "levels": {"a": {}}}})
    assert WR.build(broken)["status"] == "failed"


# ------------------------------------------------------------------ peak pyramid
def _stereo(dur=6.0):
    t = np.arange(int(dur * RATE)) / RATE
    rng = np.random.default_rng(3)
    left = 0.6 * np.sin(2 * np.pi * 220 * t) + 0.05 * rng.standard_normal(len(t))
    right = 0.3 * np.sin(2 * np.pi * 330 * t)
    return np.stack([left, right], axis=1)


@pytest.mark.parametrize("bits", [8, 16])
def test_each_pyramid_level_is_an_exact_reduction_of_the_one_below(bits):
    pyr = WR.pyramid(_stereo(), RATE, bits=bits)
    assert [l["scale"] for l in pyr["levels"]] == [1, 4, 16, 64]
    assert pyr["channel_names"] == ["left", "right", "mix"] and pyr["channels"] == 3
    for k in range(3):
        lo, hi = WR.decode_pyramid(pyr, k)
        nlo, nhi = WR.decode_pyramid(pyr, k + 1)
        assert nlo.shape[1] == -(-lo.shape[1] // 4)
        for j in range(nlo.shape[1]):
            assert np.array_equal(nlo[:, j], lo[:, 4 * j:4 * j + 4].min(axis=1))
            assert np.array_equal(nhi[:, j], hi[:, 4 * j:4 * j + 4].max(axis=1))
    assert pyr["levels"][1]["samples_per_pixel"] == 4 * pyr["samples_per_pixel"]


def test_pyramid_base_matches_the_samples():
    x = _stereo(2.0)
    pyr = WR.pyramid(x, RATE)
    lo, hi = WR.decode_pyramid(pyr, 0)
    spp = pyr["samples_per_pixel"]
    top = 127
    assert pyr["length"] == lo.shape[1] == -(-len(x) // spp)
    mix = x.mean(axis=1)
    seg = mix[5 * spp:6 * spp]
    assert lo[2, 5] == round(seg.min() * top) and hi[2, 5] == round(seg.max() * top)
    assert (lo <= hi).all()


def test_pyramid_mono_has_only_the_mix_channel():
    pyr = WR.pyramid(_tone(200, 2.0), RATE)
    assert pyr["channel_names"] == ["mix"] and pyr["channels"] == 1


def test_pyramid_header_hash_and_true_peak():
    x = _tone(1000, 2.0, amp=0.5)
    pyr = WR.pyramid(x, RATE)
    assert len(pyr["sha256"]) == 64 and pyr["sha256_of"] == "float32 samples"
    assert WR.pyramid(x, RATE)["sha256"] == pyr["sha256"]
    assert WR.pyramid(x, RATE, sha256="ab" * 32)["sha256"] == "ab" * 32
    assert pyr["true_peak"] >= pyr["sample_peak"] - 1e-9
    assert abs(pyr["true_peak"] - 0.5) < 0.01 and abs(pyr["true_peak_dbtp"] - (-6.02)) < 0.2
    # a sine at fs/4 with 45 degree phase: samples hit 0.707 of the peak, the true peak is the full amplitude
    t = np.arange(4000)
    y = np.sin(2 * np.pi * t / 4 + np.pi / 4)
    py = WR.pyramid(y, RATE)
    assert py["sample_peak"] < 0.72 and py["true_peak"] > 0.97
    assert WR.pyramid(np.zeros(1000), RATE)["true_peak_dbtp"] is None


@pytest.mark.parametrize("dur", [3.0, 20.0])
def test_pyramid_size_within_its_cap(dur):
    rec = WR.make(_stereo(dur), RATE, high_res=True, with_pyramid=True)
    pyr = rec["pyramid"]
    assert WR.pyramid_bytes(pyr) <= W_cap(dur, 3)
    # the 3-band cap is unchanged by the pyramid
    assert W.payload_bytes(rec) <= W.size_cap_bytes(dur, True)
    # about 1,200 B/s for stereo + mix at 8 bits
    assert WR.pyramid_bytes(pyr) < 1300 * dur + 200
    block = WR.describe(rec)
    assert block["pyramid"]["bytes"] <= block["pyramid"]["size_cap_bytes"]
    assert block["pyramid"]["channels"] == ["left", "right", "mix"] and block["pyramid"]["scales"] == [1, 4, 16, 64]


def W_cap(dur, ch):
    return WR.pyramid_cap_bytes(dur, ch)


def test_pyramid_block_validates():
    rec = WR.make(_stereo(3.0), RATE, with_pyramid=True)
    errors: list[str] = []
    schema._check(WR.describe(rec), schema.SCHEMA["properties"]["waveform"], schema.SCHEMA, "waveform", errors)
    assert errors == []
    assert "pyramid" not in WR.describe(WR.make(_stereo(3.0), RATE))
