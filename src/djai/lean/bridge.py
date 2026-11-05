"""Generated instrumental bridge for a join no blend can carry (DJAI-091).

Instead of a tempo cut's clean drop, a short tempo-locked bridge (4-8 bars) plays
between the two songs: the first bar(s) at the outgoing song's exit tempo over its
own harmonic stem, the last bars at the incoming song's own tempo over the bars of
its own intro stem that lead into the drop (native intro bars just before bar 4), so
it hands over on the one with no drift. The two riffs never sound together, and the
stems are copied at their own tempo; only the drums move through the tempo change.

Styles (``STYLES``), chosen from the join by ``choose_style``, never twice in a row:

* ``drive``: four-on-the-floor kick accelerating or braking beat by beat, riser, snare roll
* ``halftime``: two tempos a half/double apart: the fast song's side plays a half-time
  beat, so the pulse barely moves when the tempo steps on the one
* ``perc``: no kick, hand drums in 3-3-2, tempo moves fast under them, then the incoming
  riff and low end (bass figure) come in

MC shouts: the ``vocal`` slot takes recordings from ``$DJAI_MC_SHOUTS`` (a folder with
a ``SOURCE.json`` whose licence ``sounds.build`` would accept, no NC/ND/SA), on every
second bridge, once. No such folder: the slot is off and the report says so.
``vocal_fx`` in the sound library is formant synthesis, not speech.

``level_bridge`` sets the level: between the two songs, peaks at -3 dBTP, the last two bars
no more than ``TAIL_OVER_LU`` over the bars they drop into. The report's ``level.sections``
has the kit and riff levels per section after that (before the master brickwall).
``ears.bridgecheck`` judges the result: tempo per bar, kit vs riff, level across the drop.

Off by default (``mix.plan(use_bridges=...)``, ``--bridges``): the owner heard 35 -> 33 on 5 Nov 2026 as "horrible.
instrumental with instrumental, extremely random", and ``ears.bridgecheck`` now blocks a generated kit. A join with
too big a tempo gap gets the echo-out and drop until a bridge has been heard and liked.

Limits: the patterns are rule-based. The bridge uses the incoming song's meter throughout.
"""
from __future__ import annotations

import json
import os
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

from . import fills
from .fx import sweep_for
from .limiter import gain_curve
from .loudness import _lufs, short_term_lufs
from .mix.deck import CUT_INTRO_BARS, INTRO_BARS, Deck, vbar
from .sounds import _hat, _kick, _resample
from .stretch import warp

PEAK_LIN = 10 ** (-3.3 / 20)      # -3 dBTP (DJAI-068) less 0.3 dB for inter-sample peaks
MAX_LIMIT_DB = 6.0                # the bridge's level is never bought with more limiting than this
TOWARD_INCOMING = 0.4             # level between the songs, nearer the outgoing: no hole after its chorus
TAIL_OVER_LU = 1.0                # the last 2 bars sit at most this over the drop: the build keeps its promise
DRUMS_LEN_S = 0.6
RIFF_DB = -2.0                    # riff RMS re the drums over the same bars
SILENT_RMS = 10 ** (-50 / 20)     # a stem below this has nothing to play
HALF_DOUBLE_SLACK = 0.3           # max/min within 2 +- this: half-time pulse is near the other tempo
EDGE_S = 0.003                    # de-click at both ends
MC_ENV = "DJAI_MC_SHOUTS"


class BridgeError(ValueError):
    """This join cannot have a bridge (the caller keeps the tempo cut)."""


