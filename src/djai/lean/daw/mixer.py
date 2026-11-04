"""Mixer: tracks -> buses -> master (DJAI-063/068).

* ``Track``: clips summed -> insert chain -> fader (dB lane) -> pan -> output
  bus; sends (dB lanes, post-fader by default) feed other buses (FX returns).
* ``Bus``: summed inputs -> inserts -> fader -> pan -> output (another bus or
  the master); a bus can also send.
* ``Master``: inserts (e.g. a gentle ``Compressor``) then the offline
  true-peak brickwall (``MasterLimiter``, -3 dBTP, DJAI-068).
* ``Arrangement``: tempo map + tracks + buses + master; validates routing
  (no cycles) and orders buses so each is processed after all its inputs.

Plugin delay compensation (PDC): every channel knows the latency of the
signal arriving at it (``lat_in``) and leaving it (``lat_out`` = ``lat_in`` +
its inserts' latency). Each route into a bus is delayed by the difference to
that bus's latest input, so everything meeting at a sum point is aligned;
automation is evaluated at timeline time (processing frame - latency). The
renderer drops the master's total latency from the start of the output.

Typical deck layout for a DJ set: one bus per deck (its stems as tracks with
a ``DJEQ3`` on the bus), an ``echo`` return bus (``TempoDelay``), a ``verb``
return bus (``Reverb``), fills/one-shots on their own track, master.
"""
from __future__ import annotations

from typing import Iterable

import numpy as np

from .. import SAMPLE_RATE
from .automation import as_lane
from .clips import AudioClip
from .devices import Device, Gain, MasterLimiter, Pan
from .timeline import TempoMap, TimeSpec

MASTER = "master"


class DelayLine:
    """Exact integer delay of ``n`` frames, stateful across calls (PDC)."""

    def __init__(self, n: int):
        self.n = int(n)
        self.buf = np.zeros((self.n, 2))

    def process(self, x: np.ndarray) -> np.ndarray:
        if self.n == 0:
            return x
        ext = np.concatenate((self.buf, x))
        self.buf = ext[len(x):].copy()
        return ext[:len(x)]

    def silent(self) -> bool:
        return self.n == 0 or float(np.abs(self.buf).max()) < 1e-9

    def reset(self):
        self.buf[:] = 0.0


class Channel:
    """Common part of tracks and buses: inserts, fader, pan, sends, output."""

    def __init__(self, name: str, *, inserts: Iterable[Device] = (), fader=0.0, pan=0.0,
                 output: str = MASTER, sends: dict | None = None, pre_fader_sends: bool = False):
        self.name, self.output = name, output
        self.inserts = list(inserts)
        self.fader, self.pan = as_lane(fader, f"{name}.fader"), as_lane(pan, f"{name}.pan")
        self.sends = {k: as_lane(v, f"{name}.send.{k}") for k, v in (sends or {}).items()}
        self.pre_fader_sends = pre_fader_sends

    def send(self, bus: str, level_db) -> "Channel":
        self.sends[bus] = as_lane(level_db, f"{self.name}.send.{bus}")
        return self

    def bind(self, tempo: TempoMap, rate: int) -> None:
        self._gain = Gain(self.fader).bind(tempo, rate)
        self._pan = Pan(self.pan).bind(tempo, rate)
        self._send_gains = {k: Gain(v).bind(tempo, rate) for k, v in self.sends.items()}
        for d in self.inserts:
            d.bind(tempo, rate)
        self.lat_in = 0
        self.comp: dict[str, DelayLine] = {}

    @property
    def chain_latency(self) -> int:
        return int(sum(d.latency for d in self.inserts))

    @property
    def lat_out(self) -> int:
        return self.lat_in + self.chain_latency

    @property
    def comp_out(self) -> int:
        """Compensation delay on the main output route."""
        c = self.comp.get(self.output)
        return c.n if c is not None else 0

    def chain(self, x: np.ndarray, p: int) -> tuple[np.ndarray, dict]:
        """Inserts -> fader -> pan at processing frame ``p``; returns (output,
        {bus: send signal}), both already delay-compensated for their bus."""
        t = p - self.lat_in                       # timeline frame of this signal
        for d in self.inserts:
            x = d.process(x, t)
            t -= d.latency
        pre = x
        x = self._pan.process(self._gain.process(x, t), t)
        src = pre if self.pre_fader_sends else x
        sends = {k: g.process(src, t) for k, g in self._send_gains.items()}
        if self.output in self.comp:
            x = self.comp[self.output].process(x)
        for k in sends:
            if k in self.comp:
                sends[k] = self.comp[k].process(sends[k])
        return x, sends

    def tail_silent(self) -> bool:
        return all(d.tail_silent() for d in self.inserts) and \
            all(c.silent() for c in self.comp.values())

    def sleep(self) -> None:
        for d in self.inserts:
            d.reset()
        for c in self.comp.values():
            c.reset()


