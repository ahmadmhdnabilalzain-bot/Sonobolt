"""The producer's keys set (DJAI-695): pianos played from many-layered recordings, made to move, and finished.

Sounds: ``keys.grand``, ``keys.house_piano``, ``keys.tine``, and ``keys.lofi`` (the tine piano worn). The recordings are the
``pack_keys_*.json`` packs beside this module (CC-BY, credit in the manifest; ``python -m djai.lean.producer.packs fetch
keys_grand keys_tine``). Nothing of any product is copied.

What makes a note move, all the same for the same events:

* **Velocity changes the tone.** Each velocity picks a recorded layer; between layers a low-pass closes (softer) or a high
  shelf opens (harder), and only then is the level set.
* **No two the same.** A repeated note takes the neighbouring layer's recording every other time; each note is off by up to
  1.5 cents, 2.5 ms and 2 % of velocity.
* **Release and pedal.** The grand's own key-release noise at note-off, and its pedal noise where the harmony changes.
* **Finish** (on the whole part): low cut, a cut in the middle and a lift at 3 kHz, new overtones on top (``air``),
  compression, soft saturation, a short room of our own, made width (``spread``) and a ``width`` of the sides: all width is
  in the sides alone, so mono hears none of it.
* **Wear** (``wear`` 0 to 1): slow pitch wow, faster flutter, a closed top, more drive, and hiss that only lives under the
  notes.

Limits: the "round robin" is another layer, not another take (the sets have one take a layer); the house piano is the grand,
hard and bright, not a recording of a house piano; nothing has been judged by ear.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache, partial

import numpy as np
import soundfile as sf
from scipy.signal import butter, fftconvolve, lfilter, resample_poly, sosfilt

from . import packs
from .sound_registry import Event, Param, Sound, register
from .sounds_instruments import read_take

CENTS, LATE, LOOSE = 1.5, 0.0025, 0.02          # how far a note may be off: pitch, seconds, velocity
RELEASE_GAIN = 0.5                              # of the grand's own level of its release noise
PEDAL_GAIN = 0.35
KNEE_DB, RATIO = -14.0, 3.5                     # the compressor: threshold under the part's loud level, and its ratio


@dataclass(frozen=True)
class Keys:
    name: str
    words: str
    pack: str                   # the pack and its folder of notes
    part: str
    layers: tuple[int, ...]     # the recorded layers used, softest first
    low: float
    high: float
    release: float = 0.25
    bright: float = 0.0         # dB of the high shelf above 6 kHz
    room: float = 0.15          # share of the room
    wear: float = 0.0
    noise: float = 0.5          # release and pedal noise
    width: float = 1.0
    body: float = 0.4           # how much of the boxy middle (220 to 700 Hz) is taken out
    air: float = 0.0            # new overtones above 5 kHz, made from what lies above 2 kHz
    spread: float = 0.0         # copies in the sides only, which mono does not hear
    air_from: float = 2000.0    # where the new overtones are made from, Hz: lower for a dark instrument


KEYS = (
    Keys("keys.grand", "full grand piano, six touch layers, with its key and pedal noises: pop and house chords, riffs, breaks",
         "keys_grand", "grand", (1, 2, 3, 4, 5, 6), 36, 96, width=0.8, body=0.55, air=0.5),
    Keys("keys.house_piano", "the grand struck hard and made bright and dense: house stabs and piano riffs over a beat",
         "keys_grand", "grand", (4, 5, 6), 43, 96, release=0.12, bright=5.0, room=0.1, noise=0.2, width=0.7, body=0.55, air=0.7),
    Keys("keys.tine", "tine electric piano, bell when hit hard: deep house, R&B and amapiano chords",
         "keys_tine", "tine", (1, 2, 3, 4, 5), 31, 94, release=0.2, room=0.18, noise=0.0, width=1.2, bright=4.0, body=0.6, air=0.6, spread=0.9, air_from=900.0),
    Keys("keys.lofi", "the tine piano worn: wow, flutter, hiss and a closed top, for lo-fi and R&B breaks",
         "keys_tine", "tine", (1, 2, 3), 31, 88, release=0.3, room=0.2, wear=0.7, noise=0.0, air=0.2, spread=0.7, air_from=900.0),
)


def _zones(keys: Keys) -> dict[int, list]:
    """``{note: [path of each layer, softest first]}``; a note without all layers takes the nearest it has."""
    pack = packs.packs()[keys.pack]
    found: dict[int, dict[int, str]] = {}
    for name in pack.files:
        folder, _, rest = name.partition("/")
        if folder == keys.part and "_v" in rest:
            note, layer = rest.split("_v")
            found.setdefault(int(note), {})[int(layer.split("_")[0])] = name
    return {note: [pack.path(layers[min(layers, key=lambda k: abs(k - want))]) for want in keys.layers]
            for note, layers in sorted(found.items())}


def ready(keys: Keys) -> bool:
    try:
        pack = packs.packs()[keys.pack]
    except (KeyError, ValueError):
        return False
    return all(pack.path(name).is_file() for name in pack.files)


def files_of(name: str) -> list[tuple[str, str]] | None:
    """``[(pack, file), ...]`` behind a sound of this module, for the credits; None for any other name."""
    keys = next((k for k in KEYS if k.name == name), None)
    return None if keys is None else [(keys.pack, file) for file in packs.packs()[keys.pack].files]


@lru_cache(maxsize=128)
def _noise_file(pack: str, name: str) -> tuple[np.ndarray, int]:
    p = packs.packs()[pack]
    audio, rate = sf.read(p.path(name), dtype="float32", always_2d=True)
    return np.repeat(audio, 2, 1) if audio.shape[1] == 1 else audio[:, :2], rate


def _at_rate(x: np.ndarray, source: float, rate: int) -> np.ndarray:
    frac = Fraction(rate / source).limit_denominator(1000)
    return x if frac == 1 else resample_poly(x, frac.numerator, frac.denominator, axis=0).astype(np.float32)


def _shelf(x: np.ndarray, hz: float, db: float, rate: int) -> np.ndarray:
    high = sosfilt(butter(1, hz, "highpass", fs=rate, output="sos"), x, axis=0)
    return (x + (10 ** (db / 20) - 1) * high).astype(np.float32)


def _tone(y: np.ndarray, velocity: float, layer: int, layers: int, rate: int) -> np.ndarray:
    """What the velocity asks beyond the recorded layer: softer than its middle closes the top, harder opens it."""
    off = velocity * layers - (layer + 0.5)                       # in layers
    if off < -0.05:
        return sosfilt(butter(1, min(17000.0 * 2.0 ** (1.6 * off), 0.45 * rate), "lowpass", fs=rate, output="sos"), y, axis=0).astype(np.float32)
    return _shelf(y, 2500.0, 2.5 * off, rate) if off > 0.05 else y


def _notes(keys: Keys, events: list[Event], rate: int, release: float, noise: float) -> np.ndarray:
    zones = _zones(keys)
    played: dict[int, int] = {}
    parts: list[tuple[int, np.ndarray]] = []
    shifted: dict = {}
    for e in events:
        if e.velocity <= 0:
            continue
        rng = np.random.default_rng([e.nth, int(round(e.pitch * 100))])
        cents, late, loose = rng.uniform(-1, 1, 3) * (CENTS, LATE, LOOSE)
        velocity = float(np.clip(e.velocity + loose, 0.02, 1.0))
        note = min(zones, key=lambda n: (abs(n - e.pitch), n))
        layers = len(zones[note])
        layer = min(int(velocity * layers), layers - 1)
        again = played.get(int(round(e.pitch)), 0)
        played[int(round(e.pitch))] = again + 1
        if again % 2 and layers > 1:                              # the same key again: the neighbouring recording
            layer = layer - 1 if velocity * layers - layer < 0.5 and layer else min(layer + 1, layers - 1)
        take = read_take(zones[note][layer], note, False, -34.0)
        ratio = 2.0 ** ((e.pitch + cents / 100 - take.root) / 12) * take.rate / rate
        hold = max(e.length, 0.05)
        want = int((hold + release) * rate)
        frac = Fraction(1 / ratio).limit_denominator(1500)
        key = (note, layer, frac)
        if key not in shifted or len(shifted[key]) < want:
            source = take.audio[:int((want + rate // 2) * ratio) + 64]
            shifted[key] = resample_poly(source, frac.numerator, frac.denominator, axis=0).astype(np.float32)
        y = shifted[key][:want] * np.float32(take.gain * (velocity / 0.8) ** 1.3)
        off = int(hold * rate)
        if off < len(y):
            t = np.arange(len(y) - off, dtype=np.float32) / max(int(release * rate), 1)
            y[off:] *= np.square(np.clip(1 - t, 0, 1))[:, None]
        at = max(int(round((e.start + late) * rate)), 0)
        parts.append((at, _tone(y, velocity, layer, layers, rate)))
        if noise > 0:
            name = f"release/{note:03d}.flac"
            if name in packs.packs()[keys.pack].files:
                click, source = _noise_file(keys.pack, name)
                click = _at_rate(click[:int(0.4 * source)], source, rate)
                parts.append((at + off, click * np.float32(RELEASE_GAIN * noise * velocity)))
    if noise > 0:
        parts += _pedal(keys, events, rate, noise)
    end = max((at + len(y) for at, y in parts), default=0)
    out = np.zeros((end, 2), np.float32)
    for at, y in parts:
        out[at:at + len(y)] += y
    return out


def _pedal(keys: Keys, events: list[Event], rate: int, noise: float) -> list[tuple[int, np.ndarray]]:
    """The pedal lifts and goes down again where a new chord of three notes or more begins."""
    if "pedal/down.flac" not in packs.packs()[keys.pack].files:
        return []
    chords: dict[int, set[int]] = {}
    for e in events:
        chords.setdefault(int(round(e.start / 0.03)), set()).add(int(round(e.pitch)))
    parts, before = [], None
    for at, pitches in sorted(chords.items()):
        if len(pitches) >= 3 and pitches != before:
            for name, late in (("pedal/up.flac", -0.01), ("pedal/down.flac", 0.05)):
                x, source = _noise_file(keys.pack, name)
                parts.append((max(int((at * 0.03 + late) * rate), 0), _at_rate(x[:int(0.8 * source)], source, rate) * np.float32(PEDAL_GAIN * noise * 0.3)))
            before = pitches
    return parts


def _compress(x: np.ndarray, rate: int) -> np.ndarray:
    """A feed-forward compressor on the level of both channels: 12 ms up, 150 ms down, make-up for what the loud parts lose."""
    hop = max(rate // 1000, 1)
    n = len(x) // hop + 1
    power = np.pad(np.square(x, dtype=np.float64).mean(axis=1), (0, n * hop - len(x))).reshape(n, hop).mean(axis=1)
    if power.max() <= 0:
        return x
    up, down = np.exp(-1 / 12.0), np.exp(-1 / 150.0)
    level, env = 0.0, np.empty(n)
    for i, p in enumerate(power):
        level = (up if p > level else down) * (level - p) + p
        env[i] = level
    db = 10 * np.log10(env + 1e-12)
    threshold = np.percentile(db[db > db.max() - 40], 95) + KNEE_DB
    gain = -np.maximum(db - threshold, 0) * (1 - 1 / RATIO)
    gain += -KNEE_DB * (1 - 1 / RATIO) * 0.6
    curve = np.interp(np.arange(len(x)), np.arange(n) * hop + hop / 2, 10 ** (gain / 20))
    return (x * curve[:, None]).astype(np.float32)


@lru_cache(maxsize=4)
def _room_ir(rate: int) -> np.ndarray:
    """0.7 s of decaying noise, two of them unlike each other, after 14 ms."""
    t = np.arange(int(0.7 * rate)) / rate
    noise = np.random.default_rng(695).standard_normal((len(t), 2)) * np.exp(-t / 0.11)[:, None]
    noise = sosfilt(butter(2, (250, 6500), "bandpass", fs=rate, output="sos"), noise, axis=0)
    ir = np.concatenate([np.zeros((int(0.014 * rate), 2)), noise])
    return ir / np.sqrt((ir ** 2).sum(axis=0))


def _room(x: np.ndarray, rate: int, share: float) -> np.ndarray:
    """The wet side (left minus right of two unlike tails) vanishes in mono; a quarter as much wet sits in the middle."""
    ir = _room_ir(rate)
    mono = x.mean(axis=1)
    wet = np.stack([fftconvolve(mono, ir[:, k])[:len(mono) + len(ir) // 2] for k in (0, 1)], axis=1)
    mid, side = wet.mean(axis=1), (wet[:, 0] - wet[:, 1]) / 2
    dry = np.pad(x, ((0, len(wet) - len(x)), (0, 0)))
    return (dry + share * np.stack([0.5 * mid + side, 0.5 * mid - side], axis=1)).astype(np.float32)


def _wear(x: np.ndarray, rate: int, wear: float) -> np.ndarray:
    """Tape and age: wow (0.6 Hz, to 12 cents), flutter (7 Hz, to 5 cents), a top closed down to 4.5 kHz, drive and hiss."""
    t = np.arange(len(x)) / rate
    late = np.zeros(len(x))
    for hz, cents in ((0.6, 12.0), (7.0, 5.0)):
        depth = (2 ** (cents * wear / 1200) - 1) * rate / (2 * np.pi * hz)     # samples that give that many cents
        late += depth * (1 - np.cos(2 * np.pi * hz * t))
    at = np.clip(np.arange(len(x)) - late, 0, len(x) - 1)
    y = np.stack([np.interp(at, np.arange(len(x)), x[:, c]) for c in range(2)], axis=1)
    y = sosfilt(butter(2, 16000.0 * (4500 / 16000) ** wear, "lowpass", fs=rate, output="sos"), y, axis=0)
    hiss = sosfilt(butter(2, (700, 7000), "bandpass", fs=rate, output="sos"), np.random.default_rng(20).standard_normal((len(x), 2)), axis=0)
    under = np.sqrt(np.maximum(lfilter([1 - np.exp(-1 / (0.15 * rate))], [1, -np.exp(-1 / (0.15 * rate))], (y ** 2).mean(axis=1)), 0))
    return (y + hiss * under[:, None] * wear * 10 ** (-24 / 20)).astype(np.float32)          # the hiss sits 24 dB under the notes


def _excite(x: np.ndarray, rate: int, air: float, crossover: float) -> np.ndarray:
    """A piano has little above 5 kHz; a record's keys have. The part above ``crossover`` is bent hard and only the new
    overtones above twice it are added back."""
    high = sosfilt(butter(2, crossover, "highpass", fs=rate, output="sos"), x, axis=0)
    level = float(np.percentile(np.abs(high), 99.5))
    if level <= 0:
        return x
    up = resample_poly(high / level, 2, 1, axis=0)                    # bent at twice the rate, so that little folds back
    bent = resample_poly(np.tanh(3.0 * up) * level, 1, 2, axis=0)[:len(x)]
    new = sosfilt(butter(2, 2.5 * crossover, "highpass", fs=rate, output="sos"), bent, axis=0)
    return (x + 1.6 * air * new).astype(np.float32)


def _spread(mid: np.ndarray, rate: int, amount: float) -> np.ndarray:
    """A side signal made of two short late copies of the middle: wide on two speakers, gone without a trace in mono."""
    a, b = int(0.011 * rate), int(0.017 * rate)
    side = np.zeros_like(mid)
    side[a:] += mid[:-a]
    side[b:] -= mid[:-b]
    return amount * 0.5 * side


def _finish(x: np.ndarray, rate: int, bright: float, room: float, wear: float, width: float, body: float, air: float,
            spread: float, air_from: float) -> np.ndarray:
    x = sosfilt(butter(2, 55, "highpass", fs=rate, output="sos"), x, axis=0).astype(np.float32)
    dip = sosfilt(butter(1, (220, 700), "bandpass", fs=rate, output="sos"), x, axis=0)          # the boxy middle
    lift = sosfilt(butter(1, (2000, 4500), "bandpass", fs=rate, output="sos"), x, axis=0)       # where a piano cuts through
    x = (x - body * dip + 0.35 * lift).astype(np.float32)
    if bright:
        x = _shelf(x, 6000.0, bright, rate)
    if air > 0:
        x = _excite(x, rate, air, air_from)
    if wear > 0:
        x = _wear(x, rate, wear)
    x = _compress(x, rate)
    peak = float(np.abs(x).max())
    if peak > 0:                                                  # soft saturation counted from the part's own peak
        drive = 0.9 + 1.4 * wear
        x = (np.tanh(drive * x / peak) / np.tanh(drive) * peak).astype(np.float32)
    if room > 0:
        x = _room(x, rate, room)
    mid, side = x.mean(axis=1), (x[:, 0] - x[:, 1]) / 2 * width
    if spread > 0 and len(mid) > rate // 50:
        side = side + _spread(mid, rate, spread)
    side = sosfilt(butter(2, 180, "highpass", fs=rate, output="sos"), side)       # the low end stays in the middle
    return np.stack([mid + side, mid - side], axis=1).astype(np.float32)


def render(keys: Keys, events: Sequence[Event], rate: int, values: dict) -> np.ndarray:
    events = list(events)
    release, noise = values.get("release", keys.release), values.get("noise", keys.noise)
    dry = _notes(keys, events, rate, release, noise)
    if not len(dry) or not np.any(dry):
        return dry
    made = _finish(dry, rate, values.get("bright", keys.bright), values.get("room", keys.room), values.get("wear", keys.wear),
                   values.get("width", keys.width), keys.body, values.get("air", keys.air), values.get("spread", keys.spread), keys.air_from)
    loud = float(np.percentile(np.abs(made).max(axis=1), 99.9))
    made *= np.float32(min(0.6 / max(loud, 1e-9), 4.0))             # one level for every part; the desk sets the balance
    return np.clip(made, -0.98, 0.98)


def sound(keys: Keys) -> Sound:
    licence = f"{keys.pack} {packs.read_pack(packs.MANIFESTS / f'pack_{keys.pack}.json').license}"
    params = {"release": Param(0.02, 3.0, keys.release, "seconds after the key is let go"),
              "bright": Param(-12.0, 12.0, keys.bright, "dB above 6 kHz"),
              "room": Param(0.0, 0.6, keys.room, "share of the room; 0 is dry"),
              "wear": Param(0.0, 1.0, keys.wear, "worn tape: wow, flutter, hiss, closed top"),
              "noise": Param(0.0, 1.0, keys.noise, "key release and pedal noise"),
              "width": Param(0.0, 2.0, keys.width, "of the sides; the middle is not touched"),
              "air": Param(0.0, 1.0, keys.air, "new overtones above 5 kHz"),
              "spread": Param(0.0, 1.0, keys.spread, "made width in the sides only, silent in mono")}
    return Sound(keys.name, "notes", "chords", keys.words, partial(render, keys), licence, keys.low, keys.high, params, partial(ready, keys))


for _keys in KEYS:
    register(sound(_keys))
