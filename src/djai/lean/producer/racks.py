"""Racks: several registered sounds played as one (DJAI-683). ``sounds_racks`` names them; this is how they are put
together.

* **Layers.** Each layer is a registered sound with its own octave, detune, level, velocity curve, pan, key range and a
  short chain of the desk's ``devices``. The rack has a chain for the whole.
* **Measured beside its main sound.** ``python -m djai.lean.producer.racks write`` writes ``docs/research/producer/RACKS.md``.
* **One owner of the low end.** The first layer keeps it; every other layer is high-passed at ``OWNER_HZ``, and the
  whole is mono under ``MONO_HZ``.
* **Together.** Where each layer strikes (read as the yardstick reads it, on the rack's usual note, after the layer's own
  filters) is moved onto the written start. An attack that is slow by design is left as it is.

Limits: layers are aligned at the usual note; other notes differ by what their recordings differ. The lead-in before a
late layer's strike is cut on a note at time 0.
"""
from __future__ import annotations

import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from . import devices, packs, sound_registry
from .sound_registry import Event

OWNER_HZ = 150.0
MONO_HZ = 190.0
PRE_S = 0.12                       # room before each note for a layer to begin early
TAIL_S = 1.5                       # room for a chain that rings
_LAGS: dict[tuple, float] = {}


@dataclass(frozen=True)
class Layer:
    sound: str
    db: float = 0.0
    octave: int = 0
    cents: float = 0.0
    pan: float = 0.0
    keys: tuple = (0, 127)         # the written notes this layer answers
    curve: float = 1.0             # velocity to this power: over 1 the layer comes in with harder notes
    chain: tuple = ()              # ((device kind, settings), ...)
    values: dict = field(default_factory=dict)
    note: float | None = None      # a pitched layer of a drum rack: the note it plays on every hit
    held: float = 0.25             # and for how many seconds
    late_ms: float = 0.0           # set back on purpose


@dataclass(frozen=True)
class Rack:
    name: str
    kind: str
    role: str
    words: str
    layers: tuple
    low: float = 0.0
    high: float = 127.0
    chain: tuple = ()
    db: float = 0.0


def usual(rack: Rack) -> float:
    from .yardstick import BASE      # late: the yardstick reads the registry this is part of

    return float(np.clip(BASE.get(rack.role, 60), min(rack.low + 3, rack.high), max(rack.high - 12, rack.low)))


def _events(rack: Rack, layer: Layer, events: Sequence[Event], values: dict) -> list[Event]:
    out = []
    for e in events:
        velocity = max(e.velocity, 0.0) ** layer.curve
        if layer.note is not None:
            out.append(Event(e.start + PRE_S, layer.held, values.get("tune", layer.note), velocity, e.nth))
        elif rack.kind == "drum":
            out.append(Event(e.start + PRE_S, e.length, e.pitch, velocity, e.nth))
        elif layer.keys[0] <= e.pitch <= layer.keys[1]:
            out.append(Event(e.start + PRE_S, e.length, e.pitch + 12 * layer.octave + layer.cents / 100, velocity, e.nth))
    return out


def _run(steps: tuple, x: np.ndarray) -> np.ndarray:
    if not steps or not len(x):
        return x
    tail = TAIL_S if any(kind in ("reverb", "echo") for kind, _ in steps) else 0.0
    return devices.run(devices.chain(*steps), x, tail)


def _shaped(layer: Layer, owner: bool, audio: np.ndarray, rate: int) -> np.ndarray:
    """The layer's own filters and chain, level and place apart."""
    x = np.asarray(audio, np.float32)
    if not owner and len(x):
        twice = np.tile(butter(2, OWNER_HZ, "high", fs=rate, output="sos"), (2, 1))       # 24 dB an octave
        x = sosfilt(twice, x, axis=0).astype(np.float32)
    return _run(layer.chain, x)


