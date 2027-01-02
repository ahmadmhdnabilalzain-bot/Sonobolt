"""Sampled one-shot drums and hand percussion from free files, plugged in as ``hit.<name>`` "drum" sounds.

    python -m djai.lean.producer.packs fetch           # the files (nothing is in Git)
    python -m djai.lean.producer.sounds_hits           # every sound: ready or not, its words

For the producer's brief, ``compact(sound_registry.manual())`` puts one line a family where the ``hit.`` lines stood, and
``line(name)`` gives the whole line of one sound when he asks.

Which files make which sound is the table ``hits.json`` beside this module: for each sound its role, its layers from soft to
hard (each a list of takes), and one line of words made from measurements (``measure`` and ``describe``). Licences and
credits are the packs' (``packs``). Most of the electronic drums were synthesised by their maker, not recorded: the words say
which.

As it is loaded a file is made fit for the grid and the mix (the pinned file itself stays as published): a file with
rumble under 10 Hz is cut under 25 Hz (others are not filtered: the phase of a kick stays), the sides under 150 Hz are
folded to the middle, and a **quiet** lead-in is shortened so that the sound's
steepest rise comes ``LEAD_S`` after its start. Quiet means 12 dB under the hit: a clap's first bursts, a shaker's stroke
and a drum whose level only ripples are the sound itself and stay, though a timer that looks for the steepest rise (the
studio's checks do) reads them late.

A hit plays the layer its velocity asks for, takes the takes in turn, and, where there is only one file, differs a little in
level and pitch from the one before. Every file is put at the same peak, so ``velocity`` alone sets how loud a hit is.
``tune`` moves it in semitones, ``decay`` shortens its ring. ``length`` and ``pitch`` of an event are ignored.
"""
from __future__ import annotations

import json
import re
from collections.abc import Sequence
from functools import lru_cache, partial
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfilt, sosfilt_zi

from . import drum_maker, packs, sound_registry
from .sound_registry import Event, Param, Sound

TABLE = Path(__file__).with_name("hits.json")
PEAK = 10 ** (-1 / 20)
MAX_SECONDS = 6.0
LEAD_S = 0.012                  # what is left before the steepest rise where a quiet lead-in is cut
LEAD_QUIET = 10 ** (-12 / 20)   # quiet: its highest sample this far under the hit's
RUMBLE = 10 ** (-30 / 10)       # share of a file's energy under 10 Hz from which it is filtered
PARAMS = {"tune": Param(-12, 12, 0), "decay": Param(0.05, 1, 1)}      # semitones; under 1 the ring is cut short
CENTRED = ("kick", "snare")      # these roles sit in the middle, whatever the microphones did


# ---- what is measured of a file, and the words made of it -------------------------------------------------------------------

def measure(x: np.ndarray, rate: int) -> dict:
    """Of one hit ``(frames, channels)`` as published: ms from its start to its loudest (``attack``), until it stays 20 and
    45 dB under that (``body``, ``tail``), its brightness (``centroid`` Hz over the body), the share under 120 Hz (``low``),
    the strongest note under 1.2 kHz after the click (``note`` Hz) with the share of energy at it (``tone``, under 0.4 is no
    clear note), the quietest 20 ms under the peak (``floor`` dB: noise or a cut tail) and runs of full-scale samples
    (``clipped``). Spectra of one channel sum; says nothing about room, character or how good it sounds."""
    x = x[:, None] if x.ndim == 1 else x
    peak = float(np.abs(x).max()) if x.size else 0.0
    if peak < 1e-4:
        raise ValueError("silent")
    full = np.abs(x).max(axis=1) >= 0.9995
    edges = np.flatnonzero(np.diff(np.concatenate(([0], full.astype(np.int8), [0]))))
    mono = x.mean(axis=1)
    m = mono / max(float(np.abs(mono).max()), 1e-9)
    m = m[int(np.argmax(np.abs(m) > 0.02)):]
    hop, win = rate // 1000, 5 * (rate // 1000)
    total = np.concatenate(([0.0], np.cumsum(np.square(np.concatenate((m, np.zeros(win)))))))
    at = np.arange(0, len(m), hop)
    env = 10 * np.log10((total[at + win] - total[at]) / win + 1e-12)
    top = int(np.argmax(env))
    env -= env[top]
    last = lambda db: int(np.flatnonzero(env >= db)[-1])
    body = last(-20)
    seg = m[: (body + 5) * hop]
    fade = len(seg) // 8
    seg = seg * np.concatenate((np.ones(len(seg) - fade), np.hanning(2 * fade)[fade:]))
    n = max(len(seg), 1 << 16)
    spec = np.abs(np.fft.rfft(seg, n)) ** 2
    hz = np.fft.rfftfreq(n, 1 / rate)
    note = tone = 0.0
    head = m[int(0.02 * rate): int(0.30 * rate)]
    if len(head) > 2000:
        sp = np.abs(np.fft.rfft(head * np.hanning(len(head)), 1 << 17)) ** 2
        f = np.fft.rfftfreq(1 << 17, 1 / rate)
        band = np.flatnonzero((f >= 30) & (f < 1200))
        note = float(f[band[np.argmax(sp[band])]])
        tone = float(sp[(f > note * 0.94) & (f < note * 1.06)].sum() / max(sp.sum(), 1e-20))
    w = rate // 50
    quiet = np.sqrt(np.convolve(mono ** 2, np.ones(w) / w, "valid")[::w]).min() if len(mono) > w else 0.0
    return {"attack": top, "body": body, "tail": last(-45), "centroid": round(float((hz * spec).sum() / spec.sum())),
            "low": round(float(spec[hz < 120].sum() / spec.sum()), 2), "note": round(note), "tone": round(tone, 2),
            "floor": round(float(20 * np.log10(quiet / peak + 1e-9))), "clipped": int(sum(edges[1::2] - edges[::2] >= 3))}


