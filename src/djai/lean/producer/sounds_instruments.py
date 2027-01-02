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
from dataclasses import dataclass, replace
from fractions import Fraction
from functools import lru_cache, partial
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.ndimage import minimum_filter1d, uniform_filter1d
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
ACCENT_S = 0.5                    # the bow accent that opens a recorded tremolo
PEAK_OVER_DB = 12.0               # no sample of a chord's strike further than this over its own loudest 10 ms
STRIKE_S = 0.03                   # notes that begin within this are one strike: a chord, a strum, the two strings of a course
SOFT_S = 0.02                                         # the swell of the lightest note where only one strength is recorded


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
    hand: str = ""                # played by hand, never quite even, with ornaments: "pluck", "wind" or "bar"
    ornament: float = 0.0         # the usual share of the places that get one
    bars: bool = False            # struck bars, whose upper partials are no harmonics: tuned by the fundamental alone
    borrow: int = 0               # where a note has few takes, its neighbours this many semitones off serve as further ones
    touch: float = 0.0            # dB taken off above 2.5 kHz at velocity 0, for sets recorded at one strength only
    roll: bool = False            # a plucked sound that can be rolled: ``tremolo`` strikes it again and again
    once: bool = False            # a take that sounds a second time (the next pluck, a knock) is cut off there
    tremolo: tuple = ()           # (pack, set) of recorded tremolo, which long notes may play
    tuned_by: str = ""            # a set too damped to read takes the tuning of the same note in this set of its pack
    trim: float = 0.0             # dB on the whole sound: a very short strike levelled by loudness would pass 0 dBFS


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


def fundamental_cents(mono: np.ndarray, rate: int, midi: float, span: float = 150.0) -> float:
    """For a struck bar: where its strongest partial within ``span`` cents of ``midi`` stands."""
    seg = mono[int(0.01 * rate):int(0.41 * rate)]
    size = 1 << 19
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), size))
    mid = freq(midi) * size / rate
    lo, hi = int(mid * 2 ** (-span / 1200)), int(mid * 2 ** (span / 1200)) + 2
    i = lo + int(np.argmax(spec[lo:hi]))
    a, b, c = np.log(spec[i - 1:i + 2] + 1e-12)
    d = 0.5 * (a - c) / (a - 2 * b + c) if a - 2 * b + c < 0 else 0.0
    return float(1200 * np.log2((i + d) / mid))


