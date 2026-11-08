"""Bar-wise time warping.

Small tempo changes (|ratio-1| <= ``VARISPEED_MAX``, i.e. the nearby-tempo
blends of DJAI-005) use high-quality bandlimited resampling (libsoxr "VHQ"),
like a turntable/CDJ pitch fader without key lock: transients and peaks are
untouched; pitch moves by 1200*log2(ratio) cents (7–30 cents here). Larger
changes use Rubber Band (via FFmpeg's ``rubberband`` filter) to preserve pitch;
on dense masters that phase vocoder can raise peaks by a few dB.

Each output bar has an exact frame length. Runs of bars that keep their native
length are copied sample-for-sample; other runs are stretched as one chunk
with context padding, trimmed to the exact length and joined to neighbours
with short raised-cosine crossfades. Pitch is preserved by Rubber Band.
"""
from __future__ import annotations

import subprocess

import numpy as np

XFADE = 256          # frames of crossfade between independently stretched chunks
PAD_S = 0.25         # seconds of context on each side of a stretched chunk
VARISPEED_MAX = 0.02 # largest |ratio-1| rendered by resampling instead of Rubber Band


def varispeed(pcm: np.ndarray, tempo: float, rate: int) -> np.ndarray:
    """Play ``tempo`` times faster by resampling (pitch follows tempo)."""
    import soxr     # deferred: soxr is a lazy native dependency, only varispeed needs it

    return soxr.resample(np.ascontiguousarray(pcm, np.float32), rate * tempo, rate,
                         quality="VHQ").astype(np.float32)


def rubberband(pcm: np.ndarray, tempo: float, rate: int, pitch: float = 1.0) -> np.ndarray:
    """Time-stretch stereo float32 PCM; output length ≈ len/tempo. ``pitch``: frequency ratio."""
    cmd = ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(rate), "-ac", "2", "-i", "-",
           "-af", f"rubberband=tempo={tempo:.9f}:pitch={pitch:.9f}:pitchq=quality:transients=mixed",
           "-f", "f32le", "-ar", str(rate), "-ac", "2", "-"]
    out = subprocess.run(cmd, input=np.ascontiguousarray(pcm, "<f4").tobytes(),
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, "<f4").reshape(-1, 2)


def _stretch_exact(src: np.ndarray, a: int, b: int, out_len: int, rate: int, keep_pitch: bool = False) -> np.ndarray:
    pad = int(PAD_S * rate)
    a0, b0 = max(0, a - pad), min(len(src), b + pad)
    tempo = (b - a) / out_len
    if not np.any(src[a0:b0]):           # a silent stem bar: nothing for FFmpeg to do
        return np.zeros((out_len + XFADE, 2), np.float32)
    if abs(tempo - 1) <= VARISPEED_MAX and not keep_pitch:
        y = varispeed(src[a0:b0], tempo, rate)
    else:
        y = rubberband(src[a0:b0], tempo, rate)
    start = int(round((a - a0) / tempo))
    seg = y[start:start + out_len + XFADE]
    if len(seg) < out_len + XFADE:
        seg = np.concatenate((seg, np.zeros((out_len + XFADE - len(seg), 2), np.float32)))
    return seg


def warp(src: np.ndarray, src_bounds: list[int], out_lens: list[int], rate: int, keep_pitch: bool = False) -> np.ndarray:
    """Render bars [src_bounds[i], src_bounds[i+1]) to ``out_lens[i]`` frames each.
    ``keep_pitch``: Rubber Band for every stretched bar, however small the move."""
    assert len(src_bounds) == len(out_lens) + 1
    total = int(sum(out_lens))
    out = np.zeros((total + XFADE, 2), np.float32)
    # group consecutive bars by "copy" vs "stretch at the same ratio"
    runs = []
    i = 0
    n = len(out_lens)
    while i < n:
        a, b = src_bounds[i], src_bounds[i + 1]
        copy = (b - a) == out_lens[i]
        ratio = (b - a) / out_lens[i]
        j = i + 1
        while j < n:
            a2, b2 = src_bounds[j], src_bounds[j + 1]
            c2 = (b2 - a2) == out_lens[j]
            # +-1 frame rounding between equal-tempo bars must not split a run
            if c2 != copy or (not copy and abs((b2 - a2) / out_lens[j] - ratio) > 1e-3 * ratio):
                break
            j += 1
        runs.append((i, j, copy))
        i = j
    pos = 0
    ramp = (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, XFADE)))[:, None].astype(np.float32)
    for k, (i, j, copy) in enumerate(runs):
        a, b = src_bounds[i], src_bounds[j]
        L = int(sum(out_lens[i:j]))
        if copy:
            seg = src[a:min(len(src), b + XFADE)]
            if len(seg) < L + XFADE:
                seg = np.concatenate((seg, np.zeros((L + XFADE - len(seg), 2), np.float32)))
        else:
            seg = _stretch_exact(src, a, b, L, rate, keep_pitch)
        seg = seg.astype(np.float32, copy=True)
        if k > 0:
            # previous run wrote XFADE frames of tail beyond pos; crossfade into it
            out[pos:pos + XFADE] *= (1 - ramp)
            seg[:XFADE] *= ramp
            out[pos:pos + L + XFADE] += seg[:L + XFADE]
        else:
            out[pos:pos + L + XFADE] = seg[:L + XFADE]
        pos += L
    return out[:total]