EIGHTHS = (0, 2, 4, 6, 8, 10, 12, 14)
OFFBEATS = (2, 6, 10, 14)
SIXTEENTHS = tuple(range(16))
_DRIVE = {"kick": ((0, 4, 8, 12), 1.0), "clap": ((4, 12), 0.7), "hat": (OFFBEATS, 0.45)}
_PERC = {"conga": ((0, 6, 12), 0.9), "bongo": ((3, 7, 10, 14), 0.7), "shaker": (OFFBEATS, 0.4)}
# per section: voice -> (16th-note steps of a 4-beat bar, gain); halftime has a fast and a slow side
STYLES = {
    "drive": {"genre": "house", "fill": ("snare_roll", "clap_roll"), "riser": True, "low_end": False,
              "head": _DRIVE, "ramp": {**_DRIVE, "shaker": (SIXTEENTHS, 0.25)},
              "tail": {**_DRIVE, "hat_open": (OFFBEATS, 0.4), "kick": ((0, 4, 8, 11, 12), 1.0)}},
    "halftime": {"genre": "hip_hop", "fill": ("tom_fill", "snare_roll"), "riser": False, "low_end": False,
                 "fast": {"kick": ((0, 6, 10), 1.0), "snare": ((8,), 0.9), "hat": (EIGHTHS, 0.35)},
                 "slow": {"kick": ((0, 3, 8, 11), 1.0), "snare": ((4, 12), 0.85), "clap": ((4, 12), 0.4),
                          "hat": (EIGHTHS, 0.35)}},
    "perc": {"genre": "afro_house", "fill": ("perc_fill", "tom_fill"), "riser": True, "low_end": True,
             "head": _PERC, "ramp": {**_PERC, "shaker": (SIXTEENTHS, 0.3)},
             "tail": {**_PERC, "clap": ((4, 12), 0.5), "hat": (OFFBEATS, 0.3)}},
}


@dataclass
class Bridge:
    style: str
    pcm: np.ndarray               # (sum(bar_lens), 2) float32, last frame 0
    bar_lens: list[int]           # frames per bridge bar: whole numbers, the plan's global bars
    tempo: list[float]            # BPM per bar, as played
    beats: list[int]              # beats per bar
    info: dict = field(default_factory=dict)
    kit: np.ndarray | None = None     # the drums and closing fill alone, at ``pcm``'s scale
    riff: np.ndarray | None = None    # the songs' stems alone, at ``pcm``'s scale


def choose_style(a_bpm: float, b_bpm: float, prev: str | None = None) -> str:
    """From the join: tempos a half/double apart -> ``halftime``; else speeding up -> ``drive``,
    slowing down -> ``perc``. The previous bridge's style is skipped."""
    near = abs(max(a_bpm, b_bpm) / min(a_bpm, b_bpm) - 2.0) <= HALF_DOUBLE_SLACK
    order = ["drive", "perc"] if b_bpm > a_bpm else ["perc", "drive"]
    if near:
        order.insert(0, "halftime")
    return next(s for s in order if s != prev)


