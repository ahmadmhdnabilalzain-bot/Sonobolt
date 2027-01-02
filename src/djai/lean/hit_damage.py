"""What a build did to the song's low drum hits: missing, weaker, or given a second hit (DJAI-538, 662).

Every strong low hit of the untouched song is looked for in the finished file at the place the build's own time map puts
it. The readings and limits are those of the song check (``song_check.plain.compare_kicks``), which finds the place by
ear instead of from the map; the two are to be made one when both are merged. Limits: a kick gone under a hat that stays
is read by its low end only where no stroke is left; a second hit closer than ``CLOSE_S`` melts into the first.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.ndimage import maximum_filter1d
from scipy.signal import butter, sosfiltfilt

LOW_HZ, CLICK_HZ = (35.0, 150.0), (1500.0, 6000.0)
ENV_RATE = 1000
CLOSE_S, NEAR_S, TAIL_SLACK_S = 0.030, 0.025, 0.012
STRONG, GHOST, SECOND = 0.5, 0.15, 0.2
WEAK_DB, GONE_DB = -4.0, -12.0


@dataclass(frozen=True)
class Damage:
    compared: int
    missing: int
    weaker: int
    doubled: int

    @property
    def total(self) -> int:
        return self.missing + self.weaker + self.doubled


class _Band:
    """One band's level, ``ENV_RATE`` a second or a little more, and the hits read from it."""

    def __init__(self, mono: np.ndarray, rate: int, band: tuple[float, float], size_s: float) -> None:
        size, hop = int(size_s * rate), rate // ENV_RATE
        filtered = sosfiltfilt(butter(4, band, "bandpass", fs=rate, output="sos"), mono)
        padded = np.pad(filtered, size // 2)        # a whole song: in place, or six copies of it are held at once
        del filtered
        np.square(padded, out=padded)
        total = np.zeros(len(padded) + 1)
        np.cumsum(padded, out=total[1:])
        del padded
        self.env = np.sqrt(np.maximum(total[size::hop] - total[:-size:hop], 0) / size)
        self.step = hop / rate

    def rises(self, least: float) -> np.ndarray:
        step = int(0.015 * ENV_RATE)
        padded = np.pad(self.env, step)
        rise = np.maximum(padded[2 * step:] - padded[:-2 * step], 0)
        if not rise.any():
            return np.zeros(0)
        top = rise == maximum_filter1d(rise, 2 * int(CLOSE_S * ENV_RATE) + 1)
        usual = np.percentile(rise[top & (rise > 0.1 * rise.max())], 75)
        at = np.flatnonzero(top & (rise > least * usual))
        return at[np.diff(at, prepend=-10) > 1] * self.step

    def peak(self, at_s: float) -> float:
        a = max(0, int((at_s - 0.02) / self.step))
        return float(self.env[a : a + int(0.08 / self.step)].max(initial=0.0))


def _tail(ours: _Band, theirs: _Band, place: float, hit: float, gain: float) -> float:
    """How far a band stands over the source's in the 150 ms after a hit."""
    slack, begin, end = (int(round(s / ours.step)) for s in (TAIL_SLACK_S, 0.015, 0.15))
    i, j = int(place / ours.step), int(hit / ours.step)
    if j < slack or i + end > len(ours.env) or j + end + slack >= len(theirs.env):
        return 0.0
    cover = np.lib.stride_tricks.sliding_window_view(theirs.env[j + begin - slack : j + end + slack], 2 * slack + 1).max(axis=1)
    return float((ours.env[i + begin : i + end] / max(gain, 1e-9) - cover).max())


def read(file: np.ndarray, source: np.ndarray, drums: np.ndarray, rate: int, source_s: np.ndarray,
         file_s: np.ndarray) -> Damage:
    """``source_s[i]`` of the untouched song plays at ``file_s[i]`` of the finished file, straight between. ``drums``:
    the source's own. Audio mono or stereo."""
    mono = lambda x: np.asarray(x.mean(axis=1) if x.ndim == 2 else x, float)      # noqa: E731
    file, source, drums = mono(file), mono(source), mono(drums)
    source_s, file_s = np.asarray(source_s, float), np.asarray(file_s, float)
    order = np.argsort(source_s, kind="stable")
    source_s, file_s = source_s[order], file_s[order]
    low = [_Band(x, rate, LOW_HZ, 0.03) for x in (file, source)]
    click = [_Band(x, rate, CLICK_HZ, 0.01) for x in (file, source)]
    hits = _Band(drums, rate, LOW_HZ, 0.03).rises(STRONG)
    hits = hits[(hits >= source_s[0]) & (hits < source_s[-1])] if len(source_s) else hits[:0]
    places = np.interp(hits, source_s, file_s)
    if not len(hits):
        return Damage(0, 0, 0, 0)
    got = np.array([low[0].peak(p) for p in places])
    want = np.array([low[1].peak(h) for h in hits])
    gain = float(np.median(got / np.maximum(want, 1e-9)))
    db = 20 * np.log10(np.maximum(got, 1e-9) / np.maximum(want * gain, 1e-9))
    struck = np.array([click[0].peak(p) for p in places]), np.array([click[1].peak(h) for h in hits])
    click_gain = float(np.median(struck[0] / np.maximum(struck[1], 1e-9)))
    stroke = 20 * np.log10(np.maximum(struck[0], 1e-9) / np.maximum(struck[1] * click_gain, 1e-9)) > WEAK_DB
    second = [_tail(low[0], low[1], p, h, gain) > SECOND * w and _tail(click[0], click[1], p, h, click_gain) > SECOND * s
              for p, h, w, s in zip(places, hits, want, struck[1], strict=True)]
    return Damage(len(hits), int(np.sum((db <= GONE_DB) & ~stroke)), int(np.sum((db > GONE_DB) & (db <= WEAK_DB) & ~stroke)),
                  int(np.sum(second)))
