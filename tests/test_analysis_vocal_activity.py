"""``record["vocals"]``: vocal spans from a stem or the mix, on synthetic audio made here."""
from __future__ import annotations

import numpy as np
import pytest
import soundfile as sf
from scipy import signal

from djai.lean.analysis import vocal_activity as va
from djai.lean.analysis.record import TrackContext

RATE = 16000
BARS = np.arange(0.0, 20.0, 2.0)
SUNG = [(2.0, 4.0, -14.0), (6.0, 8.0, -38.0), (11.0, 13.0, -20.0)]      # start, end, level in dBFS


def _level(x, db):
    return x * 10 ** (db / 20) / np.sqrt(np.mean(x ** 2))


def _fade(x, s=0.02):
    n = int(s * RATE)
    x = x.copy()
    x[:n] *= np.linspace(0, 1, n)
    x[-n:] *= np.linspace(1, 0, n)
    return x


def _voice(dur, db, f0=220.0):
    t = np.arange(int(dur * RATE)) / RATE
    pitch = f0 * 2 ** (0.5 * np.sin(2 * np.pi * 5.5 * t) / 12)
    phase = 2 * np.pi * np.cumsum(pitch) / RATE
    src = sum(np.sin(k * phase) / k for k in range(1, 18))
    out = sum(signal.lfilter(*signal.iirpeak(f, 7, fs=RATE), src) for f in (700, 1200, 2600))
    return _fade(_level(out + 0.1 * src, db))


def _noise(dur, db, seed=1):
    x = np.random.default_rng(seed).standard_normal(int(dur * RATE))
    return _fade(_level(signal.lfilter(*signal.butter(2, [600, 5000], "bandpass", fs=RATE), x), db))


def _put(y, t, x):
    a = int(t * RATE)
    y[a:a + len(x)] += x[:len(y) - a]


def _chords(dur=20.0, db=-18.0):
    t = np.arange(int(dur * RATE)) / RATE
    x = sum(np.sin(2 * np.pi * f * h * t) / h for f in (262.0, 330.0, 392.0) for h in (1, 2, 3))
    return _level(x, db)


def _drums(dur=20.0, db=-16.0):
    y = np.zeros(int(dur * RATE))
    for i, t in enumerate(np.arange(0, dur - 0.2, 0.25)):
        _put(y, t, _noise(0.08, -10, seed=i + 7) * np.exp(-np.arange(int(0.08 * RATE)) / (0.015 * RATE)))
    return _level(y, db)


def _stem():
    y = np.zeros(20 * RATE)
    for start, end, db in SUNG:
        _put(y, start, _voice(end - start, db))
    return y


def _overlap(spans, lo, hi):
    return sum(max(0.0, min(hi, s["end_s"]) - max(lo, s["start_s"])) for s in spans)


def test_soft_and_loud_phrases_are_found_with_bars_and_levels():
    block = va.detect(_stem(), RATE, BARS, {"other": _chords(), "drums": _drums()})
    assert block["status"] == "ok" and block["quality"] == "normal" and block["source"] == "vocal_stem"
    assert [(s["start_bar"], s["end_bar"]) for s in block["spans"]] == [(1, 2), (3, 4), (5, 7)]
    for span, (start, end, _) in zip(block["spans"], SUNG):
        assert span["start_s"] == pytest.approx(start, abs=0.08)
        assert span["end_s"] == pytest.approx(end, abs=0.12)
    assert [s["level"] for s in block["spans"]] == ["loud", "soft", "normal"]
    assert block["bar_share"][1] == pytest.approx(1.0, abs=0.08) and block["bar_share"][0] < 0.03
    assert block["share"] == pytest.approx(0.3, abs=0.02)


