"""Synthesized transition effects: sweeps, risers, rolls, swells (DJAI lean FX bank).

Before each major transition (end of a generated 8-bar intro, start of an
outro, the outgoing song's last bar in a mix) the engine plays a short cue over
the last half bar or bar so the ear knows something is coming.

Everything here is synthesized procedurally from seeded noise and oscillators
(numpy/scipy only), so the bank is copyright-free by construction and needs no
downloads. Each preset is a small parameter set; ``render_fx`` turns it into
stereo PCM of an exact length. Effects are tempo-synced because their length is
a bar or half bar and every time-based parameter (sweep curves, roll hit grids,
pan cycles) is a fraction of that length or a subdivision of its beats.

Design rules shared by all presets
----------------------------------
* No bass: 2nd-order high-pass (zero-phase) at ``hp_hz`` (100–200 Hz) so the cue
  never muddies the kick/bass exchange.
* Gentle top: 2nd-order low-pass (zero-phase) at ``lp_hz`` (12–14 kHz).
* Smooth start: every envelope starts at 0, plus a 25 ms raised-cosine fade-in.
* Clean end: an 8 ms raised-cosine fade ending exactly on the last frame
  (last sample == 0), so a riser stops exactly at the downbeat.
* Tonal content is soft (sines/triangles, band-limited saws with few
  harmonics), uses only roots, fifths and octaves (no thirds, so no major/minor
  clash), and glides at most one octave; ``root_hz`` can retune it to the key.
* Output of ``render_fx`` is normalized to peak 1.0 (pure scaling, no clipping);
  ``place_fx`` sets the playback level against the music it plays over.

Presets with ``anchor == "end"`` finish at the transition point (risers,
sweeps, rolls, swells); ``anchor == "start"`` presets (downlifters) begin at it.
"""
from __future__ import annotations

import zlib
from dataclasses import dataclass, field

import numpy as np
from scipy.signal import butter, istft, sosfiltfilt

N_FFT = 2048
HOP = 512
FADE_IN_S = 0.025
FADE_OUT_S = 0.008
LEVEL_WINDOW_S = 0.4
DEFAULT_LEVEL_DB = -14.0
PEAK_CAP_REL = 0.5          # fx sample peak <= 0.5 x music peak (-6 dB)
SILENT_REF_RMS = 0.1        # -20 dBFS reference when the music ref is silent

CONTEXTS = ("intro_end", "outro_start", "mix_last_bar", "outro_end")


@dataclass(frozen=True, eq=False)
class FxPreset:
    name: str
    family: str
    params: dict
    bright: float            # 0 = dark (top content ~2 kHz) ... 1 = airy (10 kHz+)
    anchor: str = "end"      # "end": ends at the boundary; "start": starts at it
    hp_hz: float = 150.0
    lp_hz: float = 13000.0
    tags: tuple = field(default_factory=tuple)


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #

def _curve(t: np.ndarray, p: float) -> np.ndarray:
    """Progress curve 0..1: p > 1 = slow start / fast end, p < 1 = fast start."""
    return np.clip(t, 0.0, 1.0) ** p


def _exp_rise(t: np.ndarray, k: float) -> np.ndarray:
    t = np.clip(t, 0.0, 1.0)
    return np.expm1(k * t) / np.expm1(k)


