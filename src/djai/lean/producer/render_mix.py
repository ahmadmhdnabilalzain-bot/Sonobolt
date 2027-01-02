"""The desk around the made tracks: levels, ducking, room between the parts, sends, buses. The devices are ``devices``'.

**Balance.** A track's level is its integrated loudness (BS.1770: K-weighted, 400 ms blocks, gated, so rests do not count)
over the whole of what it plays, after its strip and before its moves, effects, duck and fader. It is brought to
``REFERENCE_LUFS`` plus the dB its role has against the kick in the style (``BALANCE`` when no style says). The score's
``level`` comes on top.

**Room.** Chords, textures and the song's other parts give way around the middle while the voice sings, the lead a little
where the voice is, chords while a lead plays; a bass with no ``duck`` of its own gives up its lows (only those) on every
kick.

Limits: measured for doing what is written; how it sounds is not judged. Loudness is not a masking model: ``masked`` only
says where the other sounds are 12 dB louder in every band a part lives in.
"""
from __future__ import annotations


import numpy as np

from .. import SAMPLE_RATE
from ..mastering import hop_energy, integrated_lufs
from . import devices
from .devices_base import BLOCK, block_peaks, follow, gain, loud_db, low_band, per_frame, spread
from .devices_dyn import reduction
from .render_parts import Clock

REFERENCE_LUFS = -16.0          # the kick's place before the master; every other role stands against it
BALANCE = {"kick": 0, "snare": -5, "hats": -13, "percussion": -10, "bass": -3, "chords": -10, "lead": -5, "texture": -18,
           "voice": -1, "song": -8, "fx": -10}
DEFAULT_LUFS = -9.0
BANDS = (("sub", 20, 100), ("low", 100, 300), ("mid", 300, 1000), ("presence", 1000, 4000), ("high", 4000, 16000))
BUSES = {"kick": "drums", "snare": "drums", "hats": "drums", "percussion": "drums", "bass": "bass", "chords": "music",
         "texture": "music", "lead": "music", "song": "music", "voice": "voice", "fx": "fx"}
BUS_STRIPS = {"drums": ("drums", "drums.parallel"), "music": ("music",), "voice": ("voice",)}
# who gives way to whom: (what listens, the setting of ``devices.clear``, the roles that give way)
ROOM = (("voice", "voice_over_chords", ("chords", "texture", "song")), ("voice", "voice_over_lead", ("lead",)),
        ("lead", "voice_over_chords", ("chords",)))
LOW_ROOM = (110.0, 7.0, 0.35)                 # Hz under which the bass gives way to the kick, by how many dB, for how many beats
DUCK_CURVES = {"pump": {"curve": "smooth", "attack_ms": 4.0}, "soft": {"curve": "smooth", "attack_ms": 40.0, "hold": 0.0},
               "gate": {"curve": "fast", "attack_ms": 4.0}}
GHOST = 0.4                                   # a hit softer than this moves nothing
TAIL_S = 6.0                                  # how long a send's return may ring
SUNG_DUCK_DB = 6.0                            # the singer's own reverb goes down this much while he sings, as his echo does
EDGE_S = 0.003
MARGIN_S = 0.5                                # room around a sound for the filters that look both ways
GAP_S = 2.0                                   # a rest longer than this is left out of a strip's or a bus's work
CHUNK, REACH = 1 << 19, 1 << 14               # a long filtering goes in pieces side by side, each hearing this far around


def loudness(x: np.ndarray, rate: int) -> float | None:
    """Integrated loudness in LUFS of ``(frames, 2)``; None for silence. Quiet signals are measured as well as loud ones."""
    peak = float(max(x.max(initial=0.0), -x.min(initial=0.0)))
    if peak <= 1e-6:
        return None
    y = np.asarray(x, np.float32) / np.float32(peak)
    if len(y) < int(0.5 * rate):
        y = np.concatenate((y, np.zeros((int(0.5 * rate) - len(y), 2), np.float32)))
    v = integrated_lufs(hop_energy(y, rate))
    return None if v is None else float(v) + 20 * float(np.log10(peak))


def band_energies(mono: np.ndarray, rate: int) -> np.ndarray:
    """Mean-square of ``mono`` in each of ``BANDS``."""
    power = np.abs(np.fft.rfft(mono)) ** 2
    hz = rate / len(mono)
    return np.array([2 * power[int(lo / hz):int(hi / hz) + 1].sum() / len(mono) ** 2 for _, lo, hi in BANDS], np.float32)