def _sections(style: str, gap: float) -> tuple[int, int, int]:
    """(head, ramp, tail) bars: wider gaps ramp longer. The tail is at most the 4 intro
    bars before the drop."""
    if style == "halftime":
        return 2, 0, 2
    bars = 4 if gap <= 15 else 6 if gap <= 30 else 8
    if style == "drive":
        return 1, bars - 3, 2
    tail = min(4, bars // 2 + (bars > 4))
    return 1, bars - 1 - tail, tail


def _beat_frames(a_bpm: float, head: int, ramp: int, tail_lens: list[int], b_bpm: float, bpb: int,
                 rate: int) -> np.ndarray:
    """Frame of every beat from the bridge start to its end: head bars hold ``a_bpm``, the ramp
    moves geometrically beat by beat, tail bars are the incoming song's own bars."""
    n = ramp * bpb
    bpms = [a_bpm] * (head * bpb) + [a_bpm * (b_bpm / a_bpm) ** ((j + 0.5) / n) for j in range(n)]
    pos = np.concatenate(([0.0], np.cumsum(60.0 * rate / np.asarray(bpms, float))))
    frames = list(np.round(pos).astype(int))
    for L in tail_lens:
        step = L / bpb
        frames += [frames[-1] + int(round(step * (j + 1))) for j in range(bpb - 1)] + [frames[-1] + L]
    return np.asarray(frames)


def _peak1(x: np.ndarray) -> np.ndarray:
    return x / max(float(np.abs(x).max()), 1e-9)


def _stereo(y: np.ndarray) -> np.ndarray:
    return np.stack((y, y), axis=1)


def _voice(name: str, genre: str, seed: int, lib, rate: int) -> np.ndarray:
    """One drum at peak 1: from the library (same picks for the same seed), else synthesized."""
    cats = {"conga": "perc_conga", "bongo": "perc_bongo", "hat": "hat_closed"}
    if lib is not None:
        e = lib.find(cats.get(name, name), genre=genre, seed=seed)
        return _peak1(fills._load_sample(lib, e, rate))
    rng = np.random.default_rng([seed & 0xFFFFFFFF, zlib.crc32(name.encode())])
    if name == "kick":
        return _peak1(_stereo(_kick(rate, 160.0, 50.0, 0.04, 0.35, rng=rng)))
    if name in ("hat", "hat_open", "shaker"):
        return _peak1(_stereo(_hat(rate, rng, 0.25 if name == "hat_open" else 0.06, 0.08 if name == "hat_open" else 0.02)))
    kind = {"conga": "perc", "bongo": "perc"}.get(name, name)
    return _peak1(fills._synth_hit(kind, rate, rng, 0.8 if name == "conga" else 1.3))


def _add(x: np.ndarray, y: np.ndarray, at: int, g: float = 1.0) -> None:
    if at < len(x):
        m = min(len(y), len(x) - at)
        x[at:at + m] += y[:m] * g


def _drums(x: np.ndarray, pattern: dict, beats: np.ndarray, voices: dict, gen: np.random.Generator,
           bpb: int) -> None:
    """Write one bar of a pattern; ``beats`` = the bar's beat frames, ``bpb + 1`` entries."""
    on = np.arange(bpb + 1)
    for name, (steps, g) in pattern.items():
        for s in steps:
            if s < bpb * 4:
                at = int(round(np.interp(s / 4, on, beats)))
                _add(x, voices[name], at, g * (1.0 + 0.06 * float(gen.uniform(-1, 1))))


def _rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(x, dtype=np.float64)))) if len(x) else 0.0


def _bars(d: Deck, first: int, last: int) -> list[int]:
    return [int(d.bar_frames[vbar(d, k)]) for k in range(first, last + 1)]


def _riff(d: Deck, first: int, last: int, out_lens: list[int], rate: int, low_end: bool = False):
    """Native intro bars [first, last) of the deck's own harmonic stem, on ``out_lens`` frames.
    Near-silent stem (a bed of drums + bass only): the intro's low end instead."""
    if d.intro_other is None:
        return None
    src = _bars(d, first, last)
    other = np.asarray(d.intro_other[:src[-1]], np.float32)
    if len(other) < src[-1]:
        return None
    instr = np.asarray(d.mix[:src[-1]], np.float32) - np.asarray(d.vocals[:src[-1]], np.float32)
    low = sosfilt(butter(4, 160.0, "low", fs=rate, output="sos"), instr, axis=0).astype(np.float32)
    if _rms(other[src[0]:]) < SILENT_RMS:
        other = low * 0.8
    elif low_end:
        other = other + low * 0.8
    if _rms(other[src[0]:]) < SILENT_RMS:
        return None
    return warp(other, src, out_lens, rate)


def _level_to(riff: np.ndarray, drums: np.ndarray, db: float) -> np.ndarray:
    return riff * (max(_rms(drums), 1e-4) * 10 ** (db / 20) / max(_rms(riff), 1e-9))