def describe(what: str, facts: dict, how: str, layers: Sequence[Sequence] = ((0,),), *, pitched: bool = True,
             swell: bool = True) -> str:
    """One line of words from the measurements of the hardest take: length, brightness, note and attack."""
    body = facts["body"]
    long_ = "very short" if body < 90 else "short" if body < 220 else "medium" if body < 400 else "long"
    c = facts["centroid"]
    bright = "bassy" if c < 150 else "dark" if c < 600 else "warm" if c < 2000 else "mid-bright" if c < 6000 else "bright"
    words = [f"{long_} {bright} {what}", f"rings {body / 1000:.2f} s"]
    if pitched and facts["note"] and facts["tone"] >= 0.4:
        words.insert(1, f"{facts['note']} Hz")
    if facts["attack"] <= 6:
        words.append("sharp attack")
    elif swell and facts["attack"] >= 40:
        words.append(f"swells in {facts['attack']} ms")
    takes = max(len(v) for v in layers)
    if len(layers) > 1:
        words.append(f"{len(layers)} strengths")
    if takes > 1:
        words.append(f"{takes} takes")
    return ", ".join(words) + f" ({how})"


# ---- playing ----------------------------------------------------------------------------------------------------------------

def _highpass(x: np.ndarray, hz: float, rate: int, order: int = 4) -> np.ndarray:
    """Minimum phase, so nothing comes before the hit; started as if the first sample had always been there, so no step."""
    sos = butter(order, hz, "highpass", fs=rate, output="sos")
    zi = sosfilt_zi(sos)
    return sosfilt(sos, x, axis=0, zi=zi * x[0] if x.ndim == 1 else zi[:, :, None] * x[0])[0]


def _steepest(mono: np.ndarray, rate: int) -> int:
    """The frame where the level (3 ms RMS) climbs fastest."""
    n = int(0.003 * rate)
    env = np.sqrt(np.maximum(uniform_filter1d(mono ** 2, n, mode="constant"), 0))
    return int(np.argmax(env - np.concatenate((np.zeros(n), env[:-n]))))


