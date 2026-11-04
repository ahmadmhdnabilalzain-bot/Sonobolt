"""Clips: audio regions placed on the timeline (DJAI-063).

* ``Source``: random-access stereo audio. ``ArraySource`` wraps an ndarray or
  ``np.memmap`` (float or int16 PCM); ``WavSource`` seeks into a file with
  soundfile (nothing loaded up front); ``LazySource`` materialises on first
  read (used for warped audio) and can be released when the clip is over.
* ``Fade``: length in frames or beats, shapes ``linear``, ``equal_power``
  (sin/cos, constant power across a crossfade), ``scurve`` (raised cosine) and
  ``exp`` (60 dB in dB-linear steps).
* ``AudioClip``: source region [src_start, src_start + length) placed at
  ``start`` (Position or frame), clip gain (dB), fades, optional varispeed or
  bar-wise warp via ``stretch.py``.
* ``SampleClip``: a one-shot (e.g. from ``sounds.SoundLibrary``), anchored at
  its start or so that its *last* sample ends right before an event
  (``anchor="end"``, DJAI-058).

Placement is integer-frame exact: frame ``start + k`` of the timeline plays
source frame ``src_start + k``.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np

from .. import SAMPLE_RATE
from .timeline import Position, TempoMap, TimeSpec

FADE_SHAPES = ("linear", "equal_power", "scurve", "exp")


# --------------------------------------------------------------------------- #
# sources
# --------------------------------------------------------------------------- #

class Source:
    """Random-access stereo audio; ``read(a, b)`` returns (b-a, 2) float64, zero outside."""

    rate = SAMPLE_RATE

    def __len__(self) -> int:
        raise NotImplementedError

    def _read(self, a: int, b: int) -> np.ndarray:   # 0 <= a <= b <= len
        raise NotImplementedError

    def read(self, a: int, b: int) -> np.ndarray:
        n = b - a
        out = np.zeros((n, 2))
        lo, hi = max(a, 0), min(b, len(self))
        if hi > lo:
            out[lo - a:hi - a] = self._read(lo, hi)
        return out

    def release(self) -> None:
        pass


def _stereo64(x: np.ndarray, scale: float = 1.0) -> np.ndarray:
    x = np.asarray(x)
    if x.ndim == 1:
        x = x[:, None]
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    y = x[:, :2].astype(np.float64)
    if scale != 1.0:
        y *= scale
    return y


class ArraySource(Source):
    def __init__(self, data: np.ndarray, rate: int = SAMPLE_RATE):
        self.data = data
        self.rate = rate
        self.scale = 1.0 / 32768.0 if data.dtype == np.int16 else 1.0

    def __len__(self) -> int:
        return len(self.data)

    def _read(self, a, b):
        return _stereo64(self.data[a:b], self.scale)


class WavSource(Source):
    """File-backed source (any soundfile format); reads only what is played."""

    def __init__(self, path: str | Path):
        import soundfile as sf
        self.path = str(path)
        info = sf.info(self.path)
        self.rate, self._n = info.samplerate, info.frames
        self._f = None

    def __len__(self) -> int:
        return self._n

    def _read(self, a, b):
        import soundfile as sf
        if self._f is None:
            self._f = sf.SoundFile(self.path)
        self._f.seek(a)
        return _stereo64(self._f.read(b - a, dtype="float32", always_2d=True))

    def release(self):
        if self._f is not None:
            self._f.close()
            self._f = None


class LazySource(Source):
    """Calls ``factory()`` (-> ndarray) on first read; ``release`` drops the data."""

    def __init__(self, factory: Callable[[], np.ndarray], length: int, rate: int = SAMPLE_RATE):
        self.factory, self._n, self.rate = factory, int(length), rate
        self._data = None

    def __len__(self) -> int:
        return self._n

    def _read(self, a, b):
        if self._data is None:
            self._data = np.asarray(self.factory())
        return _stereo64(self._data[a:b])

    def release(self):
        self._data = None


def as_source(x) -> Source:
    if isinstance(x, Source):
        return x
    if isinstance(x, (str, Path)):
        return WavSource(x)
    return ArraySource(np.asarray(x) if not isinstance(x, np.memmap) else x)


# --------------------------------------------------------------------------- #
# fades
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Fade:
    """Fade of ``frames`` (or ``beats`` via the tempo map) with ``shape``."""
    frames: int | None = None
    beats: float | None = None
    shape: str = "equal_power"

    def __post_init__(self):
        if self.shape not in FADE_SHAPES:
            raise ValueError(f"fade shape must be one of {FADE_SHAPES}")

    def resolve(self, tempo: TempoMap | None, at_frame: int, backwards: bool = False) -> int:
        if self.frames is not None:
            return int(self.frames)
        if self.beats is None or tempo is None:
            return 0
        if backwards:
            b = tempo.beat_at_frame(at_frame) - self.beats
            return at_frame - int(np.rint(tempo.beat_to_seconds(b) * tempo.rate))
        return tempo.beats_to_frames(at_frame, self.beats)


def fade_curve(u: np.ndarray, shape: str) -> np.ndarray:
    """Gain for fade-in progress u in [0, 1] (0 -> silent, 1 -> full)."""
    u = np.clip(u, 0.0, 1.0)
    if shape == "linear":
        return u
    if shape == "equal_power":
        return np.sin(0.5 * np.pi * u)
    if shape == "scurve":
        return 0.5 - 0.5 * np.cos(np.pi * u)
    if shape == "exp":                      # -60 dB .. 0 dB linear in dB, exact 0 at u = 0
        return np.where(u <= 0, 0.0, np.power(10.0, 3.0 * (u - 1.0)))
    raise ValueError(shape)


# --------------------------------------------------------------------------- #
# clips
# --------------------------------------------------------------------------- #

class AudioClip:
    """A source region on the timeline.

    ``start``: Position or frame. ``length``: frames, or ``end`` (Position/frame)
    instead; default = rest of the source. Fade-in sample k (k < N) has gain
    curve(k/N); fade-out sample k of N has curve((N-1-k)/N), so the clip's last
    sample is silent."""

    def __init__(self, source, start: TimeSpec = 0, *, src_start: int = 0,
                 length: int | None = None, end: TimeSpec | None = None, gain_db: float = 0.0,
                 fade_in: Fade | None = None, fade_out: Fade | None = None, name: str = "",
                 anchor: str = "start"):
        self.source = as_source(source)
        self.start, self.src_start = start, int(src_start)
        self._length, self._end = length, end
        self.gain_db, self.fade_in, self.fade_out = float(gain_db), fade_in, fade_out
        self.name, self.anchor = name, anchor
        self.t0 = self.n = None

    # ---- placement ----------------------------------------------------------
    def bind(self, tempo: TempoMap | None) -> "AudioClip":
        at = tempo.frame(self.start) if tempo is not None else int(self.start)
        if self._length is not None:
            n = int(self._length)
        elif self._end is not None:
            n = (tempo.frame(self._end) if tempo is not None else int(self._end)) - at
        else:
            n = len(self.source) - self.src_start
        if self.anchor == "end":        # last sample = at - 1: ends right before the event
            at -= n
        self.t0, self.n = at, max(0, n)
        self.nin = min(self.n, self.fade_in.resolve(tempo, at) if self.fade_in else 0)
        self.nout = min(self.n, self.fade_out.resolve(tempo, at + self.n, backwards=True)
                        if self.fade_out else 0)
        return self

    @property
    def t1(self) -> int:
        return self.t0 + self.n

    def overlaps(self, a: int, b: int) -> bool:
        return self.t0 < b and self.t1 > a

    def gain_envelope(self, k0: int, k1: int) -> np.ndarray | float:
        """Clip gain x fades for clip-local frames [k0, k1)."""
        g = 10 ** (self.gain_db / 20)
        if not (self.nin and k0 < self.nin) and not (self.nout and k1 > self.n - self.nout):
            return g
        k = np.arange(k0, k1)
        env = np.full(len(k), g)
        if self.nin:
            m = k < self.nin
            env[m] *= fade_curve(k[m] / self.nin, self.fade_in.shape)
        if self.nout:
            m = k >= self.n - self.nout
            env[m] *= fade_curve((self.n - 1 - k[m]) / self.nout, self.fade_out.shape)
        return env

    def render_into(self, buf: np.ndarray, a: int) -> None:
        """Add this clip's frames inside [a, a + len(buf)) to ``buf``."""
        b = a + len(buf)
        lo, hi = max(a, self.t0), min(b, self.t1)
        if hi <= lo:
            return
        k0, k1 = lo - self.t0, hi - self.t0
        x = self.source.read(self.src_start + k0, self.src_start + k1)
        env = self.gain_envelope(k0, k1)
        buf[lo - a:hi - a] += x * (env[:, None] if isinstance(env, np.ndarray) else env)

    def release(self) -> None:
        self.source.release()

    # ---- constructors -------------------------------------------------------
    @classmethod
    def from_bars(cls, source, src_bar_frames, src_bar0: int, src_bar1: int, at: Position,
                  tempo: TempoMap, *, warp: str = "auto", tolerance: float = 1e-3,
                  rate: int = SAMPLE_RATE, **kw) -> "AudioClip":
        """Source bars [src_bar0, src_bar1) placed at bar ``at`` of ``tempo``.

        ``src_bar_frames``: source downbeat frames. ``warp="auto"`` copies the
        audio sample-for-sample when every source bar is within ``tolerance``
        (relative) of the timeline bar it lands on, else renders each bar to the
        exact timeline bar length with ``stretch.warp`` (lazily, on first play).
        ``"off"`` always copies; ``"on"`` always warps."""
        sb = np.asarray(src_bar_frames, np.int64)[src_bar0:src_bar1 + 1]
        nb = src_bar1 - src_bar0
        out0 = tempo.frame(at)
        tb = tempo.bar_frames(int(np.floor(at.bar)), int(np.floor(at.bar)) + nb) - \
            tempo.bar_frame(np.floor(at.bar)) + out0
        out_lens = np.diff(tb)
        src_lens = np.diff(sb)
        same = np.all(np.abs(src_lens / out_lens - 1.0) <= tolerance)
        if warp == "off" or (warp == "auto" and same):
            return cls(source, at, src_start=int(sb[0]), length=int(tb[-1] - tb[0]), **kw)
        src = as_source(source)
        bounds, lens = sb.copy(), out_lens.copy()

        def factory():
            from ..stretch import PAD_S, XFADE, warp as _warp
            pad = int(PAD_S * rate) + XFADE
            a0 = max(0, int(bounds[0]) - pad)
            region = src.read(a0, int(bounds[-1]) + pad).astype(np.float32)
            return _warp(region, list(bounds - a0), [int(x) for x in lens], rate)

        lazy = LazySource(factory, int(lens.sum()), rate)
        clip = cls(lazy, at, src_start=0, length=int(lens.sum()), **kw)
        clip.warped = True
        return clip

    @classmethod
    def varispeed(cls, source, ratio: float, start: TimeSpec = 0, *, src_start: int = 0,
                  src_length: int | None = None, rate: int = SAMPLE_RATE, **kw) -> "AudioClip":
        """Turntable-style speed change (pitch follows) by ``ratio`` via libsoxr."""
        src = as_source(source)
        n_src = (len(src) - src_start) if src_length is None else int(src_length)
        n_out = int(round(n_src / ratio))

        def factory():
            from ..stretch import varispeed as _vs
            y = _vs(src.read(src_start, src_start + n_src).astype(np.float32), ratio, rate)
            out = np.zeros((n_out, 2), np.float32)
            out[:min(n_out, len(y))] = y[:n_out]
            return out

        return cls(LazySource(factory, n_out, rate), start, src_start=0, length=n_out, **kw)


class SampleClip(AudioClip):
    """One-shot sample. ``anchor="end"``: its last sample is the frame before ``at``."""

    def __init__(self, pcm, at: TimeSpec, *, gain_db: float = 0.0, anchor: str = "start",
                 name: str = "", fade_out: Fade | None = None):
        super().__init__(pcm, at, gain_db=gain_db, name=name, anchor=anchor, fade_out=fade_out)

    @classmethod
    def from_library(cls, library, category: str, at: TimeSpec, *, seed: int = 0,
                     genre: str | None = None, brightness: float | None = None,
                     gain_db: float = 0.0, anchor: str = "start", rate: int = SAMPLE_RATE
                     ) -> "SampleClip":
        """Deterministic pick from ``sounds.SoundLibrary`` (``library.find``)."""
        if not hasattr(library, "find"):
            from ..sounds import SoundLibrary
            library = SoundLibrary(library)
        entry = library.find(category, genre=genre, brightness=brightness, seed=seed)
        clip = cls(library.load(entry, rate), at, gain_db=gain_db, anchor=anchor,
                   name=f"{category}:{Path(entry.path).stem}")
        clip.entry = entry
        return clip
