"""The desk: levels, room between the parts, sends, buses and the master.

**Balance.** A track's level is its integrated loudness (BS.1770: K-weighted, 400 ms blocks, gated, so rests do not count)
over the whole of what it plays, measured before its moves, effects, duck and fader. It is brought to ``REFERENCE_LUFS``
plus the dB its role has against the kick in the style (``BALANCE`` when no style says). The score's ``level`` comes on top.

**Room.** Chords and textures dip in the presence band while the voice sings and, less, while a lead plays; the lead dips
under the voice; a bass with no ``duck`` of its own under the kick gives up its lows (only those) at every kick.

Limits: textbook processing measured for doing what is written; how it sounds is not judged. Loudness is not a masking
model: ``masked`` only says where another sound is 12 dB louder in every band a part lives in.
"""
from __future__ import annotations

import warnings

import numpy as np
from scipy.signal import butter, oaconvolve, sosfiltfilt

from ..booth.fx_reverb import impulse
from ..daw.devices import Compressor
from ..limiter import peak_envelope, smooth_gain
from ..loudness import _lufs
from .render_parts import Clock

REFERENCE_LUFS = -16.0          # the kick's place before the master; every other role stands against it
BALANCE = {"kick": 0, "snare": -5, "hats": -13, "percussion": -10, "bass": -3, "chords": -10, "lead": -5, "texture": -18,
           "voice": -1, "song": -8, "fx": -10}
DEFAULT_LUFS = -9.0
CEILING_DBTP = -1.0
BANDS = (("sub", 20, 100), ("low", 100, 300), ("mid", 300, 1000), ("presence", 1000, 4000), ("high", 4000, 16000))
GROUPS = {"kick": "drums", "snare": "drums", "hats": "drums", "percussion": "drums", "bass": "bass", "chords": "chords",
          "texture": "chords", "lead": "lead", "song": "lead", "voice": "voice", "fx": "fx"}
# threshold, ratio, attack ms, release ms of the glue on a bus; the levels they meet are set by the balance
GLUE = {"drums": (-10.0, 2.0, 12.0, 120.0), "music": (-16.0, 1.5, 30.0, 200.0), "master": (-12.0, 1.4, 30.0, 200.0)}
VOICE_DIP = {"chords": 4.0, "lead": 3.0}      # dB at 1 to 4 kHz while the voice sings
LEAD_DIP = 2.0                                # dB of the chords at 1.5 to 5 kHz while a lead plays
LOW_ROOM = (140.0, 8.0, 0.35)                 # Hz under which the bass gives way to the kick, by how many dB, for how many beats
DUCK_ATTACK_S = 0.003
SENDS = {"room": ("plate", 0.6), "hall": ("hall", 2.4), "echo": (0.75, 0.4)}     # kind and decay s; beats and feedback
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


def duck_curve(hits: list[tuple[int, float]], depth_db: float, beats: float, clock: Clock, total: int) -> np.ndarray:
    """The gain of a track under ``hits`` (frame, velocity): all the way down on the hit, back after ``beats``. A soft hit
    (velocity under 0.8) ducks less."""
    down = np.zeros(total, np.float32)
    attack, release = max(int(DUCK_ATTACK_S * clock.rate), 1), max(clock.frames_of_beats(beats), 1)
    shape = np.concatenate((np.linspace(0, 1, attack, endpoint=False), 0.5 + 0.5 * np.cos(np.pi * np.arange(release) / release)))
    shape = shape.astype(np.float32) * float(depth_db)
    for at, velocity in hits:
        a = at - attack
        lo, hi = max(a, 0), min(a + len(shape), total)
        if hi > lo:
            np.maximum(down[lo:hi], shape[lo - a:hi - a] * np.float32(min(velocity / 0.8, 1.0)), out=down[lo:hi])
    return np.power(10.0, -down / 20, dtype=np.float32)


def activity(x: np.ndarray, rate: int) -> np.ndarray:
    """0 to 1 a frame: whether ``x`` sounds (within 30 dB of its strong 10 ms blocks), in over 20 ms and out over 200 ms."""
    hop = int(0.01 * rate)
    n = len(x) // hop
    level = np.sqrt(np.mean(np.square(x[:n * hop], dtype=np.float32).reshape(n, hop * x.shape[1]), axis=1))
    on = level > max(float(np.percentile(level[level > 1e-5], 90)) * 10 ** (-30 / 20), 1e-4) if (level > 1e-5).any() else level > 1
    how, out = 0.0, np.zeros(n, np.float32)
    rise, fall = hop / (0.02 * rate), hop / (0.2 * rate)
    for i, sounding in enumerate(on.tolist()):
        how = min(how + rise, 1.0) if sounding else max(how - fall, 0.0)
        out[i] = how
    return np.interp(np.arange(len(x), dtype=np.float32), np.arange(n) * hop + hop / 2, out).astype(np.float32)