def test_breaths_tail_and_bleed_do_not_count():
    y = _stem()
    _put(y, 1.3, _noise(0.35, -26))                                  # breath before the first phrase
    tail = _voice(1.5, -26) * 10 ** (-3 * np.arange(int(1.5 * RATE)) / (1.2 * RATE))
    _put(y, 13.0, tail)                                              # decaying tail after the last one
    chords, drums = _chords(), _drums()
    y += chords * 10 ** (-32 / 20) + drums * 10 ** (-28 / 20)        # separation bleed
    spans = va.detect(y, RATE, BARS, {"other": chords, "drums": drums})["spans"]
    assert _overlap(spans, 0, 1.9) == 0 and _overlap(spans, 14, 20) == 0 and _overlap(spans, 8.2, 10.9) == 0
    assert _overlap(spans, 13.0, 14.0) < 0.6
    assert len(spans) == 3


def test_short_gap_is_bridged_and_blip_dropped():
    y = np.zeros(10 * RATE)
    _put(y, 1.0, _voice(1.0, -16))
    _put(y, 2.2, _voice(1.0, -16))
    _put(y, 6.0, _voice(0.08, -16))
    spans = va.detect(y, RATE)["spans"]
    assert len(spans) == 1
    assert spans[0]["start_s"] < 1.1 and spans[0]["end_s"] > 3.1


def test_no_grid_and_no_other_stems_are_uncertain():
    block = va.detect(_stem(), RATE, None, {"other": _chords()})
    assert block["status"] == "uncertain" and block["bar_share"] == [] and "beat grid" in block["reason"]
    assert all(s["start_bar"] is None and s["end_bar"] is None for s in block["spans"])
    assert va.detect(_stem(), RATE, BARS)["status"] == "uncertain"


def test_silence_and_noise_only_give_no_spans():
    for y in (np.zeros(5 * RATE), _noise(5.0, -20)):
        block = va.detect(y, RATE, BARS)
        assert block["spans"] == [] and block["share"] == 0.0
    assert va.detect(np.zeros(10), RATE)["status"] == "failed"


def test_mix_path_is_lower_quality_and_finds_loud_singing():
    y = np.zeros(20 * RATE)
    _put(y, 4.0, _voice(3.0, -12))
    mix = y + _drums(db=-22) + _chords(db=-24)
    block = va.detect_mix(np.stack([mix, mix], axis=1), RATE, BARS)
    assert block["status"] == "uncertain" and block["quality"] == "lower" and block["source"] == "mix"
    assert _overlap(block["spans"], 4.0, 7.0) > 2.0
    assert _overlap(block["spans"], 10.0, 20.0) < 0.5


def _ctx(tmp_path, stems=None, audio=None):
    analysis = {"grid": {"beats": list(np.arange(0, 20, 0.5)), "bar_beat_index": 0, "beats_per_bar": 4,
                         "bpm": 120.0, "regular": True, "drift_s": 0.0, "duration": 20.0}}
    if stems:
        analysis["stems"] = {"paths": stems}
    return TrackContext(track_dir=tmp_path, track_id="t", caches={"analysis": analysis}, audio_path=audio)


def test_build_reads_moved_stems_then_the_mix_then_gives_up(tmp_path):
    folder = tmp_path / "stems" / "m"
    folder.mkdir(parents=True)
    for name, y in (("vocals", _stem()), ("other", _chords())):
        sf.write(folder / f"{name}.wav", y.astype(np.float32), RATE, subtype="FLOAT")
    stale = {n: f"/gone/work/t/stems/m/{n}.wav" for n in ("vocals", "other", "drums")}
    block = va.build(_ctx(tmp_path, stale))
    assert block["source"] == "vocal_stem" and len(block["spans"]) == 3 and len(block["bar_share"]) == 10

    mix = tmp_path / "mix.wav"
    sf.write(mix, _stem().astype(np.float32), RATE)
    assert va.build(_ctx(tmp_path / "empty", audio=mix))["source"] == "mix"
    assert va.build(_ctx(tmp_path / "empty"))["status"] == "not_run"

    bad = tmp_path / "bad.wav"
    bad.write_bytes(b"not audio")
    got = va.build(_ctx(tmp_path / "empty", audio=bad))
    assert got["status"] == "failed" and str(tmp_path) not in got["reason"]
