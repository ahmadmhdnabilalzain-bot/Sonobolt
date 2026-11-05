"""End-of-phrase fills: clap/snare rolls, tom and percussion fills, short sweeps.

DJ edits and record-pool versions mark a major join (end of the 8-bar intro ->
song, end of a pasted chorus -> verse, a transition) with a small fill in the
last half beat, beat or bar of the phrase. This module renders those fills and
mixes them under one hard rule from the DJ: **every fill ends exactly on the
next downbeat** (the "one"); nothing is written at or after that frame.

* ``make_fill(kind, beat_s, rate, ...) -> (pcm, meta)`` renders a fill of
  exactly ``length_beats`` beats (or of the given beat times, for songs whose
  tempo drifts). Rolls sit on a 1/32-note grid locked to the beat (1/8 notes
  only in the first half of a 4-beat build), accelerate from 1/16 to 1/32,
  crescendo, are humanised a little (seeded: same seed -> same samples), and the
  last hit is one 1/32 (or 1/16 for toms) before the downbeat with its tail
  faded to exactly zero on the last frame.
* ``place_fill(target, fill, end_frame, ...)`` high-passes the fill (200 Hz, so
  it never fights the kick/bass; snares 450, bongos 400, toms 250), starts from
  a level floor against the music's short-term RMS (-12 dB, sweeps -15 dB),
  then auto-raises it until ``audibility`` says it pokes out of the music by
  +5 dB in its best critical-band region on the last hits (also through a
  phone-speaker simulation), capped so its full-band RMS stays >= 2 dB under
  the music and the summed peak <= the music's peak + 1 dB. It is added so
  that its last frame is ``end_frame - 1``.
* ``audibility(fill, music, rate)`` is the objective check (v1 fills at a flat
  -12 dB were inaudible on a phone; this measure is why v2 is louder).
* ``choose_fill(context, bpm, energy, seed)`` picks a kind/length/level that
  suits the join and the style (house/Afro house: claps and bongos; pop: snare
  rolls and toms).

Sounds come from the CC0 sample library (``djai.lean.sounds``) when one is given
(round robins and velocity layers are used, so a roll does not machine-gun one
sample); without a library every voice is synthesized from seeded noise and
sines, so the module and its tests run anywhere. Sweeps are rendered with
``djai.lean.fx.render_fx``.

Limits: style matching is a rule of thumb from genre/BPM, not a classifier;
nobody has signed off the sound of these fills by listening yet.
"""
from __future__ import annotations

import os
import re
import zlib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from . import SAMPLE_RATE
from . import fx as _fx

FILL_KINDS = ("clap_roll", "snare_roll", "tom_fill", "perc_fill", "sweep", "clap_roll+sweep")
KINDS = FILL_KINDS + ("auto",)
LENGTHS = (0.5, 1.0, 2.0, 4.0)
CONTEXTS = ("intro_end", "chorus_to_verse", "outro", "transition")

DEFAULT_LEVEL_DB = -12.0      # fill (loudest 200 ms window RMS) re music short-term RMS
SWEEP_LEVEL_DB = -15.0        # sweeps are broadband and sustained: sit lower than hits
DEFAULT_LEVELS = {"clap_roll": DEFAULT_LEVEL_DB, "snare_roll": DEFAULT_LEVEL_DB,
                  "tom_fill": DEFAULT_LEVEL_DB, "perc_fill": DEFAULT_LEVEL_DB,
                  "sweep": SWEEP_LEVEL_DB, "clap_roll+sweep": DEFAULT_LEVEL_DB}
HP_HZ = 200.0                 # high-pass before mixing: no kick/bass content
TOM_HP_HZ = 250.0             # toms: below this a phone plays nothing anyway
KIND_HP_HZ = {"tom_fill": TOM_HP_HZ, "snare_roll": 450.0, "perc_fill": 400.0}  # thin, crisp rolls
FILL_WINDOW_S = 0.2           # window for the fill's loudest-window RMS
REF_PAD_S = 0.5               # music reference = fill span + this much before it
PEAK_CAP_REL = 0.5            # silent reference only: fill peak <= 0.5 (-6 dBFS)
SUM_PEAK_DB = 1.0             # music + fill peak <= music peak + 1 dB (never drives the master)
CREST_DB = 12.0               # fill transients limited to this far above its loudest-200 ms RMS
TAME_S = 0.004                # limiter gain smoothing (min + moving-average window)
PRESENCE = {"snare_roll": (3000.0, 6.0), "perc_fill": (2500.0, 6.0), "tom_fill": (2000.0, 6.0),
            "clap_roll": (3000.0, 2.0), "clap_roll+sweep": (3000.0, 2.0)}   # (Hz, dB) high shelf

# audibility (see ``audibility``)
BARK_EDGES = (300, 400, 510, 630, 770, 920, 1080, 1270, 1480, 1720, 2000, 2320, 2700,
              3150, 3700, 4400, 5300, 6400, 7700)
REGION_BANDS = 3              # adjacent critical bands per region (~half an octave)
MIN_FILL_SHARE = 0.05         # a region must hold >= 5 % of the fill's energy
AUDIBLE_TARGET_DB = 5.0       # place_fill aims the fill this far above the music in its region
AUDIBLE_MIN_DB = 3.0          # ``audible`` needs at least this (last half beat; sweeps last beat)
FULLBAND_MAX_DB = -2.0        # ... while its full-band RMS stays this far below the music
PHONE_FULLBAND_MAX_DB = 0.0   # ... and, through the phone simulation, not above it
JOIN_FULLBAND_MAX_DB = -1.0   # edit joins (a deliberate "hey, new section"): a little more room,
                              # still under the music and 2 dB below the ears' "dominant" mark
AUDIT_MIN_S = 0.12
MUSIC_NOVELTY_ROOM_DB = 0.5    # where the music itself changes past the cap, a fill may add this much
MAX_BOOST_DB = 20.0           # auto-raise at most this far above the level floor
PHONE_HP_HZ, PHONE_LP_HZ = 300.0, 8000.0
SILENT_REF_RMS = _fx.SILENT_REF_RMS
HUMANIZE_MS = 1.5             # max timing jitter (hits only move earlier near the end)
VEL_JITTER = 0.06
END_FADE_S = 0.003
SWEEP_UNDER_ROLL_DB = -6.0    # sweep level re the roll in "clap_roll+sweep"


# --------------------------------------------------------------------------- #
# timing: beat axis and roll grids
# --------------------------------------------------------------------------- #

def _beat_axis(length_beats: float, beat_s: float, rate: int, beat_times=None):
    """(frames, u -> frame) for a fill of ``length_beats`` beats ending on a
    downbeat. ``u`` = beats from the fill start. With ``beat_times`` (seconds,
    ascending, the LAST entry = the downbeat the fill ends on) each beat keeps
    its own length (per-bar tempo); otherwise every beat is ``beat_s`` long."""
    L = float(length_beats)
    if beat_times is None:
        bf = float(beat_s) * rate
        return int(round(L * bf)), (lambda u: np.asarray(u, float) * bf)
    bt = np.asarray(beat_times, dtype=float)
    need = int(np.ceil(L)) + 1
    if bt.size < need:
        raise ValueError(f"need {need} beat times (ending on the downbeat) for {L} beats")
    bt = bt[-need:]
    if np.any(np.diff(bt) <= 0):
        raise ValueError("beat_times must be strictly increasing")
    idx = np.arange(-(need - 1), 1, dtype=float)          # beats relative to the downbeat
    t0 = float(np.interp(-L, idx, bt))
    frames = int(round((bt[-1] - t0) * rate))
    return frames, (lambda u: (np.interp(np.asarray(u, float) - L, idx, bt) - t0) * rate)