def smoothstep(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def _bp(f, fc, bw_oct):
    return np.exp(-0.5 * (np.log2(f / fc) / bw_oct) ** 2)


def _hp(f, fc, order=2, res=1.0):
    m = 1.0 / np.sqrt(1.0 + (fc / f) ** (2 * order))
    if res != 1.0:
        m = m * (1.0 + (res - 1.0) * np.exp(-0.5 * (np.log2(f / fc) / 0.3) ** 2))
    return m


def _lp(f, fc, order=2):
    return 1.0 / np.sqrt(1.0 + (f / fc) ** (2 * order))


def _shaped_noise(frames: int, rate: int, rng: np.random.Generator, mask_fn,
                  pink: bool = False) -> np.ndarray:
    """Stereo (2, frames) Gaussian noise with a time-varying magnitude spectrum.

    Random complex STFT coefficients are multiplied by ``mask_fn(f[:,None],
    t[None,:])`` (t = segment centre / frames, 0..1) and overlap-added with a
    Hann window: a smooth, fully vectorized time-varying filter. The two
    channels are independent noise (fully wide); callers mix them for width."""
    nseg = int(np.ceil(frames / HOP)) + 2
    f = np.fft.rfftfreq(N_FFT, 1.0 / rate)
    f = np.maximum(f, 20.0)
    t = np.clip(np.arange(nseg) * HOP / max(1, frames), 0.0, 1.0)
    mask = mask_fn(f[:, None], t[None, :])
    if pink:
        mask = mask * (f[:, None] / 1000.0) ** -0.5
    z = rng.standard_normal((2, f.size, nseg)) + 1j * rng.standard_normal((2, f.size, nseg))
    _, x = istft(z * mask[None], fs=rate, window="hann", nperseg=N_FFT,
                 noverlap=N_FFT - HOP, input_onesided=True, boundary=True)
    x = np.asarray(x, dtype=np.float64)
    if x.shape[1] < frames:
        x = np.pad(x, ((0, 0), (0, frames - x.shape[1])))
    return x[:, :frames]


def _width(x: np.ndarray, w) -> np.ndarray:
    """Two independent channels -> L/R with stereo width w (0 mono .. 1 wide)."""
    m, s = x[0], x[1]
    w = np.asarray(w, dtype=np.float64)
    g = 1.0 / np.sqrt(1.0 + w * w)
    return np.stack(((m + w * s) * g, (m - w * s) * g))


def _pan(x: np.ndarray, pos) -> np.ndarray:
    """Equal-power balance; pos in -1 (left) .. 1 (right), per sample or scalar."""
    a = (np.asarray(pos, dtype=np.float64) + 1.0) * np.pi / 4
    return np.stack((x[0] * np.cos(a) * np.sqrt(2), x[1] * np.sin(a) * np.sqrt(2)))


def _osc_bank(frames: int, rate: int, freqs: np.ndarray, wave: str, nharm: int,
              lp_hz: float, rng: np.random.Generator, bright=None) -> np.ndarray:
    """Sum of band-limited oscillators. ``freqs`` is (voices, frames) instantaneous
    frequency in Hz. Waves: sine, tri (odd harmonics 1/k^2), saw (1/k). Harmonics
    are rolled off smoothly near ``lp_hz``; ``bright`` (frames,) 0..1 opens the
    harmonic content over time (a soft, filter-like brightening)."""
    freqs = np.atleast_2d(freqs)
    phase = 2 * np.pi * np.cumsum(freqs, axis=1) / rate
    phase += rng.uniform(0, 2 * np.pi, (freqs.shape[0], 1))
    if wave == "sine":
        ks = [1]
    elif wave == "tri":
        ks = list(range(1, 2 * nharm, 2))
    else:
        ks = list(range(1, nharm + 1))
    out = np.zeros(frames)
    r4 = (freqs / lp_hz) ** 4
    # sin(k*phase) by the Chebyshev recurrence: one sin/cos per voice, then
    # multiplies only (keeps a 6-voice saw well under the 0.5 s budget).
    s_prev, s_cur, c2 = np.zeros_like(phase), np.sin(phase), 2.0 * np.cos(phase)
    for k in range(1, ks[-1] + 1):
        if k > 1:
            s_prev, s_cur = s_cur, c2 * s_cur - s_prev
        if k not in ks:
            continue
        a = 1.0 if wave == "sine" else (1.0 / (k * k) if wave == "tri" else 1.0 / k)
        roll = 1.0 / (1.0 + (k ** 4) * r4)
        if bright is not None and k > 1:
            roll = roll * np.exp(-(k - 1) / (0.6 + 6.0 * bright))[None, :]
        out += (a * roll * s_cur).sum(axis=0)
    return out


def _sos(kind: str, hz: float, rate: int, order: int = 2):
    return butter(order, min(hz, 0.45 * rate), kind, fs=rate, output="sos")


def _finish(x: np.ndarray, preset: FxPreset, rate: int) -> np.ndarray:
    """(2, n) -> (n, 2) float32: band-limit, fades, peak 1.0."""
    x = sosfiltfilt(_sos("high", preset.hp_hz, rate), x, axis=1)
    x = sosfiltfilt(_sos("low", preset.lp_hz, rate), x, axis=1)
    n = x.shape[1]
    fi = min(n // 4, max(2, int(round(FADE_IN_S * rate))))
    fo = min(n // 4, max(2, int(round(FADE_OUT_S * rate))))
    x[:, :fi] *= np.sin(0.5 * np.pi * np.arange(fi) / fi) ** 2
    x[:, n - fo:] *= np.cos(0.5 * np.pi * np.arange(1, fo + 1) / fo) ** 2
    x[:, -1] = 0.0
    peak = np.abs(x).max()
    if not np.isfinite(peak) or peak < 1e-12:
        return np.zeros((n, 2), np.float32)
    return (x / peak).T.astype(np.float32)


def _retune(params: dict, root_hz: float | None) -> float:
    root = float(params.get("root", 220.0))
    if root_hz is None or root_hz <= 0:
        return root
    r = root_hz / root
    r = 2.0 ** (np.log2(r) - np.round(np.log2(r)))   # nearest octave: within +-6 semitones
    return root * r


# --------------------------------------------------------------------------- #
# family renderers -> (2, frames) float64, any scale
# --------------------------------------------------------------------------- #

def _noise_sweep(p: dict, frames: int, rate: int, rng, *, u_of_t=None) -> np.ndarray:
    """Band-pass / high-pass / low-pass sweep of white or pink noise."""
    f0, f1 = p["f0"], p["f1"]
    mode = p.get("mode", "bp")
    fp = p.get("fcurve", 1.0)

    def mask(f, t):
        u = _curve(t, fp) if u_of_t is None else u_of_t(t)
        fc = f0 * (f1 / f0) ** u
        if mode == "bp":
            return _bp(f, fc, p.get("bw", 0.7))
        if mode == "hp":
            return _hp(f, fc, p.get("order", 2), p.get("res", 1.0))
        return _lp(f, fc, p.get("order", 2))
    return _shaped_noise(frames, rate, rng, mask, pink=p.get("pink", False))


def _r_uplifter(p, frames, rate, rng, beats, root_hz):
    t = np.arange(frames) / frames
    x = _noise_sweep(p, frames, rate, rng)
    w = p.get("w0", p.get("width", 0.8)) + (p.get("w1", p.get("width", 0.8))
                                            - p.get("w0", p.get("width", 0.8))) * t
    x = _width(x, w)
    return x * _curve(t, p.get("env", 2.5))[None]


def _r_whoosh(p, frames, rate, rng, beats, root_hz):
    t = np.arange(frames) / frames
    x = _noise_sweep(p, frames, rate, rng)
    x = _width(x, p["w0"] + (p["w1"] - p["w0"]) * smoothstep(t))
    if p.get("pan_cycles", 0):
        x = _pan(x, p.get("pan_depth", 0.5) * np.sin(2 * np.pi * p["pan_cycles"] * t))
    pk, a, floor = p.get("peak", 1.0), p.get("env", 2.0), p.get("floor", 0.4)
    env = np.where(t < pk, (t / pk) ** a,
                   1.0 - (1.0 - floor) * smoothstep((t - pk) / max(1e-6, 1.0 - pk)))
    return x * env[None]


def _r_reverse(p, frames, rate, rng, beats, root_hz):
    """Reverse swell: a decaying, darkening reverb-like tail played backwards ->
    exponentially rising level with the spectrum opening towards the end."""
    t = np.arange(frames) / frames
    lp0, lp1 = p["lp0"], p["lp1"]
    lo = p.get("lo", 0.0)

    def mask(f, tt):
        fc = lp0 * (lp1 / lp0) ** _curve(tt, p.get("fcurve", 1.5))
        m = _lp(f, fc, 2)
        if lo:
            m = m * _hp(f, lo, 2)
        return m
    x = _width(_shaped_noise(frames, rate, rng, mask, pink=p.get("pink", True)), 0.9)
    env = _exp_rise(t, p.get("k", 6.0))
    if p.get("ratios"):
        root = _retune(p, root_hz)
        tone = np.zeros((2, frames))
        for ch, sgn in enumerate((1.0, -1.0)):
            fr = np.array([root * r * 2 ** (sgn * p.get("detune", 6) / 1200.0) for r in p["ratios"]])
            fr = np.repeat(fr[:, None], frames, axis=1)
            tone[ch] = _osc_bank(frames, rate, fr, "sine", 1, 9000.0, rng)
        nrm = np.sqrt(np.mean(x ** 2)) / (np.sqrt(np.mean(tone ** 2)) + 1e-12)
        x = p.get("noise_mix", 0.3) * x + tone * nrm
    return x * env[None]


def _tone(p, frames, rate, rng, root_hz, sign=1.0):
    t = np.arange(frames) / frames
    root = _retune(p, root_hz)
    glide = float(np.clip(p.get("glide", 12.0), 0.0, 12.0)) * sign   # octave-limited
    u = _curve(t, p.get("gcurve", 1.5))
    base = root * 2.0 ** (glide * u / 12.0)
    det = p.get("detune", 5.0)
    nv = p.get("voices", 1)
    out = np.zeros((2, frames))
    bright = _curve(t, 1.2) if p.get("wave", "sine") == "saw" else None
    for ch, sgn in enumerate((1.0, -1.0)):
        fr = []
        for r in p.get("ratios", (1.0,)):
            for v in range(nv):
                off = (v - (nv - 1) / 2) * det + sgn * det / 2
                fr.append(base * r * 2 ** (off / 1200.0))
        out[ch] = _osc_bank(frames, rate, np.array(fr), p.get("wave", "sine"),
                            p.get("nharm", 8), 9000.0, rng, bright)
    return out


def _r_tonal(p, frames, rate, rng, beats, root_hz):
    t = np.arange(frames) / frames
    return _tone(p, frames, rate, rng, root_hz) * _curve(t, p.get("env", 2.0))[None]


def _r_combo(p, frames, rate, rng, beats, root_hz):
    t = np.arange(frames) / frames
    n = _width(_noise_sweep(p["noise"], frames, rate, rng), p["noise"].get("width", 0.9))
    s = _tone(p["tone"], frames, rate, rng, root_hz)
    s *= np.sqrt(np.mean(n ** 2)) / (np.sqrt(np.mean(s ** 2)) + 1e-12)
    return (n + p.get("tone_gain", 0.5) * s) * _curve(t, p.get("env", 2.5))[None]


def _r_sucker(p, frames, rate, rng, beats, root_hz):
    """Short sweep that is silent until ``start`` and then 'sucks' up into the
    boundary with an exponential level rise and a fast filter sweep."""
    t = np.arange(frames) / frames
    s0 = p.get("start", 0.4)
    uf = lambda tt: _curve((tt - s0) / (1 - s0), p.get("fcurve", 1.2))  # noqa: E731
    x = _width(_noise_sweep(p, frames, rate, rng, u_of_t=uf), p.get("width", 0.7))
    return x * _exp_rise((t - s0) / (1 - s0), p.get("k", 6.0))[None]


def _hit_times(p: dict, frames: int, beats: float) -> np.ndarray:
    beat = frames / beats
    if "accel" in p:                       # continuous accelerando, hits per beat r0 -> r1
        r0, r1 = p["accel"]
        t = np.arange(frames) / frames
        rate_per_frame = r0 * (r1 / r0) ** t / beat
        ph = np.cumsum(rate_per_frame)
        idx = np.flatnonzero(np.diff(np.floor(ph), prepend=-1) > 0)
        return idx
    hits, s = [], 0.0
    for frac, hpb in p["stages"]:          # stage = (fraction of length, hits per beat)
        nb = frac * beats
        n = int(round(nb * hpb))
        hits.extend(s * beat + np.arange(n) * beat / hpb)
        s += nb
    return np.unique(np.round(np.asarray(hits)).astype(int))


def _r_roll(p, frames, rate, rng, beats, root_hz):
    """Snare-roll-like build: synthesized noise bursts (no samples) on an
    accelerating beat-subdivision grid, filter opening and crescendo."""
    t = np.arange(frames) / frames
    noise = _noise_sweep({"f0": p["f0"], "f1": p["f1"], "bw": p.get("bw", 1.0),
                          "fcurve": 1.0}, frames, rate, rng)
    hits = _hit_times(p, frames, beats)
    hits = hits[(hits >= 0) & (hits < frames - 1)]
    tau = p.get("decay", 0.05) * rate
    L = int(min(frames, 6 * tau))
    k = np.arange(L)
    att = np.minimum(1.0, k / (0.0015 * rate))
    shape = att * np.exp(-k / tau)
    tb = p.get("body_decay", 0.025) * rate
    body_shape = att * np.exp(-k / tb) * np.sin(2 * np.pi * p.get("body_hz", 190.0) * k / rate)
    env = np.zeros((2, frames))
    body = np.zeros((2, frames))
    pan = p.get("pan", 0.15)
    for j, h in enumerate(hits):
        m = min(L, frames - h)
        a = (1.0 + (pan if j % 2 else -pan)) * 0.5
        gl, gr = np.sqrt(2 * (1 - a)), np.sqrt(2 * a)
        for ch, g in ((0, gl), (1, gr)):
            np.maximum(env[ch, h:h + m], g * shape[:m], out=env[ch, h:h + m])
            body[ch, h:h + m] += g * body_shape[:m]
    x = _width(noise, 0.4) * env
    x = x / (np.abs(x).max() + 1e-12) + p.get("body", 0.35) * body
    return x * _curve(t, p.get("cresc", 1.6))[None]


def _r_downlifter(p, frames, rate, rng, beats, root_hz):
    """Falling sweep for just after a drop: short soft attack, then decays."""
    t = np.arange(frames) / frames
    if p.get("tone"):
        x = _tone(p, frames, rate, rng, root_hz, sign=-1.0)
    else:
        x = _width(_noise_sweep(p, frames, rate, rng), p.get("width", 0.9))
    att_n = max(2, int(0.06 * rate))
    att = np.ones(frames)
    att[:att_n] = np.sin(0.5 * np.pi * np.arange(att_n) / att_n) ** 2
    return x * (att * (1.0 - t) ** p.get("env", 2.0))[None]


_RENDER = {
    "uplifter": _r_uplifter, "whoosh": _r_whoosh, "reverse_swell": _r_reverse,
    "tonal_riser": _r_tonal, "combo": _r_combo, "sucker": _r_sucker,
    "roll": _r_roll, "downlifter": _r_downlifter,
}


# --------------------------------------------------------------------------- #
# preset bank
# --------------------------------------------------------------------------- #

def _P(name, family, bright, anchor="end", hp=150.0, lp=13000.0, **params):
    return FxPreset(name, family, params, bright, anchor, hp, lp)


PRESETS: tuple[FxPreset, ...] = (
    # --- uplifters: noise through a rising band-pass / high-pass -------------
    _P("up_white_bp_classic", "uplifter", 0.75, f0=400, f1=9000, bw=0.7, env=2.5, width=1.0),
    _P("up_white_bp_tight", "uplifter", 0.85, lp=14000, f0=600, f1=11000, bw=0.4, fcurve=1.3, env=3.0, width=0.9),
    _P("up_pink_bp_warm", "uplifter", 0.4, lp=12000, pink=True, f0=250, f1=5000, bw=0.9, env=2.0, width=0.8),
    _P("up_white_hp_open", "uplifter", 0.7, mode="hp", f0=200, f1=6000, order=2, res=1.6, fcurve=1.5, env=2.0, width=1.0),
    _P("up_pink_hp_soft", "uplifter", 0.45, lp=12000, mode="hp", pink=True, f0=150, f1=3500, order=2, res=1.3, env=1.6, width=0.8),
    _P("up_white_bp_late", "uplifter", 0.8, f0=300, f1=8000, bw=0.6, fcurve=2.2, env=3.5, width=1.0),
    _P("up_pink_bp_widen", "uplifter", 0.6, pink=True, f0=500, f1=7000, bw=1.2, fcurve=0.8, env=2.0, w0=0.2, w1=1.0),
    _P("up_dark_bp", "uplifter", 0.2, lp=12000, pink=True, f0=180, f1=2500, bw=0.8, env=2.0, width=0.7),
    # --- whooshes: filtered noise with moving stereo width / pan --------------
    _P("whoosh_wide_open", "whoosh", 0.55, pink=True, f0=300, f1=6000, bw=1.0, w0=0.0, w1=1.0),
    _P("whoosh_pass_by", "whoosh", 0.5, f0=800, f1=5000, bw=1.0, w0=0.2, w1=1.0, pan_cycles=1, pan_depth=0.6, peak=0.8),
    _P("whoosh_air", "whoosh", 0.9, lp=14000, hp=400, f0=2000, f1=10000, bw=1.2, w0=0.5, w1=1.0, pan_cycles=2, pan_depth=0.4),
    _P("whoosh_dark_swirl", "whoosh", 0.2, lp=12000, pink=True, f0=200, f1=2000, bw=1.0, w0=0.0, w1=0.9, pan_cycles=2, pan_depth=0.5, peak=0.9),
    _P("whoosh_circle", "whoosh", 0.45, pink=True, f0=500, f1=4000, bw=0.8, w0=1.0, w1=1.0, pan_cycles=4, pan_depth=0.7, env=1.5),
    # --- reverse swells: reversed reverb tails, noise or root/fifth clusters ---
    _P("rev_cymbal", "reverse_swell", 0.9, lp=14000, hp=300, lp0=4000, lp1=13000, lo=2500, pink=False, k=6.0),
    _P("rev_reverb_air", "reverse_swell", 0.6, lp0=1000, lp1=9000, k=5.0),
    _P("rev_dark", "reverse_swell", 0.15, lp=12000, lp0=400, lp1=3000, k=5.0),
    _P("rev_cluster_fifths", "reverse_swell", 0.5, root=220.0, ratios=(1, 1.5, 2, 3, 4), detune=6,
       noise_mix=0.35, lp0=1500, lp1=8000, k=6.0),
    _P("rev_cluster_octaves", "reverse_swell", 0.3, lp=12000, hp=120, root=165.0, ratios=(1, 2, 4, 8),
       detune=4, noise_mix=0.25, lp0=800, lp1=5000, k=5.5),
    # --- tonal risers: soft tones gliding up (<= 1 octave) --------------------
    _P("tone_sine_octave", "tonal_riser", 0.3, root=330.0, ratios=(1.0,), wave="sine", glide=12, gcurve=1.5, env=2.0),
    _P("tone_saw_fifth", "tonal_riser", 0.55, root=220.0, ratios=(1.0, 1.5), wave="saw", nharm=10, glide=12, detune=8, env=2.2),
    _P("tone_tri_chord", "tonal_riser", 0.35, root=196.0, ratios=(1.0, 1.5, 2.0), wave="tri", nharm=6, glide=7, env=2.0),
    _P("tone_supersaw_soft", "tonal_riser", 0.6, root=247.0, ratios=(1.0, 2.0), wave="saw", nharm=8, voices=3,
       detune=15, glide=12, env=2.5),
    _P("tone_sine_stack", "tonal_riser", 0.4, root=220.0, ratios=(1.0, 2.0, 4.0), wave="sine", glide=12, gcurve=1.2, env=1.8),
    # --- combos: noise uplifter + soft tone -----------------------------------
    _P("combo_white_saw", "combo", 0.7, noise=dict(f0=400, f1=9000, bw=0.7, width=1.0),
       tone=dict(root=220.0, ratios=(1.0, 1.5), wave="saw", nharm=8, glide=12, detune=8), tone_gain=0.5),
    _P("combo_pink_sine", "combo", 0.5, noise=dict(pink=True, f0=300, f1=6000, bw=0.9, width=0.9),
       tone=dict(root=330.0, ratios=(1.0, 2.0), wave="sine", glide=12), tone_gain=0.6),
    _P("combo_hp_tri", "combo", 0.65, noise=dict(mode="hp", f0=200, f1=6000, res=1.4, fcurve=1.4, width=1.0),
       tone=dict(root=196.0, ratios=(1.0, 1.5, 2.0), wave="tri", nharm=5, glide=7), tone_gain=0.4),
    _P("combo_dark", "combo", 0.25, lp=12000, noise=dict(pink=True, f0=180, f1=2500, bw=0.8, width=0.7),
       tone=dict(root=165.0, ratios=(1.0, 2.0), wave="sine", glide=12), tone_gain=0.5, env=2.0),
    # --- suckers: short half-bar sweeps into the boundary ---------------------
    _P("suck_quick_hp", "sucker", 0.75, mode="hp", f0=500, f1=8000, res=1.5, start=0.35, k=6.0),
    _P("suck_bp_zip", "sucker", 0.9, lp=14000, f0=1000, f1=12000, bw=0.5, start=0.5, k=5.0),
    _P("suck_dark", "sucker", 0.2, lp=12000, pink=True, f0=300, f1=3000, bw=0.8, start=0.3, k=5.0),
    _P("suck_reverse_air", "sucker", 0.6, mode="lp", f0=800, f1=11000, start=0.25, k=8.0, width=0.9),
    # --- rolls: synthesized snare-like bursts, accelerating -------------------
    _P("roll_snare_build", "roll", 0.55, f0=1800, f1=5000, stages=((0.5, 2), (0.25, 4), (0.25, 8)),
       decay=0.06, body_hz=190.0),
    _P("roll_16th_steady", "roll", 0.5, f0=2000, f1=4000, stages=((0.75, 4), (0.25, 8)), decay=0.045, body_hz=200.0),
    _P("roll_soft_brush", "roll", 0.75, hp=400, f0=3000, f1=7000, stages=((0.5, 4), (0.5, 8)), decay=0.03,
       body=0.0, pan=0.3),
    _P("roll_accel_smooth", "roll", 0.55, f0=1500, f1=5000, accel=(1.0, 8.0), decay=0.05, body_hz=185.0),
    _P("roll_dark_tom", "roll", 0.2, lp=12000, hp=100, f0=500, f1=1800, stages=((0.5, 2), (0.5, 4)), decay=0.07,
       body_hz=120.0, body=0.5, body_decay=0.05),
    # --- downlifters (anchor = start: play from the downbeat after a drop) ----
    _P("down_white_bp", "downlifter", 0.75, anchor="start", f0=9000, f1=300, bw=0.7, fcurve=0.7, env=2.0),
    _P("down_pink_lp_close", "downlifter", 0.5, anchor="start", mode="lp", pink=True, f0=8000, f1=400,
       fcurve=0.6, env=1.6),
    _P("down_tone_drop", "downlifter", 0.3, anchor="start", tone=True, root=440.0, ratios=(1.0, 2.0),
       wave="sine", glide=12, gcurve=0.6, env=2.2),
    _P("down_dark_sweep", "downlifter", 0.2, anchor="start", lp=12000, hp=120, pink=True, f0=2000, f1=150,
       bw=0.9, fcurve=0.8, env=1.8),
)

PRESET_BY_NAME = {p.name: p for p in PRESETS}
FAMILIES = tuple(dict.fromkeys(p.family for p in PRESETS))


# --------------------------------------------------------------------------- #
# public API
# --------------------------------------------------------------------------- #

def render_fx(preset: FxPreset | str, frames: int, rate: int, seed: int = 0, *,
              beats: float = 4.0, root_hz: float | None = None) -> np.ndarray:
    """Render ``preset`` to exactly ``frames`` stereo frames, float32, peak 1.0.

    ``beats`` = how many beats ``frames`` spans (4 for a 4/4 bar, 2 for a half
    bar); only rolls use it (hit grid = beat subdivisions). ``root_hz`` retunes
    tonal presets to the nearest octave of that pitch (e.g. the song's key)."""
    if isinstance(preset, str):
        preset = PRESET_BY_NAME[preset]
    frames = int(frames)
    if frames <= 0:
        return np.zeros((0, 2), np.float32)
    rng = np.random.default_rng([int(seed) & 0xFFFFFFFF, zlib.crc32(preset.name.encode())])
    x = _RENDER[preset.family](preset.params, frames, rate, rng, float(beats), root_hz)
    return _finish(np.nan_to_num(np.asarray(x, dtype=np.float64)), preset, rate)


def _rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(x, dtype=np.float64)))) if x.size else 0.0