def _lag(rack: Rack, layer: Layer, owner: bool, values: dict, rate: int) -> float:
    """Seconds after its written start at which this layer strikes; 0 for an attack that is slow by design."""
    from .yardstick import PRE, RATE, onsets, strikes

    sound = sound_registry.sounds()[layer.sound]
    pitch = 0.0
    if layer.note is not None:
        pitch = values.get("tune", layer.note)
    elif rack.kind == "notes":
        pitch = float(np.clip(usual(rack) + 12 * layer.octave, sound.low, sound.high))
    key = (layer.sound, owner, repr((layer.values, layer.chain)), pitch, rate)
    if key not in _LAGS:
        note = Event(PRE, layer.held if layer.note is not None else 0.8, pitch, 0.8, 0)
        x = _shaped(layer, owner, sound.make([note], RATE, sound.values(layer.values)), RATE)
        drum, lag = sound.kind == "drum" or layer.note is not None, 0.0
        for _ in range(6):          # read again on the moved sound: a swell reads differently once it has been moved
            frames = int(round(lag * RATE))
            y = x[frames:] if frames >= 0 else np.concatenate((np.zeros((-frames, 2), np.float32), x))
            if drum:
                ms = strikes(y.mean(axis=1).astype(np.float64))
            else:
                _, ms, slow = onsets(np.abs(y).max(axis=1).astype(np.float64))
                ms = 0.0 if slow else ms
            lag = float(np.clip(lag + ms / 1000, -0.02, 0.1))
            if abs(ms) < 0.5:
                break
        _LAGS[key] = lag
    return _LAGS[key]


def layers(rack: Rack, events: Sequence[Event], rate: int, values: dict) -> list[np.ndarray]:
    """Every layer's audio as it goes into the rack's sum, frame 0 being time 0 of the events."""
    out = []
    for i, layer in enumerate(rack.layers):
        sound = sound_registry.sounds()[layer.sound]
        mine = _events(rack, layer, events, values)
        if not mine:
            out.append(np.zeros((0, 2), np.float32))
            continue
        x = _shaped(layer, i == 0, sound.make(mine, rate, sound.values(layer.values)), rate)
        cut = int(round((PRE_S + _lag(rack, layer, i == 0, values, rate) - layer.late_ms / 1000) * rate))
        x = np.array(x[max(cut, 0):], np.float32)
        if cut < 0:
            x = np.concatenate((np.zeros((-cut, 2), np.float32), x))
        n = min(int(0.001 * rate), len(x))                          # the cut may fall inside a wave
        x[:n] *= np.linspace(0, 1, n, dtype=np.float32)[:, None]
        gain = 10 ** ((layer.db + (values.get("blend", 0.0) if i else 0.0)) / 20)
        angle = (layer.pan + 1) * np.pi / 4
        x *= np.array([np.cos(angle), np.sin(angle)], np.float32) * np.float32(np.sqrt(2) * gain)
        out.append(x)
    return out


def play(rack: Rack, events: Sequence[Event], rate: int, values: dict) -> np.ndarray:
    made = layers(rack, events, rate, values)
    n = max((len(x) for x in made), default=0)
    if not n:
        return np.zeros((0, 2), np.float32)
    out = np.zeros((n, 2), np.float32)
    for x in made:
        out[:len(x)] += x
    out = _run(rack.chain, out).astype(np.float64)
    mid, side = (out[:, 0] + out[:, 1]) / 2, (out[:, 0] - out[:, 1]) / 2
    side = sosfilt(butter(8, MONO_HZ, "high", fs=rate, output="sos"), side)
    out = sosfilt(butter(2, 20.0, "high", fs=rate, output="sos"), np.stack([mid + side, mid - side], axis=1), axis=0)
    fade = min(int(0.03 * rate), len(out))
    out[len(out) - fade:] *= np.linspace(1, 0, fade)[:, None]      # nothing a filter still holds is left standing
    out = (out * 10 ** (rack.db / 20)).astype(np.float32)
    if rack.kind == "drum":                     # the highest peaks are shaved, as a drum's are, not left over full scale
        out = devices.run(devices.strip("clip", ceiling_db=0.0, knee_db=6.0), out)
    return out


# ---- a rack beside its main sound ---------------------------------------------------------------------------------------

BANDS = ((20, 150), (150, 1000), (1000, 5000), (5000, 16000))
MOMENTS = ((0.0, 0.05), (0.1, 0.3), (0.5, 1.0))


def width(x: np.ndarray, rate: int) -> list[float | None]:
    """Side against mid in dB in each of ``BANDS``; None where there is next to nothing."""
    out = []
    for low, high in BANDS:
        sos = butter(4, [low, high], "band", fs=rate, output="sos")
        mid, side = sosfilt(sos, x.mean(axis=1)), sosfilt(sos, (x[:, 0] - x[:, 1]) / 2)
        here = float(np.sum(mid ** 2) + np.sum(side ** 2))
        out.append(None if here < 1e-4 * float(np.sum(x ** 2)) / 2 else max(float(10 * np.log10(np.sum(side ** 2) / (np.sum(mid ** 2) + 1e-20) + 1e-9)), -60.0))
    return out


