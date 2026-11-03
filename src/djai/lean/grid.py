"""Beat/bar grid from Beat This! estimates.

Method: Beat This! (CPJKU, ``final0``) predicts beats and downbeats. When the
beat sequence fits a constant tempo (residual < ``max_drift_s``) we use the
fitted regular grid, which removes per-beat jitter and lets bars be copied or
stretched exactly. Otherwise the detected beats are kept as-is.

Bar phase = the most common position of predicted downbeats within groups of
``beats_per_bar`` beats. Meter is assumed to be the modal downbeat spacing;
irregular bars (bridges in 2/4 etc.) are not modelled — a stated limitation.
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


def build_grid(beats: np.ndarray, downbeats: np.ndarray, duration: float,
               max_drift_s: float = 0.025, max_outlier_s: float = 0.1,
               min_bar_s: float = 1.5) -> Grid:
    beats = np.asarray(beats, float)
    downbeats = np.asarray(downbeats, float)
    if len(beats) < 16:
        raise ValueError("Too few beats for a bar grid")
    # meter from downbeat spacing in beats
    db_idx = np.array([int(np.argmin(np.abs(beats - t))) for t in downbeats], dtype=np.int64)
    spacing = np.diff(db_idx)
    spacing = spacing[(spacing >= 2) & (spacing <= 7)]
    bpb = int(np.bincount(spacing).argmax()) if len(spacing) else 4
    if bpb == 2:  # Beat This often splits 4/4 bars in half-time feels
        bpb = 4
    # double-time guard: a "bar" much shorter than ~1.5 s (e.g. 166 BPM in 4/4 for a
    # song felt at 83 BPM) makes 8-bar loops only 4 real bars; keep every other
    # beat, choosing the parity that keeps the predicted downbeats.
    halved = False
    med = float(np.median(np.diff(beats)))
    if bpb * med < min_bar_s:
        parity = int(np.bincount(db_idx % 2, minlength=2).argmax()) if len(db_idx) else 0
        beats = beats[parity::2]
        db_idx = np.array([int(np.argmin(np.abs(beats - t))) for t in downbeats], dtype=np.int64)
        halved = True
    # robust constant-tempo fit
    n = np.arange(len(beats))
    keep = np.ones(len(beats), bool)
    for _ in range(3):
        p = np.polyfit(n[keep], beats[keep], 1)
        res = beats - np.polyval(p, n)
        sd = res[keep].std()
        keep = np.abs(res) < max(3 * sd, 0.01)
    drift = float(res[keep].std())
    # a constant-tempo grid also needs nearly every detected beat on it; a whole
    # section off the fit (tempo change, missed bar) must not be hidden as outliers
    # (checked on "Sapés comme jamais": its 6 % off-grid beats sat 37-77 ms late in
    # sparse-drum sections while the drum-stem onsets matched the regular grid)
    regular = (drift < max_drift_s and keep.mean() >= 0.90
               and float(np.abs(res).max()) <= max_outlier_s)
    period = float(p[0])
    if regular:
        first = np.polyval(p, 0)
        kmin = -int(np.floor(first / period))         # extend back to t>=0
        kmax = int(np.floor((duration - first) / period))
        ks = np.arange(kmin, kmax + 1)
        grid_beats = first + ks * period
        grid_beats = grid_beats[(grid_beats >= 0) & (grid_beats < duration)]
        # map detected downbeats to grid indices
        db_grid = np.array([int(np.argmin(np.abs(grid_beats - t))) for t in downbeats])
    else:
        grid_beats = beats
        db_grid = db_idx
    db_grid = np.asarray(db_grid, dtype=np.int64)
    phase = int(np.bincount(db_grid % bpb, minlength=bpb).argmax()) if len(db_grid) else 0
    return Grid(beats=grid_beats, bar_beat_index=phase, beats_per_bar=bpb,
                bpm=60.0 / (period if regular else float(np.median(np.diff(beats)))),
                regular=bool(regular), drift_s=drift, duration=float(duration))


def bar_frames(grid: Grid, rate: int) -> np.ndarray:
    """Frame index of each bar start, plus the end of the last complete bar."""
    bars = grid.bars
    ends = np.append(bars, bars[-1] + grid.bar_period)
    ends = ends[ends <= grid.duration + 1e-6]
    return np.round(ends * rate).astype(np.int64)
