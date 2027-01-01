"""What a part's hits were, so that a clipper or a limiter can be judged against them (DJAI-713).

A hit's attack is its first 10 ms over the body from 20 to 120 ms (``mastering``'s measure). The loudness gives way, not
the hits: ``devices_tone.Clip`` and ``devices_master.Master`` both stop where the hits would lose more than they may.
"""
from __future__ import annotations

import numpy as np

from ..mastering import _env_1ms, attack_crest_db, find_onsets

MOST_WINDOWS = 10                   # of 3 s, that the hits are judged on
STRONG_PCT = 70                     # hits this loud or louder among all hits are also judged by themselves


class Hits:
    """What the hits of a mix were, so that what is done to it can be judged against them.

    Judged on up to ``MOST_WINDOWS`` of the loudest 3 s stretches, spread over the part (``samples``): the search for the
    gain then runs the limiter over half a minute instead of the whole song. A short or sparse part is judged whole.
    """

    def __init__(self, x: np.ndarray, keep_db: float, least_crest_db: float, rate: int, at=()):
        """``at``: the frames of the hits that count (kick and snare), where the caller knows them; empty: they are found."""
        self.keep, self.rate, self.bin = keep_db, rate, max(1, int(round(rate / 1000)))
        env, power = self._bins(x, None)
        window = min(3000, len(env))                                    # 3 s of 1 ms bins
        windows = [(a, a + window) for a in range(0, len(env) - window + 1, max(window // 2, 1))] if window else []
        if windows:
            loud = np.array([power[a:b].mean() for a, b in windows])
            windows = [w for w, p in zip(windows, loud) if p >= np.percentile(loud, 70)]
            windows = [windows[i] for i in np.unique(np.linspace(0, len(windows) - 1, min(len(windows), MOST_WINDOWS)).round().astype(int))]
        named = np.unique(np.asarray(at, int) // self.bin)
        found = named[named >= 5] if len(named) else find_onsets(env)
        onsets = np.array([k for k in found if k + 121 < len(env)], int)
        bins = np.unique(np.concatenate([np.arange(a, b) for a, b in windows])) if windows else np.arange(len(env))
        inside = onsets[np.isin(onsets, bins) & np.isin(onsets + 121, bins)]
        if len(inside) < 8:                                             # a short or sparse part: judge every hit it has
            bins, inside = np.arange(len(env)), onsets
        self.samples = (bins[:, None] * self.bin + np.arange(self.bin)).ravel()
        self.windows = [(int(np.searchsorted(bins, a)), int(np.searchsorted(bins, a)) + b - a) for a, b in windows]
        self.onsets = np.searchsorted(bins, inside)
        env, power = env[bins], power[bins]
        # the loud hits (kick, snare, clap) are judged by themselves too: a limiter cuts them, and many quiet ones would hide it
        peaks = np.array([env[k:k + 11].max() for k in self.onsets])
        cut = 0 if len(named) else STRONG_PCT                    # named hits are all loud ones: one median over them
        self.strong = peaks >= np.percentile(peaks, cut) if len(peaks) else np.empty(0, bool)
        self.before = attack_crest_db(env, self.onsets) if len(self.onsets) else np.empty(0)
        came = self._crest(env, power)
        # a mix that came in flatter than the floor is not asked to be peakier than it was
        self.floor = min(least_crest_db, came - (keep_db if came < least_crest_db else 0.0))

    def _bins(self, x: np.ndarray, curve: np.ndarray | None) -> tuple[np.ndarray, np.ndarray]:
        """Peak and mean square of every millisecond, after the limiter's gain ``curve``."""
        n = len(x) // self.bin * self.bin
        env = _env_1ms(x[:n].astype(np.float32), self.rate).astype(np.float64)
        power = np.square(x[:n], dtype=np.float64).mean(axis=1).reshape(-1, self.bin).mean(axis=1)
        if curve is not None:
            g = curve[:n].astype(np.float64).reshape(-1, self.bin)
            env, power = env * g.min(axis=1), power * (g * g).mean(axis=1)
        return env, power

    def _crest(self, env: np.ndarray, power: np.ndarray) -> float:
        got = [20 * np.log10(env[a:b].max() + 1e-12) - 10 * np.log10(power[a:b].mean() + 1e-20) for a, b in self.windows
               if power[a:b].mean() > 1e-12]
        return float(np.median(got)) if got else 0.0

    def cost(self, x: np.ndarray, curve: np.ndarray | None = None) -> tuple[float, float]:
        """``(attack lost by the median hit, peak over average of the loudest stretches)``; ``x`` and ``curve`` are the
        judged ``samples`` only."""
        env, power = self._bins(x, curve)
        if not len(self.onsets):
            return 0.0, self._crest(env, power)
        change = self.before - attack_crest_db(env, self.onsets)
        lost = float(max(np.median(change), np.median(change[self.strong])))
        return lost, self._crest(env, power)

    def kept(self, x: np.ndarray, curve: np.ndarray | None = None) -> bool:
        if self.keep >= 18 and self.floor <= 0:
            return True
        lost, crest = self.cost(x, curve)
        return lost <= self.keep + 0.02 and crest >= self.floor - 0.02