def dip(x: np.ndarray, lo: float, hi: float, depth_db: float, act: np.ndarray, rate: int) -> None:
    """Take ``depth_db`` out of ``x`` between ``lo`` and ``hi`` Hz where ``act`` is 1, in place, without moving anything."""
    sos = butter(2, (lo, hi), "band", fs=rate, output="sos")
    cut = np.float32(1 - 10 ** (-depth_db / 20))
    for side in range(2):
        x[:, side] -= cut * act * sosfiltfilt(sos, x[:, side]).astype(np.float32)


def low_room(x: np.ndarray, gain: np.ndarray, rate: int) -> None:
    """Apply ``gain`` to what of ``x`` lies under ``LOW_ROOM`` Hz, in place. Zero phase: where ``gain`` is 1 nothing changes."""
    sos = butter(2, LOW_ROOM[0], "low", fs=rate, output="sos")
    for side in range(2):
        x[:, side] += (gain - 1) * sosfiltfilt(sos, x[:, side]).astype(np.float32)


def glue(x: np.ndarray, which: str, rate: int) -> None:
    """A bus compressor over ``x`` in place."""
    threshold, ratio, attack, release = GLUE[which]
    device = Compressor(threshold, ratio, attack, release).bind(None, rate)
    for a in range(0, len(x), 1 << 18):
        x[a:a + (1 << 18)] = device.process(np.asarray(x[a:a + (1 << 18)], np.float64), a)


def _return(kind: str, x: np.ndarray, clock: Clock) -> np.ndarray:
    """What comes back from a send for the input ``x``, the tail included."""
    rate = clock.rate
    x = sosfiltfilt(butter(2, 220, "high", fs=rate, output="sos"), x, axis=0) if len(x) > 32 else x
    if kind != "echo":
        room = impulse(*SENDS[kind], rate)
        return np.stack([oaconvolve(x[:, c], room[:, c]) for c in range(2)], axis=1)
    beats, feedback = SENDS["echo"]
    step = clock.frames_of_beats(beats)
    mono = sosfiltfilt(butter(2, 4000, "low", fs=rate, output="sos"), x.mean(axis=1)) if len(x) > 32 else x.mean(axis=1)
    repeats = 8
    out = np.zeros((len(x) + step * repeats, 2))
    for k in range(1, repeats + 1):             # left, right, left ...
        out[k * step:k * step + len(mono), (k - 1) % 2] += mono * feedback ** (k - 1)
    return out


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
            y = _return(kind, np.asarray(buf[first:c0 + int(on[-1]) + 1], np.float64), clock)[:c1 - first].astype(np.float32)
            if first + len(y) >= c1 and len(y) > edge:
                y[-edge:] *= np.linspace(1, 0, edge, dtype=np.float32)[:, None]
            for a, b in spans:
                y[max(a - first, 0):max(b - first, 0)] = 0
            out[first:first + len(y)] += y
    return out


def _clip_soft(x: np.ndarray, knee: float = 0.7, top: float = 1.15) -> np.ndarray:
    over = np.abs(x) > knee
    x[over] = np.sign(x[over]) * (knee + (top - knee) * np.tanh((np.abs(x[over]) - knee) / (top - knee)))
    return x


def master(x: np.ndarray, lufs: float, rate: int) -> tuple[np.ndarray, dict]:
    """Glue, then the gain that brings the mix to ``lufs`` through a soft clip and the true-peak limiter."""
    glue(x, "master", rate)
    before = loudness(x, rate)
    if before is None:
        return x, {"lufs": None, "target": lufs, "peak_dbtp": -240.0, "gain_db": 0.0, "max_reduction_db": 0.0, "reduced": []}
    ceiling = 10 ** ((CEILING_DBTP - 0.1) / 20)
    gain = float(np.clip(lufs - before, -40, 40))
    for turn in range(4):
        y = _clip_soft(x * np.float32(10 ** (gain / 20)))
        held = smooth_gain(peak_envelope(y), ceiling, rate)
        y *= held[:, None]
        got = loudness(y, rate)
        if abs(lufs - got) <= 0.2 or turn == 3:
            break
        gain = float(np.clip(gain + 1.3 * (lufs - got), -40, 40))       # the limiter gives back less than it is pushed
    peak = float(20 * np.log10(peak_envelope(y).max() + 1e-12))
    if peak > CEILING_DBTP:
        y *= np.float32(10 ** ((CEILING_DBTP - peak - 0.05) / 20))
        peak = CEILING_DBTP - 0.05
    return y, {"lufs": round(float(got), 2), "target": lufs, "peak_dbtp": round(peak, 2), "gain_db": round(gain, 2),
               "max_reduction_db": round(float(-20 * np.log10(max(float(held.min()), 1e-9))), 2),
               "reduced": np.flatnonzero(held < 10 ** (-6 / 20))[::rate // 100].tolist()}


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
