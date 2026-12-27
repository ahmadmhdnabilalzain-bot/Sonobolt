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

Edge cases (DJAI-491): beatless openings/endings are filled at the edge tempo
(``refine_grid``; ``build_grid(extend_edges=True)``); a track made of a few
constant-tempo pieces (a beat break, a tempo step) gets one exact grid per piece
with ``anchors`` (``piecewise_segments``).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view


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
    # --- optional, filled by ``refine_grid`` (DJAI-062); old records load without them
    method: str | None = None         # "constant_fit" | "detections" | "tempo_curve"
    tempo_bpm: list | None = None     # local tempo at every beat (smoothed curve)
    bar_confidence: list | None = None  # 0..1 for every entry of ``bars``
    phase_segments: list | None = None  # [{start_beat, end_beat, phase, votes}] local bar phase
    # --- optional (DJAI-064): explicit beat index of every downbeat when the bar phase
    # shifts mid-song (a bar of 3, 5 or 6 beats at the shift); None = regular bars
    downbeat_index: list | None = None
    # --- optional (DJAI-491): piecewise-constant grid, one entry per constant-tempo piece
    # [{start_beat, start_s, bpm}]; None = one tempo or a continuous tempo curve
    anchors: list | None = None

    def downbeat_beats(self) -> np.ndarray:
        """Beat index (into ``beats``) of every bar downbeat."""
        if self.downbeat_index:
            return np.asarray(self.downbeat_index, np.int64)
        return np.arange(self.bar_beat_index, len(self.beats), self.beats_per_bar)

    def bar_beats(self, k: int) -> np.ndarray:
        """Beat indices of bar k (its length may differ from ``beats_per_bar`` at a shift)."""
        d = self.downbeat_beats()
        j0 = int(d[k])
        j1 = int(d[k + 1]) if k + 1 < len(d) else min(j0 + self.beats_per_bar, len(self.beats))
        return np.arange(j0, j1)

    @property
    def bars(self) -> np.ndarray:
        """Downbeat times of every complete bar (seconds)."""
        return self.beats[self.downbeat_beats()]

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
        known = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in d.items() if k in known})

    def local_bpm(self, t: float) -> float:
        """Tempo at time ``t`` (tempo-curve grids), else the global BPM."""
        if not self.tempo_bpm or len(self.tempo_bpm) != len(self.beats):
            return float(self.bpm)
        return float(np.interp(t, self.beats, self.tempo_bpm))


def _estimate_beats_raw(path: str, checkpoint: str = "final0") -> tuple[np.ndarray, np.ndarray]:
    from beat_this.inference import File2Beats     # deferred: beat_this pulls in torch, only beat tracking needs it

    model = File2Beats(checkpoint_path=checkpoint, device="cpu", dbn=False)
    beats, downbeats = model(str(path))
    return np.asarray(beats, float), np.asarray(downbeats, float)


def estimate_beats(path: str, checkpoint: str = "final0", *, hot_start: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """Beat This beats and downbeats. A file that starts at full level is tracked with 50 ms of silence in front so
    beat 1 is not swallowed (``analysis.timeline.estimate_beats_hot_start``); beats are mapped back. The padding
    info ``{"padded", "pad_ms", ...}`` is left on ``estimate_beats.last_hot_start`` for the caller's record
    (None if the check could not run). ``hot_start=False`` is the plain call."""
    estimate_beats.last_hot_start = None
    if hot_start:
        try:
            from .analysis.timeline import estimate_beats_hot_start      # deferred: analysis imports this module
            b, d, info = estimate_beats_hot_start(path, lambda p: _estimate_beats_raw(p, checkpoint))
            estimate_beats.last_hot_start = info
            return b, d
        except Exception:        # the pre-check must never fail a job: fall back to the plain call
            pass
    return _estimate_beats_raw(path, checkpoint)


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
               min_bar_s: float = 1.5, max_off_run: int = 8, extend_edges: bool = False) -> Grid:
    """Beat/bar grid of one track (see the module docstring).

    Double-time guard: bars shorter than ``min_bar_s`` are halved, so with the default 1.5 s a 4/4 track above
    160 BPM is counted at half tempo (a counting convention, not a detection of the true tempo; pass a smaller
    ``min_bar_s`` to keep 160-180 BPM). ``extend_edges``: also fill a detections grid back to 0 and on to the
    end at the edge tempo (constant fits always span the track; ``refine_grid`` extends by default)."""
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
    if extend_edges and not regular:
        grid_beats, head, _ = extend_beats(grid_beats, float(duration), min_add=bpb)
        phase = (phase + head) % bpb
        votes = np.roll(votes, head % bpb)          # votes are per position counted from the first beat
    return Grid(beats=grid_beats, bar_beat_index=phase, beats_per_bar=bpb,
                bpm=60.0 / beat_s, regular=regular, drift_s=drift, duration=float(duration),
                phase_votes=[int(v) for v in votes],
                method="constant_fit" if regular else "detections")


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


FRAME_S = 0.02                    # Beat This reports beat times on 20 ms frames (50 per second)


def quantised_fit(t: np.ndarray, k: np.ndarray, period: float, t0: float) -> tuple[float, float]:
    """Exact-interval refinement of a line ``t0 + k * period`` for frame-quantised detections.

    Method: a detection rounded to a 20 ms frame pins the true beat to +-10 ms, so the periods for which one line
    passes within 10 ms of every detection form an interval; its middle is returned (least squares on the same
    data is biased by the rounding staircase, up to about 0.1 BPM on a 30 s clip). Limits: applies only when the
    times are whole 20 ms frames apart (a common offset, such as the hot-start pad, is fine) and such a line exists; timing noise beyond the rounding (or one outlier in ``t``)
    leaves no such line and the input (least-squares) values are returned unchanged."""
    t, k = np.asarray(t, float), np.asarray(k, float)
    if len(t) < 16 or np.abs((t - t[0]) / FRAME_S - np.round((t - t[0]) / FRAME_S)).max() > 1e-3:
        return period, t0
    span = max(float(np.ptp(k)), 1.0)
    ps = period + np.linspace(-FRAME_S, FRAME_S, 4001) / span
    r = t[None, :] - ps[:, None] * k[None, :]
    hi, lo = r.max(axis=1), r.min(axis=1)
    ok = np.nonzero(hi - lo <= FRAME_S + 1e-9)[0]
    if not len(ok):
        return period, t0
    p = float(0.5 * (ps[ok[0]] + ps[ok[-1]]))
    r = t - p * k
    q0 = float(0.5 * (r.max() + r.min()))
    if abs(p - period) < 1e-9 and abs(q0 - t0) < 1e-9:      # float noise only: keep the caller's values
        return period, t0
    return p, q0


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
    k = np.round((beats - t0) / period)
    on = np.abs(beats - (t0 + period * k)) < min(0.25 * period, 0.03)
    return quantised_fit(beats[on], k[on], period, t0)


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


