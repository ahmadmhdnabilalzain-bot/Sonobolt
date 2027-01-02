"""Does the remix do what the owner asked? Measured on the finished audio and its tracks, told in plain words with remix bars.

``check(rendered, score, material) -> [Line(name, state, bar, text)]``. ``state``: ``ok``; ``fault``; ``unsure``: read, and it
does not settle it; ``not measured``: nothing read it, with the reason. Only ``ok`` is a pass. Every ``text`` ends with how it was
measured; the table of methods, thresholds, their sources and limits is docs/handover/20270101-producer-checks.md.

``rendered`` is the renderer's ``Rendered``: ``mix`` and ``tracks`` (``{track name: (frames, 2)}``) at ``rate``, ``at(bar)`` the
frame of ``mix`` at a remix bar, ``report`` what the desk did. ``material`` gives the song: ``take``, ``tunes``, ``bpm``, ``bars``, ``parts``.

Nothing here is a listening verdict. The lines marked LEAD in the handover page point at a place to listen to, no more.
"""
from __future__ import annotations

import importlib
import json
import math
import os
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import soxr
from scipy.fft import rfft
from scipy.ndimage import gaussian_filter1d, uniform_filter1d
from scipy.signal import butter, find_peaks, freqz, resample_poly, sosfilt, sosfiltfilt
from scipy.signal.windows import tukey

from .. import limiter, loudness
from . import buildups, checks_steps, devices_room, drum_kits, forms, gate, kick_choice, passage, render_loud, render_parts, sound_registry, standards, style_rules, trace
from .score import OFF_GRID_S as SCORE_OFF_GRID_S
from .score import SINGER_MOST as SCORE_SINGER_MOST
from .score import midi, singer_key

OK, FAULT, UNSURE, MISSING = "ok", "fault", "unsure", "not measured"
NEED_BARS = trace.NEED
VOICE_PARTS = ("voice", "lead", "backing")
PITCHED = ("bass", "chords", "lead", "texture")
PHRASE = 4                                   # bars: as ``song_check`` counts phrases
SUNG_UNDER_DB, SUNG_BAR = 12.0, 0.35         # as ``song_check.sheet``: sung is within 12 dB of the usual singing; a third of a bar
LOW_HZ, BRIGHT_HZ = 120.0, 4000.0
AUDIO_BYTES = 400_000_000                      # of tracks kept at once: a line reads all tracks in turn, so more only holds memory
ATTACK_HITS = 24                               # hits played to learn how a drum sound comes in
FETCHERS = 2                                   # stretches of the song made side by side: four at once peaked over 6 GB
BUILD_BARS, WET_DB = forms.BUILD_LEAST, -30.0                  # the owner's "very short, dry": 8 bars unless there is a reason; a send under -30 dB is none
LOSS_WARN_DB = render_loud.MOST_ATTACK_LOST_DB   # of a hit's attack taken by the master: worth a look, no fault
OFF_GRID_S, HOLE_BARS = SCORE_OFF_GRID_S, int(style_rules.HOLE_MOST)
SINGER_MOST, LEAD_OVER_HZ = SCORE_SINGER_MOST, standards.LEAD_OVER_HZ   # semitones a take may move without a "why"; who leads is read above this
# The low end (DJAI-711): a released remix stands 9 to 10 dB under its whole in the low end between the kicks, the refused trial 15 to 17.
SUB_HZ, SUB_DB, SUNG_SUB_DB = gate.SUB_HZ, gate.BASS_DB, gate.SUNG_BASS_DB          # under the whole, with a beat; where the singer stands without one
BASS_TOP_HZ = 80.0                                                 # a bass whose lowest partial lies above this is an octave up
# The bass beside the kick, both tracks in 36 to 141 Hz: a remark over this (one split released remix holds its bass 6.8 dB under its drums in the
# drop and 4.3 under the singer). The fault is the empty place before the kick (``gate.ROOM_DB``); this names its cause.
BESIDE_HZ, BESIDE_DB = (36.0, 141.0), kick_choice.BASS_UNDER_DB
KEPT_MUCH = 0.8                                 # over this of the singing kept is remarked (the lead's rule)
SAYS_TUNE, NOTE_MATCH = re.compile(r"\b(melody|tune|hook)\b", re.I), 0.5          # a lead says it carries the tune; the styles' note match
SINGER_UNDER_DB = 5.0                           # the singer against the beat: one under the quieter of two split releases
BASS_GAP_MS = 60.0                              # a bass silent longer than this before the kick is named as short (about an eighth of a beat)

@dataclass(frozen=True)
class Line:
    name: str
    state: str
    bar: int | None          # of the remix, from 1: where to listen
    text: str


# ---------------------------------------------------------------- signals

def _db(power: float) -> float:
    return float(10 * np.log10(power + 1e-12))


def _mono(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, np.float32)
    return (x[:, 0] + x[:, 1]) * np.float32(0.5) if x.ndim == 2 else x          # many times faster than a mean over the pair