def roll_grid(length_beats: float, style: str = "accel") -> np.ndarray:
    """Hit positions in beats from the fill start (all on the 1/32-note grid).

    ``accel``: 1/16 -> 1/32 (a 4-beat build starts in 1/8 notes);
    ``straight``: 1/16 notes with a 1/32 pair at the end (house clap roll);
    ``toms``: 1/16 notes (1/32 for half a beat). The last hit is always one step
    before the end, so its transient is over before the downbeat."""
    L = float(length_beats)
    if style == "toms":
        segs = [(0.0, L, 0.125 if L <= 0.5 else 0.25)]
    elif style == "straight":
        segs = [(0.0, L - 0.25, 0.25), (L - 0.25, L, 0.125)]
    elif L <= 0.5:
        segs = [(0.0, 0.25, 0.25), (0.25, L, 0.125)]
    elif L <= 1.0:
        segs = [(0.0, 0.5, 0.25), (0.5, L, 0.125)]
    elif L <= 2.0:
        segs = [(0.0, L - 1.0, 0.25), (L - 1.0, L, 0.125)]
    else:
        segs = [(0.0, L - 2.0, 0.5), (L - 2.0, L - 1.0, 0.25), (L - 1.0, L, 0.125)]
    out = []
    for a, b, step in segs:
        n = int(round((b - a) / step))
        out.extend(a + step * np.arange(max(0, n)))
    return np.round(np.asarray(out, float) * 32) / 32       # exact 1/32-beat multiples


# --------------------------------------------------------------------------- #
# voices: library samples or synthesized fallbacks
# --------------------------------------------------------------------------- #

def default_library():
    """``SoundLibrary`` at ``$DJAI_SOUND_LIB`` if that is set and exists, else None."""
    root = os.environ.get("DJAI_SOUND_LIB")
    return _open_library(root) if root else None


def _open_library(library):
    if library is None:
        return None
    if hasattr(library, "entries_for"):
        return library
    p = Path(library)
    if not (p / "manifest.json").exists():
        return None
    return _cached_lib(str(p.resolve()))


@lru_cache(maxsize=4)
def _cached_lib(root: str):
    from .sounds import SoundLibrary
    return SoundLibrary(root)


_SAMPLES: dict = {}


def _load_sample(lib, entry, rate: int) -> np.ndarray:
    """Library one-shot as (n, 2) float64, at most 0.6 s, 10 ms end fade (cached)."""
    key = (str(lib.root), entry.path, int(rate))
    x = _SAMPLES.get(key)
    if x is None:
        x = lib.load(entry, rate).astype(np.float64)
        x = x[: int(min(len(x), 0.6 * rate))].copy()
        f = min(len(x), max(2, int(0.01 * rate)))
        x[-f:] *= np.cos(0.5 * np.pi * np.arange(1, f + 1) / f)[:, None] ** 2
        if len(_SAMPLES) > 512:
            _SAMPLES.clear()
        _SAMPLES[key] = x
    return x


# Sample groups, best first. Each pattern selects one drum (all its velocity
# layers and round robins) by entry name.
CLAP_GROUPS = {"house": (r"__clap_house_\d+$", r"__claps_clap_rr\d+$"),
               "pop": (r"__claps_clap_rr\d+$", r"__clap_house_\d+$"),
               "urban": (r"__claps_clap_rr\d+$", r"__clap_house_\d+$")}
SNARE_GROUPS = {"pop": (r"swirly-drums__snare_main_snare_hit_", r"sonic-pi__drum_snare_(?:hard|soft)$"),
                "house": (r"__snare_synth_house_", r"__snare_drum_modern_1_snare2_hitsn_"),
                "urban": (r"__snare_synth_808_", r"__sn_dolf$")}
TOM_KITS = ((r"tom_vhi_", r"tom_mhi_", r"tom_xmed_", r"tom_mlow_"),      # no floor tom: inaudible on phones
            (r"gogodze-phu-vol-ii__th_", r"gogodze-phu-vol-ii__tm_", r"gogodze-phu-vol-ii__tl_"),
            (r"__drum_tom_hi_hard", r"__drum_tom_mid_hard", r"__drum_tom_lo_hard"))
PERC_KITS = ((r"__hbongo_", r"__lbongo_", r"__conga_conga_hitn_", r"__conga_tumba_hitn_"),
             (r"__bongos_bongoh_hit1_", r"__bongos_bongol_hit1_", r"__conga_quinto_hitn_",
              r"__conga_tumba_hitn_"))
_CATS = {"clap": ("clap",), "snare": ("snare",), "tom": ("tom",), "perc": ("perc_bongo", "perc_conga")}


@dataclass
class _Voice:
    """One drum: velocity layers (soft -> hard), each a list of round robins."""
    name: str
    layers: list        # list[list[np.ndarray (n, 2)]]
    names: list         # same shape, sample names
    source: str

    def pick(self, vel: float, k: int):
        li = int(round(np.clip(vel, 0, 1) * (len(self.layers) - 1)))
        rr = self.layers[li]
        return rr[k % len(rr)], self.names[li][k % len(rr)]


def _layer_num(name: str) -> int:
    m = re.search(r"_(?:vl|v)(\d+)", name)
    return int(m.group(1)) if m else 0


def _lib_voice(lib, cats, pattern: str, rate: int):
    ents = [e for c in cats for e in lib.entries_for(c)
            if re.search(pattern, e.name) and not e.name.startswith(("roll__", "scratch_"))]
    if not ents:
        return None
    by_layer: dict[int, list] = {}
    for e in sorted(ents, key=lambda e: e.name):
        by_layer.setdefault(_layer_num(e.name), []).append(e)
    keys = sorted(by_layer)
    layers = [[_load_sample(lib, e, rate) for e in by_layer[k]] for k in keys]
    names = [[e.name for e in by_layer[k]] for k in keys]
    label = re.sub(r"_(?:vl|v|rr)\d+|_\d+$", "", ents[0].name)
    return _Voice(label, layers, names, "library")


def _env(n, rate, tau, attack=0.0005):
    t = np.arange(n) / rate
    return np.clip(t / attack, 0, 1) * np.exp(-t / tau)


def _bandnoise(rng, n, lo, hi, rate):
    return sosfilt(butter(2, [lo, min(hi, 0.45 * rate)], "bandpass", fs=rate, output="sos"),
                   rng.standard_normal(n))