def islands(x: np.ndarray, rate: int, ring_s: float = MARGIN_S) -> np.ndarray:
    """The frames of ``x`` worth processing: where it sounds, with room around for filters before and rings after; rests
    longer than ``GAP_S`` beyond that are left out."""
    on = np.flatnonzero(np.maximum(np.abs(x[:, 0]), np.abs(x[:, 1])) > 1e-6)
    if not len(on):
        return on
    before, after = int(MARGIN_S * rate), int(max(ring_s, MARGIN_S) * rate)
    gaps = np.flatnonzero(np.diff(on) > before + after + int(GAP_S * rate))
    starts, ends = np.concatenate((on[:1], on[gaps + 1])), np.concatenate((on[gaps], on[-1:]))
    return np.concatenate([np.arange(max(a - before, 0), min(b + after + 1, len(x))) for a, b in zip(starts, ends)])


def in_pieces(filtered, x: np.ndarray, wanted=lambda a, b: True) -> np.ndarray:
    """``filtered(x)`` (same length, float32) worked out piece by piece on every core; 0 where ``wanted(a, b)`` is not."""
    out = np.zeros(x.shape, np.float32)

    def one(a: int) -> None:
        b = min(a + CHUNK, len(x))
        if wanted(a, b):
            lo = max(a - REACH, 0)
            out[a:b] = filtered(x[lo:min(b + REACH, len(x))].astype(np.float64))[a - lo:b - lo]

    spread(one, range(0, len(x), CHUNK))
    return out


def duck_curve(hits: list[tuple[int, float]], depth_db: float, beats: float, clock: Clock, total: int,
               curve: str = "pump") -> np.ndarray:
    """The gain over the whole remix of a track under ``hits`` (frame, velocity). "gate" stays down and comes back at once."""
    how = dict(DUCK_CURVES[curve])
    if curve == "gate":
        how["hold"] = max(beats - 1 / 16, 0.0)
    device = devices.strip("duck", hits=[at / clock.rate for at, velocity in hits if velocity >= GHOST], bpm=clock.bpm,
                           depth_db=float(depth_db), beats=float(beats), **how)
    return gain(device.curve_db(total)).astype(np.float32)


def apply_duck(x: np.ndarray, curve: np.ndarray, below: float = 0.0) -> None:
    """``curve`` over ``x`` in place; with ``below`` only what lies under that frequency goes down."""
    if below:
        x += ((curve - 1)[:, None] * low_band(x.astype(np.float64), below)).astype(np.float32)
    else:
        x *= curve[:, None]


class Room:
    """Parts giving way to others around one band: how much of the band is left, worked out once from what is listened to."""

    def __init__(self, key: np.ndarray | None, setting: str):
        """``key``: the remix's frames of what is listened to; more are added with ``listen``. ``checks`` uses it too."""
        self.how = devices.clear(setting)
        self.left: np.ndarray | None = None       # gain of the band over the remix
        if key is not None:
            self.listen(key)

    def _band(self, x: np.ndarray) -> np.ndarray:
        return devices.strip("dynamic_eq", **self.how).band(x)

    def listen(self, key: np.ndarray) -> None:
        how = self.how
        peaks = block_peaks(in_pieces(self._band, key))
        db = reduction(peaks, how["threshold_db"] + loud_db(peaks), how["ratio"], 6.0, how["attack_ms"], how["release_ms"],
                       SAMPLE_RATE)
        left = gain(per_frame(np.maximum(db, -how["range_db"]), len(key))).astype(np.float32)
        self.left = left if self.left is None else np.maximum(self.left * left, np.float32(gain(-how["range_db"])))

    def give_way(self, x: np.ndarray, start: int) -> None:
        """Over ``x``, which begins at frame ``start`` of the remix, in place."""
        if self.left is None:
            return
        cut = self.left[start:start + len(x)] - 1
        band = in_pieces(self._band, x, lambda a, b: bool(np.any(cut[a:b] < -0.01)))
        x[:len(cut)] += cut[:, None] * band[:len(cut)]


def mute(x: np.ndarray, start: int, spans: tuple, rate: int) -> None:
    """Silence ``x``, which begins at frame ``start`` of the remix, over ``spans``, with a short way down and up: a filter
    that looks ahead must not bring the next note into the silence before it."""
    edge = int(EDGE_S * rate)
    ramp = np.linspace(1, 0, edge, dtype=np.float32)[:, None]
    for a, b in spans:
        i, j = max(a - start, 0), min(b - start, len(x))
        if j <= i and not (0 <= a - start < len(x) + edge):
            continue
        k = min(max(a - start, 0), len(x))
        n = min(edge, k)
        if n:
            x[k - n:k] *= ramp[-n:]
        if j > i:
            x[i:j] = 0
        n = min(edge, len(x) - max(j, 0)) if b > start else 0
        if n > 0 and j >= 0:
            x[j:j + n] *= ramp[::-1][:n]