def loudest_window_rms(x: np.ndarray, rate: int, win_s: float = LEVEL_WINDOW_S) -> float:
    """RMS (over both channels) of the loudest ``win_s`` window of ``x``."""
    ms = np.square(np.asarray(x, dtype=np.float64))
    ms = ms.mean(axis=1) if ms.ndim == 2 else ms
    if ms.size == 0:
        return 0.0
    w = int(min(ms.size, max(1, round(win_s * rate))))
    cs = np.concatenate(([0.0], np.cumsum(ms)))
    return float(np.sqrt(max(0.0, ((cs[w:] - cs[:-w]) / w).max())))


def place_fx(fx: np.ndarray, music_ref: np.ndarray, rate: int,
             level_db: float = DEFAULT_LEVEL_DB) -> np.ndarray:
    """Scale ``fx`` for playback over ``music_ref`` (the music it plays over).

    Level rule: the effect's loudest 400 ms window RMS sits ``level_db`` (default
    -14 dB) below the RMS of ``music_ref``; its sample peak never exceeds 0.5 x
    (-6 dB) the music's sample peak (the cap wins when they disagree).

    Why: a cue only has to be *noticed*, not heard on top of the song. These
    effects live mostly above 2 kHz, where a mix has far less energy than in the
    bass and mids, so at -14 dB re the full-band music RMS they are clearly
    audible in their own band while the music stays in front. Measuring the
    loudest 400 ms window (not the average) pins the climax of a riser, which is
    the part the ear compares with the music. The peak cap keeps the summed
    mix's peak within +3.5 dB of the music's own in the worst case (typically
    < 1 dB, as peaks rarely coincide), so the effect never drives the master
    gain / true-peak ceiling and never sounds like a level jump. A silent
    ``music_ref`` is treated as -20 dBFS RMS with peak 1.0 (auditioning)."""
    fx = np.asarray(fx, dtype=np.float64)
    ref = np.asarray(music_ref, dtype=np.float64)
    ref_rms, ref_peak = _rms(ref), (float(np.abs(ref).max()) if ref.size else 0.0)
    if ref_rms < 1e-6:
        ref_rms, ref_peak = SILENT_REF_RMS, 1.0
    fx_rms, fx_peak = loudest_window_rms(fx, rate), float(np.abs(fx).max()) if fx.size else 0.0
    if fx_rms < 1e-12 or fx_peak < 1e-12:
        return np.zeros_like(fx, dtype=np.float32)
    g = ref_rms * 10.0 ** (level_db / 20.0) / fx_rms
    g = min(g, PEAK_CAP_REL * ref_peak / fx_peak)
    return (fx * g).astype(np.float32)


