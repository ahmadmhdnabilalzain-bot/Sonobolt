"""The scratch bus: one parameterised mixing chain every scratch passes through (owner's spec, 10 Nov 2026). Prototype, off
by default: nothing in the engine imports it.

Order (each step switchable in ``BusSettings``):
  1. timing      done upstream: ``scratch_ttm`` puts the audible onset on the grid line and trims raw slices to the transient.
  2. EQ pocket   high-pass 150 Hz, 4th-order Butterworth (24 dB/oct); peaking dip -2.5 dB at 3.2 kHz, Q 1.4 (RBJ cookbook),
                 about 2.5-4 kHz at half depth. Removes mud and leaves room for vocals.
  3. saturation  tape-style soft clip tanh(drive (x + b)) - tanh(drive b), divided by drive: unity gain for small signals.
     (crush)     optional bit and sample-rate reduction, off by default.
  4. parallel    "New York" compression: 10:1, attack 1 ms, release 60 ms (gain smoothed 1 ms, zero phase, so it has no
                 corners), threshold 24 dB under the bus input's peak, made up
                 to the dry RMS and blended 12 dB under the dry signal; the dry transients pass untouched.
  5. Haas        stereo: left dry, right delayed 14 ms at 0 dB (parameter). No mono guard: the owner's call ("its 2026").
  6. gain        the channel fader (post-fader sends), then the vinyl crackle/hiss bed (synthesized, -45 dBFS RMS; OFF by
                 default since v2: its sparse impulses were the clicks the owner heard).
  7. limiter     ceiling -1 dBFS, 1.5 ms lookahead (offline: a centred minimum of the needed gain, so no latency), 50 ms release.
  8. ducking     "vocal": the scratch ducks 2.5 dB while a vocal is present; "spotlight": the MUSIC ducks 2.5 dB while the
                 scratch fader is open (attack 5 ms, release 80 ms), returned as a gain curve for the music bus.
Sends, taken after the EQ: a short algorithmic room (``room``, wet 7%, the same room the music is sent to) and a tempo-synced
delay throw (1/4 or dotted 1/8, feedback 35%, high-pass 300 Hz and low-pass 6 kHz in the loop), opened only on given windows,
for the last scratch of a phrase.

Every number here is the owner's spec or a stated choice; none is measured on songs or listening-accepted.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import butter, fftconvolve, filtfilt, lfilter, sosfilt

from . import SAMPLE_RATE as SR


@dataclass(frozen=True)
class BusSettings:
    hpf_on: bool = True
    hpf_hz: float = 150.0             # v2: 200 Hz in v1 sounded thin
    hpf_order: int = 4
    dip_on: bool = True
    dip_hz: float = 3200.0
    dip_db: float = -2.5
    dip_q: float = 1.4
    saturation_on: bool = True
    drive: float = 1.3
    bias: float = 0.05
    crush_on: bool = False
    crush_bits: int = 12
    crush_hold: int = 2
    ny_on: bool = True
    ny_ratio: float = 10.0
    ny_attack_ms: float = 1.0
    ny_release_ms: float = 60.0
    ny_threshold_db: float = -24.0     # under the bus input's peak
    ny_blend_db: float = -12.0
    haas_on: bool = True
    haas_ms: float = 14.0
    haas_level_db: float = 0.0
    crackle_on: bool = False          # v2: off; the owner heard v1's bed as electrical popping
    crackle_rms_db: float = -45.0
    limiter_on: bool = True
    ceiling_db: float = -1.0
    lookahead_ms: float = 1.5
    limiter_release_ms: float = 50.0
    reverb_on: bool = True
    reverb_send: float = 0.07           # wet return relative to dry; small (v1: 0.10)
    throw_on: bool = False
    throw_note: str = "1/4"             # or "1/8."
    throw_feedback: float = 0.35
    throw_hp_hz: float = 300.0
    throw_lp_hz: float = 6000.0
    throw_level_db: float = -6.0
    duck_mode: str = "vocal"            # "vocal", "spotlight" or "off"
    duck_db: float = 2.5
    duck_attack_ms: float = 5.0
    duck_release_ms: float = 80.0


DRY_AND_SHARP = dict(reverb_on=False, throw_on=False)   # the contrast rule's setting for a busy outgoing song


@dataclass
class BusOut:
    scratch: np.ndarray      # (n, 2) dry bus after the chain
    reverb: np.ndarray       # (n, 2) wet return of the scratch's send (already through ``room``)
    throw: np.ndarray        # (n, 2) delay-throw return
    music_gain: np.ndarray   # (n,) gain for the music bus (spotlight ducking), ones otherwise
    settings: BusSettings


# ---------------------------------------------------------------- building blocks
def hpf_sos(s: BusSettings, sr: int = SR):
    return butter(s.hpf_order, s.hpf_hz, btype="high", fs=sr, output="sos")


def dip_ba(s: BusSettings, sr: int = SR):
    """RBJ peaking EQ."""
    a_ = 10 ** (s.dip_db / 40)
    w0 = 2 * np.pi * s.dip_hz / sr
    alpha = np.sin(w0) / (2 * s.dip_q)
    b = np.array([1 + alpha * a_, -2 * np.cos(w0), 1 - alpha * a_])
    a = np.array([1 + alpha / a_, -2 * np.cos(w0), 1 - alpha / a_])
    return b / a[0], a / a[0]


def eq(x: np.ndarray, s: BusSettings, sr: int = SR) -> np.ndarray:
    y = x
    if s.hpf_on:
        y = sosfilt(hpf_sos(s, sr), y, axis=0)
    if s.dip_on:
        b, a = dip_ba(s, sr)
        y = lfilter(b, a, y, axis=0)
    return y


def saturate(x: np.ndarray, drive: float, bias: float) -> np.ndarray:
    return (np.tanh(drive * (x + bias)) - np.tanh(drive * bias)) / drive


def crush(x: np.ndarray, bits: int, hold: int) -> np.ndarray:
    q = 2.0 ** (bits - 1)
    y = np.round(x * q) / q
    if hold > 1:
        idx = (np.arange(len(y)) // hold) * hold
        y = y[idx]
    return y


def follower(level: np.ndarray, attack_ms: float, release_ms: float, sr: int = SR) -> np.ndarray:
    """One-pole envelope follower with separate attack and release."""
    aa = np.exp(-1.0 / (attack_ms / 1000 * sr))
    ar = np.exp(-1.0 / (release_ms / 1000 * sr))
    out = np.empty_like(level, dtype=np.float64)
    e = 0.0
    for i, v in enumerate(level.tolist()):
        c = aa if v > e else ar
        e = c * e + (1 - c) * v
        out[i] = e
    return out


def ny_gain(x: np.ndarray, s: BusSettings, sr: int = SR, smooth: bool = True) -> np.ndarray:
    """The parallel compressor's gain curve: 10:1 over a threshold under the input's peak, attack and release on the peak
    envelope; v2 smooths the gain itself by a 1 ms one-pole forwards and backwards (zero phase), so a transient never puts a
    corner into it (the unsmoothed attack made click-like edges the detector found)."""
    mono = np.abs(x).max(axis=1) if x.ndim == 2 else np.abs(x)
    peak = mono.max()
    if peak <= 0:
        return np.ones(len(mono))
    env = follower(mono, s.ny_attack_ms, s.ny_release_ms, sr)
    thr = peak * 10 ** (s.ny_threshold_db / 20)
    g = np.maximum(env / thr, 1.0) ** (1.0 / s.ny_ratio - 1.0)
    if smooth:
        c = np.exp(-1.0 / (0.001 * sr))
        g = filtfilt([1 - c], [1, -c], g)
    return g


def compress_parallel(x: np.ndarray, s: BusSettings, sr: int = SR) -> np.ndarray:
    if not np.any(x):
        return x
    g = ny_gain(x, s, sr)
    wet = x * (g[:, None] if x.ndim == 2 else g)
    rd, rw = np.sqrt(np.mean(x ** 2)), np.sqrt(np.mean(wet ** 2))
    if rw > 0:
        wet = wet * (rd / rw)
    return x + wet * 10 ** (s.ny_blend_db / 20)


def haas(x: np.ndarray, ms: float, level_db: float, sr: int = SR) -> np.ndarray:
    d = int(round(ms / 1000 * sr))
    r = np.concatenate([np.zeros(d), x[:len(x) - d]]) * 10 ** (level_db / 20)
    return np.stack([x, r], axis=1)


def limit(x: np.ndarray, ceiling_db: float = -1.0, lookahead_ms: float = 1.5, release_ms: float = 50.0,
          sr: int = SR) -> np.ndarray:
    """Linked peak limiter. Needed gain per sample, a minimum over +-lookahead (so the gain is down before the peak, which an
    offline render can do without latency), smoothed over the lookahead, recovering with ``release_ms``; then a hard safety
    clip at the ceiling for anything the smoothing missed."""
    c = 10 ** (ceiling_db / 20)
    lv = np.abs(x).max(axis=1) if x.ndim == 2 else np.abs(x)
    need = np.minimum(1.0, c / np.maximum(lv, 1e-12))
    if need.min() >= 1.0:
        return x
    L = max(int(round(lookahead_ms / 1000 * sr)), 1)
    g = minimum_filter1d(need, 2 * L + 1)
    g = uniform_filter1d(g, L)
    g = np.minimum(g, minimum_filter1d(need, 2 * L + 1))
    ar = np.exp(-1.0 / (release_ms / 1000 * sr))
    out = np.empty_like(g)
    e = 1.0
    for i, v in enumerate(g.tolist()):
        e = v if v < e else ar * e + (1 - ar) * v
        out[i] = e
    y = x * (out[:, None] if x.ndim == 2 else out)
    return np.clip(y, -c, c)


def crackle(n: int, rms_db: float = -45.0, seed: int = 0, sr: int = SR) -> np.ndarray:
    """SYNTHETIC vinyl bed, made here: soft hiss (white noise, 2-pole band 300 Hz-9 kHz) plus sparse crackle (Poisson 18/s
    clicks, each a 0.3 ms decaying burst, high-passed at 1 kHz), stereo decorrelated, scaled to ``rms_db`` dBFS RMS."""
    rng = np.random.default_rng(seed)
    out = np.zeros((n, 2))
    for ch in range(2):
        hiss = sosfilt(butter(2, [300, 9000], btype="band", fs=sr, output="sos"), rng.standard_normal(n))
        imp = np.zeros(n)
        k = rng.poisson(18 * n / sr)
        pos = rng.integers(0, max(n, 1), k)
        imp[pos] = rng.choice([-1, 1], k) * rng.pareto(3.0, k)
        tail = np.exp(-np.arange(int(0.002 * sr)) / (0.0003 * sr))
        cr = sosfilt(butter(2, 1000, btype="high", fs=sr, output="sos"), np.convolve(imp, tail)[:n])
        cr *= 4 * np.sqrt(np.mean(hiss ** 2)) / max(np.sqrt(np.mean(cr ** 2)), 1e-12)
        out[:, ch] = hiss + cr
    rms = np.sqrt(np.mean(out ** 2))
    return out * (10 ** (rms_db / 20) / rms) if rms > 0 else out


def room_ir(sr: int = SR, seconds: float = 0.6, rt60: float = 0.35, seed: int = 11) -> np.ndarray:
    """One simple algorithmic room: a few early reflections then stereo-decorrelated noise decaying with RT60 0.35 s (highs
    decaying twice as fast), energy-normalised so a send's wet return has its RMS."""
    rng = np.random.default_rng(seed)
    n = int(seconds * sr)
    t = np.arange(n) / sr
    ir = np.zeros((n, 2))
    lo_sos = butter(2, 2500, fs=sr, output="sos")
    for ch in range(2):
        noise = rng.standard_normal(n)
        lo = sosfilt(lo_sos, noise)
        hi = noise - lo
        late = lo * 10 ** (-3 * t / rt60) + hi * 10 ** (-6 * t / rt60)
        late *= np.clip((t - 0.012) / 0.01, 0, 1)
        for d, a in ((0.007, 0.5), (0.011, -0.35), (0.017, 0.3), (0.023, -0.2)):
            ir[int((d + 0.0013 * ch) * sr), ch] += a
        ir[:, ch] += 0.08 * late
    return ir / np.sqrt(np.sum(ir ** 2) / 2)


