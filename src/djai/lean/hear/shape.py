"""Shape and spectrum numbers for short sounds and for the guards around them: attack, decay, roll-off, DC, digital zeros.

These are the measurements ``measure`` does not carry because a song does not need them: how fast a hit rises and
how long it rings, the frequency below which 95% of the power sits, a bias in the signal, the share of exact digital
silence, how noise-like the spectrum is, and a pitch for steady tonal sounds. ``describe`` reports them for clips of
a few seconds (kit one-shots, found moments), where they are the difference between "a kick" and "a pad".
"""
from __future__ import annotations

import numpy as np

from .audio import Clip
from .words import r

METHODS = {
    "shape": {
        "method": "attack = 10% to 90% amplitude rise of the first sound on a 5 ms RMS envelope (1 ms hop) within 300 ms; "
                  "decay = from the overall peak until a 10 ms RMS envelope is 30 dB down for 20 ms; roll-off = frequency "
                  "under which 95% of the mean power spectrum lies; flatness = geometric over arithmetic mean of that "
                  "spectrum; pitch = median librosa.yin f0 over frames above 10% of the peak RMS, only when flatness "
                  "is under 0.02 (a clearly tonal sound); digital silence = share of samples under 1e-6",
        "limits": "attack and decay are meaningful for one sound; in a mix they describe the loudest hit. Pitch is for "
                  "steady single notes, not for chords or songs"}}


def _rms_env(x: np.ndarray, sr: int, win_ms: float, hop_ms: float = 1.0) -> np.ndarray:
    w, h = max(1, int(sr * win_ms / 1000)), max(1, int(sr * hop_ms / 1000))
    c = np.concatenate([[0.0], np.cumsum(x.astype(np.float64) ** 2)])
    idx = np.arange(0, max(1, len(x) - w), h)
    return np.sqrt(np.maximum((c[idx + w] - c[idx]) / w, 1e-18))


def envelope_times(x: np.ndarray, sr: int) -> dict:
    env = _rms_env(x, sr, 5.0)
    db = 20 * np.log10(env)
    peak = float(db.max())
    first = int(np.argmax(db >= peak - 20.0))
    hi = min(len(env), first + 300)
    p = first + int(np.argmax(env[first:hi]))
    a = env[first:p + 1]
    attack = None
    if len(a) > 1 and a[-1] > 0:
        t10 = int(np.argmax(a >= 0.1 * a[-1]))
        t90 = int(np.argmax(a >= 0.9 * a[-1]))
        attack = float(max(t90 - t10, 1))
    g = 20 * np.log10(_rms_env(x, sr, 10.0))
    pk = int(np.argmax(g))
    below = g[pk:] <= g[pk] - 30.0
    decay = None
    run = 0
    for i, b in enumerate(below):
        run = run + 1 if b else 0
        if run >= 20:
            decay = float(i - 19)
            break
    return {"attack_ms": attack, "decay_ms": decay}


def spectrum_numbers(x: np.ndarray, sr: int) -> dict:
    n = 4096
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    k = min(200, len(x) // n)
    starts = np.linspace(0, len(x) - n, k).astype(int)
    win = np.hanning(n)
    p = np.mean([np.abs(np.fft.rfft(x[s:s + n] * win)) ** 2 for s in starts], axis=0)
    f = np.fft.rfftfreq(n, 1.0 / sr)
    cum = np.cumsum(p) / max(p.sum(), 1e-30)
    roll = float(f[int(np.searchsorted(cum, 0.95))])
    pp = np.maximum(p[1:], 1e-30)
    flat = float(np.exp(np.mean(np.log(pp))) / np.mean(pp))
    return {"rolloff95_hz": roll, "flatness": flat}


def pitch(x: np.ndarray, sr: int) -> float | None:
    import librosa
    y = librosa.resample(x[:sr * 5].astype(np.float32), orig_sr=sr, target_sr=22050)
    if len(y) < 4096:
        return None
    f0 = librosa.yin(y, fmin=40, fmax=2000, sr=22050, frame_length=2048)
    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=512)[0]
    m = min(len(f0), len(rms))
    keep = rms[:m] > 0.1 * rms.max()
    return float(np.median(f0[:m][keep])) if keep.any() else None


def measure_shape(clip: Clip) -> dict:
    x = clip.mono
    out = {"duration_s": r(clip.duration, 3), **envelope_times(x, clip.rate), **spectrum_numbers(x, clip.rate),
           "dc_offset": float(np.mean(x)), "digital_silence_share": float(np.mean(np.abs(x) < 1e-6))}
    if out["flatness"] < 0.02:
        try:
            out["pitch_hz"] = pitch(x, clip.rate)
        except Exception:
            out["pitch_hz"] = None
    for k in ("attack_ms", "decay_ms", "rolloff95_hz"):
        out[k] = r(out[k], 1) if out.get(k) is not None else None
    out["flatness"] = r(out["flatness"], 4)
    out["dc_offset"] = r(out["dc_offset"], 6)
    out["digital_silence_share"] = r(out["digital_silence_share"], 4)
    return out


def words(sh: dict) -> str:
    """A few words on the envelope of a short sound (clips under 2.5 s)."""
    att, dec = sh.get("attack_ms"), sh.get("decay_ms")
    kind = "transient" if att is not None and att <= 15 else "swell" if att is not None and att >= 150 else "one-shot"
    s = f"A short {kind}"
    env = ([f"attack {att:.0f} ms"] if att is not None else []) + ([f"decays in {dec:.0f} ms"] if dec is not None else [])
    if env:
        s += f" ({', '.join(env)})"
    if sh.get("pitch_hz"):
        s += f", tonal at about {sh['pitch_hz']:.0f} Hz"
    elif sh["flatness"] is not None and sh["flatness"] >= 0.3:
        s += ", noise-like"
    return s + "."