def load_shouts(root: str | Path | None = None, rate: int = fills.SAMPLE_RATE
                ) -> tuple[list[tuple[str, np.ndarray, dict]], str]:
    """Licensed MC shouts (name, stereo pcm at peak 1, source record) and why none if empty."""
    root = root or os.environ.get(MC_ENV)
    if not root:
        return [], f"no licensed MC shouts: {MC_ENV} is not set (CC0/public domain recordings + SOURCE.json)"
    root = Path(root)
    meta = root / "SOURCE.json"
    if not meta.exists():
        return [], f"{root}: no SOURCE.json licence record"
    src = json.loads(meta.read_text(encoding="utf-8"))
    lic = str(src.get("license", "unknown"))
    up = lic.upper()
    # same rule as sounds.build, stricter: DJAI-091 says CC0/public domain only
    if not (up.startswith("CC0") or up in ("PUBLIC DOMAIN", "PD")):
        return [], f"{root}: licence {lic} not accepted"
    out = []
    for p in sorted(root.iterdir()):
        if p.suffix.lower() in (".wav", ".flac", ".ogg"):
            x, sr = sf.read(str(p), dtype="float64", always_2d=True)
            if x.shape[1] == 1:
                x = np.repeat(x, 2, axis=1)
            out.append((p.stem, _peak1(_resample(x[:, :2], sr, rate)), src))
    return out, "" if out else f"{root}: no audio files"


def _shout(x: np.ndarray, index: int, seed: int, at: int, end: int, rate: int, ref_rms: float) -> dict:
    """The ``vocal`` layer: every second bridge, one shout, after the tail's first downbeat,
    finished before the last beat's fill. DJAI-004: no song sings during a bridge."""
    shouts, why = load_shouts(rate=rate)
    if not shouts:
        return {"status": "off", "reason": why}
    if index % 2:
        return {"status": "off", "reason": "sparse: this bridge has no shout"}
    name, pcm, src = shouts[seed % len(shouts)]
    if len(pcm) > end - at:
        return {"status": "off", "reason": f"{name} does not fit before the fill"}
    g = ref_rms / max(_rms(pcm), 1e-9)
    _add(x, pcm.astype(x.dtype), at, g)
    return {"status": "on", "shout": name, "at_bridge_s": round(at / rate, 3), "license": src.get("license"),
            "source": src.get("id")}


