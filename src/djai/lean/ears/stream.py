"""Bounded-memory access to a rendered mix (DJAI-064: sets of hours).

The critics used to load ``mix.wav`` whole (float32 stereo at the render rate
plus a 22.05 kHz mono and stereo copy) and full-length deck arrays: ~1.3 GB
per hour of mix.  Here every access is a window or a stream:

* ``WavFrames``   -- (frames, 2) float32 view of a WAV file; slices are partial
  reads (``soundfile`` start/stop).
* ``Resampled``   -- the mix at the analysis rate, mono or stereo.  A window is
  resampled from a native window padded by a multiple of the decimation
  factor, so it is bit-identical to slicing the globally resampled signal
  (polyphase phase is preserved; the zero-padded ends are discarded).
* ``HighpassView`` -- the 4 kHz high-passed native mono the click checks use;
  windows are filtered from 4096 samples earlier (the causal filter's start-up
  transient has decayed below float precision by then), the whole-mix 5 ms
  block maxima are streamed with the filter state carried across chunks.
* ``NpyRows``     -- rows of an (n_decks x frames) ``.npy`` read with ``pread``
  (no memory map, so touched pages do not pile up in the resident set).
* ``measure(ctx)`` -- one streaming pass over the mix for every whole-mix
  measure: the three attack envelopes, the dead-air power envelope, the
  EBU short-term loudness curve, integrated loudness of the mix and of each
  song's solo part (pyloudnorm's algorithm, block for block), and the click
  scan.  Filter states are carried across chunks and windowed sums are taken
  over a carried tail, so the numbers equal the whole-array versions (to
  rounding of the running sums).

Memory: chunks of ~24 s plus the per-ms envelopes (3 x 8 bytes x 1000 /s:
~86 MB per hour of mix), independent of what is loaded otherwise.
"""
from __future__ import annotations

import json
import os
import subprocess
import warnings
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import lfilter, resample_poly, sosfilt

from ..discard import ScratchDir
from ..levels import CHUNK as TP_CHUNK, OVERSAMPLE, PAD, _db
from .common import ENV_RATE, SR, band_sos, db, k_filters, k_weight

CHUNK = 1 << 19            # analysis-rate samples per streaming step (~24 s at 22.05 kHz)
NATIVE_CHUNK = 1 << 20     # render-rate frames per streaming step


# --------------------------------------------------------------------------- sources
class WavFrames:
    """Lazy float32 view of a WAV/FLAC file: ``x[a:b]`` reads only frames a..b.

    ``stereo=True`` mirrors what the critics always did with the mix (mono
    repeated to two channels, extra channels dropped); ``stereo=False`` keeps
    the file's channels (``sf.read(always_2d=True)``)."""

    ndim = 2
    dtype = np.dtype(np.float32)

    def __init__(self, path: str | Path, stereo: bool = True):
        self.path = str(path)
        info = sf.info(self.path)
        self.rate = int(info.samplerate)
        self.frames = int(info.frames)
        self.file_channels = int(info.channels)
        self.stereo = stereo
        self.shape = (self.frames, 2 if stereo else self.file_channels)

    def __len__(self) -> int:
        return self.frames

    def read(self, a: int, b: int) -> np.ndarray:
        a, b = max(0, int(a)), min(self.frames, int(b))
        if b <= a:
            return np.zeros((0, self.shape[1]), np.float32)
        x, _ = sf.read(self.path, start=a, stop=b, dtype="float32", always_2d=True)
        if self.stereo:
            if x.shape[1] == 1:
                x = np.repeat(x, 2, axis=1)
            x = np.ascontiguousarray(x[:, :2])
        return x

    def __getitem__(self, key):
        rest = None
        if isinstance(key, tuple):
            key, rest = key[0], key[1:]
        if isinstance(key, slice):
            a, b, step = key.indices(self.frames)
            x = self.read(a, max(a, b))
            if step != 1:
                x = x[::step]
        else:
            i = int(key) + (self.frames if int(key) < 0 else 0)
            x = self.read(i, i + 1)[0]
        return x[(slice(None),) + rest] if rest else x

    def __array__(self, dtype=None, copy=None):
        """Whole file in memory -- only for small inputs / external callers."""
        x = self.read(0, self.frames)
        return x.astype(dtype) if dtype is not None else x


