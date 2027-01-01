"""One track made on its own, so that tracks can be made side by side and kept from one render to the next.

The instrument or the takes, then the channel's fixed cleaning (what is not kick or bass loses its low end, the low end is
mono), then its level is measured, then the filter moves and the booth's effects. A silence cuts the track there: what was
played before it is made apart from what comes after it, so no tail of it comes back.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.signal import butter, sosfiltfilt

from ..booth import fx_registry
from ..daw.automation import Lane
from ..daw.devices import Filter
from ..daw.timeline import TempoMap
from . import sound_registry
from .render_mix import band_energies, loudness
from .render_parts import Clock, Note, RenderError, envelope

EDGE_S = 0.003                  # every cut and every take comes and goes over this long
FLOOR = 1e-6                    # -120 dBFS: below this a track is silent
MARGIN_S = 0.5                  # room before the first sound for the zero-phase filters
MONO_BELOW_HZ = 120.0
# what a channel keeps of the low end: the room for kick and bass (a channel strip's high-pass)
HIGH_PASS_HZ = {"kick": 25.0, "bass": 28.0, "snare": 90.0, "hats": 250.0, "percussion": 120.0, "chords": 140.0, "lead": 150.0,
                "texture": 200.0, "voice": 90.0, "song": 30.0, "fx": 60.0}
OPEN_LP, OPEN_HP = 19000.0, 20.0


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
    moves: dict = field(default_factory=dict)      # "lowpass" and "highpass" only
    fx: list = field(default_factory=list)
    spans: tuple = ()                              # frames of silence


@dataclass
class Built:
    start: int                  # frame of audio[0]
    audio: np.ndarray           # (frames, 2) float32, before balance, level, duck, pan and width
    loud: float | None          # LUFS while it plays, before the moves and effects; None: silent
    bands: np.ndarray           # (bars, len(render_mix.BANDS)) mean power of each bar

    @property
    def end(self) -> int:
        return self.start + len(self.audio)

    @property
    def nbytes(self) -> int:
        return self.audio.nbytes + self.bands.nbytes


def _edges(x: np.ndarray, into: int, out_of: int) -> np.ndarray:
    for n, view in ((min(into, len(x)), x), (min(out_of, len(x)), x[::-1])):
        if n > 0:
            view[:n] *= (0.5 - 0.5 * np.cos(np.pi * (np.arange(n) + 0.5) / n)).astype(x.dtype)[:, None]
    return x


def _loud_frames(x: np.ndarray) -> np.ndarray:
    return np.flatnonzero(np.maximum(np.abs(x[:, 0]), np.abs(x[:, 1])) > FLOOR)


def _segments(job: Job, lo: int = 0) -> list[tuple[int, int]]:
    """The stretches of [lo, total) that begin where a silence does: each is made and processed on its own."""
    cuts = [lo, *(a for a, _ in job.spans if lo < a < job.total), job.total]
    return list(zip(cuts, cuts[1:]))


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


def _play_sound(job: Job, buf: np.ndarray) -> None:
    rate, edge = job.clock.rate, int(EDGE_S * job.clock.rate)
    steady = job.role in ("kick", "bass")       # every hit the same, so that kick and bass add the same way every time
    values = job.sound.values(job.values)
    for c0, c1 in _segments(job):
        here = [(k, n) for k, n in enumerate(job.notes) if c0 <= n.start < c1 and not _silent_at(job, n.start)]
        if not here:
            continue
        first = here[0][1].start
        events = [sound_registry.Event((n.start - first) / rate, n.length, n.pitch, n.velocity, 0 if steady else k) for k, n in here]
        try:
            x = np.asarray(job.sound.make(events, rate, values), np.float32)
        except Exception as exc:  # noqa: BLE001 - whatever an instrument raises, the track's name goes with it
            raise RenderError(f"track {job.name!r}: {job.sound.name} could not play: {type(exc).__name__} {exc}") from exc
        if x.ndim != 2 or x.shape[1] != 2 or not np.isfinite(x).all():
            raise RenderError(f"track {job.name!r}: {job.sound.name} returned no finite (frames, 2) audio")
        _put(buf, x, first, c1, edge)


def _play_takes(job: Job, material, buf: np.ndarray) -> None:
    clock, edge = job.clock, int(EDGE_S * job.clock.rate)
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
        _put(buf, x, start, job.total, edge)
    for a, b in job.spans:          # the song goes on under a silence: it is only not heard there
        gone = buf[max(a - edge, 0):a]
        _edges(gone, 0, len(gone))
        buf[a:b] = 0
        _edges(buf[b:b + edge], len(buf[b:b + edge]), 0)


def _clean(x: np.ndarray, role: str, rate: int) -> np.ndarray:
    """High-pass by role, and the side below ``MONO_BELOW_HZ`` taken out. Zero phase: nothing moves in time."""
    x = sosfiltfilt(butter(2, HIGH_PASS_HZ[role], "high", fs=rate, output="sos"), x, axis=0)
    side = 0.5 * (x[:, 0] - x[:, 1])
    if np.abs(side).max(initial=0.0) > FLOOR:
        mid = 0.5 * (x[:, 0] + x[:, 1])
        side = sosfiltfilt(butter(2, MONO_BELOW_HZ, "high", fs=rate, output="sos"), side)
        x = np.stack((mid + side, mid - side), axis=1)
    return x


def _moved(job: Job, lo: int, n: int) -> list:
    """The filters of the moves, over frames [lo, lo + n); each is out of the way (dry) where its move rests open."""
    out = []
    for what, mode, is_open in (("highpass", "hp", lambda v: v <= OPEN_HP), ("lowpass", "lp", lambda v: v >= OPEN_LP)):
        if what not in job.moves:
            continue
        values = envelope(job.moves[what], lo, lo + n, job.clock, hz=True)
        if is_open(values).all():
            continue
        grid = np.arange(0, n, 256)
        cutoff = Lane([(int(lo + i), float(values[i])) for i in grid])
        wet = Lane([(int(lo + i), float(not is_open(values[i:i + 256]).all())) for i in grid])
        out.append(Filter(mode, cutoff, q=0.7071, wet=wet, slope=24))
    return out


def _booth_fx(job: Job) -> list:
    if not job.fx:
        return []
    if wrong := fx_registry.check(job.fx, 1, job.bars + 1):
        raise RenderError(f"track {job.name!r}: {'; '.join(wrong)}")

    def lane_of(points: list, hz: bool) -> Lane:
        values = envelope(points, 0, job.total, job.clock, hz=hz)
        return Lane([(int(i), float(values[i])) for i in range(0, job.total, 128)])

    return [fx_registry.make(item, job.clock.frame, lane_of) for item in job.fx]


def build(job: Job, material) -> Built:
    rate, total = job.clock.rate, job.total
    buf = np.zeros((total, 2), np.float32)
    if job.sound is not None:
        _play_sound(job, buf)
    else:
        _play_takes(job, material, buf)
    loud_at = _loud_frames(buf)
    nothing = np.zeros((job.bars, len(band_energies(np.zeros(2), rate))), np.float32)
    if not len(loud_at):
        return Built(0, np.zeros((0, 2), np.float32), None, nothing)
    lo = max(int(loud_at[0]) - int(MARGIN_S * rate), 0)
    hi = total if job.fx else min(int(loud_at[-1]) + int(MARGIN_S * rate), total)
    x = _clean(np.array(buf[lo:hi], np.float64), job.role, rate)
    del buf
    loud = loudness(x, rate)
    chain = [*_moved(job, lo, len(x)), *_booth_fx(job)]
    if chain:
        tempo = TempoMap.constant(job.clock.bpm, job.bars + 8)
        for c0, c1 in _segments(job, lo):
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
        return Built(0, np.zeros((0, 2), np.float32), None, nothing)
    x = x[on[0]:on[-1] + 1].astype(np.float32)
    start = lo + int(on[0])
    bands = nothing
    for bar in range(job.bars):
        a, b = job.clock.frame(bar + 1), job.clock.frame(bar + 2)
        i, j = max(a - start, 0), min(b - start, len(x))
        if j > i:
            bands[bar] = band_energies(x[i:j].mean(axis=1), rate) * (j - i) / (b - a)
    return Built(start, x, loud, bands)