@lru_cache(maxsize=256)
def _load(path: str, rate: int, cents: int, centred: bool, safe: bool = True) -> np.ndarray:
    """A file as ``(frames, 2)``: at ``rate``, moved by ``cents``, no rumble, narrow in the bass, silence and a long
    lead-in cut, peak -1 dBFS; ``safe``: cured of what cancels in mono (a kit cures what it makes)."""
    x, sr = sf.read(path, dtype="float64", always_2d=True)
    x = x[:, :2]
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    if centred:
        x = np.repeat(x.mean(axis=1, keepdims=True), 2, axis=1)
    elif len(x) > 64:
        side = _highpass((x[:, 0] - x[:, 1]) / 2, 150, sr, order=6)
        mid = x.mean(axis=1)
        x = np.stack((mid + side, mid - side), axis=1)
    ratio = 2 ** (cents / 1200)
    if sr != rate or cents:
        import soxr      # deferred: only resampling needs it

        x = soxr.resample(x, sr * ratio, rate, quality="VHQ")
    energy = np.abs(np.fft.rfft(x, len(x) + rate // 5, axis=0)) ** 2
    if energy[: 10 * (len(x) + rate // 5) // rate + 1].sum() > RUMBLE * energy.sum():
        x = _highpass(x, 25, rate)
    if safe:
        x = drum_maker.mono_safe(x, rate)           # before the lead-in is judged, so that the cut is made on what plays
    level = np.abs(x).max(axis=1)
    peak = float(level.max()) if level.size else 0.0
    if peak <= 0:
        return np.zeros((1, 2), np.float32)
    first = int(np.argmax(level > peak * 0.01))
    start = max(0, first - rate // 1000)
    cut = first + _steepest(x.mean(axis=1)[first:first + rate // 4], rate) - int(LEAD_S * rate)
    late = cut > start and float(level[start:cut].max()) < LEAD_QUIET * float(level[first:first + rate * 3 // 20].max())
    if late:
        start = cut
    end = int(np.flatnonzero(level > peak * 0.001)[-1]) + 1
    out = x[start:min(end, start + int(MAX_SECONDS * rate))] * (PEAK / peak)
    if late:
        into = min(len(out), int(0.003 * rate))
        out[:into] *= np.linspace(0.0, 1.0, into)[:, None]
    out *= PEAK / max(float(np.abs(out).max()), 1e-9)        # what was cut may have held the peak
    if np.abs(out[0]).max() > 0.01:                          # a take that opens in mid-air clicks: half a millisecond in
        into = min(len(out), rate // 2000)
        out[:into] *= np.linspace(0.0, 1.0, into)[:, None]
    fade = min(len(out) // 2, int((0.15 if len(out) >= int(MAX_SECONDS * rate) else 0.005) * rate))
    if fade:
        out[-fade:] *= np.linspace(1.0, 0.0, fade)[:, None]
    if safe:                    # spaced microphones cancel when folded together; after the fades, which take the click
        out = drum_maker.mono_safe(out, rate)                                   # both channels shared
        out *= PEAK / max(float(np.abs(out).max()), 1e-9)                    # every file at the same peak, as ever
    return out.astype(np.float32)


def _decayed(x: np.ndarray, decay: float, rate: int) -> np.ndarray:
    if decay >= 1:
        return x
    keep = max(int(len(x) * decay), min(len(x), rate // 50))
    out = x[:keep].copy()
    fade = max(1, int(keep * 0.4))
    out[-fade:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, fade)))[:, None].astype(np.float32)
    return out


def make(events: Sequence[Event], rate: int, values: dict, *, entry: dict, folder: str | Path | None = None) -> np.ndarray:
    """The whole part of one sound, frame 0 at time 0."""
    layers, every = entry["layers"], packs.packs()
    kick = entry["role"] == "kick"
    parts = []
    for ev in events:
        takes = layers[min(int(max(ev.velocity, 0.0) * len(layers)), len(layers) - 1)]
        pack, file = takes[ev.nth % len(takes)]
        vary = np.random.default_rng([ev.nth, len(file)])
        single = len(takes) == 1
        cents = int(round(100 * values.get("tune", 0.0))) + (int(vary.integers(-2, 3)) * 4 if single and not kick else 0)
        gain = ev.velocity ** 1.5 * 10 ** (float(vary.uniform(-1, 1)) * (0.25 if kick else 0.6 if single else 0.3) / 20)
        x = _load(str(every[pack].path(file, folder)), rate, cents, entry["role"] in CENTRED)
        if entry["role"] == "snare":                     # claps too: no tips far over the hit (a stray one in a recording)
            x = drum_maker.tame(x, rate)
        if entry.get("clap"):                            # every clap at one loudness, so that one stands in for another
            x = drum_maker.set_loud(x, rate)
        parts.append((max(0, int(round(ev.start * rate))), _decayed(x, values.get("decay", 1.0), rate), gain))
    out = np.zeros((max((at + len(x) for at, x, _ in parts), default=0), 2), np.float32)
    starts = sorted({at for at, _, _ in parts})
    for at, x, gain in parts:
        after = next((s for s in starts if s > at), None) if entry["role"] == "hats" else None
        if after is not None and after - at < len(x):       # one pair of cymbals: the next stroke ends this one
            x = np.array(x[: after - at])
            n = min(len(x), int(0.006 * rate))
            x[len(x) - n:] *= np.linspace(1.0, 0.0, n, dtype=np.float32)[:, None]
        out[at:at + len(x)] += x * np.float32(gain)
    return out


def files_of(entry: dict) -> list[tuple[str, str]]:
    return [(pack, file) for takes in entry["layers"] for pack, file in takes]


def _here(entry: dict) -> bool:
    every = packs.packs()
    return all(pack in every and every[pack].here(file) for pack, file in files_of(entry))


def table() -> dict[str, dict]:
    return json.loads(TABLE.read_text(encoding="utf-8"))


def _register() -> None:
    every = packs.packs()
    for name, e in table().items():
        licences = sorted({every[p].files[f].license for p, f in files_of(e)})
        sound_registry.register(Sound(
            name=name, kind="drum", role=e["role"], words=e["words"], make=partial(make, entry={**e, "clap": "clap" in name}),
            licence=f"{', '.join(licences)} ({', '.join(sorted({p for p, _ in files_of(e)}))})", params=PARAMS,
            ready=partial(_here, e)))


_register()


# ---- what the producer reads -------------------------------------------------------------------------------------------------

FAMILIES = (      # heading, the first word of the names in it
    ("kicks (note, length)", ("kick",)), ("claps, snares, rim, snaps", ("clap", "snare", "rim", "snap")),
    ("hats", ("hat", "ohat")), ("rides, crashes", ("ride", "crash", "china")),
    ("shakers, tambourines", ("shaker", "cabasa", "maracas", "tambourine")),
    ("Arabic: darbuka, frame drum, finger cymbal", ("darbuka", "darbuka2", "frame", "finger")),
    ("hand drums", ("djembe", "conga", "bongo", "cajon", "stomp")), ("tabla (Indian)", ("tabla",)),
    ("bells, wood", ("cowbell", "agogo", "claves", "woodblock", "triangle", "guiro", "castanets", "slit")),
    ("electronic toms and percussion", ("tom", "perc")),
)
KEY = ("hit.kick_house", "hit.kick_tech", "hit.kick_festival", "hit.kick_dembow", "hit.clap_tight", "hit.hat_tight",
       "hit.ohat_club", "hit.darbuka_dum", "hit.darbuka_tek", "hit.conga", "hit.crash_club")      # told in full


def family(name: str) -> int:
    first = name.split(".", 1)[1].split("_")[0]
    return next(i for i, (_, firsts) in enumerate(FAMILIES) if first in firsts)


def _tag(entry: dict) -> str:
    """A word or two of a sound's line: its note where it has one, and how long it rings."""
    note = re.search(r", (\d+) Hz,", entry["words"])
    rings = float(re.search(r"rings ([\d.]+) s", entry["words"])[1])
    return (f"{note[1]}Hz " if note else "") + f"{rings:g}s"


def grouped() -> str:
    """The ready sounds of this module: one line a family, the ``KEY`` ones in their full words below."""
    ready = {n: e for n, e in table().items() if _here(e)}
    if not ready:
        return ""
    rows = ["SAMPLED ONE-SHOTS (drums; each takes values \"tune\" -12 to 12 semitones and \"decay\" 0.05 to 1). After a name: "
            "note and seconds it rings. * = a real instrument recorded, the others electronic."]
    for i, (heading, _) in enumerate(FAMILIES):
        names = [f"{n}{'*' if e['how'] == 'recorded' else ''} {_tag(e)}" for n, e in ready.items() if family(n) == i]
        if names:
            rows.append(f"- {heading}: " + ", ".join(names))
    rows += [f"- {n}: {ready[n]['words']}" for n in KEY if n in ready]
    return "\n".join(rows)


def compact(manual: str) -> str:
    """``sound_registry.manual()`` with the long ``hit.`` lines replaced by ``grouped``; the ``*`` is not part of a name."""
    rest = [x for x in manual.splitlines() if not x.startswith("- hit.")]
    return "\n".join(rest + [g for g in [grouped()] if g])


def line(name: str) -> str:
    """The registry's whole line of one ready sound, of any family; ``ValueError`` when there is none."""
    sound = sound_registry.sounds().get(name.rstrip("*"))
    if sound is None or not sound.ready():
        raise ValueError(f"there is no sound {name!r}")
    return next(x for x in sound_registry.manual(everything=True).splitlines() if x.startswith(f"- {sound.name} ("))


def main() -> None:
    import sys

    for name, e in table().items():
        sys.stdout.write(f"{'ready  ' if _here(e) else 'missing'} {name} ({e['role']}): {e['words']}\n")


if __name__ == "__main__":
    main()