def decoded_wav(src: Path, rate: int) -> tuple[WavFrames, ScratchDir]:
    """Decode an MP3 (or anything FFmpeg reads) to a temporary float WAV on disk,
    exactly as ``audio_io.load`` decodes it (stereo, ``rate``), without holding it. The folder goes when the returned
    object is dropped, through the deletion log if the web app is running (``discard.py``)."""
    tmp = ScratchDir("ears_")
    dst = Path(tmp.name) / "mix.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-acodec", "pcm_f32le",
                    "-ac", "2", "-ar", str(rate), "-rf64", "auto", str(dst)], check=True)
    return WavFrames(dst), tmp


class Resampled:
    """The mix at ``target`` Hz (mono = channel mean first, as ``to_mono``), by window.

    Equals ``resample(to_mono(audio), rate, target)[a:b]`` (or the stereo
    ``resample(audio, ...)``) bit for bit."""

    dtype = np.dtype(np.float32)

    def __init__(self, src: WavFrames, target: int, mono: bool):
        self.src, self.target, self.mono = src, int(target), mono
        rate = src.rate
        g = int(np.gcd(int(rate), int(target)))
        self.up, self.down = int(target) // g, int(rate) // g
        self.same = rate == target
        n_in = src.frames
        self.n = n_in if self.same else n_in * self.up // self.down + bool(n_in * self.up % self.down)
        self.pad = self.down * int(np.ceil(1024 / self.down))      # >> filter half length
        self.shape = (self.n,) if mono else (self.n, 2)
        self.ndim = len(self.shape)

    def __len__(self) -> int:
        return self.n

    def _native(self, a: int, b: int) -> np.ndarray:
        x = self.src.read(a, b)
        return x.mean(axis=1) if self.mono else x

    def native_window(self, i0: int, i1: int):
        """(native frames, offset): the padded native window behind output [i0, i1)
        and the output index of its first resampled sample."""
        if self.same:
            return self.src.read(i0, i1), i0
        q0, q1 = i0 // self.up, -(-i1 // self.up)
        s = max(0, q0 * self.down - self.pad)
        e = min(self.src.frames, q1 * self.down + self.pad)
        return self.src.read(s, e), s * self.up // self.down

    def from_native(self, x: np.ndarray, off: int, i0: int, i1: int, mono: bool) -> np.ndarray:
        if mono:
            x = x.mean(axis=1)
        if self.same:
            return np.asarray(x[i0 - off:i1 - off], np.float32)
        y = resample_poly(x, self.up, self.down, axis=0).astype(np.float32)
        return y[i0 - off:i1 - off]

    def window(self, i0: int, i1: int) -> np.ndarray:
        i0, i1 = max(0, int(i0)), min(self.n, int(i1))
        if i1 <= i0:
            return np.zeros((0,) if self.mono else (0, 2), np.float32)
        x, off = self.native_window(i0, i1)
        return self.from_native(x, off, i0, i1, self.mono)

    def __getitem__(self, key):
        if not isinstance(key, slice):
            raise TypeError("Resampled supports slices only")
        a, b, step = key.indices(self.n)
        x = self.window(a, max(a, b))
        return x[::step] if step != 1 else x

    def __array__(self, dtype=None, copy=None):
        x = self.window(0, self.n)
        return x.astype(dtype) if dtype is not None else x