def extend_beats(beats: np.ndarray, duration: float, n_edge: int = 64,
                 max_resid_s: float = 0.03, min_add: int = 4) -> tuple[np.ndarray, int, int]:
    """Fill a beat list back to 0 and forwards to ``duration`` at the edge tempo (beatless intro or outro).

    Method: at each end a least-squares line through the last ``n_edge`` beats, halving the window until every beat
    is within ``max_resid_s`` of it (at least 8), extrapolated one period at a time. Returns (beats, number added
    in front, number added at the end); existing beats are not moved. An end missing fewer than ``min_add`` beats
    (one 4/4 bar) is left as it is: a short lead-in is not a beatless stretch. Limits: the music there has no detected
    beat, so tempo and phase are assumed, not heard; a small period error grows with the distance."""
    beats = np.asarray(beats, float)
    if len(beats) < 8:
        return beats, 0, 0

    def edge(seg):
        n = min(n_edge, len(seg))
        while True:
            x = np.arange(n, dtype=float)
            p, t0 = np.polyfit(x, seg[:n], 1)
            if n <= 8 or np.abs(seg[:n] - (t0 + p * x)).max() <= max_resid_s:
                return float(p), float(t0)
            n = max(8, n // 2)

    p, t0 = edge(beats)
    head = np.zeros(0)
    if p > 0:
        head = t0 - p * np.arange(1, int(max(t0, 0.0) / p) + 2)[::-1]
        head = np.maximum(head[(head >= -1e-6) & (head < beats[0] - 0.5 * p)], 0.0)
    q, u0 = edge(-beats[::-1])                        # mirrored: the same fit, read from the end
    tail = np.zeros(0)
    if q > 0:
        tail = -u0 + q * np.arange(1, int(max(duration + u0, 0.0) / q) + 2)
        tail = tail[(tail < duration) & (tail > beats[-1] + 0.5 * q)]
    head = head if len(head) >= min_add else head[:0]
    tail = tail if len(tail) >= min_add else tail[:0]
    return np.concatenate((head, beats, tail)), len(head), len(tail)


def _fit_piece(det: np.ndarray, period: float, t0: float, tol: float) -> tuple[float, float, np.ndarray, np.ndarray]:
    """Refit a line on the detections within ``tol`` of it; returns (period, t0, beat numbers, inlier mask)."""
    for _ in range(3):
        k = np.round((det - t0) / period)
        on = np.abs(det - (t0 + period * k)) < tol
        if on.sum() < 4:
            break
        period, t0 = (float(v) for v in np.polyfit(k[on], det[on], 1))
    k = np.round((det - t0) / period)
    on = np.abs(det - (t0 + period * k)) < tol
    if on.sum() >= 4:
        period, t0 = quantised_fit(det[on], k[on], period, t0)
    return period, t0, k, on


def _same_line(a: dict, b: dict, at: float) -> bool:
    """Two neighbouring pieces are one tempo: at the join (time ``at``) the later line sits on the earlier one's
    beats (phase jump under 60 ms) with the period within 1 %, or at half / double of it -- a tracker that counts
    twice as fast for a while, which the beat list cannot tell from a real x2 change."""
    ratio = b["period"] / a["period"]
    if not any(abs(ratio / r - 1) < 0.01 for r in (0.5, 1.0, 2.0)):
        return False
    short = min(a["period"], b["period"])
    on_b = b["t0"] + b["period"] * np.round((at - b["t0"]) / b["period"])
    jump = on_b - a["t0"]
    return bool(abs(jump - short * np.round(jump / short)) < 0.06)


def _merge_pieces(det: np.ndarray, pieces: list[dict], tol: float, window: int) -> list[dict]:
    """Undo two artefacts of the line follower: a tempo split in two (same line), and a short transition piece
    (< ``window`` beats, e.g. the tracker settling after a jump), which joins the neighbour closer in tempo."""
    pieces = [dict(p) for p in pieces]
    while len(pieces) > 1:
        joins = enumerate(zip(pieces, pieces[1:]))
        same = next((i for i, (a, b) in joins if _same_line(a, b, det[b["first"]])), None)
        short = next((i for i, p in enumerate(pieces) if p["stop"] - p["first"] < window), None)
        if same is None and short is None:
            break
        if same is None:
            near = [j for j in (short - 1, short + 1) if 0 <= j < len(pieces)]
            other = min(near, key=lambda j: abs(np.log(pieces[j]["period"] / pieces[short]["period"])))
            same, keep = min(short, other), pieces[other]
        else:
            keep = max(pieces[same:same + 2], key=lambda p: p["stop"] - p["first"])
        a, b = pieces[same], pieces[same + 1]
        period, t0, _, _ = _fit_piece(det[a["first"]:b["stop"]], keep["period"], keep["t0"], tol)
        pieces[same:same + 2] = [{"first": a["first"], "stop": b["stop"], "period": period, "t0": t0}]
    return pieces


def _beat_numbers(det: np.ndarray, half: int = 8) -> tuple[np.ndarray, np.ndarray]:
    """(kept detections, beat number of each), following tempo jumps of any size. Each interval is counted with
    the median interval of the ``half`` before or the ``half`` after it, whichever explains it better (so the
    first beats after a jump use the new tempo); a detection under 0.6 of both is a double-time hit, dropped."""
    ibi = np.diff(det)
    keep, num, last, count = [0], [0], 0, 0
    for i in range(1, len(det)):
        around = [float(np.median(x)) for x in (ibi[max(0, i - 1 - half):i - 1], ibi[i:i + half]) if len(x)]
        gap = det[i] - det[last]
        usable = [p for p in around if gap >= 0.6 * p]
        if not usable:
            continue
        p = min(usable, key=lambda q: abs(gap / q - max(1.0, np.round(gap / q))))
        count += max(1, int(np.round(gap / p)))
        keep.append(i)
        num.append(count)
        last = i
    return np.asarray(keep), np.asarray(num, float)


def _split_lines(t: np.ndarray, k: np.ndarray, min_len: int, sigma_s: float, penalty: float) -> list[int]:
    """Boundaries of the best piecewise-linear fit ``t ~ k`` (dynamic programming): minimise the sum over pieces
    of squared residuals / ``sigma_s``^2 plus ``penalty`` per piece. O(n^2) on prefix sums."""
    n = len(t)
    x, y = k - k.mean(), t - t.mean()
    pre = [np.concatenate(([0.0], np.cumsum(v))) for v in (x, y, x * x, x * y, y * y)]
    best = np.full(n + 1, np.inf)
    best[0], back = 0.0, np.zeros(n + 1, np.int64)
    for j in range(min_len, n + 1):
        i = np.arange(0, j - min_len + 1)
        m = j - i
        sx, sy, sxx, sxy, syy = (c[j] - c[i] for c in pre)
        vx = np.maximum(sxx - sx * sx / m, 1e-9)
        sse = np.maximum(syy - sy * sy / m - (sxy - sx * sy / m) ** 2 / vx, 0.0)
        cost = best[i] + sse / sigma_s ** 2 + penalty
        a = int(np.argmin(cost))
        best[j], back[j] = cost[a], i[a]
    cuts, j = [], n
    while j > 0:
        cuts.append(j)
        j = int(back[j])
    return [0] + cuts[::-1]


def _is_ramp(pieces: list[dict], step: float = 0.04, floor: float = 0.003) -> bool:
    """Three or more neighbouring pieces whose periods keep moving one way in small steps: a ramp, not breaks."""
    d = np.diff(np.log([p["period"] for p in pieces]))
    return any(floor < abs(u) < step and floor < abs(v) < step and u * v > 0 for u, v in zip(d, d[1:]))


def piecewise_segments(det: np.ndarray, *, tol: float = 0.045, window: int = 16, max_pieces: int = 12,
                       max_rms_s: float = 0.02, max_bend_s: float = 0.022) -> list[dict] | None:
    """Split detected beats into a few constant-tempo pieces (beat break, pause, tempo step), or None.

    Method: number the detections (``_beat_numbers``), take the best piecewise-linear fit of time against beat
    number (``_split_lines``: 8 ms noise, 40 per piece), join pieces on one line or shorter than ``window``, then
    move each boundary to the split that explains both sides best. Accepted only if there are 2..``max_pieces``
    pieces and every one is really constant: at least ``window`` beats, 80 % of its detections (half-beat hits
    apart) on the line, rms <= ``max_rms_s``, no bend (a quadratic fit that explains a fifth of the scatter, or a 16-beat median) above ``max_bend_s``;
    every join is a real break (tempo changes >= 1 % or phase jumps >= 60 ms) and there is no run of small
    one-way tempo steps (``_is_ramp``), so a continuously moving tempo (rubato, a live drummer, a slow ramp)
    returns None. Limits: heuristic thresholds tuned on synthetic
    multi-tempo songs and the tuning half of the AAM set only; sections shorter than
    ``window`` beats are not resolved; pieces off by a whole number of beats at one tempo are one piece.
    Returns ``[{first, stop, period, t0, anchor_s}]`` (detection index range, line, first beat time)."""
    det = np.sort(np.asarray(det, float))
    n = len(det)
    if n < 2 * window:
        return None
    keep, num = _beat_numbers(det)
    if len(keep) < 2 * window:
        return None
    cuts = _split_lines(det[keep], num, 8, 0.008, 40.0)
    pieces = []
    for a, b in zip(cuts, cuts[1:]):
        first = int(keep[a]) if a else 0
        stop = int(keep[b]) if b < len(keep) else n
        period, t0 = (float(v) for v in np.polyfit(num[a:b], det[keep[a:b]], 1))
        period, t0, _, _ = _fit_piece(det[first:stop], period, t0, tol)
        pieces.append({"first": first, "stop": stop, "period": period, "t0": t0})
    pieces = _merge_pieces(det, pieces, tol, window)
    if not 2 <= len(pieces) <= max_pieces or _is_ramp(pieces):
        return None

    def miss(seg, pc):
        k = np.round((seg - pc["t0"]) / pc["period"])
        return np.minimum(np.abs(seg - (pc["t0"] + pc["period"] * k)), tol)

    # move each boundary to the best split, then refit both sides
    for a, b in zip(pieces, pieces[1:]):
        lo = max(a["first"] + window // 2, b["first"] - 16)
        hi = min(b["stop"] - window // 2, b["first"] + 16)
        if hi <= lo:
            return None
        ra, rb = miss(det[lo:hi], a), miss(det[lo:hi], b)
        cost = np.concatenate(([0.0], np.cumsum(ra))) + np.concatenate((np.cumsum(rb[::-1])[::-1], [0.0]))
        s = lo + int(np.argmin(cost))
        a["stop"] = b["first"] = s
    for pc in pieces:
        pc["period"], pc["t0"], _, _ = _fit_piece(det[pc["first"]:pc["stop"]], pc["period"], pc["t0"], tol)
    pieces = _merge_pieces(det, pieces, tol, window)          # moving a boundary can leave a short / split piece
    if len(pieces) < 2 or _is_ramp(pieces):
        return None
    if pieces[0]["first"] > 8 or n - pieces[-1]["stop"] > 8:
        return None
    for pc in pieces:
        seg = det[pc["first"]:pc["stop"]]
        if len(seg) < window:
            return None
        pc["period"], pc["t0"], k, on = _fit_piece(seg, pc["period"], pc["t0"], tol)
        r = seg - (pc["t0"] + pc["period"] * k)
        half = np.abs(np.abs(r) - pc["period"] / 2) < 0.15 * pc["period"]
        if on.sum() < window or on.sum() < 0.8 * (~half | on).sum():
            return None
        x, y = k[on] - k[on].mean(), r[on]
        bend = np.polyval(np.polyfit(x, y, 2), x)
        curved = len(y) >= 48 and np.std(y - bend) < 0.8 * np.std(y)    # a short noisy piece bends by chance
        bins = [np.median(y[j:j + 16]) for j in range(0, len(y) - 15, 16)]
        if (np.sqrt(np.mean(y ** 2)) > max_rms_s or (curved and np.ptp(bend) > 1.5 * max_bend_s)
                or (bins and np.abs(bins).max() > max_bend_s)):
            return None
        pc["anchor_s"] = float(pc["t0"] + pc["period"] * k[on][0])
    if any(_same_line(a, b, det[b["first"]]) for a, b in zip(pieces, pieces[1:])):
        return None                                           # not a real break
    return pieces


def _counting_change(det: np.ndarray, pieces: list[dict], downbeats: np.ndarray) -> bool:
    """True when two neighbouring pieces are one tempo counted two ways: their beat periods are 3:2 or 3:1 and
    the downbeats of both keep the same bar, ``T`` = 2 long beats (compound metre, e.g. 6/8). The tracker may
    also mark every half bar, so a downbeat gap of ``T`` or ``T``/2 counts. A real tempo change moves the
    downbeat spacing with it and does not match. Compares the detected periods, before any double-time rule."""
    downbeats = np.sort(np.asarray(downbeats, float))
    for i in range(len(pieces) - 1):
        short, long = sorted(pc["period"] for pc in pieces[i:i + 2])
        if min(abs(long / short / r - 1.0) for r in (1.5, 3.0)) > 0.02:
            continue
        bar, same = 2.0 * long, []
        for pc in pieces[i:i + 2]:
            span = downbeats[(downbeats >= det[pc["first"]]) & (downbeats <= det[pc["stop"] - 1])]
            per_bar = bar / np.median(np.diff(span)) if len(span) >= 4 else 0.0
            same.append(min(abs(per_bar - 1.0), abs(per_bar - 2.0) / 2.0) < 0.05)
        if all(same):
            return True
    return False


def _piecewise_grid(grid: Grid, det: np.ndarray, downbeats: np.ndarray,
                    min_bar_s: float = 1.5) -> tuple[np.ndarray, list, list] | None:
    """Beats, per-beat BPM and anchors of a piecewise-constant grid over the whole track, or None. Each change
    falls on a beat: the earlier piece stops half a period before the next piece's first beat. Each piece follows
    the grid's double-time rule on its own (bar shorter than ``min_bar_s``: every other beat). The pieces come
    from the detections alone, not from the input grid, which may have dropped a whole tempo section. A change
    of counting only (``_counting_change``) is no tempo change: None, so the single-level grid is kept. Limit:
    a track with both a counting change and a real tempo change also gets None (the tempo curve handles it)."""
    det = np.sort(np.asarray(det, float))
    pieces = piecewise_segments(det)
    if pieces is None:
        return None
    if _counting_change(det, pieces, downbeats):
        return None
    beats, tempo, anchors = [], [], []
    for i, pc in enumerate(pieces):
        p, a = pc["period"], pc["anchor_s"]
        if grid.beats_per_bar * p < min_bar_s:
            p *= 2
        if i == 0:
            a -= p * np.floor(a / p + 1e-6)
        stop = grid.duration if i + 1 == len(pieces) else pieces[i + 1]["anchor_s"] - 0.5 * p
        ts = a + p * np.arange(max(0, int(np.ceil((stop - a) / p))))
        ts = np.maximum(ts[(ts >= -1e-6) & (ts < min(stop, grid.duration))], 0.0)
        if not len(ts):
            return None
        anchors.append({"start_beat": len(beats), "start_s": round(float(ts[0]), 4), "bpm": round(60.0 / p, 5)})
        beats.extend(ts.tolist())
        tempo.extend([round(60.0 / p, 3)] * len(ts))
    return np.asarray(beats), tempo, anchors


def bar_frames(grid: Grid, rate: int) -> np.ndarray:
    """Frame index of each bar start, plus the end of the last complete bar."""
    bars = grid.bars
    ends = np.append(bars, bars[-1] + grid.bar_period)
    ends = ends[ends <= grid.duration + 1e-6]
    return np.round(ends * rate).astype(np.int64)


# --- DJAI-062: tempo-curve grid, local bar phase, per-bar confidence ------------------
#
# ``build_grid`` keeps its behaviour (constant fit or cleaned detections).
# ``refine_grid`` is the opt-in upgrade: call it after ``build_grid`` and before
# ``snap_grid_to_drums``. It
#   1. numbers every detection against the grid (nearest grid beat),
#   2. optionally fuses a second tracker (e.g. Beat This ``small0``) and drum-stem
#      onsets as extra measurements of the same beat (each source's median offset
#      to the main tracker removed first, so latency differences do not shift it),
#   3. smooths one time per beat with a constant-tempo Kalman model plus an
#      RTS backward pass (local tempo = random walk, abrupt tempo steps found from
#      left/right median intervals and allowed by inflating the process noise
#      there; outliers gated iteratively),
#   4. segments the bar phase with a Viterbi pass over the predicted downbeats
#      (a switch costs ``switch_cost`` disagreeing votes), and
#   5. scores every bar 0..1 from downbeat agreement, detection coverage, fit
#      residual, second-tracker agreement and drum-onset agreement.
# On a constant-tempo track the curve stays flat and the regular grid is kept
# (``mode="auto"``) unless the curve explains the detections clearly better.


def drum_onsets(drums: np.ndarray, rate: int, hop_s: float = 0.005,
                min_gap_s: float = 0.05, delta: float = 0.3) -> tuple[np.ndarray, np.ndarray]:
    """Onset times and strengths of a drum stem (log-magnitude spectral flux,
    ~23 ms window, 5 ms hop, peaks above a 1 s moving median + ``delta``*std)."""
    x = drums.mean(axis=1) if drums.ndim == 2 else drums
    x = np.asarray(x, np.float64)
    n_fft = 1 << int(np.round(np.log2(0.023 * rate)))
    hop = max(1, int(round(hop_s * rate)))
    if len(x) < n_fft + hop:
        return np.zeros(0), np.zeros(0)
    nfr = 1 + (len(x) - n_fft) // hop
    win = np.hanning(n_fft)
    prev = None
    flux = np.zeros(nfr)
    for a in range(0, nfr, 2048):
        fr = np.arange(a, min(nfr, a + 2048))
        idx = np.arange(n_fft)[None, :] + hop * fr[:, None]
        mag = np.log1p(100 * np.abs(np.fft.rfft(x[idx] * win, axis=1)))
        if prev is None:
            prev = mag[:1]
        d = np.diff(np.concatenate((prev, mag)), axis=0)
        flux[fr] = np.maximum(d, 0).sum(axis=1)
        prev = mag[-1:]
    w = max(1, int(round(1.0 / hop_s)) // 2)
    pad = np.pad(flux, w, mode="edge")
    med = np.median(sliding_window_view(pad, 2 * w + 1)[::1], axis=1)[:nfr] \
        if nfr < 200_000 else np.full(nfr, np.median(flux))
    thr = med + delta * flux.std()
    g = max(1, int(round(min_gap_s / hop_s / 2)))
    padf = np.pad(flux, g, mode="constant")
    locmax = flux >= sliding_window_view(padf, 2 * g + 1).max(axis=1)
    peaks = np.nonzero(locmax & (flux > thr))[0]
    times = (peaks * hop + n_fft / 2) / rate
    return times, flux[peaks]


def _nearest(ref: np.ndarray, t: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Index of the nearest ``ref`` element for every ``t`` and the distance."""
    ref = np.asarray(ref, float)
    if not len(ref):
        return np.zeros(len(t), np.int64), np.full(len(t), np.inf)
    i = np.clip(np.searchsorted(ref, t), 1, max(1, len(ref) - 1))
    lo = np.abs(t - ref[i - 1])
    hi = np.abs(ref[np.minimum(i, len(ref) - 1)] - t)
    j = np.where(lo <= hi, i - 1, np.minimum(i, len(ref) - 1))
    return j.astype(np.int64), np.minimum(lo, hi)


def assign_to_beats(grid_beats: np.ndarray, det: np.ndarray, tol: float = 0.25) -> np.ndarray:
    """One detection time per grid beat (NaN if none within ``tol`` beat); when
    several detections fall on one beat the closest is kept."""
    grid_beats = np.asarray(grid_beats, float)
    out = np.full(len(grid_beats), np.nan)
    if not len(det) or len(grid_beats) < 2:
        return out
    per = np.gradient(grid_beats)
    j, d = _nearest(grid_beats, np.asarray(det, float))
    ok = d < tol * per[j]
    best = np.full(len(grid_beats), np.inf)
    for jj, dd, t in zip(j[ok], d[ok], np.asarray(det, float)[ok]):
        if dd < best[jj]:
            best[jj], out[jj] = dd, t
    return out


def tempo_change_points(obs: np.ndarray, window: int = 8, min_step: float = 0.035) -> list[int]:
    """Beat numbers where the median beat interval of the ``window`` beats after
    differs from the ``window`` before by more than ``min_step`` (relative):
    abrupt tempo changes (live band, DJ edit, medley). Local maxima only."""
    obs = np.asarray(obs, float)
    n = len(obs)
    ibi = np.full(n, np.nan)
    ibi[1:] = np.diff(obs)                      # NaN where either side is unobserved
    score = np.zeros(n)
    for k in range(window, n - window):
        left, right = ibi[k - window + 1:k + 1], ibi[k + 1:k + window + 1]
        left, right = left[np.isfinite(left)], right[np.isfinite(right)]
        if len(left) >= window // 2 and len(right) >= window // 2:
            # trimmed means: robust to one outlier, finer than a median of
            # frame-quantised (20 ms) intervals
            a = np.sort(left)[1:-1].mean() if len(left) > 3 else np.median(left)
            b = np.sort(right)[1:-1].mean() if len(right) > 3 else np.median(right)
            score[k] = abs(b - a) / max(min(a, b), 1e-6)
    cps = []
    for k in range(1, n - 1):
        if score[k] > min_step and score[k] >= score[k - 1] and score[k] > score[k + 1]:
            if not cps or k - cps[-1] > window:
                cps.append(k)
    return cps


def smooth_beats(obs: np.ndarray, sigma: np.ndarray | float = 0.012,
                 tempo_walk: float = 0.003, phase_walk: float = 0.002,
                 change_points: list[int] | None = None, outlier_s: float = 0.04,
                 iters: int = 3) -> tuple[np.ndarray, np.ndarray, dict]:
    """Kalman + RTS smoothing of one time per beat number (``obs``, NaN where
    unobserved). State = (beat time, beat period); the period follows a random
    walk of ``tempo_walk`` x period per beat, the phase ``phase_walk`` s per beat.
    At ``change_points`` the period may jump by ~15 %. Detections further than
    ``max(outlier_s, 4 x robust sd)`` from the smoothed curve are dropped and the
    pass repeated. Returns (times, periods, info)."""
    obs = np.asarray(obs, float)
    n = len(obs)
    good = np.isfinite(obs)
    if good.sum() < 4:
        raise ValueError("Too few observed beats to smooth")
    sig = np.broadcast_to(np.asarray(sigma, float), (n,)).copy()
    k_obs = np.nonzero(good)[0]
    steps = np.diff(obs[k_obs]) / np.diff(k_obs)
    p0 = float(np.median(steps))
    # linear (not flat) extrapolation before the first / after the last detection
    fill = np.interp(np.arange(n), k_obs, obs[k_obs])
    head, tail = np.arange(n) < k_obs[0], np.arange(n) > k_obs[-1]
    fill[head] = obs[k_obs[0]] - (k_obs[0] - np.arange(n)[head]) * p0
    fill[tail] = obs[k_obs[-1]] + (np.arange(n)[tail] - k_obs[-1]) * p0
    cps = set(change_points or [])
    F = np.array([[1.0, 1.0], [0.0, 1.0]])
    use = good.copy()
    info: dict = {"change_points": sorted(int(c) for c in cps)}
    for it in range(iters):
        xs_f = np.zeros((n, 2)); Ps_f = np.zeros((n, 2, 2))
        xs_p = np.zeros((n, 2)); Ps_p = np.zeros((n, 2, 2))
        x = np.array([fill[0], p0])
        P = np.diag([(0.05 + 0.02 * p0 * k_obs[0]) ** 2, (0.05 * p0) ** 2])
        for k in range(n):
            if k > 0:
                q_t, q_p = phase_walk, tempo_walk * x[1]
                if k in cps:
                    q_t, q_p = 0.05 * x[1], 0.15 * x[1]
                x = F @ x
                P = F @ P @ F.T + np.diag([q_t ** 2, q_p ** 2])
            xs_p[k], Ps_p[k] = x, P
            if use[k]:
                S = P[0, 0] + sig[k] ** 2
                K = P[:, 0] / S
                x = x + K * (obs[k] - x[0])
                P = P - np.outer(K, P[0, :])
            xs_f[k], Ps_f[k] = x, P
        xs = xs_f.copy()
        for k in range(n - 2, -1, -1):
            C = Ps_f[k] @ F.T @ np.linalg.inv(Ps_p[k + 1])
            xs[k] = xs_f[k] + C @ (xs[k + 1] - xs_p[k + 1])
        r = obs - xs[:, 0]
        rg = r[use]
        sd = 1.4826 * float(np.median(np.abs(rg - np.median(rg)))) if len(rg) else 0.0
        lim = max(outlier_s, 4 * sd)
        new_use = good & (np.abs(np.nan_to_num(r, nan=np.inf)) < lim)
        if it == iters - 1 or np.array_equal(new_use, use):
            break
        use = new_use
    resid = r[use]
    info.update(residual_ms=float(np.sqrt(np.mean(resid ** 2)) * 1000) if len(resid) else None,
                outliers=int(good.sum() - use.sum()), used=int(use.sum()))
    return xs[:, 0], np.maximum(xs[:, 1], 1e-3), info


def phase_segments(down_idx: np.ndarray, n_beats: int, bpb: int,
                   switch_cost: float = 4.0) -> list[dict]:
    """Piecewise-constant bar phase (beat index mod ``bpb``) from the beat
    indices of predicted downbeats: Viterbi over the ``bpb`` phases, cost 1 per
    disagreeing downbeat, ``switch_cost`` per phase change. A change marks an
    irregular bar (a 2/4 bar, a dropped/added beat in an edit) or a section the
    tracker counts differently."""
    d = np.unique(np.asarray(down_idx, np.int64))
    d = d[(d >= 0) & (d < n_beats)]
    if not len(d):
        return [{"start_beat": 0, "end_beat": int(n_beats), "phase": 0, "votes": 0, "downbeats": 0}]
    obs = d % bpb
    m = len(d)
    cost = np.zeros((m, bpb))
    back = np.zeros((m, bpb), np.int64)
    cost[0] = (np.arange(bpb) != obs[0]).astype(float)
    for i in range(1, m):
        stay = cost[i - 1]
        best_prev = int(np.argmin(cost[i - 1]))
        switch = cost[i - 1][best_prev] + switch_cost
        for s in range(bpb):
            if stay[s] <= switch:
                cost[i, s], back[i, s] = stay[s], s
            else:
                cost[i, s], back[i, s] = switch, best_prev
            cost[i, s] += float(s != obs[i])
    path = np.zeros(m, np.int64)
    path[-1] = int(np.argmin(cost[-1]))
    for i in range(m - 1, 0, -1):
        path[i - 1] = back[i, path[i]]
    segs = []
    start = 0
    for i in range(1, m + 1):
        if i == m or path[i] != path[i - 1]:
            seg_d = d[start:i]
            segs.append({"start_beat": int(seg_d[0]), "end_beat": int(d[i]) if i < m else int(n_beats),
                         "phase": int(path[start]),
                         "votes": int(np.sum(obs[start:i] == path[start])), "downbeats": int(i - start)})
            start = i
    segs[0]["start_beat"] = 0
    return segs


def _local_phase(segs: list[dict], j: int) -> int:
    for s in segs:
        if s["start_beat"] <= j < s["end_beat"]:
            return s["phase"]
    return segs[-1]["phase"] if segs else 0


def bar_confidence(grid: Grid, det_on_beat: np.ndarray, down_idx: np.ndarray,
                   segs: list[dict] | None = None, alt_on_beat: np.ndarray | None = None,
                   onset_on_beat: np.ndarray | None = None) -> list[dict]:
    """Per-bar evidence (0..1 each) and a weighted confidence:

    * ``downbeat`` 1 = a predicted downbeat on this bar's beat 1; 0.6 = none in
      the bar but the local phase agrees; 0 = the downbeat is predicted on another
      beat of this bar or the local phase disagrees,
    * ``coverage`` share of the bar's beats with a main-tracker detection,
    * ``fit`` 1 / (1 + (rms residual / 20 ms)^2) of those detections,
    * ``second_tracker`` / ``onsets`` share of beats confirmed by an independent
      tracker / a drum onset within 35 ms (only when given).
    Weights 0.3 / 0.2 / 0.2 / 0.15 / 0.15, renormalised over the evidence present."""
    beats, bpb = grid.beats, grid.beats_per_bar
    downs = set(int(i) for i in np.asarray(down_idx, np.int64))
    out = []
    dbi = grid.downbeat_beats()
    for k, t in enumerate(grid.bars):
        j0 = int(dbi[k])
        js = grid.bar_beats(k)
        det = det_on_beat[js]
        have = np.isfinite(det)
        ev = {"coverage": float(have.mean()) if len(js) else 0.0}
        res = (det[have] - beats[js][have]) if have.any() else np.zeros(0)
        ev["fit"] = float(1 / (1 + (np.sqrt(np.mean(res ** 2)) / 0.02) ** 2)) if len(res) else 0.0
        inbar = [j for j in js if j in downs]
        local_ok = segs is None or _local_phase(segs, j0) == j0 % bpb
        if j0 in downs and local_ok:
            ev["downbeat"] = 1.0
        elif inbar or not local_ok:
            ev["downbeat"] = 0.0
        else:
            ev["downbeat"] = 0.6
        w = {"downbeat": 0.3, "coverage": 0.2, "fit": 0.2}
        if alt_on_beat is not None:
            a = alt_on_beat[js]
            ev["second_tracker"] = float(np.mean(np.isfinite(a) & (np.abs(a - beats[js]) < 0.035)))
            w["second_tracker"] = 0.15
        if onset_on_beat is not None:
            o = onset_on_beat[js]
            ev["onsets"] = float(np.mean(np.isfinite(o) & (np.abs(o - beats[js]) < 0.035)))
            w["onsets"] = 0.15
        conf = sum(w[e] * ev[e] for e in w) / sum(w.values())
        out.append({"bar": k, "start_s": round(float(t), 4),
                    "confidence": round(float(conf), 3), **{e: round(v, 3) for e, v in ev.items()}})
    return out


def _spread(d: np.ndarray, window: float = 0.07) -> float:
    """IQR of onset-minus-beat offsets within ``window`` of their median."""
    d = d[np.isfinite(d)]
    if len(d) < 8:
        return float("inf")
    d = d[np.abs(d - np.median(d)) < window]
    return float(np.subtract(*np.percentile(d, [75, 25]))) if len(d) >= 8 else float("inf")


def _fuse(det: np.ndarray, sources, sigma_s: float, info: dict) -> tuple[np.ndarray, np.ndarray]:
    """Weighted per-beat mean of the main tracker and extra sources, each source
    shifted by its median offset to the main tracker (latency); a source more
    than 50 ms from the main detection on a beat is ignored there."""
    num = np.where(np.isfinite(det), det, 0.0)
    wsum = np.isfinite(det).astype(float)
    for name, src, w in sources:
        if src is None:
            continue
        both = np.isfinite(src) & np.isfinite(det)
        if both.sum() < 16:
            continue
        off = float(np.median(src[both] - det[both]))
        info[f"{name}_offset_ms"] = round(off * 1000, 2)
        close = np.isfinite(src) & ~(np.isfinite(det) & (np.abs(src - off - det) > 0.05))
        num += np.where(close, (src - off) * w, 0.0)
        wsum += np.where(close, w, 0.0)
    fused = np.where(wsum > 0, num / np.maximum(wsum, 1e-9), np.nan)
    return fused, sigma_s / np.sqrt(np.maximum(wsum, 1.0))


def refine_grid(grid: Grid, beats: np.ndarray, downbeats: np.ndarray, *,
                alt_beats: np.ndarray | None = None, onsets: np.ndarray | None = None,
                mode: str = "auto", sigma_s: float = 0.012, tempo_walk: float = 0.003,
                min_gain: float = 0.75, switch_cost: float = 4.0,
                arbiter_gain: float = 0.85, extend: bool = True, piecewise: bool = True,
                min_bar_s: float = 1.5) -> tuple[Grid, dict]:
    """Tempo-curve upgrade of a ``build_grid`` result (see the section comment).

    ``mode``: ``"auto"`` uses the smoothed tempo curve for grids that are not
    constant-tempo, and for constant fits only when the curve's residual is below
    ``min_gain`` x the constant-fit residual and that residual is > 12 ms (slow
    drift a single tempo cannot follow). When drum ``onsets`` are given they
    decide instead (split-half check, see ``arbiter`` in info): the curve is used
    only if it brings the onset spread below ``arbiter_gain`` x the input grid's.
    ``"curve"`` always uses the curve; ``"keep"`` never (only adds the
    confidence/phase metadata). Unless ``mode="keep"``, ``piecewise`` replaces
    both with exact constant pieces when ``piecewise_segments`` accepts the
    detections (``method`` stays ``"tempo_curve"``, ``anchors`` set). ``extend``
    fills beatless stretches of a bar or more out to 0 and to the end (``extend_beats``); those bars have no
    detections, so their confidence stays low. Returns (new grid, info)."""
    beats = np.asarray(beats, float)
    downbeats = np.asarray(downbeats, float)
    gb = np.asarray(grid.beats, float)
    det = assign_to_beats(gb, beats)
    alt = assign_to_beats(gb, alt_beats) if alt_beats is not None and len(alt_beats) else None
    ons = assign_to_beats(gb, onsets, tol=0.12) if onsets is not None and len(onsets) else None
    info: dict = {"mode": mode, "input_method": grid.method or ("constant_fit" if grid.regular else "detections")}

    fused, sig = _fuse(det, (("second_tracker", alt, 0.7), ("onsets", ons, 1.0)), sigma_s, info)
    if np.isfinite(fused).sum() < 16:
        info["applied"] = False
        info["reason"] = "too few observed beats"
        return grid, info
    cps = tempo_change_points(fused)
    t_s, p_s, sm = smooth_beats(fused, sigma=sig, tempo_walk=tempo_walk, change_points=cps)
    info.update({f"curve_{k}": v for k, v in sm.items()})
    obs_ok = np.isfinite(det)
    r_in = det[obs_ok] - gb[obs_ok]
    r_cv = det[obs_ok] - t_s[obs_ok]
    def rms(r):   # spread about the median: a constant offset (drum snap) is not misfit
        r = r - np.median(r) if len(r) else r
        r = r[np.abs(r) < 0.06]
        return float(np.sqrt(np.mean(r ** 2))) if len(r) else float("inf")
    info["input_residual_ms"] = round(rms(r_in) * 1000, 2)
    info["curve_vs_detections_ms"] = round(rms(r_cv) * 1000, 2)
    bpm_curve = 60.0 / p_s
    lo, hi = np.percentile(bpm_curve, [5, 95])
    info["tempo_range_bpm"] = [round(float(lo), 2), round(float(hi), 2)]
    use_curve = mode == "curve" or (mode == "auto" and (
        not grid.regular or (rms(r_in) > 0.012 and rms(r_cv) < min_gain * rms(r_in))))
    if mode == "auto" and ons is not None and np.isfinite(ons).sum() >= 64:
        # drum onsets arbitrate (split half, so the judge is not in the fit): a
        # curve fused with the onsets of even bars is compared with the input
        # grid on the onsets of odd bars; the curve must cut the spread
        # (IQR of onset - beat) to ``arbiter_gain`` x the input grid's
        # split by alternating bars, not beats: a drum pattern repeats per bar,
        # so both halves see it (beat parity fails on half-time kick/snare)
        idx = np.arange(len(gb)) // grid.beats_per_bar
        ons_even = np.where(idx % 2 == 0, ons, np.nan)
        f_half, s_half = _fuse(det, (("second_tracker", alt, 0.7), ("onsets", ons_even, 1.0)),
                               sigma_s, {})
        t_half, _, _ = smooth_beats(f_half, sigma=s_half, tempo_walk=tempo_walk,
                                    change_points=tempo_change_points(f_half))
        odd = (idx % 2 == 1) & np.isfinite(ons)
        sp_in, sp_cv = _spread(ons[odd] - gb[odd]), _spread(ons[odd] - t_half[odd])
        info["arbiter"] = {"input_iqr_ms": round(sp_in * 1000, 2), "curve_iqr_ms": round(sp_cv * 1000, 2),
                           "beats": int(odd.sum())}
        use_curve = sp_cv < arbiter_gain * sp_in
    pw = _piecewise_grid(grid, beats, downbeats, min_bar_s) if piecewise and mode != "keep" else None
    new = replace(grid)
    if pw is not None:
        p_beats, p_tempo, anchors = pw
        old_down = gb[min(grid.bar_beat_index, len(gb) - 1)]
        j0 = int(np.argmin(np.abs(p_beats - old_down)))
        det = assign_to_beats(p_beats, beats)
        alt = assign_to_beats(p_beats, alt_beats) if alt is not None else None
        ons = assign_to_beats(p_beats, onsets, tol=0.12) if ons is not None else None
        res = det - p_beats
        res = res[np.isfinite(res)]
        new = replace(grid, beats=p_beats, regular=False, method="tempo_curve", bpm=float(np.median(p_tempo)),
                      bar_beat_index=j0 % grid.beats_per_bar, tempo_bpm=p_tempo, anchors=anchors,
                      drift_s=float(rms(res)), downbeat_index=None)
        info["anchors"] = anchors
        use_curve = True
    elif use_curve:
        keep = (t_s >= 0) & (t_s < grid.duration)
        first = int(np.argmax(keep))
        t_s, bpm_curve = t_s[keep], bpm_curve[keep]
        det, fused = det[keep], fused[keep]
        alt = alt[keep] if alt is not None else None
        ons = ons[keep] if ons is not None else None
        shift = first
        new = replace(grid, beats=t_s, regular=False, method="tempo_curve",
                      bpm=float(np.median(bpm_curve)),
                      bar_beat_index=int((grid.bar_beat_index - shift) % grid.beats_per_bar),
                      tempo_bpm=[round(float(b), 3) for b in bpm_curve],
                      drift_s=float(rms(r_cv)))
    else:
        new.method = info["input_method"]
        new.tempo_bpm = [round(float(b), 3) for b in
                         (np.full(len(gb), grid.bpm) if grid.regular else bpm_curve)]
    if extend and pw is None:
        ext, head, tail = extend_beats(new.beats, grid.duration, min_add=new.beats_per_bar)
        if head or tail:
            pad = lambda a: None if a is None else np.pad(a, (head, tail), constant_values=np.nan)
            det, alt, ons = pad(det), pad(alt), pad(ons)
            new.beats = ext
            new.tempo_bpm = [new.tempo_bpm[0]] * head + new.tempo_bpm + [new.tempo_bpm[-1]] * tail
            new.bar_beat_index = int((new.bar_beat_index + head) % new.beats_per_bar)
            if new.downbeat_index:
                new.downbeat_index = [int(i) + head for i in new.downbeat_index]
            info["extended_beats"] = [head, tail]
    info["applied"] = bool(use_curve)
    # local phase + confidence on the final beats
    j, d = _nearest(new.beats, downbeats)
    per = np.gradient(new.beats) if len(new.beats) > 1 else np.ones(1)
    down_idx = j[d < 0.25 * per[j]] if len(downbeats) else np.zeros(0, np.int64)
    segs = phase_segments(down_idx, len(new.beats), new.beats_per_bar, switch_cost)
    new.phase_segments = segs
    conf = bar_confidence(new, det, down_idx, segs, alt, ons)
    new.bar_confidence = [c["confidence"] for c in conf]
    info["phase_changes"] = len(segs) - 1
    info["low_confidence_bars"] = int(sum(c < 0.5 for c in new.bar_confidence))
    info["mean_bar_confidence"] = round(float(np.mean(new.bar_confidence)), 3) if conf else None
    info["bars"] = conf
    return new, info



# ---------------------------------------------------------------- mid-song bar-phase shifts (DJAI-064)
SHIFT_MIN_MARGIN = 0.2      # phase-vote margin of a 16-bar section that votes another phase
SHIFT_MIN_BEATS = 32        # a re-phased stretch must last at least 8 bars


def confirmed_phase_shifts(vote: dict, bt_segments: list[dict], n_beats: int, bpb: int,
                           min_margin: float = SHIFT_MIN_MARGIN, min_beats: int = SHIFT_MIN_BEATS,
                           down_sets: list | None = None) -> list[dict]:
    """Stretches where the bar phase really differs from the song's phase: a 16-bar
    phase-vote section (``downbeat.decide_phase`` sections) votes phase q with
    margin >= ``min_margin`` AND the Beat This downbeat segments
    (``phase_segments``) have phase q over >= ``min_beats`` beats overlapping it.
    The stretch is the Beat This segment (its start/end are where the tracker's
    downbeats moved), its ends refined to the beat where the trackers' downbeats
    (``down_sets``: beat indices per tracker) best switch phase. Returns
    ``[{start_beat, end_beat, phase, vote_margin, cues}]``."""
    p0 = int(vote["phase"]) % bpb
    out = []
    for seg in bt_segments or []:
        q = int(seg["phase"]) % bpb
        if q == p0 or seg["end_beat"] - seg["start_beat"] < min_beats:
            continue
        secs = [x for x in vote.get("sections", []) if int(x["phase"]) % bpb == q
                and x["margin"] is not None and x["margin"] >= min_margin
                and min(x["end_beat"], seg["end_beat"]) - max(x["start_beat"], seg["start_beat"]) >= min_beats]
        if not secs:
            continue
        a, b = int(seg["start_beat"]), int(min(seg["end_beat"], n_beats))
        cues = ["phase_vote_sections", "beat_this_downbeats"]
        if down_sets:
            a = _switch_beat(a, p0, q, down_sets, bpb, n_beats)
            if b < n_beats:
                b = _switch_beat(b, q, p0, down_sets, bpb, n_beats)
            cues.append("switch beat: tracker downbeat agreement (%d trackers)" % len(down_sets))
        if b - a >= min_beats:
            out.append({"start_beat": a, "end_beat": b, "phase": q,
                        "vote_margin": round(float(max(x["margin"] for x in secs)), 3), "cues": cues})
    return out


def _switch_beat(j_seg: int, p_before: int, p_after: int, down_sets: list, bpb: int, n: int,
                 back: int = 24, fwd: int = 8, win: int = 16) -> int:
    """Beat (= p_after mod bpb) where the downbeats of all trackers best switch from
    phase p_before to p_after: (# downbeats on the expected phase) - (# off it)
    within +-``win`` beats; ties -> nearest the segment boundary."""
    best, best_j = None, j_seg
    lo, hi = max(0, j_seg - back), min(n, j_seg + fwd + 1)
    for j in range(lo, hi):
        if j % bpb != p_after:
            continue
        sc = 0
        for d in down_sets:                       # same span for every candidate: comparable scores
            for x in d:
                if lo - win <= x < hi + win:
                    sc += 1 if x % bpb == (p_before if x < j else p_after) else -1
        key = (sc, -abs(j - j_seg))
        if best is None or key > best:
            best, best_j = key, j
    return int(best_j)


def rebar(grid: Grid, shifts: list[dict]) -> tuple[Grid, list[dict]]:
    """Variable bars: the song's phase outside ``shifts``, each shift's phase
    inside it. At every switch the bar before it gets 5 or 6 beats (phase +1 / +2
    beats) or 3 beats (phase -1), instead of a 1-2 beat stub. Returns the grid
    with ``downbeat_index`` set and the switch bars ``[{bar, beats, at_s}]``."""
    bpb = grid.beats_per_bar
    n = len(grid.beats)
    p0 = grid.bar_beat_index % bpb
    pieces = []          # (start_beat, phase)
    cur = 0
    for sh in sorted(shifts, key=lambda x: x["start_beat"]):
        pieces.append((cur, p0))
        pieces.append((sh["start_beat"], sh["phase"]))
        cur = sh["end_beat"]
    pieces.append((cur, p0))
    downs: list[int] = []
    for (a, ph), (b, _) in zip(pieces, pieces[1:] + [(n, None)]):
        if b <= a:
            continue
        j = a + ((ph - a) % bpb)
        while j < b:
            if downs and j - downs[-1] < bpb:          # switch: avoid a 1-2 beat stub bar
                if j - downs[-1] <= 2 and len(downs) >= 2:
                    downs.pop()                         # merge into the bar before (-> 5/6 beats)
            downs.append(int(j))
            j += bpb
    downs = sorted(set(downs))
    grid.downbeat_index = downs
    grid.bar_beat_index = downs[0]
    odd = [{"bar": k, "beats": int(b - a), "at_s": round(float(grid.beats[a]), 2)}
           for k, (a, b) in enumerate(zip(downs, downs[1:])) if b - a != bpb]
    return grid, odd


def played_bpm(bar_frames, grid, rate: int) -> float:
    """Tempo of the bars a deck actually plays: median bar length of the prepared
    timeline, in the grid's nominal beats per bar.  Songs whose tempo drifts or
    changes (e.g. a faster second half) are blended at the tempo of the part we
    use, not their whole-file average.  Falls back to the grid tempo."""
    b = np.diff(np.asarray(bar_frames, np.float64))
    b = b[b > 0]
    if len(b) < 2:
        return float(grid.bpm)
    med = float(np.median(b[:-1] if len(b) > 2 else b))   # last bar may be partial
    return float(60.0 * grid.beats_per_bar * rate / med)
