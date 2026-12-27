"""Audio devices for track/bus/master insert chains (DJAI-055/057/058/063/068).

Every device is offline, reports its ``latency`` in frames (all are 0 except
the linear-phase ``DJEQ3``; the mixer compensates, PDC) and is *stateful across
calls*: ``process(x, a)`` takes frames [a, a + len(x)) as (n, 2) float64 and
returns the output; filter states, delay lines and envelopes carry over, so
rendering in one call or in many chunks of any size gives the same result
(up to float rounding). Parameters are automation lanes (floats become
constant lanes) evaluated at absolute frames.

Block-rate parameters (filter coefficients, compressor gain) are computed on a
fixed absolute block grid, never on chunk boundaries, which is what makes the
output independent of the chunk size. No per-sample Python loops: recursive
parts run in scipy (``sosfilt``/``lfilter`` with carried state) or in short
loops over blocks.

* ``Gain``        fader/utility gain, dB lane (sidechain-free)
* ``Pan``         stereo balance, -1..+1 (centre = unity, hard side = other side silent)
* ``DJEQ3``       DJ-mixer isolator, 150 Hz / 2.5 kHz, per-band kill; linear-phase
                  FIR (default, transparent at 0 dB, 1023 frames latency) or
                  zero-latency Linkwitz-Riley
* ``Filter``      RBJ biquad (lp/hp/bp/notch/bell/lowshelf/highshelf), 12/24 dB,
                  automatable + smoothed cutoff, Q, gain, wet
* ``TempoDelay``  tempo-synced feedback delay (echo-out) with HP/LP in the loop
* ``Reverb``      Freeverb (8 combs + 4 allpasses per side), HP on the input
* ``Compressor``  feed-forward bus compressor (soft knee, attack/release)
* ``MasterLimiter`` marker for the offline true-peak brickwall of ``levels.py``
                  (look-ahead; applied by the renderer on the finished master)
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, firwin, lfilter, oaconvolve, sosfilt

from .. import SAMPLE_RATE
from ..levels import master_limit
from .automation import Lane, as_lane, db_to_gain
from .timeline import TempoMap

SILENT = 1e-9          # state magnitude regarded as silence (-180 dBFS)


class Device:
    latency = 0
    name = "device"

    def bind(self, tempo: TempoMap | None, rate: int = SAMPLE_RATE) -> "Device":
        self.tempo, self.rate = tempo, rate
        for v in vars(self).values():
            if isinstance(v, Lane):
                v.bind(tempo)
        self.reset()
        return self

    def reset(self) -> None:
        pass

    def process(self, x: np.ndarray, a: int) -> np.ndarray:
        raise NotImplementedError

    def tail_silent(self) -> bool:
        """True when the device would output silence for silent input."""
        return True


# --------------------------------------------------------------------------- #
# gain / pan
# --------------------------------------------------------------------------- #

class Gain(Device):
    name = "gain"

    def __init__(self, db=0.0):
        self.db = as_lane(db, "gain_db")

    def process(self, x, a):
        if self.db.is_static:
            g = float(db_to_gain(self.db.value_at(a)))
            return x if g == 1.0 else x * g
        v = self.db.values(a, a + len(x))
        if v[0] == v[-1] and np.all(v == v[0]):
            g = float(db_to_gain(v[0]))
            return x if g == 1.0 else x * g
        return x * db_to_gain(v)[:, None]


class Pan(Device):
    """Stereo balance: p < 0 turns the right side down (sin law), centre is unity."""
    name = "pan"

    def __init__(self, pan=0.0):
        self.pan = as_lane(pan, "pan")

    @staticmethod
    def gains(p):
        th = (np.clip(p, -1, 1) + 1) * np.pi / 4
        k = 1 / np.cos(np.pi / 4)
        return np.minimum(1.0, np.cos(th) * k), np.minimum(1.0, np.sin(th) * k)

    def process(self, x, a):
        if self.pan.is_static and self.pan.value_at(a) == 0.0:
            return x
        gl, gr = self.gains(self.pan.values(a, a + len(x)))
        return np.stack((x[:, 0] * gl, x[:, 1] * gr), axis=1)


# --------------------------------------------------------------------------- #
# DJ three-band isolator EQ
# --------------------------------------------------------------------------- #

def _allpass2(fc: float, rate: int) -> np.ndarray:
    """Digital 2nd-order allpass equal to LR4 LP + HP at ``fc`` (same bilinear prewarp)."""
    b, a = butter(2, fc, "low", fs=rate)
    a = a / a[0]
    return np.array([[a[2], a[1], 1.0, 1.0, a[1], a[2]]])


class DJEQ3(Device):
    """DJ-mixer isolator EQ (low/mid/high in dB; ``<= kill_db`` = full kill).

    ``phase="linear"`` (default): two linear-phase FIR low-passes (Kaiser,
    ``taps`` long, -6 dB at ``low_hz`` = 150 Hz, the DJAI-055 crossover, and
    ``high_hz`` = 2.5 kHz) split the signal into complementary bands
    low = L1, mid = L2 - L1, high = delayed x - L2. At 0 dB the output is the
    input delayed by ``latency`` = (taps-1)/2 frames, bit-for-bit up to FFT
    rounding: no phase rotation, so song peaks stay where gain staging put
    them (DJAI-068). A killed low band is > 60 dB down at 60 Hz (transition
    ~150 +- 55 Hz). The mixer compensates the latency (PDC).

    ``phase="minimum"``: zero-latency analogue-style isolator (LR8 at 150 Hz,
    LR4 at 2.5 kHz, low band through the matching allpass; flat magnitude).
    Its phase rotation can raise the true peak of dense masters by several dB
    (+3.8 dB measured on tracks/16), so use it only where latency matters."""
    name = "djeq3"

    def __init__(self, low=0.0, mid=0.0, high=0.0, low_hz: float = 150.0,
                 high_hz: float = 2500.0, kill_db: float = -60.0, phase: str = "linear",
                 taps: int = 2047):
        if phase not in ("linear", "minimum"):
            raise ValueError("phase must be 'linear' or 'minimum'")
        self.low, self.mid, self.high = (as_lane(low, "eq_low"), as_lane(mid, "eq_mid"),
                                         as_lane(high, "eq_high"))
        self.low_hz, self.high_hz, self.kill_db = low_hz, high_hz, kill_db
        self.phase, self.taps = phase, int(taps) | 1
        self.latency = (self.taps - 1) // 2 if phase == "linear" else 0

    def reset(self):
        r = self.rate
        if self.phase == "linear":
            h1 = firwin(self.taps, self.low_hz, window=("kaiser", 8.0), fs=r)
            h2 = firwin(self.taps, self.high_hz, window=("kaiser", 8.0), fs=r)
            self.h = np.stack((h1, h2))                       # (2, taps)
            self.hist = np.zeros((self.taps - 1, 2))
            return
        lp4 = butter(4, self.low_hz, "low", fs=r, output="sos")
        hp4 = butter(4, self.low_hz, "high", fs=r, output="sos")
        lp2 = butter(2, self.high_hz, "low", fs=r, output="sos")
        hp2 = butter(2, self.high_hz, "high", fs=r, output="sos")
        self.sos = {"lo": np.vstack((lp4, lp4)), "rest": np.vstack((hp4, hp4)),
                    "mid": np.vstack((lp2, lp2)), "hi": np.vstack((hp2, hp2)),
                    "ap": _allpass2(self.high_hz, r)}
        self.zi = {k: np.zeros((len(s), 2, 2)) for k, s in self.sos.items()}

    def _f(self, k, x):
        y, self.zi[k] = sosfilt(self.sos[k], x, axis=0, zi=self.zi[k])
        return y

    def _g(self, lane, a, n):
        if lane.is_static:
            v = lane.value_at(a)
            return 0.0 if v <= self.kill_db else 10 ** (v / 20)
        v = lane.values(a, a + n)
        return np.where(v <= self.kill_db, 0.0, np.power(10.0, v / 20))[:, None]

    def process(self, x, a):
        n = len(x)
        gl, gm, gh = (self._g(self.low, a, n), self._g(self.mid, a, n),
                      self._g(self.high, a, n))
        if self.phase == "minimum":
            low = self._f("ap", self._f("lo", x))
            rest = self._f("rest", x)
            mid, high = self._f("mid", rest), self._f("hi", rest)
            return low * gl + mid * gm + high * gh
        ext = np.concatenate((self.hist, x))
        self.hist = ext[-(self.taps - 1):].copy() if self.taps > 1 else self.hist
        xd = ext[self.latency:self.latency + n]               # delayed dry
        flat = all(np.isscalar(g) and g == 1.0 for g in (gl, gm, gh))
        if flat:
            return xd.copy()
        L = oaconvolve(ext[None, :, :], self.h[:, :, None], mode="valid", axes=1)  # (2, n, 2)
        l1, l2 = L[0], L[1]
        return gl * l1 + gm * (l2 - l1) + gh * (xd - l2)

    def tail_silent(self):
        if self.phase == "linear":
            return np.abs(self.hist).max() < SILENT
        return all(np.abs(z).max() < SILENT for z in self.zi.values())


# --------------------------------------------------------------------------- #
# automatable biquad filter
# --------------------------------------------------------------------------- #

FILTER_MODES = ("lp", "hp", "bp", "notch", "bell", "lowshelf", "highshelf")


def rbj(mode: str, f, q, gain_db, rate: int) -> np.ndarray:
    """RBJ cookbook biquads, vectorised: returns (k, 6) sos rows (a0 = 1)."""
    f, q, g = np.broadcast_arrays(np.asarray(f, float), np.asarray(q, float),
                                  np.asarray(gain_db, float))
    w = 2 * np.pi * np.clip(f, 5.0, 0.49 * rate) / rate
    cw, sw = np.cos(w), np.sin(w)
    al = sw / (2 * np.maximum(q, 0.05))
    A = np.power(10.0, g / 40)
    one = np.ones_like(w)
    if mode == "lp":
        b = ((1 - cw) / 2, 1 - cw, (1 - cw) / 2); a = (1 + al, -2 * cw, 1 - al)
    elif mode == "hp":
        b = ((1 + cw) / 2, -(1 + cw), (1 + cw) / 2); a = (1 + al, -2 * cw, 1 - al)
    elif mode == "bp":
        b = (al, 0 * w, -al); a = (1 + al, -2 * cw, 1 - al)
    elif mode == "notch":
        b = (one, -2 * cw, one); a = (1 + al, -2 * cw, 1 - al)
    elif mode == "bell":
        b = (1 + al * A, -2 * cw, 1 - al * A); a = (1 + al / A, -2 * cw, 1 - al / A)
    elif mode in ("lowshelf", "highshelf"):
        sq = 2 * np.sqrt(A) * al
        s = 1 if mode == "lowshelf" else -1
        b = (A * ((A + 1) - s * (A - 1) * cw + sq), s * 2 * A * ((A - 1) - s * (A + 1) * cw),
             A * ((A + 1) - s * (A - 1) * cw - sq))
        a = ((A + 1) + s * (A - 1) * cw + sq, -s * 2 * ((A - 1) + s * (A + 1) * cw),
             (A + 1) + s * (A - 1) * cw - sq)
    else:
        raise ValueError(f"mode must be one of {FILTER_MODES}")
    a0 = a[0]
    return np.stack([b[0] / a0, b[1] / a0, b[2] / a0, one, a[1] / a0, a[2] / a0], axis=-1)


class Filter(Device):
    """Automatable biquad. ``cutoff`` (Hz), ``q``, ``gain_db`` (bell/shelves) and
    ``wet`` (0..1 dry/filtered mix, for engaging a sweep) are lanes.

    Coefficients update every ``BLOCK`` frames on the absolute grid; the cutoff
    is smoothed in log-frequency (one-pole, ``smooth_ms``). ``slope=24``
    cascades two sections for lp/hp (Butterworth Qs, resonance on the second)."""
    name = "filter"
    BLOCK = 64

    def __init__(self, mode: str = "lp", cutoff=20000.0, q=0.7071, gain_db=0.0, wet=1.0,
                 slope: int = 12, smooth_ms: float = 8.0):
        if mode not in FILTER_MODES:
            raise ValueError(f"mode must be one of {FILTER_MODES}")
        self.mode, self.slope, self.smooth_ms = mode, int(slope), smooth_ms
        self.cutoff, self.q = as_lane(cutoff, "cutoff"), as_lane(q, "q")
        self.gain_db, self.wet = as_lane(gain_db, "gain_db"), as_lane(wet, "wet")

    def reset(self):
        self.nsec = 2 if (self.slope == 24 and self.mode in ("lp", "hp")) else 1
        self.zi = np.zeros((self.nsec, 2, 2))
        self.k_last, self.s_last = None, None      # last smoothed block and its log2 cutoff
        self.alpha = 1 - np.exp(-self.BLOCK / max(1e-6, self.smooth_ms * 1e-3 * self.rate))

    def _smoothed(self, ks: np.ndarray) -> np.ndarray:
        """log2 cutoff per absolute block index in ``ks`` (consecutive)."""
        tgt = np.log2(np.maximum(self.cutoff.sample(ks * self.BLOCK), 1.0))
        out = np.empty(len(ks))
        s, kl = self.s_last, self.k_last
        al = self.alpha
        for i, k in enumerate(ks):                 # short scalar loop over blocks
            if kl is not None and k == kl:
                out[i] = s
                continue
            s = tgt[i] if s is None else s + al * (tgt[i] - s)
            if abs(tgt[i] - s) < 1e-4:
                s = tgt[i]
            out[i], kl = s, k
        self.s_last, self.k_last = s, kl
        return out

    def _sos(self, f, q, g):
        if self.nsec == 1:
            return rbj(self.mode, f, q, g, self.rate)[:, None, :]
        r = q / 0.7071
        s1 = rbj(self.mode, f, 0.5412, 0, self.rate)
        s2 = rbj(self.mode, f, 1.3066 * r, 0, self.rate)
        return np.stack((s1, s2), axis=1)

    def process(self, x, a):
        n, B = len(x), self.BLOCK
        ks = np.arange(a // B, (a + n - 1) // B + 1)
        f = np.power(2.0, self._smoothed(ks))
        sos = self._sos(f, self.q.sample(ks * B), self.gain_db.sample(ks * B))
        y = np.empty_like(x)
        starts = np.maximum(ks * B, a) - a
        ends = np.minimum((ks + 1) * B, a + n) - a
        i = 0
        while i < len(ks):                          # merge runs of identical coefficients
            j = i + 1
            while j < len(ks) and np.array_equal(sos[j], sos[i]):
                j += 1
            s, e = starts[i], ends[j - 1]
            y[s:e], self.zi = sosfilt(sos[i], x[s:e], axis=0, zi=self.zi)
            i = j
        if self.wet.is_static:
            w = self.wet.value_at(a)
            return y if w == 1.0 else x + w * (y - x)
        w = self.wet.values(a, a + n)[:, None]
        return x + w * (y - x)

    def tail_silent(self):
        return np.abs(self.zi).max() < SILENT


# --------------------------------------------------------------------------- #
# delay lines
# --------------------------------------------------------------------------- #

def _pow2(n: int) -> int:
    return 1 << int(np.ceil(np.log2(max(2, n))))


class TempoDelay(Device):
    """Tempo-synced feedback delay ("echo out", DJAI-057).

    Delay = ``beats`` x the current beat length from the tempo map (rounded to
    a frame, updated every ``BLOCK`` frames). The feedback path is filtered
    (HP ``hp_hz``, LP ``lp_hz``; None = off) so repeats thin out and keep away
    from the incoming bass. Output: wet only (return-bus use) or dry + wet
    (``dry=True``, insert use). ``feedback`` (0..0.95) and ``wet_db`` are lanes.
    The first repeat of an impulse at frame n is at n + delay exactly."""
    name = "tempo_delay"
    BLOCK = 256

    def __init__(self, beats: float = 0.5, feedback=0.5, wet_db=0.0, *, hp_hz: float | None = 250.0,
                 lp_hz: float | None = None, dry: bool = False, max_delay_s: float = 6.0,
                 tempo: TempoMap | None = None, pingpong: bool = False):
        self.beats, self.dry, self.max_delay_s = float(beats), dry, max_delay_s
        self.hp_hz, self.lp_hz, self.pingpong = hp_hz, lp_hz, pingpong
        self.feedback, self.wet_db = as_lane(feedback, "feedback"), as_lane(wet_db, "wet_db")
        self._tempo = tempo

    def bind(self, tempo, rate=SAMPLE_RATE):
        return super().bind(self._tempo or tempo, rate)

    def reset(self):
        self.R = _pow2(int(self.max_delay_s * self.rate) + 4 * self.BLOCK)
        self.ring = np.zeros((self.R, 2))
        secs = []
        if self.hp_hz:
            secs.append(butter(2, self.hp_hz, "high", fs=self.rate, output="sos"))
        if self.lp_hz:
            secs.append(butter(2, self.lp_hz, "low", fs=self.rate, output="sos"))
        self.sos = np.vstack(secs) if secs else None
        self.zi = np.zeros((len(self.sos), 2, 2)) if secs else None

    def delay_frames(self, frame) -> np.ndarray | int:
        """Delay (frames) for the block starting at ``frame`` (scalar or array)."""
        if self.tempo is None:
            raise ValueError("TempoDelay needs a tempo map")
        d = np.rint(self.beats * np.asarray(self.tempo.beat_frames_at(frame))).astype(np.int64)
        d = np.clip(d, self.BLOCK, self.R - 2 * self.BLOCK)
        return int(d) if d.ndim == 0 else d

    def process(self, x, a):
        n, B = len(x), self.BLOCK
        y = np.empty_like(x)
        fb = np.clip(self.feedback.values(a, a + n), 0.0, 0.98)
        ks = np.arange(a // B, (a + n - 1) // B + 1)
        Ds = self.delay_frames(ks * B)
        M = self.R - 1
        runs, i = [], 0                 # merge blocks with the same delay, run <= delay
        while i < len(ks):
            j = i + 1
            while j < len(ks) and Ds[j] == Ds[i] and (j + 1 - i) * B <= Ds[i]:
                j += 1
            runs.append((max(a, int(ks[i]) * B), min(a + n, (int(ks[j - 1]) + 1) * B), int(Ds[i])))
            i = j
        for s, e, D in runs:
            idx = np.arange(s, e)
            d = self.ring[(idx - D) & M]
            if self.sos is not None:
                d, self.zi = sosfilt(self.sos, d, axis=0, zi=self.zi)
            into, back = x[s - a:e - a], d
            if self.pingpong:       # both channels go in on the left, and every repeat crosses over
                into = np.stack((into.mean(1), np.zeros(e - s)), axis=1)
                back = d[:, ::-1]
            self.ring[idx & M] = into + fb[s - a:e - a, None] * back
            y[s - a:e - a] = d
        wet = y * (db_to_gain(self.wet_db.values(a, a + n))[:, None]
                   if not self.wet_db.is_static else float(db_to_gain(self.wet_db.value_at(a))))
        return x + wet if self.dry else wet

    def tail_silent(self):
        return np.abs(self.ring).max() < SILENT


class Reverb(Device):
    """Freeverb (Jezar's public-domain design): 8 lowpass-feedback combs + 4
    allpasses per side, stereo spread 23 samples, delays scaled to the rate.
    Wet only (return bus) unless ``dry=True``. ``hp_hz`` high-passes the input
    (no low end in a reverb return)."""
    name = "reverb"
    COMBS = (1116, 1188, 1277, 1356, 1422, 1491, 1557, 1617)
    ALLPASSES = (556, 441, 341, 225)
    SPREAD = 23
    BLOCK = 1024          # comb block (must not exceed the shortest comb delay)

    def __init__(self, room: float = 0.6, damp: float = 0.5, width: float = 1.0, wet_db=0.0,
                 hp_hz: float | None = 200.0, dry: bool = False):
        self.room, self.damp, self.width, self.hp_hz, self.dry = room, damp, width, hp_hz, dry
        self.wet_db = as_lane(wet_db, "wet_db")

    def reset(self):
        sc = self.rate / 44100.0
        c = np.array(self.COMBS, float)
        self.Dc = np.rint(np.concatenate((c, c + self.SPREAD)) * sc).astype(np.int64)
        ap = np.array(self.ALLPASSES, float)
        self.Da = np.rint(np.stack((ap, ap + self.SPREAD)) * sc).astype(np.int64)   # (2, 4)
        self.B = min(self.BLOCK, int(self.Dc.min()))
        # linear histories: hc[k] holds the last Dc[k] comb-buffer values, ha[c][j] likewise
        self.hc = [np.zeros(int(d)) for d in self.Dc]
        self.ha = [[np.zeros(int(d)) for d in self.Da[ch]] for ch in range(2)]
        self.fb = self.room * 0.28 + 0.7
        d1 = self.damp * 0.4
        self.lp_b, self.lp_a = np.array([1 - d1]), np.array([1.0, -d1])
        self.lp_zi = np.zeros((len(self.Dc), 1))
        self.hp = butter(2, self.hp_hz, "high", fs=self.rate, output="sos") if self.hp_hz else None
        self.hp_zi = np.zeros((len(self.hp), 2, 2)) if self.hp is not None else None
        self.w1 = (self.width / 2 + 0.5)
        self.w2 = (1 - self.width) / 2

    def _allpass(self, ch: int, j: int, v: np.ndarray) -> np.ndarray:
        """Freeverb allpass (g = 0.5) over ``v``, in sub-blocks no longer than its delay."""
        h = self.ha[ch][j]
        D = len(h)
        out = np.empty_like(v)
        p = 0
        while p < len(v):
            q = min(len(v), p + D)
            bo = h[:q - p]
            nb = v[p:q] + 0.5 * bo
            out[p:q] = bo - v[p:q]
            h = np.concatenate((h[q - p:], nb))
            p = q
        self.ha[ch][j] = h
        return out

    def process(self, x, a):
        n, B = len(x), self.B
        xin = x
        if self.hp is not None:
            xin, self.hp_zi = sosfilt(self.hp, x, axis=0, zi=self.hp_zi)
        mono = (xin[:, 0] + xin[:, 1]) * 0.015
        out = np.empty((n, 2))
        s = a
        while s < a + n:
            e = min(a + n, (s // B + 1) * B)
            m = e - s
            d = np.stack([h[:m] for h in self.hc])                 # buf[n - D_k]
            lp, self.lp_zi = lfilter(self.lp_b, self.lp_a, d, axis=1, zi=self.lp_zi)
            w = mono[s - a:e - a][None, :] + self.fb * lp
            self.hc = [np.concatenate((h[m:], w[k])) for k, h in enumerate(self.hc)]
            sig = [d[:8].sum(0), d[8:].sum(0)]
            for ch in range(2):
                for j in range(4):
                    sig[ch] = self._allpass(ch, j, sig[ch])
            out[s - a:e - a, 0] = sig[0] * self.w1 + sig[1] * self.w2
            out[s - a:e - a, 1] = sig[1] * self.w1 + sig[0] * self.w2
            s = e
        if self.wet_db.is_static:
            g = float(db_to_gain(self.wet_db.value_at(a)))
        else:
            g = db_to_gain(self.wet_db.values(a, a + n))[:, None]
        return x + out * g if self.dry else out * g

    def tail_silent(self):
        return max(float(np.abs(h).max()) for h in self.hc) < SILENT and \
            max(float(np.abs(h).max()) for hs in self.ha for h in hs) < SILENT


# --------------------------------------------------------------------------- #
# dynamics
# --------------------------------------------------------------------------- #

class Compressor(Device):
    """Feed-forward bus compressor, stereo-linked peak detector.

    Per absolute block of ``BLOCK`` frames: block peak -> soft-knee gain
    computer -> attack/release smoothing (dB). The gain applied over block k
    ramps linearly from the value known after block k-2 to the one known after
    block k-1 (causal, no look-ahead, 1.5 ms detector delay at 44.1 kHz)."""
    name = "compressor"
    BLOCK = 64

    def __init__(self, threshold_db: float = -12.0, ratio: float = 2.0, attack_ms: float = 10.0,
                 release_ms: float = 150.0, knee_db: float = 6.0, makeup_db: float = 0.0,
                 mix: float = 1.0):
        self.T, self.R, self.W = threshold_db, ratio, knee_db
        self.attack_ms, self.release_ms = attack_ms, release_ms
        self.makeup, self.mix = 10 ** (makeup_db / 20), mix

    def reset(self):
        bs = self.BLOCK / self.rate
        self.aa = float(np.exp(-bs / (self.attack_ms * 1e-3)))
        self.ar = float(np.exp(-bs / (self.release_ms * 1e-3)))
        self.cur, self.env, self.g2, self.g1 = 0.0, 0.0, 1.0, 1.0
        self.max_gr_db = 0.0

    def gain_computer(self, level_db: np.ndarray) -> np.ndarray:
        over = level_db - self.T
        s = 1.0 / self.R - 1.0
        gr = np.where(over > self.W / 2, s * over, 0.0)
        knee = np.abs(over) <= self.W / 2
        if self.W > 0:
            gr = np.where(knee, s * (over + self.W / 2) ** 2 / (2 * self.W), gr)
        return gr

    def process(self, x, a):
        n, B = len(x), self.BLOCK
        off = a % B
        nb = -(-(off + n) // B)
        pk = np.zeros(nb * B)
        pk[off:off + n] = np.abs(x).max(axis=1)
        L = pk.reshape(nb, B).max(axis=1)
        L[0] = max(L[0], self.cur)
        nc = (off + n) // B
        gr = self.gain_computer(20 * np.log10(np.maximum(L[:nc], 1e-10)))
        G = [self.g2, self.g1]
        env, aa, ar = self.env, self.aa, self.ar
        for t in gr.tolist():                          # scalar loop over completed blocks
            env = t + (env - t) * (aa if t < env else ar)
            G.append(10 ** (env / 20))
            self.max_gr_db = min(self.max_gr_db, env)
        self.env = env
        G = np.asarray(G)
        r = (np.arange(B) + 1.0) / B
        ramp = (G[:nb, None] + (G[1:nb + 1] - G[:nb])[:, None] * r[None, :]).ravel()[off:off + n]
        self.g2, self.g1 = float(G[nc]), float(G[nc + 1])
        self.cur = float(L[nb - 1]) if (off + n) % B else 0.0
        g = ramp * self.makeup
        if self.mix != 1.0:
            g = (1 - self.mix) + self.mix * g
        return x * g[:, None]


class MasterLimiter(Device):
    """True-peak brickwall at ``ceiling_dbtp`` (-3 dBTP working ceiling, DJAI-068; the delivered Mix and Intros are
    mastered to -6 dBTP by ``mastering.py``) -- ``levels.master_limit``.

    It looks ahead and runs on the whole finished master, so it is not a
    streaming device: put it in ``Master.limiter``; the renderer applies it
    after the last chunk. ``process`` raises to stop accidental insert use."""
    name = "master_limiter"

    def __init__(self, ceiling_dbtp: float = -3.0):
        self.ceiling_dbtp = ceiling_dbtp

    def process(self, x, a):
        raise RuntimeError("MasterLimiter is applied offline by the renderer (Master.limiter)")

    def apply(self, out: np.ndarray, rate: int) -> dict:
        return master_limit(out, rate, self.ceiling_dbtp)