class HighpassView:
    """``band(audio.mean(axis=1), rate, lo, None, order)`` (causal) by window."""

    WARM = 4096

    def __init__(self, src: WavFrames, lo: float = 4000.0, order: int = 2):
        self.src = src
        self.sos = band_sos(src.rate, lo, None, order)
        self.n = src.frames
        self._blocks: dict = {}

    def __len__(self) -> int:
        return self.n

    def __getitem__(self, key):
        if not isinstance(key, slice):
            raise TypeError("HighpassView supports slices only")
        a, b, _ = key.indices(self.n)
        if b <= a:
            return np.zeros(0)
        s = max(0, a - self.WARM)
        y = sosfilt(self.sos, self.src.read(s, b).mean(axis=1).astype(np.float64))
        return y[a - s:]

    def block_max(self, blk: int) -> np.ndarray:
        """max |hp| per ``blk``-frame block over the first ``n // blk`` blocks (streamed)."""
        if blk in self._blocks:
            return self._blocks[blk]
        nb = self.n // blk
        out = np.zeros(nb)
        zi = np.zeros((self.sos.shape[0], 2))
        step = blk * max(1, NATIVE_CHUNK // blk)
        for a in range(0, nb * blk, step):
            b = min(nb * blk, a + step)
            y, zi = sosfilt(self.sos, self.src.read(a, b).mean(axis=1).astype(np.float64), zi=zi)
            out[a // blk:b // blk] = np.abs(y).reshape(-1, blk).max(axis=1)
        self._blocks[blk] = out
        return out


class NpyRows:
    """Rows of a 2-D C-order ``.npy`` read by offset (``x[k, a:b]``), no memory map."""

    def __init__(self, path: str | Path):
        self.path = str(path)
        with open(self.path, "rb") as f:
            version = np.lib.format.read_magic(f)
            if version == (1, 0):
                shape, fortran, dtype = np.lib.format.read_array_header_1_0(f)
            else:
                shape, fortran, dtype = np.lib.format.read_array_header_2_0(f)
            self.offset = f.tell()
        if fortran or dtype.hasobject or len(shape) not in (1, 2):
            raise ValueError(f"{path}: not a 1-/2-D C-order numeric array")
        shape = tuple(shape) if len(shape) == 2 else (1, int(shape[0]))      # 1-D: one row
        self.shape, self.dtype, self.ndim = shape, dtype, 2

    def __len__(self) -> int:
        return self.shape[0]

    def row(self, k: int, a: int, b: int) -> np.ndarray:
        n = self.shape[1]
        a, b = max(0, min(n, int(a))), max(0, min(n, int(b)))
        if b <= a:
            return np.zeros(0, self.dtype)
        with open(self.path, "rb") as f:
            f.seek(self.offset + (int(k) * n + a) * self.dtype.itemsize)
            return np.fromfile(f, dtype=self.dtype, count=b - a)

    def __getitem__(self, key):
        if not (isinstance(key, tuple) and len(key) == 2):
            raise TypeError("NpyRows supports x[k, a:b] only")
        k, sl = key
        a, b, step = sl.indices(self.shape[1]) if isinstance(sl, slice) else (int(sl), int(sl) + 1, 1)
        x = self.row(k, a, max(a, b))
        return x[::step] if step != 1 else x


class SpanRows:
    """(n_decks x frames) view of the renderer's per-deck span files (``deck_spans.json``:
    each deck's mono signal from ``offset_frames``, zero elsewhere), read like ``NpyRows``."""

    def __init__(self, index: Path, kind: str):
        spec = json.loads(Path(index).read_text())
        root = Path(index).parent
        self.spans = []
        for d in spec["decks"]:
            p = root / d[kind]
            if not p.exists():
                raise FileNotFoundError(p)
            self.spans.append((int(d["offset_frames"]), NpyRows(p)))
        self.dtype = np.dtype(spec.get("dtype", "float32"))
        self.shape, self.ndim = (len(self.spans), int(spec["frames"])), 2

    def __len__(self) -> int:
        return self.shape[0]

    def row(self, k: int, a: int, b: int) -> np.ndarray:
        n = self.shape[1]
        a, b = max(0, min(n, int(a))), max(0, min(n, int(b)))
        out = np.zeros(max(0, b - a), self.dtype)
        off, r = self.spans[int(k)]
        lo, hi = max(a, off), min(b, off + r.shape[1])
        if hi > lo:
            out[lo - a:hi - a] = r.row(0, lo - off, hi - off)
        return out

    def __getitem__(self, key):
        k, sl = key
        a, b, step = sl.indices(self.shape[1])
        x = self.row(k, a, max(a, b))
        return x[::step] if step != 1 else x


def open_deck_signals(out_dir: Path, full_name: str, kind: str):
    """The full-length matrix (``vocal_tracks.npy`` / ``deck_tracks.npy``, short mixes)
    if present, else the per-deck span files of ``deck_spans.json`` (``kind`` "vocal" /
    "track"), else None."""
    m = open_npy(out_dir / full_name)
    if m is not None:
        return m
    idx = out_dir / "deck_spans.json"
    if idx.exists():
        try:
            return SpanRows(idx, kind)
        except (OSError, ValueError, KeyError):
            return None
    return None


def open_npy(path: Path):
    """``NpyRows`` for the deck arrays; falls back to a memory map, None if unreadable."""
    if not path.exists():
        return None
    try:
        return NpyRows(path)
    except (ValueError, OSError):
        pass
    try:
        return np.load(path, mmap_mode="r")
    except ValueError:
        return None


def rows(arr, k: int, a: int, b: int) -> np.ndarray:
    return arr.row(k, a, b) if isinstance(arr, (NpyRows, SpanRows)) else np.asarray(arr[k, a:max(a, b)])


# --------------------------------------------------------------------------- streaming sums
class Windows:
    """Streaming ``(c[min(s_i + w, N)] - c[s_i]) / div`` with ``c`` the running sum of
    squares of a signal fed in consecutive chunks (2-D: per channel).

    ``starts(i0, i1)`` gives the (non-decreasing) window starts s_i for i0 <= i < i1;
    ``hop`` is their mean spacing (only used to locate the last complete window)."""

    def __init__(self, starts, count: int, w: int, n: int, div: float, hop: float, channels: int = 0,
                 dtype=np.float64):
        self.starts, self.count, self.w, self.n, self.div, self.hop = starts, int(count), int(w), int(n), div, hop
        self.out = np.zeros((self.count, channels) if channels else self.count, dtype)
        self.i, self.buf, self.base = 0, None, 0

    def _n_le(self, pos: int) -> int:
        """Number of windows with start <= pos."""
        if pos < 0:
            return 0
        g = int((pos + 1) / self.hop)
        lo, hi = max(0, g - 4), min(self.count, g + 5)
        if lo >= hi:
            return self.count if lo >= self.count else 0
        s = self.starts(lo, hi)
        return lo + int(np.searchsorted(s, pos, side="right"))

    def feed(self, x: np.ndarray, start: int) -> None:
        if self.i >= self.count:
            return
        sq = np.asarray(x, np.float64)
        sq = sq * sq
        if self.buf is None:
            self.buf, self.base = sq, start
        else:
            self.buf = np.concatenate((self.buf, sq))
        end = self.base + len(self.buf)
        j = self.count if end >= self.n else min(self.count, self._n_le(end - self.w))
        if j > self.i:
            s = self.starts(self.i, j)
            e = np.minimum(s + self.w, self.n)
            z = np.zeros((1,) + self.buf.shape[1:])
            c = np.concatenate((z, np.cumsum(self.buf, axis=0)))
            self.out[self.i:j] = (c[e - self.base] - c[s - self.base]) / self.div
            self.i = j
        if self.i < self.count:
            s_next = int(self.starts(self.i, self.i + 1)[0])
            self.buf = self.buf[s_next - self.base:]
            self.base = s_next
        else:
            self.buf = None


class AttackStream:
    """Streaming ``common.attack_env`` (same filter, windows, global p99 reference).

    The 1 ms envelope is the one thing that grows with the mix, so it is kept as
    float32 (43 MB per hour for the three bands instead of 86 MB, plus the p99
    selection copy): a relative rounding of 6e-8, the same order as the running-sum
    rounding the whole-array version itself has (differences ~1e-7, far below any
    threshold; phases are whole milliseconds)."""

    def __init__(self, rate: int, n: int, lo: float, hi: float, smooth_s: float = 0.002):
        self.sos = band_sos(rate, lo, hi, 4)
        self.zi = np.zeros((self.sos.shape[0], 2))
        hop = rate / ENV_RATE
        self.m = int(n / hop)
        k = max(1, int(round(smooth_s * rate)))
        self.win = Windows(lambda i0, i1: (np.arange(i0, i1) * hop).astype(np.int64),
                           max(self.m, 0), k, n, k, hop, dtype=np.float32)

    def feed(self, x64: np.ndarray, start: int) -> None:
        y, self.zi = sosfilt(self.sos, x64, zi=self.zi)
        self.win.feed(y, start)

    def result(self) -> np.ndarray:
        if self.m < 4:
            return np.zeros(max(self.m, 0))
        p = self.win.out
        self.win.out = None
        ref = float(np.percentile(p, 99)) + 1e-12
        prev = None                    # in place, block by block: log, diff (prepend first), rectify
        for lo in range(0, len(p), 1 << 20):
            lg = np.log10(p[lo:lo + (1 << 20)].astype(np.float64) / ref + 1e-4)
            d = np.diff(lg, prepend=lg[0] if prev is None else prev)
            prev = lg[-1]
            p[lo:lo + len(d)] = np.maximum(d, 0.0)
        return p


class Integrated:
    """pyloudnorm ``Meter(rate).integrated_loudness(x[i0:i1])`` for stereo float32 ``x``
    fed in chunks: same K-weighting (float32 between stages), same 400 ms / 75 %
    blocks summed the same way, same gating."""

    T_G, OVERLAP = 0.400, 0.75

    def __init__(self, i0: int, i1: int, rate: int):
        import pyloudnorm  # deferred: pyloudnorm is heavy and only the integrated-loudness pass needs it
        self.rate, self.i0, self.i1 = rate, int(i0), int(i1)
        self.stages = [(f.b, f.a, f.passband_gain) for f in pyloudnorm.Meter(rate)._filters.values()]
        self.zi = [[np.zeros(max(len(a), len(b)) - 1) for _ in range(2)] for b, a, _ in self.stages]
        n = self.i1 - self.i0
        step = 1.0 - self.OVERLAP
        T = n / rate
        self.nb = int(np.round(((T - self.T_G) / (self.T_G * step)))) + 1
        j = np.arange(0, self.nb)
        self.lo = (self.T_G * (j * step) * rate).astype(np.int64)
        self.hi = np.minimum((self.T_G * (j * step + 1) * rate).astype(np.int64), n)
        self.z = np.zeros((2, self.nb))
        self.j, self.buf, self.base, self.n = 0, None, 0, n

    def feed(self, x32: np.ndarray, start: int) -> None:
        a, b = max(start, self.i0), min(start + len(x32), self.i1)
        if b <= a or self.j >= self.nb:
            return
        d = np.array(x32[a - start:b - start], np.float32)
        for (fb, fa, g), zs in zip(self.stages, self.zi):
            for ch in range(2):
                y, zs[ch] = lfilter(fb, fa, d[:, ch], zi=zs[ch])
                d[:, ch] = g * y
        if self.buf is None:
            self.buf, self.base = d, a - self.i0
        else:
            self.buf = np.concatenate((self.buf, d))
        end = self.base + len(self.buf)
        T_g, rate = self.T_G, self.rate
        while self.j < self.nb and self.hi[self.j] <= end:
            lo, hi = self.lo[self.j] - self.base, self.hi[self.j] - self.base
            for ch in range(2):
                self.z[ch, self.j] = (1.0 / (T_g * rate)) * np.sum(np.square(self.buf[lo:hi, ch]))
            self.j += 1
        if self.j < self.nb:
            keep = int(self.lo[self.j])
            self.buf, self.base = self.buf[keep - self.base:], keep

    def result(self) -> float:
        z, nb = self.z, self.nb
        G = [1.0, 1.0, 1.0, 1.41, 1.41]
        Gamma_a = -70.0
        j_range = np.arange(0, nb)
        nch = 2
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=RuntimeWarning)
            l = [-0.691 + 10.0 * np.log10(np.sum([G[i] * z[i, j] for i in range(nch)])) for j in j_range]
        J_g = [j for j, l_j in enumerate(l) if l_j >= Gamma_a]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=RuntimeWarning)
            z_avg_gated = [np.mean([z[i, j] for j in J_g]) for i in range(nch)]
        Gamma_r = -0.691 + 10.0 * np.log10(np.sum([G[i] * z_avg_gated[i] for i in range(nch)])) - 10.0
        J_g = [j for j, l_j in enumerate(l) if (l_j > Gamma_r and l_j > Gamma_a)]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=RuntimeWarning)
            z_avg_gated = np.nan_to_num(np.array([np.mean([z[i, j] for j in J_g]) for i in range(nch)]))
        with np.errstate(divide="ignore"):
            return -0.691 + 10.0 * np.log10(np.sum([G[i] * z_avg_gated[i] for i in range(nch)]))


