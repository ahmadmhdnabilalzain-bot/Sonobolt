"""Recorded, playable instruments for the producer (DJAI-683): a small sampler of our own and what it plays.

The recordings are the ``pack_inst_*.json`` packs beside this module (CC0 or CC-BY, ``python -m djai.lean.producer.packs
fetch``). A file of a set is ``<set>/<midi>_v<layer>_r<take>``: the note the maker named, soft to loud, round robin.

* **Tuning.** Every recording's pitch is measured near its named note (``cents_off``) and taken out, so a note comes out at
  the pitch asked for, quarter tones too.
* **Loudness.** Every recording is brought to one K-weighted level; ``velocity`` then sets the level and picks the layer.
* **Length.** Bowed and blown sounds loop (a seam found by likeness, cross-faded); struck and plucked ones die by themselves.
* **Legato.** On the one-voice instruments a note that follows straight on takes over without a new attack.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache, partial
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, resample_poly, sosfilt

from ..loudness import k_weight
from . import packs
from .sound_registry import Event, Param, Sound, register

LEVEL_DB = -20.0                  # K-weighted level of the loudest 400 ms of any recording at velocity 0.8
_FILE = re.compile(r"^(?P<set>[^/]+)/(?P<midi>\d{3})_v(?P<layer>\d+)_r(?P<take>\d+)\.\w+$")
LEGATO_GAP, LEGATO_LAP, CROSS = 0.03, 0.09, 0.06      # seconds
LONGEST = 14.0                                        # seconds kept of a recording


@dataclass(frozen=True)
class Inst:
    name: str
    role: str
    words: str
    voices: tuple                 # what every note plays at once; each voice: ((pack, set, from note, below note), ...)
    low: float
    high: float
    loop: bool = False            # held as long as the key: the recording is looped
    legato: bool = False
    release: float = 0.3
    bright: float = 0.0           # dB above 3 kHz
    onset: float = -34.0          # where the note begins, dB under its peak: later for slow bows, so they are not late


@dataclass(frozen=True)
class Take:
    """One recording, measured: its true pitch, the gain that levels it, and where it loops."""
    audio: np.ndarray             # (frames, 2) float32 at ``rate``, from the onset
    rate: int
    root: float                   # MIDI number it really sounds
    gain: float
    loop: np.ndarray | None       # the seamless stretch that repeats after ``start`` frames
    start: int

    def frames(self, n: int) -> np.ndarray:
        """The first ``n`` frames, looped as often as needed; a sound that does not loop just ends."""
        if self.loop is None or n <= self.start:
            return self.audio[:n]
        reps = (n - self.start) // len(self.loop) + 1
        return np.concatenate([self.audio[:self.start], np.tile(self.loop, (reps, 1))])[:n]


def freq(midi: float) -> float:
    return 440.0 * 2.0 ** ((midi - 69.0) / 12.0)


def cents_off(mono: np.ndarray, rate: int, midi: float, span: float = 150.0) -> float:
    """How many cents a recording lies from ``midi``: in short frames the pitch near it whose first harmonics hold the most, and
    the median of the frames that still sound. The attack is left out: a pluck begins off its pitch. The octave must be right."""
    f0 = freq(midi)
    size = int(min(max(24 / f0, 0.18), 0.6) * rate)                       # at least 24 periods, so that a low note is read too
    offsets = np.arange(-span, span + 1.0, 2.0)
    found, weight = [], []
    rings = np.linalg.norm(mono[int(0.25 * rate):int(0.35 * rate)]) > 0.1 * np.linalg.norm(mono[:int(0.1 * rate)])
    start = int(min((0.1 if rings else 0.02) * rate, max(len(mono) - size, 0)))
    for at in range(start, max(len(mono) - size // 2, start + 1), size // 2)[:10]:
        frame = mono[at:at + size]
        if len(frame) < size // 2:
            break
        spec = np.abs(np.fft.rfft(frame * np.hanning(len(frame)), 8 * size))
        bins = np.arange(len(spec)) * rate / (8 * size)
        score = sum(w * np.interp(k * f0 * 2.0 ** (offsets / 1200), bins, spec) for k, w in ((1, 1.0), (2, 0.6), (3, 0.4), (4, 0.25)))
        best = int(np.argmax(score))
        if not 0 < best < len(offsets) - 1:
            continue
        # then the strongest of those harmonics to a fraction of a bin, by a parabola over its top
        peaks = []
        for k in (1, 2, 3, 4):
            mid = k * f0 * 2.0 ** (offsets[best] / 1200) * 8 * size / rate
            lo, hi = max(int(mid * 0.985), 1), min(int(mid * 1.015) + 2, len(spec) - 1)
            if hi > lo:
                i = lo + int(np.argmax(spec[lo:hi]))
                a, b, c = np.log(spec[i - 1:i + 2] + 1e-12)
                d = 0.5 * (a - c) / (a - 2 * b + c) if a - 2 * b + c < 0 else 0.0
                peaks.append((spec[i], (i + d) * rate / (8 * size) / k))
        if peaks:                                   # the lowest harmonic that is really there: higher ones of a string run sharp
            strong = max(peaks)[0]
            found.append(1200 * np.log2(next(f for level, f in peaks if level >= 0.2 * strong) / f0))
            weight.append(float(np.sum(np.square(frame))))
    if not found:
        return 0.0
    return float(np.median(np.asarray(found)[np.asarray(weight) >= 0.003 * max(weight)]))


def _envelope(x: np.ndarray, rate: int, win: float) -> np.ndarray:
    n = max(int(win * rate), 1)
    run = np.concatenate([[0.0], np.cumsum(np.square(x, dtype=np.float64))])
    at = np.arange(len(x))
    lo, hi = np.maximum(at - n // 2, 0), np.minimum(at + n - n // 2, len(x))
    return np.sqrt(np.maximum(run[hi] - run[lo], 0.0) / n)


def _seam(audio: np.ndarray, rate: int) -> tuple[np.ndarray | None, int]:
    """``(stretch that repeats, where it begins)``: its end is cross-faded into what came before its beginning."""
    mono = audio.mean(1).astype(np.float64)
    env = _envelope(mono, rate, 0.05)
    n = len(mono)
    steady = np.flatnonzero(env > 0.6 * np.median(env[n // 4:3 * n // 4 + 1]))
    end = int(min(steady[-1] if len(steady) else n, 0.9 * n))
    w = int(min(0.09 * rate, end // 5))
    first = int(max(min(0.35 * rate, 0.25 * end), w))
    last = int(max(end - 0.6 * rate, first + 1))
    if w < 64 or end - first < 4 * w:
        return None, 0
    tail = mono[end - w:end]
    near = mono[first - w:last]
    dots, power = _fft_valid(near, tail[::-1]), _fft_valid(np.square(near), np.ones(w))
    like = dots / np.sqrt(np.maximum(power, 1e-12) * max(float(tail @ tail), 1e-12))
    a = first + int(np.argmax(like))
    rho = float(np.clip(like[a - first], 0.0, 1.0))
    body = audio[a:end].copy()
    r = np.linspace(0.0, 1.0, w, dtype=np.float32)[:, None]
    norm = np.sqrt((1 - r) ** 2 + r ** 2 + 2 * r * (1 - r) * rho)       # keeps the level when the two are not alike
    body[-w:] = ((1 - r) * audio[end - w:end] + r * audio[a - w:a]) / norm
    return body, a


def _fft_valid(x: np.ndarray, h: np.ndarray) -> np.ndarray:
    n = 1 << int(np.ceil(np.log2(len(x) + len(h))))
    return np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(h, n), n)[len(h) - 1:len(x)]


@lru_cache(maxsize=192)
def read_take(path: Path, midi: int, loop: bool, onset: float) -> Take:
    audio, rate = sf.read(path, dtype="float32", always_2d=True)
    audio = np.repeat(audio, 2, 1) if audio.shape[1] == 1 else audio[:, :2].copy()
    env = _envelope(audio.mean(1), rate, 0.005)
    begin = int(np.argmax(env >= env.max() * 10 ** (onset / 20)))
    audio = audio[max(begin - int(0.004 * rate), 0):][:int(LONGEST * rate)]
    fade = min(int((0.012 if onset > -30 else 0.002) * rate), len(audio))
    audio[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)[:, None]
    mono = audio.mean(1).astype(np.float64)
    power = np.sum(np.square(k_weight(audio[:4 * rate], rate)), axis=1)
    win = min(int(0.4 * rate), len(power))
    run = np.concatenate([[0.0], np.cumsum(power)])
    loudest = float(np.max(run[win:] - run[:-win])) / win
    gain = 10 ** (LEVEL_DB / 20) / max(np.sqrt(loudest / 2), 1e-6)
    body, start = _seam(audio, rate) if loop else (None, 0)
    if body is None:                                                      # the file may be cut off while still sounding
        tail = min(int(0.02 * rate), len(audio))
        audio[len(audio) - tail:] *= np.linspace(1.0, 0.0, tail, dtype=np.float32)[:, None]
    return Take(audio, rate, midi + cents_off(mono, rate, midi) / 100, float(gain), body, start)


def zones(voice: tuple) -> dict:
    """``{note: [[take paths of the softest layer], ...]}`` of one voice, from the packs' file lists."""
    found: dict[int, dict[int, list]] = {}
    for pack_name, part, low, below in voice:
        pack = packs.packs()[pack_name]
        for name in sorted(pack.files):
            m = _FILE.match(name)
            if m and m["set"] == part and low <= int(m["midi"]) < below:
                found.setdefault(int(m["midi"]), {}).setdefault(int(m["layer"]), []).append((pack, name))
    return {note: [[p.path(f) for p, f in layers[k]] for k in sorted(layers)] for note, layers in sorted(found.items())}