def run(name: str, steps, x: np.ndarray, tail_s: float = 0.0) -> np.ndarray:
    """``x`` through devices (a strip, a chain), with the name of whose they are on whatever goes wrong."""
    try:
        return devices.run(steps, x, tail_s)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{name}: {exc}") from exc


def _under_him(sent: np.ndarray, frames: int, rate: int) -> np.ndarray:
    """The gain of a return of the singer's over ``frames``: down while what he sends is there, back when it is not."""
    peaks = np.zeros(-(-frames // BLOCK))
    heard = block_peaks(sent)[:len(peaks)]
    peaks[:len(heard)] = heard
    busy = np.clip((20 * np.log10(peaks + 1e-9) - (loud_db(heard) - 24)) / 12, 0, 1)    # full from -12 under loud
    return gain(per_frame(-SUNG_DUCK_DB * follow(busy, 10, 180, rate), frames)).astype(np.float32)


def returns(sends: dict, clock: Clock, total: int, kept: dict | None = None) -> np.ndarray:
    """``sends``: {(kind, spans of silence): (total, 2) of what is sent}, taken out as they are played. What was sent before a
    silence is rung out apart from what is sent after it, and cut where the silence begins. A key with a third part holds the
    singer's sends: their reverb gives way to him (the echo does so by itself). (kind, spans, "sung" or "", width): the return's
    side against its middle. ``kept``: gets each kind's return over the whole remix, the singer's apart."""
    out = np.zeros((total, 2), np.float32)
    edge = int(EDGE_S * clock.rate)

    def one(job: tuple):
        kind, spans, buf, sung, width, c0, c1 = job
        on = np.flatnonzero(np.maximum(np.abs(buf[c0:c1, 0]), np.abs(buf[c0:c1, 1])) > 1e-6)
        if not len(on):
            return None
        first = c0 + int(on[0])
        tail = min(TAIL_S, max(c1 - c0 - int(on[-1]) - 1, 0) / clock.rate)
        sent = buf[first:c0 + int(on[-1]) + 1]
        y = run(kind, devices.returns(kind, clock.bpm), sent, tail)[:c1 - first]
        if sung and kind != "echo":
            y *= _under_him(sent, len(y), clock.rate)[:, None]
        if width != 1.0:
            mid, side = 0.5 * (y[:, 0] + y[:, 1]), 0.5 * (y[:, 0] - y[:, 1]) * np.float32(width)
            y = np.stack((mid + side, mid - side), axis=1)
        if first + len(y) >= c1 and len(y) > edge:
            y[-edge:] *= np.linspace(1, 0, edge, dtype=np.float32)[:, None]
        for a, b in spans:
            y[max(a - first, 0):max(b - first, 0)] = 0
        return first, y

    for key in list(sends):                     # one at a time, and what was sent is let go: a return holds several copies of it
        (kind, spans), buf = key[:2], sends.pop(key)
        cuts = [0, *(a for a, _ in spans if 0 < a < total), total]
        for c0, c1 in zip(cuts, cuts[1:]):
            sung, width = key[2:3] == ("sung",), key[3] if len(key) > 3 else 1.0
            if got := one((kind, spans, buf, sung, width, c0, c1)):
                first, y = got
                out[first:first + len(y)] += y
                if kept is not None:
                    kept.setdefault(f"{kind} (singer)" if sung else kind, np.zeros_like(out))[first:first + len(y)] += y
    return out


def bar_ranges(bars: list[int]) -> str:
    """[1, 2, 3, 7] -> "1-3, 7"."""
    out: list[list[int]] = []
    for b in sorted(bars):
        if out and b == out[-1][1] + 1:
            out[-1][1] = b
        else:
            out.append([b, b])
    return ", ".join(f"{a}" if a == b else f"{a}-{b}" for a, b in out)


def masked(energy: dict[str, np.ndarray], roles: dict[str, str]) -> dict[str, list[int]]:
    """``energy``: {track: (bars, bands) as it sits in the mix}. For the parts that must be heard: the bars (from 1) in which
    the other tracks are 12 dB louder in every band that holds a fifth of the part."""
    if not energy:
        return {}
    total = sum(energy.values())
    out = {}
    for name, mine in energy.items():
        if roles[name] not in ("voice", "lead", "chords", "kick", "snare", "bass"):
            continue
        share = mine >= 0.2 * mine.sum(axis=1, keepdims=True)
        covered = (total - mine) > mine * 10 ** 1.2
        playing = mine.sum(axis=1) > 1e-7
        hidden = np.flatnonzero(playing & (covered | ~share).all(axis=1))
        if len(hidden) and (len(hidden) >= 4 or len(hidden) * 2 >= playing.sum()):
            out[name] = (hidden + 1).tolist()
    return out