# --------------------------------------------------------------------------- the pass
class Measures:
    """Whole-mix measures from one streaming pass (see ``measure``)."""

    attack: dict          # "full" | "hf" | "low" -> 1 ms attack envelope (common.attack_env)
    dead_air_power: np.ndarray       # power_env(mono, SR, 0.4, 0.1)
    st_times: np.ndarray             # short_term_lufs(stereo, SR)
    st_lufs: np.ndarray
    integrated_lufs: float | None    # pyloudnorm, whole mix (None when <= 3 s)
    song_lufs: list                  # per deck: pyloudnorm on its solo part, or None
    n: int                           # analysis-rate samples


ATTACKS = {"full": (150.0, 9000.0, 0.002), "hf": (2000.0, 9000.0, 0.002), "low": (30.0, 200.0, 0.005)}


def measure(ctx) -> Measures:
    mono, stereo = ctx.mono, ctx.stereo_sr
    n = mono.n
    att = {k: AttackStream(SR, n, lo, hi, sm) for k, (lo, hi, sm) in ATTACKS.items()}
    w, h = max(1, int(round(0.4 * SR))), max(1, int(round(0.1 * SR)))
    dead = Windows(lambda i0, i1: np.arange(i0, i1, dtype=np.int64) * h,
                   len(range(0, max(1, n - w + 1), h)), w, n, w, h)
    ws, hs = int(3.0 * SR), int(0.25 * SR)
    st_starts = np.arange(0, max(1, n - ws + 1), hs)
    st = Windows(lambda i0, i1: st_starts[i0:i1], len(st_starts), ws, n, ws, hs, channels=2)
    whole = Integrated(0, n, SR) if n > 3 * SR else None
    songs = []
    for d in ctx.timeline.decks:
        a, b = d["solo_s"]
        s0, s1, _ = slice(int(a * SR), int(b * SR)).indices(n)
        songs.append(Integrated(s0, s1, SR) if s1 - s0 > 3 * SR else None)
    feeds = [x for x in [whole, *songs] if x is not None]
    kzi = [None] * len(k_filters(SR))          # K-weighting state carried across chunks
    for i0 in range(0, n, CHUNK):
        i1 = min(n, i0 + CHUNK)
        x, off = stereo.native_window(i0, i1)
        s32 = stereo.from_native(x, off, i0, i1, mono=False)
        m32 = mono.from_native(x, off, i0, i1, mono=True)
        del x
        m64 = np.asarray(m32, np.float64)
        for a in att.values():
            a.feed(m64, i0)
        dead.feed(m64, i0)
        del m64
        st.feed(k_weight(np.asarray(s32, np.float64), SR, zi=kzi), i0)
        for f in feeds:
            f.feed(s32, i0)
    out = Measures()
    out.n = n
    out.attack = {k: a.result() for k, a in att.items()}
    out.dead_air_power = dead.out
    ms = st.out.sum(axis=1)
    out.st_times = (st_starts + ws / 2) / SR
    out.st_lufs = -0.691 + db(ms)
    out.integrated_lufs = float(whole.result()) if whole is not None else None
    out.song_lufs = [float(s.result()) if s is not None else None for s in songs]
    return out