def ready(inst: Inst) -> bool:
    try:
        wanted = [(packs.packs()[pack], part) for voice in inst.voices for pack, part, _, _ in voice]
    except (KeyError, ValueError):
        return False
    return all(pack.here(f) for pack, part in wanted for f in pack.files if f.startswith(part + "/"))


def _legato(events: list[Event], on: bool) -> tuple[dict, dict]:
    """``(index -> where it is cut off for the next note, indexes that take over without an attack)``."""
    cut, slurred = {}, set()
    if not on:
        return cut, slurred
    order = sorted(range(len(events)), key=lambda i: events[i].start)
    for k in range(1, len(order)):
        a, b = events[order[k - 1]], events[order[k]]
        alone = (k + 1 == len(order) or events[order[k + 1]].start > b.start + 0.02) and (k < 2 or events[order[k - 2]].start < a.start - 0.02)
        if alone and b.start > a.start + 0.02 and -LEGATO_LAP <= b.start - (a.start + a.length) <= LEGATO_GAP and a.pitch != b.pitch:
            cut[order[k - 1]] = b.start
            slurred.add(order[k])
    return cut, slurred


def render(inst: Inst, events: Sequence[Event], rate: int, values: dict) -> np.ndarray:
    """The whole part at once; the same events, rate and values give the same samples."""
    events = list(events)
    release, attack = values.get("release", inst.release), values.get("attack", 0.0)
    cut, slurred = _legato(events, inst.legato)
    maps = [zones(v) for v in inst.voices]
    share = 1.0 / np.sqrt(len(maps))
    resampled: dict = {}
    notes = []
    for i, e in enumerate(events):
        amp = share * (max(e.velocity, 0.0) / 0.8) ** 1.4
        if amp <= 0:
            continue
        hold = max(e.length, 0.03)
        fall = release
        if i in cut:
            hold, fall = max(cut[i] - e.start, 0.02), CROSS
        skip = 0.12 if i in slurred else 0.0
        for zmap in maps:
            note = min(zmap, key=lambda n: (abs(n - e.pitch), n))
            layers = zmap[note]
            takes = layers[min(int(max(e.velocity, 0.0) * len(layers)), len(layers) - 1)]
            take = read_take(takes[e.nth % len(takes)], note, inst.loop, inst.onset)
            ratio = 2.0 ** ((e.pitch - take.root) / 12) * take.rate / rate
            frac = Fraction(1 / ratio).limit_denominator(4000)
            lead = int(skip * rate)
            want = lead + int((hold + fall) * rate)
            key = (takes[e.nth % len(takes)], frac)
            shifted, whole = resampled.get(key, (None, False))
            if shifted is None or (len(shifted) < want and not whole):
                source = take.frames(int((want + rate // 2) * ratio) + 64)
                shifted = resample_poly(source, frac.numerator, frac.denominator, axis=0).astype(np.float32)
                resampled[key] = (shifted, take.loop is None and len(source) == len(take.audio))
            y = resampled[key][0][lead:want] * np.float32(take.gain * amp)
            if len(y) == 0:
                continue
            rise = int(max(CROSS if i in slurred else attack, 0.0) * rate)
            if rise:
                n = min(rise, len(y))
                y[:n] *= np.sin(np.linspace(0, np.pi / 2, rise, dtype=np.float32)[:n])[:, None] if i in slurred else \
                    np.linspace(0, 1, rise, dtype=np.float32)[:n, None]
            off = int(hold * rate)
            if off < len(y):
                n = max(int(fall * rate), 1)
                t = np.arange(len(y) - off, dtype=np.float32) / n
                shape = np.cos(np.clip(t, 0, 1) * np.pi / 2) if i in cut else np.square(np.clip(1 - t, 0, 1))
                y[off:] *= shape[:, None]
            notes.append((int(round(e.start * rate)), y))
    end = max((at + len(y) for at, y in notes), default=0)
    out = np.zeros((end, 2), np.float32)
    for at, y in notes:
        out[at:at + len(y)] += y
    bright = values.get("bright", inst.bright)
    if bright and end:
        high = sosfilt(butter(1, 3000, "highpass", fs=rate, output="sos"), out, axis=0)
        out = (out + (10 ** (bright / 20) - 1) * high).astype(np.float32)
    return out


def _one(pack: str, part: str, low: int = 0, below: int = 128) -> tuple:
    return (pack, part, low, below)


def _v(*sources: tuple) -> tuple:
    return (sources,)


V, S = "inst_vcsl", "inst_vsco"
INSTRUMENTS = [
    Inst("piano.house", "chords", "bright upright piano: house stabs and piano riffs", _v(_one(V, "upright")), 33, 96,
         release=0.18, bright=4.0),
    Inst("piano.grand", "chords", "clear bright grand: pop chords, arpeggios, ballad breaks", _v(_one("inst_salamander", "grand")), 24, 103,
         release=0.25, bright=2.0),
    Inst("epiano.rhodes", "chords", "warm Rhodes with bell and bark: deep house, amapiano chords", _v(_one("inst_rhodes", "rhodes")), 31, 94,
         release=0.25),
    Inst("epiano.wurli", "chords", "reedy Wurlitzer with bite: funky off-beat chords", _v(_one("inst_wurli", "wurli")), 36, 90, release=0.2),
    Inst("epiano.fm", "chords", "glassy FM piano of the late eighties: thin bright house chords", _v(_one(V, "fmpiano")), 31, 91, release=0.2),
    Inst("organ.pipe", "chords", "full pipe organ, held: big wide chords under a break", _v(_one(V, "organ")), 36, 84, loop=True, release=0.15,
         onset=-20),
    Inst("organ.accordion", "lead", "button accordion, held: folk and shaabi-like hooks", _v(_one("inst_accordion", "accordion")), 47, 82,
         loop=True, release=0.08, onset=-20),
    Inst("strings.section", "texture", "string section, bowed and held: pads and swells under the voice",
         _v(_one(S, "cellos", 0, 55), _one(S, "violas", 55, 64), _one(S, "violins", 64, 128)), 36, 86, loop=True, release=0.35, onset=-16),
    Inst("strings.stabs", "chords", "string section, short bow: driving ostinatos and hits",
         _v(_one(S, "cellos_spic", 0, 55), _one(S, "violas_spic", 55, 62), _one(S, "violins_spic", 62, 128)), 36, 86, release=0.2),
    Inst("strings.pizz", "chords", "plucked string section: light bouncing chords and figures",
         _v(_one(S, "cellos_pizz", 0, 55), _one(S, "violins_pizz", 55, 128)), 36, 84, release=0.25),
    Inst("strings.violin", "lead", "solo violin with vibrato, legato: singing lead lines, Arabic hooks", _v(_one(S, "violin")), 55, 93,
         loop=True, legato=True, release=0.15, onset=-16),
    Inst("strings.violin_short", "lead", "solo violin, short bow: quick oriental and dance riffs", _v(_one(S, "violin_spic")), 55, 93,
         release=0.15),
    Inst("guitar.nylon", "chords", "nylon classical guitar: picked figures, Latin and oriental plucking", _v(_one("inst_classical", "nylon")),
         40, 84, release=0.15),
    Inst("guitar.steel", "chords", "steel-string archtop, miked: strummed or picked acoustic figures", _v(_one("inst_shiny", "steel")), 40, 84,
         release=0.15),
    Inst("guitar.electric", "lead", "clean electric guitar: riffs and chops", _v(_one("inst_blackgreen", "clean")), 40, 86, release=0.1),
    Inst("guitar.muted", "chords", "short muted electric guitar: funk and afro chops, plucked sixteenths", _v(_one("inst_blackgreen", "muted")),
         40, 86, release=0.06),
    Inst("zither.tranh", "lead", "plucked zither (Vietnamese dan tranh), the nearest recording to a qanun", _v(_one(V, "dantranh")), 45, 84,
         release=0.5),
    Inst("zither.prime", "lead", "bright small zither, a thin high qanun-like pluck", _v(_one("inst_zither", "zither")), 67, 96, release=0.4),
    Inst("wind.flute", "lead", "flute, legato: airy hooks; low and soft it stands in for a ney", _v(_one(S, "flute")), 60, 93,
         loop=True, legato=True, release=0.12, onset=-18),
    Inst("wind.flute_short", "lead", "flute, short tongued notes: bouncing riffs", _v(_one(S, "flute_stac")), 67, 96, release=0.1),
    Inst("reed.oboe", "lead", "oboe, legato: nasal reedy lead", _v(_one(S, "oboe")), 58, 86, loop=True, legato=True, release=0.1, onset=-18),
    Inst("reed.chanter", "lead", "bagpipe chanter, a loud raw double reed: the nearest recording to a mizmar", _v(_one("inst_bagpipe", "chanter")),
         65, 81, loop=True, legato=True, release=0.06, onset=-20),
    Inst("reed.sax", "lead", "saxello (a straight soprano sax), legato: snake-charming leads", _v(_one(V, "saxello")), 55, 86,
         loop=True, legato=True, release=0.1, onset=-18),
    Inst("fiddle.erhu", "lead", "two-string bowed fiddle (erhu), near a rababa: sliding-voiced lead", _v(_one("inst_erhu", "erhu")), 62, 84,
         loop=True, legato=True, release=0.12, onset=-18),
    Inst("fiddle.erhu_short", "lead", "erhu, short bow strokes: nimble folk riffs", _v(_one("inst_erhu", "erhu_stac")), 62, 84,
         release=0.1),
    Inst("brass.stabs", "chords", "trumpet and trombone short together: brass hits",
         ((_one(S, "trumpet_stac"),), (_one(S, "trombone_stac"),)), 46, 74, release=0.12),
    Inst("mallet.marimba", "lead", "marimba: woody plucks for afro house and amapiano hooks", _v(_one(V, "marimba")), 41, 96, release=0.4),
    Inst("mallet.kalimba", "lead", "kalimba (thumb piano): small glinting figures", _v(_one(V, "kalimba")), 57, 83, release=0.5),
    Inst("mallet.vibes", "chords", "vibraphone, hard mallets: ringing chords and bells", _v(_one(V, "vibes")), 53, 89, release=0.35),
    Inst("bass.upright", "bass", "double bass, plucked: warm acoustic bass lines", _v(_one("inst_meatbass", "upright_bass")), 26, 60,
         release=0.12),
    Inst("bass.finger", "bass", "electric bass guitar, plucked: round funk and disco lines", _v(_one("inst_bbbass", "finger_bass")), 28, 67,
         release=0.08),
]


def sound(inst: Inst) -> Sound:
    sources = sorted({pack for voice in inst.voices for pack, _, _, _ in voice})
    licence = ", ".join(f"{p} {packs.read_pack(packs.MANIFESTS / f'pack_{p}.json').license}" for p in sources)
    return Sound(inst.name, "notes", inst.role, inst.words, partial(render, inst), licence, inst.low, inst.high,
                 {"release": Param(0.02, 3.0, inst.release, "seconds after the key is let go"),
                  "attack": Param(0.0, 2.0, 0.0, "extra swell at the start, seconds"),
                  "bright": Param(-12.0, 12.0, inst.bright, "dB above 3 kHz")},
                 partial(ready, inst))


for _inst in INSTRUMENTS:
    register(sound(_inst))
