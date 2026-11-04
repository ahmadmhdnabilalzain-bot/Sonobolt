"""Offline chunked renderer (DJAI-063/068).

``render(arrangement)`` processes the timeline in chunks (default 2^18 frames,
~6 s): per chunk every track sums its clips and runs its chain, buses run in
dependency order, the master chain writes the chunk. Device state carries
across chunks, so the result does not depend on the chunk size (tested to
1e-5). Tracks/buses with no input and silent device tails sleep (skipped).
Memory is O(chunk) plus the output, which can be an ``np.memmap`` scratch file
(``scratch=path``) for hour-long sets. The master true-peak limiter
(``levels.master_limit``, -3 dBTP) then runs over the finished output.

Per-channel QA envelopes (post-fader RMS in dB on an absolute grid of
``ENV_BLOCK`` frames, full band and < 150 Hz) let callers check e.g. that two
basslines never play together (DJAI-055/068).
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from .mixer import MASTER, Arrangement

CHUNK = 1 << 18
ENV_BLOCK = 2048            # 46.4 ms at 44.1 kHz
ENV_LOW_HZ = 150.0


@dataclass
class RenderResult:
    audio: np.ndarray                     # (frames, 2) float32 (ndarray or memmap)
    rate: int
    envelopes: dict = field(default_factory=dict)   # name -> {"full_db", "low_db"}
    env_block: int = ENV_BLOCK
    limiter: dict | None = None
    wall_s: float = 0.0
    chunks: int = 0

    @property
    def duration_s(self) -> float:
        return len(self.audio) / self.rate

    @property
    def realtime_x(self) -> float:
        return self.duration_s / max(self.wall_s, 1e-9)

    def env_times(self) -> np.ndarray:
        n = len(next(iter(self.envelopes.values()))["full_db"]) if self.envelopes else 0
        return (np.arange(n) + 0.5) * self.env_block / self.rate

    def write_wav(self, path: str | Path) -> Path:
        import soundfile as sf
        path = Path(path)
        with sf.SoundFile(str(path), "w", self.rate, 2, subtype="FLOAT") as f:
            for a in range(0, len(self.audio), CHUNK):
                f.write(np.asarray(self.audio[a:a + CHUNK], np.float32))
        return path


class _Env:
    """Per-channel QA envelope accumulator on the absolute ``ENV_BLOCK`` grid.

    Full band: exact mean square. Low band (< 150 Hz): the signal is averaged
    over aligned groups of ``DECIM`` frames (boxcar, first null at rate/8) and
    low-passed at the reduced rate -- QA accuracy (~ -30 dB alias rejection)
    at 1/8 of the filtering cost."""
    DECIM = 8

    def __init__(self, n_blocks: int, rate: int, n_frames: int):
        self.n = n_frames
        self.full = np.zeros(n_blocks)
        self.low = np.zeros(n_blocks)
        self.sos = butter(4, ENV_LOW_HZ, "low", fs=rate / self.DECIM, output="sos")
        self.zi = np.zeros((len(self.sos), 2, 2))
        self.pend = np.zeros((0, 2))
        self.pend_at = 0                     # timeline frame of pend[0] (multiple of DECIM)

    def add(self, y: np.ndarray, a: int) -> None:
        """``y`` = frames starting at timeline frame ``a`` (may start < 0 or run past the end)."""
        lo, hi = max(0, -a), min(len(y), self.n - a)
        if hi <= lo:
            return
        y, a = y[lo:hi], a + lo
        first = (-a) % ENV_BLOCK                       # offset of the first block boundary
        starts = np.unique(np.concatenate(([0], np.arange(first if first else ENV_BLOCK,
                                                          len(y), ENV_BLOCK))))
        k0 = a // ENV_BLOCK
        self.full[k0:k0 + len(starts)] += np.add.reduceat((y * y).sum(axis=1) * 0.5, starts)
        # low band on DECIM-frame group means, groups aligned to absolute frames
        D = self.DECIM
        if len(self.pend) and self.pend_at + len(self.pend) != a:   # gap (channel slept)
            pad = np.zeros(((-len(self.pend)) % D, 2))
            self._groups(np.concatenate((self.pend, pad)), self.pend_at)
            self.pend = np.zeros((0, 2))
        if not len(self.pend):
            self.pend_at = a - a % D
            self.pend = np.zeros((a % D, 2))
        buf = np.concatenate((self.pend, y))
        m = len(buf) // D * D
        if m:
            self._groups(buf[:m], self.pend_at)
        self.pend = buf[m:].copy()
        self.pend_at += m

    def _groups(self, buf: np.ndarray, at: int) -> None:
        D = self.DECIM
        g = buf.reshape(-1, D, 2).mean(axis=1)
        lo_band, self.zi = sosfilt(self.sos, g, axis=0, zi=self.zi)
        e = (lo_band * lo_band).sum(axis=1) * 0.5 * D           # energy per group
        blk = (at + np.arange(len(g)) * D) // ENV_BLOCK
        blk = np.clip(blk, 0, len(self.low) - 1)
        np.add.at(self.low, blk, e)

    def sleep(self):
        self.zi[:] = 0.0

    def finish(self, total: int) -> dict:
        if len(self.pend):
            D = self.DECIM
            self._groups(np.concatenate((self.pend, np.zeros(((-len(self.pend)) % D, 2)))),
                         self.pend_at)
            self.pend = np.zeros((0, 2))
        cnt = np.full(len(self.full), float(ENV_BLOCK))
        if total % ENV_BLOCK:
            cnt[-1] = total % ENV_BLOCK
        db = lambda s: (10 * np.log10(s / cnt + 1e-12)).astype(np.float32)
        return {"full_db": db(self.full), "low_db": db(self.low)}


def render(arr: Arrangement, *, chunk: int = CHUNK, limit: bool = True, envelopes: bool = True,
           scratch: str | Path | None = None, progress=None) -> RenderResult:
    """Render ``arr`` to float32 stereo. ``scratch``: memmap file for the output."""
    t_start = time.perf_counter()
    order = arr.bind()
    N = arr.total_frames()
    L = arr.latency                       # PDC: master output lags the timeline by L
    rate = arr.rate
    if scratch is not None:
        out = np.lib.format.open_memmap(str(scratch), mode="w+", dtype=np.float32, shape=(N, 2))
    else:
        out = np.zeros((N, 2), np.float32)
    nb = -(-N // ENV_BLOCK)
    chans = list(arr.tracks.values()) + [arr.buses[b] for b in order] + [arr.master]
    envs = {c.name: _Env(nb, rate, N) for c in chans} if envelopes else {}
    asleep = {c.name: False for c in chans}
    n_chunks = 0
    for a in range(0, N + L, chunk):      # a, b: processing frames (= track timeline)
        b = min(N + L, a + chunk)
        n = b - a
        inputs = {k: np.zeros((n, 2)) for k in list(arr.buses) + [MASTER]}
        live = {k: False for k in inputs}

        def run(ch, x):
            y, sends = ch.chain(x, a)
            inputs[ch.output] += y
            live[ch.output] = True
            for k, s in sends.items():
                inputs[k] += s
                live[k] = True
            if envelopes:
                envs[ch.name].add(y, a - ch.lat_out - ch.comp_out)

        for t in arr.tracks.values():
            active = [c for c in t.clips if c.overlaps(a, b)]
            if not active and t.tail_silent():
                if not asleep[t.name]:
                    t.sleep()
                    if envelopes:
                        envs[t.name].sleep()
                    asleep[t.name] = True
                continue
            asleep[t.name] = False
            x = np.zeros((n, 2))
            for c in active:
                c.render_into(x, a)
                if c.t1 <= b:
                    c.release()
            run(t, x)
        for name in order:
            bus = arr.buses[name]
            if not live[name] and bus.tail_silent():
                if not asleep[name]:
                    bus.sleep()
                    if envelopes:
                        envs[name].sleep()
                    asleep[name] = True
                continue
            asleep[name] = False
            run(bus, inputs[name])
        y, _ = arr.master.chain(inputs[MASTER], a)
        if envelopes:
            envs[MASTER].add(y, a - L)
        o0, o1 = max(0, a - L), b - L
        if o1 > o0:
            out[o0:o1] = y[o0 - (a - L):]
        n_chunks += 1
        if progress is not None:
            progress(b, N)
    lim = None
    if limit and arr.master.limiter is not None and N:
        lim = arr.master.limiter.apply(out, rate)
    for t in arr.tracks.values():
        for c in t.clips:
            c.release()
    env = {k: e.finish(N) for k, e in envs.items()}
    return RenderResult(out, rate, env, ENV_BLOCK, lim, time.perf_counter() - t_start, n_chunks)
