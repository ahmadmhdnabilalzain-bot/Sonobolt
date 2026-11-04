"""Shared pieces of the ears: findings, the rendered-mix context, timeline maths, DSP.

A *finding* is one problem a critic hears: when (output seconds), how bad
(severity 0..1: how bad it is *if* the measurement is right), how much the
measurement can be trusted (``confidence`` 0..1, ``CONFIDENCE``), the numbers
behind it (``evidence``), a plain-language producer note and a
machine-actionable ``fix`` (see ``revise.py``). Score, verdict and the revise
plan use ``severity x confidence`` (``effective_severity``).

``MixContext`` loads what ``mix.render`` leaves in an output directory:
``mix.wav`` (or ``mix.mp3``), ``mix_report.json``, ``deck_envelopes.npz``,
``vocal_tracks.npy`` (short mixes) and, when present, ``deck_tracks.npy``
(n_decks x frames, mono, output-aligned, at the render rate) -- the optional
per-deck signal that makes the beat critic exact instead of mix-only.

The output timeline (global bar bounds in seconds) is not stored by the
renderer; ``Timeline`` rebuilds it from ``tempo_per_global_bar`` and pins it
to the exact anchors in ``events`` (deck entries, overlap starts and exits),
so bars inside overlaps -- all rendered at one meet tempo -- are exact and
native bars are off by at most the source grid's irregularity.
If the report carries ``bar_bounds_s`` it is used as is.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
from scipy.signal import butter, resample_poly, sosfilt, sosfiltfilt

SR = 22050                 # analysis rate for most critics
ENV_RATE = 1000            # attack-envelope rate (1 ms resolution)


# --------------------------------------------------------------------------- findings
# Measurement reliability per finding code (default; critics override it where the
# measurement itself reports its quality). Basis: exact quantities from the render
# (plan, report, per-deck envelopes, true peak) 1.0; separated-stem / per-deck
# signals 0.8 (stem bleed); loudness from the finished mix 0.9 (window placement);
# ASR word timing 0.6 (+-50 ms, label errors); fill SNR by subtracting repeating bars
# 0.8 (0.6 when the bars disagree; calibrated on set28c); mix-only estimates that
# fold the music (low-mid band power, onset phase) 0.6; the kick-band
# accent pattern (4 bars, one band of the mix) 0.4; the donor-bar bleed *risk* (not
# measured in the bed) 0.5; the learned model (not trained on DJ mixes) 0.3.
CONFIDENCE: dict[str, float] = {
    "flam": 0.7, "tempo_step": 1.0, "song_tempo_change": 1.0, "tempo_change_in_overlap": 1.0, "beat_slip": 0.6,
    "entry_off_the_one": 0.6, "beat_jump_at_cut": 0.6, "downbeat_displaced": 0.4,
    "first_word_late": 0.6, "pickup_cut": 0.6, "chopped_word": 0.8, "outgoing_word_cut_for_pickup": 0.8,
    "click_at_join": 0.9, "click": 0.8,
    "double_bass": 1.0, "double_vocal": 0.8, "key_clash": 0.6, "lowmid_mud": 0.6,
    "seam_level_step": 0.9, "overlap_bulge": 0.8, "overlap_dip": 0.8, "incoming_buried": 1.0,
    "join_energy_drop": 0.6, "song_loudness": 0.9, "true_peak_over": 1.0, "true_peak_over_mp3": 1.0,
    "limiter_squash": 1.0, "mix_too_quiet": 1.0, "low_plr": 1.0, "dead_air": 1.0, "level_hole": 0.7,
    "energy_drop": 0.8,
    "bridge_tempo_off": 0.8, "bridge_balance": 0.5, "bridge_drop_level": 0.9,
    "fx_inaudible": 0.8, "fx_barely_audible": 0.8, "fx_dominant": 0.8, "fx_tail_spill": 0.8,
    "intro_vocal_early": 0.8, "intro_vocal_bleed": 0.5, "intro_loop_click": 0.8, "intro_loop_seam": 0.7,
    "intro_level_mismatch": 0.7, "learned_ce_drop": 0.3, "learned_pq_drop": 0.3,
    # phrase_start: lyric alignment (set per finding from the line's match source)
    "enters_mid_section": 0.6, "chorus_copy_incomplete": 0.6, "incoming_vocal_in_overlap": 0.6,
    "outgoing_into_next_section": 0.6, "overlap_over_chorus": 0.6,
}


def prominence_confidence(*proms, lo: float = 0.4) -> float:
    """Confidence of a beat-folded onset phase from its peak prominence (peak / mean of
    the folded profile): PROM_MIN (2.5, the acceptance floor) -> ``lo``, 2x that -> 1."""
    p = min(proms) if proms else 0.0
    return float(np.clip(lo + (1.0 - lo) * (p - 2.5) / 2.5, lo, 1.0))


@dataclass
class Finding:
    critic: str                       # beats | phrase | clash | levels | fx | intro | phrase_start | learned
    code: str                         # stable machine code, e.g. "flam", "double_bass"
    time_s: float | None              # output seconds (None: whole mix)
    severity: float                   # 0 (cosmetic) .. 1 (unacceptable)
    title: str
    note: str                         # the producer's note, plain language
    evidence: dict = field(default_factory=dict)
    fix: dict = field(default_factory=dict)      # revise hook (see revise.py)
    where: dict = field(default_factory=dict)    # seam / deck / join identifiers
    confidence: float | None = None              # measurement reliability 0..1 (None: CONFIDENCE[code])

    def __post_init__(self):
        if self.confidence is None:
            self.confidence = CONFIDENCE.get(self.code, 1.0)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["severity"] = round(float(np.clip(self.severity, 0.0, 1.0)), 3)
        d["confidence"] = round(float(np.clip(self.confidence, 0.0, 1.0)), 3)
        d["effective_severity"] = round(d["severity"] * d["confidence"], 3)
        if self.time_s is not None:
            d["time_s"] = round(float(self.time_s), 3)
            d["timestamp"] = mmss(self.time_s)
        d["evidence"] = _py(self.evidence)
        d["fix"] = _py(self.fix)
        d["where"] = _py(self.where)
        return d


def mmss(t: float | None) -> str:
    if t is None:
        return "-"
    t = max(0.0, float(t))
    return f"{int(t // 60)}:{t % 60:05.2f}"


def _py(x):
    if isinstance(x, dict):
        return {str(k): _py(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_py(v) for v in x]
    if isinstance(x, (np.floating, float)):
        v = float(x)
        return None if not np.isfinite(v) else round(v, 4)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, np.ndarray):
        return _py(x.tolist())
    return x


def ramp(value: float, lo: float, hi: float, s_lo: float = 0.2, s_hi: float = 1.0) -> float:
    """Severity that grows linearly from ``s_lo`` at ``lo`` to ``s_hi`` at ``hi``."""
    if value < lo:
        return 0.0
    if hi <= lo:
        return s_hi
    return float(np.clip(s_lo + (s_hi - s_lo) * (value - lo) / (hi - lo), s_lo, s_hi))


# --------------------------------------------------------------------------- DSP
def db(p: float | np.ndarray, floor: float = 1e-12):
    return 10.0 * np.log10(np.maximum(p, floor))


def to_mono(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float32)
    return x.mean(axis=1) if x.ndim == 2 else x


def resample(x: np.ndarray, rate: int, target: int) -> np.ndarray:
    if rate == target:
        return np.asarray(x, np.float32)
    g = int(np.gcd(int(rate), int(target)))
    return resample_poly(np.asarray(x, np.float32), target // g, rate // g, axis=0).astype(np.float32)


def band_sos(rate: int, lo: float | None, hi: float | None, order: int = 4):
    """The Butterworth sections ``band`` uses (None: no filtering)."""
    nyq = 0.5 * rate
    if lo and hi and hi < nyq * 0.98:
        return butter(order, [lo, hi], "bandpass", fs=rate, output="sos")
    if lo:
        return butter(order, lo, "highpass", fs=rate, output="sos")
    if hi:
        return butter(order, min(hi, nyq * 0.98), "lowpass", fs=rate, output="sos")
    return None


def band(x: np.ndarray, rate: int, lo: float | None, hi: float | None, order: int = 4,
         zero_phase: bool = False) -> np.ndarray:
    sos = band_sos(rate, lo, hi, order)
    if sos is None:
        return np.asarray(x, np.float64)
    f = sosfiltfilt if zero_phase else sosfilt
    return f(sos, np.asarray(x, np.float64), axis=0)


def power_env(x: np.ndarray, rate: int, win_s: float, hop_s: float | None = None) -> np.ndarray:
    """Mean-square envelope in windows of ``win_s`` every ``hop_s`` (default = win)."""
    x = np.asarray(x, np.float64)
    if x.ndim == 2:
        x = x.mean(axis=1)
    w = max(1, int(round(win_s * rate)))
    h = max(1, int(round((hop_s or win_s) * rate)))
    c = np.concatenate(([0.0], np.cumsum(x * x)))
    starts = np.arange(0, max(1, len(x) - w + 1), h)
    return (c[np.minimum(starts + w, len(x))] - c[starts]) / w


def attack_env(x: np.ndarray, rate: int, lo: float = 150.0, hi: float = 9000.0,
               smooth_s: float = 0.002) -> np.ndarray:
    """Onset ("attack") strength at 1 ms resolution: band-passed power, smoothed,
    log-compressed, differentiated and half-wave rectified. Precise enough to see
    two hits 8 ms apart (an STFT flux with a 46 ms window would merge them)."""
    y = band(to_mono(x), rate, lo, hi)
    hop = rate / ENV_RATE
    n = int(len(y) / hop)
    if n < 4:
        return np.zeros(max(n, 0))
    e = y * y
    k = max(1, int(round(smooth_s * rate)))
    c = np.concatenate(([0.0], np.cumsum(e)))
    idx = (np.arange(n) * hop).astype(np.int64)
    p = (c[np.minimum(idx + k, len(e))] - c[idx]) / k
    ref = np.percentile(p, 99) + 1e-12
    lg = np.log10(p / ref + 1e-4)
    d = np.diff(lg, prepend=lg[0])
    return np.maximum(d, 0.0)


def fold(env: np.ndarray, times_s, half_s: float = 0.08, rate: int = ENV_RATE) -> np.ndarray:
    """Average ``env`` around each time in ``times_s`` over [-half_s, +half_s]."""
    h = int(round(half_s * rate))
    acc, n = np.zeros(2 * h + 1), 0
    for t in times_s:
        c = int(round(t * rate))
        if c - h < 0 or c + h + 1 > len(env):
            continue
        acc += env[c - h:c + h + 1]
        n += 1
    return acc / max(n, 1)


def smooth(x: np.ndarray, k: int) -> np.ndarray:
    if k <= 1:
        return x
    w = np.hanning(k + 2)[1:-1]
    return np.convolve(x, w / w.sum(), mode="same")


def peaks_of(profile: np.ndarray, min_sep: int = 6, k: int = 2):
    """Up to ``k`` strongest local maxima (index, value), at least ``min_sep`` apart."""
    p = profile.copy()
    out = []
    for _ in range(k):
        i = int(np.argmax(p))
        v = float(p[i])
        if v <= 0:
            break
        out.append((i, v))
        p[max(0, i - min_sep):i + min_sep + 1] = -np.inf
    return out


_K_FILTERS: dict = {}


def k_filters(rate: int) -> list[tuple]:
    """BS.1770 K-weighting as (b, a, gain) stages (pyloudnorm's high shelf + high pass)."""
    import pyloudnorm
    if rate not in _K_FILTERS:
        _K_FILTERS[rate] = [(f.b, f.a, f.passband_gain) for f in pyloudnorm.Meter(rate)._filters.values()]
    return _K_FILTERS[rate]


def k_weight(x: np.ndarray, rate: int, zi: list | None = None):
    """BS.1770 K-weighting along time (axis 0; per channel for (frames, ch) input).

    With ``zi`` (a list of per-stage filter states, ``None`` entries = zero state)
    the states are updated in place, so a signal can be weighted chunk by chunk.

    Until Nov 2026 this applied pyloudnorm's ``apply_filter`` to (frames, 2)
    arrays, which filters along the *last* axis -- across the two channels of
    each frame, not along time -- so the short-term curve was close to
    unweighted. Fixed here; integrated loudness (pyloudnorm per channel) was
    always right."""
    from scipy.signal import lfilter
    y = np.asarray(x, np.float64)
    for k, (b, a, g) in enumerate(k_filters(rate)):
        if zi is None:
            y = g * lfilter(b, a, y, axis=0)
        else:
            if zi[k] is None:
                zi[k] = np.zeros((max(len(a), len(b)) - 1,) + y.shape[1:])
            out, zi[k] = lfilter(b, a, y, axis=0, zi=zi[k])
            y = g * out
    return y


def short_term_lufs(x: np.ndarray, rate: int, win_s: float = 3.0, hop_s: float = 0.25):
    """EBU R128 short-term loudness (3 s, ungated, K-weighted along time) every ``hop_s``; returns
    (centre times, LUFS). Stereo: channel sum of mean squares (G=1)."""
    x = np.asarray(x, np.float64)
    if x.ndim == 1:
        x = x[:, None]
    y = k_weight(x, rate)
    w, h = int(win_s * rate), int(hop_s * rate)
    c = np.vstack((np.zeros((1, y.shape[1])), np.cumsum(y * y, axis=0)))
    starts = np.arange(0, max(1, len(y) - w + 1), h)
    ms = ((c[np.minimum(starts + w, len(y))] - c[starts]) / w).sum(axis=1)
    if x.shape[1] == 1:
        ms = ms * 2            # mono heard on two speakers
    return (starts + w / 2) / rate, -0.691 + db(ms)


def chroma(x: np.ndarray, rate: int) -> np.ndarray:
    """12-bin pitch-class energy (harmonic band 80 Hz - 5 kHz), sum-normalised."""
    import librosa
    y = to_mono(x)
    if len(y) < 2048:
        return np.zeros(12)
    c = librosa.feature.chroma_stft(y=y.astype(np.float32), sr=rate, n_fft=4096, hop_length=2048,
                                    tuning=0.0)
    v = c.sum(axis=1)
    return v / (v.sum() + 1e-12)


_MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
_CAMELOT_MAJ = {0: "8B", 7: "9B", 2: "10B", 9: "11B", 4: "12B", 11: "1B", 6: "2B", 1: "3B",
                8: "4B", 3: "5B", 10: "6B", 5: "7B"}
_CAMELOT_MIN = {9: "8A", 4: "9A", 11: "10A", 6: "11A", 1: "12A", 8: "1A", 3: "2A", 10: "3A",
                5: "4A", 0: "5A", 7: "6A", 2: "7A"}


def key_of(ch: np.ndarray) -> dict:
    """Krumhansl-Schmuckler key estimate from a chroma vector."""
    best = None
    for mode, prof in (("major", _MAJ), ("minor", _MIN)):
        for r in range(12):
            c = float(np.corrcoef(np.roll(prof, r), ch)[0, 1]) if ch.std() > 0 else 0.0
            if best is None or c > best[0]:
                best = (c, r, mode)
    c, r, mode = best
    cam = (_CAMELOT_MAJ if mode == "major" else _CAMELOT_MIN)[r]
    return {"key": f"{NOTES[r]} {mode}", "camelot": cam, "fit": round(c, 3)}


def camelot_distance(a: str, b: str) -> int:
    na, la, nb, lb = int(a[:-1]), a[-1], int(b[:-1]), b[-1]
    d = min((na - nb) % 12, (nb - na) % 12)
    return d + (0 if la == lb else 1)


# interval dissonance (roughness ranks; 0 = unison/octave, 1 = minor 2nd / major 7th)
_DISS = np.array([0.0, 1.0, 0.55, 0.25, 0.2, 0.1, 0.75, 0.05, 0.25, 0.2, 0.5, 0.9])


def cross_dissonance(a: np.ndarray, b: np.ndarray) -> float:
    """Expected interval dissonance between two chroma distributions (0..1)."""
    m = np.zeros((12, 12))
    for i in range(12):
        m[i] = np.roll(_DISS, i)
    return float(a @ m @ b) / (float(a.sum() * b.sum()) + 1e-12)


# --------------------------------------------------------------------------- timeline
INTRO_BARS = 8     # every prepared deck starts with an 8-bar intro (mix.INTRO_BARS)


def _bars_per_native_bar(enter: dict, track: dict) -> tuple[int, int]:
    """(intro, body) output bars per native prepared bar: the enter event's
    ``bars_per_native_bar`` (int, [intro, body] or {intro, body}) or the track's
    ``tempo_frame`` (half/double-time blend), else (1, 1)."""
    v = enter.get("bars_per_native_bar")
    if isinstance(v, (int, float)):
        return int(v), int(v)
    if isinstance(v, (list, tuple)) and len(v) == 2:
        return int(v[0]), int(v[1])
    if isinstance(v, dict):
        return int(v.get("intro", v.get("intro_bars_per_native_bar", 1))), \
            int(v.get("body", v.get("body_bars_per_native_bar", 1)))
    tf = track.get("tempo_frame") or {}
    return int(tf.get("intro_bars_per_native_bar", 1)), int(tf.get("body_bars_per_native_bar", 1))


def _output_of(k: float, si: int, sb: int) -> float:
    """Output (re-barred) prepared bar of native prepared bar ``k``."""
    return k * si if k <= INTRO_BARS else INTRO_BARS * si + (k - INTRO_BARS) * sb


def _native_of(K: float, si: int, sb: int) -> float:
    return K / si if K <= INTRO_BARS * si else INTRO_BARS + (K - INTRO_BARS * si) / sb


class Timeline:
    """Global output bars, seams (overlaps), deck spans and joins of a rendered mix."""

    def __init__(self, report: dict, duration_s: float):
        self.report = report
        self.duration = float(duration_s)
        ev = report.get("events", [])
        enters = sorted((e for e in ev if e.get("event") == "enter"), key=lambda e: e["output_s"])
        exits = {e["deck"]: e for e in ev if e.get("event") == "exit_after_chorus2"}
        tracks = {t.get("name"): t for t in report.get("tracks", []) or []}
        tempo = np.asarray(report.get("tempo_per_global_bar") or [], float)
        self.decks = []
        for i, e in enumerate(enters):
            t = tracks.get(e["deck"], {})
            si, sb = _bars_per_native_bar(e, t)
            first = int(e.get("first_prepared_bar", 0))
            fn = e.get("first_native_prepared_bar")
            self.decks.append({"index": i, "name": e["deck"], "enter_s": float(e["output_s"]),
                               "global_bar": int(e.get("global_bar", 0)),
                               "first_prepared_bar": first,
                               "first_native_prepared_bar": (float(fn) if fn is not None
                                                             else _native_of(first, si, sb)),
                               "bars_per_native_bar": (si, sb),
                               "exit": exits.get(e["deck"]), "track": t,
                               "bpm": float(t.get("bpm") or 0.0) or None,
                               "bpm_in": t.get("bpm_in"), "bpm_out": t.get("bpm_out"),
                               "beats_per_bar": int(t.get("beats_per_bar") or 4)})
        self.bpb = self.decks[0]["beats_per_bar"] if self.decks else 4
        if tempo.size == 0:
            bpm = (self.decks[0]["bpm"] if self.decks and self.decks[0]["bpm"] else 120.0)
            tempo = np.full(int(self.duration / (60 * self.bpb / bpm)) + 1, bpm)
        self.tempo = tempo
        if report.get("bar_bounds_s"):
            self.bounds = np.asarray(report["bar_bounds_s"], float)
        else:
            self.bounds = self._rebuild(tempo)
        self.seams = []
        for i, d in enumerate(self.decks[:-1]):
            x, nxt = d["exit"], self.decks[i + 1]
            if not x:
                continue
            g_in = nxt["global_bar"]
            ov = int(round((x["output_s"] - x["overlap_start_s"]) /
                           max(1e-6, self.bar_len(g_in))))
            bridge_bars = 0
            if x.get("transition") == "bridge":     # no song overlaps a bridge: its bars sit before g_in
                row = next((b for b in report.get("bridges") or []
                            if b.get("from") == d["name"] and b.get("to") == nxt["name"]), {})
                bridge_bars, ov = int(row.get("bars") or ov), 0
            self.seams.append({"index": len(self.seams), "out": d["name"], "in": nxt["name"],
                               "out_index": i, "in_index": i + 1,
                               "overlap_start_s": float(x["overlap_start_s"]),
                               "handover_s": float(x["output_s"]), "overlap_bars": ov,
                               "global_bar": g_in, "bridge_bars": bridge_bars})
        for i, d in enumerate(self.decks):
            d["end_s"] = float(d["exit"]["output_s"]) if d["exit"] else self.duration
            prev = self.seams_in(i)
            nxt = self.seams_out(i)
            d["solo_s"] = (prev["handover_s"] if prev else d["enter_s"],
                           nxt["overlap_start_s"] if nxt else d["end_s"])
        self.joins = self._joins()

    # ---- bars
    def _rebuild(self, tempo: np.ndarray) -> np.ndarray:
        L = 60.0 * self.bpb / np.maximum(tempo, 1e-6)
        anchors = {0: 0.0}
        for i, d in enumerate(self.decks):
            anchors[d["global_bar"]] = d["enter_s"]
            x = d["exit"]
            if x and i + 1 < len(self.decks):
                g_in = self.decks[i + 1]["global_bar"]
                anchors[g_in] = float(x["overlap_start_s"])
                ov = int(round((x["output_s"] - x["overlap_start_s"]) / L[min(g_in, len(L) - 1)]))
                anchors[g_in + ov] = float(x["output_s"])
        b = np.concatenate(([0.0], np.cumsum(L)))
        keys = sorted(k for k in anchors if k < len(b))
        out = b.copy()
        for ka, kb in zip(keys, keys[1:]):
            ta, tb = anchors[ka], anchors[kb]
            seg = b[ka:kb + 1] - b[ka]
            out[ka:kb + 1] = ta + seg * ((tb - ta) / max(seg[-1], 1e-9))
        last = keys[-1]
        out[last:] = anchors[last] + (b[last:] - b[last])
        return out

    def bar_time(self, g: float) -> float:
        """Output seconds of (fractional) global bar ``g``."""
        n = len(self.bounds) - 1
        g = float(np.clip(g, 0, n))
        k = min(int(g), n - 1)
        return float(self.bounds[k] + (g - k) * (self.bounds[k + 1] - self.bounds[k]))

    def bar_len(self, g: int) -> float:
        g = int(np.clip(g, 0, len(self.bounds) - 2))
        return float(self.bounds[g + 1] - self.bounds[g])

    def bar_at(self, t: float) -> float:
        """Fractional global bar at output time ``t``."""
        k = int(np.clip(np.searchsorted(self.bounds, t, side="right") - 1, 0, len(self.bounds) - 2))
        return k + (t - self.bounds[k]) / max(1e-9, self.bounds[k + 1] - self.bounds[k])

    def beats_between(self, t0: float, t1: float) -> list[float]:
        g0, g1 = self.bar_at(t0), self.bar_at(t1)
        out = []
        for g in range(int(np.floor(g0)), int(np.ceil(g1)) + 1):
            for b in range(self.bpb):
                t = self.bar_time(g + b / self.bpb)
                if t0 <= t < t1:
                    out.append(t)
        return out

    def downbeats_between(self, t0: float, t1: float) -> list[float]:
        return [self.bar_time(g) for g in range(int(np.ceil(self.bar_at(t0) - 1e-6)),
                                                int(np.floor(self.bar_at(t1))) + 1)
                if t0 - 1e-6 <= self.bar_time(g) <= t1]

    def beat_s(self, t: float) -> float:
        return self.bar_len(int(self.bar_at(t))) / self.bpb

    # ---- structure
    def seams_in(self, deck_index: int):
        return next((s for s in self.seams if s["in_index"] == deck_index), None)

    def seams_out(self, deck_index: int):
        return next((s for s in self.seams if s["out_index"] == deck_index), None)

    def prepared_bar_time(self, deck_index: int, k: float) -> float:
        """Output seconds of *native* prepared bar ``k`` of a deck (DJ-edit segments, cue,
        outro cut are native bars; a half/double-time deck plays each as
        ``bars_per_native_bar`` output bars)."""
        d = self.decks[deck_index]
        si, sb = d.get("bars_per_native_bar", (1, 1))
        return self.bar_time(d["global_bar"] + _output_of(k, si, sb) - d["first_prepared_bar"])

    def native_bar_at(self, deck_index: int, t: float) -> float:
        """Native prepared bar (fractional) of a deck playing at output time ``t``."""
        d = self.decks[deck_index]
        si, sb = d.get("bars_per_native_bar", (1, 1))
        return _native_of(self.bar_at(t) - d["global_bar"] + d["first_prepared_bar"], si, sb)

    def native_bar_scale(self, deck_index: int, k: float) -> int:
        """Output bars per native bar at native prepared bar ``k`` (1, or 2 for a slow
        song played in a fast frame)."""
        si, sb = self.decks[deck_index].get("bars_per_native_bar", (1, 1))
        return si if k < INTRO_BARS else sb

    def prepared_s_to_out(self, deck_index: int, t_prep: float) -> float | None:
        """Prepared-deck seconds -> output seconds, through the DJ-edit segment table."""
        d = self.decks[deck_index]
        segs = ((d["track"].get("djedit") or {}).get("plan") or {}).get("segments") or []
        for s in segs:
            a, b = s.get("out_start_s"), s.get("out_end_s")
            if a is None or b is None:
                continue
            if a - 1e-6 <= t_prep <= b + 1e-6 and b > a:
                k = s["out_start_bar"] + (t_prep - a) / (b - a) * (s["out_end_bar"] - s["out_start_bar"])
                return self.prepared_bar_time(deck_index, k)
        return None

    def _joins(self) -> list[dict]:
        """Every cut inside the mix: DJ-edit block joins, intro ends, outro cuts and
        the deck handovers (``kind='handover'``)."""
        out = []
        for i, d in enumerate(self.decks):
            t = d["track"]
            dj = t.get("djedit") or {}
            segs = (dj.get("plan") or {}).get("segments") or []
            jinfo = dj.get("joins") or []
            if segs:
                for j, s in enumerate(segs[1:]):
                    k = s["out_start_bar"]
                    if k < d["first_native_prepared_bar"] - 1e-6:
                        continue
                    jn = jinfo[j] if j < len(jinfo) else {}
                    out.append({"deck": d["name"], "deck_index": i,
                                "kind": jn.get("kind") or f"{segs[j]['kind']}->{s['kind']}",
                                "prepared_bar": k, "time_s": self.prepared_bar_time(i, k),
                                "fill": jn.get("fill"), "join": jn, "segment": s,
                                "prev_segment": segs[j], "join_index": j})
            else:
                k = 8
                if k >= d["first_native_prepared_bar"] - 1e-6:
                    out.append({"deck": d["name"], "deck_index": i, "kind": "intro->song",
                                "prepared_bar": k, "time_s": self.prepared_bar_time(i, k),
                                "fill": None, "join": {}, "join_index": 0})
            o = t.get("outro")
            if o and o.get("cut_prepared_bar") is not None:
                k = o["cut_prepared_bar"]
                out.append({"deck": d["name"], "deck_index": i, "kind": "song->outro",
                            "prepared_bar": k, "time_s": self.prepared_bar_time(i, k),
                            "fill": {"context": "outro", "length_beats": self.bpb / 2},
                            "join": {}, "join_index": -1})
        for s in self.seams:
            # the incoming deck's intro->song join *is* the handover downbeat
            same = [j for j in out if j["deck_index"] == s["in_index"]
                    and abs(j["time_s"] - s["handover_s"]) < 0.05]
            if same:
                for j in same:
                    j["seam"] = s["index"]
                    j["handover"] = True
                continue
            out.append({"deck": s["in"], "deck_index": s["in_index"], "kind": "handover",
                        "time_s": s["handover_s"], "seam": s["index"], "handover": True,
                        "fill": None, "join": {}, "join_index": -2})
        out = [j for j in out if 0 < j["time_s"] < self.duration]
        return sorted(out, key=lambda j: j["time_s"])


# --------------------------------------------------------------------------- context
class MixContext:
    """Everything the critics need from one render output directory.

    Nothing full-length is held in memory (DJAI-064: multi-hour sets): ``audio``
    (render rate, stereo), ``mono`` and ``stereo_sr`` (analysis rate) are lazy
    views whose slices are partial file reads (``stream.py``); the deck arrays
    are read row-window by row-window; whole-mix measures (attack envelopes,
    loudness curve, integrated loudness, dead air, click scan) come from one
    streaming pass, ``measures()``, run on first use."""

    def __init__(self, out_dir: str | Path, work_dirs: list[str | Path] | None = None):
        from . import stream
        self.out_dir = Path(out_dir)
        rp = self.out_dir / "mix_report.json"
        self.report = json.loads(rp.read_text()) if rp.exists() else {}
        wav, mp3 = self.out_dir / "mix.wav", self.out_dir / "mix.mp3"
        self._tmp = None
        if wav.exists():
            self.audio = stream.WavFrames(wav)
            self.source = "mix.wav"
        elif mp3.exists():
            from .. import SAMPLE_RATE
            self.audio, self._tmp = stream.decoded_wav(mp3, SAMPLE_RATE)
            self.source = "mix.mp3"
        else:
            raise FileNotFoundError(f"{self.out_dir}: no mix.wav or mix.mp3")
        self.rate = self.audio.rate
        self.duration = len(self.audio) / self.rate
        self.mono = stream.Resampled(self.audio, SR, mono=True)
        self.stereo_sr = stream.Resampled(self.audio, SR, mono=False)
        self.hp4k = stream.HighpassView(self.audio, 4000.0, order=2)
        self.timeline = Timeline(self.report, self.duration)
        self.env = None
        ep = self.out_dir / "deck_envelopes.npz"
        if ep.exists():
            z = np.load(ep)
            self.env = {k: z[k] for k in z.files}
        self.vocals = stream.open_deck_signals(self.out_dir, "vocal_tracks.npy", "vocal")
        self.deck_tracks = stream.open_deck_signals(self.out_dir, "deck_tracks.npy", "track")
        self.work_dirs = [Path(p) for p in (work_dirs or [])]
        self.notes: list[str] = []      # what could not be measured, and why
        self._measures = None

    # whole-mix measures (one streaming pass)
    def measures(self):
        if self._measures is None:
            from .stream import measure
            self._measures = measure(self)
        return self._measures

    def attack(self, which: str = "full") -> np.ndarray:
        """``attack_env`` of the whole mix: "full" (150 Hz-9 kHz), "hf" (2-9 kHz) or
        "low" (30-200 Hz, 5 ms smoothing)."""
        return self.measures().attack[which]

    # slices of the mix
    def seg(self, t0: float, t1: float, mono: bool = True) -> np.ndarray:
        if mono:
            a, b = int(max(0, t0) * SR), int(min(self.duration, t1) * SR)
            return self.mono[a:max(a, b)]
        a, b = int(max(0, t0) * self.rate), int(min(self.duration, t1) * self.rate)
        return self.audio[a:max(a, b)]

    def _deck_arr(self, k: int, kind: str):
        arr = self.deck_tracks if kind == "deck" else self.vocals
        return None if arr is None or k >= arr.shape[0] else arr

    def _deck_span(self, arr, t0: float, t1: float) -> tuple[int, int]:
        a, b = int(max(0, t0) * self.rate), int(min(arr.shape[1] / self.rate, t1) * self.rate)
        return a, max(a, b)

    def deck_len(self, k: int, t0: float, t1: float, kind: str = "deck") -> int | None:
        """Length (frames) ``deck_signal`` would return, without reading it."""
        arr = self._deck_arr(k, kind)
        if arr is None:
            return None
        a, b = self._deck_span(arr, t0, t1)
        return b - a

    def deck_signal(self, k: int, t0: float, t1: float, kind: str = "deck",
                    step: int = 1) -> np.ndarray | None:
        """Output-aligned mono signal of deck ``k`` (``deck_tracks`` or ``vocal_tracks``)
        at the render rate (every ``step``-th sample), or None when not stored."""
        from .stream import NATIVE_CHUNK, rows
        arr = self._deck_arr(k, kind)
        if arr is None:
            return None
        a, b = self._deck_span(arr, t0, t1)
        if step == 1:
            return np.asarray(rows(arr, k, a, b), np.float32)
        c = step * max(1, NATIVE_CHUNK // step)
        parts = [np.asarray(rows(arr, k, s, min(b, s + c))[::step], np.float32) for s in range(a, b, c)]
        return np.concatenate(parts) if parts else np.zeros(0, np.float32)

    def deck_window_db(self, k: int, t0: float, t1: float, kind: str = "vocal",
                       win_s: float = 0.05) -> np.ndarray | None:
        """50 ms dB rows of ``deck_signal(k, t0, t1, kind)``, read in chunks."""
        from .stream import rows, window_db
        arr = self._deck_arr(k, kind)
        if arr is None:
            return None
        a, b = self._deck_span(arr, t0, t1)
        return window_db(lambda s, e: np.asarray(rows(arr, k, a + s, a + e), np.float32), b - a,
                         int(win_s * self.rate))

    def deck_env(self, k: int, which: str = "full_db"):
        """(times, dB) of deck ``k`` from deck_envelopes.npz (50 ms windows)."""
        if self.env is None or f"deck{k}_{which}" not in self.env:
            return None
        v = self.env[f"deck{k}_{which}"].astype(np.float64)
        t0 = float(self.env["starts"][k])
        return t0 + (np.arange(len(v)) + 0.5) * 0.05, v

    def track_dirs(self, name: str) -> list[Path]:
        """Candidate analysis dirs of a track (for energy.json / structure.json)."""
        out = []
        for t in self.report.get("tracks", []) or []:
            if t.get("name") != name:
                continue
            src = ((t.get("djedit") or {}).get("structure_source")
                   or ((t.get("djedit") or {}).get("plan") or {}).get("structure_source"))
            if src:
                p = Path(src)
                for root in [Path("."), Path("/home/claude/work"), *self.work_dirs]:
                    q = (root / p).parent if not p.is_absolute() else p.parent
                    if q.exists():
                        out.append(q)
                        break
        for w in self.work_dirs:
            for q in (w / name, w / "tracks" / name):
                if q.exists():
                    out.append(q)
        seen, uniq = set(), []
        for q in out:
            if q.resolve() not in seen:
                seen.add(q.resolve())
                uniq.append(q)
        return uniq