def true_peak_db(src: WavFrames) -> float:
    """``levels.true_peak_db(audio)`` (4x oversampled, same chunks and context) read
    chunk by chunk; the per-frame max over channels is skipped -- it does not change
    the overall max, and it was most of the cost."""
    best, n = 0.0, len(src)
    for a in range(0, n, TP_CHUNK):
        b = min(n, a + TP_CHUNK)
        lo, hi = max(0, a - PAD), min(n, b + PAD)
        seg = src.read(lo, hi)
        up = resample_poly(seg, OVERSAMPLE, 1, axis=0)
        i, j = a - lo, b - lo
        best = max(best, float(np.abs(up[i * OVERSAMPLE:j * OVERSAMPLE]).max(initial=0.0)),
                   float(np.abs(seg[i:j]).max(initial=0.0)))
    return _db(best)


def vocal_overlap(tracks: list[np.ndarray], rate: int, ref_dbs: list[np.ndarray | None],
                  win_s: float = 0.05) -> dict:
    """``mix.vocal_overlap(tracks, rate, refs=...)`` with the reference tracks given as
    their 50 ms dB rows (``window_db``), so a whole deck never has to be loaded."""
    win = int(win_s * rate)
    acts = []
    for t, rdb in zip(tracks, ref_dbs):
        n = len(t) // win
        d = 10 * np.log10(np.mean(t[:n * win].reshape(n, win).astype(np.float64) ** 2, axis=1) + 1e-12)
        if rdb is None or not len(rdb):
            rdb = d
        ref = np.percentile(rdb[rdb > -90], 95) if np.any(rdb > -90) else -90
        acts.append((d > ref - 15) & (d > -45))
    n = min(len(a) for a in acts)
    both = np.sum(np.stack([a[:n] for a in acts]), axis=0) >= 2
    idx = np.nonzero(both)[0]
    return {"seconds": float(both.sum() * win_s),
            "windows": [round(float(i * win_s), 2) for i in idx[:50]],
            "method": "50 ms vocal-stem RMS > p95-15 dB and > -45 dBFS on two decks"}


def window_db(read, n: int, win: int) -> np.ndarray:
    """10 log10(mean square + 1e-12) per ``win``-sample row of a signal of length ``n``
    read in chunks by ``read(a, b)`` (as ``mix.vocal_overlap`` computes its reference)."""
    m = n // win
    out = np.zeros(m)
    step = win * max(1, NATIVE_CHUNK // win)
    for a in range(0, m * win, step):
        b = min(m * win, a + step)
        x = read(a, b)
        out[a // win:b // win] = 10 * np.log10(
            np.mean(x.reshape(-1, win).astype(np.float64) ** 2, axis=1) + 1e-12)
    return out


def rss_mb() -> float:
    """Current resident set of this process (MB), from /proc (Linux) or 0."""
    try:
        with open(f"/proc/{os.getpid()}/status") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) / 1024
    except OSError:
        pass
    return 0.0