def _synth_hit(kind: str, rate: int, rng, pitch: float = 1.0) -> np.ndarray:
    """Synthesized fallback one-shots (mono -> slightly wide stereo)."""
    if kind == "clap":
        n = int(0.25 * rate)
        y = np.zeros(n)
        s = 0
        for i in range(3):
            seg = _bandnoise(rng, n - s, 900, 5000, rate) * _env(n - s, rate, 0.005)
            y[s:] += 0.8 * seg
            s += int(rate * 0.009 * rng.uniform(0.8, 1.2))
        y[s:] += _bandnoise(rng, n - s, 1000, 6000, rate) * _env(n - s, rate, 0.05)
    elif kind == "snare":
        n = int(0.3 * rate)
        t = np.arange(n) / rate
        body = (np.sin(2 * np.pi * 185 * pitch * t) + 0.5 * np.sin(2 * np.pi * 330 * pitch * t))
        y = 0.7 * body * _env(n, rate, 0.04) + _bandnoise(rng, n, 1500, 9000, rate) * _env(n, rate, 0.08)
    elif kind in ("tom", "perc"):
        n = int((0.45 if kind == "tom" else 0.25) * rate)
        t = np.arange(n) / rate
        f0 = (180.0 if kind == "tom" else 330.0) * pitch
        f = f0 * (1 + 0.35 * np.exp(-t / (0.03 if kind == "tom" else 0.01)))
        body = np.sin(2 * np.pi * np.cumsum(f) / rate) * _env(n, rate, 0.22 if kind == "tom" else 0.08, 0.001)
        slap = _bandnoise(rng, n, 1000, 5000, rate) * _env(n, rate, 0.006) * (0.3 if kind == "tom" else 0.6)
        y = body + slap
    else:
        raise ValueError(kind)
    y = y / (np.abs(y).max() + 1e-12)
    side = _bandnoise(rng, y.size, 2000, 12000, rate) * np.abs(y) * 0.1
    return np.stack((y + side, y - side), axis=1)


def _synth_voice(kind: str, rate: int, seed: int, pitch: float = 1.0, name: str = "") -> _Voice:
    rng = np.random.default_rng([int(seed) & 0xFFFFFFFF, zlib.crc32(f"{kind}{pitch}".encode())])
    rr = [_synth_hit(kind, rate, rng, pitch) for _ in range(4)]
    nm = name or f"synth_{kind}"
    return _Voice(nm, [rr], [[f"{nm}_rr{i + 1}" for i in range(4)]], "synth")


def _voices(drum: str, style: str, rate: int, seed: int, lib) -> list:
    """Voices for one fill: clap/snare -> [one voice]; tom/perc -> high .. low."""
    rng = np.random.default_rng([int(seed) & 0xFFFFFFFF, zlib.crc32(f"voices|{drum}|{style}".encode())])
    if lib is not None:
        if drum in ("clap", "snare"):
            groups = (CLAP_GROUPS if drum == "clap" else SNARE_GROUPS).get(style) or CLAP_GROUPS["pop"]
            order = list(groups) if rng.random() < 0.7 else list(groups[::-1])
            for g in order:
                v = _lib_voice(lib, _CATS[drum], g, rate)
                if v is not None:
                    return [v]
        else:
            kits = list(TOM_KITS if drum == "tom" else PERC_KITS)
            # kits are ordered bright -> dull (phone-audible first); others are fallbacks
            for kit in kits:
                vs = [_lib_voice(lib, _CATS[drum], g, rate) for g in kit]
                vs = [v for v in vs if v is not None]
                if len(vs) >= 2:
                    return vs
    if drum in ("clap", "snare"):
        return [_synth_voice(drum, rate, seed)]
    pitches = (1.4, 1.15, 0.9, 0.7) if drum == "tom" else (1.3, 0.95, 0.72, 0.55)
    return [_synth_voice(drum, rate, seed, p, f"synth_{drum}_{i}") for i, p in enumerate(pitches)]


# --------------------------------------------------------------------------- #
# rendering
# --------------------------------------------------------------------------- #

_LP = {}


def _darker(x: np.ndarray, rate: int) -> np.ndarray:
    sos = _LP.get(rate)
    if sos is None:
        sos = _LP[rate] = butter(2, 2500.0, "low", fs=rate, output="sos")
    return sosfilt(sos, x, axis=0)


def _style(style: str | None, bpm: float) -> str:
    """'house' | 'pop' | 'urban' from a genre name (or the BPM if unknown)."""
    g = (style or "").lower()
    if g in ("house", "afro_house", "afro", "amapiano", "deep_house", "tech_house"):
        return "house"
    if g in ("hip_hop", "trap", "reggaeton", "rnb", "urban", "dancehall"):
        return "urban"
    if g in ("pop", "rock", "edm", "dance"):
        return "pop"
    return "house" if 118.0 <= bpm <= 132.0 else "pop"