def brightness(x: np.ndarray, rate: int, at: float) -> list[int]:
    """Spectral centroid in Hz over each of ``MOMENTS`` after the note's start (``at`` seconds)."""
    out = []
    for a, b in MOMENTS:
        part = x.mean(axis=1)[int((at + a) * rate):int((at + b) * rate)]
        power = np.abs(np.fft.rfft(part * np.hanning(len(part)), 1 << 17)) ** 2
        out.append(int((power * np.fft.rfftfreq(1 << 17, 1 / rate)).sum() / (power.sum() + 1e-20)))
    return out


def report() -> str:
    """Every ready rack beside its main layer alone, as a Markdown page."""
    from . import sounds_racks, yardstick

    every, out = sound_registry.sounds(), [
        "# The racks beside their main sound", "",
        "Written by `python -m djai.lean.producer.racks write`. One note of the role's usual pitch at velocity 0.8, rack | main layer alone.",
        "Width: side against mid in dB, bands 20-150 / 150-1k / 1-5k / 5-16k Hz (- : next to nothing there). Bright: spectral centroid in Hz over",
        "0-50 ms / 100-300 ms / 0.5-1 s. Cents and strike as the yardstick reads them. s/bar: seconds to render a bar of the usual part, warm.",
        "Nothing here says which sounds better: nobody has heard them.", "",
        "| rack | layers | width, rack | width, alone | bright, rack | bright, alone | cents | strikes ms | yardstick | s/bar (alone) |",
        "|---|---|---|---|---|---|--:|--:|---|--:|"]
    show = lambda row: " ".join("-" if v is None else f"{v:.0f}" for v in row)
    for name, rack in sounds_racks.RACKS.items():
        sound = every[f"rack.{name}"]
        if not sound.ready():
            continue
        main = rack.layers[0]
        under = every[main.sound]
        pitch = yardstick.usual(sound) if rack.kind == "notes" else 0.0
        alone_at = main.note if main.note is not None else float(np.clip(pitch + 12 * main.octave, under.low, under.high)) if rack.kind == "notes" else 0.0
        note = [Event(yardstick.PRE, 1.2, pitch, 0.8, 0)]
        alone_note = [Event(yardstick.PRE, 1.2, alone_at, 0.8, 0)]
        length = int((yardstick.PRE + 1.1) * yardstick.RATE)
        a, b = (np.pad(x, ((0, max(length - len(x), 0)), (0, 0))) for x in
                (sound.make(note, yardstick.RATE, sound.values()), under.make(alone_note, yardstick.RATE, under.values(main.values))))
        m = yardstick.measure(sound)
        cents = max((p[1] for p in m.get("pitches", [])), key=abs, default=None)
        costs = []
        for one, values in ((sound, sound.values()), (under, under.values(main.values))):
            events = yardstick.part(one, 0.8, 8)
            one.make(events[:1], yardstick.RATE, values)                      # whatever is measured once is measured now
            began = time.perf_counter()
            one.make(events, yardstick.RATE, values)
            costs.append((time.perf_counter() - began) / 8)
        out.append(f"| {name} | {' + '.join(layer.sound for layer in rack.layers)} | {show(width(a, yardstick.RATE))} | {show(width(b, yardstick.RATE))} | "
                   f"{show(brightness(a, yardstick.RATE, yardstick.PRE))} | {show(brightness(b, yardstick.RATE, yardstick.PRE))} | "
                   f"{'' if cents is None else f'{cents:+.0f}'} | {m['onset_ms']:.0f}{' s' if m['slow'] else ''} | "
                   f"{', '.join(yardstick.faults(sound, m))} | {costs[0]:.2f} ({costs[1]:.2f}) |")
    return "\n".join(out) + "\n"


def credits(rack: Rack) -> str:
    """The credit lines the recordings inside a rack ask for; "" when it is all our own or free of them."""
    names = [p for layer in rack.layers for p in packs.packs() if p in sound_registry.sounds()[layer.sound].licence]
    return "\n".join(sorted({f.credit for p in names for f in packs.packs()[p].files.values() if f.credit}))


def main(argv: list[str]) -> int:
    if argv[:1] != ["write"]:
        sys.stdout.write((__doc__ or "") + "\n")
        return 2
    page = Path(__file__).resolve().parents[4] / "docs" / "research" / "producer" / "RACKS.md"
    page.write_text(report(), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
