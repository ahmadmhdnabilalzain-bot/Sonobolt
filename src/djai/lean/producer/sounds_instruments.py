"""Recorded, playable instruments for the producer (DJAI-683): a small sampler of our own and what it plays.

The recordings are the ``pack_inst_*.json`` packs beside this module (CC0 or CC-BY, ``python -m djai.lean.producer.packs
fetch``). A file of a set is ``<set>/<midi>_v<layer>_r<take>``: the note the maker named, soft to loud, round robin.

* **Tuning.** Every recording's pitch is measured near its named note (``cents_off``) and taken out, so a note comes out at
  the pitch asked for, quarter tones too.
* **Loudness.** Every recording is brought to one K-weighted level; ``velocity`` then sets the level and picks the layer.
* **Length.** Bowed and blown sounds loop (a seam found by likeness, cross-faded); struck and plucked ones die by themselves.
* **On time.** A recording that swells is cut in to where it is half way up (``strike``), so that it is on the beat and
  nothing of it sounds before. ``attack`` puts a swell back where one is wanted.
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
HARMONICS = range(1, 9)                               # the overtones the tuner looks at
BEFORE = 0.006                                        # seconds kept before a recording is half way up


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
    chorus: bool = False          # many voices in each recording: tuned by ``ensemble_cents``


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
    """How many cents a recording lies from ``midi``, read over its first 0.6 s (the window fades the attack, where a pluck
    is off its pitch): first roughly, by which pitch near ``midi`` has the most in its overtones, then by how far apart the
    strong ones stand, each peak divided by its number. A low plucked note has hardly a fundamental, so that alone would not
    do. The octave must be right already."""
    seg = mono[int(0.03 * rate):int(0.63 * rate)]
    size = 1 << 19
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), size))
    first = freq(midi) * size / rate                                       # where the fundamental would stand, in bins
    offsets = np.arange(-span, span + 1.0, 2.0)
    score = sum(np.interp(k * first * 2.0 ** (offsets / 1200), np.arange(len(spec)), spec) / np.sqrt(k) for k in HARMONICS)
    rough = float(offsets[int(np.argmax(score))])
    peaks = []                                                             # (level, cents)
    for k in HARMONICS:
        mid = k * first * 2.0 ** (rough / 1200)
        lo, hi = int(mid * 2 ** (-0.5 / 12)), int(mid * 2 ** (0.5 / 12)) + 2
        if hi >= len(spec):
            break
        i = lo + int(np.argmax(spec[lo:hi]))
        if spec[i - 1] <= spec[i] >= spec[i + 1]:
            a, b, c = np.log(spec[i - 1:i + 2] + 1e-12)
            d = 0.5 * (a - c) / (a - 2 * b + c) if a - 2 * b + c < 0 else 0.0
            peaks.append((float(spec[i]), 1200 * np.log2((i + d) / k / first)))
    if not peaks:
        return rough
    strong = sorted((c, level) for level, c in peaks if level >= 0.2 * max(peaks)[0])
    total = np.cumsum([level for _, level in strong])
    return float(strong[int(np.searchsorted(total, total[-1] / 2))][0])


def ensemble_cents(mono: np.ndarray, rate: int, midi: float) -> float:
    """The same for many voices at once, which have no one pitch: the power-weighted mean of where the energy lies within
    0.7 semitones of each of the first four overtones, over 6 s."""
    seg = mono[int(0.05 * rate):int(6.05 * rate)]
    power = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), 1 << 19)) ** 2
    hz = np.arange(len(power)) * rate / (1 << 19)
    got, weight = [], []
    for k in (1, 2, 3, 4):
        at = 0.0
        for _ in range(4):                                                 # the band follows the mean it finds
            mid = k * freq(midi) * 2.0 ** (at / 1200)
            band = (hz > mid * 2 ** (-0.7 / 12)) & (hz < mid * 2 ** (0.7 / 12))
            at = float(np.average(1200 * np.log2(hz[band] / (k * freq(midi))), weights=power[band] + 1e-20))
        got.append(at)
        weight.append(float(np.sqrt(power[band].sum())))
    return float(np.average(got, weights=weight))


def _envelope(x: np.ndarray, rate: int, win: float) -> np.ndarray:
    n = max(int(win * rate), 1)
    run = np.concatenate([[0.0], np.cumsum(np.square(x, dtype=np.float64))])
    at = np.arange(len(x))
    lo, hi = np.maximum(at - n // 2, 0), np.minimum(at + n - n // 2, len(x))
    return np.sqrt(np.maximum(run[hi] - run[lo], 0.0) / n)


def strike(audio: np.ndarray, rate: int) -> int:
    """The frame to begin at: a few ms before the sound passes half (0.55) of the peak of what then follows within 150 ms."""
    env = _envelope(np.abs(audio[:int(2 * rate)]).max(1), rate, 0.003)
    begin = 0
    for _ in range(8):                                                    # the later it begins, the higher that peak may be
        window = env[begin:begin + int(0.15 * rate)]
        at = max(begin + int(np.argmax(window > 0.55 * window.max())) - int(BEFORE * rate), 0)
        if at <= begin:
            break
        begin = at
    return begin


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
def read_take(path: Path, midi: int, loop: bool, onset: float, chorus: bool = False) -> Take:
    audio, rate = sf.read(path, dtype="float32", always_2d=True)
    audio = np.repeat(audio, 2, 1) if audio.shape[1] == 1 else audio[:, :2].copy()
    env = _envelope(audio.mean(1), rate, 0.005)
    begin = int(np.argmax(env >= env.max() * 10 ** (onset / 20)))
    audio = audio[max(begin - int(0.004 * rate), 0):]
    audio = audio[strike(audio, rate):][:int(LONGEST * rate)].copy()
    fade = min(int((0.006 if onset > -30 else 0.002) * rate), len(audio))
    audio[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)[:, None]
    mono = audio.mean(1).astype(np.float64)
    power = np.sum(np.square(k_weight(audio[:int(0.5 * rate)], rate)), axis=1)     # levelled by how the note begins
    win = min(int(0.4 * rate), len(power))
    run = np.concatenate([[0.0], np.cumsum(power)])
    loudest = float(np.max(run[win:] - run[:-win])) / win
    gain = 10 ** (LEVEL_DB / 20) / max(np.sqrt(loudest / 2), 1e-6)
    if chorus:                                                 # a hall's low end differs between the sides: keep it in the middle
        side = sosfilt(butter(4, 180, "highpass", fs=rate, output="sos"), (audio[:, 0] - audio[:, 1]) / 2).astype(np.float32)
        middle = audio.mean(1)
        audio = np.stack([middle + side, middle - side], axis=1)
    body, start = _seam(audio, rate) if loop else (None, 0)
    if body is None:                                                      # the file may be cut off while still sounding
        tail = min(int(0.02 * rate), len(audio))
        audio[len(audio) - tail:] *= np.linspace(1.0, 0.0, tail, dtype=np.float32)[:, None]
    off = (ensemble_cents if chorus else cents_off)(mono, rate, midi)
    return Take(audio, rate, midi + off / 100, float(gain), body, start)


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
            take = read_take(takes[e.nth % len(takes)], note, inst.loop, inst.onset, inst.chorus)
            ratio = 2.0 ** ((e.pitch - take.root) / 12) * take.rate / rate
            frac = Fraction(1 / ratio).limit_denominator(4000)
            skipped = int(skip * rate)
            want = skipped + int((hold + fall) * rate)
            key = (takes[e.nth % len(takes)], frac)
            shifted, whole = resampled.get(key, (None, False))
            if shifted is None or (len(shifted) < want and not whole):
                source = take.frames(int((want + rate // 2) * ratio) + 64)
                shifted = resample_poly(source, frac.numerator, frac.denominator, axis=0).astype(np.float32)
                resampled[key] = (shifted, take.loop is None and len(source) == len(take.audio))
            y = resampled[key][0][skipped:want] * np.float32(take.gain * amp)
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


STRINGS, SHORT, WINDS, BRASS = "inst_strings", "inst_strings_short", "inst_winds", "inst_brass"
MALLETS, KEYS = "inst_mallets", "inst_vcsl_keys"
INSTRUMENTS = [
    Inst("piano.house", "chords", "bright upright piano: house stabs and piano riffs", _v(_one("inst_upright", "upright")), 33, 96,
         release=0.18, bright=4.0),
    Inst("piano.grand", "chords", "clear bright grand: pop chords, arpeggios, ballad breaks", _v(_one("inst_salamander", "grand")), 24, 103,
         release=0.25, bright=2.0),
    Inst("epiano.rhodes", "chords", "warm Rhodes with bell and bark: deep house, amapiano chords", _v(_one("inst_rhodes", "rhodes")), 31, 94,
         release=0.25),
    Inst("epiano.wurli", "chords", "reedy Wurlitzer with bite: funky off-beat chords", _v(_one("inst_wurli", "wurli")), 36, 90, release=0.2),
    Inst("epiano.fm", "chords", "glassy FM piano of the late eighties: thin bright house chords", _v(_one(KEYS, "fmpiano")), 31, 91, release=0.2),
    Inst("organ.pipe", "chords", "full pipe organ, held: big wide chords under a break", _v(_one(KEYS, "organ")), 36, 84, loop=True, release=0.15,
         onset=-20),
    Inst("organ.accordion", "lead", "button accordion, held: folk and shaabi-like hooks", _v(_one("inst_accordion", "accordion")), 47, 82,
         loop=True, release=0.08, onset=-20),
    Inst("strings.section", "texture", "string section, bowed and held: pads and swells under the voice",
         _v(_one(STRINGS, "cellos", 0, 55), _one(STRINGS, "violas", 55, 64), _one(STRINGS, "violins", 64, 128)), 36, 86, loop=True, release=0.35, onset=-16),
    Inst("strings.stabs", "chords", "string section, short bow: driving ostinatos and hits",
         _v(_one(SHORT, "cellos_spic", 0, 55), _one(SHORT, "violas_spic", 55, 62), _one(SHORT, "violins_spic", 62, 128)), 36, 86, release=0.2),
    Inst("strings.pizz", "chords", "plucked string section: light bouncing chords and figures",
         _v(_one(SHORT, "cellos_pizz", 0, 55), _one(SHORT, "violins_pizz", 55, 128)), 36, 84, release=0.25),
    Inst("strings.violin", "lead", "solo violin with vibrato, legato: singing lead lines, Arabic hooks", _v(_one(STRINGS, "violin")), 55, 93,
         loop=True, legato=True, release=0.15, onset=-16),
    Inst("strings.violin_short", "lead", "solo violin, short bow: quick oriental and dance riffs", _v(_one(SHORT, "violin_spic")), 55, 93,
         release=0.15),
    Inst("guitar.nylon", "chords", "nylon classical guitar: picked figures, Latin and oriental plucking", _v(_one("inst_classical", "nylon")),
         40, 84, release=0.15),
    Inst("guitar.steel", "chords", "steel-string archtop, miked: strummed or picked acoustic figures", _v(_one("inst_shiny", "steel")), 40, 84,
         release=0.15),
    Inst("guitar.electric", "lead", "clean electric guitar: riffs and chops", _v(_one("inst_blackgreen", "clean")), 40, 86, release=0.1),
    Inst("guitar.muted", "chords", "short muted electric guitar: funk and afro chops, plucked sixteenths", _v(_one("inst_blackgreen", "muted")),
         40, 86, release=0.06),
    Inst("zither.tranh", "lead", "plucked zither (Vietnamese dan tranh), the nearest recording to a qanun", _v(_one("inst_tranh", "dantranh")), 45, 84,
         release=0.5),
    Inst("zither.prime", "lead", "bright small zither, a thin high qanun-like pluck", _v(_one("inst_zither", "zither")), 67, 96, release=0.4),
    Inst("wind.flute", "lead", "flute, legato: airy hooks; low and soft it stands in for a ney", _v(_one(WINDS, "flute")), 60, 93,
         loop=True, legato=True, release=0.12, onset=-18),
    Inst("wind.flute_short", "lead", "flute, short tongued notes: bouncing riffs", _v(_one(WINDS, "flute_stac")), 67, 96, release=0.1),
    Inst("reed.oboe", "lead", "oboe, legato: nasal reedy lead", _v(_one(WINDS, "oboe")), 58, 86, loop=True, legato=True, release=0.1, onset=-18),
    Inst("reed.chanter", "lead", "bagpipe chanter, a loud raw double reed: the nearest recording to a mizmar", _v(_one("inst_bagpipe", "chanter")),
         65, 81, loop=True, legato=True, release=0.06, onset=-20),
    Inst("reed.sax", "lead", "saxello (a straight soprano sax), legato: snake-charming leads", _v(_one(KEYS, "saxello")), 55, 86,
         loop=True, legato=True, release=0.1, onset=-18),
    Inst("fiddle.erhu", "lead", "two-string bowed fiddle (erhu), near a rababa: sliding-voiced lead", _v(_one("inst_erhu", "erhu")), 62, 84,
         loop=True, legato=True, release=0.12, onset=-18),
    Inst("fiddle.erhu_short", "lead", "erhu, short bow strokes: nimble folk riffs", _v(_one("inst_erhu", "erhu_stac")), 62, 84,
         release=0.1),
    Inst("brass.stabs", "chords", "trumpet and trombone short together: brass hits",
         ((_one(BRASS, "trumpet_stac"),), (_one(BRASS, "trombone_stac"),)), 46, 74, release=0.12),
    # singers at several pitches: only two recordings of forty, and only where the mean of the voices and the strongest one both
    # stand within 10 cents on every note, at the start and round the loop (docs/handover/20270101-producer-instruments.md)
    Inst("choir.ah", "texture", "low tenor choir singing ah, D3 to B3 only: held chords under a lift or a break",
         _v(_one("inst_choir", "ah_t")), 50, 59, loop=True, release=0.45, onset=-16, chorus=True),
    Inst("mallet.marimba", "lead", "marimba: woody plucks for afro house and amapiano hooks", _v(_one(MALLETS, "marimba")), 41, 96, release=0.4),
    Inst("mallet.kalimba", "lead", "kalimba (thumb piano): small glinting figures", _v(_one(MALLETS, "kalimba")), 57, 83, release=0.5),
    Inst("mallet.vibes", "chords", "vibraphone, hard mallets: ringing chords and bells", _v(_one(MALLETS, "vibes")), 53, 89, release=0.35),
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