# Families suited to each transition context, with relative weights.
CONTEXT_FAMILIES = {
    "intro_end":    {"sucker": 3.0, "roll": 3.0, "uplifter": 1.0, "whoosh": 1.0},
    "outro_start":  {"whoosh": 3.0, "uplifter": 2.0, "reverse_swell": 2.0, "combo": 1.0},
    "mix_last_bar": {"uplifter": 3.0, "whoosh": 3.0, "combo": 2.0, "tonal_riser": 1.0},
    "outro_end":    {"reverse_swell": 3.0, "downlifter": 2.0},
}
DARK_CENTROID_HZ = 1500.0     # below: only dark presets (bright <= 0.5)
MID_CENTROID_HZ = 2500.0      # below: no very airy presets (bright <= 0.8)


def choose_fx(context: str, seed: int, *, brightness: float | None = None) -> FxPreset:
    """Deterministically pick a preset for ``context`` (one of ``CONTEXTS``).

    Same (context, seed, brightness) -> same preset; different seeds spread over
    the context's families. ``brightness`` = the song's spectral centroid in Hz:
    dark songs (< 1.5 kHz) get only dark presets, mid songs (< 2.5 kHz) no airy
    ones, so the cue sits in the song's own tonal world."""
    if context not in CONTEXT_FAMILIES:
        raise ValueError(f"unknown fx context {context!r}; expected one of {CONTEXTS}")
    fam_w = CONTEXT_FAMILIES[context]
    limit = 1.0
    if brightness is not None and np.isfinite(brightness):
        limit = 0.5 if brightness < DARK_CENTROID_HZ else 0.8 if brightness < MID_CENTROID_HZ else 1.0
    pool = [p for p in PRESETS if p.family in fam_w]
    cands = [p for p in pool if p.bright <= limit] or sorted(pool, key=lambda p: p.bright)[:3]
    counts: dict[str, int] = {}
    for p in cands:
        counts[p.family] = counts.get(p.family, 0) + 1
    w = np.array([fam_w[p.family] / counts[p.family] for p in cands])
    rng = np.random.default_rng([int(seed) & 0xFFFFFFFF, zlib.crc32(context.encode())])
    return cands[int(rng.choice(len(cands), p=w / w.sum()))]