def room(x: np.ndarray, send: float = 0.10, sr: int = SR, ir: np.ndarray | None = None) -> np.ndarray:
    """Send ``x`` (mono or stereo) to the shared room; returns the wet signal (len(x), 2) scaled by ``send``."""
    ir = room_ir(sr) if ir is None else ir
    m = x.mean(axis=1) if x.ndim == 2 else x
    wet = np.stack([fftconvolve(m, ir[:, c])[:len(m)] for c in range(2)], axis=1)
    return send * wet


def note_seconds(note: str, bpm: float) -> float:
    beat = 60.0 / bpm
    return {"1/4": beat, "1/8.": 0.75 * beat, "1/8": 0.5 * beat, "1/2": 2 * beat}[note]


def delay_throw(x: np.ndarray, windows, bpm: float, s: BusSettings, sr: int = SR, n_out: int | None = None) -> np.ndarray:
    """Tempo-synced echo of ``x`` (mono) with the send open only inside ``windows`` (5 ms ramps). Each repeat is ``feedback``
    times the last, through the loop's high-pass and low-pass again. Returns (n_out, 2)."""
    n_out = n_out or len(x)
    send = np.zeros(len(x))
    t = np.arange(len(x)) / sr
    for a, b in windows:
        e = np.clip(np.minimum((t - a) / 0.005, (b - t) / 0.005), 0, 1)
        send = np.maximum(send, e)
    sig = np.zeros(n_out)
    sig[:len(x)] = x * send
    d = int(round(note_seconds(s.throw_note, bpm) * sr))
    hp = butter(2, s.throw_hp_hz, btype="high", fs=sr, output="sos")
    lp = butter(2, s.throw_lp_hz, fs=sr, output="sos")
    out = np.zeros(n_out)
    echo, gain, k = sig, 1.0, 1
    while k * d < n_out and gain > 1e-3:
        echo = sosfilt(lp, sosfilt(hp, echo))
        out[k * d:] += gain * echo[:n_out - k * d]
        gain *= s.throw_feedback
        k += 1
    level = 10 ** (s.throw_level_db / 20)
    return np.stack([out, out], axis=1) * level