def _power(x: np.ndarray, size: int, hop: int) -> np.ndarray:
    """``(frames, bins)`` power spectra; frame ``k`` is centred on sample ``k * hop``."""
    padded = np.pad(np.asarray(x, np.float32), (size // 2, size))
    window = np.hanning(size).astype(np.float32)
    n = len(x) // hop + 1
    out = np.empty((n, size // 2 + 1), np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(padded, size)[::hop][:n]
    for a in range(0, n, 2048):
        out[a:a + 2048] = np.abs(rfft(frames[a:a + 2048] * window, axis=1, workers=-1)) ** 2
    return out / size ** 2


def _rms_frames(x: np.ndarray, hop: int) -> np.ndarray:
    n = len(x) // hop
    return np.sqrt(np.mean(np.square(x[:n * hop].reshape(n, hop), dtype=np.float64), axis=1))


def _low_end(x: np.ndarray, hz: float, rate: int) -> tuple[np.ndarray, int]:
    """What lies under ``hz``, at a low sample rate (the low end needs no more, and is read many times faster so)."""
    down = max(rate // 2000, 1)
    y = resample_poly(np.asarray(x, np.float64), 1, down, axis=0)
    return sosfiltfilt(butter(4, hz, "lowpass", fs=rate / down, output="sos"), y, axis=0), down


class _Audio:
    """One signal and what is read of it once."""
    SIZE, HOP = 2048, 512

    def __init__(self, x: np.ndarray, rate: int):
        self.stereo = np.asarray(x, np.float32)
        self.rate = rate
        self._bands: dict = {}

    @cached_property
    def mono(self) -> np.ndarray:
        return _mono(self.stereo)

    @cached_property
    def spec(self) -> np.ndarray:
        return _power(self.mono, self.SIZE, self.HOP)

    @cached_property
    def hz(self) -> np.ndarray:
        return np.fft.rfftfreq(self.SIZE, 1 / self.rate)

    def over(self, low: float, high: float = np.inf) -> np.ndarray:
        """Per frame, the power from ``low`` to ``high`` Hz."""
        if (low, high) not in self._bands:
            a, b = np.searchsorted(self.hz, [low, high])
            self._bands[low, high] = self.spec[:, a:b].sum(axis=1, dtype=np.float64)
        return self._bands[low, high]

    @cached_property
    def flux(self) -> np.ndarray:
        """Onset strength per frame: the rise of the log spectrum, the same at every level."""
        mag = np.sqrt(self.spec)
        loud = np.log1p(100 * mag / (np.percentile(mag, 99) + 1e-12))
        return np.maximum(np.diff(loud, axis=0, prepend=loud[:1]), 0).mean(axis=1)

    @cached_property
    def onsets(self) -> np.ndarray:
        """Frames of the onsets."""
        top = np.percentile(self.flux, 98) + 1e-9
        return find_peaks(self.flux, distance=max(int(0.06 * self.rate / self.HOP), 1), prominence=0.15 * top)[0]

    @cached_property
    def k_power(self) -> np.ndarray:
        y = loudness.k_weight(self.stereo, self.rate)
        return np.concatenate(([0.0], np.cumsum((y * y).sum(axis=1))))

    def frame_range(self, a_s: float, b_s: float) -> slice:
        a = max(int(a_s * self.rate / self.HOP), 0)
        return slice(a, max(int(b_s * self.rate / self.HOP), a + 1))

    def measure(self, a_s: float, b_s: float, beat_s: float) -> dict:
        """Loudness, low end, brightness, hits and steadiness of the beat from ``a_s`` to ``b_s``."""
        i, j = int(a_s * self.rate), min(int(b_s * self.rate), len(self.mono))
        span = self.frame_range(a_s, b_s)
        total = float(self.over(0)[span].mean())
        inside = self.onsets[(self.onsets >= span.start) & (self.onsets < span.stop)]
        flux = self.flux[span] - self.flux[span].mean()
        lag = beat_s * self.rate / self.HOP
        near = [float(flux[k:] @ flux[:-k]) for k in range(max(int(lag * 0.98), 1), int(np.ceil(lag * 1.02)) + 1) if k < len(flux)]
        bright = float(self.over(BRIGHT_HZ)[span].mean())
        loud = _db((self.k_power[j] - self.k_power[i]) / max(j - i, 1)) - 0.691
        low = _db(float(self.over(0, LOW_HZ)[span].mean()))
        got = {"loud": loud, "low": low, "bright": _db(bright) - _db(total), "hits": len(inside) / max((j - i) / self.rate, 1e-9),
               "strength": float(self.flux[inside].mean()) if len(inside) else 0.0, "pulse": max(near, default=0.0) / (float(flux @ flux) + 1e-12)}
        self.__dict__.pop("spec", None)          # the bands read from it are kept; the spectrum itself is the big one
        return got


def _energy(m: dict, level: bool = True) -> float:
    """One number for how strong a stretch is, in dB-like steps: its low end, how many hits, how bright, and with ``level``
    how loud. ``level`` compares sections of one file; without it two files are compared, whose loudness says nothing (two
    of the owner's human remixes are quieter than their original). The weights are a choice."""
    return (m["loud"] + m["low"] / 4 if level else (m["low"] - m["loud"]) / 4) + 3 * float(np.log2(1 + m["hits"])) + m["bright"] / 6


def _sung(x: np.ndarray, rate: int) -> np.ndarray:
    """Per 10 ms: singing at the usual level of this voice (``song_repair.sung``'s rule)."""
    level = 20 * np.log10(_rms_frames(x, rate // 100) + 1e-9)
    heard = level[level > -60]
    return level > max(np.percentile(heard, 75) - SUNG_UNDER_DB, -55) if len(heard) else np.zeros(len(level), bool)


def _yin(x: np.ndarray, rate: int, size: int, hop: int, low_hz: float = 70.0, high_hz: float = 1100.0,
         wanted: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """``(midi, doubt)`` per frame of a single line: the cumulative mean normalised difference of de Cheveigne and Kawahara (2002),
    written out here. ``doubt`` near 0 is a clear tone."""
    lo, hi = int(rate / high_hz), int(rate / low_hz)
    n = max((len(x) - size - hi) // hop + 1, 0)
    midi, doubt = np.full(n, np.nan), np.ones(n)
    if not n:
        return midi, doubt
    frames = np.lib.stride_tricks.sliding_window_view(np.asarray(x, np.float64), size + hi)[::hop][:n]
    fft = 1 << int(np.ceil(np.log2(2 * (size + hi))))
    for a in range(0, n, 512):
        f = frames[a:a + 512]
        cross = np.fft.irfft(np.conj(np.fft.rfft(f[:, :size], fft)) * np.fft.rfft(f, fft), fft)[:, :hi + 1]
        squares = np.concatenate((np.zeros((len(f), 1)), np.cumsum(f * f, axis=1)), axis=1)
        energy = squares[:, size:size + hi + 1] - squares[:, :hi + 1]
        diff = np.maximum(energy[:, :1] + energy - 2 * cross, 0)
        norm = diff[:, 1:] * np.arange(1, hi + 1) / (np.cumsum(diff[:, 1:], axis=1) + 1e-12)
        norm = np.concatenate((np.ones((len(f), 1)), norm), axis=1)
        for k, row in enumerate(norm):
            if wanted is not None and not wanted[a + k]:
                continue
            dips = find_peaks(-row[lo:hi], height=-0.2)[0]
            lag = lo + (int(dips[0]) if len(dips) else int(np.argmin(row[lo:hi])))
            y0, y1, y2 = row[lag - 1], row[lag], row[lag + 1] if lag + 1 <= hi else row[lag]
            curve = y0 - 2 * y1 + y2
            exact = lag + (0.5 * (y0 - y2) / curve if curve > 0 else 0.0)
            if squares[k, size] > 1e-7 * size:
                midi[a + k], doubt[a + k] = 69 + 12 * np.log2(rate / exact / 440), row[lag]
    return midi, doubt


def _peaks(column: np.ndarray, hz_per_bin: float, low: float, high: float, under_db: float) -> tuple[np.ndarray, np.ndarray]:
    """``(midi, magnitude)`` of the tones in one power spectrum, between ``low`` and ``high`` Hz."""
    a, b = max(int(low / hz_per_bin), 1), min(int(high / hz_per_bin) + 2, len(column) - 1)
    band = column[a:b]
    if not len(band) or band.max() < 1e-10:
        return np.zeros(0), np.zeros(0)
    k = find_peaks(band, height=band.max() * 10 ** (-under_db / 10))[0] + a
    logs = np.log(column[np.stack([k - 1, k, k + 1])] + 1e-20)
    shift = 0.5 * (logs[0] - logs[2]) / (logs[0] - 2 * logs[1] + logs[2] - 1e-12)
    return 69 + 12 * np.log2((k + shift) * hz_per_bin / 440), np.sqrt(column[k])


def _fundamentals(midi: np.ndarray, mag: np.ndarray) -> list[float]:
    """The tones that are not overtones of a stronger tone below them."""
    kept: list[tuple[float, float]] = []
    for m, a in sorted(zip(midi, mag)):
        over = any(abs(m - low - 12 * np.log2(k)) < 0.35 and strength > 0.4 * a for low, strength in kept for k in (2, 3, 4, 5, 6))
        if not over:
            kept.append((m, a))
    return [m for m, _ in kept]


def _apart(a: float, b: np.ndarray) -> np.ndarray:
    """Semitones between pitch classes, 0 to 6."""
    return np.abs((b - a + 6) % 12 - 6)


# ---------------------------------------------------------------- the remix

class _Remix:
    def __init__(self, rendered, score: dict, material):
        self.score, self.material, self.rate = score, material, int(rendered.rate)
        self.rendered = rendered
        self.raw = rendered.tracks or {}
        self.versions = getattr(rendered, "versions", None)                # {"extended" | "radio" | "instrumental" | "a_cappella": audio}
        self.told = (getattr(rendered, "report", None) or {}).get("tracks") or {}
        self.mastered = (getattr(rendered, "report", None) or {}).get("master") or {}
        self._audio: dict = {}
        self.mix = _Audio(rendered.mix, self.rate)
        self.bpm, self.bars = float(score["bpm"]), int(score["bars"])
        self.beat_s = 60.0 / self.bpm
        self.bar_s = 4 * self.beat_s
        at = getattr(rendered, "at", None)                                # the frame of a remix bar; bars before the audio are negative
        self.first = 1.0 - at(1.0) / self.rate / self.bar_s if callable(at) else float(at or 1)
        self.last = self.first + len(self.mix.mono) / self.rate / self.bar_s          # the bar line after the last one rendered
        self.whole = self.first <= 1 and self.last >= self.bars + 1 - 0.05
        self._groups: dict = {}
        self._takes: dict = {}
        self._rooms: dict = {}
        self._late: dict = {}
        self._attack: dict = {}

    def take(self, part: str, a: float, b: float, bpm: float, stretch: float = 1, pitch: float = 0) -> np.ndarray:
        """``material.take``, asked once: stretching is the slowest thing here."""
        key = (part, a, b, bpm, stretch, pitch)
        if key not in self._takes:
            self._takes[key] = np.asarray(self.material.take(part, a, b, bpm, stretch, pitch), np.float32)
        return self._takes[key]

    def fetch(self) -> None:
        """Every stretch of the song that the lines will ask for, made side by side (each is a program of its own)."""
        wanted = [(p, 1, self.material.bars + 1, self.material.bpm, 1, 0) for p in ("voice", "drums", "bass", "music", "melody") if p in self.material.parts]
        for t, p in self.takes:
            how = (*p["take"], self.bpm, p.get("stretch", 1), p.get("pitch", 0))
            wanted += [(part, *how) for part, there in ((t["part"], t["part"] in VOICE_PARTS), ("drums", t["part"] != "drums"))
                       if there and part in self.material.parts]

        def one(key):
            try:
                self.take(*key)
            except Exception:  # noqa: BLE001 - the line that needs it asks again and says what is wrong
                pass
        with ThreadPoolExecutor(min(os.cpu_count() or 1, FETCHERS)) as pool:      # each holds a whole part and more while it works
            list(pool.map(one, dict.fromkeys(wanted)))

    def done_with_the_originals(self) -> None:
        """Lets go of the original and of both beats without the singer: only the energy lines read them (1 GB on a long song)."""
        for name in ("beat", "beat_original", "original"):
            self.__dict__.pop(name, None)
        self._groups.pop("beat", None)

    def release(self) -> None:
        """Lets go of every audio the lines read and made: what is asked again is made again."""
        self._audio.clear()
        self._groups.clear()
        self._takes.clear()
        for name in [n for n in self.__dict__ if isinstance(getattr(type(self), n, None), cached_property)]:
            del self.__dict__[name]
        self.mix = _Audio(self.mix.stereo, self.rate)

    # places
    def seconds(self, bar: float) -> float:
        return (bar - self.first) * self.bar_s

    def bar_at(self, seconds: float) -> int:
        return int(np.floor(self.first + seconds / self.bar_s + 1e-6))

    def frame(self, bar: float) -> int:
        return max(int(round(self.seconds(bar) * self.rate)), 0)

    def inside(self, a: float, b: float) -> bool:
        return a >= self.first - 1e-6 and b <= self.last + 0.05

    # tracks
    def role(self, track: dict) -> str:
        if "role" in track:
            return track["role"]
        if "part" in track:
            return "voice" if track["part"] in VOICE_PARTS else "song"
        name = track.get("sound", "")
        known = sound_registry.sounds().get(name)
        if known:
            return known.role
        family = name.split(".")[0]
        return {"kick": "kick", "snare": "snare", "clap": "snare", "hat": "hats", "perc": "percussion", "bass": "bass", "808": "bass", "lead": "lead",
                "pluck": "lead", "arp": "lead", "stab": "chords", "pad": "chords", "keys": "chords", "chop": "song"}.get(family, "texture")

    def tracks(self, wanted: Callable[[dict], bool]) -> list[dict]:
        return [t for t in self.score.get("tracks") or [] if wanted(t)]

    def audio(self, name: str) -> np.ndarray | None:
        """A track over the whole render. Only the last asked are kept (``AUDIO_BYTES``): fifty tracks of five minutes are 5 GB."""
        return self._kept(name, lambda: self._read(name))

    def _kept(self, key, make: Callable[[], np.ndarray | None]) -> np.ndarray | None:
        """``make()``, held under ``key`` while there is room, the longest unasked dropped first."""
        x = self._audio.pop(key) if key in self._audio else make()
        self._audio[key] = x                                               # the newest last
        held = sum(v.nbytes for v in self._audio.values() if v is not None)
        while held > AUDIO_BYTES and len(self._audio) > 1:
            gone = self._audio.pop(next(iter(self._audio)))
            held -= 0 if gone is None else gone.nbytes
        return x

    def _read(self, name: str) -> np.ndarray | None:
        if name not in self.raw:                                          # the renderer makes a track only when it is asked for
            return None
        x = self.raw[name]
        x = np.asarray(x, np.float32)
        x = x if x.ndim == 2 else np.stack([x, x], axis=1)
        out = np.zeros_like(self.mix.stereo)
        n = min(len(x), len(out))
        out[:n] = x[:n] * self._in_the_mix[:n, None]
        return out

    @cached_property
    def _in_the_mix(self) -> np.ndarray:
        """Per frame, what the desk still does to a track after handing it over: its section's level and the master's gain."""
        db = np.full(len(self.mix.stereo), float(self.mastered.get("gain_db") or 0.0), np.float32)
        for row in self.mastered.get("sections") or []:
            db[self.frame(row["from"]):self.frame(row["to"])] += float(row.get("level_db") or 0.0)
        return np.power(10.0, db / 20, dtype=np.float32)

    def group(self, key: str, wanted: Callable[[dict], bool]) -> _Audio | None:
        """The tracks that ``wanted`` picks, summed; None when none of them has audio."""
        if key not in self._groups:
            total = None                      # one at a time: a hundred tracks held together take over 10 GB
            for t in self.tracks(wanted):
                if (x := self.audio(t["name"])) is not None:
                    total = np.array(x, np.float32) if total is None else np.add(total, x, out=total)
            self._groups[key] = None if total is None else _Audio(total, self.rate)
        return self._groups[key]

    @property
    def voice(self) -> _Audio | None:
        return self.group("voice", lambda t: t.get("part") in VOICE_PARTS)

    @cached_property
    def sung(self) -> np.ndarray:
        return _sung(self.voice.mono, self.rate) if self.voice else np.zeros(0, bool)

    def desk_room(self, t: dict, word: str) -> bool:
        """Did the desk say it makes room with this track (which the track's own audio does not show)?"""
        return word in str((self.told.get(t["name"]) or {}).get("room") or "")

    def rms(self, x: np.ndarray, a: float, b: float) -> float:
        part = x[self.frame(a):self.frame(b)]
        return _db(float(np.mean(np.square(part, dtype=np.float64)))) if len(part) else -120.0

    def audible(self, x: np.ndarray, a: float, b: float) -> bool:
        """Is this track (mono or stereo) heard from remix bar ``a`` to ``b``? The step checks' one rule, third octave by third octave."""
        x = x if x.ndim == 2 else np.stack([x, x], axis=1)
        return checks_steps._heard(self, x, slice(self.frame(a), self.frame(b))) != "not"

    # the score
    @cached_property
    def sections(self) -> list[dict]:
        return [s for s in self.score.get("sections") or [] if self.inside(s["from"], s["to"]) and s["to"] - s["from"] >= 1]

    def notes(self, track: dict, every: bool = False) -> list:
        """The hits the score asks of a drum track, as the renderer counts them (swing included, no groove), in order.
        ``every``: the notes of a pitched track as well."""
        plays = [p for p in track.get("play") or [] if "pattern" in p or "hits" in p or (every and ("notes" in p or "under" in p or "hook" in p or p.get("tune") in self.material.tunes))]
        clock = render_parts.Clock(self.bpm, self.rate)
        return render_parts.notes_of({**track, "play": plays, "groove": 0}, None, self.score, self.material, clock) if plays else []

    def drum_hits(self, track: dict) -> list[float]:
        """Seconds of the mix at which the score asks this drum track for a hit."""
        start = self.seconds(1)
        times = (start + n.start / self.rate for n in self.notes(track))
        return [t for t in times if 0 <= t < len(self.mix.mono) / self.rate]

    def attack(self, track: dict) -> dict[int, np.ndarray] | None:
        """How a drum track's sound comes in when it is on time, per note it is tuned to: the rise of its level from 20 ms before
        the asked instant to 80 ms after, the instrument playing alone (a clap comes in several claps, a shaker swells). Learned
        from ``ATTACK_HITS`` hits, for playing all of them took minutes; None for a sound that is not in the registry."""
        if track["name"] not in self._attack:
            sound = sound_registry.sounds().get(track.get("sound", ""))
            notes = self.notes(track) if sound is not None and sound.ready() else []
            self._attack[track["name"]] = self._learned(track, sound, notes) if notes else None
        return self._attack[track["name"]]

    def _learned(self, track: dict, sound, notes: list) -> dict[int, np.ndarray]:
        values, rate, lead = sound.values(track.get("values")), self.rate, 0.1
        steady = self.role(track) in ("kick", "bass")                 # as the renderer seeds them
        out = {}
        for semis in sorted({n.semis for n in notes}):
            mine = [(k, n) for k, n in enumerate(notes) if n.semis == semis]
            mine = mine[min(len(mine) // 3, max(len(mine) - ATTACK_HITS, 0)):][:ATTACK_HITS]      # inside the song, tails and all
            base = mine[0][1].start
            events = [sound_registry.Event(lead + (n.start - base) / rate, n.length, n.pitch, n.velocity, 0 if steady else k) for k, n in mine]
            if semis:                                                  # tuned by playing it faster, one hit at a time, as the renderer
                x = np.zeros(int(round(max(e.start for e in events) * rate)) + rate, np.float32)
                for e in events:
                    one = _mono(sound.make([sound_registry.Event(0.0, e.length, e.pitch, e.velocity, e.nth)], rate, values))
                    one = soxr.resample(one, rate * 2 ** (semis / 12), rate)
                    at = int(round(e.start * rate))
                    x[at:at + len(one)] += one[:len(x) - at]
            else:
                x = _mono(sound.make(events, rate, values))
            rise = _rise_ms(np.pad(x, (0, rate // 4)), rate)
            windows = [rise[i - 20:i + 80] for i in (int(round(e.start * 1000)) for e in events) if i + 80 <= len(rise)]
            out[semis] = np.median(windows, axis=0) if windows else np.zeros(100)
        return out

    def hits_with_note(self, track: dict) -> list[tuple[float, int]]:
        """``drum_hits``, each with the semitones its note is tuned by."""
        start = self.seconds(1)
        found = ((start + n.start / self.rate, n.semis) for n in self.notes(track))
        return [(t, semis) for t, semis in found if 0 <= t < len(self.mix.mono) / self.rate]

    def lateness(self, track: dict) -> list[tuple[float, float]]:
        """Per asked hit that sounds: ``(asked second, seconds its attack lies late)``. The rise of the track is laid over the
        rise of the same hit played dry; without a dry one, over the asked instant itself."""
        if track["name"] not in self._late:
            x, times, out = self.audio(track["name"]), self.hits_with_note(track), []
            if x is not None and times:
                rise = _rise_ms(_mono(x), self.rate)
                ideal = self.attack(track)
                usual = 0.1 * np.percentile(rise, 99.5) + 1e-9
                asked = np.array([t for t, _ in times])
                order = np.argsort(asked)
                gaps = np.diff(asked[order]) * 1000
                near = np.full(len(asked), np.inf)                 # ms to the nearest other hit asked of this track
                gaps = np.where(gaps < 1, np.inf, gaps)            # two at one instant are one stroke
                near[order[:-1]] = gaps
                near[order[1:]] = np.minimum(near[order[1:]], gaps)
                for (t, semis), gap in zip(times, near):
                    i = int(round(t * 1000))
                    if i < 80 or i + 160 > len(rise) or rise[i - 60:i + 120].max() < usual:
                        continue
                    if ideal is None:
                        want = np.zeros(100)
                        want[20] = 1.0
                    else:
                        want = ideal[semis]
                    if want.max() <= 0:
                        continue
                    fit = np.correlate(rise[i - 80:i + 140], want, "valid")               # delays of -60 to 60 ms
                    span = int(min(60, gap / 2))                  # no further than half way to the next stroke, or a roll reads its louder one
                    k = 60 - span + int(np.argmax(fit[60 - span:61 + span]))
                    bend = fit[k - 1] - 2 * fit[k] + fit[k + 1] if 0 < k < len(fit) - 1 else 0.0
                    fine = 0.5 * (fit[k - 1] - fit[k + 1]) / bend if bend < 0 else 0.0
                    out.append((t, (k - 60 + fine) / 1000))
            self._late[track["name"]] = out
        return self._late[track["name"]]

    @cached_property
    def takes(self) -> list[tuple[dict, dict]]:
        """``(track, play)`` of every take that was rendered."""
        return [(t, p) for t in self.tracks(lambda t: "part" in t) for p in t.get("play") or []
                if "take" in p and self.inside(p["at"], p["at"] + (p["take"][1] - p["take"][0]) * p.get("stretch", 1))]

    def sung_hook(self) -> list[tuple[float, float, str]]:
        """``(from, to, track)`` in remix bars where a take of the singer plays the song's sung hook."""
        tunes = self.material.tunes
        tune = tunes.get("sung") or tunes.get("hook")
        if tune is None or getattr(tune, "part", "voice") not in VOICE_PARTS:
            return []
        places = [float(w[0] if isinstance(w, (list, tuple)) else w) for w in (tune.where or [getattr(tune, "from")])]
        out = []
        for t, p in self.takes:
            if t["part"] in VOICE_PARTS:
                (a, b), stretch = p["take"], p.get("stretch", 1)
                for x in places:
                    lo, hi = max(a, x), min(b, x + tune.bars)
                    if hi - lo >= min(2.0, tune.bars / 2):
                        out.append((p["at"] + (lo - a) * stretch, p["at"] + (hi - a) * stretch, t["name"]))
        return sorted(out)

    def taken(self, part: str, play: dict) -> np.ndarray:
        """The song's own ``part`` where this take has it, mono, at the remix's tempo."""
        a, b = play["take"]
        return _mono(self.take(part, a, b, self.bpm, play.get("stretch", 1), play.get("pitch", 0)))

    def take_slice(self, x: np.ndarray, play: dict, n: int) -> np.ndarray:
        i = self.frame(play["at"])
        out = np.zeros(n, np.float32)
        got = x[i:i + n]
        out[:len(got)] = got
        return out

    # the original
    @cached_property
    def original(self) -> _Audio:
        """The song as it was: its parts at its own tempo, summed."""
        have = [p for p in ("voice", "drums", "bass") if p in self.material.parts]
        have += [p for p in ("music", "melody") if p in self.material.parts][:1]
        parts = [self.take(p, 1, self.material.bars + 1, self.material.bpm) for p in have]
        n = max(len(p) for p in parts)
        return _Audio(sum(np.pad(p, ((0, n - len(p)), (0, 0))) for p in parts), self.rate)

    @cached_property
    def pair(self) -> tuple[dict, dict]:
        """The whole remix and the whole original, measured the same way."""
        o = self.original
        return (self.mix.measure(0, len(self.mix.mono) / self.rate, self.beat_s),
                o.measure(0, len(o.mono) / self.rate, 60.0 / self.material.bpm))

    @cached_property
    def beat(self) -> _Audio:
        """The remix without the singer: its other tracks summed (the finished mix where they are not at hand). A sung stretch
        is louder and has more onsets than the same beat alone, which says nothing of the beat."""
        return self.group("beat", lambda t: t.get("part") not in VOICE_PARTS) or self.mix

    @cached_property
    def beat_original(self) -> _Audio:
        have = [p for p in ("drums", "bass") if p in self.material.parts] + [p for p in ("music", "melody") if p in self.material.parts][:1]
        if not have or self.beat is self.mix:
            return self.original
        parts = [self.take(p, 1, self.material.bars + 1, self.material.bpm) for p in have]
        n = max(len(p) for p in parts)
        return _Audio(sum(np.pad(p, ((0, n - len(p)), (0, 0))) for p in parts), self.rate)

    @cached_property
    def per_section_beat(self) -> list[tuple[dict, dict]]:
        return [(s, self.beat.measure(self.seconds(s["from"]), self.seconds(s["to"]), self.beat_s)) for s in self.sections]

    @cached_property
    def per_section(self) -> list[tuple[dict, dict]]:
        return [(s, self.mix.measure(self.seconds(s["from"]), self.seconds(s["to"]), self.beat_s)) for s in self.sections]


# ---------------------------------------------------------------- energy

def _grade(value: float, ok: float, unsure: float) -> str:
    """Higher is better."""
    return OK if value >= ok else UNSURE if value >= unsure else FAULT


def _over(value: float, unsure: float, fault: float) -> str:
    """Lower is better."""
    return FAULT if value > fault else UNSURE if value > unsure else OK


def _range_lu(x: np.ndarray, rate: int) -> float:
    """Loudness range in the manner of EBU Tech 3342: the spread of the 3 s loudness, quiet stretches gated out."""
    level = loudness.short_term_lufs(x, rate)[1]
    level = level[level > -70]
    if not len(level):
        return 0.0
    level = level[level > 10 * np.log10(np.mean(10 ** (level / 10))) - 20]
    return float(np.percentile(level, 95) - np.percentile(level, 10))


def _energy_loud(r: _Remix) -> Line:
    now, was = _range_lu(r.mix.stereo, r.rate), _range_lu(r.original.stereo, r.rate)
    loud = [loudness._lufs(x.stereo, r.rate) for x in (r.mix, r.original)]
    return Line("energy_loud", OK if now >= was - 0.5 else UNSURE, None, f"Contrast: the loudness moves over {now:.1f} LU in the remix, {was:.1f} in the original; every "
                "human remix measured had the wider range (loudness range after EBU Tech 3342). For information, the files are "
                + " and ".join("silent" if x is None else f"{x:.1f} LUFS" for x in loud) + ": a louder file is not more energy.")


def _energy_low(r: _Remix) -> Line:
    now, was = r.pair
    raw = now["low"] - was["low"]
    share = (now["low"] - now["loud"]) - (was["low"] - was["loud"])
    return Line("energy_low", _grade(share, -1.0, -3.0), None, f"Low end (under {LOW_HZ:.0f} Hz) against the original: {share:+.1f} dB at equal loudness ({raw:+.1f} dB "
                "as the files are; mean power of the whole, each at its own tempo).")


def _energy_hits(r: _Remix) -> Line:
    o = r.beat_original
    now = r.beat.measure(0, len(r.beat.mono) / r.rate, r.beat_s)
    was = o.measure(0, len(o.mono) / r.rate, 60.0 / r.material.bpm)
    many = now["hits"] / max(was["hits"], 1e-9)
    attack = many * now["strength"] / max(was["strength"], 1e-9)
    return Line("energy_hits", _grade(attack, 0.95, 0.75), None, f"The beat, singer left out on both sides: {now['hits']:.1f} onsets a second against {was['hits']:.1f} in "
                f"the original, and {attack:.2f} times as much attack a second, number and sharpness together (peaks of the rise of the log spectrum, which is the "
                "same at every level; soft hits under loud sounds are missed).")


def _energy_bright(r: _Remix) -> Line:
    now, was = r.pair
    d = now["bright"] - was["bright"]
    return Line("energy_bright", _grade(d, -2.0, -4.0), None, f"Brightness: the share above {BRIGHT_HZ / 1000:.0f} kHz is {d:+.1f} dB against the original's "
                "(share of all power, so the same at any loudness).")


# Steadiness of the beat: the lead's reading of seven released remixes, finished files (2 January 2027). The median over the
# loud 16-bar blocks read 0.61 to 0.88; their whole files 0.68 to 0.88; the drums alone, split from five of them, 0.67 to 0.95.
# Only releases of club music were read, so the limits are of those styles alone.
PULSE_STYLES = ("club", "house", "afro_house", "future_rave")
PULSE_FAULT, PULSE_REMARK = 0.50, 0.60
PULSE_BLOCK_BARS, PULSE_UNDER_DB = 16, 3.0                       # the blocks within this of the loudest are the loud ones


def _loud_blocks(r: _Remix) -> list[tuple[int, int, dict]]:
    """``(first bar, bar after, measure)`` of every 16-bar block of the finished mix within 3 dB of the loudest."""
    first, end = int(round(r.first)), int(r.last + 0.05)
    size = PULSE_BLOCK_BARS if end - first >= PULSE_BLOCK_BARS else max(end - first, 1)
    blocks = [(a, a + size, r.mix.measure(r.seconds(a), min(r.seconds(a + size), len(r.mix.mono) / r.rate), r.beat_s))
              for a in range(first, end - size + 1, size)]
    loudest = max((m["loud"] for _, _, m in blocks), default=0.0)
    return [x for x in blocks if x[2]["loud"] >= loudest - PULSE_UNDER_DB]


def _costliest_drum(r: _Remix, a: int, b: int) -> str:
    """Which drum track makes the beat of bars ``a`` to ``b`` least steady: the drums alone, each left out in turn."""
    i, j = r.frame(a), r.frame(b)
    drums = r.tracks(lambda t: t.get("part") == "drums" or r.role(t) in ("kick", "snare", "hats", "percussion"))
    parts = {t["name"]: np.array(x[i:j], np.float32) for t in drums if (x := r.audio(t["name"])) is not None and np.abs(x[i:j]).max() > 1e-4}
    if not parts:
        return ""
    every = sum(parts.values())

    def steady(x):
        return _Audio(x, r.rate).measure(0, len(x) / r.rate, r.beat_s)["pulse"]
    alone = steady(every)
    said = f" The drums alone read {alone:.2f} in bars {a} to {b - 1}"
    if len(parts) < 2:
        return said + f" (one drum track, {next(iter(parts))!r})."
    without = {name: steady(every - x) for name, x in parts.items()}
    worst = max(without, key=without.get)
    return said + (f"; without {worst!r} they read {without[worst]:.2f}: it costs the most." if without[worst] > alone else
                   "; no one track left out makes them steadier.")


def _energy_pulse(r: _Remix) -> Line:
    _, was = r.pair
    loud = _loud_blocks(r)
    figure = float(np.median([m["pulse"] for _, _, m in loud])) if loud else 0.0
    whole = r.pair[0]["pulse"]
    style = r.score.get("style")
    judged = style in PULSE_STYLES
    state = OK if not judged else FAULT if figure < PULSE_FAULT else UNSURE if figure < PULSE_REMARK else OK
    text = (f"Steadiness of the beat: {figure:.2f} in the loud {PULSE_BLOCK_BARS}-bar blocks (the median of {len(loud)}); the whole file "
            f"{whole:.2f}, the original {was['pulse']:.2f}. How alike the onsets are one beat later, 1 is the same; it cannot see finer than "
            "11.6 ms, so a perfectly steady loop reads 0.88 at 124 BPM. ")
    text += (f"Under {PULSE_FAULT:.2f} fails and under {PULSE_REMARK:.2f} is a remark: seven released remixes' finished files read 0.61 to 0.88 this way."
             if judged else f"Printed only: no release of this style ({style or 'none named'}) was read.")
    bar = None
    if state != OK:
        a, b, _ = min(loud, key=lambda x: x[2]["pulse"])
        bar, text = a, text + _costliest_drum(r, a, b) + _also([f"bars {x} to {y - 1} read {m['pulse']:.2f}" for x, y, m in loud
                                                              if x != a and m["pulse"] < PULSE_REMARK])
    return Line("energy_pulse", state, bar, text)


def _energy_sections(r: _Remix) -> Line:
    o, beat = r.original, 60.0 / r.material.bpm
    bar = 4 * beat
    starts = range(0, max(r.material.bars - 7, 1), 4)
    best = max(_energy(o.measure(k * bar, min((k + 8) * bar, len(o.mono) / r.rate), beat), level=False) for k in starts)
    rows = [(s, _energy(m, level=False) - best) for s, m in r.per_section]
    drops = [(s, d) for s, d in rows if s["kind"] == "drop"]
    how = "strength = low end against loudness/4 + 3 log2(1 + onsets a second) + brightness/6, a chosen mix that no file's loudness moves"
    if not drops:
        return Line("energy_sections", MISSING, None, f"There is no drop among the sections that were rendered; {how}.")
    s, worst = min(drops, key=lambda x: x[1])
    told = ", ".join(f"{x['name']} {d:+.1f}" for x, d in rows)
    return Line("energy_sections", _grade(worst, 0.0, -1.5), int(s["from"]), f"Each section against the original's strongest 8 bars, in strength: {told}. "
                f"The weakest drop is {s['name']} at bar {s['from']} ({how}).")


def _drop_strongest(r: _Remix) -> Line:
    rows = [(s, _energy(m)) for s, m in r.per_section_beat]
    drops = [(s, e) for s, e in rows if s["kind"] == "drop"]
    rest = [(s, e) for s, e in rows if s["kind"] != "drop"]
    if not drops or not rest:
        return Line("drop_strongest", MISSING, None, "It needs a drop and another section among what was rendered.")
    drop, low = min(drops, key=lambda x: x[1])
    other, high = max(rest, key=lambda x: x[1])
    return Line("drop_strongest", _over(high - low, 0.5, 2.0), int(drop["from"]), f"{drop['name']} (bar {drop['from']}) is {low - high:+.1f} in strength "
                f"against {other['name']} (bar {other['from']}), the strongest section that is no drop, singer left out (strength: a chosen mix of loudness, low end, onsets and "
                "brightness; a section that only ties with the drop is no fault: finished remixes keep their lows level)."
                + _also([f"{s['name']} (bar {s['from']}) {e - high:+.1f}" for s, e in drops if s is not drop and high - e > 0.5]))


def _breaks_lower(r: _Remix) -> Line:
    drops = [_energy(m) for s, m in r.per_section_beat if s["kind"] == "drop"]
    breaks = [(s, _energy(m)) for s, m in r.per_section_beat if s["kind"] == "break"]
    if not drops or not breaks:
        return Line("breaks_lower", MISSING, None, "It needs a drop and a break among what was rendered.")
    s, e = max(breaks, key=lambda x: x[1])
    under = min(drops) - e
    return Line("breaks_lower", _grade(under, 2.0, 0.5), int(s["from"]), f"The fullest break ({s['name']}, bar {s['from']}) is {under:.1f} in strength under the "
                "weakest drop, singer left out; 2 is wanted (about the step a listener hears clearly; a choice)."
                + _also([f"{x['name']} (bar {x['from']}) {min(drops) - v:.1f} under" for x, v in breaks if x is not s and min(drops) - v < 2.0]))


def _energy_curve(r: _Remix) -> Line:
    rows = [(s, _energy(m)) for s, m in r.per_section]
    if len({s["energy"] for s, _ in rows}) < 3:
        return Line("energy_curve", MISSING, None, "Fewer than 3 different energies are written in the sections that were rendered.")
    pairs = [(a, b, ea, eb) for a, ea in rows for b, eb in rows if a["energy"] - b["energy"] >= 0.15]
    right = sum(ea > eb for _, _, ea, eb in pairs) / max(len(pairs), 1)
    wrong = max(pairs, key=lambda p: p[3] - p[2], default=None)
    told = ""
    if wrong and wrong[3] > wrong[2]:
        a, b = wrong[0], wrong[1]
        told = f" Worst: {a['name']} (bar {a['from']}) is written {a['energy']:g} and measures under {b['name']} (bar {b['from']}, written {b['energy']:g})."
    return Line("energy_curve", _grade(right, 0.85, 0.7), int(wrong[0]["from"]) if told else None, f"{100 * right:.0f} % of the pairs of sections written at least "
                f"0.15 apart also measure that way round (strength as above; sound design can feel stronger than it measures).{told}"
                + _also([f"{a['name']} (bar {a['from']}) under {b['name']} (bar {b['from']})" for a, b, ea, eb in sorted(pairs, key=lambda p: p[2] - p[3])
                         if eb > ea and (wrong is None or (a, b) != (wrong[0], wrong[1]))] if told else []))


def _bar_lows(r: _Remix) -> dict[int, float]:
    """Level under 120 Hz of each whole bar rendered, dB."""
    low, down = _low_end(r.mix.mono, LOW_HZ, r.rate)
    return {b: _db(float(np.mean(low[r.frame(b) // down:r.frame(b + 1) // down] ** 2))) for b in range(int(np.ceil(r.first)), int(r.last + 0.05))
            if r.frame(b + 1) // down <= len(low) + 1}


def _voice_bare(r: _Remix) -> Line:
    drop = next((s for s in r.sections if s["kind"] == "drop"), None)
    if drop is None or r.voice is None:
        return Line("voice_bare", MISSING, None, "It needs the voice and a drop among what was rendered.")
    lows = _bar_lows(r)
    there = [lows[b] for b in range(int(drop["from"]), int(drop["to"])) if b in lows]
    bare = []
    for b in range(int(np.ceil(r.first)), int(drop["from"])):
        part = r.sung[int(r.seconds(b) * 100):int(r.seconds(b + 1) * 100)]
        if there and len(part) and part.mean() >= SUNG_BAR and lows.get(b, 0) <= float(np.median(there)) - 10:
            bare.append(b)
    return Line("voice_bare", OK if len(bare) >= 8 else UNSURE, bare[0] if bare else 1, f"Before the first drop (bar {drop['from']}) the singer stands without low end "
                f"(10 dB or more under the drop's, below {LOW_HZ:.0f} Hz) for {len(bare)} bars; the human remixes do so for 14 to 30, 8 is asked here. Never a fault.")


def _low_steady(r: _Remix) -> Line:
    drops = [s for s in r.sections if s["kind"] == "drop"]
    if not drops:
        return Line("low_steady", MISSING, None, "No drop was rendered.")
    lows, worst, off = _bar_lows(r), (0.0, None, None), []
    for s in drops:
        bars = [b for b in range(int(s["from"]), int(s["to"])) if b in lows and (b - int(s["from"])) % 8 != 7]     # the 8th bar is for fills
        if not bars:
            continue
        usual = float(np.median([lows[b] for b in bars]))
        for b in bars:
            if lows[b] < usual - 12:                                  # the low end taken out on purpose is no unsteadiness
                continue
            if abs(lows[b] - usual) > 3:
                off.append(b)
            if abs(lows[b] - usual) > worst[0]:
                worst = (abs(lows[b] - usual), b, s["name"])
    return Line("low_steady", _over(worst[0], 3.0, 6.0), worst[1] if worst[0] > 3 else None, f"The low end of the drops keeps its level within {worst[0]:.1f} dB from "
                "bar to bar" + (f", the farthest is bar {worst[1]} in {worst[2]}" if worst[0] > 3 else "") + " (every 8th bar left out for fills, as are bars with the low end taken out altogether; the human remixes "
                "keep within about 1 dB)." + _all_bars(off))


def _kick_times(r: _Remix) -> list[float]:
    """Seconds of every kick: the score's own, and where the song's drum takes have a blow in the low end."""
    times = [t for tr in r.tracks(lambda t: "sound" in t and r.role(t) == "kick") for t in r.drum_hits(tr)]
    takes = r.group("drum takes", lambda t: t.get("part") == "drums")
    if takes is not None:
        low, down = _low_end(takes.mono, LOW_HZ, r.rate)
        env = np.sqrt(np.maximum(uniform_filter1d(low ** 2, max(int(0.01 * r.rate / down), 1)), 0))
        rise = np.maximum(np.diff(env, prepend=env[:1]), 0)
        if rise.max() > 0:
            at = find_peaks(rise, height=0.3 * np.percentile(rise[rise > 0], 99), distance=max(int(0.3 * r.beat_s * r.rate / down), 1))[0]
            times += list(at * down / r.rate)
    return sorted(times)


def _lowest_partials(x: np.ndarray, rate: int) -> np.ndarray:
    """Hz of the lowest strong partial (within 20 dB of the strongest) in each stretch of 0.18 s where ``x`` sounds."""
    size, n = int(0.18 * rate), 1 << 15
    frames = [x[a:a + size] for a in range(0, len(x) - size, size // 2)]
    levels = np.array([np.sqrt(np.mean(np.square(f, dtype=np.float64))) for f in frames])
    if not len(levels) or levels.max() <= 0:
        return np.zeros(0)
    window, hz, out = np.hanning(size), np.fft.rfftfreq(n, 1 / rate), []
    for frame, level in zip(frames, levels):
        if level < 0.3 * np.percentile(levels[levels > 0], 95):
            continue
        mag = np.abs(rfft(frame * window, n))[:np.searchsorted(hz, 600.0)]
        at = find_peaks(mag, height=0.1 * mag.max())[0]
        at = at[hz[at] > 25]
        if len(at):
            out.append(hz[at[0]])
    return np.array(out)


def _between_kicks(r: _Remix, kicks: list[float], from_s: float, to_s: float) -> float | None:
    """The low end between the kicks as the bass line tool reads it (``bass_line.gap_db``, the one reading)."""
    from . import bass_line          # deferred: it reads the gate, the renderer's tools

    return bass_line.gap_db(r.mix.mono, r.rate, r.beat_s, kicks, from_s, to_s)


def _beside_kick(r: _Remix, kick: _Audio, bass: _Audio, s: dict) -> float | None:
    """dB the bass tracks lie under the kick tracks in 36 to 141 Hz over the bars of section ``s`` in which both play; None without such bars."""
    sos = butter(4, BESIDE_HZ, "bandpass", fs=r.rate, output="sos")
    a, b = int(s["from"]), int(s["to"])
    rows = []
    for x in (kick, bass):
        low = np.square(sosfilt(sos, x.stereo[r.frame(a):r.frame(b)], axis=0))
        low = low.mean(axis=1) if low.ndim == 2 else low                    # both channels: a wide part is no missing part
        rows.append(np.array([low[r.frame(k) - r.frame(a):r.frame(k + 1) - r.frame(a)].sum() for k in range(a, b)]))
    k, low = rows
    both = (k > 1e-4 * k.max(initial=0)) & (low > 1e-4 * low.max(initial=0)) & (k > 1e-6) & (low > 1e-6)
    return _db(float(k[both].sum())) - _db(float(low[both].sum())) if both.any() else None


def _stops_before(r: _Remix, bass: _Audio, drops: list[dict], kicks: list[float]) -> float:
    """Milliseconds the bass has been silent when a kick of a drop strikes, the middle one: since its level (under 141 Hz, 5 ms) was
    last within 12 dB of its own in the drops."""
    y = np.square(sosfiltfilt(butter(4, BESIDE_HZ[1], "lowpass", fs=r.rate, output="sos"), bass.stereo, axis=0))
    y = y.mean(axis=1) if y.ndim == 2 else y
    level = uniform_filter1d(y, max(r.rate // 200, 1))
    usual = float(np.mean([np.mean(y[r.frame(s["from"]):r.frame(s["to"])]) for s in drops]))
    reach, near, gaps = int(r.beat_s * r.rate), int(0.02 * r.rate), []          # the last 20 ms hold the filter's smear of the next note
    for t in kicks:
        at = int(t * r.rate)
        if reach <= at <= len(level) and any(r.seconds(s["from"]) < t < r.seconds(s["to"]) for s in drops):
            sounding = np.flatnonzero(level[at - reach:at - near] > usual * 10 ** -1.2)
            gaps.append((reach - 1 - sounding[-1] if len(sounding) else reach) / r.rate * 1000)
    return float(np.median(gaps)) if gaps else 0.0


def _room(r: _Remix, bass: _Audio | None, kick: _Audio | None, drops: list[dict], kicks: list[float]) -> tuple[float | None, list[str]]:
    """The room before the kicks of the drops as the gate reads it (``devices_room``) and, where it is too empty, what empties it."""
    try:
        got = devices_room.before_kicks(r.mix.stereo, [(r.frame(s["from"]), r.frame(s["to"])) for s in drops],
                                        (np.array(kicks) * r.rate).astype(int), r.rate)
    except ValueError:
        return None, []
    under = got["under_120"]
    if under >= -gate.ROOM_DB - 0.05:
        return under, []
    if bass is None or not any(np.any(bass.stereo[r.frame(s["from"]):r.frame(s["to"])]) for s in drops):
        return under, ["there is no bass in the drop"]
    why = []
    quiet = [d for s in drops if kick is not None and (d := _beside_kick(r, kick, bass, s)) is not None and d > BESIDE_DB + 0.05]
    if quiet:
        why.append(f"the bass is there but {max(quiet):.0f} dB under the kick: raise it")
    if (stops := _stops_before(r, bass, drops, kicks)) > BASS_GAP_MS:
        why.append(f"its notes stop {stops:.0f} ms before the kick: lengthen them")
    return under, why or ["neither the level of the bass nor the length of its notes explains it"]


MIX_BARS = 8        # of a bare mix-in or mix-out, from the remix's start or to its end, that may go without bass (``gate.running_bass``)


def _low_runs(r: _Remix) -> Line:
    bass = r.group("bass", lambda t: r.role(t) == "bass" or t.get("part") == "bass")
    kicks = _kick_times(r)
    drums = [t for t in r.tracks(lambda t: "sound" in t and r.role(t) in ("kick", "snare", "hats", "percussion"))]
    hit_at = sorted(x for t in drums for x in r.drum_hits(t))
    theirs = r.group("drum takes", lambda t: t.get("part") == "drums")
    rows = []
    for s in r.sections:
        if s["kind"] == "build":                                 # its lows leave on purpose: ``builds``
            continue
        bars = [k for k in range(int(s["from"]), int(s["to"])) if len(r.sung[int(r.seconds(k) * 100):int(r.seconds(k + 1) * 100)])]
        sung = bool(bars) and np.mean([r.sung[int(r.seconds(k) * 100):int(r.seconds(k + 1) * 100)].mean() >= SUNG_BAR for k in bars]) >= 0.25
        if s["kind"] in ("intro", "outro") and not sung:         # a DJ swaps the bass over a bare mix-in or mix-out, as the gate
            a, b = max(s["from"], 1 + MIX_BARS), min(s["to"], r.bars + 1 - MIX_BARS)         # reads it: the first and last bars
            if b - a < 1:
                continue
            s = {**s, "from": a, "to": b}
        beat = sum(r.seconds(s["from"]) <= x < r.seconds(s["to"]) for x in hit_at) >= 2 * (s["to"] - s["from"])
        beat = beat or (theirs is not None and r.audible(theirs.mono, s["from"], s["to"]))       # the song's drums, where they play
        if not (beat or sung):
            continue
        under = _between_kicks(r, kicks, r.seconds(s["from"]), min(r.seconds(s["to"]), len(r.mix.mono) / r.rate))
        if under is not None:
            rows.append((s, under, SUB_DB if beat else SUNG_SUB_DB))
    if not rows:
        return Line("low_runs", MISSING, None, "No section with a beat or the singer was rendered.")
    judged = [row for row in rows if "no bass" not in str(row[0].get("why") or "").lower()]          # the form may leave a section without one
    thin = [(s, under, floor) for s, under, floor in judged if under < floor]
    lowest = _lowest_partials(bass.mono, r.rate) if bass is not None else np.zeros(0)
    high = float(np.median(lowest)) if len(lowest) else 0.0
    said = [f"{s['name']} (bar {int(s['from'])}) {under:.0f} dB" for s, under, _ in sorted(thin, key=lambda x: x[1] - x[2])]
    said = said[:OTHERS] + ([f"and {len(said) - OTHERS} more"] if len(said) > OTHERS else [])
    text = (f"The low end is missing in {len(thin)} of {len(judged)} sections with a beat or the singer: {', '.join(said)} under the whole"
            if thin else f"The low end runs through all {len(judged)} sections with a beat or the singer, the thinnest {min(u for _, u, _ in judged):.0f} dB under the whole"
            if judged else "The form leaves every section with a beat or the singer without bass")
    if high > BASS_TOP_HZ:
        text += f". The bass line sounds an octave too high: the lowest partial of its notes lies at {high:.0f} Hz in the middle, and above {BASS_TOP_HZ:.0f} Hz nothing is felt"
    kick = r.group("kick", lambda t: "sound" in t and r.role(t) == "kick")
    held = [s for s, _, _ in judged]
    drops = [s for s in held if s["kind"] == "drop"]
    under, why = _room(r, bass, kick, drops, kicks) if drops else (None, [])
    near = under is not None and not why and under <= -gate.ROOM_REMARK_DB + 0.05
    if why:
        text += f". In the drops the 100 ms before a kick lie {-under:.1f} dB under their own level below 120 Hz, at most {gate.ROOM_DB:g} (released remixes): {'; '.join(why)}"
    elif under is not None:
        text += f". In the drops the 100 ms before a kick lie {max(-under, 0):.1f} dB under their own level below 120 Hz, at most {gate.ROOM_REMARK_DB:g}"
        if near:
            text += " (one release stands there: worth a look, the fault is past " + f"{gate.ROOM_DB:g})"
    quiet = [] if kick is None or bass is None else [(s, d) for s in held if (d := _beside_kick(r, kick, bass, s)) is not None and d > BESIDE_DB + 0.05]
    if quiet and not why:                              # on its own a remark: the place before the kick is what is judged
        text += (". Worth a look, the bass is there but quiet: " + ", ".join(f"{s['name']} (bar {int(s['from'])}) {d:.1f} dB under the kick" for s, d in quiet[:OTHERS])
                 + (f" and {len(quiet) - OTHERS} more" if len(quiet) > OTHERS else ""))
    state = FAULT if high > BASS_TOP_HZ or why or any(under_ < floor - 1 for _, under_, floor in thin) else UNSURE if thin or quiet or near else OK
    worst = thin[0][0] if thin else drops[0] if why else quiet[0][0] if quiet else None
    return Line("low_runs", state, int(worst["from"]) if worst else None, f"{text}. Measured as the bass line tool does: {SUB_HZ[0]:.0f} to {SUB_HZ[1]:.0f} Hz against the whole mix in the gaps between the kicks; at most "
                f"{-SUB_DB:.0f} dB under with a beat, {-SUNG_SUB_DB:.0f} where the singer stands without one (released remixes 9 to 10 and 14 to 19). Builds, and a bare "
                f"mix-in or mix-out's first or last {MIX_BARS} bars, are left out. This judges the remix for a dance floor; "
                "it is not a judgement of the original song.")


# ---------------------------------------------------------------- recognition

def _voice_present(r: _Remix) -> Line:
    how = "sung: the voice tracks within 12 dB of their usual singing, and no more than 18 dB under the mix"
    if not r.tracks(lambda t: t.get("part") in VOICE_PARTS):
        return Line("voice_present", FAULT, None, "No track holds the singer's voice.")
    if r.voice is None:
        return Line("voice_present", MISSING, None, "The voice tracks were not rendered.")
    bars = []
    for bar in range(int(np.ceil(r.first)), int(r.last + 0.05)):
        part = r.sung[int(r.seconds(bar) * 100):int(r.seconds(bar + 1) * 100)]
        if len(part) and part.mean() >= SUNG_BAR and r.audible(r.voice.mono, bar, bar + 1):
            bars.append(bar)
    share = len(bars) / max(int(r.last + 0.05) - int(np.ceil(r.first)), 1)
    if lifted := _lifted_noise(r):
        empty = lifted[0]
        return Line("voice_present", UNSURE, empty[0], f"The voice take at bar {empty[0]} is cut from song bars {empty[1]:g} to {empty[2]:g}, where the singer does not "
                    f"sing ({empty[3]:.0f} dB under the usual singing), and it is brought up until it is heard: what is heard is the separator's noise. Take bars "
                    "where the voice sounds." + _also([f"bar {x} (song bars {a:g} to {b:g})" for x, a, b, _ in lifted[1:]]))
    return Line("voice_present", OK if share >= 0.25 else UNSURE, bars[0] if bars else None, f"The voice is heard singing in {len(bars)} bars, "
                f"{100 * share:.0f} % of the remix; a quarter is wanted (a choice). {how}.")


def _lifted_noise(r: _Remix) -> list[tuple[int, float, float, float]]:
    """``(remix bar, song bars, dB under the usual singing)`` of each voice take with no singing in it that is heard all the same."""
    if "voice" not in r.material.parts:
        return []

    def strong(x):
        frames = _rms_frames(x, r.rate // 10)
        return float(np.percentile(frames, 90)) if len(frames) else 0.0
    usual, found = None, []
    for t, p in r.takes:
        x = r.audio(t["name"]) if t["part"] in VOICE_PARTS else None
        if x is None or not r.audible(_mono(x), p["at"], p["at"] + (p["take"][1] - p["take"][0]) * p.get("stretch", 1)):
            continue
        usual = usual if usual is not None else strong(_mono(r.take("voice", 1, r.material.bars + 1, r.material.bpm)))
        under = 20 * np.log10((strong(r.taken(t["part"], p)) + 1e-9) / (usual + 1e-9))
        if under < -30:
            found.append((int(p["at"]), p["take"][0], p["take"][1], float(-under)))
    return found


def _hook_places(r: _Remix) -> list[tuple[float, float, str]]:
    tune = r.material.tunes["hook"]
    spans = [(float(w[0] if isinstance(w, (list, tuple)) else w),) for w in (tune.where or [getattr(tune, "from")])]
    spans = [(a, a + tune.bars) for (a,) in spans]
    # the hook is the sung line, or the instrument's figure when that is sure: a take of the singer does not carry the figure
    carried = ("melody", "music") if getattr(tune, "part", "voice") in ("melody", "music") else (*VOICE_PARTS, "melody", "music")
    figure = r.material.tunes.get("riff")                       # the instrument's figure, played from the recording, is the song's hook too
    figured = [] if figure is None else [(float(w), float(w) + figure.bars) for w in (figure.where or [getattr(figure, "from")])]
    places = getattr(r.material, "hook_places", None)            # and where the song's instruments stand alone, for a lead
    alone = [] if places is None else [(float(a), float(b)) for a, b, *_ in places("record") if (float(a), float(b)) not in figured]
    out = []
    for t in r.score.get("tracks") or []:
        for p in t.get("play") or []:
            if p.get("tune") == "hook":
                out.append((p["from"], p["to"], t["name"]))
            elif "take" in p and t.get("part") in (*carried, "melody", "music"):
                (a, b), stretch = p["take"], p.get("stretch", 1)
                played = figured + (alone if alone and r.role(t) == "lead" else [])    # a role is asked only for those
                for x, y in (spans if t["part"] in carried else []) + (played if t["part"] in ("melody", "music") else []):
                    lo, hi = max(a, x), min(b, y)
                    if hi - lo >= min(2.0, (y - x) / 2):
                        out.append((p["at"] + (lo - a) * stretch, p["at"] + (hi - a) * stretch, t["name"]))
    return sorted(out)


def _returning_figure(r: _Remix) -> list[float]:
    """Where the remix plays one and the same stretch of the song's instruments again and again, the first within a minute, while the
    reading of the song's own figure is not sure: ``[remix bars]``, empty when there is none."""
    figure = getattr(r.material, "figure", None)
    if not figure or figure.get("state") == "sure":
        return []
    plays = [(p["at"], p["take"][0], p["take"][1], t["name"]) for t, p in r.takes
             if t["part"] in ("melody", "music") and p["take"][1] - p["take"][0] >= 2 and p.get("stretch", 1) == 1]
    for at, a, b, name in sorted(plays):
        same = sorted(x for x, c, d, _ in plays if min(b, d) - max(a, c) >= 2)
        x = r.audio(name)
        if len(same) >= 2 and (same[0] - 1) * r.bar_s <= 65 and x is not None and r.audible(_mono(x), at, at + (b - a)):
            return same
    return []


def _hook(r: _Remix) -> Line:
    if "hook" not in r.material.tunes:
        return Line("hook", MISSING, None, "No hook was read from the song.")
    heard: list[list[float]] = []
    for a, b, name in _hook_places(r):
        x = r.audio(name)
        if x is None or not r.inside(a, b) or not r.audible(_mono(x), a, b):
            continue
        if heard and a <= heard[-1][1] + 0.5:
            heard[-1][1] = max(heard[-1][1], b)
        else:
            heard.append([a, b])
    how = "places where the score plays the hook (its tune, or a take of the song bars where it, or the instrument's recorded figure, was read) and that track is audible there"
    returns = _returning_figure(r)
    if not heard and not returns:
        return Line("hook", FAULT, None, f"The hook is nowhere heard. Counted: {how}.")
    first_s = (heard[0][0] - 1) * r.bar_s if heard else np.inf
    state = FAULT if first_s > 95 else UNSURE if first_s > 65 or len(heard) < 2 else OK
    if state == FAULT and returns:
        when = f"first at bar {heard[0][0]:g}" if heard else "nowhere"
        return Line("hook", UNSURE, int(returns[0]), f"The hook as it was read is heard {when}, but the remix brings a recorded figure of the song from bar {returns[0]:g} "
                    f"and again at {', '.join(f'{x:g}' for x in returns[1:4])}, and the reading is not sure which figure the song's is. Listen: is this the "
                    f"hook? Counted: {how}.")
    return Line("hook", state, int(heard[0][0]), f"The hook is first heard at bar {heard[0][0]:g} ({first_s:.0f} s in) and comes {len(heard)} time(s): bars "
                f"{', '.join(f'{a:g}' for a, _ in heard)}. Wanted within a minute and at least twice (a choice). Counted: {how}.")


def _tune(r: _Remix) -> Line:
    """Does a tune on an instrument still have the song's contour and rhythm? Compared with ``material.tunes``, the whole tune
    moved by whatever one interval fits best, at the remix's tempo."""
    found, sure = [], 1.0
    for t in r.score.get("tracks") or []:
        plays = [p for p in t.get("play") or [] if p.get("tune") in r.material.tunes]
        x = r.audio(t["name"]) if plays else None
        if x is None:
            continue
        mono, step = _mono(x), r.bar_s / 16
        env = uniform_filter1d(mono.astype(np.float64) ** 2, max(int(0.02 * r.rate), 1))
        for p in plays:
            tune = r.material.tunes[p["tune"]]
            sure = min(sure, float(getattr(tune, "sure", 1.0)))
            notes = sorted(tune.notes, key=lambda n: (n[0], n[1]))
            if p.get("simple"):
                notes = [n for n in notes if n[2] >= 2]
            for start in np.arange(p["from"], p["to"], tune.bars):
                before = None
                for bar, at, length, written, *_ in notes:
                    pitch = midi(written)
                    t0 = r.seconds(start + bar - 1) + (at - 1) * step
                    if not (0 <= t0 and start + bar - 1 + (at - 1) / 16 < p["to"] - 1e-9 and t0 + length * step < len(mono) / r.rate):
                        continue
                    hold = min(length * step, 0.25)
                    seg = mono[int((t0 + 0.012) * r.rate):int((t0 + max(hold, 0.06)) * r.rate)]
                    size = min(max(len(seg) - int(r.rate / 70) - 1, int(0.02 * r.rate)), int(0.09 * r.rate))
                    heard, doubt = _yin(seg, r.rate, size, size)
                    got = heard[0] if len(heard) and doubt[0] < 0.4 else np.nan
                    i, w = int(t0 * r.rate), int(0.035 * r.rate)
                    rise = env[min(i + w, len(env) - 1)] > 1.3 * env[max(i - w // 2, 0)] + 1e-7
                    changed = before is not None and np.isfinite(got) and np.isfinite(before[0]) and abs(got - before[0]) > 0.5
                    same = before is not None and abs(pitch - before[1]) < 0.5
                    found.append((got, pitch, bool(rise or changed and not same), int(start + bar - 1), t["name"]))
                    before = (got, pitch)
    if not found:
        return Line("tune", MISSING, None, "No rendered track plays a tune of the song.")
    got, want = np.array([f[0] for f in found]), np.array([f[1] for f in found])
    off = (got - want)[np.isfinite(got)]
    shifts = np.arange(0, 12, 0.05)
    shift = shifts[int(np.argmax([(_apart(s, off) <= 0.35).sum() + 1e-3 * -float(np.minimum(_apart(s, off), 1).sum()) for s in shifts]))] if len(off) else 0.0
    good = np.isfinite(got) & (_apart(0, got - want - shift) <= 0.4)
    pitch, rhythm = float(good.mean()), float(np.mean([f[2] for f in found]))
    state = FAULT if pitch < 0.55 or rhythm < 0.45 else UNSURE if pitch < 0.75 or rhythm < 0.65 or sure < 0.5 else OK
    bad = next((f[3] for f, g in zip(found, good) if not g), None)
    wrong_bars = [f[3] for f, g in zip(found, good) if not g]
    return Line("tune", state, bad if state != OK else found[0][3], f"{100 * pitch:.0f} % of the {len(found)} notes of the song's tune sound at their place in the contour "
                f"and {100 * rhythm:.0f} % start where they should" + (f"; first wrong note in bar {bad}" if bad and state != OK else "")
                + ". One transposition for all is allowed; pitch read at each note on its own track, within 0.4 semitone. It cannot say whether the tune was read "
                f"right from the song (the reading says {sure:.1f} of 1)." + (_all_bars(wrong_bars) if state != OK else ""))


# ---------------------------------------------------------------- where the song itself sounds in the mix (``trace``)

def _found(r: _Remix, part: str, want: dict | None = None, matched: set | None = None) -> list[trace.Run]:
    """The straight runs of the song's ``part`` in the finished mix; ``want`` and ``matched`` as ``trace.Mix.places``."""
    if want or ("trace", part) not in r._takes:
        if "mix" not in r._takes:
            r._takes["mix"] = trace.Mix(r.mix.mono, r.rate, r.bpm)
        song = _mono(r.take(part, 1, r.material.bars + 1, r.material.bpm))
        r._takes["trace", part] = trace.straight(r._takes["mix"].places(song, r.rate, r.material.bpm, want, matched))
    return r._takes["trace", part]


def _would_see_drums(r: _Remix) -> bool:
    """Would the trace find this song's drums in this remix? 16 bars of them are laid into the middle of a copy of the mix,
    6 dB under what plays there, and looked for: on some songs it finds them all, on others none."""
    bars = min(16, r.material.bars, int(r.last - r.first))
    song_at, at = 1 + (r.material.bars - bars) // 2, r.first + int(r.last - r.first - bars) // 2
    drums = _mono(r.take("drums", song_at, song_at + bars, r.bpm))
    under = r.mix.mono[r.frame(at):r.frame(at) + len(drums)].copy()
    n = len(under)
    level = float(np.sqrt(np.mean(under ** 2) / (np.mean(drums[:n] ** 2) + 1e-12)))
    probe = trace.Mix(under + drums[:n] * (0.5 * level), r.rate, r.bpm)
    song = _mono(r.take("drums", 1, r.material.bars + 1, r.material.bpm))
    return sum(run.bars for run in trace.straight(probe.places(song, r.rate, r.material.bpm))) >= 0.5 * bars


def _bar_names(bars: list[int]) -> str:
    """``[3, 4, 5, 9]`` -> "3-5, 9"."""
    out: list[list[int]] = []
    for b in sorted(bars):
        if out and b == out[-1][1] + 1:
            out[-1][1] = b
        else:
            out.append([b, b])
    return ", ".join(str(a) if a == z else f"{a}-{z}" for a, z in out)


def _run_words(r: _Remix, run: trace.Run) -> str:
    a = int(round(r.first)) + run.first
    moved = f" {run.move:+d} semitones" if run.move else ""
    return f"{a}-{a + run.bars - 1} = song {run.song:.0f}-{run.song + run.bars - 1:.0f}{moved}"


def _singer(r: _Remix) -> Line:
    if "voice" not in r.material.parts:
        return Line("singer", MISSING, None, "The song has no voice part to look for.")
    takes = [(t, p) for t, p in r.takes if t["part"] in VOICE_PARTS and p.get("stretch", 1) == 1]
    song = _sung(_mono(r.take("voice", 1, r.material.bars + 1, r.material.bpm)), r.rate)
    per = 240.0 / r.material.bpm * 100                                # steps of 10 ms in a bar of the song
    expected, want, first = set(), {}, int(round(r.first))
    for _, p in takes:
        a, b = p["take"]
        for k in range(int(b - a)):
            part = song[int((a - 1 + k) * per):int((a + k) * per)]
            if len(part) and part.mean() >= SUNG_BAR:
                expected.add(int(p["at"] + k))
                want[int(p["at"] + k) - first] = (a + k, int(round(p.get("pitch", 0))))
    if not expected:
        return Line("singer", MISSING, None, "The score writes no sung take at its own length, so there is nothing to look for.")
    asked: set[int] = set()
    runs = _found(r, "voice", want, asked)
    heard = {first + run.first + k for run in runs for k in range(run.bars)}
    share = len(expected & (heard | {first + bar for bar in asked})) / len(expected)
    missing = sorted(expected - heard - {first + bar for bar in asked})
    told = "; ".join(_run_words(r, run) for run in runs[:8]) or "nowhere"
    extra = sorted(heard - {int(p["at"] + k) for _, p in takes for k in range(int(p["take"][1] - p["take"][0]) + 1)})
    return Line("singer", _grade(share, 0.5, 0.2), missing[0] if missing and share < 0.5 else None, f"The song's own singer is found in {100 * share:.0f} % of the "
                f"{len(expected)} bars where the score puts singing" + (f", not in bars {_bar_names(missing)}" if share < 0.5 else "") + f". Found in straight lines: remix "
                f"{told}" + (f"; also where no take is written: {_bar_names(extra)}" if len(extra) >= 4 else "") + ". A LEAD: found only in runs of 4 bars or more; a short "
                "cry under a full drop is missed, and a chorus that repeats has several right places. A loop too short for such a line counts bar by bar where "
                "the mix fits the very song bar the score names.")


def _old_drums_trace(r: _Remix) -> Line:
    if "drums" not in r.material.parts:
        return Line("old_drums_trace", MISSING, None, "The song has no separate drum part to look for.")
    if _no_drums_of_its_own(r):
        return Line("old_drums_trace", MISSING, None, NO_DRUMS)
    written = {int(p["at"] + k) for t, p in r.takes if t["part"] == "drums" for k in range(int((p["take"][1] - p["take"][0]) * p.get("stretch", 1)) + 1)}
    first = int(round(r.first))
    bars = sorted({first + run.first + k for run in _found(r, "drums") for k in range(run.bars)} - written)
    if not bars:
        if not _would_see_drums(r):
            return Line("old_drums_trace", MISSING, None, "This way is blind here: 16 bars of the song's drums laid into a copy of this remix are not found either "
                        "(they repeat too closely, or the new parts cover them). ``old_drums`` reads the takes.")
        return Line("old_drums_trace", OK, None, "The song's drum part is found nowhere in the finished mix in straight lines of 4 bars or more, though 16 bars of it "
                    "laid into a copy, 6 dB under the remix, are found. A LEAD: quieter old drums, or single old hits, are not seen this way.")
    voice = {first + run.first + k for run in (_found(r, "voice") if "voice" in r.material.parts else []) for k in range(run.bars)}
    alone = [b for b in bars if b not in voice]
    state = FAULT if len(alone) >= NEED_BARS else UNSURE
    return Line("old_drums_trace", state, (alone or bars)[0], f"The song's own drums are found in bars {_bar_names(bars)}, where no take of them is written"
                + ("" if state == FAULT else "; the singer is found in the same bars, so this may be what of the drums stayed in the voice part")
                + ". A LEAD: a new pattern very like the old one could look the same.")


# ---------------------------------------------------------------- the old drums

def _strikes(x: np.ndarray, rate: int) -> np.ndarray:
    """Seconds of the sharp hits of a drum signal."""
    env = np.sqrt(np.maximum(uniform_filter1d(np.asarray(x, np.float64) ** 2, max(int(0.004 * rate), 1)), 0))
    rise = np.maximum(env - np.roll(env, int(0.005 * rate)), 0)
    return find_peaks(rise, height=0.25 * np.percentile(rise, 99.9) + 1e-9, distance=int(0.09 * rate))[0] / rate


def _leak(track: np.ndarray, drums: np.ndarray, mix: np.ndarray, rate: int, quiet_only: bool) -> tuple[float, float, float, np.ndarray] | None:
    """The song's drums inside one take: ``(share of the take at the hits, dB under the mix there, seconds late, the hits)``.

    At every hit of the drum part (above 150 Hz) the take is asked how much of that very wave it holds, for delays up to 80 ms.
    Drums left in a take answer with the same amount hit after hit; a voice or an instrument that only plays at the same moment
    answers sometimes more, sometimes less and as often the other way round, so the middle answer of all hits is near nothing.
    ``quiet_only``: only hits where the take itself is quiet."""
    band = butter(2, 150, "highpass", fs=rate, output="sos")
    x, d = sosfilt(band, track.astype(np.float64)), sosfilt(band, drums.astype(np.float64))        # both alike, so the delay cancels
    before, after, reach = int(0.005 * rate), int(0.06 * rate), int(0.08 * rate)
    at = (_strikes(d, rate) * rate).astype(int)
    at = at[(at >= before + reach) & (at + after + reach < len(x))]
    if len(at) < 8:
        return None
    n = 1 << int(np.ceil(np.log2(before + after + 2 * reach)))

    def answers_at(places):
        wave = np.stack([d[i - before:i + after] for i in places])
        around = np.stack([x[i - before - reach:i + after + reach] for i in places])
        got = np.fft.irfft(np.fft.rfft(around, n) * np.conj(np.fft.rfft(wave, n)), n)[:, :2 * reach + 1]
        return wave, around, got / ((wave ** 2).sum(axis=1, keepdims=True) + 1e-20)

    def amount(got):
        middle = np.median(got, axis=0)
        lag = int(np.argmax(middle))
        c = float(middle[lag])
        return lag, c if c > 0 and np.mean(got[:, lag] > c / 2) >= 0.6 else 0.0

    wave, around, answers = answers_at(at)
    lag, c = amount(answers)
    if quiet_only:                      # quiet: little is left at the hit once the drums found over all hits are taken out
        left = around[:, lag:lag + before + after] - c * wave
        quiet = np.sqrt((left ** 2).mean(axis=1)) < np.percentile(_rms_frames(x, rate // 20), 80) * 10 ** (-SUNG_UNDER_DB / 20)
        at = at[quiet]
        if len(at) < 8:
            return None
        wave, around, answers = answers_at(at)
        lag, c = amount(answers)
    own = float((around[:, lag:lag + before + after] ** 2).sum())
    whole = sum(float((mix[i - before + lag - reach:i + after + lag - reach].astype(np.float64) ** 2).sum()) for i in at)
    found = c * c * float((wave ** 2).sum())
    return found / (own + 1e-20), _db(found) - _db(whole), (lag - reach) / rate, at / rate


def _leftovers(r: _Remix, quiet: bool) -> list | None:
    """Per take of a part that is not the drums: ``(share, dB under the mix, bar, track, play, seconds late, hits)``; None without a drum part."""
    if ("left", quiet) in r._takes:
        return r._takes["left", quiet]
    out = []
    if "drums" not in r.material.parts:
        return None
    for t, p in r.takes:
        x = r.audio(t["name"])
        if t["part"] == "drums" or x is None:
            continue
        d = r.taken("drums", p)
        got = _leak(r.take_slice(_mono(x), p, len(d)), d, r.take_slice(r.mix.mono, p, len(d)), r.rate, quiet)
        if got is not None:
            out.append((got[0], got[1], int(p["at"]), t, p, got[2], got[3]))
    r._takes["left", quiet] = out
    return out


def _direct_drums(r: _Remix) -> tuple[int, str] | None:
    """A track that plays the song's drum part, or a cut of it, and is heard."""
    chops = {f"chop.{n}" for n, c in (r.score.get("chops") or {}).items() if c.get("part") == "drums"}
    for t in r.tracks(lambda t: t.get("part") == "drums" or t.get("sound") in chops):
        x = r.audio(t["name"])
        if x is None or float(np.abs(x).max()) < 10 ** (-45 / 20):
            continue
        loud = np.flatnonzero(np.abs(_mono(x)) > 10 ** (-45 / 20))
        return r.bar_at(loud[0] / r.rate), t["name"]
    return None


def _old_drums_line(r: _Remix, name: str, quiet: bool, fault: tuple[float, float], unsure: tuple[float, float]) -> Line:
    if not quiet and (direct := _direct_drums(r)):
        return Line(name, FAULT, direct[0], f"The track {direct[1]!r} plays the song's own drums, first heard in bar {direct[0]}: the drums must all be new.")
    found = _leftovers(r, quiet)
    if r.takes and all(r.audio(t["name"]) is None for t, _ in r.takes):
        return Line(name, MISSING, None, "The tracks that take from the song were not rendered.")
    where = "in the quiet places of the takes" if quiet else "in the takes"
    how = (f"the wave of the song's drum part looked for at each of its hits {where}. A LEAD: drums changed by a pitch shift, heavy effects or a deep filter "
           "can slip by, and a sound of the take that repeats exactly with the drums can look like them")
    if found is None:
        return Line(name, MISSING, None, "The song has no separate drum part to compare with.")
    if not found:
        if not r.takes:
            return Line(name, MISSING, None, "No take of the song was rendered.") if r.tracks(lambda t: "part" in t) else \
                Line(name, OK, None, "Nothing of the song's own sound is used, so none of its drums.")
        return Line(name, MISSING, None, "No take has 8 places where the song's drums strike" + (" while the take is quiet" if quiet else "") + f" ({how}).")

    def grade(x):
        return FAULT if x[0] > fault[0] and x[1] > fault[1] else UNSURE if x[0] > unsure[0] and x[1] > unsure[1] else OK
    worst = max(found, key=lambda x: ({OK: 0, UNSURE: 1, FAULT: 2}[grade(x)], x[1]))
    state = grade(worst)
    if state == OK:
        return Line(name, OK, None, f"No old drums are heard {where}: the most found is {100 * worst[0]:.0f} % of a take at the drum hits. Measured: {how}.")
    return Line(name, state, worst[2], f"Old drums are left {where}: in the take at bar {worst[2]} (track {worst[3]['name']!r}) the song's drums are "
                f"{100 * worst[0]:.0f} % of it at their hits, {-worst[1]:.0f} dB under the remix there. Measured: {how}.")


def _old_drums(r: _Remix) -> Line:
    return _old_drums_line(r, "old_drums", False, (0.02, -24.0), (0.01, -32.0))


def _old_drums_quiet(r: _Remix) -> Line:
    return _old_drums_line(r, "old_drums_quiet", True, (0.35, -30.0), (0.18, -40.0))


# An old hit is judged by whether it can be heard, not by how much of a take it is. The two levels stand beside what is published:
# noise stops hiding a tone only from about 4 dB under it, and a tone hides noise only from about 24 dB under it (Painter and
# Spanias, "Perceptual coding of digital audio", Proc. IEEE 2000; the two figures as a search quoted the paper, its page could not
# be read here). So from 6 dB under what else plays a hit can hardly be hidden, and from 20 dB under it may already be heard.
HEARD_REFUSE_DB, HEARD_REMARK_DB = -6.0, -20.0
HEARD_HITS, HEARD_BARS = 3, 2                                    # that many hits within that many bars refuse; fewer are a remark
HEARD_BANDS = 50.0 * 2 ** (np.arange(-1, 26) / 3)                # Hz: third octaves from 40 to 16 k
HEARD_S, HEARD_LOW_S, HEARD_LOW_HZ = 0.02, 0.06, 200.0           # the time listened to at a hit; longer where 20 ms hold no cycles
HEARD_SPREAD_DB = (10.0, 25.0)        # a loud third octave also hides beside it: so much less per band upward, and downward (a third
                                      # octave taken for one Bark, crude; the usual slopes of the spread of masking)
HEARD_ROOM_SPL = 20.0                 # dB SPL: a quiet room's own noise (ours); what is left under it in a band is not counted
HEARD_FULL_SPL = 96.0                 # dB SPL taken for full scale, a loud listening (ours): below the ear's threshold in quiet nothing is heard
HEARD_ASIDE_S = 0.093                 # s before and after a hit where the same reading is taken, to tell a hit from what only keeps its time
HEARD_SILENT_DB = -60.0               # dB full scale: where the drum part is quieter than this around a strike, no drum is struck
HEARD_CHANCE = 6.9                    # n times the squared mean of n phases: chance gives this once in a thousand (Rayleigh's test)


def _windows(x: np.ndarray, at: np.ndarray, before: int, n: int) -> np.ndarray:
    """``(hits, channels, n)``: ``n`` frames of ``x`` from ``before`` ahead of each place, silence outside it, the ends tapered."""
    x = x[:, None] if x.ndim == 1 else x
    i = np.asarray(at, int)[:, None] - before + np.arange(n)
    inside = (i >= 0) & (i < len(x))
    got = np.where(inside[..., None], x[np.clip(i, 0, len(x) - 1)], 0.0)
    return np.moveaxis(got, 2, 1) * tukey(n, 0.25)


def _in_bands(x: np.ndarray, at: np.ndarray, rate: int) -> np.ndarray:
    """``(hits, bands)``: the mean square of ``x`` in each third octave around each place, its channels averaged."""
    size = 8192
    freqs = np.fft.rfftfreq(size, 1 / rate)
    member = np.stack([(freqs >= c * 2 ** (-1 / 6)) & (freqs < c * 2 ** (1 / 6)) for c in HEARD_BANDS], 1).astype(np.float64)
    out = np.zeros((len(at), len(HEARD_BANDS)))
    for seconds, use in ((HEARD_LOW_S, HEARD_BANDS < HEARD_LOW_HZ), (HEARD_S, HEARD_BANDS >= HEARD_LOW_HZ)):
        n = min(int(round(seconds * rate)), size)
        wave = _windows(x, at, n // 4, n)                                          # a quarter before the hit
        power = (np.abs(np.fft.rfft(wave, size)) ** 2).mean(axis=1) * 2 / (size * (tukey(n, 0.25) ** 2).sum())
        out[:, use] = power @ member[:, use]
    return out


def _quiet_db(hz: np.ndarray) -> np.ndarray:
    """The ear's threshold in quiet (Terhardt's formula, as Painter and Spanias give it), in dB SPL."""
    k = np.asarray(hz, np.float64) / 1000
    return 3.64 * k ** -0.8 - 6.5 * np.exp(-0.6 * (k - 3.3) ** 2) + 1e-3 * k ** 4


def _passed_on(take: np.ndarray, drums: np.ndarray, at: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray, int]:
    """``(per channel and band, how strong the drums stand in the take; per hit and band, whether the take holds them there;
    their lag in frames)``, both at the song's own tempo.

    At every hit the take is asked how much of the drums' very wave it holds in each third octave, as a strength and a turn of
    phase (a filter turns it). Drums left in turn alike hit after hit; what only plays at the same time turns any way. So a band
    counts only when its turns agree past chance, and its strength is the middle answer."""
    band = butter(2, 150, "highpass", fs=rate, output="sos")
    mono, d = sosfilt(band, take.mean(axis=1)), sosfilt(band, drums)
    before, after, reach = int(0.005 * rate), int(0.06 * rate), int(0.005 * rate)        # the same place of one split: filters' delay only
    n = 1 << int(np.ceil(np.log2(before + after + 2 * reach)))
    wave = _windows(d, at, before, before + after)[:, 0]
    around = _windows(mono, at, before + reach, before + after + 2 * reach)[:, 0]
    got = np.fft.irfft(np.fft.rfft(around, n) * np.conj(np.fft.rfft(wave, n)), n)[:, :2 * reach + 1]
    lag = int(np.argmax(np.median(got / ((wave ** 2).sum(axis=1, keepdims=True) + 1e-20), axis=0))) - reach

    size = 8192
    freqs = np.fft.rfftfreq(size, 1 / rate)
    member = np.stack([(freqs >= c * 2 ** (-1 / 6)) & (freqs < c * 2 ** (1 / 6)) for c in HEARD_BANDS], 1).astype(np.float64)
    ref = np.fft.rfft(_windows(drums, at, before, before + after)[:, 0], size)            # (hits, bins)
    own = (np.abs(ref) ** 2) @ member                                                      # (hits, bands)
    out = np.zeros((take.shape[1], len(HEARD_BANDS)))
    holds = np.zeros((len(at), len(HEARD_BANDS)), bool)
    aside = int(HEARD_ASIDE_S * rate)
    for ch in range(take.shape[1]):
        got = [np.fft.rfft(_windows(take[:, ch], at + lag + off, before, before + after)[:, 0], size) for off in (0, -aside, aside)]
        at_hits, ahead, behind = ((np.conj(ref) * x) @ member.astype(np.complex128) for x in got)
        held = (np.abs(got[0]) ** 2) @ member                                             # (hits, bands): what the take has there
        for b in range(len(HEARD_BANDS)):
            if not own[:, b].any():
                continue
            lives = own[:, b] >= 0.1 * np.percentile(own[:, b], 95)
            if lives.sum() < 4:
                continue
            each, *beside = (x[lives, b] / own[lives, b] for x in (at_hits, ahead, behind))
            turns = each / (np.abs(each) + 1e-20)
            if abs(turns.sum()) ** 2 / len(turns) < HEARD_CHANCE:
                continue
            strength, *other = (np.median(x.real) ** 2 + np.median(x.imag) ** 2 for x in (each, *beside))
            # no more than the take holds at its quieter hits: where the take's own sound is far louder, the middle answer is too high
            strength = min(strength, np.percentile(held[lives, b] / own[lives, b], 20))
            if strength > 2 * max(other):                          # what is as strong a little before or after is not the hit
                out[ch, b] = strength
                turned = (np.median(each.real) + 1j * np.median(each.imag)).conjugate()
                every = at_hits[:, b] / (own[:, b] + 1e-20)
                holds[:, b] |= (every * turned).real >= 0.5 * strength                   # this very hit shows the drums' turn
    return out, holds, lag


def old_heard(raw_take: np.ndarray, raw_drums: np.ndarray, in_mix: np.ndarray, mix: np.ndarray | None = None, tracks: np.ndarray | None = None, *,
              rate: int, bar_s: float, stretch: float = 1.0) -> dict:
    """The one reading of old drums by what can be heard.

    ``raw_take`` and ``raw_drums``: a take and the song's drum part over the same song bars, at the song's own tempo. ``in_mix``:
    that take as it plays; ``mix``: the finished mix over the same frames (left out: the take alone); ``tracks``: the sum of all
    tracks over them, which tells what the master did to the level. ``stretch``: played seconds per song second.

    At each hit of the drum part the leftover is compared with everything else in the mix, over the third octaves the hit lives in
    (within 10 dB of its strongest) and something of it is left, taken together. ``{"state": "ok" | "unsure" | "fault" | "not read", "read", "over", "worst_db", "first_s",
    "at"}``: hits read; hits from ``HEARD_REFUSE_DB`` on; the loudest against the rest; where the first refusing run or else the
    loudest hit is, in seconds of ``in_mix``; the places of the hits that are over. ``"hits"``: ``[{"s", "db", "hz"}]``, each hit
    within 3 dB of that or over, its margin and the third octaves something of it is left in (``hits_out`` cuts there)."""
    none = {"read": 0, "over": 0, "worst_db": None, "first_s": None, "at": [], "hits": []}
    take = raw_take[:, None] if raw_take.ndim == 1 else raw_take
    strikes = (_strikes(raw_drums, rate) * rate).astype(int)
    strikes = strikes[strikes < min(len(take), len(raw_drums))]
    ms = int(0.02 * rate)
    loud = [np.mean(np.square(raw_drums[max(x - ms // 4, 0):x + ms], dtype=np.float64)) > 10 ** (HEARD_SILENT_DB / 10) for x in strikes]
    strikes = strikes[np.array(loud, bool)]
    if not len(strikes):
        return {"state": OK, **none}
    if len(strikes) < 4:
        return {"state": "not read", **none}
    strength, holds, lag = _passed_on(take.astype(np.float64), np.asarray(raw_drums, np.float64), strikes, rate)
    drum = _in_bands(raw_drums, strikes, rate)
    there = _in_bands(take, strikes + lag, rate)
    share = np.minimum(strength.mean(axis=0) * drum / (there + 1e-20), 1.0)                # of the take, at this hit and band
    at = (strikes * stretch).astype(int)
    playing = _in_bands(in_mix, at + int(lag * stretch), rate)
    whole = playing if mix is None else _in_bands(mix, at + int(lag * stretch), rate)
    gain = np.ones_like(playing)
    if mix is not None and tracks is not None:                # what buses and master did to each band, half a second around
        every = _in_bands(tracks, at + int(lag * stretch), rate)
        each = np.minimum((whole + 1e-20) / (every + 1e-20), 10.0)
        seconds_at = at / rate
        gain = np.stack([np.median(each[np.abs(seconds_at - x) <= 0.5], axis=0) for x in seconds_at])
    left = np.where(holds, np.minimum(share * playing * gain, whole), 0.0)
    rest = np.maximum(whole - left, 0.01 * whole) + 1e-20
    away = np.subtract.outer(np.arange(len(HEARD_BANDS)), np.arange(len(HEARD_BANDS)))            # bands above (+) the one hiding
    down = np.where(away > 0, HEARD_SPREAD_DB[0], HEARD_SPREAD_DB[1]) * np.abs(away)
    hiding = (rest[:, None, :] * 10 ** (-down / 10)[None]).max(axis=2)
    heard = HEARD_FULL_SPL + 10 * np.log10(left + 1e-30) > np.maximum(_quiet_db(HEARD_BANDS), HEARD_ROOM_SPL)
    lives = drum >= 0.1 * drum.max(axis=1, keepdims=True)
    there_is = lives & heard & (left > 0)              # the bands of the hit where something of it is left: only those hide it
    of_it = np.where(there_is, left, 0.0).sum(axis=1)
    margin = np.where(of_it > 0, 10 * np.log10(of_it / (np.where(there_is, hiding, 0.0).sum(axis=1) + 1e-30) + 1e-30), -200.0)
    over = np.flatnonzero(margin >= HEARD_REFUSE_DB)
    seconds = at / rate
    run = next((seconds[i] for i, k in zip(over, over[HEARD_HITS - 1:]) if seconds[k] - seconds[i] <= HEARD_BARS * bar_s), None)
    worst = int(np.argmax(margin))
    state = FAULT if run is not None else UNSURE if margin[worst] >= HEARD_REMARK_DB else OK
    first = run if run is not None else seconds[worst] if state == UNSURE else None
    hits = [{"s": round(float(seconds[i]), 3), "db": round(float(margin[i]), 1), "hz": [round(float(f), 1) for f in HEARD_BANDS[there_is[i]]]}
            for i in np.flatnonzero(margin >= HEARD_REFUSE_DB - 3)]
    return {"state": state, "read": len(at), "over": len(over), "worst_db": round(max(float(margin[worst]), -99.0), 1),
            "first_s": None if first is None else float(first), "at": [round(float(x), 3) for x in seconds[over]], "hits": hits}


def _judged(material, part: str, a: float, b: float, filters: list, played: list, bpm: float) -> dict:
    """``take_clean.judge`` of one piece, once: a stutter plays the same piece many times, and a score is read more than once."""
    from . import take_clean          # deferred: it reads this module's ``_leak``

    key = (take_clean.judge, part, a, b, json.dumps(filters, sort_keys=True), tuple(round(x - a, 3) for x in played), bpm)
    held = getattr(material, "_judged", None)
    if held is None or held[0] != id(material):          # a copy of a material with other parts starts afresh
        held = (id(material), {})
        try:
            object.__setattr__(material, "_judged", held)
        except (AttributeError, TypeError):              # a material that holds no more: judged each time
            pass
    cache = held[1]
    if key not in cache:
        cache[key] = take_clean.judge(material, part, a, b, filters=filters, played=played, bpm=bpm)
    return cache[key]


def _takes_read(r: _Remix) -> list[tuple[int, dict, tuple, dict]]:
    """``(remix bar, track, song bars, reading)`` of every take of a part that is not the drums, by the material's one verdict
    (``take_clean.judge``): the take at the song's own tempo, through its track's filters, the new kicks and snares as places in song bars."""
    if "read" not in r._takes:
        hits = [x for t in r.tracks(lambda t: "sound" in t and r.role(t) in ("kick", "snare")) for x in r.drum_hits(t)]
        new = sorted((x - r.seconds(1)) / r.bar_s + 1 for x in hits)                 # in remix bars
        out = []
        for t, p in r.takes:
            if t["part"] != "drums":
                (a, b), stretch = p["take"], p.get("stretch", 1)
                played = [a + (x - p["at"]) / stretch for x in new if p["at"] <= x < p["at"] + (b - a) * stretch]
                out.append((int(p["at"]), t, (a, b), _judged(r.material, t["part"], a, b, t.get("strip") or [], played, r.bpm)))
        r._takes["read"] = out
    return r._takes["read"]


NO_DRUMS = "This song has no drums of its own to hear: its drum part never rises over -60 dB of full scale, in any second."


def _no_drums_of_its_own(r: _Remix) -> bool:
    """A separator's drum part of a song that has no drums is its own noise, and reading old hits in it says nothing."""
    x = r.take("drums", 1, r.material.bars + 1, r.material.bpm).mean(axis=1)
    n = int(r.material.rate)
    return all(np.mean(np.square(x[a:a + n], dtype=np.float64)) <= 10 ** (HEARD_SILENT_DB / 10) for a in range(0, len(x), n))


def _no_old_takes(r: _Remix, name: str) -> Line | None:
    """The line where no take can be read for old drums."""
    if "drums" not in r.material.parts:
        return Line(name, MISSING, None, "The song has no separate drum part to compare with.")
    if _no_drums_of_its_own(r):
        return Line(name, MISSING, None, NO_DRUMS)
    if not r.takes:
        return Line(name, MISSING, None, "No take of the song was rendered.") if r.tracks(lambda t: "part" in t) else \
            Line(name, OK, None, "Nothing of the song's own sound is used, so none of its drums.")
    if all(r.audio(t["name"]) is None for t, _ in r.takes):
        return Line(name, MISSING, None, "The tracks that take from the song were not rendered.")
    return None


def _heard_takes(r: _Remix) -> list[tuple[int, dict, tuple, dict]]:
    """``(remix bar, track, song bars, reading)`` of every take of a part that is not the drums, by ``old_heard``: the take and the
    song's drums at the song's own tempo, the take through its track's filters; its track, the finished mix and all tracks beside it."""
    from . import take_clean          # deferred: it reads this module's ``_leak``

    total = None
    for n in r.raw:
        if (x := r.audio(n)) is not None:
            if total is None:
                total = np.zeros((len(r.mix.stereo), 2), np.float32)
            total[:len(x)] += x[:len(total)]
    out, song_bpm = [], r.material.bpm
    for t, p in r.takes:
        x = r.audio(t["name"])
        if t["part"] == "drums" or x is None:
            continue
        a, b = p["take"]
        raw, drums = (r.material.take(part, a, b, song_bpm, 1, p.get("pitch", 0)).mean(axis=1) for part in (t["part"], "drums"))
        raw = take_clean._filtered(raw, t.get("strip") or [], r.material.rate)
        stretch = song_bpm / r.bpm * p.get("stretch", 1)
        i, n = r.frame(p["at"]), int(len(raw) * stretch)
        played, mix, every = (y[i:i + n] for y in (x, r.mix.stereo, total))
        n = min(len(played), len(mix), len(every))
        got = old_heard(raw, drums, played[:n], mix[:n], every[:n], rate=r.rate, bar_s=r.bar_s, stretch=stretch)
        out.append((int(p["at"]), t, (a, b), got | {"from_s": r.seconds(p["at"])}))
    return out


OTHERS = 8          # places a line names beside its worst, so that one round can mend all (a producer's round is a whole score)


STRETCHES = 12      # stretches of bars a line writes out before it only counts them


def _all_bars(bars) -> str:
    """" All: bars 9, 21-24." where more than one bar is wrong, so that one round can mend all."""
    found = sorted({int(b) for b in bars})
    if len(found) < 2:
        return ""
    names = _bar_names(found).split(", ")
    return f" All: bars {', '.join(names[:STRETCHES])}" + (f" and {len(names) - STRETCHES} more stretches" if len(names) > STRETCHES else "") + "."


def _also(places: list[str]) -> str:
    """The other places of a line, named: " Others: a; b; and 3 more.", "" without any."""
    if not places:
        return ""
    return " Others: " + "; ".join(places[:OTHERS]) + (f"; and {len(places) - OTHERS} more" if len(places) > OTHERS else "") + "."


def _other_takes(r: _Remix, rows: list, worst: tuple) -> str:
    """Every take beside the ``worst`` that old drums are heard in or near: one entry for a piece, with every bar it plays at."""
    pieces: dict = {}
    for bar, t, (a, b), got in sorted(rows, key=lambda x: (x[3]["state"] != FAULT, -x[3]["over"], -(x[3]["worst_db"] or -99), x[0])):
        if got["state"] in (FAULT, UNSURE) and (bar, t["name"], a, b) != (worst[0], worst[1]["name"], *worst[2]):
            pieces.setdefault((t["name"], a, b, got["state"]), []).append((bar, got))
    out = []
    for (name, a, b, state), found in pieces.items():
        bars, got = sorted({x for x, _ in found}), found[0][1]
        hits = f"{got['over']} old hits" if state == FAULT or got["over"] > 1 else "an old hit"
        out.append(f"the take at bar{'s' if len(bars) > 1 else ''} {', '.join(map(str, bars))} (track {name!r}, song bars {a:g} to {b:g}): {hits} from bar "
                   f"{r.bar_at(got['from_s'] + got['first_s'])}, {'refused too' if state == FAULT else 'near it'}")
    return _also(out)


def _old_drums_takes(r: _Remix) -> Line:
    """Refused where old hits can be heard: the owner asked for totally new drums."""
    name = "old_drums"
    if direct := _direct_drums(r):
        return Line(name, FAULT, direct[0], f"The track {direct[1]!r} plays the song's own drums, first heard in bar {direct[0]}: the drums must all be new.")
    if none := _no_old_takes(r, name):
        return none
    how = (f"at each hit of the song's drum part, over the third octaves the hit lives in and 20 ms around it, what is left of it in the take against everything "
           f"else in the finished mix (a loud band also hiding beside it); refused from {-HEARD_REFUSE_DB:g} dB under it when {HEARD_HITS} hits within {HEARD_BARS} bars do so, a remark from "
           f"{-HEARD_REMARK_DB:g} dB under. How much is left is reckoned from all hits of a take alike, so a single hit louder than the rest can slip by")
    rows = [x for x in _heard_takes(r) if x[3]["state"] != "not read"]
    if not rows:
        return Line(name, MISSING, None, f"No take has 4 places where the song's drums strike. Measured: {how}.")
    worst = max(rows, key=lambda x: ((OK, UNSURE, FAULT).index(x[3]["state"]), x[3]["over"],
                                     -math.inf if x[3]["worst_db"] is None else x[3]["worst_db"]))               # None: no hit there
    bar, t, (a, b), got = worst
    if got["state"] == OK:
        return Line(name, OK, None, f"No old hit in any take comes within {-HEARD_REMARK_DB:g} dB of what else plays there. Measured: {how}.")
    where = r.bar_at(got["from_s"] + got["first_s"])
    place = f"the take at bar {bar} (track {t['name']!r}, song bars {a:g} to {b:g})"
    loud = f"{abs(got['worst_db']):.0f} dB {'under' if got['worst_db'] < 0 else 'over'} the rest"
    if got["state"] == FAULT:
        return Line(name, FAULT, where, f"Old drums can be heard from bar {where}: in {place} {got['over']} old hits stand no further than "
                    f"{-HEARD_REFUSE_DB:g} dB under everything else, the loudest {loud}. Take another place that holds the same, high-pass it, or set new "
                    f"hits on the old ones.{_other_takes(r, rows, worst)} Measured: {how}.")
    return Line(name, UNSURE, where, f"An old hit may be heard in bar {where}: in {place} the loudest is {loud}; {got['over'] or 'no'} old hit(s) stand within "
                f"{-HEARD_REFUSE_DB:g} dB of the rest, too few to refuse.{_other_takes(r, rows, worst)} Measured: {how}.")


def _old_drums_quiet_takes(r: _Remix) -> Line:
    """The material's figure for the quiet places of a take: told, never refused."""
    name = "old_drums_quiet"
    if none := _no_old_takes(r, name):
        return none
    how = ("each take of the score by the material's one reading of a take: at the song's own tempo, through its track's filters and again above 170 Hz, "
           "the worse. It cannot see what the remix's buses do further")
    rows = [x for x in _takes_read(r) if x[3]["state"] != "not read" and x[3]["quiet_share"] is not None]
    if not rows:
        return Line(name, MISSING, None, f"No take has enough places where the song's drums strike to be read. Measured: {how}.")
    bar, t, (a, b), got = max(rows, key=lambda x: x[3]["quiet_share"])
    share = got["quiet_share"]
    return Line(name, UNSURE if share > 0.18 else OK, bar if share > 0.18 else None, f"In the quiet places of the takes the most of the song's drums is "
                f"{100 * share:.0f} %, in the take at bar {bar} (track {t['name']!r}, song bars {a:g} to {b:g}). Measured: {how}."
                + _also(list(dict.fromkeys(f"bar {x} (track {u['name']!r}, song bars {c:g} to {d:g}) {100 * g['quiet_share']:.0f} %" for x, u, (c, d), g in rows
                                           if g["quiet_share"] > 0.18 and (x, u["name"], c, d) != (bar, t["name"], a, b)))))


def _voice_out():
    """The voice builder's reading of the finished singer (``voice_out``); None where it is not in this checkout."""
    try:
        return importlib.import_module(".voice_out", __package__)
    except ImportError:
        return None


def _singer_clear(r: _Remix) -> Line:
    """The singer as the whole chain puts it out, line by line against the same line of the song: ``voice_out``'s own reading."""
    name = "singer_clear"
    if "voice" not in r.material.parts:
        return Line(name, MISSING, None, "The song has no singer.")
    if not (reader := _voice_out()):
        return Line(name, MISSING, None, "The reading of the finished singer (voice_out) is not in this checkout.")
    try:
        rows = reader.measure(r.score, r.material, full=r.rendered)
    except TypeError:                                   # a reading that renders for itself
        rows = reader.measure(r.score, r.material)
    if not rows:
        return Line(name, MISSING, None, "The singer is in no take of this score.")
    found = reader.worst(rows, 99)
    how = ("the remix played twice more, the singer alone and everything else, each line against the same line of the song; the limits of the words "
           "and of the s sounds are five released remixes', split by one splitter, the others our own")
    if not found:
        return Line(name, OK, None, f"The words stand over the rest and no line is cut, doubled or hissing. Measured: {how}.")
    refusing = [w for w in found if w["fault"] and w["what"] in ("clear", "s_rise", "s_over")]
    shown = (refusing + [w for w in found if w not in refusing])[:3]
    text = "; ".join(f"bar {w['remix'][0]:g}: {w['said']} (mends: {w['hand']})" for w in shown)
    rest = [f"bar {w['remix'][0]:g}: {w['what']}" for w in refusing + [w for w in found if w not in refusing] if w not in shown]
    return Line(name, FAULT if refusing else UNSURE, int(shown[0]["remix"][0]), f"{text}. {len(found)} place(s) in all.{_also(rest)} Measured: {how}.")


# ---------------------------------------------------------------- the new notes against the song's key

KEY_WINDOW_BARS, SOUNDED_SR = 4, 22050
HUSHED_DB, THERE_SHARE = 10.0, 1 / 40           # of a song's own chord, ``_the_songs_own``; ours, from store songs 66 and 99
MAJOR_STEPS = (0, 2, 4, 5, 7, 9, 11)


def _song_place(score: dict, bar: float) -> tuple[float, int] | None:
    """``(song bar, semitones moved)`` of what of the song stands under remix ``bar``: the take there, the singer's first,
    else where the last take before it would have reached (as ``style_rules._song_chord`` reads it)."""
    takes = [(p, t.get("part") not in VOICE_PARTS) for t in score["tracks"] if t.get("part") not in (None, "drums")
             for p in t.get("play") or [] if "take" in p]
    end = lambda p: p["at"] + (p["take"][1] - p["take"][0]) * p.get("stretch", 1)       # noqa: E731
    over = sorted((other, k) for k, (p, other) in enumerate(takes) if p["at"] <= bar < end(p))
    before = sorted((end(p), -other, k) for k, (p, other) in enumerate(takes) if end(p) <= bar)
    if not (over or before):
        return None
    play = takes[over[0][1] if over else before[-1][2]][0]
    at = play["take"][0] + (bar - play["at"]) / play.get("stretch", 1) if over else play["take"][1] + (bar - end(play))
    return at, int(round(play.get("pitch", 0)))


def _song_audio(material, parts: tuple, a: int, b: int) -> np.ndarray:
    """The song's ``parts`` summed, song bars ``a`` up to ``b``, mono at the song's own tempo."""
    got = [np.asarray(material.take(p, a, b, material.bpm), np.float32).mean(axis=1) for p in parts if p in material.parts]
    return sum(got) if got else np.zeros(0, np.float32)


def _sounded(material, song_bar: int, cache: dict) -> np.ndarray:
    """Twelve strengths, C first: how much of each pitch the song's own singer and instruments sound in ``song_bar``."""
    if song_bar not in cache:
        x = _song_audio(material, ("voice", "melody", "bass"), song_bar, song_bar + 1)
        x = resample_poly(x, SOUNDED_SR, int(material.rate)) if int(material.rate) != SOUNDED_SR else x
        spec = np.abs(rfft(x * np.hanning(len(x)), n=1 << 16))
        hz = np.arange(len(spec)) * SOUNDED_SR / (1 << 16)
        use = (hz >= 55.0) & (hz <= 2000.0)
        pitch = np.round(69 + 12 * np.log2(hz[use] / 440.0) - getattr(material, "cents", 0) / 100).astype(int) % 12
        cache[song_bar] = np.bincount(pitch, weights=spec[use], minlength=12)
    return cache[song_bar]


def _instruments_play(material, song_bar: int, cache: dict) -> bool:
    """Whether the song's instruments (melody and bass) are there in ``song_bar``: within ``HUSHED_DB`` of their usual bar. A
    chord read from less names anything."""
    if "usual" not in cache:
        x = _song_audio(material, ("melody", "bass"), 1, material.bars + 1)
        n = len(x) / material.bars if len(x) else 0
        db = np.array([_db(float(np.mean(np.square(x[int(k * n):int((k + 1) * n)], dtype=np.float64)))) for k in range(material.bars)] if n else [])
        cache["bar db"], cache["usual"] = db, float(np.median(db[db > -60.0])) if (db > -60.0).any() else None
    return cache["usual"] is not None and bool(cache["bar db"][song_bar - 1] >= cache["usual"] - HUSHED_DB)


def _the_songs_own(score: dict, material, bar: float, pc: int, cache: dict) -> bool:
    """Whether a note of pitch class ``pc`` at remix ``bar`` is the song's own there: the chord read at the song bar under it
    holds it, the song's instruments play in that bar, and the note is there in what the song sounds."""
    if (chord := style_rules._song_chord(score, material, bar)) is None or pc not in chord[1]:
        return False
    if (place := _song_place(score, bar)) is None or not 1 <= place[0] < material.bars + 1:
        return False
    at, moved = place
    number = int(at + 1e-6)
    if not _instruments_play(material, number, cache):
        return False
    heard = _sounded(material, number, cache)
    return bool(heard[(pc - moved) % 12] >= THERE_SHARE * heard.sum() > 0)


def key_pcs(material, move: float = 0, signature=render_parts.signature) -> set | None:
    """The pitch classes of the song's key moved ``move`` semitones (a minor key with its raised seventh); None for a maqam
    or where no key is read. The notes here and the draft's chords are held against these."""
    if getattr(material, "maqam", None) or (sig := signature(getattr(material, "key", None))) is None:
        return None
    return {(sig + move + s) % 12 for s in (*MAJOR_STEPS, *([8] if "min" in material.key.lower() else []))}


def key_reading(score: dict, material, studio=None, move: float | None = None) -> dict | None:
    """The one reading of the new pitched notes against the song's key, for the delivery and the score check alike; None where
    the key is not read or the song is in a maqam. ``studio``: the delivery's (left out, the renderer's own); ``move``: how far
    the singer is moved (left out, read from the takes).

    ``{"share", "count", "bad": [(first bar, last bar, [tracks])], "ok"}``. A note is in when it lies in the song's key moved as
    the singer is, or is the song's own there (``_the_songs_own``). ``share``: of the new notes' time, as the delivery always
    read it. ``bad``: where for more than ``1 - NOTES_IN_KEY`` of ``KEY_WINDOW_BARS`` bars that much of what sounds is out."""
    from .delivery import NOTES_IN_KEY          # the limit the delivery refuses by

    signature = studio.signature if studio else render_parts.signature
    if key_pcs(material, 0, signature) is None:
        return None
    notes_of = studio.notes_of if studio else render_parts.notes_of
    sounds = studio.sounds() if studio else sound_registry.sounds()
    clock = (studio.clock if studio else render_parts.Clock)(float(score["bpm"]), material.rate)
    if move is None:
        moves = sorted({p.get("pitch", 0) for t in score["tracks"] if t.get("part") in VOICE_PARTS for p in t.get("play") or []
                        if "take" in p}, key=abs)
        move = moves[0] if moves else 0
    scale = key_pcs(material, move, signature)
    bar_s, cache, notes = 240.0 / float(score["bpm"]), {}, []
    for track in score["tracks"]:
        sound = sounds.get(track.get("sound"))
        if sound is None or sound.kind == "drum":
            continue
        for n in notes_of(track, sound, score, material, clock, tuned=False):
            start = n.start / material.rate
            whole = abs(n.pitch - round(n.pitch)) < 0.25
            middle = 1 + (start + n.length / 2) / bar_s           # where it sounds: a loop often starts a little before the bar line
            inside = whole and (round(n.pitch) % 12 in scale or _the_songs_own(score, material, middle, round(n.pitch) % 12, cache))
            notes.append((start, start + n.length, inside, track["name"]))
    total = sum(b - a for a, b, _, _ in notes)
    share = sum(b - a for a, b, inside, _ in notes if inside) / total if total else 1.0

    edges = np.unique([x for a, b, _, _ in notes for x in (a, b)]) if notes else np.zeros(0)
    sounding, out = (np.zeros(max(len(edges) - 1, 0)) for _ in range(2))
    for a, b, inside, _ in notes:
        i, j = np.searchsorted(edges, (a, b))
        sounding[i:j] += 1
        out[i:j] += not inside
    foreign = [(float(edges[i]), float(edges[i + 1])) for i in np.flatnonzero(out > (1 - NOTES_IN_KEY) * sounding)]
    bars = int(score["bars"])
    held = np.zeros(bars)                                          # seconds of each bar that are out of key
    for a, b in foreign:
        for k in range(int(a / bar_s), min(int(math.ceil(b / bar_s)), bars)):
            held[k] += max(min(b, (k + 1) * bar_s) - max(a, k * bar_s), 0.0)
    wide = min(KEY_WINDOW_BARS, bars)
    flagged = np.zeros(bars, bool)
    for k in range(bars - wide + 1):
        if held[k:k + wide].sum() > (1 - NOTES_IN_KEY) * wide * bar_s + 1e-6:
            flagged[k:k + wide] = True
    flagged &= held > 1e-3
    if share < NOTES_IN_KEY and not flagged.any():
        flagged = held > 1e-3
    bad, k = [], 0
    while k < bars:
        if not flagged[k]:
            k += 1
            continue
        end = k
        while end + 1 < bars and flagged[end + 1]:
            end += 1
        who = sorted({name for a, b, inside, name in notes if not inside and a < (end + 1) * bar_s - 1e-3 and b > k * bar_s + 1e-3})
        bad.append((k + 1, end + 1, who))
        k = end + 1
    return {"share": share, "count": len(notes), "bad": bad, "ok": bool(share >= NOTES_IN_KEY and not bad)}


def _notes_in_key(r: _Remix) -> Line:
    """``key_reading`` as a line: what it refuses, the delivery refuses."""
    name = "notes_in_key"
    got = key_reading(r.score, r.material)
    if got is None:
        return Line(name, MISSING, None, "The song's key is not read, or it is in a maqam: the new notes are not held against twelve notes.")
    said = f"{got['share']:.0%} of the time of the {got['count']} new notes lies in the song's key"
    how = (f"Measured: every new pitched note the score writes against the song's key, moved as the singer is; a note the song's chord holds and "
           f"its own singer and instruments sound there counts as in. Out is refused where it takes more than {KEY_WINDOW_BARS * 0.15:g} bars' worth "
           f"of any {KEY_WINDOW_BARS}, or drops the whole under the share the delivery asks")
    if got["ok"]:
        return Line(name, OK, None, f"{said}. {how}.")
    where = "; ".join(f"bars {a}-{b} ({', '.join(who)})" for a, b, who in got["bad"][:OTHERS]) + (
        f"; and {len(got['bad']) - OTHERS} more" if len(got["bad"]) > OTHERS else "")
    return Line(name, FAULT, got["bad"][0][0] if got["bad"] else None,
                f"Notes out of the song's key: {said}; {where}. Write them in the key, or on the chords the song sounds there. {how}.")


def _lyrics_kept(r: _Remix) -> Line:
    """The owner's own rule: at least ``forms.LINES_KEPT`` of the song's singing stays (``forms.kept_share``, the one count)."""
    ranges = [tuple(p["take"]) for t in r.score.get("tracks") or [] if t.get("part") in VOICE_PARTS for p in t.get("play") or [] if "take" in p]
    if not ranges:
        return Line("lyrics_kept", MISSING, None, "No take of the singer is written: ``voice_present`` judges that.")
    share = forms.kept_share(r.material, ranges)
    if share is None:
        return Line("lyrics_kept", MISSING, None, "Neither the sung lines nor the words of the song were read.")
    low = forms.LINES_KEPT
    state = FAULT if share < low - 1e-9 else UNSURE if share > KEPT_MUCH else OK
    return Line("lyrics_kept", state, None, f"The remix keeps {share:.0%} of the song's singing (sung seconds, a line that comes back once); at least {low:.0%} "
                "stays" + (f". Over {KEPT_MUCH:.0%}: lines may still be dropped for the new rhythm" if share > KEPT_MUCH else "") + ".")


def _note_share(notes: list, tune, shifts: set) -> float:
    """The share of the written ``notes`` that sit on a note of ``tune``: the same pitch class (moved by one of ``shifts``) within a
    sixteenth of its place, the tune looped and started on any of its bars."""
    long = int(tune.bars) * 16
    theirs = [(((b - 1) * 16 + s - 1) % long, midi(p)) for b, s, _, p, *_ in tune.notes]
    mine = [((b - 1) * 16 + s - 1, midi(p)) for b, s, _, p, *_ in notes]
    best = 0.0
    for bar in range(int(tune.bars)):
        for shift in shifts:
            hit = sum(any(min((at + 16 * bar - q) % long, (q - at - 16 * bar) % long) <= 1 and abs((pitch - other - shift + 6) % 12 - 6) < 0.6
                          for q, other in theirs) for at, pitch in mine)
            best = max(best, hit / max(len(mine), 1))
    return best


def _melody_notes(r: _Remix) -> Line:
    """The owner's own rule: a lead that is said to carry the song's melody plays the song's notes."""
    claimed = [(t, p) for t in r.score.get("tracks") or [] if "sound" in t and r.role(t) == "lead" for p in t.get("play") or []
               if "notes" in p and SAYS_TUNE.search(f"{t.get('why') or ''} {p.get('why') or ''}")]
    if not claimed:
        return Line("melody_notes", OK, None, "No lead with its own written notes says that it carries the song's melody.")
    tunes = [x for x in r.material.tunes.values() if getattr(x, "notes", None)]
    if not tunes:
        return Line("melody_notes", MISSING, None, "No tune of the song was read to compare the written notes with.")
    style = _style(str(r.score.get("style")), r.score.get("variant"))
    least = (getattr(style, "rules", None) or {}).get("bass_line_match", NOTE_MATCH)
    shifts = {0} | {p.get("pitch", 0) for t in r.score.get("tracks") or [] if t.get("part") in VOICE_PARTS for p in t.get("play") or [] if "take" in p}
    got = [(max(_note_share(p["notes"], tune, shifts) for tune in tunes), t, p) for t, p in claimed]
    share, t, p = min(got, key=lambda x: x[0])
    return Line("melody_notes", FAULT if share < least else OK, int(p["from"]) if share < least else None, f"The lead {t['name']!r} says it carries the song's "
                f"melody; {share:.0%} of its written notes are notes of the tune where it stands, at least {least:.0%} wanted (the limit the writing tools "
                "aim at). Read from the score against the sung and the read tune."
                + _also([f"{u['name']!r} at bar {int(q['from'])}, {v:.0%}" for v, u, q in sorted(got, key=lambda x: x[0]) if v < least and q is not p]))


def _singer_level(r: _Remix) -> Line:
    """The singer against the beat: both channels above 500 Hz, over the bars where they sing and the new drums play."""
    voice, drums = r.voice, r.group("new drums", lambda t: "sound" in t and r.role(t) in ("kick", "snare", "hats", "percussion"))
    if voice is None or drums is None:
        return Line("singer_level", MISSING, None, "It needs the singer and new drums among the rendered tracks.")
    frames = []
    for bar in range(int(np.ceil(r.first)), int(r.last + 0.05)):
        sung = r.sung[int(r.seconds(bar) * 100):int(r.seconds(bar + 1) * 100)]
        a, b = r.frame(bar), r.frame(bar + 1)
        if len(sung) and sung.mean() >= SUNG_BAR and np.abs(drums.stereo[a:b]).max(initial=0) > 1e-3:
            frames.append(np.arange(a, min(b, len(voice.stereo))))
    if not frames:
        return Line("singer_level", MISSING, None, "The singer never sings over the new drums.")
    at = np.concatenate(frames)
    over = _db(standards.part_power(voice.stereo[at], r.rate)) - _db(standards.part_power(drums.stereo[at], r.rate))
    return Line("singer_level", UNSURE if over < SINGER_UNDER_DB else OK, None, f"Where they sing over the beat the singer stands {over:+.1f} dB against the new "
                f"drums above {standards.LEAD_OVER_HZ:.0f} Hz ({len(frames)} bars)" + (f", under the {SINGER_UNDER_DB:g} asked" if over < SINGER_UNDER_DB else "")
                + ". Two released remixes, split, read 6.0 and 6.3; one under the lower is the mark, and the other five are not read.")


def _new_hits(r: _Remix) -> np.ndarray:
    """Seconds at which the new kicks and snares strike: the asked instant plus each instrument's own rise."""
    out = []
    for t in r.tracks(lambda t: "sound" in t and r.role(t) in ("kick", "snare")):
        found = r.attack(t)
        own = 0.0 if found is None else float(np.median([np.argmax(x[:80]) - 20 for x in found.values()])) / 1000
        out += [x + own for x in r.drum_hits(t)]
    return np.sort(np.array(out))


def _flam(r: _Remix) -> Line:
    if "drums" in r.material.parts and _no_drums_of_its_own(r):
        return Line("flam", MISSING, None, NO_DRUMS)
    found, new = _leftovers(r, False), _new_hits(r)
    how = "old hits: the hits of the song's drum part in each take where its wave is found, at the delay it is found at; new hits: where the score asks kick and snare"
    if found is None or not len(new):
        return Line("flam", MISSING, None, "It needs the song's drum part and a new kick or snare in the score.")
    flams = []
    for share, under, _, _, p, late, strikes in found:
        if share <= 0.01 or under <= -32:
            continue
        for at in strikes + r.seconds(p["at"]) + late:
            near = float(np.abs(new - at).min())
            if 0.012 < near < 0.06:
                flams.append((r.bar_at(at), near))
    if not flams:
        return Line("flam", OK, None, f"No leftover old hit stands just beside a new one ({how}). A LEAD: only what the leftover reading finds is looked at.")
    return Line("flam", FAULT if len(flams) >= 8 else UNSURE, flams[0][0], f"{len(flams)} old hits stand 12 to 60 ms beside a new one, the first in bar {flams[0][0]} "
                f"(typical gap {1000 * float(np.median([g for _, g in flams])):.0f} ms): heard as a flam. A LEAD. {how}." + _all_bars(b for b, _ in flams))


# ---------------------------------------------------------------- time

def _attack(x: np.ndarray, rate: int) -> np.ndarray:
    """How fast the level rises, 1000 values a second."""
    env = np.sqrt(np.maximum(uniform_filter1d(np.asarray(x, np.float64) ** 2, max(int(0.01 * rate), 1)), 0))
    at = (np.arange(int(len(x) / rate * 1000)) * rate / 1000).astype(int)
    level = np.log(env[at] + 1e-3)
    return np.maximum(np.diff(level, prepend=level[:1]), 0)


def _song_lean(r: _Remix, a: float, b: float) -> float:
    """Seconds the song's own drums stand beside its grid from song bar ``a`` to ``b`` (negative: early); 0 where they do not say."""
    if "drums" not in r.material.parts:
        return 0.0
    first = max(min(int(a), r.material.bars - 3), 1)
    x = _mono(r.take("drums", first, min(max(int(np.ceil(b)), first + 4), r.material.bars + 1), r.material.bpm))
    rise = _rise_ms(x, r.rate)
    if not len(rise) or rise.max() <= 0:
        return 0.0
    step = 15000.0 / r.material.bpm                                                                      # ms of a sixteenth
    # ms; the rise is read over 3 ms. One blow a sixteenth at most: a sound's second rise is not another hit
    at = find_peaks(rise, height=0.3 * np.percentile(rise[rise > 0], 99), distance=int(0.75 * step))[0] - 1.5
    away = (at + step / 2) % step - step / 2
    if len(away) < 8 or np.median(np.abs(away - np.median(away))) > 8:
        return 0.0
    return float(np.median(away)) / 1000


def _voice_time(r: _Remix) -> Line:
    how = ("the rise of the level of the rendered voice laid over the song's own voice put by the score's numbers, 2 bars at a time; it cannot see a bar line "
           "that is wrong in the song folder itself")
    takes = [(t, p) for t, p in r.takes if t["part"] in VOICE_PARTS]
    if not takes or r.voice is None:
        return Line("voice_time", MISSING, None, "No voice take was rendered.")
    off, lags, starts = [], [], {}
    for t, p in takes:
        (a, _), stretch = p["take"], p.get("stretch", 1)
        places = (p["at"] - a * stretch) * 16
        miss = (places - round(places)) * r.bar_s / 16
        if abs(miss) > OFF_GRID_S:
            lean = _song_lean(r, a, p["take"][1]) * r.material.bpm * stretch / r.bpm           # what the recording itself is out, here
            if abs(miss + lean) > OFF_GRID_S:                                                  # a move that makes up for it is wanted
                off.append((int(p["at"]), miss))
        elif stretch == 1 and round(places) % 16 and p["take"][1] - a >= 1:     # a stutter is meant to fall off the bar lines
            starts[int(p["at"])] = (round(places) % 16) / 4
        want = r.taken(t["part"], p)
        got = r.take_slice(_mono(r.audio(t["name"])), p, len(want))
        wa, ga = _attack(want, r.rate), _attack(got, r.rate)
        block = int(2000 * r.bar_s)
        for k in range(0, len(wa), block):
            w, g = wa[k:k + block], ga[k:k + block]
            if len(w) < block // 2 or np.sqrt(np.mean(want[int(k * r.rate / 1000):int((k + len(w)) * r.rate / 1000)] ** 2)) < 1e-3:
                continue
            reach = np.arange(-120, 121)
            fit = np.array([float(w[max(-m, 0):len(w) - max(m, 0)] @ g[max(m, 0):len(g) - max(-m, 0)]) for m in reach])
            like = fit.max() / (np.linalg.norm(w) * np.linalg.norm(g) + 1e-12)
            if like > 0.3:
                lags.append((int(p["at"] + k / 1000 / r.bar_s), float(reach[int(np.argmax(fit))]), int(p["at"])))
    if off:
        bar, miss = max(off, key=lambda x: abs(x[1]))
        return Line("voice_time", _over(abs(miss) * 1000, 1000 * OFF_GRID_S, 30), bar, f"The voice take at bar {bar} is put {1000 * miss:+.0f} ms off the sixteenths of the new grid, by "
                    "the score's own numbers" + (": meant so, against a recording that leans there? Listen" if abs(miss) <= 0.030 else "") + "."
                    + _also([f"bar {b} {1000 * m:+.0f} ms" for b, m in off if b != bar]))
    if not lags:
        return Line("voice_time", MISSING, None, f"The rendered voice could not be laid over the song's voice ({how}).")
    bar, worst, _ = max(lags, key=lambda x: abs(x[1]))
    lags_bar = bar
    spread = max(max(v) - min(v) for v in ([g for _, g, at in lags if at == one] for one in {at for _, _, at in lags}))
    state = _over(max(abs(worst), spread), 15, 30)
    told = f"The voice is within {abs(worst):.0f} ms of its place" if state == OK else (
        f"The voice is {worst:+.0f} ms from its place in bar {bar}" + (f" and drifts by {spread:.0f} ms inside one take" if spread > 1000 * OFF_GRID_S else ""))
    if state == OK and starts:
        bar, beat = next(iter(starts.items()))
        state = UNSURE
        told += f"; but the take at bar {bar} has the song's bar lines {beat:g} beats after the remix's: meant so?"
    return Line("voice_time", state, bar if state != OK else None, f"{told}. Over 30 ms is a fault, over 15 ms worth a look (two hits that far apart start to be heard "
                f"as two). {how}." + (_also([f"bar {b} {g:+.0f} ms" for b, g in {b: g for b, g, _ in sorted(lags, key=lambda x: abs(x[1]))}.items()
                                            if abs(g) > 15 and b != lags_bar]) if state != OK else "")
                + (_also([f"bar {b}: its bar lines {v:g} beats off" for b, v in starts.items() if b != bar]) if state != OK else ""))


def _rise_ms(x: np.ndarray, rate: int) -> np.ndarray:
    """How fast the level rises, 1000 values a second."""
    env = np.sqrt(np.maximum(uniform_filter1d(np.asarray(x, np.float64) ** 2, max(int(0.003 * rate), 1)), 0))
    at = (np.arange(int(len(x) * 1000 / rate)) * rate / 1000).astype(int)
    level = env[at]
    return np.maximum(level - np.concatenate((np.zeros(3), level[:-3])), 0)


def _drums_time(r: _Remix) -> Line:
    how = ("the rise of each drum track laid over the rise of the same hits played by the instrument alone, so a sound's own slow or double attack is not "
           "read as lateness (a sound that is not in the registry is read at the instant itself)")
    told, states, worst_bar = [], [], None
    for t in r.tracks(lambda t: "sound" in t and r.role(t) in ("kick", "snare", "hats", "percussion")):
        found = r.lateness(t)
        if len(found) < 4:
            continue
        at, away = np.array([f[0] for f in found]), np.array([f[1] for f in found])
        middle = float(np.median(away))
        drift = float(np.polyfit(at, away, 1)[0] * (at[-1] - at[0])) if at[-1] > at[0] else 0.0
        loose = float(np.mean(np.abs(away - middle) > 0.025))
        state = FAULT if abs(middle) > 0.015 or abs(drift) > 0.025 else UNSURE if abs(middle) > 0.008 or loose > 0.2 else OK
        if t.get("groove") and state == FAULT:
            state = UNSURE                  # a groove template moves hits on purpose
        states.append(state)
        if state != OK:
            bad = int(np.argmax(np.abs(away)))
            worst_bar = worst_bar or r.bar_at(at[bad])
            told.append(f"{t['name']} typically {1000 * middle:+.0f} ms, drifting {1000 * drift:+.0f} ms, {100 * loose:.0f} % of hits over 25 ms loose")
    if not states:
        return Line("drums_time", MISSING, None, "No drum track could be read.")
    state = FAULT if FAULT in states else UNSURE if UNSURE in states else OK
    return Line("drums_time", state, worst_bar, (f"Drums beside the grid: {'; '.join(told)}" if told else f"The hits of {len(states)} drum tracks are on the grid, "
                "each within 8 ms of its place on the whole") + f". Measured: {how}.")


# ---------------------------------------------------------------- pitch

def _new_pitched(r: _Remix, t: dict) -> bool:
    return "sound" in t and not t["sound"].startswith("chop.") and r.role(t) in PITCHED


def _tuning_of(x: np.ndarray, rate: int) -> tuple[float, float] | None:
    """``(cents from A 440, share of the tones within 15 cents of it)``."""
    size = 8192 if rate <= 24000 else 16384
    spec = _power(x, size, size // 2)
    level = spec.sum(axis=1)
    bins = np.zeros(100)
    for column in spec[level > np.percentile(level, 95) * 0.02 if level.max() > 0 else level > 0]:
        midi, mag = _peaks(column, rate / size, 100, 1000, 20)
        np.add.at(bins, np.round(midi * 100).astype(int) % 100, mag)
    if bins.sum() <= 0:
        return None
    smooth = gaussian_filter1d(bins, 4, mode="wrap")
    mode = int(np.argmax(smooth))
    near = float(bins[np.arange(mode - 15, mode + 16) % 100].sum() / bins.sum())
    return float((mode + 50) % 100 - 50), near


def _tuning(r: _Remix) -> Line:
    new, voice = r.group("new", lambda t: _new_pitched(r, t)), r.voice
    if new is None or voice is None:
        return Line("tuning", MISSING, None, "It needs the voice and a new pitched instrument among the rendered tracks.")
    a, b = _tuning_of(voice.mono, r.rate), _tuning_of(new.mono, r.rate)
    if a is None or b is None or min(a[1], b[1]) < 0.3:
        return Line("tuning", MISSING, None, "No clear tuning could be read from the voice or the instruments (sliding or noisy tones).")
    d = (b[0] - a[0] + 50) % 100 - 50
    said = r.score.get("cents", 0)
    return Line("tuning", _over(abs(d), 12, 25), None, f"The new instruments sit {d:+.0f} cents from the singer ({b[0]:+.0f} against {a[0]:+.0f} from A 440; the score "
                f"says {said:+g}). Over 25 cents is a fault, over 12 worth a look (commonly heard as out of tune from 20 to 30). Read from the spectral peaks; "
                "a singer who slides much reads loosely.")


def _pitch_clash(r: _Remix) -> Line:
    how = ("where the voice holds a note for 0.2 s or more, a tone of a new instrument 35 to 135 cents from it, with none on the note itself, rubs; a natural "
           "third under a neutral one is 50 cents and counts. Passing notes sung against a chord count too")
    tracks = [t for t in r.tracks(lambda t: _new_pitched(r, t)) if r.audio(t["name"]) is not None]
    if not tracks or r.voice is None:
        return Line("pitch_clash", MISSING, None, "It needs the voice and a new pitched instrument among the rendered tracks.")
    down = 2 if r.rate > 24000 else 1
    rate = r.rate // down
    voice = resample_poly(r.voice.mono, 1, down) if down > 1 else r.voice.mono
    hop, size = 512, 1024
    centre = (size + int(rate / 70)) // 2
    count = max((len(voice) - size - int(rate / 70)) // hop + 1, 0)
    level = np.array([np.sqrt(np.mean(voice[k * hop:k * hop + size] ** 2)) for k in range(count)])
    loud = level > max(10 ** (-45 / 20), 0.1 * np.percentile(level, 95) if count else 1.0)
    midi, doubt = _yin(voice, rate, size, hop, wanted=loud)
    sure = (doubt < 0.15) & loud
    held = np.zeros(len(midi), bool)
    span = max(int(0.2 * rate / hop), 4)
    for k in range(len(midi) - span + 1):
        part = midi[k:k + span]
        if sure[k:k + span].all() and np.ptp(part) < 0.6:
            held[k:k + span] = True
    if held.sum() < 20:
        return Line("pitch_clash", MISSING, None, "The voice holds too few clear notes to compare.")
    tones = {}
    for t in tracks:
        x = _mono(r.audio(t["name"]))
        x = resample_poly(x, 1, down) if down > 1 else x
        spec = _power(x, 4096, hop)
        level = spec.sum(axis=1)
        floor = level.max() * 1e-3
        found = {}
        for k in np.flatnonzero(held):
            col = min((k * hop + centre) // hop, len(spec) - 1)
            if level[col] > floor:
                found[k] = _fundamentals(*_peaks(spec[col], rate / 4096, 50, 1100, 18))
        tones[t["name"]] = found
    compared, rubbed, blame = [], [], {}
    for k in np.flatnonzero(held):
        there = {name: np.array(found[k]) for name, found in tones.items() if found.get(k)}
        if not there:
            continue
        compared.append(k)
        apart = {name: _apart(midi[k], v) for name, v in there.items()}
        if any((a < 0.35).any() for a in apart.values()):
            continue
        bad = [name for name, a in apart.items() if ((a >= 0.35) & (a <= 1.35)).any()]
        if bad:
            rubbed.append(k)
            for name in bad:
                blame[name] = blame.get(name, 0) + 1
    if len(compared) < 20:
        return Line("pitch_clash", MISSING, None, "The voice and the new instruments hardly sound at the same time.")
    share = len(rubbed) / len(compared)
    state = _over(share, 0.25, 0.35)
    if state == OK:
        return Line("pitch_clash", OK, None, f"The new instruments rub against {100 * share:.0f} % of the voice's held notes; over 25 % is worth a look. {how}.")
    bars = [r.bar_at((k * hop + centre) / rate) for k in rubbed]
    worst = max(set(bars), key=bars.count)
    who = max(blame, key=blame.get)
    return Line("pitch_clash", state, worst, f"The new instruments rub against {100 * share:.0f} % of the voice's held notes, most in bar {worst}, most often the "
                f"track {who!r}; over 35 % is a fault. {how}." + _all_bars(bars)
                + _also([f"the track {n!r} rubs too" for n, _ in sorted(blame.items(), key=lambda x: -x[1]) if n != who]))


# ---------------------------------------------------------------- mix

def _give_way(x: np.ndarray, voice: np.ndarray, role: str, made: dict) -> np.ndarray:
    """``x`` as the desk leaves it while the voice sings: it makes that room after the tracks (``render_mix.Room``), so it is
    played here again with the renderer's own tool. Unchanged while there is no renderer."""
    try:
        from .render_mix import ROOM, Room
    except ImportError:
        return x
    setting = next((s for listens, s, who in ROOM if listens == "voice" and role in who), None)
    if setting is None:
        return x
    if setting not in made:
        made[setting] = Room(None, setting)
        made[setting].listen(voice)
    out = x.copy()
    made[setting].give_way(out, 0)
    return out


def _over_voice(r: _Remix) -> _Audio | None:
    """Lead and chords as they stand beside the voice in the mix."""
    total = None                                  # one at a time: a list of them all took 1.7 GB more on store song 66
    for t in r.tracks(lambda t: (_new_pitched(r, t) and r.role(t) != "bass") or t.get("part") in ("music", "melody")):
        if (x := r.audio(t["name"])) is None:
            continue
        if r.desk_room(t, "voice"):
            x = _give_way(x, r.voice.stereo, r.role(t), r._rooms)
        total = np.array(x, np.float32) if total is None else np.add(total, x, out=total)
    return None if total is None else _Audio(total, r.rate)


def _voice_masked(r: _Remix) -> Line:
    if r.voice is None:
        return Line("voice_masked", MISSING, None, "The voice tracks were not rendered.")
    others = _over_voice(r)
    if others is None:
        return Line("voice_masked", OK, None, "Nothing pitched plays beside the voice, so nothing covers it.")
    voice, over = r.voice.over(300, 4000), others.over(300, 4000)
    at = (np.arange(len(voice)) * r.voice.HOP / r.rate * 100).astype(int)
    sung = r.sung[np.minimum(at, len(r.sung) - 1)]
    bars = {}
    for k in np.flatnonzero(sung):
        row = bars.setdefault(r.bar_at(k * r.voice.HOP / r.rate), [0.0, 0.0, 0])
        row[0], row[1], row[2] = row[0] + voice[k], row[1] + over[k], row[2] + 1
    ratios = {b: _db(v) - _db(o) for b, (v, o, n) in bars.items() if n > 0.25 * r.bar_s * r.rate / r.voice.HOP}
    if not ratios:
        return Line("voice_masked", MISSING, None, "No bar with enough singing was found.")
    covered = [b for b, x in ratios.items() if x < -3]
    share = len(covered) / len(ratios)
    worst = min(ratios, key=ratios.get)
    return Line("voice_masked", _over(share, 0.1, 0.3), worst if covered else None, f"Between 300 and 4000 Hz, where words are understood, lead and chords are more "
                f"than 3 dB over the voice in {len(covered)} of {len(ratios)} sung bars" + (f", most in bar {worst} ({-ratios[worst]:.0f} dB over)" if covered else "")
                + ". Measured on the tracks, with the room the desk says it makes for the voice, before the buses and the master; it does not know which of the two the ear follows."
                + _all_bars(covered))


def _kick_bass(r: _Remix) -> Line:
    kick = r.group("kick", lambda t: "sound" in t and r.role(t) == "kick")
    bass = r.group("bass", lambda t: r.role(t) == "bass" or t.get("part") == "bass")
    if kick is None or bass is None:
        return Line("kick_bass", MISSING, None, "It needs a kick and a bass among the rendered tracks.")
    (k, down), (b, _) = _low_end(kick.mono, 150, r.rate), _low_end(bass.mono, 150, r.rate)
    rate = r.rate / down
    times = [t for tr in r.tracks(lambda t: "sound" in t and r.role(t) == "kick") for t in r.drum_hits(tr)]
    quiet = 0.1 * np.sqrt(np.percentile(b ** 2, 98))
    rows = []
    for t in times:
        i = int(t * rate)
        a, c = k[i:i + int(0.08 * rate)], b[i:i + int(0.08 * rate)]
        bar = b[r.frame(r.bar_at(t)) // down:r.frame(r.bar_at(t) + 1) // down]
        if len(a) and len(bar) and np.sqrt(np.mean(bar ** 2)) > quiet:
            rows.append((r.bar_at(t), _db(float(np.mean(c ** 2))) - _db(float(np.mean(a ** 2)))))
    if not rows:
        return Line("kick_bass", OK, None, "No kick falls in a bar where the bass plays.")
    fights = [bar for bar, d in rows if d > 0]
    share = len(fights) / len(rows)
    return Line("kick_bass", UNSURE if share > 0.5 else OK, fights[0] if fights else None, f"In the first 80 ms of {100 * share:.0f} % of the kicks the bass is louder "
                "than the kick under 150 Hz" + (f", first in bar {fights[0]}" if fights else "") + ". A duck or a bass off the beat keeps them apart. A LEAD, never a "
                "fault: on records too a long 808 often stands over the kick on purpose." + _all_bars(fights))


NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def _kick_pitch(r: _Remix, kick: _Audio, times: list[float]) -> float | None:
    """MIDI pitch of the kick's body, 40 to 240 ms in: after the click and the fall of pitch."""
    low, down = _low_end(kick.mono, 200.0, r.rate)
    rate = r.rate / down
    size = int(0.2 * rate)
    parts = [low[int((t + 0.04) * rate):int((t + 0.04) * rate) + size] for t in times[:64]]
    power = sum(np.abs(np.fft.rfft(x * np.hanning(size), 8192)) ** 2 for x in parts if len(x) == size)
    if np.ndim(power) == 0 or power.max() <= 0:
        return None
    found, strength = _peaks(power, rate / 8192, 30, 130, 10)
    return float(found[int(np.argmax(strength))]) if len(found) else None


def _kick_chord(r: _Remix) -> str | None:
    """The home chord as the kick chooser reads it (``kick_choice.home``): of the song's own chords where the remix keeps the song's
    key, else the key. None when neither is named."""
    songs = getattr(r.material, "chords", None) if str(r.score.get("key")) == str(getattr(r.material, "key", None)) else None
    name = kick_choice.home(songs or []) or str(r.score.get("key") or "")
    try:
        kick_choice._chord(name)
    except ValueError:
        return None
    return name


def _half_tone(r: _Remix, times: list[float], hz: float) -> tuple[int, int]:
    """``(kicks with a bass note a half tone from the kick's note sounding under them, kicks with any bass note under them)``."""
    kick = int(round(12 * np.log2(hz / 440) + 69))
    start, notes = r.seconds(1), []
    for t in r.tracks(lambda t: "sound" in t and r.role(t) == "bass"):
        notes += [(start + n.start / r.rate, start + n.start / r.rate + n.length, int(round(n.pitch))) for n in r.notes(t, every=True) if n.pitch]
    under = [[p for a, b, p in notes if a <= t + 0.03 and b >= t + 0.03] for t in times]
    return sum(any((p - kick) % 12 in (1, 11) for p in ps) for ps in under), sum(bool(ps) for ps in under)


def _kick_sound(r: _Remix) -> Line:
    """One kick hit measured as the kick chooser measures it (``kick_choice``, the same limits, so tool and check agree); its note
    is judged by the chooser's own rule (``judge_note``)."""
    kick = r.group("kick", lambda t: "sound" in t and r.role(t) == "kick")
    times = [t for tr in r.tracks(lambda t: "sound" in t and r.role(t) == "kick") for t in r.drum_hits(tr)]
    times = sorted(set(np.round(times, 4).tolist()))
    if kick is None or not times:
        return Line("kick_sound", MISSING, None, "No kick of the remix's own was rendered (the song's own drums are not judged here).")
    ends = times[1:] + [len(kick.mono) / r.rate]
    hits = [(a, b) for a, b in zip(times, ends) if b - a >= 0.2]                       # a hit the next one does not cut short
    slices = [kick.mono[max(int((a - 0.005) * r.rate), 0):int((min(b, a + r.beat_s) - 0.005) * r.rate)] for a, b in hits[:: max(len(hits) // 12, 1)]]
    got = [kick_choice.measure(x, r.rate, r.bpm) for x in slices]
    curves = [kick_choice.body_curve(x, r.rate) for x in slices]                              # one reading: the chooser's
    if not got:
        return Line("kick_sound", MISSING, None, "No kick hit stands alone long enough to be measured.")
    m = {k: float(np.median([g[k] for g in got])) for k in got[0]}
    wrong, doubts = [], []
    style = kick_choice.KIT.get(str(r.score.get("style")), str(r.score.get("style")))
    chord = _kick_chord(r)
    if chord and m["hz"] > 0:
        off, look = kick_choice.judge_note(m["hz"], chord, (), style)
        wrong += [off] if off else []
        doubts += [look] if look else []
        clash, with_bass = _half_tone(r, times, m["hz"])
        if clash:
            doubts.append(f"the bass sounds half a tone from it under {clash} of the {with_bass} kicks with a bass note")
    body = {ms: float(np.median(v)) if (v := [c[ms] for c in curves if c.get(ms) is not None]) else None for ms in (curves[0] if curves else ())}
    _, thin = kick_choice.judge_body(body, str(r.score.get("style")))                          # there is no fault in it
    if thin:            # what to write on the track, measured on that kick
        cure = next((c for x in r.tracks(lambda x: "sound" in x and r.role(x) == "kick")
                     if (c := kick_choice.body_cure(x["sound"], x.get("values"), r.bpm))), None)
        doubts.append(f"{thin}; {cure}" if cure else thin)
    later = ", ".join(f"{-v:.0f} dB at {ms} ms" for ms, v in body.items() if v is not None)
    least = kick_choice.MIN_CLICK_DB.get(style, -31.0)
    if m["click_db"] < least - 3:
        wrong.append(f"it has no click to be heard: 2 to 6 kHz is {m['click_db']:.0f} dB of its power, {least:.0f} is the least")
    elif m["click_db"] < least:
        doubts.append(f"its click is weak ({m['click_db']:.0f} dB at 2 to 6 kHz, {least:.0f} wanted)")
    if m["body_db"] < kick_choice.BODY_DB:
        doubts.append(f"it has no body: {-m['body_db']:.0f} dB down 100 ms after the strike")
    if m["next_db"] > kick_choice.NEXT_DB:
        doubts.append(f"it still rings at the next beat ({-m['next_db']:.0f} dB down), so the beats run together")
    state = FAULT if wrong else UNSURE if doubts else OK
    return Line("kick_sound", state, r.bar_at(times[0]) if state != OK else None, (f"The kick: {'; '.join(wrong + doubts)}" if wrong or doubts else
                f"The kick has a click, a body and a note of {chord} (body at {m['hz']:.0f} Hz, click {m['click_db']:.0f} dB, {-m['body_db']:.0f} dB down after "
                f"100 ms)") + ". Measured on the kick tracks alone, as the kick chooser does: the strongest low partial, 2 to 6 kHz against the whole hit, the level "
                "under 200 Hz 100 ms in and before the next beat. Only the click limit comes from a released kick; the rest are our own."
                + (f" Its low end under its loudest: {later} (two released club kicks read 2 to 4 dB down at 100 ms)." if later else ""))


def _kick_key(r: _Remix) -> Line:
    kick = r.group("kick", lambda t: "sound" in t and r.role(t) == "kick")
    times = [t for tr in r.tracks(lambda t: "sound" in t and r.role(t) == "kick") for t in r.drum_hits(tr)]
    found = _kick_chord(r)
    if found is None:
        return Line("kick_key", MISSING, None, "The score names no key to hold the kick against.")
    if kick is None or not times:
        return Line("kick_key", MISSING, None, "No kick was rendered.")
    body = _kick_pitch(r, kick, times)
    if body is None:
        return Line("kick_key", MISSING, None, "The kick has no body to read a pitch from.")
    hz = 440 * 2 ** ((body - 69) / 12)
    said = [x for x in kick_choice.judge_note(hz, found, (), kick_choice.KIT.get(str(r.score.get("style")), str(r.score.get("style")))) if x]
    name = f"{NOTE_NAMES[int(round(body)) % 12]}{int(round(body)) // 12 - 1}"
    return Line("kick_key", UNSURE if said else OK, None, f"The body of the kick sounds at {name} ({hz:.0f} Hz), held against {found}"
                + (f": {'; '.join(said)}" if said else "") + ". A LEAD, never a fault: a released kick keeps one note through the chords, may sit clear of them, "
                "and a short kick has little pitch.")


def _kick_phase(r: _Remix) -> Line:
    kick = r.group("kick", lambda t: "sound" in t and r.role(t) == "kick")
    bass = r.group("bass", lambda t: r.role(t) == "bass" or t.get("part") == "bass")
    if kick is None or bass is None:
        return Line("kick_phase", MISSING, None, "It needs a kick and a bass among the rendered tracks.")
    (k, down), (b, _) = _low_end(kick.mono, 150, r.rate), _low_end(bass.mono, 150, r.rate)
    rate = r.rate / down
    rows = []
    for t in (t for tr in r.tracks(lambda t: "sound" in t and r.role(t) == "kick") for t in r.drum_hits(tr)):
        x, y = k[int(t * rate):int((t + 0.1) * rate)], b[int(t * rate):int((t + 0.1) * rate)]
        apart = float(np.sum(x ** 2) + np.sum(y ** 2))
        if len(x) and np.sum(y ** 2) > 0.1 * np.sum(x ** 2):                      # only where both sound
            rows.append((r.bar_at(t), 10 * np.log10((np.sum((x + y) ** 2) + 1e-12) / (apart + 1e-12))))
    if not rows:
        return Line("kick_phase", OK, None, "Bass and kick hardly sound at the same moment, so neither can cancel the other.")
    lost = [bar for bar, d in rows if d < -3]
    share = len(lost) / len(rows)
    return Line("kick_phase", UNSURE if share > 0.3 else OK, lost[0] if lost else None, f"Where bass and kick sound together under 150 Hz, their sum loses 3 dB "
                f"or more against the two apart in {100 * share:.0f} % of {len(rows)} kicks" + (f", first in bar {lost[0]}" if lost else "")
                + ". A LEAD: turning the bass over or moving it a few ms gets the weight back." + _all_bars(lost))


def _phone(r: _Remix) -> Line:
    """What a phone keeps: one channel, nothing under 200 Hz."""
    band = butter(4, 200, "highpass", fs=r.rate, output="sos")
    mix = sosfilt(band, r.mix.mono)
    gone, read = [], []
    for name, wanted in (("kick", lambda t: "sound" in t and r.role(t) == "kick"), ("bass", lambda t: r.role(t) == "bass" or t.get("part") == "bass")):
        part = r.group(name, wanted)
        if part is None or np.abs(part.mono).max() < 1e-4:
            continue
        small = sosfilt(band, part.mono)
        n = r.rate // 20
        whole, kept = _rms_frames(part.mono, n), _rms_frames(small, n)
        on = whole > 0.5 * np.percentile(whole, 95)                  # where it sounds
        if not on.any():
            continue
        under = _db(float(np.mean(kept[on] ** 2))) - _db(float(np.mean(_rms_frames(mix, n)[: len(on)][on] ** 2)))
        read.append(f"the {name} is {under:.0f} dB against the rest")
        if under < -24:
            gone.append(name)
    if not read:
        return Line("phone", MISSING, None, "It needs a kick or a bass among the rendered tracks.")
    return Line("phone", UNSURE if gone else OK, None, f"On a phone speaker (mono, above 200 Hz) {' and '.join(read)}" + (f": the {' and the '.join(gone)} all but "
                "vanish; harmonics or a click above 200 Hz would carry it" if gone else "") + ". A LEAD, never a fault.")


def _singer_key(r: _Remix) -> Line:
    """``score.singer_key``, the same reading ``score.check`` refuses a score with before anything is made."""
    if not any("take" in p for t in r.tracks(lambda t: t.get("part") in VOICE_PARTS) for p in t.get("play") or []):
        return Line("singer_key", MISSING, None, "The score writes no take of the singer.")
    wrong, bar = singer_key(r.score, r.material.key)
    return Line("singer_key", FAULT if wrong else OK, bar,
                ("; ".join(wrong) if wrong else "The singer and the new instruments are in one key") + ". Read from the score; maqam songs are not treated apart.")


def _lead_share(r: _Remix) -> Line:
    """Who leads each drop: the louder of the lead tracks (``standards.lead_role``) and the singer; it stands over the drums, and no
    part is louder."""
    drops = [x for x in r.sections if x["kind"] == "drop"]
    if not drops:
        return Line("lead_share", MISSING, None, "No drop was rendered.")

    def group(t: dict) -> str:
        if t.get("part") in VOICE_PARTS:
            return "voice"
        role = standards.lead_role(t, r.role(t))
        if role == "lead":
            return "lead"
        return "drums" if role in ("kick", "snare", "hats", "percussion") or t.get("part") == "drums" else "bass" if role == "bass" or t.get("part") == "bass" else "rest"
    row = standards.standard("lead_over_drums")
    wrong, doubt, told = [], [], []
    spans = [(r.frame(x["from"]), r.frame(x["to"])) for x in drops]
    held: list[dict] = [{} for _ in drops]
    for t in r.score.get("tracks") or []:                 # every track read once, whatever the number of drops
        if (audio := r.audio(t["name"])) is not None:
            for sums, (a, b) in zip(held, spans):
                sums[group(t)] = sums.get(group(t), 0) + np.asarray(audio[a:b], np.float32)
    for x, sums in zip(drops, held):
        power = {k: standards.part_power(v, r.rate) for k, v in sums.items()}
        marked = [k for k in ("lead", "voice") if power.get(k, 0) > 1e-9]                # never a pad or a chord sound
        if not marked:
            doubt.append((x, f"{x['name']}: nothing leads it, neither a lead nor the singer"))
            continue
        who = max(marked, key=power.get)                              # a drop the singer leads counts the singer
        whose = {"lead": "the lead", "voice": "the singer"}[who]
        # the desk's own reading (``standards.lead_share``): bar by bar, only where the singer or the lead sounds; a part that
        # leads nothing is read the same way against the same drums, each where it sounds
        drums = sums.get("drums")
        over = None if drums is None else standards.lead_share(sums.get("voice"), sums.get("lead"), drums, r.rate, r.bar_s)
        others = {k: v for k in power if k not in (who, "drums") and drums is not None
                  and (v := standards.lead_share(None, sums[k], drums, r.rate, r.bar_s)) is not None}
        rival = max(others, key=others.get, default=None) if over is not None else max((k for k in power if k != who), key=power.get, default=None)
        told.append(f"{x['name']}: {whose} " + ("without drums" if over is None else f"{over:+.0f} dB over the drums"))
        if over is not None and over < row["low"] - 0.05:
            wrong.append((x, f"{x['name']}: {whose} stands {over:+.1f} dB over the drums, under the {row['low']:g} dB it needs"))
        elif rival and (others[rival] > over if over is not None else power[rival] > power[who]):
            doubt.append((x, f"{x['name']}: the {'other parts are' if rival == 'rest' else rival + ' is'} louder than {whose}, who leads it"))
        elif over is not None and over > row["high"] + 0.05:
            doubt.append((x, f"{x['name']}: {whose} stands {over:+.0f} dB over the drums; above {row['high']:g} dB is only a remark"))
    said = wrong or doubt
    return Line("lead_share", FAULT if wrong else UNSURE if doubt else OK, int(said[0][0]["from"]) if said else None,
                ("; ".join(words for _, words in said) if said else "Each drop is led (" + "; ".join(told) + ")") + f". Measured on the tracks from {LEAD_OVER_HZ:.0f} Hz "
                "up, before the buses. The floor is the lead's rule, read on four released drops split by a separator: a floor, not a target.")


def _figures(r: _Remix) -> list[tuple[dict, dict]]:
    """``(section, figures)`` of every drop, measured as the released recordings of the standards were (``passage``)."""
    if "figures" not in r._takes:
        out = [(x, passage.figures(r.mix.stereo[r.frame(x["from"]):r.frame(x["to"])], r.rate)) for x in r.sections if x["kind"] == "drop"]
        r._takes["figures"] = [(x, f) for x, f in out if f]
    return r._takes["figures"]


def _beyond(r: _Remix, row: str, value: float) -> float:
    """How far ``value`` lies outside the standard ``row`` of ``standards.toml``, signed; 0 inside."""
    told = standards.standard(row, r.score.get("style"))
    low, high = told.get("low"), told.get("high")
    off = value - low if low is not None and value < low else value - high if high is not None and value > high else 0.0
    return off if abs(off) >= 0.05 else 0.0


def _low_mono(r: _Remix) -> Line:
    found = _figures(r) or [({"name": "the remix", "from": r.first}, passage.figures(r.mix.stereo, r.rate))]
    wrong, bar, side = [], None, -np.inf
    for part, f in found:
        if f is None:
            continue
        side = max(side, f["low_side_db"])
        for row, value, words in (("low_side", f["low_side_db"], f"under 120 Hz the side is {f['low_side_db']:.0f} dB against the middle, {standards.standard('low_side')['high']:g} "
                                   "at most"), ("mono_loss", f["mono_loss_db"], f"folded to mono it loses {-f['mono_loss_db']:.1f} dB")):
            if _beyond(r, row, value):
                wrong.append(f"{part['name']}: {words}")
                bar = bar if bar is not None else int(part["from"])
    return Line("low_mono", FAULT if wrong else OK, bar, ("; ".join(wrong) if wrong else f"The low end is in the middle (side {side:.0f} dB at most) and little is lost in mono")
                + ". Measured on each drop, as on the released recordings of the standards table: side against middle under 120 Hz, and the level folded to mono.")


def _peaks_kept(r: _Remix) -> Line:
    found = _figures(r)
    if not found:
        return Line("peaks", MISSING, None, "No drop was rendered.")
    row = standards.standard("peak_over_average", r.score.get("style"))
    each = [(x, f["peak_over_average_db"], _beyond(r, "peak_over_average", f["peak_over_average_db"])) for x, f in found]
    off = [(x, v, d) for x, v, d in each if d]
    state = FAULT if any(d < 0 for _, _, d in off) else UNSURE if off else OK
    drops = ", ".join(f"{x['name']} {v:.1f} dB" for x, v, _ in each)
    return Line("peaks", state, int(off[0][0]["from"]) if off else None, f"Peak over average in the drops: {drops}; the standard is {row['low']:g} to {row['high']:g}"
                + (": under it the drop is squashed and its hits are gone" if state == FAULT else "") + ". The largest sample over the RMS of both channels, as on the released "
                "recordings.")


def _limiter(r: _Remix) -> Line:
    """The two floors of a finished drop, its hits' rise and its peak over average; what the master took on the way is told."""
    found = _figures(r)
    if not found:
        return Line("limiter", MISSING, None, "No drop was rendered.")
    kicks, least = _kick_times(r), standards.standard("peak_over_average", r.score.get("style"))["low"]
    wrong, told = [], []
    for part, f in found:
        rise = gate.hit_rise(r.mix.mono, kicks, (r.seconds(part["from"]), r.seconds(part["to"])), r.rate)
        peaks = f["peak_over_average_db"]
        told.append(f"{part['name']}: " + (f"hits rise {rise:.1f} dB, " if rise is not None else "no hits to read a rise from, ") + f"peak over average {peaks:.1f}")
        if rise is not None and rise < gate.ATTACK_DB:
            wrong.append((part, f"the hits of {part['name']} rise only {rise:.1f} dB in 10 ms, {gate.ATTACK_DB:g} at least"))
        if peaks < least - 0.05:
            wrong.append((part, f"{part['name']} is pressed to {peaks:.1f} dB of peak over average, {least:g} at least"))
    took, clipped = r.mastered.get("max_limiting_db"), r.mastered.get("clip_db")
    lost = [float(row["attack_lost_db"]) for row in r.mastered.get("sections") or [] if "attack_lost_db" in row]
    stage = " and ".join(([f"limiter takes {float(took):.1f} dB"] if took is not None else []) + ([f"clipper {float(clipped):.1f} dB"] if clipped is not None else []))
    doubts = ([f"{max(lost):.1f} dB of the hits' attack is lost in the master" + (f" ({stage})" if stage else "")] if lost and max(lost) > LOSS_WARN_DB else []) + (
        [f"the limiter takes {float(took):.1f} dB"] if took is not None and _beyond(r, "limiting", float(took)) > 0 else []) + (
        [f"the clipper is {float(clipped):.1f} dB deep"] if clipped is not None and _beyond(r, "clip", float(clipped)) > 0 else [])
    said = "; ".join(told) + ("" if took is None else f"; the limiter takes {float(took):.1f} dB") + (f", the master takes {max(lost):.1f} dB of attack" if lost else "")
    state = FAULT if wrong else UNSURE if doubts else OK
    return Line("limiter", state, int(wrong[0][0]["from"]) if wrong else None, ("; ".join(x for _, x in wrong) + ": loudness gives way, not the hits. " if wrong else
                (f"Worth a look: {'; '.join(doubts)}. " if doubts else "")) + f"{said}. The finished file is judged, not the loss on the way; that warns over "
                f"{LOSS_WARN_DB:g} dB.")

def _width(r: _Remix) -> Line:
    left, right = r.mix.stereo[:, 0].astype(np.float64), r.mix.stereo[:, 1].astype(np.float64)
    corr = float(left @ right / (np.linalg.norm(left) * np.linalg.norm(right) + 1e-20))
    side = _db(float(np.mean((left - right) ** 2))) - _db(float(np.mean((left + right) ** 2)))
    state = FAULT if corr < 0 else UNSURE if corr < 0.3 or side < -30 else OK
    told = "the channels work against each other and much vanishes in mono" if corr < 0.3 else "it is all but mono" if side < -30 else "a usual width"
    return Line("width", state, None, f"Stereo: the channels agree by {corr:.2f} (1 is mono, under 0 cancels), the side is {side:.0f} dB against the middle: {told}.")


def _sibilance(r: _Remix) -> Line:
    if r.voice is None or "voice" not in r.material.parts:
        return Line("sibilance", MISSING, None, "It needs the voice track and the song's voice part.")

    def sharp(x: np.ndarray) -> tuple[float, np.ndarray]:
        a = _Audio(x, r.rate)
        hi, whole = a.over(5000, 9500), a.over(300, 9500)
        sung = whole[whole > np.percentile(whole, 95) * 0.03]
        usual = np.percentile(sung, 95) if len(sung) else 1.0
        return _db(float(np.percentile(hi, 99.5))) - _db(float(usual)), hi
    now, hi = sharp(r.voice.mono)
    was, _ = sharp(_mono(r.take("voice", 1, r.material.bars + 1, r.material.bpm)))
    d = max(now, -35.0) - max(was, -35.0)          # under -35 dB there is no hiss to speak of on either side
    bar = r.bar_at(int(np.argmax(hi)) * _Audio.HOP / r.rate)
    return Line("sibilance", UNSURE if d > 5 else OK, bar if d > 5 else None, f"The sharpest s sounds of the voice (5 to 9.5 kHz, against its usual singing level) are "
                f"{d:+.1f} dB against the song's own voice part" + (f", sharpest in bar {bar}" if d > 5 else "") + ". A LEAD: it compares the sharpest half per cent of "
                "moments, not how it sounds.")


def _loudness(r: _Remix) -> Line:
    """The score's loudness is that of the loudest 8 bars (``render_loud``, the renderer's own measure), not of the whole file."""
    sections = [{**x, "from": x["from"] - r.first + 1, "to": x["to"] - r.first + 1} for x in r.sections]          # bars of what was rendered
    top, parts = render_loud.measure(r.mix.stereo, r.rate, r.bpm, sections)
    if top is None:
        return Line("loudness", FAULT, None, "The remix is silent.")
    each = ", ".join(f"{x['name']} {p:.1f}" for x, p in zip(r.sections, parts) if p is not None)
    told = f"The loudest 8 bars are {top:.1f} LUFS" + (f"; the sections: {each}" if each else "")
    want, row = (r.score.get("master") or {}).get("lufs"), standards.standard("loudness", r.score.get("style"))
    quiet = top < row["low"] - 0.5
    warn = f" Under {row['low']:g} LUFS is a warning for our files, whatever was asked: aim at {row['aim']:g}." if quiet else ""
    if want is None:
        d = max(-16 - top, top + 5, 0.0)
        state = _over(d, 0, 2)
        return Line("loudness", UNSURE if state == FAULT or quiet else state, None, f"{told}. The score names no target; finished records lie between about -16 and -5.{warn}")
    state = _over(abs(top - want), 1, 2)
    return Line("loudness", UNSURE if state == FAULT or quiet else state, None, f"{told}. The score asks {want:g} of the loudest 8 bars (BS.1770; 1 dB is about the step heard).{warn}")


def _true_peak(r: _Remix) -> Line:
    peak = limiter.true_peak_db(r.mix.stereo)
    ceiling = standards.standard("true_peak")["high"]
    return Line("true_peak", FAULT if _beyond(r, "true_peak", peak) > 0 else OK, None, f"The true peak is {peak:+.1f} dBTP (4 times oversampled); the standard is at "
                f"most {ceiling:g} (the repository's ceiling, as EBU R128 and the streaming services ask).")


def _clipping(r: _Remix) -> Line:
    flat = np.abs(r.mix.stereo) >= 0.999
    runs = flat[:-2] & flat[1:-1] & flat[2:]
    starts = np.flatnonzero((runs & ~np.vstack((np.zeros((1, 2), bool), runs[:-1]))).any(axis=1))
    bar = r.bar_at(starts[0] / r.rate) if len(starts) else None
    state = FAULT if len(starts) >= 10 else UNSURE if len(starts) else OK
    return Line("clipping", state, bar, f"{len(starts)} flat tops of 3 samples or more at full scale" + (f", first in bar {bar}" if bar else "") + "." + _all_bars(r.bar_at(x / r.rate) for x in starts))


def _jumps(x: np.ndarray) -> np.ndarray:
    return np.abs(np.diff(x, 2, axis=0, prepend=x[:1], append=x[-1:]))


def _whose_click(r: _Remix, at: int, size: float) -> tuple[str, str] | None:
    """``(track, "instrument", "song" or "")`` for a jump of ``size`` at frame ``at`` of the mix; None when no track has it."""
    reach = r.rate // 200
    found = []
    for t in r.tracks(lambda t: True):
        x = r.audio(t["name"])
        if x is not None:
            found.append((float(_jumps(_mono(x[max(at - reach, 0):at + reach]).astype(np.float64)).max(initial=0.0)), t))
    top, t = max(found, key=lambda f: f[0], default=(0.0, None))
    if top < 0.25 * size:
        return None
    if "sound" in t and not str(t["sound"]).startswith("chop."):
        late = [at - int((r.seconds(1) + n.start / r.rate) * r.rate) for n in r.notes(t, every=True)]
        if any(-reach <= x <= 12 * reach for x in late):             # from 5 ms before a written start to 60 ms after it
            return t["name"], "instrument"                           # a pick, a snap or a stroke: the sound's own attack
    if "part" in t:
        for one, p in r.takes:
            i = at - r.frame(p["at"])
            source = r.taken(t["part"], p) if one["name"] == t["name"] and i >= 0 else np.zeros(0)
            if i < len(source):
                jump = _jumps(source.astype(np.float64))
                here, around = jump[max(i - reach, 0):i + reach].max(initial=0.0), np.sqrt(np.mean(jump[max(i - 4 * reach, 0):i + 4 * reach] ** 2))
                if here > 8 * around:
                    return t["name"], "song"
    return t["name"], ""


def _clicks(r: _Remix) -> Line:
    jump = _jumps(r.mix.stereo.astype(np.float64)).max(axis=1)
    around = np.sqrt(np.maximum(uniform_filter1d(jump ** 2, int(0.023 * r.rate)), 0))
    found = np.flatnonzero((jump > 0.25) & (jump > 10 * around))
    places = found[np.diff(found, prepend=-r.rate) > r.rate // 20]
    reach = r.rate // 200          # a splice is a few samples; a sharp drum or a rim shot has many such jumps within 5 ms of it
    places = [int(p) for p in places if (jump[max(p - reach, 0):p + reach] > 0.3 * jump[p]).sum() <= 10]
    whose = {p: _whose_click(r, p, float(jump[p])) for p in places[:20]}
    places = [p for p in places if not (whose.get(p) and whose[p][1] == "instrument")]
    made = [p for p in places if not (whose.get(p) and whose[p][1] == "song")]
    bar = r.bar_at((made or places)[0] / r.rate) if places else None
    told = ""
    if places:
        who = whose.get((made or places)[0])
        told = f"{len(places)} clicks, the first in bar {bar}" + (f", in the track {who[0]!r}" if who else "")
        if len(made) < len(places):
            told += f"; {len(places) - len(made)} are in the song's own part already, not made by the remix"
    state = FAULT if len(made) > 2 else UNSURE if places else OK
    return Line("clicks", state, bar, (told or "No click") + ": a jump of the wave far over what is around it (10 times, a quarter of full scale, at most 10 samples "
                "of it); the attack of a written note or hit of a new instrument is left out. A click under such an attack is not seen."
                + _all_bars(r.bar_at(x / r.rate) for x in (made or places)))


def _gaps(r: _Remix) -> Line:
    hop = r.rate // 50
    quiet = _rms_frames(r.mix.mono, hop) < 10 ** (-55 / 20)
    for item in r.score.get("fx") or []:
        if item.get("kind") == "silence":
            quiet[max(int(r.seconds(item["from"]) * 50) - 3, 0):int(r.seconds(item["to"]) * 50) + 4] = False
    for way in (1, -1):          # the silence before the first sound and after the last is no gap
        sounds = np.flatnonzero(~quiet[::way])
        quiet[::way][:sounds[0] if len(sounds) else len(quiet)] = False
    edges = np.flatnonzero(np.diff(np.concatenate(([0], quiet.astype(int), [0]))))
    found = [(a / 50, (b - a) / 50) for a, b in zip(edges[::2], edges[1::2]) if b - a >= 20]
    bar = r.bar_at(found[0][0]) if found else None
    return Line("gaps", FAULT if found else OK, bar, (f"{len(found)} dead gap(s) the score does not ask for, the first in bar {bar}, {1000 * found[0][1]:.0f} ms"
                if found else "No dead gap") + " (under -55 dBFS for 0.4 s or more between the first sound and the last; silences written in the score are left out)."
                + _also([f"bar {r.bar_at(a)} ({1000 * d:.0f} ms)" for a, d in found[1:]]))


def _style(name: str, variant: str | None = None):
    """The style as ``styles`` has it, or None while there is none of that name."""
    try:
        from . import styles
        return styles.style(name, variant)
    except Exception:  # noqa: BLE001 - no styles yet, or no style of that name: then there is nothing to compare with
        return None


def _style_balance(name: str, variant: str | None = None) -> dict | None:
    """Loudness of each role against the kick, in dB, as the style wants it. None while the style says nothing."""
    found = getattr(_style(name, variant), "balance", None)
    return dict(found) if found else None


def _tempo(r: _Remix) -> Line:
    style = _style(r.score.get("style"), r.score.get("variant"))
    if style is None:
        return Line("tempo", MISSING, None, f"No style {r.score.get('style')!r} to take its tempo range from.")
    low, high, most = style.tempo.low, style.tempo.high, style.tempo.most_stretch
    voice = [(abs(r.bpm / (r.material.bpm * p.get("stretch", 1)) - 1), int(p["at"])) for t, p in r.takes if t["part"] in VOICE_PARTS]
    far, bar = max(voice, default=(0.0, None))
    inside = low <= r.bpm <= high
    state = FAULT if far > 1.5 * most else UNSURE if far > most or not inside else OK
    return Line("tempo", state, bar if far > most else None, f"{r.bpm:g} BPM, the style plays {low:g} to {high:g}" + ("" if inside else ": outside it")
                + (f"; the singer is played {100 * far:.0f} % from their own speed, the style bears {100 * most:.0f} % (half and double time as the takes say)"
                   if voice else "; the singer is nowhere taken") + ". From the score and the style file." + _all_bars(b for x, b in voice if x > most))


def _k_loudness(x: np.ndarray, rate: int) -> float | None:
    """Gated loudness in the manner of BS.1770, read from the spectrum of the mono sum: quick, and fit for comparing tracks
    with each other (a wide track reads a little low)."""
    a = _Audio(x, rate)
    k = np.ones(len(a.hz))
    for top, bottom, gain in loudness.k_filters(rate):
        k *= np.abs(gain * freqz(top, bottom, worN=a.hz, fs=rate)[1]) ** 2
    blocks = uniform_filter1d(a.spec @ k.astype(np.float32), max(int(0.4 * rate / a.HOP), 1))[::max(int(0.1 * rate / a.HOP), 1)]
    blocks = blocks[blocks > blocks.max(initial=0.0) * 1e-5]
    if not len(blocks) or blocks.max() < 1e-10:
        return None
    return _db(float(blocks[blocks > blocks.mean() * 0.1].mean()))


def _tone(r: _Remix) -> Line:
    found = _figures(r)
    if not found:
        return Line("tone", MISSING, None, "No drop was rendered to read the tone of.")
    low, high = standards.third_range(r.score.get("style"))
    out = []                                                  # (dB outside, bar, words)
    for part, f in found:
        worst: dict = {}
        for centre, value, lo, hi in zip(passage.CENTRES, f["thirds_db"], low, high):
            off = value - lo if value < lo else value - hi if value > hi else 0.0
            if abs(off) < 0.1 or centre * 2 ** (1 / 6) > r.rate / 2:
                continue
            region = next((k for k, (a, b) in standards.REGIONS.items() if a <= centre < b), "the top")
            if abs(off) > abs(worst.get(region, (0,))[0]):
                worst[region] = (off, f"{part['name']}: too {'much' if off > 0 else 'little'} at {centre:.0f} Hz, {value:.0f} dB where releases hold "
                                      f"{lo:.0f} to {hi:.0f}")
        for row, key, what in (("slope", "slope_db_oct", "the tone's slope is {:.1f} dB an octave"), ("low_mid", "low_mid_db", "126 to 317 Hz is {:.0f} dB of the whole"),
                               ("sub", "sub_db", "under 45 Hz is {:.0f} dB of the whole")):
            if off := _beyond(r, row, f[key]):
                told = standards.standard(row, r.score.get("style"))
                worst[row] = (off, f"{part['name']}: {what.format(f[key])}, allowed {' to '.join(f'{told[k]:g}' for k in ('low', 'high') if k in told)}")
        out += [(abs(off), int(part["from"]), words) for off, words in worst.values()]
    how = ("each drop's third octaves against the middle eight tenths of 243 released recordings with 3 dB of room, and its slope, low middle and sub against the "
           "standards table; mostly pop releases, not club masters, one range for every style, but a dance style's top at 50 and 63 Hz and its floor from 317 to 4032 Hz are those of seven released club remixes")
    if not out:
        return Line("tone", OK, None, f"The drops' tone is inside the standards. Measured: {how}.")
    ranked = sorted(out, reverse=True)
    worst = "; ".join(words for _, _, words in ranked[:5])
    rest = [words.split(" where releases hold")[0].split(", allowed")[0] for _, _, words in ranked[5:]]                  # the rest, short
    return Line("tone", FAULT, min(bar for _, bar, _ in out), f"{worst}.{_also(rest)} Measured: {how}.")


def _balance(r: _Remix) -> Line:
    want = _style_balance(r.score.get("style"), r.score.get("variant"))
    if not want:
        return Line("balance", MISSING, None, f"The style {r.score.get('style')!r} gives no balance per role to compare with.")
    levels = {}
    for t in r.tracks(lambda t: r.role(t) in want):
        x = r.audio(t["name"])
        if x is not None and (level := _k_loudness(x, r.rate)) is not None:
            levels[t["name"]] = (r.role(t), level)
    kicks = [level for role, level in levels.values() if role == "kick"]
    if not kicks or len(levels) < 2:
        return Line("balance", MISSING, None, "It needs a kick and another track to compare.")
    base = max(kicks)
    extra, kit = {}, drum_kits.levels(str(r.score.get("style")))          # a kit piece carries its own level on top of the style's
    for t in r.score.get("tracks") or []:
        sound = str(t.get("sound", ""))
        if sound.startswith("kit."):
            extra[t["name"]] = kit.get(sound.rsplit("_", 1)[-1], 0)
    rows = {name: (level - base) - (want[role] + extra.get(name, 0) - want.get("kick", 0)) for name, (role, level) in levels.items() if role != "kick"}
    worst = max(rows, key=lambda k: abs(rows[k]))
    return Line("balance", UNSURE if abs(rows[worst]) > 6 else OK, None, "Each track's loudness against the kick, compared with the style: "
                + ", ".join(f"{k} {v:+.0f} dB" for k, v in rows.items()) + f". Farthest: {worst!r}. A LEAD: K-weighted loudness while each plays, before buses and "
                "master; a level the score sets on purpose counts too.")


# ---------------------------------------------------------------- form

def _phrases(r: _Remix) -> Line:
    sections = r.score.get("sections") or []

    def sung(s):
        if r.voice is None or not r.inside(s["from"], s["to"]):
            return False
        part = r.sung[int(r.seconds(s["from"]) * 100):int(r.seconds(s["to"]) * 100)]
        return len(part) > 0 and part.mean() > 0.3
    off = [s for s in sections if (s["to"] - s["from"]) % PHRASE and not sung(s)]
    eight = sum((s["to"] - s["from"]) % 8 == 0 for s in sections)
    if not off:
        return Line("phrases", OK, None, f"Every section in which the singer does not lead is counted in phrases of {PHRASE} bars; {eight} of {len(sections)} are a "
                    "multiple of 8 long.")
    return Line("phrases", UNSURE, int(off[0]["from"]), f"{', '.join(repr(s['name']) + ' is ' + format(s['to'] - s['from'], 'g') + ' bars long' for s in off)}: not in "
                f"phrases of {PHRASE}, though the singer does not lead there. Worth a look, no fault: sung parts may have any length.")


def _mix_ends(r: _Remix) -> Line:
    if not r.whole:
        return Line("mix_ends", MISSING, None, "Only a part of the remix was rendered.")
    told, state, where = [], OK, None
    for name, a, sect in (("intro", 1, (r.score.get("sections") or [{}])[0]), ("outro", r.bars - 7, (r.score.get("sections") or [{}])[-1])):
        wrong = []
        if sect.get("kind") != name or sect.get("to", 0) - sect.get("from", 0) < 8:
            wrong.append(f"is no {name} section of 8 bars or more")
        grid = np.arange(32) * r.beat_s + r.seconds(a)
        strikes = r.mix.onsets * r.mix.HOP / r.rate
        low, down = _low_end(r.mix.mono, 100.0, r.rate)
        rate = r.rate / down

        def kicked(t):                                          # a kick under a busy bass is no new onset, but the low end jumps
            i = int(t * rate)
            before, after = low[max(i - int(0.06 * rate), 0):i], low[i:i + int(0.06 * rate)]
            return len(before) > 0 and len(after) > 0 and np.mean(after ** 2) > 4 * np.mean(before ** 2) + 1e-7
        on = float(np.mean([(len(strikes) and np.abs(strikes - t).min() < 0.05) or kicked(t) for t in grid]))
        if on < 0.75:
            wrong.append(f"has a hit on only {100 * on:.0f} % of its beats, too few to mix against")
        if r.voice is not None:
            sung = r.sung[int(r.seconds(a) * 100):int(r.seconds(a + 8) * 100)]
            if len(sung) and sung.mean() > 0.15 and r.audible(r.voice.mono, a, a + 8):
                wrong.append("has the singer over it")
        if wrong:
            state, where = FAULT, where or a
            told.append(f"the {name} (bars {a} to {a + 7}) {' and '.join(wrong)}")
    every = r.score.get("sections") or []
    short = [x for x in (every[:1] + every[-1:]) if x.get("to", 0) - x.get("from", 0) < 8]
    if state == FAULT and len(short) == 2:
        state = UNSURE                                          # both ends written short: a radio form, if that is what was meant
        told.append("both ends are written shorter than 8 bars, as a radio form is: no fault if that is meant")
    return Line("mix_ends", state, where, (f"A DJ cannot mix it: {'; '.join(told)}" if told else "The first and last 8 bars keep the beat without the singer: a DJ can mix "
                "them") + ". A hit on a beat is a sharp rise within 50 ms of it, or the low end jumping by 6 dB, in the finished mix.")


def _tension(r: _Remix) -> Line:
    every = r.score.get("sections") or []
    inner = {b["from"] for a, b in zip(every, every[1:]) if a["kind"] == b["kind"] == "drop"}      # a drop that goes on needs no new tension
    drops = [s for s in r.sections if s["kind"] == "drop" and s["from"] not in inner and r.inside(s["from"] - 4, s["from"] + 1)]
    if not drops:
        return Line("tension", MISSING, None, "No drop with 4 bars before it was rendered.")
    told, flat, lows = [], [], _bar_lows(r)
    for s in drops:
        d = s["from"]
        first, last, drop = (r.mix.measure(r.seconds(a), r.seconds(a + 1), r.beat_s) for a in (d - 4, d - 1, d))

        def high(a):
            return _db(float(r.mix.over(BRIGHT_HZ)[r.mix.frame_range(r.seconds(a), r.seconds(a + 1))].mean()))
        bare = [b for b in range(int(d) - 5, int(d)) if b in lows and int(d) in lows and lows[b] <= lows[int(d)] - 10]
        signs = [words for words, there in (("the highs rise", high(d - 1) - high(d - 4) >= 3), ("the hits thicken", last["hits"] >= 1.35 * first["hits"]),
                                            ("the low end drops out", bool(bare) or last["low"] <= drop["low"] - 6),
                                            ("the drop is clearly louder", drop["loud"] - last["loud"] >= 2.5))
                 if there]
        told.append(f"bar {d}: {', '.join(signs) or 'nothing'}")
        if not signs:
            flat.append(d)
    return Line("tension", UNSURE if flat else OK, flat[0] if flat else None, f"Before each drop, in its 4 bars: {'; '.join(told)}. A LEAD: rises of 3 dB in the "
                "highs, a third more hits, the low end out (10 dB in one of 5 bars, 6 dB in the last) or 2.5 dB of step into the drop are what is looked for; a tension of "
                "harmony alone is not seen.")


def _over_build(item: dict, a: float, b: float) -> bool:
    return item["from"] < b and item["to"] > a if "from" in item else a <= item.get("at", -1) < b + 0.01


def _effects(r: _Remix, s: dict, hole: bool) -> list[str]:
    """The kinds of build effect the score writes inside this build (what lands on the drop is not one of them)."""
    a, b = s["from"], s["to"]
    found = {"hole"} if hole else set()
    for f in r.score.get("fx") or []:
        if f["kind"] not in ("impact", "crash") and _over_build(f, a, b):
            found.add({"silence": "hole", "reverse": "reverse hit", "downlifter": "falling sweep", "snare_roll": "roll"}.get(f["kind"], f["kind"]))
    start, quarter = r.seconds(a), (r.seconds(b) - r.seconds(a)) / 4
    for t in r.score.get("tracks") or []:
        for what, points in (t.get("moves") or {}).items():
            inside = [v for bar, v, *_ in points if a <= bar <= b]
            if len(inside) > 1 and what in ("highpass", "lowpass"):
                found.add("filter sweep")
            if len(inside) > 1 and what in ("room", "hall", "echo") and inside[-1] > inside[0]:
                found.add("growing room or throw")
        if "sound" in t and str(t["sound"]).split(".")[0] in ("riser", "sweep", "reverse", "fx") and any(a <= x < b for x in (r.bar_at(h) for h in r.drum_hits(t))):
            found.add(str(t["sound"]))
        if "sound" in t and r.role(t) in ("kick", "snare", "percussion"):
            hit = r.drum_hits(t)
            early, late = (sum(x <= h < x + quarter for h in hit) for x in (start, start + 3 * quarter))
            if late >= 4 and late >= 2 * max(early, 1):
                found.add("roll")
    return sorted(found)


def _build_shape(r: _Remix, s: dict) -> str:
    """All the score makes of a build, counted from its first bar; the singer's words left out."""
    a, b = s["from"], s["to"]
    rows = [("bars", b - a)]
    rows += [("fx", f["kind"], max(f.get("from", f.get("at")), a) - a, min(f.get("to", f.get("at")), b) - a, f.get("level"))
             for f in r.score.get("fx") or [] if _over_build(f, a, b) and not (f["kind"] in ("impact", "crash") and f.get("at") == b)]
    clock = render_parts.Clock(r.bpm, r.rate)
    first, stop = clock.frame(a), clock.frame(b)
    for t in r.tracks(lambda t: t.get("part") not in VOICE_PARTS):
        if "sound" in t:
            rows += [("note", t["sound"], int(round((n.start - first) / r.rate * 100)), n.pitch, round(n.velocity, 2))
                     for n in r.notes(t, every=True) if first <= n.start < stop]
        rows += [("take", t["part"], *p["take"], p["at"] - a) for p in t.get("play") or [] if "take" in p and a <= p["at"] < b]
        rows += [("move", t["name"], what, bar - a, v) for what, points in (t.get("moves") or {}).items() for bar, v, *_ in points if a <= bar <= b]
    return repr(sorted(rows, key=repr))


ABOUT_LENGTH = re.compile(r"\b(bars?|short|long|length)\b", re.I)          # a reason for a short build speaks of its length


def _style_builds_long(r: _Remix) -> bool:
    """Does the remix's style allow a build of ``BUILD_BARS`` at all? One that only writes short ones is its own reason."""
    style = _style(str(r.score.get("style")), r.score.get("variant"))
    sizes = (getattr(style, "rules", None) or {}).get("build_bars")             # no style of that name: the owner's rule stands
    return not sizes or max(sizes) >= BUILD_BARS


def _growing(r: _Remix, s: dict) -> dict[str, list[dict]]:
    """``{what grows: the tracks that make it}`` inside a build: a roll, a rise of noise or pitch, a filter or room opening."""
    a, b = s["from"], s["to"]
    found: dict[str, list[dict]] = {}
    for f in r.score.get("fx") or []:
        if f["kind"] in ("snare_roll", "riser") and _over_build(f, a, b):
            found.setdefault("roll" if f["kind"] == "snare_roll" else "noise rise", [])
    quarter = (r.seconds(b) - r.seconds(a)) / 4
    for t in r.score.get("tracks") or []:
        for what, points in (t.get("moves") or {}).items():
            inside = [v for bar, v, *_ in points if a <= bar <= b]
            if len(inside) < 2 or inside[-1] == inside[0]:
                continue
            if what in ("highpass", "lowpass") or (what in ("values.bright", "values.cutoff") and inside[-1] > inside[0]):
                found.setdefault("filter opening", []).append(t)
            elif what in ("room", "hall", "echo") and inside[-1] > inside[0]:
                found.setdefault("room opening", []).append(t)
        if "sound" not in t:
            continue
        if str(t["sound"]).split(".")[0] in ("riser", "sweep") and any(a <= x < b for x in (r.bar_at(h) for h in r.drum_hits(t))):
            found.setdefault("noise rise", []).append(t)
        start, stop = r.seconds(1) + 0.0, r.seconds(b)
        notes = [(start + n.start / r.rate, n.pitch + n.semis if n.pitch is not None else n.semis) for n in r.notes(t, every=True)]
        notes = [(x, p) for x, p in notes if r.seconds(a) <= x < stop]
        early, late = ([p for x, p in notes if lo <= x < lo + quarter] for lo in (r.seconds(a), stop - quarter))
        if r.role(t) in ("kick", "snare", "percussion") and len(late) >= 4 and len(late) >= 2 * max(len(early), 1):
            found.setdefault("roll", []).append(t)
        climbs = r.role(t) in ("kick", "snare", "percussion") or str(t["sound"]).startswith("chop.")          # a chord change is no build
        if climbs and early and late and np.mean(late) >= np.mean(early) + 2:
            found.setdefault("pitch rise", []).append(t)
    return found


def _wet(r: _Remix, s: dict, growing: list[dict]) -> bool:
    """Does a reverb or a delay reach the growing parts: a send the desk says it applied, a room move, or a device in the strip? Without a
    growing track of the score's own (effects alone), any track that plays in the build."""
    def plays(t):
        return any(p.get("from", p.get("at", 1e9)) < s["to"] and p.get("to", p.get("at", -1e9) + 8) > s["from"] for p in t.get("play") or [])
    for t in growing or [t for t in r.score.get("tracks") or [] if plays(t)]:
        told = r.told.get(t["name"])
        sends = (told.get("sends") if told is not None and "sends" in told else t.get("sends")) or {}
        # a room that only stands there is no build effect: a hall, an echo, or a room that grows
        if any(float(sends.get(w, -99)) >= WET_DB for w in ("hall", "echo")) or any(w in (t.get("moves") or {}) for w in ("room", "hall", "echo")):
            return True
        if any(d.get("kind") in ("reverb", "delay", "echo") for d in t.get("strip") or []):
            return True
    return False


def _builds_apart(one: dict, two: dict) -> str:
    """What differs between two builds, and by how much."""
    n = min(len(one["line"]), len(two["line"]))
    level = float(np.median(np.abs(one["line"][-n:] - two["line"][-n:]))) if n else 0.0
    only = [", ".join(sorted(x["made"] - y["made"])) or "nothing" for x, y in ((one, two), (two, one))]
    sounds = "the same sounds and kind" if only == ["nothing", "nothing"] else f"sounds and kind: only the first {only[0]}, only the second {only[1]}"
    return f"bar {one['from']} against bar {two['from']}: length {one['bars']} and {two['bars']} bars, {sounds}, level line {level:.1f} dB apart"


def _build_written(r: _Remix, s: dict, hole: bool, seen: dict, told_builds: list[dict]) -> tuple[list, list, list[str]]:
    """What the score alone says of one build: ``(problems, doubts, its effects)``, each problem as ``(bar, words)``. ``seen``
    and ``told_builds``: the builds before it, which it must differ from."""
    a, b = int(s["from"]), int(s["to"])
    problems, doubts = [], []
    if b - a < BUILD_BARS and not ABOUT_LENGTH.search(str(s.get("why") or "")) and _style_builds_long(r):
        problems.append((a, f"the build at bar {a} is {b - a} bars; at least {BUILD_BARS}, unless the style, or a \"why\" on the section that speaks of its bars, gives a reason"))
    grows = _growing(r, s)
    if len(grows) < 3:
        (problems if not grows else doubts).append((a, f"only {len(grows)} thing(s) grow in the build at bar {a} ({', '.join(grows) or 'none'}): three are the least of a roll, a rise of "
                            "noise or pitch, a filter or room opening"))
    if not _wet(r, s, [t for tracks in grows.values() for t in tracks]):
        problems.append((a, f"the build at bar {a} is dry: no reverb or delay reaches its growing parts"))
    effects = _effects(r, s, hole)
    shape = _build_shape(r, s)
    made = set(effects) | {w for m in buildups.builds_in(r.score) if a <= m["from"] < b for w in m["ingredients"]}
    twin = next((one["from"] for one in told_builds if one["made"] == made and one["bars"] == b - a), None)
    if shape in seen:
        problems.append((a, f"the build at bar {a} is the same as the one at bar {seen[shape]}"))
    elif twin is not None:                       # what the singer does under it does not make it another build
        problems.append((a, f"the build at bar {a} is the same as the one at bar {twin}: {b - a} bars of {', '.join(sorted(made)) or 'nothing'} in both; "
                            "give one another kind, other effects or another length"))
    seen.setdefault(shape, a)
    return problems, doubts, effects


def _builds(r: _Remix) -> Line:
    builds = [s for s in r.sections if s["kind"] == "build" and s["to"] - s["from"] >= 2]
    if not builds:
        return Line("builds", MISSING, None, "No build section was rendered.")
    every = r.score.get("sections") or []
    lows = _bar_lows(r)

    def loud(a: float, b: float) -> float:
        i, j = r.frame(a), min(r.frame(b), len(r.mix.mono))
        return _db((r.mix.k_power[j] - r.mix.k_power[i]) / max(j - i, 1)) - 0.691
    problems, doubts, told, seen = [], [], [], {}
    told_builds, apart = [], []
    for s in builds:
        a, b = int(s["from"]), int(s["to"])
        before = next((x for x in every if x["to"] == s["from"]), None)
        runs_in = before is not None and before["kind"] != "drop" and a - 1 >= r.first and a - 1 in lows
        beats = [loud(a + k / 4, a + (k + 1) / 4) for k in range(4 * (b - a))]
        usual = float(np.median(beats[:len(beats) // 2]))
        silent = 0
        while silent < 8 and beats[-1 - silent] < usual - 8:
            silent += 1
        declared = [f["from"] for f in r.score.get("fx") or [] if f["kind"] == "silence" and a < f["to"] and f["from"] < b]
        end = min([b - silent / 4, *declared])
        bars = [k for k in range(a, b) if k + 1 <= end + 0.01 and k in lows]
        if len(bars) < 2:
            bars = [k for k in range(a, b) if k in lows]
        # the lows: there at the start, gone by the end, and not all in one step
        start = max(lows[bars[0]], lows[a - 1]) if runs_in else lows[bars[0]]
        kinds = {w for m in buildups.builds_in(r.score) if a <= m["from"] < b for w in m["ingredients"]}
        keeps = bool(kinds & {"lows_stays", "widen_then_alone"})                   # written to keep its lows, or to lose them at the end
        # the last bar before a drop may be a hole (released remixes do it), tails and all: it is no fall and no sudden stop
        into_drop = any(x["kind"] == "drop" and x["from"] == s["to"] for x in every)
        read = [k for k in bars if not (into_drop and k >= b - HOLE_BARS)]
        full = float(np.median([lows[k] for x in every if x["kind"] == "drop" for k in range(int(x["from"]), int(x["to"])) if k in lows] or [start]))
        if start > full - 20 and not keeps:
            if lows[bars[-1]] > start - 6:
                doubts.append((a, f"the lows of the build at bar {a} never leave"))
            elif not any(start - 18 <= lows[k] <= start - 3 for k in bars) and (gone := next((k for k in read if lows[k] < start - 18), None)) is not None:
                doubts.append((gone, f"the beat's lows stop at once in bar {gone} instead of leaving step by step"))
        ref = loud(a - 1, a) if runs_in else loud(a, a + 1)
        inside = [k for k in read if not (keeps and k >= b - HOLE_BARS)]
        fall, where = gate.build_sag([ref, *(loud(k, k + 1) for k in inside)])            # the one reading the gate and the tool use
        if gate.BUILD_SAG_REMARK_DB + 0.05 < fall <= gate.BUILD_SAG_DB + 0.05:
            doubts.append((inside[max(where - 1, 0)], f"the level falls {fall:.0f} dB inside the build at bar {a}, in bar {inside[max(where - 1, 0)]} "
                                                      "(one released build in 18 falls so far)"))
        if fall > gate.BUILD_SAG_DB + 0.05:
            problems.append((inside[max(where - 1, 0)], f"the level falls {fall:.0f} dB inside the build at bar {a}, in bar {inside[max(where - 1, 0)]}; released ones waver by "
                                                        f"{gate.BUILD_SAG_DB:g} at most"))
        found, maybe, effects = _build_written(r, s, silent > 0, seen, told_builds)
        problems += found
        doubts += maybe
        now = {"from": a, "bars": b - a, "made": set(effects) | kinds, "line": np.array(beats[:len(beats) - silent][-16:])}
        apart += [_builds_apart(one, now) for one in told_builds]
        told_builds.append(now)
        told.append(f"bar {a}: {b - a} bars, {', '.join(effects)}")
    marked = [m for m in buildups.builds_in(r.score) if r.first <= m["from"] < r.last]            # what the build maker says it wrote
    problems += [(int(two["from"]), said) for k, two in enumerate(marked) for one in marked[:k] if (said := buildups.need_different(one, two))]
    said = problems + doubts
    return Line("builds", FAULT if problems else UNSURE if doubts else OK, said[0][0] if said else None, ("; ".join(t for _, t in said) + "." if said else
                f"The builds are long enough, grow, are not dry and differ ({'; '.join(told)}).") + (f" Between them: {'; '.join(apart)}." if apart else "")
                + " Read from the score and the desk's report; the low end is only worth a look; the level is a fault only "
                "past what released builds do. Measured: K-weighted level and the level under "
                "120 Hz of each bar before the hole, the effects the score writes, and the score's own events of one build against another. It does not hear whether "
                "a build pulls.")


def _pictures(r: _Remix) -> dict[int, np.ndarray]:
    """Each whole bar as a picture: 24 bands by 16 sixteenths, in dB. Every sixteenth is cut out of the audio itself, at its own
    place, so that a loop looks like itself."""
    size = int(r.bar_s * r.rate / 16)
    edges = np.searchsorted(np.fft.rfftfreq(size, 1 / r.rate), np.geomspace(40, min(16000, r.rate / 2), 25))
    edges = np.maximum.accumulate(np.maximum(edges, edges[0] + np.arange(25)))          # no band without a bin
    out = {}
    for bar in range(int(np.ceil(r.first)), int(r.last + 0.05)):
        starts = [int(round((r.seconds(bar) + k * r.bar_s / 16) * r.rate)) for k in range(16)]
        if starts[-1] + size > len(r.mix.mono) + size // 2:
            break
        cells = np.stack([np.pad(r.mix.mono[a:a + size], (0, size - len(r.mix.mono[a:a + size]))) for a in starts])
        power = np.abs(np.fft.rfft(cells, axis=1)) ** 2 / size
        total = np.concatenate((np.zeros((16, 1)), np.cumsum(power, axis=1)), axis=1)
        out[bar] = 10 * np.log10(total[:, edges[1:]] - total[:, edges[:-1]] + 1e-9).T
    top = max((p.max() for p in out.values()), default=0.0)
    return {bar: np.maximum(p, top - 50) for bar, p in out.items()}


def _differs(a: np.ndarray, b: np.ndarray) -> float:
    """dB by which two bars differ: the mean over the cells that differ most, so that one added hat counts."""
    d = np.sort(np.abs(a - b).ravel())
    return float(d[-len(d) // 5:].mean())


def _second_drop(r: _Remix) -> Line:
    drops = [s for s in r.sections if s["kind"] == "drop"]
    if len(drops) < 2:
        return Line("second_drop", OK if r.whole else MISSING, None, "There is one drop only, so nothing to repeat." if r.whole else "Only a part was rendered.")
    a, b = drops[0], drops[1]
    pictures = _pictures(r)
    n = int(min(a["to"] - a["from"], b["to"] - b["from"]))
    each = [_differs(pictures[int(a["from"]) + k], pictures[int(b["from"]) + k]) for k in range(n)]
    d = float(np.median(each))
    return Line("second_drop", _grade(d, 3.0, 1.5), int(b["from"]), f"The second drop (bar {b['from']}) differs from the first (bar {a['from']}) by {d:.1f} dB in the "
                "bands and sixteenths where they differ most; under 1.5 is the same bar again. A LEAD: it hears changed sound, not a changed idea.")


def _unchanged(r: _Remix) -> Line:
    pictures = _pictures(r)
    longest, start, run, from_bar, runs = 0, None, 0, None, {}
    for bar in sorted(pictures):
        same = any(bar - p in pictures and _differs(pictures[bar], pictures[bar - p]) < 2.0 for p in (1, 2, 4))
        if same:
            run += 1
        else:
            run, from_bar = 1, bar
        runs[from_bar] = run
        if run > longest:
            longest, start = run, from_bar
    if start is None:
        return Line("unchanged", MISSING, None, "No whole bar was rendered.")
    return Line("unchanged", FAULT if longest > 16 else OK, int(start), f"The longest stretch in which nothing changes is {longest} bars, from bar "
                f"{start}; more than 16 is too long. A bar counts as unchanged when it matches the bar 1, 2 or 4 before it in 24 bands and 16 sixteenths within "
                "2 dB where they differ most. A LEAD: a slow filter or a changing word may move less than that."
                + _also([f"{n} bars from bar {b}" for b, n in sorted(runs.items(), key=lambda x: -x[1]) if n > 16 and b != start]))


_LINES: dict[str, Callable[[_Remix], Line]] = {f.__name__[1:]: f for f in (
    _energy_loud, _energy_low, _energy_hits, _energy_bright, _energy_pulse, _energy_sections, _drop_strongest, _breaks_lower, _energy_curve,
    _voice_bare, _low_steady, _low_runs, _singer, _old_drums_trace, _voice_present, _hook, _tune, _old_drums_takes, _old_drums_quiet_takes, _flam, _voice_time, _drums_time, _tuning, _notes_in_key, _pitch_clash,
    _voice_masked, _kick_bass, _kick_key, _kick_sound, _kick_phase, _phone, _low_mono, _peaks_kept, _limiter, _singer_key, _lead_share, _width, _tone, _sibilance, _loudness, _true_peak, _clipping, _clicks, _gaps, _balance,
    _tempo, _phrases, _mix_ends, _tension, _builds, _second_drop, _unchanged, _lyrics_kept, _melody_notes, _singer_level, _singer_clear)}
_LINES["peaks"] = _LINES.pop("peaks_kept")     # ``_peaks`` reads spectral peaks, so the line's function has another name
for _name in ("old_drums", "old_drums_quiet"):                  # ``_old_drums`` grades readings, for ``take_clean`` too
    _LINES[_name] = _LINES.pop(f"{_name}_takes")
_LINES.update(checks_steps.LINES)            # steps 15, 16, 18, 31, 32, 33, 43 and 44
NAMES = tuple(_LINES)

# Where each line's refusal comes from (the lead's rule, 2 January 2027). A fault stops a delivery for good, so only the owner's own
# rule or a limit read on released recordings refuses; a limit of our own warns. The words: what the line refuses.
OWNER, RELEASES, GUESS = "owner's rule", "measured on releases", "our guess"
SOURCES: dict[str, tuple[str, str]] = {
    "energy_loud": (GUESS, "the remix quieter than the original"),
    "energy_low": (GUESS, "3 dB less low end than the original"),
    "energy_hits": (GUESS, "three quarters of the original's onsets"),
    "energy_bright": (GUESS, "4 dB darker than the original"),
    "energy_pulse": (RELEASES, "a beat under 0.50 steady in the loud blocks, club styles"),
    "energy_sections": (GUESS, "a section under the original's strongest bars"),
    "drop_strongest": (GUESS, "a place stronger than the drop"),
    "breaks_lower": (GUESS, "a break as full as the drops"),
    "energy_curve": (GUESS, "sections out of their written order of strength"),
    "voice_bare": (GUESS, "the singer never without low end"),
    "low_steady": (GUESS, "the drops' low end moving 6 dB"),
    "low_runs": (RELEASES, "the bass between the kicks and before them; an octave too high is his complaint"),
    "singer": (GUESS, "the singer found in under a fifth"),
    "old_drums_trace": (GUESS, "old drums found where no take is written"),
    "voice_present": (OWNER, "no track of the singer at all (a quiet or noisy voice warns)"),
    "hook": (GUESS, "our reading of the hook"),
    "tune": (GUESS, "our match of the tune"),
    "flam": (GUESS, "eight old hits beside new ones"),
    "voice_time": (GUESS, "a take 30 ms off its place"),
    "drums_time": (GUESS, "new hits 15 ms off"),
    "tuning": (GUESS, "25 cents from the singer"),
    "notes_in_key": (OWNER, "new notes out of the song's key: the delivery refuses the whole run for them"),
    "pitch_clash": (GUESS, "35 % of held notes rubbing"),
    "voice_masked": (GUESS, "lead and chords over the words"),
    "kick_bass": (GUESS, "a look only"),
    "kick_key": (GUESS, "a look only"),
    "kick_sound": (RELEASES, "no click, or a body outside 38 to 66 Hz (no body warns)"),
    "kick_phase": (GUESS, "a look only"),
    "phone": (GUESS, "a look only"),
    "low_mono": (RELEASES, "the low end wide or lost in mono"),
    "limiter": (RELEASES, "attack under 5 dB (one release reads 3.7) or peak over average under 9"),
    "singer_key": (GUESS, "a tune a semitone from the singer, or the singer moved over 2"),
    "lead_share": (RELEASES, "the lead under 3 dB over the drums (4 split releases); no lead or a louder part warns"),
    "width": (GUESS, "a correlation under 0"),
    "tone": (RELEASES, "a third octave, the slope or the sub outside the releases"),
    "sibilance": (GUESS, "a look only"),
    "loudness": (OWNER, "a silent file (off the asked loudness warns)"),
    "true_peak": (OWNER, "over -1 dBTP, the professional standard"),
    "clipping": (GUESS, "ten flat tops"),
    "clicks": (GUESS, "three places"),
    "gaps": (GUESS, "a dead gap the score does not ask for"),
    "balance": (GUESS, "a look only"),
    "tempo": (GUESS, "the singer stretched past the style's own judgement"),
    "phrases": (GUESS, "a look only"),
    "mix_ends": (GUESS, "no DJ intro or outro"),
    "tension": (GUESS, "a look only"),
    "builds": (OWNER, "under 8 bars, dry, no effect, the same twice (his words); a fall past 10 dB (releases)"),
    "second_drop": (GUESS, "the second drop like the first"),
    "unchanged": (GUESS, "16 bars with nothing new"),
    "peaks": (RELEASES, "peak over average under 9 in a drop (two releases read 8.9)"),
    "old_drums": (OWNER, "the song's drum part played as a track, or old hits of it heard in a take"),
    "old_drums_quiet": (GUESS, "a look only"),
    "singer_clear": (RELEASES, "the words under the beat in a verse or chorus, and the s sounds (five released remixes)"),
    "lyrics_kept": (OWNER, "under 70 % of the song's singing kept (over 80 % is remarked)"),
    "melody_notes": (OWNER, "a lead said to carry the song's melody whose notes are mostly not the song's"),
    "singer_level": (GUESS, "the singer under the beat, from two split releases only"),
    "source": (GUESS, "a low-rate source"),
    "stems": (OWNER, "no parts apart, so no new drums"),
    "versions": (GUESS, "a radio edit no shorter"),
    "chops": (GUESS, "a written chop not heard"),
    "dubs": (GUESS, "nothing of the singer leading into a drop"),
    "vocal_space": (GUESS, "a verse with no room for the singer"),
    "motif": (GUESS, "a drop with no riff heard"),
    "pads": (GUESS, "a written pad not heard"),
    "mangled": (GUESS, "a written effect not heard"),
    "glue": (GUESS, "one bus holding voice and drums"),
    "throws": (GUESS, "a send left loud for 16 bars"),
}
WARNS = " (Our own limit: a warning, it refuses nothing.)"


# The rows that mean something on up to 8 bars of a drop, for an audition (``check(..., only=REHEARSAL_ROWS)``). Rows that read
# the whole remix (its sections against each other, its builds, what it keeps of the song, the finished singer) are left to a
# full play, which asks every row.
REHEARSAL_ROWS = ("low_runs", "low_steady", "hook", "tune", "motif", "old_drums", "flam", "voice_time", "drums_time", "tuning", "notes_in_key",
                  "pitch_clash", "voice_masked", "melody_notes", "singer_key", "kick_sound", "kick_key", "kick_bass", "kick_phase",
                  "energy_hits", "energy_pulse", "lead_share", "balance", "tone", "sibilance", "width", "low_mono", "phone", "limiter",
                  "peaks", "loudness", "true_peak", "clipping", "clicks", "gaps")


def check(rendered, score: dict, material, only: tuple[str, ...] | None = None) -> list[Line]:
    """Every line about this remix, in the order of ``NAMES``; ``only``: some of them. A line that cannot be read says
    ``not measured`` and why, and never counts as passed; one that stops with an error is a fault of its own."""
    remix = _Remix(rendered, score, material)
    if only is None:
        remix.fetch()
    wanted = tuple(only or NAMES)
    out = {}
    for name in sorted(wanted, key=lambda n: n in RENDERS_AGAIN):           # those last, what the others held let go
        if name in RENDERS_AGAIN:
            remix.release()
        try:
            line = _LINES[name](remix)
            if line.state == FAULT and SOURCES[line.name][0] == GUESS:
                line = Line(line.name, UNSURE, line.bar, line.text + WARNS)
        except Exception as exc:  # noqa: BLE001 - one line that breaks must not take the other lines with it; it is said
            line = _stopped(name, exc)
        out[name] = line
        if name == "energy_curve":                            # the last line that reads the original
            remix.done_with_the_originals()
    return [out[name] for name in wanted]


RENDERS_AGAIN = ("singer_clear",)      # lines that play the remix again: on top of all the check held, 6.5 GB on store song 66


def _stopped(name: str, exc: Exception) -> Line:
    """A line whose check broke: never to be taken for a thing that could not be measured."""
    return Line(name, FAULT, None, f"The check {name!r} stopped with an error ({type(exc).__name__}: {exc}): nothing it reads is known until the check is mended.")


# ---------------------------------------------------------------- the one call: gate and checks together

_ORDER = (FAULT, UNSURE, MISSING, OK)
_WORDS = {FAULT: "FAULT", UNSURE: "remark", MISSING: "not known"}
_OF_GATE = {gate.FAULT: FAULT, gate.REMARK: UNSURE, gate.MISSING: MISSING, gate.PASS: OK}


def _as_rate(x: np.ndarray, rate: int, to: int) -> np.ndarray:
    return x if rate == to else soxr.resample(x, rate, to).astype(np.float32)


def _same_audio(a: np.ndarray, b: np.ndarray, rate: int) -> bool:
    n = min(len(a), len(b))
    if abs(len(a) - len(b)) > rate or not n:
        return False
    x, y = (v[:n].mean(axis=1, dtype=np.float64) for v in (a, b))
    return float(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-20)) > 0.99


def report(score: dict, material, file=None, rendered=None) -> tuple[list[Line], int]:
    """``(lines, faults)`` of one remix: every check and every rule of the gate, what refuses first, then remarks, then what is
    not known, then what passed. ``score``: written out. ``file``: its finished audio, left out: the score's own render. Tempo,
    bar 1, sections and drops are the score's and are not guessed from the sound, which only confirms the drops."""
    sound = None if file is None else gate.read(file)                              # at the gate's own rate
    if rendered is None:
        from . import render as renderer      # deferred: a check of a remix already rendered needs none

        rendered = None if file is None else _as_rendered(score, material, Path(file), sound, renderer)
        rendered = rendered or renderer.render(score, material)
    rate, lines = int(rendered.rate), []
    if file is not None:
        mine = _as_rate(sound, gate.RATE, rate)
        if _same_audio(mine, rendered.mix, rate):
            rendered = _with_mix(rendered, mine[:len(rendered.mix)] if len(mine) >= len(rendered.mix) else
                                 np.pad(mine, ((0, len(rendered.mix) - len(mine)), (0, 0))))
        else:
            lines.append(Line("file", FAULT, None, "The file is not the audio this score renders: the checks of the tracks below are read on the "
                                                   "score's own render, the gate on the file."))
    lines += check(rendered, score, material)
    if sound is None:
        sound = _as_rate(rendered.mix, rate, gate.RATE)
    drops = gate.drops_of(score)
    from . import bass_line          # deferred, as the gate reads it

    rules, _ = gate.judge(sound, bpm=score["bpm"], drop=drops, style=score.get("style"), ours=True, scored=True,
                          kicks=bass_line.kick_seconds(score))
    lines += [Line("gate " + x.name, _OF_GATE[x.verdict], None, f"{x.value} [allowed: {x.allowed}]" + (f" {x.note}" if x.note else "")) for x in rules]
    lines.append(_drops_confirmed(sound, score["bpm"], drops))
    lines.sort(key=lambda x: _ORDER.index(x.state))
    return lines, sum(x.state == FAULT for x in lines)


def _as_rendered(score: dict, material, file: Path, sound: np.ndarray, renderer):
    """The remix in ``file`` without mixing it again: its mix from the file, its report from ``<name>.report.json`` beside it, and
    the renderer asked for the tracks only. None where there is no report, or where it is not of this score: its tracks read
    otherwise than the renderer now says."""
    saved = file.with_name(f"{file.stem}.report.json")
    if not saved.is_file():
        return None
    told = json.loads(saved.read_text(encoding="utf-8"))
    names = {t["name"] for t in score.get("tracks") or []}
    if told.get("bpm") != score["bpm"] or list(told.get("bars") or []) != [1, score["bars"] + 1] or set(told.get("tracks") or {}) != names:
        return None
    made = renderer.render(score, material, tracks_only=True)
    for name, now in made.report["tracks"].items():
        then = told["tracks"][name]
        if any(isinstance(now.get(k), (int, float)) and k in then and (then[k] is None or abs(now[k] - then[k]) > 0.05) for k in now) \
                or ("plays" in now and now["plays"] != then.get("plays")):
            return None
    rate = int(made.rate)
    mix = _as_rate(sound, gate.RATE, rate)
    frames = made.at(score["bars"] + 1) - made.at(1)
    if abs(len(mix) - frames) > rate:
        return None
    mix = mix[:frames] if len(mix) >= frames else np.pad(mix, ((0, frames - len(mix)), (0, 0)))
    return SimpleNamespace(rate=rate, mix=mix, tracks=made.tracks, at=made.at, report=told, into=None)


def _with_mix(rendered, mix: np.ndarray):
    import copy

    other = copy.copy(rendered)
    object.__setattr__(other, "mix", mix)            # the renderer's answer is frozen
    return other


def _drops_confirmed(sound: np.ndarray, bpm: float, drops: list[float]) -> Line:
    """Does the sound show each drop the score holds as one? Told only: the score is what says where they are."""
    if not drops:
        return Line("gate drops", MISSING, None, "The score holds no drop.")
    song = gate.Song(sound, bpm, 0.0, scored=True)
    song.scored = False                                                                   # what the sound itself shows
    seen = [a for a, _ in song.drops(None)]
    bars = [int(round(t / song.bar)) for t in drops]
    gone = [b + 1 for b in bars if not any(abs(a - b) <= 1 for a in seen)]
    if not gone:
        return Line("gate drops", OK, None, f"The sound shows each of the score's drops (bars {', '.join(str(b + 1) for b in bars)}) as one.")
    return Line("gate drops", UNSURE, gone[0], f"The sound does not show the score's drop at bar {', '.join(map(str, gone))} as one: it is not "
                                              "entered from less, or it is not among the loudest full bars.")


def said(lines: list[Line]) -> str:
    """The lines of ``report`` for a person: all that did not pass, in its order, and the count."""
    out = [f"{_WORDS[x.state]:10}{x.name}{f', bar {x.bar:g}' if x.bar is not None else ''}: {x.text}" for x in lines if x.state != OK]
    count = {k: sum(x.state == k for x in lines) for k in _ORDER}
    return "\n".join([*out, f"{count[FAULT]} fault(s), {count[UNSURE]} remark(s), {count[MISSING]} not known, {count[OK]} passed. "
                             "Nothing here has been heard."])


# ---------------------------------------------------------------- before a render: what the score alone shows

class _FromScore(_Remix):
    """A remix that is only written: its score and the song. Nothing of it was rendered, and asking for its audio is an error."""

    def __init__(self, score: dict, material):
        rate, bars = int(material.rate), int(score["bars"])
        frames = int(round(bars * 240.0 / float(score["bpm"]) * rate))
        silent = SimpleNamespace(rate=rate, mix=np.zeros((frames, 2), np.float32), tracks={}, report={},
                                 at=lambda bar: int(round((bar - 1) * 240.0 / float(score["bpm"]) * rate)))
        super().__init__(silent, score, material)

    def audio(self, name: str):
        raise RuntimeError("the score alone has no audio")


def _voice_written(r: _Remix) -> Line:
    if "voice" not in r.material.parts:
        return Line("voice_present", MISSING, None, "The song has no singer.")
    chops = {f"chop.{n}" for n, c in (r.score.get("chops") or {}).items() if c.get("part", "voice") in VOICE_PARTS}
    sings = any((t.get("part") in VOICE_PARTS or t.get("sound") in chops) and t.get("play") for t in r.score.get("tracks") or [])
    return Line("voice_present", OK if sings else FAULT, None, "The score plays the singer." if sings else
                "No track of the score plays the singer: not one take or chop of the voice. Read from the score.")


def _old_drums_written(r: _Remix) -> Line:
    """The material's one verdict on each piece the score takes (``take_clean.judge``): the takes' own audio, no render."""
    name = "old_drums"
    chops = {f"chop.{n}" for n, c in (r.score.get("chops") or {}).items() if c.get("part") == "drums"}
    for t in r.tracks(lambda t: t.get("part") == "drums" or t.get("sound") in chops):
        if plays := t.get("play"):
            bar = int(min(p.get("at", p.get("from", 1)) for p in plays))
            return Line(name, FAULT, bar, f"The track {t['name']!r} plays the song's own drums from bar {bar}: the drums must all be new. Read from the score.")
    if "drums" not in r.material.parts:
        return Line(name, MISSING, None, "The song has no separate drum part to compare with.")
    if _no_drums_of_its_own(r):
        return Line(name, MISSING, None, NO_DRUMS)
    if not r.takes:
        return Line(name, OK, None, "Nothing of the song is taken, so none of its drums.")
    rows = [x for x in _takes_read(r) if x[3]["state"] != "not read"]
    if not rows:
        return Line(name, MISSING, None, "No take has enough places where the song's drums strike to be read.")
    bar, t, (a, b), got = max(rows, key=lambda x: ((OK, UNSURE, FAULT).index(x[3]["state"]), x[3].get("share") or 0))
    if got["state"] == OK:
        return Line(name, OK, None, "No take carries old drums by the material's verdict on its own audio. The remix is read again after its render.")
    return Line(name, UNSURE, bar, f"The take at bar {bar} (track {t['name']!r}, song bars {a:g} to {b:g}) may carry old drums: by the material's verdict on "
                "this piece alone, before any render. What else plays can cover them, so the finished mix decides; where it refuses, take another place that "
                "holds the same, or high-pass it." + _also(list(dict.fromkeys(
                    f"the take at bar {x} (track {u['name']!r}, song bars {c:g} to {d:g})" for x, u, (c, d), g in rows
                    if g["state"] in (FAULT, UNSURE) and (u["name"], c, d) != (t["name"], a, b)))))


def _builds_from_score(r: _Remix) -> Line:
    builds = [s for s in r.sections if s["kind"] == "build" and s["to"] - s["from"] >= 2]
    if not builds:
        return Line("builds", MISSING, None, "The score writes no build section.")
    problems, doubts, seen, told = [], [], {}, []
    for s in builds:
        a, b = int(s["from"]), int(s["to"])
        hole = any(f["kind"] == "silence" and a < f["to"] and f["from"] < b for f in r.score.get("fx") or [])
        found, maybe, effects = _build_written(r, s, hole, seen, told)
        problems += found
        doubts += maybe
        kinds = {w for m in buildups.builds_in(r.score) if a <= m["from"] < b for w in m["ingredients"]}
        told.append({"from": a, "bars": b - a, "made": set(effects) | kinds})
    marked = buildups.builds_in(r.score)
    problems += [(int(two["from"]), why) for k, two in enumerate(marked) for one in marked[:k] if (why := buildups.need_different(one, two))]
    said = problems + doubts
    return Line("builds", FAULT if problems else UNSURE if doubts else OK, said[0][0] if said else None,
                ("; ".join(t for _, t in said) + "." if said else "The builds are long enough, grow, are not dry and differ.")
                + " Read from the score; how their level and lows run is read after the render.")


def _bass_written(r: _Remix) -> Line:
    """Is a bass written under every bar that has a beat or the singer? ``low_runs`` reads how much of it is heard."""
    beats: dict[int, int] = {}
    low: set[int] = set()
    sung: set[int] = set()
    for t in r.tracks(lambda t: "sound" in t and r.role(t) in ("kick", "snare", "hats", "percussion")):
        for x in r.drum_hits(t):
            k = int(r.bar_at(x + 1e-3))
            beats[k] = beats.get(k, 0) + 1
    for t in r.tracks(lambda t: "sound" in t and r.role(t) == "bass"):
        for n in r.notes(t, every=True):
            a = n.start / r.rate / r.bar_s + 1
            b = a + max(getattr(n, "length", 1), 1) / r.rate / r.bar_s
            low.update(range(int(a + 1e-3), int(math.ceil(b - 1e-3))))
    voice = None
    for t, p in r.takes:
        (a, b), stretch = p["take"], p.get("stretch", 1)
        bars = range(int(p["at"]), int(math.ceil(p["at"] + (b - a) * stretch - 1e-6)))
        if t["part"] == "bass":
            low.update(bars)
        elif t["part"] == "drums":
            beats.update({k: beats.get(k, 0) + 2 for k in bars})
        elif t["part"] in VOICE_PARTS:                      # where the take itself sings, by the voice part's own audio
            if voice is None:
                voice = _sung(r.material.take("voice", 1, r.material.bars + 1, r.material.bpm).mean(axis=1), r.material.rate)
            bar_100 = 240.0 / r.material.bpm * 100
            for k in bars:
                x = a + (k - p["at"]) / stretch
                part = voice[int((x - 1) * bar_100):int((min(x + 1 / stretch, b) - 1) * bar_100)]
                if len(part) and part.mean() >= SUNG_BAR:
                    sung.add(k)
    wrong, thin, read = [], [], 0
    for s in r.sections:
        bars = range(int(s["from"]), int(s["to"]))
        if s["kind"] == "build" or "no bass" in str(s.get("why") or "").lower():
            continue
        if s["kind"] in ("intro", "outro") and not (bars and len(sung & set(bars)) >= 0.25 * len(bars)):     # as ``_low_runs``
            bars = range(max(bars.start, 1 + MIX_BARS), min(bars.stop, int(r.score["bars"]) + 1 - MIX_BARS))
            if not bars:
                continue
            s = {**s, "from": bars.start, "to": bars.stop}
        beat = sum(beats.get(k, 0) for k in bars) >= 2 * len(bars)
        singer = len(bars) > 0 and len(sung & set(bars)) >= 0.25 * len(bars)
        if not (beat or singer):
            continue
        read += 1
        need = [k for k in bars if k in sung or beats.get(k, 0) >= 2]
        gone = [k for k in need if k not in low]
        if need and len(gone) * 2 > len(need):
            wrong.append((s, gone))
        elif gone:
            thin.append((s, gone))
    if not read:
        return Line("low_runs", MISSING, None, "No section with a beat or the singer is written.")
    told = "; ".join(f"{s['name']} (bar {int(s['from'])}): no bass in bars {_bar_names(gone)}" for s, gone in wrong + thin)
    state = FAULT if wrong else UNSURE if thin else OK
    return Line("low_runs", state, int((wrong + thin)[0][0]["from"]) if wrong or thin else None,
                (f"{told}. Write the bass there, or say \"no bass\" in the section's why." if told else "A bass is written under every section with a beat or the "
                 "singer.") + " Read from the score; how much of it is heard is read after the render.")


def from_score(score: dict, material) -> list[Line]:
    """The lines the score alone can answer (``score``: written out), in seconds and with no render: what is a fault here is a
    fault after it too, so it is said before a render or a mend is spent. The takes' own audio is read; nothing is rendered."""
    remix = _FromScore(score, material)
    out = []
    for name, line_of in (("stems", _LINES["stems"]), ("voice_present", _voice_written), ("notes_in_key", _notes_in_key), ("old_drums", _old_drums_written), ("builds", _builds_from_score),
                          ("low_runs", _bass_written), ("lyrics_kept", _lyrics_kept), ("melody_notes", _melody_notes), ("singer_key", _singer_key),
                          ("tempo", _tempo), ("mangled", _LINES["mangled"]), ("throws", _LINES["throws"])):
        try:
            line = line_of(remix)
            if line.state == FAULT and SOURCES[line.name][0] == GUESS:
                line = Line(line.name, UNSURE, line.bar, line.text + WARNS)
            out.append(line)
        except Exception as exc:  # noqa: BLE001 - one line that breaks must not take the others with it; it is said
            out.append(_stopped(name, exc))
    return out