def again(audio: np.ndarray, rate: int) -> int:
    """Where a struck or plucked recording sounds a second time: the first 10 ms, after the first 0.3 s, that stand 15 dB
    over the quietest since the strike and within 22 dB of the peak. The length, if there is none."""
    n = rate // 100
    level = np.maximum.reduceat(np.abs(audio).max(1), np.arange(0, len(audio), n)) + 1e-12
    db = 20 * np.log10(level / level.max())
    quiet = np.minimum.accumulate(db[int(np.argmax(db[:30])):])
    later = db[len(db) - len(quiet):]
    found = np.flatnonzero((later > np.concatenate([quiet[:1], quiet[:-1]]) + 15) & (later > -22) & (np.arange(len(later)) > 30))
    return len(audio) if not len(found) else (int(found[0]) + len(db) - len(quiet) - 2) * n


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
def read_take(path: Path, midi: int, loop: bool, onset: float, tune: str = "", once: bool = False,
              held: bool = False) -> Take:
    """``held``: a recorded tremolo. Its bow accent at the start is left out and it is levelled by the part that follows."""
    audio, rate = sf.read(path, dtype="float32", always_2d=True)
    audio = np.repeat(audio, 2, 1) if audio.shape[1] == 1 else audio[:, :2].copy()
    env = _envelope(audio.mean(1), rate, 0.005)
    begin = int(np.argmax(env >= env.max() * 10 ** (onset / 20)))
    audio = audio[max(begin - int(0.004 * rate), 0):]
    audio = audio[int(ACCENT_S * rate):][:int(LONGEST * rate)] if held else audio[strike(audio, rate):][:int(LONGEST * rate)]
    audio = audio[:again(audio, rate) if once else None].copy()
    fade = min(int((0.03 if held else 0.006 if onset > -30 else 0.002) * rate), len(audio))
    audio[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)[:, None]
    mono = audio.mean(1).astype(np.float64)
    power = np.sum(np.square(k_weight(audio[:int((2.0 if held else 0.5) * rate)], rate)), axis=1)   # by how it begins
    win = min(int(0.4 * rate), len(power))
    run = np.concatenate([[0.0], np.cumsum(power)])
    loudest = float((np.median if held else np.max)(run[win:] - run[:-win])) / win       # a tremolo swells: its middle
    gain = 10 ** (LEVEL_DB / 20) / max(np.sqrt(loudest / 2), 1e-6)
    if tune:                                                   # a hall, or two microphones: the low end differs, keep it in the middle
        side = sosfilt(butter(4, 180, "highpass", fs=rate, output="sos"), (audio[:, 0] - audio[:, 1]) / 2).astype(np.float32)
        middle = audio.mean(1)
        audio = np.stack([middle + side, middle - side], axis=1)
    body, start = _seam(audio, rate) if loop else (None, 0)
    if body is None:                                                      # the file may be cut off while still sounding
        tail = min(int(0.02 * rate), len(audio))
        audio[len(audio) - tail:] *= np.linspace(1.0, 0.0, tail, dtype=np.float32)[:, None]
    off = {"chorus": ensemble_cents, "bars": fundamental_cents}.get(tune, cents_off)(mono, rate, midi)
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


def files_of_inst(inst: Inst, tremolo: bool = False) -> list[tuple[str, str]]:
    """``[(pack, file)]`` an instrument plays, with its tremolo set when that is asked for."""
    parts = [(pack, part) for voice in inst.voices for pack, part, _, _ in voice] + ([inst.tremolo] if tremolo and inst.tremolo else [])
    return [(pack, file) for pack, part in parts for file in packs.packs()[pack].files if file.startswith(part + "/")]


def ready(inst: Inst) -> bool:
    try:
        wanted = [(packs.packs()[pack], part) for voice in inst.voices for pack, part, _, _ in voice]
    except (KeyError, ValueError):
        return False
    if packs.on_demand():                   # it can be had: the render fetches what a score names
        return True
    return all(pack.here(f) for pack, part in wanted for f in pack.files if f.startswith(part + "/"))


def _alternates(zmap: dict, note: int, velocity: float, reach: int) -> list[tuple]:
    """``[(take path, named note)]`` to go round: the note's own first, then the neighbours' within ``reach`` semitones, nearest
    first. Each is a recording of its own, so a repeated note is not the same sound twice."""
    near = sorted((n for n in zmap if abs(n - note) <= reach), key=lambda n: (abs(n - note), n)) or [note]
    found = []
    for n in near:
        layers = zmap[n]
        found += [(path, n) for path in layers[min(int(max(velocity, 0.0) * len(layers)), len(layers) - 1)]]
    return found


def _rolled(events: list[Event], speed: float) -> list[Event]:
    """Every held note struck again and again, ``speed`` times a second, as a risha or the qanun's rings do: the strikes are
    not quite even, and every second one is lighter."""
    out = []
    for e in events:
        count = max(int(e.length * speed), 1)
        step = e.length / count
        for k in range(count):
            lag = 0.08 * step * np.sin(2.4 * (e.nth + k)) if k else 0.0
            out.append(Event(e.start + k * step + lag, step - lag, e.pitch, e.velocity * (1.0 if k == 0 else 0.86 if k % 2 else 0.93),
                             e.nth + k))
    return out