class Track(Channel):
    def __init__(self, name: str, clips: Iterable[AudioClip] = (), **kw):
        super().__init__(name, **kw)
        self.clips = list(clips)

    def add(self, clip: AudioClip) -> AudioClip:
        self.clips.append(clip)
        return clip

    def bind(self, tempo, rate):
        super().bind(tempo, rate)
        for c in self.clips:
            c.bind(tempo)
        self.clips.sort(key=lambda c: (c.t0, c.t1))

    @property
    def end_frame(self) -> int:
        return max((c.t1 for c in self.clips), default=0)


class Bus(Channel):
    pass


class Master(Channel):
    def __init__(self, *, inserts: Iterable[Device] = (), fader=0.0,
                 limiter: MasterLimiter | None | str = "default"):
        super().__init__(MASTER, inserts=inserts, fader=fader, output="")
        self.limiter = MasterLimiter(-3.0) if limiter == "default" else limiter


class Arrangement:
    """A song rebuild, a transition or a whole set: tempo map + mixer."""

    def __init__(self, tempo: TempoMap, *, rate: int = SAMPLE_RATE, length: TimeSpec | None = None,
                 tail_s: float = 0.0):
        if tempo.rate != rate:
            raise ValueError("tempo map and arrangement must share the sample rate")
        self.tempo, self.rate = tempo, rate
        self.length, self.tail_s = length, tail_s
        self.tracks: dict[str, Track] = {}
        self.buses: dict[str, Bus] = {}
        self.master = Master()

    def track(self, name: str, **kw) -> Track:
        if name in self.tracks or name in self.buses or name == MASTER:
            raise ValueError(f"duplicate channel {name!r}")
        t = self.tracks[name] = Track(name, **kw)
        return t

    def bus(self, name: str, **kw) -> Bus:
        if name in self.tracks or name in self.buses or name == MASTER:
            raise ValueError(f"duplicate channel {name!r}")
        b = self.buses[name] = Bus(name, **kw)
        return b

    def frame(self, pos: TimeSpec) -> int:
        return self.tempo.frame(pos)

    # ---- validation / ordering ------------------------------------------
    def bus_order(self) -> list[str]:
        """Buses in processing order (every bus after all channels feeding it)."""
        feeds: dict[str, set] = {b: set() for b in self.buses}
        known = set(self.buses) | {MASTER}
        for ch in list(self.tracks.values()) + list(self.buses.values()):
            for dst in [ch.output] + list(ch.sends):
                if dst not in known:
                    raise ValueError(f"{ch.name} routes to unknown bus {dst!r}")
                if dst != MASTER and ch.name in self.buses:
                    feeds[dst].add(ch.name)
        order, state = [], {}

        def visit(b):
            if state.get(b) == 1:
                raise ValueError(f"routing cycle through bus {b!r}")
            if state.get(b) == 2:
                return
            state[b] = 1
            for src in feeds[b]:
                visit(src)
            state[b] = 2
            order.append(b)

        for b in self.buses:
            visit(b)
        return order

    def bind(self) -> list[str]:
        """Bind clips/lanes/devices, compute PDC; returns the bus processing order."""
        for t in self.tracks.values():
            t.bind(self.tempo, self.rate)
        for b in self.buses.values():
            b.bind(self.tempo, self.rate)
        self.master.bind(self.tempo, self.rate)
        order = self.bus_order()
        chans = list(self.tracks.values()) + [self.buses[b] for b in order]
        dests = {**self.buses, MASTER: self.master}
        for name in order + [MASTER]:            # inputs are final before the bus is reached
            dst = dests[name]
            srcs = [c for c in chans if c.output == name or name in c.sends]
            dst.lat_in = max((c.lat_out for c in srcs), default=0)
        for c in chans:
            for k in [c.output] + list(c.sends):
                d = dests[k].lat_in - c.lat_out
                if d < 0:
                    raise RuntimeError("PDC: bus processed before one of its inputs")
                if d:
                    c.comp[k] = DelayLine(d)
        return order

    @property
    def latency(self) -> int:
        """Total master latency (frames) the renderer removes."""
        return self.master.lat_out

    def total_frames(self) -> int:
        if self.length is not None:
            return self.tempo.frame(self.length)
        end = max((t.end_frame for t in self.tracks.values()), default=0)
        return end + int(round(self.tail_s * self.rate))