def _render_hits(frames, to_frame, grid, voice_idx, vels, voices, rate, rng, *,
                 humanize_ms, gate_iois, accents=None):
    """Mix one-shots at ``grid`` (beats) into an (frames, 2) float64 buffer."""
    out = np.zeros((frames, 2))
    nominal = np.round(to_frame(grid)).astype(int)
    nxt = np.append(nominal[1:], frames)
    hum = int(round(humanize_ms * 1e-3 * rate))
    onsets, used = [], []
    for j, (h, nx) in enumerate(zip(nominal, nxt)):
        d = int(rng.integers(-hum, hum + 1)) if hum else 0
        if j == len(nominal) - 1:
            d = min(d, 0)                                   # the last hit never moves later
        o = int(np.clip(h + d, 0, frames - 2))
        v = float(np.clip(vels[j] * (1 + VEL_JITTER * rng.uniform(-1, 1)), 0.05, 1.0))
        smp, name = voices[voice_idx[j]].pick(v, j)
        ioi = max(1, nx - h)
        gl = int(min(len(smp), max(gate_iois * ioi, 0.04 * rate), 0.45 * rate))
        y = smp[:gl]
        dark = (1.0 - v) * 0.6
        if dark > 0.02:
            y = (1 - dark) * y + dark * _darker(y, rate)
        y = y.copy()
        fo = max(2, gl // 2)
        y[-fo:] *= np.cos(0.5 * np.pi * np.arange(1, fo + 1) / fo)[:, None] ** 2
        pan = 0.12 * (1 if j % 2 else -1)
        g = np.array([np.sqrt(1 - pan), np.sqrt(1 + pan)]) * v
        m = min(gl, frames - o)
        out[o:o + m] += y[:m] * g
        onsets.append(o)
        used.append(name)
    return out, np.asarray(onsets), nominal, used


def _velocity(grid, L, v0, curve=1.6):
    last = max(grid[-1], 1e-9) if len(grid) else 1.0
    return v0 + (1 - v0) * (np.asarray(grid) / last) ** curve


def _tail_to_zero(x: np.ndarray, start: int) -> None:
    """Raised-cosine fade from ``start`` to the last frame (which becomes 0)."""
    n = len(x)
    start = int(np.clip(start, 0, n - 2))
    k = n - start
    x[start:] *= np.cos(0.5 * np.pi * np.arange(1, k + 1) / k)[:, None] ** 2
    x[-1] = 0.0


def _roll(drum, frames, to_frame, L, style, rate, rng, seed, lib, humanize_ms):
    gstyle = "straight" if (drum == "clap" and style == "house" and L >= 1 and rng.random() < 0.5) else "accel"
    grid = roll_grid(L, gstyle)
    voices = _voices(drum, style, rate, seed, lib)
    vel = _velocity(grid, L, 0.28 if L >= 1 else 0.45)
    x, on, nom, used = _render_hits(frames, to_frame, grid, np.zeros(len(grid), int), vel, voices,
                                    rate, rng, humanize_ms=humanize_ms, gate_iois=2.5)
    gap = frames - nom[-1]
    _tail_to_zero(x, nom[-1] + int(0.4 * gap))
    return x, dict(grid_beats=grid.tolist(), grid_style=gstyle, onsets=on.tolist(),
                   nominal_onsets=nom.tolist(), velocities=np.round(vel, 3).tolist(),
                   samples=used, source=voices[0].source, voices=[v.name for v in voices])


def _tom_fill(frames, to_frame, L, rate, rng, seed, lib, humanize_ms, style="pop"):
    grid = roll_grid(L, "toms")
    voices = _voices("tom", style, rate, seed, lib)
    nv = len(voices)
    idx = np.minimum(nv - 1, (np.arange(len(grid)) * nv) // max(1, len(grid)))   # high -> low
    vel = _velocity(grid, L, 0.6, 1.2)
    x, on, nom, used = _render_hits(frames, to_frame, grid, idx, vel, voices, rate, rng,
                                    humanize_ms=humanize_ms, gate_iois=4.0)
    gap = frames - nom[-1]
    _tail_to_zero(x, nom[-1] + int(0.5 * gap))
    return x, dict(grid_beats=grid.tolist(), grid_style="toms", onsets=on.tolist(),
                   nominal_onsets=nom.tolist(), velocities=np.round(vel, 3).tolist(),
                   samples=used, source=voices[0].source, voices=[v.name for v in voices])


def _perc_fill(frames, to_frame, L, rate, rng, seed, lib, humanize_ms, style="house"):
    """Afro-house style bongo/conga run: high/low alternation, beats on the low
    drum, and a 1/32 flurry rising low -> high into the downbeat."""
    if L <= 0.5:
        grid = roll_grid(L, "accel")
    else:
        grid = roll_grid(L, "straight") if L <= 1 else np.concatenate(
            [np.arange(0, L - 0.5, 0.25), L - 0.5 + 0.125 * np.arange(4)])
    grid = np.round(np.asarray(grid) * 32) / 32
    voices = _voices("perc", style, rate, seed, lib)
    nv = len(voices)
    pat = []
    flip = int(rng.integers(2))
    for j, u in enumerate(grid):
        if abs(u - round(u)) < 1e-9 and nv >= 3:
            pat.append(2 if nv == 3 or u % 2 == 0 else nv - 1)   # conga / tumba on the beat
        else:
            pat.append((j + flip) % 2)                      # high / low bongo
    tail = [nv - 1, min(2, nv - 1), 1, 0]                 # low -> high into the downbeat
    for k, vi in enumerate(tail[-min(len(grid), 4):][::-1]):
        if len(grid) >= 4:
            pat[len(grid) - 1 - k] = vi
    pat = np.minimum(np.asarray(pat), nv - 1)
    vel = _velocity(grid, L, 0.45, 1.3)
    vel = np.where(np.abs(grid - np.round(grid)) < 1e-9, np.minimum(1.0, vel + 0.12), vel)
    x, on, nom, used = _render_hits(frames, to_frame, grid, pat, vel, voices, rate, rng,
                                    humanize_ms=humanize_ms, gate_iois=3.0)
    gap = frames - nom[-1]
    _tail_to_zero(x, nom[-1] + int(0.45 * gap))
    return x, dict(grid_beats=grid.tolist(), grid_style="perc", onsets=on.tolist(),
                   nominal_onsets=nom.tolist(), velocities=np.round(vel, 3).tolist(),
                   samples=used, source=voices[0].source, voices=[v.name for v in voices])


SHORT_SWEEPS = ("suck_quick_hp", "suck_bp_zip", "up_white_hp_open", "up_white_bp_tight")   # bright: a beat is short
LONG_SWEEPS = ("up_white_bp_tight", "up_pink_bp_warm", "up_white_hp_open", "up_dark_bp",
               "suck_reverse_air", "whoosh_wide_open")


def _sweep(frames, L, rate, seed, brightness):
    names = SHORT_SWEEPS if L <= 1 else LONG_SWEEPS
    pool = [_fx.PRESET_BY_NAME[n] for n in names]
    if brightness is not None and np.isfinite(brightness):
        lim = 0.5 if brightness < _fx.DARK_CENTROID_HZ else 0.8 if brightness < _fx.MID_CENTROID_HZ else 1.0
        pool = [p for p in pool if p.bright <= lim] or sorted(pool, key=lambda p: p.bright)[:2]
    rng = np.random.default_rng([int(seed) & 0xFFFFFFFF, zlib.crc32(b"fill-sweep")])
    preset = pool[int(rng.integers(len(pool)))]
    y = _fx.render_fx(preset, frames, rate, seed, beats=L).astype(np.float64)
    return y, dict(preset=preset.name, source="synth")


def _centroid(x, rate) -> float | None:
    if x is None:
        return None
    m = np.asarray(x, dtype=np.float64)
    m = m.mean(axis=1) if m.ndim == 2 else m
    if m.size < 1024 or not np.any(m):
        return None
    m = m[: int(10 * rate)]
    spec = np.abs(np.fft.rfft(m * np.hanning(m.size))) ** 2
    f = np.fft.rfftfreq(m.size, 1.0 / rate)
    return float((f * spec).sum() / (spec.sum() + 1e-20))


def make_fill(kind: str, beat_s: float, rate: int = SAMPLE_RATE, *, length_beats: float = 1.0,
              music_ref=None, seed: int = 0, library=None, beat_times=None, style: str | None = None,
              humanize_ms: float = HUMANIZE_MS, energy: float = 0.6):
    """Render one fill that ends exactly at its last frame (= just before the downbeat).

    ``kind``: one of ``KINDS``. ``beat_s``: beat length in seconds (ignored for
    the length when ``beat_times`` is given: seconds of the beats leading up to
    the downbeat, the last entry being the downbeat itself). ``length_beats``:
    0.5, 1, 2 or 4 (4 = the last bar; sweeps like that). ``music_ref``: the
    music the fill plays over (used for the sweep's brightness only; level is
    set by ``place_fill``). ``library``: ``SoundLibrary``, its root path, or None
    (synthesized voices). ``style``: genre name (``house``/``afro_house``/
    ``amapiano`` -> claps & bongos; ``pop`` -> snare/toms; ``hip_hop``/``trap``/
    ``reggaeton`` -> 808 snare); None guesses from the BPM.

    Returns ``(pcm (frames, 2) float32 peak 1.0, meta)``; the last frame is 0.
    ``meta['hp_hz']`` is the high-pass ``place_fill`` applies by default."""
    if kind not in KINDS:
        raise ValueError(f"unknown fill kind {kind!r}; expected one of {KINDS}")
    L = float(length_beats)
    if L not in LENGTHS:
        raise ValueError(f"length_beats must be one of {LENGTHS}")
    frames, to_frame = _beat_axis(L, beat_s, rate, beat_times)
    bpm = 60.0 / (frames / rate / L) if frames else 120.0
    st = _style(style, bpm)
    if kind == "auto":
        kind = choose_fill("transition", bpm, energy, seed, style=style).kind
    lib = _open_library(library)
    rng = np.random.default_rng([int(seed) & 0xFFFFFFFF, zlib.crc32(kind.encode())])
    meta = dict(kind=kind, length_beats=L, frames=frames, bpm=round(bpm, 3), style=st, seed=int(seed),
                hp_hz=KIND_HP_HZ.get(kind, HP_HZ), level_db=DEFAULT_LEVELS[kind])
    if frames < 8:
        return np.zeros((max(0, frames), 2), np.float32), meta
    if kind in ("clap_roll", "snare_roll"):
        x, m = _roll(kind.split("_")[0], frames, to_frame, L, st, rate, rng, seed, lib, humanize_ms)
    elif kind == "tom_fill":
        x, m = _tom_fill(frames, to_frame, L, rate, rng, seed, lib, humanize_ms, st)
    elif kind == "perc_fill":
        x, m = _perc_fill(frames, to_frame, L, rate, rng, seed, lib, humanize_ms, st)
    elif kind == "sweep":
        x, m = _sweep(frames, L, rate, seed, _centroid(music_ref, rate))
    else:                                                   # clap_roll+sweep
        rl = min(L, 1.0)
        rf, rto = _beat_axis(rl, beat_s, rate, beat_times)
        r, m = _roll("clap", rf, rto, rl, st, rate, rng, seed, lib, humanize_ms)
        s, sm = _sweep(frames, L, rate, seed, _centroid(music_ref, rate))
        x = np.zeros((frames, 2))
        off = frames - rf
        x[off:] += r
        rr = _fx.loudest_window_rms(r, rate, FILL_WINDOW_S)
        sr = _fx.loudest_window_rms(s, rate, FILL_WINDOW_S)
        x += s * (rr * 10 ** (SWEEP_UNDER_ROLL_DB / 20) / max(sr, 1e-12))
        m = dict(m, preset=sm["preset"], roll_offset=off,
                 onsets=[o + off for o in m["onsets"]], nominal_onsets=[o + off for o in m["nominal_onsets"]],
                 grid_beats=[g + (L - rl) for g in m["grid_beats"]])
    meta.update(m)
    x = np.nan_to_num(x)
    if kind in PRESENCE:                                    # crisp, phone-audible attack
        hz, db = PRESENCE[kind]
        x = x + (10 ** (db / 20) - 1) * sosfilt(butter(2, hz, "high", fs=rate, output="sos"), x, axis=0)
        meta["presence"] = (hz, db)
    fo = min(frames // 4, max(2, int(END_FADE_S * rate)))
    x[-fo:] *= np.cos(0.5 * np.pi * np.arange(1, fo + 1) / fo)[:, None] ** 2
    x[-1] = 0.0
    peak = np.abs(x).max()
    if peak < 1e-12:
        return np.zeros((frames, 2), np.float32), meta
    return (x / peak).astype(np.float32), meta


# --------------------------------------------------------------------------- #
# placement and audibility
# --------------------------------------------------------------------------- #

def _rms(x) -> float:
    return float(np.sqrt(np.mean(np.square(x, dtype=np.float64)))) if np.size(x) else 0.0


def _db(x: float) -> float:
    return float(10 * np.log10(max(x, 1e-30)))


def phone_speaker(x: np.ndarray, rate: int = SAMPLE_RATE) -> np.ndarray:
    """Crude phone-speaker simulation: 4th-order high-pass 300 Hz + low-pass 8 kHz."""
    sos = butter(4, [PHONE_HP_HZ, min(PHONE_LP_HZ, 0.45 * rate)], "bandpass", fs=rate, output="sos")
    return sosfilt(sos, np.asarray(x, dtype=np.float64), axis=0)


def _band_power(x: np.ndarray, rate: int) -> np.ndarray:
    """Mean power per critical (Bark) band ``BARK_EDGES`` over all of ``x``."""
    x = np.asarray(x, dtype=np.float64)
    x = x.mean(axis=1) if x.ndim == 2 else x
    n = len(x)
    # the same frame length in seconds at any rate (2048 samples at the critic's 22.05 kHz): at
    # half that, a hit at a window's edge weighs ~10 dB more than ``ears.fxcheck`` hears it
    scale = max(1, round(rate / 22050))
    lo = 256 * scale
    nfft = 2048 * scale if n >= 2048 * scale else max(lo, 1 << int(np.log2(max(n, lo))))
    hop = nfft // 4
    if n < nfft:
        x = np.pad(x, (0, nfft - n))
    starts = np.arange(0, max(1, len(x) - nfft + 1), hop)
    w = np.hanning(nfft)
    spec = np.zeros(nfft // 2 + 1)
    for s in starts:
        spec += np.abs(np.fft.rfft(x[s:s + nfft] * w)) ** 2
    spec /= len(starts)
    f = np.fft.rfftfreq(nfft, 1.0 / rate)
    e = np.asarray(BARK_EDGES, float)
    return np.array([spec[(f >= lo) & (f < hi)].sum() for lo, hi in zip(e[:-1], e[1:])])


def _region(pf: np.ndarray, pm: np.ndarray):
    """Best region of ``REGION_BANDS`` adjacent critical bands: highest fill/music
    ratio among regions holding >= ``MIN_FILL_SHARE`` of the fill's energy."""
    k = REGION_BANDS
    tot = pf.sum() + 1e-30
    best = None
    for i in range(len(pf) - k + 1):
        f, m = pf[i:i + k].sum(), pm[i:i + k].sum()
        if f / tot < MIN_FILL_SHARE:
            continue
        snr = _db(f) - _db(m)
        if best is None or snr > best[0]:
            best = (snr, i)
    if best is None:                                        # spread-out fill: use its loudest region
        sums = np.convolve(pf, np.ones(k), "valid")
        i = int(np.argmax(sums))
        best = (_db(pf[i:i + k].sum()) - _db(pm[i:i + k].sum()), i)
    snr, i = best
    return snr, (BARK_EDGES[i], BARK_EDGES[i + k])


def audit_window(meta: dict | None, n: int, rate: int) -> int:
    """Frames at the end of a fill that the audibility check looks at: the last
    half beat of a roll (where it peaks), the last beat of a sweep."""
    meta = meta or {}
    if meta.get("frames") and meta.get("length_beats"):
        beat = meta["frames"] / meta["length_beats"]
        w = beat * (1.0 if meta.get("kind") == "sweep" else 0.5)
    else:
        w = 0.25 * rate
    return int(min(n, max(w, AUDIT_MIN_S * rate)))


def audibility(fill: np.ndarray, music: np.ndarray, rate: int = SAMPLE_RATE, *,
               window: int | None = None, target_db: float = AUDIBLE_MIN_DB) -> dict:
    """Objective audibility of a placed fill over the music it plays on.

    ``fill`` = the placed contribution (after level and high-pass) and ``music``
    = the music under it, the same span, both ending on the downbeat; only the
    last ``window`` frames are measured (default: all). Method: mean power per
    critical (Bark) band 300 Hz - 7.7 kHz; the fill's *region* is the run of 3
    adjacent bands (about half an octave) where the fill/music ratio is highest
    among runs holding >= 5 % of the fill's energy. ``region_snr_db`` = fill
    minus music power there; ``fullband_db`` = fill RMS minus music RMS (full
    band); ``phone_*`` = the same after ``phone_speaker`` on both. ``audible``:
    region SNR >= ``target_db`` both direct and on the phone, full-band fill
    RMS <= ``FULLBAND_MAX_DB`` re the music, and <= ``PHONE_FULLBAND_MAX_DB``
    through the phone simulation.

    Limits: a band-SNR heuristic, not a masking model (no temporal masking,
    no spread of masking between bands); thresholds were set for clarity on
    phone speakers, not validated by listening tests."""
    f = np.asarray(fill, dtype=np.float64)
    m = np.asarray(music, dtype=np.float64)
    n = min(len(f), len(m))
    w = n if window is None else int(min(n, max(1, window)))
    f, m = f[n - w:n], m[n - w:n]
    out = {}
    for tag, (ff, mm) in (("", (f, m)), ("phone_", (phone_speaker(f, rate), phone_speaker(m, rate)))):
        snr, reg = _region(_band_power(ff, rate), _band_power(mm, rate))
        out[f"{tag}region_snr_db"] = round(snr, 2)
        out[f"{tag}region_hz"] = reg
        out[f"{tag}fullband_db"] = round(_db(np.mean(ff ** 2)) - _db(np.mean(mm ** 2)), 2)
        if not tag:                                         # informational: the clap/snare band
            pf, pm = _band_power(ff, rate), _band_power(mm, rate)
            e = np.asarray(BARK_EDGES)
            sel = (e[:-1] >= 2000) & (e[1:] <= 6400)
            out["snr_2k_6k_db"] = round(_db(pf[sel].sum()) - _db(pm[sel].sum()), 2)
    out["window_s"] = round(w / rate, 3)
    out["audible"] = bool(min(out["region_snr_db"], out["phone_region_snr_db"]) >= target_db - 0.05
                          and out["fullband_db"] <= FULLBAND_MAX_DB + 0.05
                          and out["phone_fullband_db"] <= PHONE_FULLBAND_MAX_DB + 0.05)
    return out


def novelty_audibility(fill: np.ndarray, under: np.ndarray, expect, rate: int = SAMPLE_RATE, *,
                        window: int | None = None, target_db: float = AUDIBLE_MIN_DB,
                        fullband_max_db: float = FULLBAND_MAX_DB) -> dict:
    """Audibility as the listener judges a fill: what is *new* in the bar's last
    beat compared with what the groove led them to expect.

    ``expect``: the same span of music one and two bars earlier (list of arrays,
    each at least ``window`` long; music repeats bar to bar, the fill does not).
    Per critical band: novelty = max(P(under + fill) - mean P(expect), 0) and
    ``region_snr_db`` = novelty vs the expected music in the best 3-band region,
    ``fullband_db`` = total novelty vs total expected music; also through
    ``phone_speaker``. This is exactly the estimate ``ears.fxcheck`` makes on the
    finished mix, so a fill placed with it is heard as placed: at the end of a
    chorus whose last half beat is thinner than the bars before it, a fill that is
    +5 dB over the *current* music can still add nothing over the *expected* one
    (measured: v5 joins +5 dB at placement, -1.3 dB in the mix).

    Limits: the same band-SNR heuristic as ``audibility``; assumes the two earlier
    bars are representative of the groove."""
    f = np.asarray(fill, dtype=np.float64)
    m = np.asarray(under, dtype=np.float64)
    n = min(len(f), len(m))
    w = n if window is None else int(min(n, max(1, window)))
    win = m[n - w:n] + f[n - w:n]
    refs = [np.asarray(e, dtype=np.float64)[-w:] for e in expect if e is not None and len(e) >= w]
    if not refs:
        return audibility(fill, under, rate, window=window, target_db=target_db)
    out = {}
    for tag, ph in (("", False), ("phone_", True)):
        xs = [phone_speaker(x, rate) if ph else x for x in [win] + refs]
        pw = _band_power(xs[0], rate)
        pm = np.mean([_band_power(r, rate) for r in xs[1:]], axis=0)
        pf = np.maximum(pw - pm, 0.0)
        if pf.sum() <= 0:
            snr, reg = -30.0, (BARK_EDGES[0], BARK_EDGES[REGION_BANDS])
        else:
            snr, reg = _region(pf, pm)
        out[f"{tag}region_snr_db"] = round(float(snr), 2)
        out[f"{tag}region_hz"] = reg
        out[f"{tag}fullband_db"] = round(_db(pf.sum()) - _db(pm.sum()), 2)
    out["window_s"] = round(w / rate, 3)
    out["method"] = "novelty vs the same window 1-2 bars earlier"
    out["audible"] = bool(min(out["region_snr_db"], out["phone_region_snr_db"]) >= target_db - 0.05
                          and max(out["fullband_db"], out["phone_fullband_db"]) <= fullband_max_db + 0.05)
    return out


def _novelty_db(a: dict) -> float:
    return max(a["fullband_db"], a["phone_fullband_db"])


def tame_peaks(y: np.ndarray, rate: int = SAMPLE_RATE, crest_db: float = CREST_DB) -> np.ndarray:
    """Transient limiter for a fill: peaks above ``crest_db`` over its loudest
    200 ms RMS are pulled down with a smooth (``TAME_S``) gain, so the fill can be
    made audible without its clicks driving the mix's peak level."""
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    y = np.asarray(y, dtype=np.float64)
    rms = _fx.loudest_window_rms(y, rate, FILL_WINDOW_S)
    if rms < 1e-12:
        return y
    thr = rms * 10 ** (crest_db / 20)
    a = np.abs(y).max(axis=1) if y.ndim == 2 else np.abs(y)
    g = np.minimum(1.0, thr / np.maximum(a, 1e-12))
    w = max(1, int(TAME_S * rate))
    g = uniform_filter1d(minimum_filter1d(g, 2 * w + 1, mode="nearest"), w, mode="nearest")
    return y * (g[:, None] if y.ndim == 2 else g)


def sum_limit_envelope(under: np.ndarray, y: np.ndarray, limit: float, rate: int = SAMPLE_RATE) -> np.ndarray:
    """Per-frame gain (<= 1) for ``y`` so that ``|under + g*y| <= limit`` on every
    sample: the fill ducks only where it would push the music's own peaks (kick
    transients) over ``limit``; smoothed like ``tame_peaks`` (min filter, then a
    shorter moving average, which never exceeds the allowed gain)."""
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    u = np.asarray(under, dtype=np.float64)
    yy = np.asarray(y, dtype=np.float64)
    ay = np.maximum(np.abs(yy), 1e-12)
    room = np.where(np.sign(u) == np.sign(yy), limit - np.abs(u), limit + np.abs(u))
    g = np.clip(room / ay, 0.0, 1.0).min(axis=1)
    if g.min() >= 1.0:
        return g
    w = max(1, int(TAME_S * rate))
    return uniform_filter1d(minimum_filter1d(g, 2 * w + 1, mode="nearest"), w, mode="nearest")


def burst_db(mono: np.ndarray, end: int, bar: int, rate: int = SAMPLE_RATE) -> float | None:
    """How hard an effect ending at frame ``end`` bursts out: the loudest 125 ms of its last 0.5 s, 2-8 kHz, over
    the median 125 ms of the 2 bars before its last second. On the joins of the owner's notes (5 Nov 2026):
    37 -> 40 "sweep felt loud" 11.8 dB, the fine 31 -> 34 and 36 -> 37 at 0.8 and 5.3."""
    a = end - 2 * bar - rate
    if a < 0 or end > len(mono):
        return None
    y = sosfilt(butter(4, [2000.0, min(8000.0, 0.45 * rate)], "band", fs=rate, output="sos"), np.asarray(mono[a:end], np.float64))
    w = rate // 8
    n = len(y) // w
    if n < 12:
        return None
    v = 10 * np.log10(np.mean(y[len(y) - n * w:].reshape(n, w) ** 2, axis=1) + 1e-14)    # back from the end
    return float(v[-4:].max() - np.median(v[:-8]))


def place_fill(target: np.ndarray, fill, end_frame: int, level_db: float | None = None,
               music_ref_segment=None, *, rate: int = SAMPLE_RATE, hp_hz: float | None = None,
               target_db: float | None = AUDIBLE_TARGET_DB, max_boost_db: float = MAX_BOOST_DB,
               fullband_max_db: float = FULLBAND_MAX_DB, expect=None) -> dict:
    """Add ``fill`` into ``target`` (in place) so its last frame is ``end_frame - 1``.

    ``fill``: pcm (n, 2) or the ``(pcm, meta)`` pair from ``make_fill``. The fill
    is high-passed (``hp_hz``, default ``meta['hp_hz']`` or 200 Hz; causal, so no
    pre-echo) and its end re-faded to zero. Gain:

    1. floor: loudest 200 ms RMS ``level_db`` below the music's short-term RMS
       (default ``meta['level_db']``; ``music_ref_segment`` if given, else
       ``target`` over the fill span plus 0.5 s before it, read before mixing);
    2. auto-raise (``target_db`` not None): up to ``max_boost_db`` above the
       floor until ``audibility`` over the fill's last half beat (sweeps: last
       beat) reaches ``target_db`` (+5 dB) in the fill's best critical-band
       region, both direct and through ``phone_speaker``; the result's
       ``audible`` flag uses the looser ``AUDIBLE_MIN_DB`` (+3 dB) pass mark;
    3. caps (always win): full-band fill RMS <= ``FULLBAND_MAX_DB`` re the music
       in that window (over silence: fill peak <= ``PEAK_CAP_REL``); and the
       summed peak (music + fill) <= the music's peak + ``SUM_PEAK_DB`` on every
       sample (``sum_limit_envelope`` ducks the fill only where the music
       itself peaks, i.e. a few ms around kicks).

    Before the gain, transients are limited to ``CREST_DB`` over the fill's RMS
    (``tame_peaks``), so a clap's click does not set the level.

    ``fullband_max_db`` replaces ``FULLBAND_MAX_DB`` (edit joins use
    ``JOIN_FULLBAND_MAX_DB``). ``expect`` (the same span of music one and two bars
    earlier, see ``novelty_audibility``): the target must also be met on what the
    fill adds over that *expected* groove, and the full-band cap is judged against
    the expected music (novelty and plain level) instead of the span under the
    fill, which can thin out by design (an outgoing song fading in its last bar).
    The novelty cap holds against the mean of those bars, and against each alone as far as
    the fill stays at ``AUDIBLE_MIN_DB``; it never sits below what the music alone reaches
    + ``MUSIC_NOVELTY_ROOM_DB``.

    Nothing at or after ``end_frame`` is touched; a fill that would start before
    frame 0 loses its head (short fade-in). Returns gains, the binding limit
    (``limit``: floor | target | fullband | peak | boost) and the ``audibility``
    dict of the result."""
    meta = {}
    if isinstance(fill, tuple):
        fill, meta = fill
    y = np.asarray(fill, dtype=np.float64)
    if y.ndim == 1:
        y = np.repeat(y[:, None], 2, axis=1)
    end = int(end_frame)
    if end > len(target) or end < 0:
        raise ValueError(f"end_frame {end} outside target of {len(target)} frames")
    n_full = len(y)
    start = end - n_full
    if start < 0:
        y = y[-start:].copy()
        f = min(len(y), max(2, int(0.005 * rate)))
        y[:f] *= np.sin(0.5 * np.pi * np.arange(f) / f)[:, None] ** 2
        start = 0
    base = dict(start_frame=start, end_frame=end, gain_db=float("-inf"), floor_gain_db=None,
                ref_rms_db=None, fill_rms_db=None, capped=False, limit=None, audibility=None)
    if len(y) == 0:
        base["start_frame"] = end
        return base
    hp = float(hp_hz if hp_hz is not None else meta.get("hp_hz", HP_HZ))
    if level_db is None:
        level_db = float(meta.get("level_db", DEFAULT_LEVEL_DB))
    if hp > 0:
        y = sosfilt(butter(2, hp, "high", fs=rate, output="sos"), y, axis=0)
    fo = min(len(y) // 4, max(2, int(END_FADE_S * rate)))
    if fo >= 2:
        y[-fo:] *= np.cos(0.5 * np.pi * np.arange(1, fo + 1) / fo)[:, None] ** 2
    y = tame_peaks(y, rate)
    y[-1] = 0.0
    under = np.asarray(target[start:end], dtype=np.float64).copy()      # music under the fill
    if music_ref_segment is None:
        music_ref_segment = target[max(0, start - int(REF_PAD_S * rate)):end]
    ref = np.asarray(music_ref_segment, dtype=np.float64)
    ref_rms = _rms(ref)
    ref_peak = float(np.abs(ref).max()) if ref.size else 0.0
    silent = ref_rms < 1e-6
    if silent:
        ref_rms, ref_peak = SILENT_REF_RMS, 1.0
    f_rms = _fx.loudest_window_rms(y, rate, FILL_WINDOW_S)
    f_peak = float(np.abs(y).max())
    base["ref_rms_db"] = round(float(20 * np.log10(ref_rms)), 2)
    if f_rms < 1e-12:
        return base
    g_floor = ref_rms * 10 ** (level_db / 20) / f_rms
    win = audit_window(meta, len(y), rate)
    measurable = target_db is not None and not silent and _rms(under[-win:]) > 1e-6
    sum_lim = max(ref_peak, float(np.abs(under).max()) if under.size else 0.0) * 10 ** (SUM_PEAK_DB / 20)
    g, limit, env = g_floor, "floor", None
    phone_max = PHONE_FULLBAND_MAX_DB + (fullband_max_db - FULLBAND_MAX_DB)
    exp = [np.asarray(e) for e in expect] if expect is not None else None
    if exp and measurable:
        # the mean of the groove bars and each alone (they can disagree). What the music does
        # by itself is not the fill's to answer for and no gain removes it: the cap sits above it
        refs = [exp] + ([[e] for e in exp] if len(exp) > 1 else [])
        silence = np.zeros_like(under)
        caps = [max(fullband_max_db, _novelty_db(novelty_audibility(silence, under, r, rate, window=win))
                    + MUSIC_NOVELTY_ROOM_DB) for r in refs]
    g_under, g_over = None, None               # bracket on the cap: novelty is steeper than the gain
    for _ in range(12 if exp else 6):          # raise -> duck at music peaks -> re-measure
        yg = y * g if env is None else y * env[:, None] * g
        if not measurable:
            break
        a1 = audibility(yg, under, rate, window=win, target_db=target_db)
        need = target_db - min(a1["region_snr_db"], a1["phone_region_snr_db"])
        over = max(a1["fullband_db"] - fullband_max_db, a1["phone_fullband_db"] - phone_max)
        if exp:
            # judged against the groove the listener has been hearing: what the fill adds
            # over it (target, cap) and its level vs that music (cap) -- not vs a span
            # that thins out by design (a fading outgoing song, a chorus's last half beat)
            nov = [novelty_audibility(yg, under, r, rate, window=win, target_db=target_db) for r in refs]
            a3 = audibility(yg, exp[0], rate, window=win, target_db=target_db)
            snr = min(nov[0]["region_snr_db"], nov[0]["phone_region_snr_db"])
            need = max(need, target_db - snr)
            over = max(a3["fullband_db"] - fullband_max_db, a3["phone_fullband_db"] - phone_max,
                       _novelty_db(nov[0]) - caps[0])
            if len(nov) > 1:                     # a lone bar only trims what stays audible (DJAI-085)
                lone = max(_novelty_db(a) - c for a, c in zip(nov[1:], caps[1:]))
                over = max(over, min(lone, snr - AUDIBLE_MIN_DB))
        if over > 0.05:
            g_over = g
        else:
            g_under = g
        if need <= 0.05 and over <= 0.05:
            break
        g_new = g * 10 ** (max(need, 0.0) / 20)
        lim_new = "target"
        if g_new > g_floor * 10 ** (max_boost_db / 20):
            g_new, lim_new = g_floor * 10 ** (max_boost_db / 20), "boost"
        g_full = g * 10 ** (-over / 20)
        if g_new > g_full:
            g_new, lim_new = g_full, "fullband"
        if g_under and g_over and not g_under < g_new < g_over:
            g_new = float(np.sqrt(g_under * g_over))
        if g * 0.999 <= g_new <= g * 1.001:
            break
        g, limit = g_new, lim_new
        if not silent:
            env = sum_limit_envelope(under, y * g, sum_lim, rate)
    if g_under and g == g_over:                # ran out of steps above the cap
        g = g_under
    f_peak = float(np.abs(y).max())
    if silent and g > PEAK_CAP_REL * ref_peak / f_peak:
        g, limit = PEAK_CAP_REL * ref_peak / f_peak, "peak"
    y = y * g
    if not silent:
        env = sum_limit_envelope(under, y, sum_lim, rate)
        y = y * env[:, None]
    duck_db = float(20 * np.log10(max(env.min(), 1e-6))) if env is not None else 0.0
    y[-1] = 0.0
    target[start:end] += y.astype(target.dtype)
    aud = audibility(y, under, rate, window=win) \
        if _rms(under[-win:]) > 1e-6 else None
    if aud is not None and exp:
        aud["novelty"] = novelty_audibility(y, under, exp, rate, window=win,
                                            fullband_max_db=caps[0] if measurable else fullband_max_db)
        aud["vs_expected_fullband_db"] = audibility(y, exp[0], rate, window=win)["fullband_db"]
    base["max_duck_db"] = round(duck_db, 2)
    base["fullband_max_db"] = fullband_max_db
    base.update(gain_db=round(float(20 * np.log10(g)), 2),
                floor_gain_db=round(float(20 * np.log10(g_floor)), 2),
                fill_rms_db=round(float(20 * np.log10(f_rms * g)), 2),
                capped=limit in ("fullband", "peak", "boost"), limit=limit, audibility=aud)
    if aud is not None:
        base["audible"] = aud["audible"]
        if aud.get("novelty"):
            base["audible"] = bool(aud["novelty"]["audible"]
                                   and aud["vs_expected_fullband_db"] <= fullband_max_db + 0.05)
    return base


# --------------------------------------------------------------------------- #
# choice
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class FillChoice:
    kind: str
    length_beats: float
    level_db: float
    style: str


def choose_fill(context: str, bpm: float, energy: float, seed: int, *,
                style: str | None = None, avoid: str | None = None) -> FillChoice:
    """Deterministic, style-aware fill choice for a join.

    ``context``: ``intro_end`` (8-bar intro -> song: the biggest join, 1-2 beat
    roll), ``chorus_to_verse`` (energy drops: a short, quieter 1/2-1 beat fill),
    ``outro`` (a bar-long sweep or a tom fill), ``transition`` (sweep or
    roll+sweep). ``energy`` 0..1 (the song's or section's): higher -> longer,
    denser fills. Style from ``style`` (genre) or the BPM (118-132 -> house).
    Same arguments, same choice; the BPM also varies it song to song. ``avoid``: a kind
    not to pick (a set passes the previous song's, so none repeats back to back)."""
    if context not in CONTEXTS:
        raise ValueError(f"unknown fill context {context!r}; expected one of {CONTEXTS}")
    st = _style(style, float(bpm))
    e = float(np.clip(energy if energy is not None and np.isfinite(energy) else 0.5, 0, 1))
    roll = {"house": "clap_roll", "pop": "snare_roll", "urban": "snare_roll"}[st]
    afro = (style or "").lower() in ("afro_house", "afro", "amapiano")
    if context == "intro_end":
        w = {roll: 3.0, "clap_roll+sweep": 2.0 if e >= 0.6 else 0.5,
             "perc_fill" if st == "house" else "tom_fill": 3.0 if afro else 1.0, "sweep": 1.0}
        if st == "urban":
            w["clap_roll"] = 1.5
        lengths = {k: (2.0 if e >= 0.7 else 1.0) for k in w}
        lengths["clap_roll+sweep"] = lengths["sweep"] = 2.0
        levels = {k: DEFAULT_LEVELS[k] for k in w}
    elif context == "chorus_to_verse":
        w = {roll: 3.0, "perc_fill" if st == "house" else "tom_fill": 2.0 if afro else 1.0}
        lengths = {k: (1.0 if e >= 0.7 else 0.5) for k in w}
        levels = {k: -14.0 for k in w}
    elif context == "outro":
        w = {"sweep": 3.0, "tom_fill": 1.0, roll: 1.0}
        lengths = {"sweep": 4.0, "tom_fill": 1.0, roll: 1.0}
        levels = {k: DEFAULT_LEVELS[k] for k in w}
    else:                                                   # transition
        w = {"sweep": 2.0, "clap_roll+sweep": 2.0 if e >= 0.5 else 1.0, roll: 1.0}
        lengths = {"sweep": 4.0 if e >= 0.6 else 2.0, "clap_roll+sweep": 2.0, roll: 1.0}
        levels = {k: DEFAULT_LEVELS[k] for k in w}
    kinds = sorted(k for k in w if k != avoid)              # every menu has at least two kinds
    p = np.array([w[k] for k in kinds])
    rng = np.random.default_rng([int(seed) & 0xFFFFFFFF, zlib.crc32(f"{context}|{st}|{round(float(bpm))}".encode())])
    k = kinds[int(rng.choice(len(kinds), p=p / p.sum()))]
    return FillChoice(k, lengths[k], levels[k], st)