def _played(events: list[Event], amount: float, hand: str, loose: float = 1.0) -> tuple[list[Event], dict]:
    """The part as a player would give it: no two strikes the same, a grace note from the neighbour above where a phrase
    begins, long plucked notes rolled, a slide in from the note just played, a short trill, a blown phrase scooped into and
    dropped off. Returns the events and
    ``{index: ("scoop" | "slide" | "fall", cents)}``. The first note of a part (``nth`` 0) is left as written, and a part of fewer than three
    pitches is no melody and gets no ornament."""
    order = sorted(events, key=lambda e: e.start)
    pitches = sorted({e.pitch for e in order})
    out, bends = [], {}
    for k, e in enumerate(order):
        rng = np.random.default_rng([e.nth, int(round(e.pitch * 100))])
        late, strength, cents, chance = rng.random(4)
        if not e.nth:
            out.append(e)
            continue
        start, velocity = e.start + 0.010 * late * loose, e.velocity * (1.0 + loose * (0.16 * strength - 0.08))
        pitch = e.pitch + 0.08 * (cents - 0.5) * loose
        opens = not k or e.start - (order[k - 1].start + order[k - 1].length) > 0.2
        closes = k + 1 == len(order) or order[k + 1].start - (e.start + e.length) > 0.25
        ornament = len(pitches) >= 3 and chance < amount
        if ornament and hand != "wind" and e.length >= 0.22 and (opens or e.length >= 0.45):
            above = next((p for p in pitches if 0.4 < p - e.pitch <= 3.0), e.pitch + 2.0)
            out.append(Event(start, 0.05, above, velocity * 0.6, e.nth + 7919))
            start, length = start + 0.045, e.length - 0.045
        else:
            length = e.length
        if ornament and hand == "pluck" and length >= 0.8:
            out.extend(_rolled([Event(start, length, pitch, velocity, e.nth)], 12.0))
            continue
        before = order[k - 1] if k else None
        if ornament and hand != "bar" and not opens and before and 0.4 <= abs(e.pitch - before.pitch) <= 2.5 and late < 0.5:
            bends[len(out)] = ("slide", 100.0 * (before.pitch - e.pitch))         # in from the neighbour just played
        elif ornament and hand != "bar" and 0.35 <= length < 0.8 and strength > 0.6:
            above = next((p for p in pitches if 0.4 < p - e.pitch <= 3.0), e.pitch + 2.0)     # a trill on the way in
            for step, note in enumerate((pitch, above, pitch, above)):
                out.append(Event(start + 0.055 * step, 0.055, note, velocity * (1.0 if not step else 0.7), e.nth + 104729 * step))
            start, length = start + 0.22, length - 0.22
        if ornament and hand == "wind" and (opens or closes) and length >= 0.25 and len(out) not in bends:
            bends[len(out)] = ("scoop", -80.0) if opens else ("fall", -150.0)
        out.append(Event(start, length, pitch, velocity, e.nth))
    return out, bends


def _bent(y: np.ndarray, rate: int, kind: str, by: float, hold: float) -> np.ndarray:
    """The pitch moved by ``by`` cents: a "scoop" or a "slide" starts that far off and arrives in 90 ms, a "fall" goes that
    far in the last 140 ms."""
    t = np.arange(len(y)) / rate
    cents = by * np.clip((t - (hold - 0.14)) / 0.14, 0, 1) if kind == "fall" else by * np.clip(1 - t / 0.09, 0, 1) ** 2
    at = np.concatenate([[0.0], np.cumsum(2.0 ** (cents / 1200))[:-1]])
    return np.stack([np.interp(at, np.arange(len(y)), y[:, side]) for side in (0, 1)], axis=1).astype(np.float32)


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


