"""One track made on its own, so that tracks can be made side by side and kept from one render to the next.

The instrument or the takes, then the channel's strip (the usual chain of its role in the style, or the score's), then its
level is measured, then the filter moves and the booth's effects. A silence cuts the track there: what was played before it
is made apart from what comes after it, so no tail of it comes back. A choke group cuts the same way, at every hit of the
group.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..booth import fx_registry
from ..daw.automation import Lane
from ..daw.timeline import TempoMap
from . import devices, sound_registry, value_moves
from .render_mix import MARGIN_S, band_energies, islands, loudness
from .render_parts import Clock, Note, RenderError, envelope

EDGE_S = 0.003                  # every cut and every take comes and goes over this long
FLOOR = 1e-6                    # -120 dBFS: below this a track is silent
TAIL_S = 6.0                    # room after the last sound for a strip that rings
PACK_GAP_S = 0.5                # a rest longer than this is not kept


@dataclass
class Job:
    """What one track is made of."""
    name: str
    role: str
    clock: Clock
    total: int                              # frames of the whole remix
    bars: int
    sound: sound_registry.Sound | None = None
    values: dict = field(default_factory=dict)
    notes: list[Note] = field(default_factory=list)
    part: str | None = None
    takes: list[dict] = field(default_factory=list)
    strip: list = field(default_factory=list)      # [(kind, settings)] of the channel
    moves: dict = field(default_factory=dict)      # "lowpass" and "highpass" only
    fx: list = field(default_factory=list)
    spans: tuple = ()                              # frames of silence
    chokes: tuple = ()                             # frames at which its group cuts what rings
    cents: float = 0.0                             # the score's tuning, for a drum that has a pitch of its own
    moving: dict = field(default_factory=dict)     # {value of the sound: its points}, at most one


@dataclass
class Built:
    """A made track, before balance, level, duck, pan and width. Only its sounding stretches are kept: a part that plays
    eight bars here and eight there would otherwise hold the rests between them too."""

    start: int                  # frame of the remix at which it begins
    length: int                 # frames from there to where it ends
    runs: np.ndarray            # (k, 2): the stretches kept, as [from, to) counted from ``start``
    data: np.ndarray            # (frames of all runs, 2) float32
    loud: float | None          # LUFS while it plays, before the moves and effects; None: silent
    bands: np.ndarray           # (bars, len(render_mix.BANDS)) mean power of each bar

    @classmethod
    def pack(cls, start: int, x: np.ndarray, loud: float | None, bands: np.ndarray, rate: int) -> Built:
        on = _loud_frames(x) if len(x) else np.arange(0)
        if not len(on):
            return cls(0, 0, np.zeros((0, 2), np.int64), np.zeros((0, 2), np.float32), loud, bands)
        gaps = np.flatnonzero(np.diff(on) > PACK_GAP_S * rate)
        runs = np.stack((np.concatenate((on[:1], on[gaps + 1])), np.concatenate((on[gaps], on[-1:])) + 1), axis=1)
        return cls(start, int(runs[-1, 1]), runs, np.concatenate([x[a:b] for a, b in runs]).astype(np.float32), loud, bands)

    @property
    def audio(self) -> np.ndarray:
        """(length, 2) float32, a new array each time."""
        out, at = np.zeros((self.length, 2), np.float32), 0
        for a, b in self.runs:
            out[a:b] = self.data[at:at + b - a]
            at += b - a
        return out

    @property
    def end(self) -> int:
        return self.start + self.length

    @property
    def nbytes(self) -> int:
        return self.data.nbytes + self.bands.nbytes


def _edges(x: np.ndarray, into: int, out_of: int) -> np.ndarray:
    for n, view in ((min(into, len(x)), x), (min(out_of, len(x)), x[::-1])):
        if n > 0:
            view[:n] *= (0.5 - 0.5 * np.cos(np.pi * (np.arange(n) + 0.5) / n)).astype(x.dtype)[:, None]
    return x


def _loud_frames(x: np.ndarray) -> np.ndarray:
    return np.flatnonzero(np.maximum(np.abs(x[:, 0]), np.abs(x[:, 1])) > FLOOR)


def _between(cuts, lo: int, total: int) -> list[tuple[int, int]]:
    """The stretches of [lo, total) that the cuts make: each is made and processed on its own."""
    places = [lo, *sorted({a for a in cuts if lo < a < total}), total]
    return list(zip(places, places[1:]))


def _silent_at(job: Job, frame: int) -> bool:
    return any(a <= frame < b for a, b in job.spans)


def _put(buf: np.ndarray, x: np.ndarray, at: int, until: int, edge: int) -> None:
    """Add ``x`` at frame ``at``; cut (with a short fade) at ``until``."""
    n = min(len(x), until - at)
    if n <= 0:
        return
    piece = np.array(x[:n], np.float32)
    if n < len(x):
        _edges(piece, 0, edge)
    buf[at:at + n] += piece


def _make(job: Job, events: list, values: dict, at: int = 0) -> np.ndarray:
    """``at``: the frame of the remix at which ``events`` begin."""
    try:
        if job.moving:
            ((value, points),) = job.moving.items()
            x = value_moves.play(job.sound, events, job.clock.rate, values, value, lambda n: envelope(points, at, at + n, job.clock),
                                 min(p[1] for p in points), max(p[1] for p in points))
        else:
            x = np.asarray(job.sound.make(events, job.clock.rate, values), np.float32)
    except Exception as exc:  # noqa: BLE001 - whatever an instrument raises, the track's name goes with it
        raise RenderError(f"track {job.name!r}: {job.sound.name} could not play: {type(exc).__name__} {exc}") from exc
    if x.ndim != 2 or x.shape[1] != 2 or not np.isfinite(x).all():
        raise RenderError(f"track {job.name!r}: {job.sound.name} returned no finite (frames, 2) audio")
    return x


def _tuned(job: Job) -> dict:
    """The sound's values, a drum's own ``tune`` (Hz of a kick's fundamental, else semitones) moved by the score's cents."""
    values, param = job.sound.values(job.values), job.sound.params.get("tune")
    if job.sound.kind == "drum" and param is not None and job.cents:
        new = values["tune"] * 2 ** (job.cents / 1200) if "Hz" in param.words else values["tune"] + job.cents / 100
        values["tune"] = float(np.clip(new, param.low, param.high))
    return values


def _play_sound(job: Job, buf: np.ndarray) -> None:
    import soxr

    rate, edge = job.clock.rate, int(EDGE_S * job.clock.rate)
    steady = job.role in ("kick", "bass")       # every hit the same, so that kick and bass add the same way every time
    values = _tuned(job)
    # A drum is made in one piece and shut by the gate below: making it anew between two hits of its group costs a synthesis
    # a hit. A drum that cuts its own ring does that inside the part. Notes are made anew after every cut.
    gated = job.sound.kind == "drum"
    for c0, c1 in _between([*(a for a, _ in job.spans), *(() if gated else job.chokes)], 0, job.total):
        here = [(k, n) for k, n in enumerate(job.notes) if c0 <= n.start < c1 and not _silent_at(job, n.start)]
        for semis in sorted({n.semis for _, n in here}):
            # hits moved in pitch are made together and then played faster or slower: their places are stretched to match
            some = [(k, n) for k, n in here if n.semis == semis]
            first, speed = some[0][1].start, 2 ** (semis / 12)
            events = [sound_registry.Event((n.start - first) * speed / rate, n.length, n.pitch, n.velocity, 0 if steady else k)
                      for k, n in some]
            x = _make(job, events, values, first)
            if semis:
                x = np.asarray(soxr.resample(x, rate * speed, rate), np.float32)
            _put(buf, x, first, c1, edge)
    if gated and job.chokes:
        own = sorted({n.start for n in job.notes})
        for cut in job.chokes:
            k = int(np.searchsorted(own, cut))
            if k < len(own) and own[k] == cut:        # its own hit: the new one must sound
                continue
            until = own[k] if k < len(own) else job.total
            _edges(buf[max(cut - edge, 0):cut], 0, edge)
            buf[cut:until] = 0


def _play_takes(job: Job, material, buf: np.ndarray) -> None:
    clock, edge = job.clock, int(EDGE_S * job.clock.rate)
    starts = sorted(clock.frame(float(p["at"])) for p in job.takes)
    for play in job.takes:
        a, b = (float(v) for v in play["take"])
        stretch, at = float(play.get("stretch", 1)), float(play["at"])
        start = clock.frame(at)
        frames = clock.frame(at + (b - a) * stretch) - start
        try:
            x = np.array(material.take(job.part, a, b, clock.bpm, stretch=stretch, pitch=float(play.get("pitch", 0))), np.float32)
        except Exception as exc:  # noqa: BLE001
            raise RenderError(f"track {job.name!r}: take {play['take']} of {job.part!r} failed: {type(exc).__name__} {exc}") from exc
        if x.ndim != 2 or x.shape[1] != 2 or abs(len(x) - frames) > 0.005 * clock.rate:
            raise RenderError(f"track {job.name!r}: take {play['take']} is {len(x)} frames long, asked for {frames}")
        x = np.concatenate((x, np.zeros((max(frames - len(x), 0), 2), np.float32)))[:frames]
        x *= np.float32(10 ** (float(play.get("gain", 0)) / 20))
        into, out_of = (list(play.get("fade") or []) + [0, 0])[:2]
        _edges(x, max(edge, clock.frames_of_beats(float(into))), max(edge, clock.frames_of_beats(float(out_of))))
        # another of its choke group cuts it until it plays again itself
        cut = next((c for c in job.chokes if start < c < start + frames and c not in starts), None)
        _put(buf, x, start, job.total if cut is None else cut, edge)
    for a, b in job.spans:          # the song goes on under a silence: it is only not heard there
        gone = buf[max(a - edge, 0):a]
        _edges(gone, 0, len(gone))
        buf[a:b] = 0
        _edges(buf[b:b + edge], len(buf[b:b + edge]), 0)


def _moved(job: Job, x: np.ndarray, at: np.ndarray) -> np.ndarray:
    """``x``, whose frames are the remix's frames ``at``, through the filter moves."""
    for what in ("highpass", "lowpass"):
        if what in job.moves and len(at):
            curve = envelope(job.moves[what], int(at[0]), int(at[-1]) + 1, job.clock, hz=True)[at - at[0]]
            x = devices.strip("move", what=what, curve=curve).process(x, 0)
    return x


def _booth_fx(job: Job) -> list:
    def lane_of(points: list, hz: bool) -> Lane:
        values = envelope(points, 0, job.total, job.clock, hz=hz)
        return Lane([(int(i), float(values[i])) for i in range(0, job.total, 128)])

    return [fx_registry.make(item, job.clock.frame, lane_of) for item in job.fx]


def _strip(job: Job, x: np.ndarray) -> np.ndarray:
    if not job.strip:
        return x
    try:
        chain = devices.chain(*job.strip)
        return np.asarray(chain.process(x, 0), np.float64)
    except (ValueError, TypeError) as exc:
        raise RenderError(f"track {job.name!r}: strip: {exc}") from exc


def build(job: Job, material) -> Built:
    rate, total = job.clock.rate, job.total
    buf = np.zeros((total, 2), np.float32)
    if job.sound is not None:
        _play_sound(job, buf)
    else:
        _play_takes(job, material, buf)
    sounding = _loud_frames(buf)
    nothing = np.zeros((job.bars, len(band_energies(np.zeros(2), rate))), np.float32)
    if not len(sounding):
        return Built.pack(0, buf[:0], None, nothing, rate)
    lo = max(int(sounding[0]) - int(MARGIN_S * rate), 0)
    ring = TAIL_S if any(kind in ("reverb", "echo", "chain", "parallel") for kind, _ in job.strip) else MARGIN_S
    hi = total if job.fx else min(int(sounding[-1]) + int(ring * rate), total)
    where = islands(buf[lo:hi], rate, ring)
    packed = _strip(job, np.array(buf[lo:hi][where], np.float64))
    del buf
    loud = loudness(packed, rate)
    x = np.zeros((hi - lo, 2))
    x[where] = _moved(job, packed, where + lo)
    del packed
    if job.fx:
        tempo = TempoMap.constant(job.clock.bpm, job.bars + 8)
        chain = _booth_fx(job)
        for c0, c1 in _between([a for a, _ in job.spans], lo, total):
            c1 = min(c1, hi)
            if c1 <= c0:
                continue
            y = x[c0 - lo:c1 - lo]
            for device in chain:
                y = device.bind(tempo, rate).process(y, c0)
            if c1 < hi:
                y = _edges(np.array(y), 0, int(EDGE_S * rate))
            x[c0 - lo:c1 - lo] = y
    for a, b in job.spans:          # whatever a filter or an echo would carry on is cut too
        x[max(a - lo, 0):max(b - lo, 0)] = 0
    on = _loud_frames(x)
    if not len(on):
        return Built.pack(0, x[:0], None, nothing, rate)
    x = x[on[0]:on[-1] + 1].astype(np.float32)
    start = lo + int(on[0])
    bands = nothing
    for bar in range(job.bars):
        a, b = job.clock.frame(bar + 1), job.clock.frame(bar + 2)
        i, j = max(a - start, 0), min(b - start, len(x))
        if j > i:
            bands[bar] = band_energies(x[i:j].mean(axis=1), rate) * (j - i) / (b - a)
    return Built.pack(start, x, loud, bands, rate)