DEFAULT_HALF_BAR = {"intro_end": True, "outro_start": False, "mix_last_bar": False, "outro_end": False}


def sweep_for(context: str, bar_frames: int, rate: int, music_ref: np.ndarray, seed: int,
              half_bar: bool | None = None, *, brightness: float | None = None,
              beats_per_bar: int = 4, level_db: float = DEFAULT_LEVEL_DB,
              root_hz: float | None = None) -> tuple[np.ndarray, FxPreset]:
    """Pick, render and level one transition cue.

    Length = half a bar (default for ``intro_end``) or a whole bar (default for
    the others). Returns ``(pcm (n, 2) float32, preset)``; mix ``pcm`` so it
    *ends* at the boundary when ``preset.anchor == "end"`` and *starts* at it
    when ``"start"`` (downlifters). ``music_ref`` = the music under the cue."""
    half = DEFAULT_HALF_BAR[context] if half_bar is None else bool(half_bar)
    frames = int(bar_frames) // 2 if half else int(bar_frames)
    beats = beats_per_bar / 2 if half else float(beats_per_bar)
    preset = choose_fx(context, seed, brightness=brightness)
    fx = render_fx(preset, frames, rate, seed, beats=beats, root_hz=root_hz)
    return place_fx(fx, music_ref, rate, level_db), preset