def _no_spike(x: np.ndarray, rate: int) -> np.ndarray:
    """``x`` with no sample more than ``PEAK_OVER_DB`` over its own loudest 10 ms: turned down for a millisecond or two round
    such a peak, and ``x`` itself where there is none."""
    size, half = max(rate // 100, 1), max(rate // 1000, 1)
    for _ in range(6):                       # the peak is part of the 10 ms it is measured against: measure again
        run = np.concatenate([[0.0], np.cumsum(np.mean(np.square(x, dtype=np.float64), axis=1))])
        loudest = float((run[size:] - run[:-size]).max()) / size if len(x) > size else float(run[-1]) / max(len(x), 1)
        top = np.abs(x).max(axis=1)
        if not loudest or top.max() <= np.sqrt(loudest) * 10 ** (PEAK_OVER_DB / 20):
            break
        most = np.sqrt(loudest) * 10 ** ((PEAK_OVER_DB - 0.5) / 20)
        gain = uniform_filter1d(minimum_filter1d(np.minimum(1.0, most / np.maximum(top, 1e-12)), 2 * half + 1), 2 * half + 1)
        x = (x * gain[:, None]).astype(np.float32)
    return x


def render(inst: Inst, events: Sequence[Event], rate: int, values: dict) -> np.ndarray:
    """The whole part at once; the same events, rate and values give the same samples."""
    events = list(events)
    if packs.on_demand():       # whoever plays it (a render, a choice of kick or bass, a measurement) gets it first
        packs.need(files_of_inst(inst, any(0 < values.get("tremolo_from", 0.0) <= e.length for e in events)))
    bends: dict = {}
    if inst.roll and values.get("tremolo", 0.0) > 0:
        events = _rolled(events, values["tremolo"])
    if inst.hand:
        events, bends = _played(events, values.get("ornament", inst.ornament), inst.hand, values.get("loose", 1.0))
    release, attack = values.get("release", inst.release), values.get("attack", 0.0)
    tune = "chorus" if inst.chorus else "bars" if inst.bars else ""
    cut, slurred = _legato(events, inst.legato)
    maps = [zones(v) for v in inst.voices]
    share = 1.0 / np.sqrt(len(maps))
    resampled: dict = {}
    notes = []
    struck: dict = {}                              # per voice: (pitch, recording) of the note before
    shaking = None                                 # the recorded tremolo's notes, read when first asked for
    for i, e in sorted(enumerate(events), key=lambda x: x[1].start):
        amp = share * (max(e.velocity, 0.0) / 0.8) ** 1.4
        if amp <= 0:
            continue
        hold = max(e.length, 0.03)
        fall = release
        if i in cut:
            hold, fall = max(cut[i] - e.start, 0.02), CROSS
        skip = 0.12 if i in slurred else 0.0
        rolled = inst.tremolo and 0 < values.get("tremolo_from", 0.0) <= e.length
        if rolled and shaking is None:
            shaking = zones((_one(*inst.tremolo),))
            if not all(path.is_file() for layers in shaking.values() for takes in layers for path in takes):
                raise ValueError(f"the recorded tremolo of {inst.name} is not here: packs fetch {inst.tremolo[0]}")
        for part, zmap in enumerate([shaking] if rolled else maps):
            nearest = min(zmap, key=lambda n: (abs(n - e.pitch), n))
            takes = _alternates(zmap, nearest, e.velocity, inst.borrow)
            path, note = takes[e.nth % len(takes)]
            if struck.get(part) == (round(e.pitch), path):      # no two like notes in a row from one recording
                other = [t for reach in (inst.borrow, 1, 2, 5) for t in _alternates(zmap, nearest, e.velocity, reach) if t[0] != path]
                path, note = other[0] if other else (path, note)
            struck[part] = (round(e.pitch), path)
            take = read_take(path, note, True, inst.onset, tune, held=True) if rolled else \
                read_take(path, note, inst.loop, inst.onset, tune, inst.once)
            if inst.tuned_by:                                       # the same key, left to ring
                pack, _, low, below = inst.voices[0][0]
                ring = zones((_one(pack, inst.tuned_by, low, below),))[note]
                roots = [read_take(p, note, inst.loop, inst.onset, tune).root for layer in ring for p in layer]
                take = replace(take, root=float(np.median(roots)))
            ratio = 2.0 ** ((e.pitch - take.root) / 12) * take.rate / rate
            frac = Fraction(1 / ratio).limit_denominator(4000)
            skipped = int(skip * rate)
            want = skipped + int((hold + fall) * rate)
            key = (path, frac)
            shifted, whole = resampled.get(key, (None, False))
            if shifted is None or (len(shifted) < want and not whole):
                source = take.frames(int((want + rate // 2) * ratio) + 64)
                shifted = resample_poly(source, frac.numerator, frac.denominator, axis=0).astype(np.float32)
                resampled[key] = (shifted, take.loop is None and len(source) == len(take.audio))
            y = resampled[key][0][skipped:want] * np.float32(take.gain * amp)
            if len(y) == 0:
                continue
            cut_db = inst.touch * (1.0 - min(max(e.velocity, 0.0), 1.0))
            if cut_db:                                              # a lighter hand sounds duller, not only softer
                high = sosfilt(butter(1, 2500, "highpass", fs=rate, output="sos"), y, axis=0)
                y = (y - (1.0 - 10 ** (-cut_db / 20)) * high).astype(np.float32)
            if i in bends:
                y = _bent(y, rate, *bends[i], hold)
            # one strength recorded: a light note is duller (above) and speaks a little later, as a light hand does
            soft = SOFT_S * (1.0 - min(max(e.velocity, 0.0), 1.0)) if inst.touch else 0.0
            rise = int(max(CROSS if i in slurred else max(attack, soft), 0.0) * rate)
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
    lift = (lambda x: (x + (10 ** (bright / 20) - 1) * sosfilt(butter(1, 3000, "highpass", fs=rate, output="sos"), x, axis=0))
            .astype(np.float32)) if bright else (lambda x: x)
    if bright and end:
        out = lift(out)
    if inst.role == "chords":                                   # the notes of a chord add their picks into one spike
        strikes: list = []                                      # [first frame, [(frame, audio) of one strike]]
        for at, y in sorted(notes, key=lambda n: n[0]):
            if not strikes or at - strikes[-1][0] > int(STRIKE_S * rate):
                strikes.append([at, []])
            strikes[-1][1].append((at, y))
        for at, found in strikes:
            struck_at_once = np.zeros((max(begin - at + len(y) for begin, y in found), 2), np.float32)
            for begin, y in found:
                struck_at_once[begin - at:begin - at + len(y)] += y
            heard = lift(struck_at_once)
            held = _no_spike(heard, rate)
            if held is not heard:
                out[at:at + len(heard)] += held - heard
    if inst.trim:
        out *= np.float32(10 ** (inst.trim / 20))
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
         loop=True, release=0.08, onset=-20, touch=5.0),
    Inst("strings.section", "texture", "string section, bowed and held: pads and swells under the voice",
         _v(_one(STRINGS, "cellos", 0, 55), _one(STRINGS, "violas", 55, 64), _one(STRINGS, "violins", 64, 128)), 36, 86, loop=True, release=0.35, onset=-16),
    Inst("strings.stabs", "chords", "string section, short bow: driving ostinatos and hits",
         _v(_one(SHORT, "cellos_spic", 0, 55), _one(SHORT, "violas_spic", 55, 62), _one(SHORT, "violins_spic", 62, 128)), 36, 86, release=0.2),
    Inst("strings.pizz", "chords", "plucked string section: light bouncing chords and figures",
         _v(_one(SHORT, "cellos_pizz", 0, 55), _one(SHORT, "violins_pizz", 55, 128)), 36, 84, release=0.25),
    Inst("strings.violin", "lead", "solo violin with vibrato, legato: singing lead lines, Arabic hooks", _v(_one(STRINGS, "violin")), 55, 93,
         loop=True, legato=True, release=0.15, onset=-16, tremolo=("inst_violin_trem", "violin_trem")),
    Inst("strings.violin_short", "lead", "solo violin, short bow: quick oriental and dance riffs", _v(_one(SHORT, "violin_spic")), 55, 93,
         release=0.15),
    Inst("guitar.nylon", "chords", "nylon classical guitar: picked figures, Latin and oriental plucking", _v(_one("inst_classical", "nylon")),
         40, 84, release=0.15),
    Inst("guitar.steel", "chords", "steel-string archtop, miked: strummed or picked acoustic figures", _v(_one("inst_shiny", "steel")), 40, 84,
         release=0.15),
    Inst("guitar.electric", "lead", "clean electric guitar: riffs and chops", _v(_one("inst_blackgreen", "clean")), 40, 86, release=0.1),
    Inst("guitar.muted", "chords", "short muted electric guitar: funk and afro chops, plucked sixteenths", _v(_one("inst_blackgreen", "muted")),
         40, 86, release=0.06),
    Inst("zither.qanun", "lead", "real qanun, plucked; tremolo 10 to 13 rolls long notes: oriental leads and answers",
         _v(_one("inst_qanun", "qanun")), 50, 91, release=3.0, touch=9.0, roll=True, once=True, bright=-5.0, hand="pluck", ornament=0.7),
    Inst("lute.sitar", "lead", "sitar, plucked and left to ring: Indian hooks and drones (the recording's origin is unproven)", _v(_one("inst_sitar", "sitar")), 36, 81,
         release=1.5, borrow=2, touch=7.0, roll=True, bright=-4.0, hand="pluck", ornament=0.5),
    Inst("lute.sitar_slide", "lead", "sitar sliding into each note: ornament for the ends of phrases", _v(_one("inst_sitar", "sitar_slide")),
         48, 81, release=0.35, borrow=2, touch=7.0, bright=-4.0, hand="pluck"),
    Inst("wind.bamboo", "lead", "bamboo flute, high and breathy; not a ney or a bansuri", _v(_one("inst_bamboo", "bamboo")), 70, 92, loop=True,
         legato=True, release=0.14, onset=-18, bright=-3.0, hand="wind", ornament=0.7, touch=5.0),
    Inst("mallet.balafon", "lead", "West African balafon, dry wooden keys with a buzz: afro hooks", _v(_one("inst_balafon", "balafon")),
         55, 96, release=0.3, bars=True, bright=-3.0, hand="bar", ornament=0.3),
    Inst("mallet.balafon_muted", "lead", "balafon with the keys damped: short knocks for busy figures", _v(_one("inst_balafon", "balafon_muted")),
         55, 96, release=0.1, bars=True, tuned_by="balafon", bright=-3.0, hand="bar"),
    Inst("zither.tranh", "lead", "plucked zither (Vietnamese dan tranh): bright Asian plucks; not a qanun", _v(_one("inst_tranh", "dantranh")), 45, 84,
         release=0.5, tremolo=("inst_tranh_trem", "dantranh_trem")),
    Inst("zither.prime", "lead", "bright small Hungarian zither: thin high plucks; not a santur or a qanun", _v(_one("inst_zither", "zither")), 67, 96, release=0.4),
    Inst("wind.flute", "lead", "flute, legato: airy hooks, soft and breathy down low; not a ney", _v(_one(WINDS, "flute")), 60, 93,
         loop=True, legato=True, release=0.12, onset=-18),
    Inst("wind.flute_short", "lead", "flute, short tongued notes: bouncing riffs", _v(_one(WINDS, "flute_stac")), 67, 96, release=0.1),
    Inst("reed.oboe", "lead", "oboe, legato: nasal reedy lead", _v(_one(WINDS, "oboe")), 58, 86, loop=True, legato=True, release=0.1, onset=-18),
    Inst("reed.chanter", "lead", "bagpipe chanter, a loud raw double reed; not a mizmar or a zurna", _v(_one("inst_bagpipe", "chanter")),
         65, 81, loop=True, legato=True, release=0.06, onset=-20),
    Inst("reed.sax", "lead", "saxello (a straight soprano sax), legato: snake-charming leads", _v(_one(KEYS, "saxello")), 55, 86,
         loop=True, legato=True, release=0.1, onset=-18),
    Inst("fiddle.erhu", "lead", "Chinese two-string fiddle (erhu): sliding-voiced lead; not a rababa", _v(_one("inst_erhu", "erhu")), 62, 84,
         loop=True, legato=True, release=0.12, onset=-18),
    Inst("fiddle.erhu_short", "lead", "erhu, short bow strokes: nimble folk riffs", _v(_one("inst_erhu", "erhu_stac")), 62, 84,
         release=0.1),
    Inst("brass.stabs", "chords", "trumpet and trombone short together: brass hits",
         ((_one(BRASS, "trumpet_stac"),), (_one(BRASS, "trombone_stac"),)), 46, 74, release=0.12, trim=-6.0),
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


GUIDE = """INSTRUMENTS: which fits which song, and what is real (a recording) or missing
A recorded instrument under the song's own recorded tune ({"under": "melody"}) usually sits better than one that leads alone.
Fit by song, as a player would choose; your ears and the song come first:
- Khaleeji and Arabic pop: zither.qanun (answers, and under the hook), strings.violin and strings.section.
- Egyptian, shaabi, Levant: zither.qanun, organ.accordion, strings.violin_short.
- Indian: lute.sitar, wind.bamboo.
- West African, afro house, amapiano: mallet.balafon, mallet.kalimba, mallet.marimba.
- Latin: piano.house, guitar.nylon, brass.stabs.
- East Asian colour: fiddle.erhu, zither.tranh.
Long notes (a beat or more) in a break or the last bars of a build: strings.violin and zither.tranh have a recorded
tremolo, asked with the track value "tremolo_from" (seconds).
Oriental instruments, each either a real recording or MISSING. Never offer a missing one: no other sound is it.
- qanun: zither.qanun. sitar: lute.sitar (the recording's origin is unproven). balafon: mallet.balafon.
- darbuka: hit.darbuka_dum, hit.darbuka_tek, hit.darbuka_pa. frame drum: hit.frame_open, hit.frame_muted (not recorded as a daff).
- tabla: hit.tabla_na and its set (CC0 on its publisher's word only).
- MISSING: oud, ney, mizmar or zurna, buzuq, santur, rababa, bansuri, harmonium, riq, mirwas, tabl, dhol, talking drum, kora, tres.
- A sound whose name or words say one of these and is not listed above is made by computer, an imitation: do not call it the instrument.
  reed.chanter is a bagpipe, organ.accordion an accordion, wind.bamboo another bamboo flute, zither.tranh a dan tranh.
"""


def sound(inst: Inst) -> Sound:
    sources = sorted({pack for voice in inst.voices for pack, _, _, _ in voice} | set(inst.tremolo[:1]))
    licence = ", ".join(f"{p} {packs.read_pack(packs.MANIFESTS / f'pack_{p}.json').license}" for p in sources)
    return Sound(inst.name, "notes", inst.role, inst.words, partial(render, inst), licence, inst.low, inst.high,
                 {"release": Param(0.02, 3.0, inst.release, "seconds after the key is let go"),
                  "attack": Param(0.0, 2.0, 0.0, "extra swell at the start, seconds"),
                  "bright": Param(-12.0, 12.0, inst.bright, "dB above 3 kHz"),
                  **({"tremolo": Param(0.0, 16.0, 0.0, "strikes a second on every note; 0 plucks it once")} if inst.roll else {}),
                  **({"tremolo_from": Param(0.0, 4.0, 0.0, "seconds: a note this long or longer plays the recorded tremolo "
                                            "(a beat is 60 / BPM); 0 never")} if inst.tremolo else {}),
                  **({"ornament": Param(0.0, 1.0, inst.ornament, "share of the places that get a grace note, roll, scoop or fall"),
                      "loose": Param(0.0, 1.0, 1.0, "unevenness of the strikes; 0 where it must sit exactly on another")}
                     if inst.hand else {})},
                 partial(ready, inst))


for _inst in INSTRUMENTS:
    register(sound(_inst))