def duck_curve(active: np.ndarray, db: float, attack_ms: float, release_ms: float, sr: int = SR) -> np.ndarray:
    """Gain curve: down ``db`` while ``active`` (0..1), with attack and release."""
    env = follower(np.clip(active, 0, 1), attack_ms, release_ms, sr)
    return 10 ** (-db * env / 20)


def vocal_presence(vocal: np.ndarray, sr: int = SR, threshold_db: float = -40.0) -> np.ndarray:
    m = np.abs(vocal).max(axis=1) if vocal.ndim == 2 else np.abs(vocal)
    rms = np.sqrt(uniform_filter1d(m ** 2, int(0.02 * sr)))
    peak = rms.max()
    return (rms > peak * 10 ** (threshold_db / 20)).astype(float) if peak > 0 else np.zeros_like(rms)


# ---------------------------------------------------------------- the chain
def process(x: np.ndarray, bpm: float, s: BusSettings = BusSettings(), *, sr: int = SR, gate: np.ndarray | None = None,
            vocal: np.ndarray | None = None, throw_windows=(), gain_db: float = 0.0, seed: int = 0,
            n_out: int | None = None, crackle_span: tuple[float, float] | None = None) -> BusOut:
    """Run the scratch (mono, or stereo folded to mono) through the bus. ``gate``: the scratch fader curve (for spotlight
    ducking); ``vocal``: the song's vocal, for vocal ducking; ``throw_windows``: (start, end) seconds where the delay send
    opens; ``n_out``: output length (for tails); ``crackle_span``: (start, end) seconds the crackle bed covers, with 50 ms fades
    (the whole output when None)."""
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 2:
        x = x.mean(axis=1)
    n_out = max(n_out or len(x), len(x))
    xx = np.zeros(n_out)
    xx[:len(x)] = x
    y = eq(xx, s, sr)
    post_eq = y
    if s.saturation_on:
        y = saturate(y, s.drive, s.bias)
    if s.crush_on:
        y = crush(y, s.crush_bits, s.crush_hold)
    if s.ny_on:
        y = compress_parallel(y, s, sr)
    y = haas(y, s.haas_ms, s.haas_level_db, sr) if s.haas_on else np.stack([y, y], axis=1)
    g = 10 ** (gain_db / 20)
    y = y * g
    if s.crackle_on:
        bed = crackle(n_out, s.crackle_rms_db, seed, sr)
        if crackle_span is not None:
            t = np.arange(n_out) / sr
            a, b = crackle_span
            bed *= np.clip(np.minimum((t - a) / 0.05 + 1, (b - t) / 0.05 + 1), 0, 1)[:, None]
        y = y + bed
    if s.limiter_on:
        y = limit(y, s.ceiling_db, s.lookahead_ms, s.limiter_release_ms, sr)
    music_gain = np.ones(n_out)
    if s.duck_mode == "vocal" and vocal is not None:
        pres = np.zeros(n_out)
        v = vocal_presence(np.asarray(vocal), sr)
        pres[:min(len(v), n_out)] = v[:n_out]
        y = y * duck_curve(pres, s.duck_db, s.duck_attack_ms, s.duck_release_ms, sr)[:, None]
    elif s.duck_mode == "spotlight" and gate is not None:
        act = np.zeros(n_out)
        act[:min(len(gate), n_out)] = (np.asarray(gate)[:n_out] > 0.5)
        music_gain = duck_curve(act, s.duck_db, s.duck_attack_ms, s.duck_release_ms, sr)
    elif s.duck_mode not in ("vocal", "spotlight", "off"):
        raise ValueError(f"duck_mode {s.duck_mode!r}")
    reverb = room(post_eq * g, s.reverb_send, sr) if s.reverb_on else np.zeros((n_out, 2))
    throw = delay_throw(post_eq * g, throw_windows, bpm, s, sr, n_out) if (s.throw_on and throw_windows) else np.zeros((n_out, 2))
    return BusOut(y, reverb, throw, music_gain, s)


def settings(**kw) -> BusSettings:
    return replace(BusSettings(), **kw)
