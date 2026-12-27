"""Synthetic tests for the three-band waveform (djai.lean.waveform): band split,
column maths at each zoom level, export round trip and PNG rendering. They
establish signal arithmetic, not how the picture looks to a DJ."""
import numpy as np

import pytest

from djai.lean.waveform import (BANDS, compute_waveform, decode_level, display_bands, quantize, render_png,
                                render_zooms, split_bands, to_json, write_json)

RATE = 22050


def _tone(f, dur=4.0, amp=0.5):
    t = np.arange(int(dur * RATE)) / RATE
    return amp * np.sin(2 * np.pi * f * t)


def _band_rms(wf, level="detail"):
    lvl = wf.levels[level]
    return {b: float(np.median(lvl.rms[b])) for b in BANDS}


def test_tones_land_in_their_band():
    for f, band in ((60, "low"), (800, "mid"), (8000, "high")):
        r = _band_rms(compute_waveform(_tone(f), RATE))
        others = [r[b] for b in BANDS if b != band]
        assert r[band] > 10 * max(others), (f, r)


def test_rms_and_peak_of_a_sine():
    wf = compute_waveform(_tone(800, amp=0.5), RATE)
    lvl = wf.levels["detail"]
    mid = slice(50, -50)
    assert np.allclose(lvl.rms["mid"][mid], 0.5 / np.sqrt(2), rtol=0.06)
    assert np.allclose(lvl.peak["mid"][mid], 0.5, rtol=0.06)
    assert np.all(lvl.peak["mid"] >= lvl.rms["mid"] - 1e-6)


def test_column_counts_per_zoom_level():
    x = np.stack([_tone(100, dur=10.0)] * 2, axis=1)         # stereo input
    wf = compute_waveform(x, RATE, overview_cols=1200, detail_cols_per_s=150, levels={"mid_zoom": 25})
    assert wf.levels["overview"].n == 1200
    assert abs(wf.levels["detail"].n - 1500) <= 1
    assert abs(wf.levels["mid_zoom"].n - 250) <= 1
    assert abs(wf.levels["detail"].cols_per_s - 150) < 0.2
    assert wf.levels["detail"].starts[0] == 0 and np.all(np.diff(wf.levels["detail"].starts) > 0)


def test_transient_appears_in_the_right_detail_column():
    x = np.zeros(int(3 * RATE))
    i = int(1.7 * RATE)
    x[i:i + 200] = np.hanning(200) * np.sin(2 * np.pi * 5000 * np.arange(200) / RATE)
    wf = compute_waveform(x, RATE)
    lvl = wf.levels["detail"]
    k = int(np.argmax(lvl.peak["high"]))
    assert abs(lvl.times(RATE)[k] - 1.7) < 2 / 150


def test_export_round_trip_and_size(tmp_path):
    x = _tone(60, dur=6.0) + _tone(1000, dur=6.0, amp=0.2) + _tone(6000, dur=6.0, amp=0.05)
    wf = compute_waveform(x, RATE)
    beats = np.arange(0, 6, 0.5)
    rec = to_json(wf, beats=beats, bars=beats[::4],
                  phrases=[{"label": "Intro", "start_bar": 0, "end_bar": 3, "start_s": 0.0, "end_s": 6.0,
                            "confidence": 0.9}],
                  cues=[{"name": "Start", "time_s": 0.0}])
    q = decode_level(rec, "detail")
    assert q.shape == (wf.levels["detail"].n, 6) and q.dtype == np.uint8
    assert np.array_equal(q, quantize(wf, "detail"))
    # band balance is kept by the single scale: low > mid > high
    med = np.median(q[20:-20], axis=0)
    assert med[0] > med[2] > med[4]
    assert rec["band_order"][0] == "low_rms" and rec["bars"][1] == 2.0
    p = tmp_path / "w.json"
    write_json(p, rec)
    assert p.stat().st_size < 1.4 * 6 * (wf.levels["detail"].n + 1200) + 4000


def test_render_png_with_grid_phrases_and_cues(tmp_path):
    x = _tone(60, dur=8.0) * (np.arange(int(8 * RATE)) % RATE < 2000) + _tone(3000, dur=8.0, amp=0.05)
    wf = compute_waveform(x, RATE)
    beats = np.arange(0, 8, 0.5)
    phrases = [{"label": "Intro", "start_s": 0.0, "end_s": 4.0}, {"label": "Chorus", "start_s": 4.0, "end_s": 8.0}]
    cues = [{"name": "A", "time_s": 4.0, "colour": "#ff0000"}]
    for mode in ("3band", "rgb"):
        out = render_png(wf, tmp_path / f"w_{mode}.png", beats=beats, bars=beats[::4], phrases=phrases,
                         cues=cues, zooms=[(2.0, 6.0)], title="test", mode=mode,
                         bar_confidence=[1.0, 0.2, 1.0, 1.0])
        assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and out.stat().st_size > 5000


def test_the_playback_lead_is_in_the_record_only_when_known():
    from djai.lean.analysis import timeline
    wf = compute_waveform(_tone(440, dur=1.0), RATE)
    assert "playback_lead_ms" not in to_json(wf)
    mp3 = {"streams": [{"codec_name": "mp3", "sample_rate": "44100", "start_time": "0.025057"}]}
    lead = timeline.lead_from_probe(mp3)["playback_lead_ms"]
    assert lead > 25 and to_json(wf, playback_lead_ms=lead)["playback_lead_ms"] == round(lead, 3)
    assert to_json(wf, playback_lead_ms=0)["playback_lead_ms"] == 0



def test_display_bands_are_silent_before_the_sound_and_the_split_still_adds_up():
    x = np.zeros(RATE)
    x[RATE // 2:] = _tone(60, dur=0.5)
    for band in display_bands(x, RATE).values():
        assert not np.any(band[:RATE // 2])
    assert np.allclose(sum(split_bands(x, RATE).values()), x, atol=1e-6)


def test_render_zooms_writes_three_pictures(tmp_path):
    x = _tone(60, dur=40.0) * (np.arange(int(40 * RATE)) % (RATE // 2) < 2000)
    beats = np.arange(0, 40, 0.5)
    out = render_zooms(compute_waveform(x, RATE), tmp_path, beats, beats[::4], bar=2, title="test")
    assert set(out) == {"song", "bars16", "bar"}
    for path in out.values():
        assert path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and path.stat().st_size > 5000
    with pytest.raises(ValueError):
        render_zooms(compute_waveform(x, RATE), tmp_path, beats, beats[::4], bar=99)
