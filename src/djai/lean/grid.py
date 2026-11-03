"""Beat/bar grid from Beat This! estimates.

Method: Beat This! (CPJKU, ``final0``) predicts beats and downbeats. Beats are
numbered by phase-locking to a constant-tempo comb (``comb_fit``), not by
detection order, so missed beats, double-time passages and spurious onsets do
not shift the count. When the numbered beats fit a constant tempo (residual
< ``max_drift_s``, few off-grid detections, no off-grid section) we use the
fitted regular grid, which removes per-beat jitter and lets bars be copied or
stretched exactly. Otherwise the detected beats are kept, but cleaned to one
time per counted beat (``clean_beats``) so every ``beats_per_bar`` beats is
really a bar.

Bar phase = the most common position of predicted downbeats within groups of
``beats_per_bar`` beats. When the votes are split between the two half-bar
phases (Beat This toggling between beat 1 and beat 3), the drum stem decides:
the kick lands on beat 1 (``resolve_half_bar_phase``). Meter is assumed to be
the modal downbeat spacing; irregular bars (bridges in 2/4 etc.) are not
modelled — a stated limitation.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

import numpy as np


@dataclass
class Grid:
    beats: np.ndarray          # seconds, every beat (possibly regularized)
    bar_beat_index: int        # index into ``beats`` of the first full bar's downbeat
    beats_per_bar: int
    bpm: float
    regular: bool              # True when beats come from a constant-tempo fit
    drift_s: float             # residual std of detected beats vs the fit
    duration: float
    phase_votes: list | None = None   # predicted downbeats per position in the bar

    @property
    def bars(self) -> np.ndarray:
        """Downbeat times of every complete bar (seconds)."""
        idx = np.arange(self.bar_beat_index, len(self.beats), self.beats_per_bar)
        return self.beats[idx]

    def bar_start(self, k: int) -> float:
        """Start time of bar k; extrapolates for regular grids."""
        bars = self.bars
        if 0 <= k < len(bars):
            return float(bars[k])
        if not self.regular:
            raise IndexError(k)
        period = 60.0 / self.bpm * self.beats_per_bar
        return float(bars[0] + k * period)

    @property
    def bar_period(self) -> float:
        return 60.0 / self.bpm * self.beats_per_bar

    def to_json(self) -> dict:
        d = asdict(self)
        d["beats"] = self.beats.tolist()
        d["bars"] = self.bars.tolist()
        return d

    @classmethod
    def from_json(cls, d: dict) -> "Grid":
        d = dict(d)
        d.pop("bars", None)
        d["beats"] = np.asarray(d["beats"], dtype=float)
        return cls(**d)


def estimate_beats(path: str, checkpoint: str = "final0") -> tuple[np.ndarray, np.ndarray]:
    from beat_this.inference import File2Beats

    model = File2Beats(checkpoint_path=checkpoint, device="cpu", dbn=False)
    beats, downbeats = model(str(path))
    return np.asarray(beats, float), np.asarray(downbeats, float)


def _longest_run(mask: np.ndarray) -> int:
    best = cur = 0
    for m in mask:
        cur = cur + 1 if m else 0
        best = max(best, cur)
    return best


def _meter(spacing: np.ndarray) -> int:
    """Beats per bar from downbeat spacings (in beats): mode of 2..7, 2 -> 4."""
    spacing = spacing[(spacing >= 2) & (spacing <= 7)]
    bpb = int(np.bincount(spacing).argmax()) if len(spacing) else 4
    return 4 if bpb == 2 else bpb   # Beat This often splits 4/4 bars in half-time feels


def build_grid(beats: np.ndarray, downbeats: np.ndarray, duration: float,
               max_drift_s: float = 0.025, max_outlier_s: float = 0.1,
               min_bar_s: float = 1.5, max_off_run: int = 8) -> Grid:
    beats = np.asarray(beats, float)
    downbeats = np.asarray(downbeats, float)
    if len(beats) < 16:
        raise ValueError("Too few beats for a bar grid")
    period0 = dominant_period(beats)
    # constant-tempo fit with phase-locked beat numbers: missed beats (gaps) and
    # double-time / spurious detections no longer shift the count, so a steady
    # studio track with a few such detections stays one regular grid
    period, t0 = comb_fit(beats, period0)
    k = np.round((beats - t0) / period)
    res = beats - (t0 + period * k)
    on = np.abs(res) < min(max_outlier_s, 0.25 * period)
    sub = np.abs(np.abs(res) - period / 2) < 0.15 * period     # detections on the "and"
    off = ~on & ~sub
    drift = float(res[on].std()) if on.sum() > 1 else float("inf")
    # a constant-tempo grid also needs nearly every detected beat on it; a whole
    # section off the fit (tempo change, missed bar) must not be hidden as outliers
    # (checked on "Sapés comme jamais": its 6 % off-grid beats sat 37-77 ms late in
    # sparse-drum sections while the drum-stem onsets matched the regular grid).
    # Double-time detections half a beat off the grid are not tempo evidence.
    regular = bool(drift < max_drift_s and off.mean() <= 0.10
                   and _longest_run(off) < max_off_run and on.mean() >= 0.5)
    if regular:
        kmin = -int(np.floor(t0 / period))
        kmax = int(np.floor((duration - t0) / period))
        ks = np.arange(kmin, kmax + 1)
        grid_beats = t0 + ks * period
        keep = (grid_beats >= 0) & (grid_beats < duration)
        grid_beats, ks = grid_beats[keep], ks[keep]

        def number(t: np.ndarray) -> np.ndarray:      # downbeat -> grid index
            return np.round((t - grid_beats[0]) / period).astype(np.int64)
    else:
        grid_beats, _ = clean_beats(beats, period0)

        def number(t: np.ndarray) -> np.ndarray:
            return np.array([int(np.argmin(np.abs(grid_beats - x))) for x in t], dtype=np.int64)
    db = number(downbeats) if len(downbeats) else np.zeros(0, np.int64)
    bpb = _meter(np.diff(db))
    beat_s = period if regular else float(np.median(np.diff(grid_beats)))
    # double-time guard: a "bar" much shorter than ~1.5 s (e.g. 166 BPM in 4/4 for a
    # song felt at 83 BPM) makes 8-bar loops only 4 real bars; keep every other
    # beat, choosing the parity (in beat numbers, so gaps cannot flip it) that
    # keeps the predicted downbeats
    if bpb * beat_s < min_bar_s:
        parity = int(np.bincount(db % 2, minlength=2).argmax()) if len(db) else 0
        grid_beats = grid_beats[parity::2]
        period *= 2
        beat_s *= 2
        db = number(downbeats) if len(downbeats) else db
    votes = np.bincount(db % bpb, minlength=bpb) if len(db) else np.zeros(bpb, np.int64)
    phase = int(votes.argmax())
    return Grid(beats=grid_beats, bar_beat_index=phase, beats_per_bar=bpb,
                bpm=60.0 / beat_s, regular=regular, drift_s=drift, duration=float(duration),
                phase_votes=[int(v) for v in votes])


def kick_strength(drums: np.ndarray, rate: int, times: np.ndarray,
                  window_s: float = 0.03) -> np.ndarray:
    """Low-band (30-120 Hz) onset strength of the drum stem at each time: the
    largest rise of band magnitude (linear, so it scales with how hard the kick
    hits; a log rise from silence would not) within +-``window_s``."""
    x = drums.mean(axis=1) if drums.ndim == 2 else drums
    x = np.asarray(x, np.float64)
    n_fft = 1 << int(np.ceil(np.log2(0.046 * rate)))   # ~46 ms window
    hop = max(1, rate // 200)                           # 5 ms hop
    if len(x) < n_fft:
        return np.zeros(len(times))
    nfr = 1 + (len(x) - n_fft) // hop
    f = np.fft.rfftfreq(n_fft, 1 / rate)
    sel = (f >= 30) & (f < 120)
    win = np.hanning(n_fft)
    band = np.empty(nfr)
    for a in range(0, nfr, 1024):                       # bounded memory
        fr = np.arange(a, min(nfr, a + 1024))
        idx = np.arange(n_fft)[None, :] + hop * fr[:, None]
        band[fr] = np.abs(np.fft.rfft(x[idx] * win, axis=1))[:, sel].sum(axis=1)
    onset = np.maximum(np.diff(band, prepend=band[:1]), 0)
    centers = (np.arange(nfr) * hop + n_fft / 2) / rate
    w = int(round(window_s * rate / hop))
    out = np.zeros(len(times))
    for i, t in enumerate(times):
        c = int(np.searchsorted(centers, t))
        lo, hi = max(0, c - w), min(nfr, c + w + 1)
        out[i] = onset[lo:hi].max() if hi > lo else 0.0
    return out


def resolve_half_bar_phase(grid: Grid, drums: np.ndarray, rate: int,
                           min_vote_ratio: float = 0.5,
                           min_kick_gain: float = 0.10) -> tuple[Grid, dict]:
    """Choose between the two half-bar phases when Beat This is undecided.

    Beat This sometimes toggles section by section between beat 1 and beat 3 of
    a 4/4 bar (checked on song 03, 72 BPM: votes 44 vs 29). A DJ counts "1" on
    the kick: when the runner-up phase half a bar away has at least
    ``min_vote_ratio`` of the winner's votes and the drum stem's kick is at least
    ``min_kick_gain`` stronger on it, the bar phase moves there. Confident votes
    or an even kick leave the phase unchanged."""
    bpb, votes = grid.beats_per_bar, grid.phase_votes
    info: dict = {"applied": False}
    if votes is None or bpb % 2 or len(votes) != bpb:
        return grid, info
    cur = grid.bar_beat_index % bpb
    alt = (cur + bpb // 2) % bpb
    info["votes"] = [int(votes[cur]), int(votes[alt])]
    if votes[cur] <= 0 or votes[alt] < min_vote_ratio * votes[cur]:
        return grid, info
    k = kick_strength(drums, rate, grid.beats)
    pos = np.arange(len(grid.beats)) % bpb
    k_cur, k_alt = float(k[pos == cur].mean()), float(k[pos == alt].mean())
    info["kick"] = [round(k_cur, 4), round(k_alt, 4)]
    if k_alt >= (1 + min_kick_gain) * k_cur:
        grid.bar_beat_index = int(alt)
        info["applied"] = True
    return grid, info


def dominant_period(beats: np.ndarray) -> float:
    """Most common inter-beat interval (10 ms histogram mode, refined by the median
    of the intervals within 10 % of it). Robust to missed beats (2x intervals) and
    double-time passages (0.5x) as long as the true beat interval dominates."""
    ibi = np.diff(np.asarray(beats, float))
    ibi = ibi[(ibi > 0.2) & (ibi < 2.0)]
    if not len(ibi):
        raise ValueError("No usable beat intervals")
    h, edges = np.histogram(ibi, bins=np.arange(0.2, 2.01, 0.01))
    mode = edges[int(np.argmax(h))] + 0.005
    near = ibi[np.abs(ibi - mode) < 0.1 * mode]
    return float(np.median(near)) if len(near) else float(mode)


def comb_fit(beats: np.ndarray, period0: float, span: float = 0.04,
             steps: int = 2001) -> tuple[float, float]:
    """Constant-tempo fit ``t = t0 + k * period`` with integer k from rounding,
    not from the detection order (a missed or extra beat would otherwise shift
    every later index by one and make a steady track look like tempo drift).

    The period is first found as the peak of the phase coherence
    |sum exp(2 pi i t / P)| over P within +-``span`` of ``period0``, then refined
    by least squares on the beats within a quarter beat of the grid."""
    beats = np.asarray(beats, float)
    ps = period0 * np.linspace(1 - span, 1 + span, steps)
    coh = np.exp(2j * np.pi * beats[None, :] / ps[:, None]).sum(axis=1)
    i = int(np.argmax(np.abs(coh)))
    period = float(ps[i])
    t0 = float(np.angle(coh[i]) / (2 * np.pi) * period)
    for _ in range(4):
        k = np.round((beats - t0) / period)
        r = beats - (t0 + period * k)
        on = np.abs(r) < 0.25 * period
        if on.sum() < 4:
            break
        sd = r[on].std()
        on &= np.abs(r) < max(3 * sd, 0.01)
        period, t0 = (float(v) for v in np.polyfit(k[on], beats[on], 1))
    return period, t0


def count_beats(beats: np.ndarray, period0: float) -> np.ndarray:
    """Integer beat number of every detection, counted along the track with a
    local period (median of the last 8 beat intervals), so slow tempo drift and
    tempo changes are followed. A detection less than 0.75 beat after the last
    counted beat (double-time hit, spurious onset) gets -1; a gap of n beats
    advances the count by n (missed beats)."""
    beats = np.asarray(beats, float)
    k = np.full(len(beats), -1, dtype=np.int64)
    if not len(beats):
        return k
    k[0] = 0
    last, count, period, hist = 0, 0, period0, []
    for i in range(1, len(beats)):
        g = (beats[i] - beats[last]) / period
        if g < 0.75:
            continue
        n = max(1, int(np.floor(g + 0.5)))
        count += n
        k[i] = count
        if abs(g - n) < 0.25:
            hist.append((beats[i] - beats[last]) / n)
            period = float(np.median(hist[-8:]))
        last = i
    return k


def clean_beats(beats: np.ndarray, period0: float) -> tuple[np.ndarray, np.ndarray]:
    """One time per counted beat for a non-constant-tempo track: detections
    off the local beat (double-time hits, off-beat runs) are dropped and missed
    beats are filled by interpolation, so ``beats[i::bpb]`` really are bars.
    Returns (beats, beat numbers of the input detections, -1 if dropped)."""
    beats = np.asarray(beats, float)
    k = count_beats(beats, period0)
    on = k >= 0
    # drop detections more than a quarter beat off a local (+-8 beat) line
    kk, tt = k[on], beats[on]
    keep = np.ones(len(kk), bool)
    for j in range(len(kk)):
        w = np.abs(kk - kk[j]) <= 8
        if w.sum() >= 4:
            p = np.polyfit(kk[w], tt[w], 1)
            keep[j] = abs(tt[j] - np.polyval(p, kk[j])) < 0.25 * p[0]
    idx = np.nonzero(on)[0][~keep]
    k[idx] = -1
    on = k >= 0
    ks = np.arange(k[on].min(), k[on].max() + 1)
    out = np.interp(ks, k[on], beats[on])
    return out, k


def bar_frames(grid: Grid, rate: int) -> np.ndarray:
    """Frame index of each bar start, plus the end of the last complete bar."""
    bars = grid.bars
    ends = np.append(bars, bars[-1] + grid.bar_period)
    ends = ends[ends <= grid.duration + 1e-6]
    return np.round(ends * rate).astype(np.int64)
