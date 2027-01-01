"""The desk around the made tracks: levels, ducking, room between the parts, sends, buses. The devices are ``devices``'.

**Balance.** A track's level is its integrated loudness (BS.1770: K-weighted, 400 ms blocks, gated, so rests do not count)
over the whole of what it plays, after its strip and before its moves, effects, duck and fader. It is brought to
``REFERENCE_LUFS`` plus the dB its role has against the kick in the style (``BALANCE`` when no style says). The score's
``level`` comes on top.

**Room.** Chords, textures and the song's other parts give way around the middle while the voice sings, the lead a little
where the voice is, chords while a lead plays; a bass with no ``duck`` of its own under the kick gives up its lows (only
those) on every kick.

Limits: measured for doing what is written; how it sounds is not judged. Loudness is not a masking model: ``masked`` only
says where the other sounds are 12 dB louder in every band a part lives in.
"""
from __future__ import annotations

import warnings

import numpy as np

from ..loudness import _lufs
from . import devices
from .devices_base import block_peaks, gain, loud_db, low_band, per_frame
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
EDGE_S = 0.003


def loudness(x: np.ndarray, rate: int) -> float | None:
    """Integrated loudness in LUFS of ``(frames, 2)``; None for silence. Quiet signals are measured as well as loud ones."""
    peak = float(np.abs(x).max(initial=0.0))
    if peak <= 1e-6:
        return None
    y = x / peak
    if len(y) < int(0.5 * rate):
        y = np.concatenate((y, np.zeros((int(0.5 * rate) - len(y), 2), y.dtype)))
    with warnings.catch_warnings(), np.errstate(divide="ignore"):
        warnings.simplefilter("ignore")
        v = _lufs(y, rate)
    return None if v is None else v + 20 * float(np.log10(peak))


def band_energies(mono: np.ndarray, rate: int) -> np.ndarray:
    """Mean-square of ``mono`` in each of ``BANDS``."""
    power = np.abs(np.fft.rfft(mono)) ** 2
    hz = rate / len(mono)
    return np.array([2 * power[int(lo / hz):int(hi / hz) + 1].sum() / len(mono) ** 2 for _, lo, hi in BANDS], np.float32)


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
    """One part giving way to another: the gain of the band, worked out once from what is listened to."""

    def __init__(self, key: np.ndarray, setting: str):
        how = devices.clear(setting)
        self.device = devices.strip("dynamic_eq", **how)
        peaks = block_peaks(self.device.band(key.astype(np.float64)))
        db = reduction(peaks, how["threshold_db"] + loud_db(peaks), how["ratio"], 6.0, how["attack_ms"], how["release_ms"],
                       self.device.rate)
        self.cut = (gain(per_frame(np.maximum(db, -how["range_db"]), len(key))) - 1).astype(np.float32)

    def give_way(self, x: np.ndarray, start: int) -> None:
        """Over ``x``, which begins at frame ``start`` of the remix, in place."""
        cut = self.cut[start:start + len(x)]
        if np.any(cut < -0.01):
            x[:len(cut)] += cut[:, None] * self.device.band(x.astype(np.float64))[:len(cut)].astype(np.float32)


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


def returns(sends: dict, clock: Clock, total: int) -> np.ndarray:
    """``sends``: {(kind, spans of silence): (total, 2) of what is sent}. What was sent before a silence is rung out apart
    from what is sent after it, and cut where the silence begins."""
    out = np.zeros((total, 2), np.float32)
    edge = int(EDGE_S * clock.rate)
    for (kind, spans), buf in sends.items():
        cuts = [0, *(a for a, _ in spans if 0 < a < total), total]
        for c0, c1 in zip(cuts, cuts[1:]):
            on = np.flatnonzero(np.maximum(np.abs(buf[c0:c1, 0]), np.abs(buf[c0:c1, 1])) > 1e-6)
            if not len(on):
                continue
            first = c0 + int(on[0])
            sent = buf[first:c0 + int(on[-1]) + 1]
            y = run(kind, devices.returns(kind, clock.bpm), sent, min(TAIL_S, max(c1 - c0 - int(on[-1]) - 1, 0) / clock.rate))
            y = y[:c1 - first]
            if first + len(y) >= c1 and len(y) > edge:
                y[-edge:] *= np.linspace(1, 0, edge, dtype=np.float32)[:, None]
            for a, b in spans:
                y[max(a - first, 0):max(b - first, 0)] = 0
            out[first:first + len(y)] += y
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
