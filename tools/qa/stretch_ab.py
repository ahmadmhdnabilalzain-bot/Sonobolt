"""A/B the two warp engines on the same transitions and print numbers only (JSON); never writes audio.

    python tools/qa/stretch_ab.py --synthetic
    python tools/qa/stretch_ab.py song_a.wav song_b.mp3 --bpm 120 --ratios 0.92,1.08

For every input the audio is cut into bars of ``--bpm`` (bar = 4 beats), each bar is played at the next ratio of
``--ratios`` (cycled), once through ``stretch.warp(engine="chunked")`` and once with ``engine="keyframe"``. Per engine:

* ``seam_hf``: high-pass (>2 kHz) RMS within +-3 ms of each bar seam over the median of the same-size windows
  elsewhere (1.0 = the seams are no louder than the rest; a click at a seam shows as a big number); worst seam.
* ``onset_drift_ms``: source transients mapped through the warp map to their target output times, matched to the nearest
  detected output transient (within 60 ms): the median and the worst |difference|.
* ``level_step_db``: worst |change| in 10 ms RMS across a seam (10 ms before to 10 ms after).

Limits: onset detection is a plain spectral-flux peak picker, so on dense music the drift is coarse; the three numbers
compare the engines on the same signal and are not a quality score. ``--synthetic`` is the gate used by the tests.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, find_peaks, sosfilt

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from djai.lean import stretch  # noqa: E402

RATE = 44100


def _hp(x: np.ndarray, hz: float, rate: int) -> np.ndarray:
    return sosfilt(butter(4, hz, "hp", fs=rate, output="sos"), x.astype(np.float64))


def seam_hf(y: np.ndarray, seams: list[int], rate: int = RATE, half_s: float = 0.003) -> float:
    m = y.mean(axis=1) if y.ndim == 2 else y
    h = _hp(m, 2000.0, rate)
    w = int(half_s * rate)
    floor = 1e-4 * (float(np.sqrt(np.mean(m ** 2))) + 1e-12)
    away = [np.sqrt(np.mean(h[k:k + 2 * w] ** 2)) for k in range(rate // 4, len(h) - rate // 4, 2 * w)
            if min(abs(k + w - s) for s in seams) > 10 * w]
    ref = float(np.median(away)) + floor
    return max(float(np.sqrt(np.mean(h[s - w:s + w] ** 2))) / ref for s in seams if w <= s <= len(h) - w)


def level_step_db(y: np.ndarray, seams: list[int], rate: int = RATE, win_s: float = 0.010) -> float:
    m = y.mean(axis=1) if y.ndim == 2 else y
    w = int(win_s * rate)
    out = 0.0
    for s in seams:
        if s - w < 0 or s + w > len(m):
            continue
        a = np.sqrt(np.mean(m[s - w:s] ** 2)) + 1e-9
        b = np.sqrt(np.mean(m[s:s + w] ** 2)) + 1e-9
        out = max(out, abs(20 * np.log10(b / a)))
    return float(out)


def onsets(x: np.ndarray, rate: int = RATE) -> np.ndarray:
    """Seconds of spectral-flux peaks (high-passed energy envelope, 2 ms hop)."""
    m = x.mean(axis=1) if x.ndim == 2 else x
    h = np.abs(_hp(m, 1500.0, rate))
    hop = max(1, int(0.002 * rate))
    env = np.sqrt(np.convolve(h[:len(h) // hop * hop].reshape(-1, hop).mean(axis=1) ** 2, np.ones(3) / 3, "same"))
    flux = np.maximum(np.diff(env, prepend=0), 0)
    if flux.max() <= 0:
        return np.zeros(0)
    pk, _ = find_peaks(flux, height=0.25 * flux.max(), distance=int(0.06 * rate / hop))
    return pk * hop / rate


def onset_drift_ms(src: np.ndarray, y: np.ndarray, bounds: list[int], lens: list[int], rate: int = RATE) -> dict:
    s_on = onsets(src[bounds[0]:bounds[-1]], rate) + bounds[0] / rate
    s_on = s_on[(s_on * rate >= bounds[0]) & (s_on * rate < bounds[-1])]
    out_cum = np.concatenate(([0], np.cumsum(lens)))
    target = np.interp(s_on * rate, bounds, out_cum) / rate
    got = onsets(y, rate)
    if not len(target) or not len(got):
        return {"median": None, "max": None, "matched": 0, "of": int(len(target))}
    d = np.array([np.min(np.abs(got - t)) for t in target]) * 1000
    ok = d <= 60
    return {"median": round(float(np.median(d[ok])), 2) if ok.any() else None,
            "max": round(float(d[ok].max()), 2) if ok.any() else None, "matched": int(ok.sum()), "of": int(len(target))}


def compare(src: np.ndarray, bpm: float, ratios: list[float], rate: int = RATE, bars: int | None = None,
            profile: str = "default") -> dict:
    bar = int(round(4 * 60 / bpm * rate))
    n = len(src) // bar if bars is None else min(bars, len(src) // bar)
    bounds = [i * bar for i in range(n + 1)]
    lens = [int(round(bar / ratios[i % len(ratios)])) for i in range(n)]
    seams = [int(v) for v in np.cumsum(lens)[:-1]]
    out = {"bars": n, "ratios": ratios}
    for eng in ("chunked", "keyframe"):
        y = stretch.warp(src, bounds, lens, rate, keep_pitch=True, engine=eng, profile=profile)
        out[eng] = {"seam_hf": round(seam_hf(y, seams, rate), 3), "onset_drift_ms": onset_drift_ms(src, y, bounds, lens, rate),
                    "level_step_db": round(level_step_db(y, seams, rate), 3)}
    return out


def synthetic(rate: int = RATE) -> np.ndarray:
    """8 s: a 220 Hz tone plus a click on every beat of a 120 bpm grid."""
    t = np.arange(rate * 8) / rate
    x = 0.3 * np.sin(2 * np.pi * 220 * t)
    for k in range(16):
        i = int((k * 0.5 + 0.2) * rate)                      # off the bar lines, so no click sits on a seam
        x[i:i + 40] += np.hanning(80)[40:] * 0.7
    return np.stack([x, x], axis=1).astype(np.float32)


def keyframe_wins(res: dict) -> dict:
    """Per metric: does the keyframe engine do at least as well as chunked (lower is better for all three)?"""
    c, k = res["chunked"], res["keyframe"]
    return {"seam_hf": k["seam_hf"] <= c["seam_hf"],
            "onset_drift": (k["onset_drift_ms"]["max"] or 0) <= (c["onset_drift_ms"]["max"] or 0) + 1.0,
            "level_step": k["level_step_db"] <= c["level_step_db"] + 0.05}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--bpm", type=float, default=120.0)
    ap.add_argument("--ratios", default="0.92,1.08")
    ap.add_argument("--bars", type=int, default=None)
    ap.add_argument("--profile", default="default", help="stretch.PROFILES key used by both engines")
    a = ap.parse_args(argv)
    ratios = [float(r) for r in a.ratios.split(",")]
    report = {}
    if a.synthetic or not a.files:
        report["synthetic"] = compare(synthetic(), 120.0, ratios, profile=a.profile)
        report["synthetic"]["keyframe_wins"] = keyframe_wins(report["synthetic"])
    if a.files:
        from djai.lean import audio_io
        for f in a.files:
            report[f] = compare(audio_io.load(f), a.bpm, ratios, bars=a.bars, profile=a.profile)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