def build_bridge(a: Deck, b: Deck, a_bpm: float, b_bpm: float, *, index: int = 0, prev_style: str | None = None,
                 style: str | None = None, rate: int = fills.SAMPLE_RATE, library=None) -> Bridge:
    """Render the bridge from ``a`` (exit tempo ``a_bpm``) into ``b`` (dropping on native intro bar
    ``INTRO_BARS - CUT_INTRO_BARS``, entry tempo ``b_bpm``). Same arguments, same audio.
    Raises ``BridgeError`` when the incoming deck has no stem to carry the connection."""
    if b.intro_other is None:
        raise BridgeError(f"{b.name} has no harmonic intro stem to build a bridge from")
    style = style or choose_style(a_bpm, b_bpm, prev_style)
    spec = STYLES[style]
    seed = zlib.crc32(f"{a.name}>{b.name}|{index}".encode())
    gen = np.random.default_rng(seed)
    bpb = int(b.beats_per_bar)
    head, ramp, tail = _sections(style, abs(a_bpm - b_bpm))
    drop = INTRO_BARS - CUT_INTRO_BARS
    src = _bars(b, drop - tail, drop)
    tail_lens = [int(y - x) for x, y in zip(src, src[1:])]
    beats = _beat_frames(a_bpm, head, ramp, tail_lens, b_bpm, bpb, rate)
    edges = beats[::bpb]
    bar_lens = [int(n) for n in np.diff(edges)]
    n = int(edges[-1])
    lib = fills._open_library(library) if library is not None else fills.default_library()
    if style == "halftime":
        fast_first = a_bpm > b_bpm
        sections = [spec["fast"] if fast_first else spec["slow"]] * head + [spec["slow"] if fast_first else spec["fast"]] * tail
    else:
        sections = [spec["head"]] * head + [spec["ramp"]] * ramp + [spec["tail"]] * tail
    names = sorted({v for sec in sections for v in sec})
    voices = {v: _voice(v, spec["genre"], seed + k, lib, rate) for k, v in enumerate(names)}
    x = np.zeros((n, 2), np.float64)
    for k, sec in enumerate(sections):
        _drums(x, sec, beats[k * bpb:(k + 1) * bpb + 1], voices, gen, bpb)
    drums_rms = _rms(x)
    kit, riff = x.copy(), np.zeros_like(x)
    if spec["riser"] and ramp:
        a0, a1 = int(edges[head]), int(edges[head + ramp])
        rise, preset = sweep_for("mix_last_bar", a1 - a0, rate, x[a0:a1].astype(np.float32), seed, beats_per_bar=bpb)
        x[a1 - len(rise):a1] += rise
    riff_in = _riff(b, drop - tail, drop, tail_lens, rate, spec["low_end"])
    if riff_in is None:
        raise BridgeError(f"{b.name}: harmonic stem too quiet or too short to carry a bridge")
    t0 = int(edges[head + ramp])
    riff[t0:] = _level_to(riff_in, x[t0:], RIFF_DB)
    h1 = int(edges[head])
    riff_out = _riff(a, INTRO_BARS - head, INTRO_BARS, bar_lens[:head], rate)     # optional: its own harmony
    if riff_out is not None:
        riff[:h1] = _level_to(riff_out, x[:h1], RIFF_DB)
    x += riff
    fill_kind = spec["fill"][seed % len(spec["fill"])]
    fill, fmeta = fills.make_fill(fill_kind, 60.0 / b_bpm, rate, length_beats=2.0, seed=seed, library=lib,
                                  style=spec["genre"])
    fill = sosfilt(butter(2, fmeta["hp_hz"], "high", fs=rate, output="sos"), np.asarray(fill, np.float64), axis=0)
    if len(fill) < n:
        fill = fill * 0.55 * min(1.0, 2.0 * drums_rms / max(_rms(fill), 1e-9))
        x[n - len(fill):] += fill
        kit[n - len(fill):] += fill
    mc = _shout(x, index, seed, t0, n - len(fill), rate, drums_rms)
    edge = max(2, int(EDGE_S * rate))
    x[:edge] *= np.linspace(0.0, 1.0, edge)[:, None]
    fills._tail_to_zero(x, n - edge)
    pk = float(np.abs(x).max())
    if pk < 1e-6:
        raise BridgeError("the bridge rendered silent")
    scale = PEAK_LIN / pk
    pcm = (x * scale).astype(np.float32)
    tempo = [round(60.0 * bpb * rate / float(L), 3) for L in bar_lens]
    info = {"style": style, "bars": len(bar_lens), "sections": {"head": head, "ramp": ramp, "tail": tail},
            "fill": fmeta["kind"], "seed": seed, "kit": "library" if lib is not None else "synth",
            "riff": {"incoming_native_intro_bars": [drop - tail, drop], "outgoing": riff_out is not None,
                     "low_end": spec["low_end"]}, "mc": mc}
    return Bridge(style, pcm, bar_lens, tempo, [bpb] * len(bar_lens), info,
                  (kit * scale).astype(np.float32), (riff * scale).astype(np.float32))


def _section_levels(br: Bridge, gain: np.ndarray) -> dict:
    """RMS dBFS of the kit and the riff per bridge section, under the fader curve ``gain``."""
    def level(layer: np.ndarray, a: int, b: int) -> float | None:
        v = _rms(layer[a:b] * gain[a:b, None])
        return round(20 * float(np.log10(v)), 2) if v > 1e-6 else None
    out, a, k = {}, 0, 0
    for name in ("head", "ramp", "tail"):
        bars = int(br.info["sections"][name])
        if bars:
            b = a + sum(br.bar_lens[k:k + bars])
            out[name] = {"bars": bars, "kit_rms_dbfs": level(br.kit, a, b), "riff_rms_dbfs": level(br.riff, a, b)}
            a, k = b, k + bars
    return out


def level_bridge(pcm: np.ndarray, out_ref: np.ndarray, in_ref: np.ndarray, rate: int,
                 br: Bridge | None = None) -> tuple[np.ndarray, dict]:
    """Bring the bridge to the songs around it: between their loudness (``TOWARD_INCOMING``), peaks at
    ``PEAK_LIN`` with at most ``MAX_LIMIT_DB`` of limiting (a kit's crest can leave it short of target).
    With ``br`` also: its last 2 bars come down to ``TAIL_OVER_LU`` over the first bars of ``in_ref``,
    the fader moving over the bar before them, and the report gets ``tail_ride_db`` and ``sections``."""
    la, lb = _lufs(out_ref, rate), _lufs(in_ref, rate)
    target = la + TOWARD_INCOMING * (lb - la) if la is not None and lb is not None else la if lb is None else lb
    own = _lufs(pcm, rate)
    gain = 1.0
    if target is not None and own is not None:
        gain = 10 ** ((target - own) / 20)
    room = PEAK_LIN / max(float(np.abs(pcm).max()), 1e-9) * 10 ** (MAX_LIMIT_DB / 20)
    fader = float(min(gain, room))
    y = np.asarray(pcm, np.float32) * fader
    g = gain_curve(y, PEAK_LIN, rate)
    y = y * g[:, None]
    tail_db = 0.0
    if br is not None:
        n = sum(br.bar_lens[-2:])
        la = short_term_lufs(y[-n:], rate, win_s=n / rate)[1]
        lb = short_term_lufs(in_ref[:n], rate, win_s=n / rate)[1]
        if len(la) and len(lb) and len(in_ref) >= rate:
            tail_db = -max(0.0, float(la[0] - lb[0]) - TAIL_OVER_LU)
        if tail_db < -0.05:
            G = 10 ** (tail_db / 20)
            s, r = len(y) - n, br.bar_lens[-3]
            ride = np.ones(len(y), np.float32)
            ride[s - r:s] = 1 + (G - 1) * (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, r)))
            ride[s:] = G
            y = y * ride[:, None]
            g = g * ride
    row = {"target_lufs": None if target is None else round(target, 2), "bridge_lufs": None,
           "gain_db": round(20 * float(np.log10(max(min(gain, room), 1e-9))), 2),
           "limit_db": round(-20 * float(np.log10(max(float(g.min()), 1e-9))), 2),
           "peak_dbfs": round(20 * float(np.log10(max(float(np.abs(y).max()), 1e-9))), 2)}
    v = _lufs(y, rate)
    row["bridge_lufs"] = None if v is None else round(v, 2)
    if br is not None:
        row.update(tail_ride_db=round(tail_db, 2), sections=_section_levels(br, g * fader))
    return y, row


def plan_bridges(decks: list[Deck], joins: list[dict], cuts: list[bool], bpms: list[tuple[float, float]],
                 rate: int) -> list[Bridge | None]:
    """One bridge per would-be tempo cut, in set order; None (and ``bridge_fallback`` on the join)
    when it can't be built: that join stays a tempo cut."""
    out: list[Bridge | None] = [None] * len(cuts)
    prev = None
    for k, cut in enumerate(cuts):
        if not cut:
            continue
        try:
            b = build_bridge(decks[k], decks[k + 1], bpms[k][1], bpms[k + 1][0], index=k, prev_style=prev, rate=rate)
        except Exception as exc:   # the cut is always there: a failed bridge must never cost the mix
            joins[k]["bridge_fallback"] = f"{type(exc).__name__}: {exc}"
            continue
        out[k], prev = b, b.style
        joins[k]["transition"] = "bridge"
        joins[k]["bridge"] = {**b.info, "tempo": b.tempo}
    return out
