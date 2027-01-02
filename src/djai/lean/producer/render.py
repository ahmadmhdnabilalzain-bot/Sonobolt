"""Plays a remix score: ``render(score, material, bars=None) -> Rendered``.

A track is made on its own (``render_track``): the instrument or the takes, its strip, its moves and effects. Made tracks
are kept (``render_cache``), keyed by all that went into them, so a revised score only makes what changed, in another run
too; they are made side by side in forked processes. Then the desk (``render_mix``): each track to the level its role has in the style, the score's level on
top, duck, pan, width, room between the parts, sends, buses, the whole-remix effects, the master.

``bars=(a, b)`` gives remix bars a up to b, not included: the same samples as in the whole remix (it is mixed whole and
cut, so tails and the master's gain are those of the whole). The remix is exactly its bars long.
"""
from __future__ import annotations

import hashlib
import json
import multiprocessing
import os
import time
import zlib
from collections.abc import Callable, Mapping
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from .. import SAMPLE_RATE
from ..daw.devices import Pan
from . import credits, devices, doubling, risers, sound_registry, styles, take_clean, voice
from . import render_loud as levels
from . import render_mix as desk
from . import score as sc
from .devices_master import QUIET_LUFS, attack_db
from .devices_presets import chain_for, master_for
from .render_cache import Cache, fingerprint, folder
from .render_parts import Clock, RenderError, drummer, envelope, notes_of, silences
from .render_track import FLOOR, Built, Job, build

__all__ = ["Cache", "RenderError", "Rendered", "render"]

OFF_DB = -60.0                  # a level move this low is silence
PARALLEL_FROM_S = 600.0         # tracks x seconds of remix from which forked workers pay for themselves
MOST_WORKERS = 3                # each holds a whole part in memory
WORKER_FRAMES = 48_000_000      # processes x frames of remix that fit under 5 GB: a track takes up to 90 bytes a frame
FX_BARS = {"impact": 2.0, "crash": 2.0, "reverse": 2.0}
CLEAN_LIMITING_DB = 3.0         # past this the limiter takes more than attacks survive cleanly: the report says so
MOST_TAKE_LIFT_DB = 24.0        # a take that needs more is next to silence: it is not made to play as singing
END_FADE_S = 0.02
TAIL_POWER = 1e-2               # a bar 20 dB under a track's loudest holds its tail, not its playing
VOICE_PARTS = ("voice", "lead", "backing")


CACHE = Cache(folder=folder())
_GROOVES: dict = {}             # a song's drummer, read once
OWN_RECORDS = ("producer.json", take_clean.KEPT)      # written into a song's folder during a run


@dataclass
class _Strip:
    """How one made track stands in the mix."""
    built: Built
    clock: Clock
    gain_db: float
    level: list | None              # the "level" move
    duck: np.ndarray | None         # over the frames the track has
    below: float                    # the duck only under this frequency (0: all of it)
    pan: float | list
    width: float | list
    spans: tuple = ()               # frames of silence

    def placed(self, moved: bool = True) -> np.ndarray:
        """The track after fader, duck, width and pan, its frames [built.start, built.end). ``moved``: with its level move."""
        a, b = self.built.start, self.built.end
        x = self.built.audio
        x *= np.float32(10 ** (self.gain_db / 20))
        if self.level and moved:
            db = envelope(self.level, a, b, self.clock)
            x *= np.where(db <= OFF_DB, 0.0, 10 ** (db / 20)).astype(np.float32)[:, None]
        if self.duck is not None and len(x):
            desk.apply_duck(x, self.duck, self.below)
        if isinstance(self.width, list) or self.width != 1.0:
            width = envelope(self.width, a, b, self.clock) if isinstance(self.width, list) else self.width
            mid, side = 0.5 * (x[:, 0] + x[:, 1]), 0.5 * (x[:, 0] - x[:, 1]) * np.asarray(width, np.float32)
            x = np.stack((mid + side, mid - side), axis=1)
        if isinstance(self.pan, list) or self.pan:
            pan = envelope(self.pan, a, b, self.clock) if isinstance(self.pan, list) else self.pan
            left, right = Pan.gains(pan)
            x[:, 0] *= np.asarray(left, np.float32)
            x[:, 1] *= np.asarray(right, np.float32)
        desk.mute(x, a, self.spans, self.clock.rate)
        return x


class Tracks(Mapping):
    """{track name: (frames, 2) over the rendered bars}, each after its fader, duck and pan, before sends and buses. Worked
    out when asked for, so that twenty tracks are not held twice."""

    def __init__(self, strips: dict[str, _Strip], a: int, b: int):
        self._strips, self._a, self._b = strips, a, b

    def __getitem__(self, name: str) -> np.ndarray:
        strip = self._strips[name]
        out = np.zeros((self._b - self._a, 2), np.float32)
        lo, hi = max(strip.built.start, self._a), min(strip.built.end, self._b)
        if hi > lo:
            out[lo - self._a:hi - self._a] = strip.placed()[lo - strip.built.start:hi - strip.built.start]
        return out

    def __iter__(self):
        return iter(self._strips)

    def __len__(self):
        return len(self._strips)


@dataclass(frozen=True)
class Stem:
    """Part of a remix at the levels of the whole: which tracks are heard, the whole mix's ``report["master"]``, and whether
    the remix's own effects sound."""
    heard: frozenset
    master: dict
    effects: bool


@dataclass
class Rendered:
    rate: int
    mix: np.ndarray                             # (frames, 2) float32; None with ``tracks_only``
    tracks: Mapping                             # {name: (frames, 2)}
    at: Callable[[float], int]                  # the frame in ``mix`` of a remix bar
    report: dict
    into: np.ndarray | None = None              # the mix as it went into the master (section levels set), over the same bars
    returns: dict | None = None                 # ``parts=True``: {"room" | "hall" | "echo" [+ " (singer)"]: as it goes into the mix}
    buses: dict | None = None                   # ``parts=True``: {the label of ``report["buses"]``: as it goes into the mix}


# ---------------------------------------------------------------- the tracks
def _groove(material) -> tuple:
    """Where the song's drummer puts each sixteenth, in sixteenths."""
    if (told := getattr(material, "groove", None)) is not None:
        return tuple(told)
    who = _identity(material)
    if who not in _GROOVES:
        found: tuple = ()
        if "drums" in material.parts:
            drums = material.take("drums", 1, material.bars + 1, material.bpm)
            found = drummer(drums, Clock(material.bpm, material.rate))
        _GROOVES[who] = found
    return _GROOVES[who]


def _chop_sound(material, name: str, chop: dict, bpm: float) -> sound_registry.Sound:
    try:
        return voice.chop(material.song, chop, name, bpm)
    except Exception as exc:  # noqa: BLE001
        raise RenderError(f"chop {name!r}: {type(exc).__name__} {exc}") from exc


def _per_bar(squares: np.ndarray, start: int, clock: Clock, bars: int) -> np.ndarray:
    """Mean power of each remix bar of a part that begins at frame ``start``; ``squares``: left² + right² of its frames."""
    power = np.zeros(bars)
    for n in range(bars):
        i, j = clock.frame(n + 1), clock.frame(n + 2)
        power[n] = float(squares[max(i - start, 0):max(j - start, 0)].sum(dtype=np.float64)) / (2 * (j - i))
    return power


def _lost(before: float | None, after: float | None) -> float | None:
    """dB of attack lost between two readings; None where either could not be read."""
    return None if before is None or after is None else round(before - after, 2)


def _written(sections: list, power: np.ndarray, plain: np.ndarray) -> list[float]:
    """dB the score's level moves write in each section, from the tracks' summed power with and without them."""
    out = []
    for s in sections:
        bars = slice(int(float(s["from"]) - 1), int(np.ceil(float(s["to"]) - 1)))
        had, has = float(plain[bars].sum()), float(power[bars].sum())
        out.append(max(10 * float(np.log10(max(has, 1e-20) / had)), -40.0) if had > 1e-12 else 0.0)
    return out


def _channel(track: dict, job: Job, style: str | None, widths: dict) -> list:
    """The track's strip as [(kind, settings)]: the score's own, else the style's finish of its element
    (``styles.finish_for``), else the usual chain of its role in the style."""
    if "strip" in track:
        return [(d["kind"], {k: v for k, v in d.items() if k not in ("kind", "why")}) for d in track["strip"]]
    finish = styles.finish_for(style, track, job.role, job.clock.bpm)
    chain = [(d["kind"], {k: v for k, v in d.items() if k != "kind"}) for d in finish] if finish else chain_for(job.role, style)
    steps = []
    for kind, settings in chain:
        if kind == "deesser" and job.part in VOICE_PARTS:      # ``voice.take`` has tamed the s-sounds already
            continue
        if kind == "width" and job.role in widths:             # the style says the width: not twice
            settings = {k: v for k, v in settings.items() if k != "width"}
        steps.append((kind, settings))
    return steps


def _bus_gain(moves: dict, a: int, b: int, clock: Clock) -> np.ndarray:
    """What a bus's level move does over the frames [a, b), as a factor."""
    db = envelope(moves["level"], a, b, clock)
    return np.where(db <= OFF_DB, 0.0, 10 ** (db / 20)).astype(np.float32)


def _bus_moved(moves: dict, part: np.ndarray, at: np.ndarray, clock: Clock) -> np.ndarray:
    """``part`` (a score's bus after its strip; its frames are the remix's frames ``at``) under the bus's moves."""
    for what in ("highpass", "lowpass", "width"):
        if moves.get(what) and len(at):
            curve = envelope(moves[what], int(at[0]), int(at[-1]) + 1, clock, hz=what != "width")[at - at[0]]
            part = devices.strip("move", what=what, curve=curve).process(part, 0)
    if moves.get("level") and len(at):
        part = part * _bus_gain(moves, int(at[0]), int(at[-1]) + 1, clock)[at - at[0]][:, None]
    return part


def _job(track: dict, score: dict, material, clock: Clock, total: int, style: str | None, widths: dict) -> Job:
    name, bars = track["name"], score["bars"]
    moves = track.get("moves") or {}
    job = Job(name=name, role="song", clock=clock, total=total, bars=bars, fx=track.get("fx") or [],
              moves={k: moves[k] for k in ("lowpass", "highpass") if moves.get(k)}, spans=silences(score, name, clock, total))
    if "sound" in track:
        chop = (score.get("chops") or {}).get(track["sound"][5:]) if track["sound"].startswith("chop.") else None
        job.sound = _chop_sound(material, track["sound"][5:], chop, clock.bpm) if chop else sound_registry.sounds()[track["sound"]]
        job.role = track.get("role") or job.sound.role
        job.values = track.get("values") or {}
        if track.get("play") and all("under" in p for p in track["play"]):
            job.under = track["play"][0]["under"]
        job.moving = {k.removeprefix("values."): v for k, v in (track.get("moves") or {}).items() if k.startswith("values.") and v}
        job.cents = 0.0 if chop else float(score.get("cents", 0))
        job.notes = notes_of(track, job.sound, score, material, clock, tuned=not chop,
                             groove=_groove(material) if track.get("groove") else ())
        if not job.notes:
            raise RenderError(f"track {name!r}: nothing of it falls in the remix")
    else:
        job.part, job.takes = track["part"], track.get("play") or []
        job.role = track.get("role") or ("voice" if job.part in VOICE_PARTS else "song")
        if not job.takes:
            raise RenderError(f"track {name!r}: it has no take to play")
        job.nudge = int(round(float(track.get("nudge_ms", 0)) * clock.rate / 1000))
    job.strip = _channel(track, job, style, widths)
    return job


def _starts(job: Job) -> list[int]:
    if job.sound is not None:
        return [n.start for n in job.notes]
    return [max(job.clock.frame(float(p["at"])) + job.nudge, 0) for p in job.takes]


def _identity(material) -> str:
    """A song folder by its files; what the studio writes there itself (``producer.json``, the takes' readings) is not
    part of the song. Anything else by the object."""
    where = getattr(material, "folder", None)
    if where and (Path(where) / "song.json").is_file():
        files = [(p.name, p.stat().st_size, p.stat().st_mtime_ns) for p in sorted(Path(where).iterdir())
                 if p.suffix in (".npy", ".json") and p.name not in OWN_RECORDS]
        return f"{Path(where).resolve()} {material.bpm} {files}"
    return f"object {id(material)}"


def _key(job: Job, score: dict, track: dict, material, heard: tuple = ()) -> tuple[str, bool]:
    """All that the made track depends on (not its level, pan, sends or duck, which the desk does), and whether that can be
    told again in another process."""
    told = [job.clock.bpm, job.clock.rate, job.total, job.bars, job.role, job.strip, job.moves, job.fx, job.spans, job.chokes, job.moving]
    who = _identity(material)
    lasting = not who.startswith("object ")
    if job.sound is not None:
        # a chop is what the score says it is; a registered sound is this code's, or else known only by its ``make``
        made_by = getattr(getattr(job.sound.make, "func", job.sound.make), "__module__", "") or ""
        if track["sound"].startswith("chop."):
            which = score["chops"][track["sound"][5:]]
        elif made_by.startswith(f"{__package__}."):
            which = made_by
        else:
            which, lasting = id(job.sound.make), False
        told += [job.sound.name, which, job.cents if job.sound.kind == "drum" else 0, job.sound.values(job.values),
                 [(n.start, n.length, n.pitch, n.velocity, n.semis) for n in job.notes]]
    else:
        told += [job.part, job.takes, job.nudge]
    if heard:
        told.append(heard)
    said = json.dumps([told, who, fingerprint()], sort_keys=True, default=repr)
    return hashlib.sha256(said.encode()).hexdigest(), lasting


_SHARED: tuple = ()             # (jobs, material), read by the forked workers


def _work(k: int) -> Built:
    jobs, material = _SHARED
    return build(jobs[k], material)


def _cost(job) -> int:
    """How long a track is likely to take to make, in notes: a take is stretched, and a kit's tops are made hit by hit."""
    if job.sound is None:
        return 100 * len(job.takes)
    by_hit = job.sound.name.startswith("kit.") and job.sound.name.rsplit("_", 1)[-1] in ("hat", "openhat", "shaker", "ride", "perc")
    return len(job.notes) * (10 if by_hit else 1)


def _one_thread() -> None:
    """In a forked builder: its linear algebra on one thread. The builders are side by side already, and the library's own
    threads only spin beside them (the same samples; ``threadpoolctl`` comes with librosa, and without it nothing changes)."""
    try:
        from threadpoolctl import threadpool_limits
    except ImportError:
        return
    threadpool_limits(1, user_api="blas")


def _build_all(jobs: list[Job], material, workers: int) -> list[Built]:
    global _SHARED
    if not workers or len(jobs) < 2 or "fork" not in multiprocessing.get_all_start_methods():
        return [build(job, material) for job in jobs]
    _SHARED = (jobs, material)
    try:
        with ProcessPoolExecutor(min(workers, len(jobs)), mp_context=multiprocessing.get_context("fork"), initializer=_one_thread) as pool:
            order = sorted(range(len(jobs)), key=lambda k: -_cost(jobs[k]))      # the long ones first: they set the end
            made = dict(zip(order, pool.map(_work, order)))
        return [made[k] for k in range(len(jobs))]
    finally:
        _SHARED = ()


def _side(todo: int, total: int, rate: int, asked: int | None, cores: int) -> int:
    """Forked processes that make ``todo`` tracks of a remix ``total`` frames long, 0: they are made in this one; ``asked``:
    the caller's own number. A long remix gets one, so that what its instruments read goes when it does."""
    if asked is not None:
        return min(asked, MOST_WORKERS) if asked > 1 else 0
    if todo * total / rate < PARALLEL_FROM_S or cores < 2:
        return 0
    return min(cores, MOST_WORKERS, max(1, WORKER_FRAMES // total))


def _label(where: tuple) -> str:
    """A bus by the score's own name, else "desk <name>"."""
    return where[1] if where[0] == "score" else f"desk {where[1]}"


def _onsets(built: Built, rate: int) -> list[tuple[int, float]]:
    """Where a take hits: a 5 ms block 6 dB over the 30 ms before it, within 24 dB of the loudest, 100 ms apart."""
    hop = int(0.005 * rate)
    n = built.length // hop
    if not n:
        return []
    level = np.sqrt(np.mean(np.square(built.audio[:n * hop]).reshape(n, 2 * hop), axis=1))
    before = np.convolve(level, np.ones(6) / 6)[:n]
    before = np.concatenate((np.zeros(1), before[:-1]))
    out, last = [], -(10 ** 9)
    for i in np.flatnonzero((level > 2 * before) & (level > level.max() * 10 ** (-24 / 20))):
        at = built.start + int(i) * hop
        if at - last >= 0.1 * rate:
            out.append((at, 1.0))
            last = at
    return out


def _hits(job: Job, built: Built) -> list[tuple[int, float]]:
    if job.sound is None:
        return _onsets(built, job.clock.rate)
    return [(n.start, n.velocity) for n in job.notes if not any(a <= n.start < b for a, b in job.spans)]


# ---------------------------------------------------------------- the whole-remix effects
@lru_cache(maxsize=64)
def _transition(kind: str, seconds: float, bpm: float, rate: int, key: str | None, seed: int, cents: float) -> np.ndarray:
    """``risers.make``, made once for the same asking."""
    x = np.asarray(risers.make(kind, seconds, bpm, rate, key=key, seed=seed, cents=cents), np.float32)
    x.flags.writeable = False
    return x


def _effect(item: dict, score: dict, clock: Clock) -> tuple[int, np.ndarray]:
    kind = item["kind"]
    where = float(item.get("at", item.get("from")))
    said = f"fx {kind} at bar {where:g}"
    if kind in sc.FX_SPAN:
        seconds = (clock.frame(float(item["to"])) - clock.frame(where)) / clock.rate
    else:
        seconds = FX_BARS[kind] * 240.0 / clock.bpm
    try:
        x = _transition(kind, seconds, clock.bpm, clock.rate, score.get("key"), zlib.crc32(f"{kind} {where:g}".encode()),
                        float(score.get("cents", 0)))
        peak = float(risers.peak_at(kind, seconds))
    except Exception as exc:  # noqa: BLE001
        raise RenderError(f"{said}: {type(exc).__name__} {exc}") from exc
    if x.ndim != 2 or x.shape[1] != 2 or not np.isfinite(x).all():
        raise RenderError(f"{said}: no finite (frames, 2) audio came back")
    return clock.frame(where) - (0 if kind in sc.FX_SPAN else int(round(peak * clock.rate))), x


def _cut_by_silence(x: np.ndarray, start: int, spans: tuple, rate: int) -> np.ndarray:
    edge = int(0.003 * rate)
    x = np.array(x, np.float32)
    for a, b in spans:
        if start < a:                          # what rang before the silence does not come back after it
            x = np.array(x[:a - start])
            n = min(edge, len(x))
            if a - start <= len(x) and n:
                x[-n:] *= np.linspace(1, 0, n, dtype=np.float32)[:, None]
        else:
            x[max(a - start, 0):max(b - start, 0)] = 0
    return x


# ---------------------------------------------------------------- the desk
def render(score: dict, material, bars: tuple[float, float] | None = None, *, cache: Cache | None = None,
           workers: int | None = None, stem: Stem | None = None, parts: bool = False,
           finished: tuple[np.ndarray, dict] | None = None, tracks_only: bool = False) -> Rendered:
    """Play ``score`` with the song ``material``. ``bars=(a, b)``: only remix bars a up to b. ``cache``: where made tracks are
    kept (the module's own when None). ``workers``: processes that make tracks side by side (None: as many as fit in memory
    and cores; none forked for a small job). ``stem``: only part of it, at the whole mix's levels (``render_versions.stem``):
    every track still ducks and makes room as it did. ``parts``: also give the sends' returns and the buses, each by itself, as
    they go into the mix (before the section levels and the master): together they are the mix that goes in. ``finished``:
    ``(mix, report)`` of an earlier render of this same score, the whole remix: only the tracks are made anew (from what is
    kept), no bus, return or master is run, and that mix and report come back with them. ``tracks_only``: the same without
    either, for who auditions a part: ``mix`` is None and the report says of each track what the desk set for it."""
    began = time.monotonic()
    credits.fetch_needed(score)                 # only where a server fetches as it goes
    if wrong := sc.check(score, {"key": getattr(material, "key", None), **material.facts()}):
        raise RenderError("; ".join(wrong))
    cache = CACHE if cache is None else cache
    rate = int(material.rate)
    if rate != SAMPLE_RATE:
        raise RenderError(f"the desk runs at {SAMPLE_RATE} Hz, the song is at {rate}")
    clock = Clock(float(score["bpm"]), rate)
    length = score["bars"]
    total = clock.frame(length + 1)
    a, b = (1.0, length + 1.0) if bars is None else (float(bars[0]), float(bars[1]))
    if not 1 <= a < b <= length + 1:
        raise RenderError(f"bars {bars} do not lie in 1 to {length + 1}")
    warnings: list[str] = []
    name = score.get("style")
    style = styles.style(name, score.get("variant")) if name else None       # ``check`` has refused an unknown one
    table = {**desk.BALANCE, **(style.balance if style else {})}
    widths = {"kick": 0.0, "bass": 0.0, **(style.width if style else {})}
    lufs = float((score.get("master") or {}).get("lufs", style.lufs if style else desk.DEFAULT_LUFS))

    tracks = score["tracks"]
    jobs = [_job(track, score, material, clock, total, name, widths) for track in tracks]
    groups: dict[str, list[int]] = {}           # a choke group: every hit of any of its tracks cuts what rings
    for track, job in zip(tracks, jobs):
        if "choke" in track:
            groups.setdefault(track["choke"], []).extend(_starts(job))
    for track, job in zip(tracks, jobs):
        if "choke" in track:
            job.chokes = tuple(sorted(set(groups[track["choke"]])))
    names = {job.name: i for i, job in enumerate(jobs)}
    listens = [sorted(sc.keys_of(track.get("strip"))) for track in tracks]
    keys: list = [None] * len(jobs)
    built: list[Built | None] = [None] * len(jobs)
    made_anew = 0
    # the tracks that listen to another one come second: what they listen to has to be there
    for turn in (False, True):
        here = [i for i in range(len(jobs)) if bool(listens[i]) == turn]
        for i in here:
            told_by = tuple((keys[names[n]], (tracks[names[n]].get("moves") or {}).get("level")) for n in listens[i])
            keys[i] = _key(jobs[i], score, tracks[i], material, tuple((k[0], level) for k, level in told_by))
            if told_by and not all(k[1] for k, _ in told_by):
                keys[i] = keys[i][0], False
            built[i] = cache.get(*keys[i])
        todo = [i for i in here if built[i] is None]
        for i in todo:
            jobs[i].keys = {n: (built[names[n]], (tracks[names[n]].get("moves") or {}).get("level")) for n in listens[i]}
        side = _side(len(todo), total, rate, workers, os.cpu_count() or 1)
        for i, made in zip(todo, _build_all([jobs[i] for i in todo], material, side)):
            built[i] = made
            cache.put(keys[i][0], made, material, keys[i][1])
        made_anew += len(todo)

    strips: dict[str, _Strip] = {}
    told: dict[str, dict] = {}
    kicks = [i for i, job in enumerate(jobs) if job.role == "kick"]
    kick_hits = sorted(h for i in kicks for h in _hits(jobs[i], built[i]))
    curves: dict[tuple, np.ndarray] = {}        # the ducks under the kick, each made once

    def under_kick(depth: float, beats: float) -> np.ndarray:
        if (depth, beats) not in curves:
            curves[depth, beats] = desk.duck_curve(kick_hits, depth, beats, clock, total)
        return curves[depth, beats]

    for track, job, made in zip(tracks, jobs, built):
        moves = track.get("moves") or {}
        level = float(track.get("level", 0))
        row = {"role": job.role, **({"sound": job.sound.name} if job.sound else {"part": job.part}), "level_db": level}
        duck, below = None, 0.0
        if spec := track.get("duck"):
            other = names[spec["by"]]
            hits = _hits(jobs[other], built[other])
            if not any(velocity >= desk.GHOST for _, velocity in hits):
                warnings.append(f"track {job.name!r}: its duck does nothing, {spec['by']!r} has no hit to follow")
            duck = desk.duck_curve(hits, spec["depth_db"], spec["beats"], clock, total, spec.get("curve", "pump"))
            below = float(spec.get("below", 0.0))
            row["duck"] = f"{spec['depth_db']:g} dB under {spec['by']} for {spec['beats']:g} beats"
        # "duck" left out: the style's for the role; a bass it says nothing of still gives up its lows on every kick
        elif "duck" not in track and kick_hits and style and job.role in style.duck:
            usual = style.duck[job.role]
            duck = under_kick(usual["depth_db"], usual["beats"])
            row["duck"] = f"{usual['depth_db']:g} dB under the kick for {usual['beats']:g} beats (the style's)"
        elif "duck" not in track and job.role == "bass" and kick_hits:
            duck, below = under_kick(desk.LOW_ROOM[1], desk.LOW_ROOM[2]), desk.LOW_ROOM[0]
            row["room"] = f"lows under {below:g} Hz give way to the kick by {desk.LOW_ROOM[1]:g} dB"
        gain = level
        if made.loud is None:
            warnings.append(f"track {job.name!r} is silent: its sound or take has nothing in it where it plays")
            row["loudness"] = None
        else:
            most = MOST_TAKE_LIFT_DB if job.sound is None else 40.0
            wanted = desk.REFERENCE_LUFS + table[job.role] - made.loud
            if job.under:                  # a doubling stands a set distance under the take of the part it lies on
                partner = next((j for j in jobs if j.part == job.under), None)
                if partner is None:
                    warnings.append(f"track {job.name!r} lies under the {job.under}, and no track plays a take of it")
                raised = next((float(t.get("level", 0)) for t in score["tracks"] if partner and t["name"] == partner.name), 0.0)
                wanted = desk.REFERENCE_LUFS + table[partner.role if partner else "song"] + raised - doubling.UNDER_DB - made.loud
            balance = float(np.clip(wanted, -60, most))
            if wanted > most:
                warnings.append(f"track {job.name!r} is next to silent at {made.loud:.0f} LUFS: it is lifted {most:g} dB and "
                                "no further" + (", look at the bars its takes are from" if job.part else ""))
            gain = balance + level
            row |= {"loudness": round(made.loud + gain, 2), "balance_db": round(balance, 2)}
        if duck is not None:                   # only where the track is: a curve a track over the whole remix adds up
            duck = np.array(duck[made.start:made.end])
        strips[job.name] = _Strip(made, clock, gain, moves.get("level"), duck, below,
                                  moves.get("pan") or float(track.get("pan", 0)), moves.get("width") or widths.get(job.role, 1.0),
                                  job.spans)
        told[job.name] = row
        warnings += [f"track {job.name!r}, {note}" for note in made.said]

    if finished is not None or tracks_only:     # the caller has the mix, or wants none: the tracks are all it lacks
        fa, fb = clock.frame(a), clock.frame(b)
        heard = {n: s for n, s in strips.items() if not stem or n in stem.heard}
        mix = report = None
        if finished is not None:
            mix, report = finished
            if mix.shape != (total, 2):
                raise RenderError(f"the finished mix is {len(mix)} frames, this score's remix {total}")
            mix = np.array(mix[fa:fb], np.float32)
        else:
            report = {"bars": [a, b], "bpm": clock.bpm, "seconds": round((fb - fa) / rate, 3), "tracks": told, "warnings": warnings,
                      "made": made_anew, "kept": len(jobs) - made_anew}
        return Rendered(rate, mix, Tracks(heard, fa, fb), lambda bar: clock.frame(bar) - fa, report)

    # what the others give way to: the voice and the lead as they stand
    rooms: dict[str, desk.Room] = {}              # by the roles that give way
    listeners: dict[str, list[str]] = {}
    for role, setting, who in desk.ROOM:
        listened = [s for job, s in zip(jobs, strips.values()) if job.role == role and s.built.length]
        if not listened or not any(job.role in who for job in jobs):
            continue
        key = np.zeros((total, 2), np.float32)
        for strip in listened:
            key[strip.built.start:strip.built.end] += strip.placed()
        # chords under the voice and under the lead share one band, so their cuts are one filtering
        room = rooms.setdefault(setting, desk.Room(None, setting))
        room.listen(key)
        for r in who:
            listeners.setdefault(r, []).append(role)
        del key

    in_bus = {member: bus for bus, spec in (score.get("buses") or {}).items() for member in spec["tracks"]}
    setting_of = {r: setting for _, setting, who in desk.ROOM for r in who}
    buses: dict[tuple, np.ndarray] = {}
    members: dict[tuple, set] = {}              # the tracks in each bus, for whose hits go through it
    struck = {job.name: [frame for frame, velocity in _hits(job, made) if velocity >= desk.GHOST]
              for job, made in zip(jobs, built)       # the rule's hits are kick, snare and clap, whatever role the score gives them
              if job.role in ("kick", "snare") or (job.sound is not None and job.sound.name.startswith(("kick.", "snare.", "clap.")))}
    through: dict[str, dict] = {}               # what each bus takes from the attack of the kick and snare in it
    sends: dict = {}
    everyone = silences(score, None, clock, total)
    energy, roles = {}, {}

    # the bass line tool's own level moves are its balance of the bass (muted where the singer is alone), not a move of the
    # score's: counted as written, they asked the master for verses 11 dB down
    from .bass_line import OWN as BASS_TOOLS_TRACKS
    moves_of = [bool((t.get("moves") or {}).get("level")) and t.get("name") not in BASS_TOOLS_TRACKS for t in tracks]
    bus_moves = {bus: spec.get("moves") or {} for bus, spec in (score.get("buses") or {}).items()}
    as_played, as_unmoved = np.zeros(length), np.zeros(length)

    def stand(k: int):
        """A track as it goes on to its bus and sends, with what the report says of it."""
        job, made = jobs[k], built[k]
        if not made.length or (stem and job.name not in stem.heard):
            return None
        x = strips[job.name].placed()
        if job.name in in_bus and job.role in listeners:       # a bus of the score's own: give way before it
            rooms[setting_of[job.role]].give_way(x, made.start)
            desk.mute(x, made.start, job.spans, rate)
        sq = np.square(x[:, 0], dtype=np.float32) + np.square(x[:, 1], dtype=np.float32)
        peak = float(max(x.max(initial=0.0), -x.min(initial=0.0)))
        # per bar: how loud it sits in the mix, for where it plays and what it hides
        power = _per_bar(sq, made.start, clock, length)
        plain = power
        if moves_of[k]:                 # what it would be without its level move, for what the score writes per section
            z = strips[job.name].placed(moved=False)
            sq = np.square(z[:, 0], dtype=np.float32) + np.square(z[:, 1], dtype=np.float32)
            plain = _per_bar(sq, made.start, clock, length)
        if (moves := bus_moves.get(in_bus.get(job.name), {})).get("level"):       # the bus's level move is written too
            g = _bus_gain(moves, made.start, made.end, clock)
            z = x * g[:, None]
            power = _per_bar(np.square(z[:, 0], dtype=np.float32) + np.square(z[:, 1], dtype=np.float32), made.start, clock, length)
        return x, peak, power, plain

    side = os.cpu_count() or 1
    with ThreadPoolExecutor(side) as pool:
        stood = (got for a in range(0, len(jobs), side) for got in pool.map(stand, range(a, min(a + side, len(jobs)))))
        for track, job, made, got in zip(tracks, jobs, built, stood):
            row = told[job.name]
            if got is None:
                row |= {"peak_db": None, "plays": ""}
                continue
            x, peak, power, plain = got
            as_played += power
            as_unmoved += plain
            start, end = made.start, made.end
            gives = job.role in listeners
            if gives:
                row["room"] = "gives way to the " + " and the ".join(dict.fromkeys(listeners[job.role]))
            if job.name in in_bus:
                where = ("score", in_bus[job.name])
            else:
                where = ("usual", desk.BUSES[job.role], setting_of[job.role] if gives else "")
            buses.setdefault(where, np.zeros((total, 2), np.float32))[start:end] += x
            members.setdefault(where, set()).add(job.name)
            moves = track.get("moves") or {}
            bus_db = float(score["buses"][in_bus[job.name]].get("level", 0)) if job.name in in_bus else 0.0
            # like the strip: left out, the style's for the role; written, these and no others
            own = track["sends"] if "sends" in track else (style.sends.get(job.role, {}) if style else {})
            row["sends"] = dict(own)
            for kind in ("room", "hall", "echo"):
                if moves.get(kind):
                    db = envelope(moves[kind], start, end, clock)
                    amount = np.where(db <= OFF_DB, 0.0, 10 ** (db / 20)).astype(np.float32)[:, None]
                elif own.get(kind, OFF_DB) > OFF_DB:
                    amount = np.float32(10 ** (own[kind] / 20))
                else:
                    continue
                # sent after the fader, so a bus turned down (or moved down) takes its tracks' room, hall and echo with it
                if bus_moves.get(in_bus.get(job.name), {}).get("level"):
                    amount = amount * _bus_gain(bus_moves[in_bus[job.name]], start, end, clock)[:, None]
                # the singer's own go apart: they give way to him, and no silence leaves them sounding, his own hole neither
                to = (kind, everyone, "sung") if job.role == "voice" else (kind, job.spans)
                if (width := float((track.get("send_width") or {}).get(kind, 1.0))) != 1.0:
                    to = (*to, "", width) if len(to) == 2 else (*to, width)
                sends.setdefault(to, np.zeros((total, 2), np.float32))[start:end] += x * amount * np.float32(10 ** (bus_db / 20))
            row["peak_db"] = round(float(20 * np.log10(peak + 1e-12)), 2)
            sounding = (power > FLOOR ** 2) & (power > TAIL_POWER * power.max())     # a tail ringing on is not playing
            row["plays"] = desk.bar_ranges((np.flatnonzero(sounding) + 1).tolist())
            raw = made.bands.sum(axis=1)          # the bands as made, brought to the level the track has in the mix
            energy[job.name] = made.bands * np.where(sounding & (raw > 1e-12), power / np.maximum(raw, 1e-12), 0.0)[:, None]
            roles[job.name] = job.role
            del x, got

    effects = []
    spans = silences(score, None, clock, total)
    for item in score.get("fx") or []:
        if item["kind"] == "silence":
            effects.append({"kind": "silence", "from": item["from"], "to": item["to"], "but": item.get("but") or []})
            continue
        if stem and not stem.effects:
            continue
        start, x = _effect(item, score, clock)
        where = float(item.get("at", item.get("from")))
        loud = desk.loudness(x, rate)
        x = _cut_by_silence(x, start, spans, rate)
        lo, hi = max(-start, 0), min(len(x), total - start)
        said = f"fx {item['kind']} at bar {where:g}"
        if loud is None or hi <= lo or np.abs(x[lo:hi]).max() <= FLOOR:
            warnings.append(f"{said} is not heard" + (": a silence swallows it" if spans else ""))
            continue
        gain = desk.REFERENCE_LUFS + table["fx"] - loud + float(item.get("level", 0))
        buses.setdefault(("usual", "fx"), np.zeros((total, 2), np.float32))[start + lo:start + hi] += x[lo:hi] * np.float32(10 ** (gain / 20))
        effects.append({"kind": item["kind"], "bar": where, "from_bar": round(clock.bar_of(start + lo), 3),
                        "to_bar": round(clock.bar_of(start + hi), 3), "loudness": round(loud + gain, 2)})

    fa, fb = clock.frame(a), clock.frame(b)
    came_back: dict | None = {} if parts else None
    mix = desk.returns(sends, clock, total, came_back)
    if came_back is not None:
        came_back = {name: np.array(x[fa:fb]) for name, x in came_back.items()}

    # the usual buses: those that give way do so together, then join their bus
    for where in [k for k in buses if k[0] == "usual" and len(k) == 3 and k[2]]:
        x = buses.pop(where)
        rooms[where[2]].give_way(x, 0)
        for job in jobs:
            if job.role in listeners and desk.BUSES[job.role] == where[1] and setting_of[job.role] == where[2]:
                desk.mute(x, 0, job.spans, rate)
        buses.setdefault(("usual", where[1], ""), np.zeros((total, 2), np.float32))[:] += x
        members.setdefault(("usual", where[1], ""), set()).update(members.get(where, ()))
        del x

    def bus(where: tuple) -> np.ndarray:
        x = buses.pop(where)                   # one bus at a time: each is copied several times on its way
        on = desk.islands(x, rate)
        if not len(on):
            return x
        hits = sorted(h for n in members.get(where, ()) for h in struck.get(n, ()))
        came = attack_db(x, np.array(hits), rate) if hits else None
        part = x[on]
        level = 0.0
        if where[0] == "score":
            spec = score["buses"][where[1]]
            level = float(spec.get("level", 0))
            heard = {}
            for n in sorted(sc.keys_of(spec.get("strip"))):       # the key as it stands in the mix, frame for frame
                strip, full = strips[n], np.zeros((total, 2), np.float32)
                if strip.built.length:
                    full[strip.built.start:strip.built.end] = strip.placed()
                heard[n] = full[on]
            for step in spec.get("strip") or []:
                one = (step["kind"], {k: v for k, v in step.items() if k not in ("kind", "why")})
                part = desk.run(f"bus {where[1]!r}", devices.chain(*devices.keyed([one], heard)), part)
            part = _bus_moved(bus_moves[where[1]], part, on, clock)
        elif style and style.buses.get(where[1]):              # the style's own table for this bus, in place of the desk's
            part = desk.run(f"bus {where[1]!r}", devices.chain_of(style.buses[where[1]]), part)
        else:
            for preset in desk.BUS_STRIPS.get(where[1], ()):
                part = desk.run(f"bus {where[1]!r}", devices.bus(preset), part)
        x[on] = part * np.float32(10 ** (level / 20))
        label = _label(where)
        heard = x[on]
        power = float(np.mean(np.square(heard, dtype=np.float32), dtype=np.float64))
        if power > 1e-12:
            through[label] = {"peak_over_average_db": round(float(20 * np.log10(np.abs(heard).max()) - 10 * np.log10(power)), 2)}
        if hits and label in through:
            through[label] |= {"hits": len(hits), "attack_lost_db": _lost(came, attack_db(x, np.array(hits), rate))}
        return x

    hits = sorted(h for found in struck.values() for h in found)
    as_made = None
    if hits and buses:                          # the tracks together as they stand, before any bus
        dry = np.zeros((total, 2), np.float32)
        for x in buses.values():
            dry += x
        as_made = attack_db(dry, np.array(hits), rate)
        del dry
    gone: dict | None = {} if parts else None
    for where in sorted(buses):
        x = bus(where)
        mix += x
        if gone is not None:
            gone[_label(where)] = np.array(x[fa:fb])
        del x

    kind = name if name in devices.STYLES else "house"
    clip_db = (score.get("master") or {}).get("clip_db", style.clip_db if style else None)
    clip_db = float(master_for(kind).get("clip_db", 0.0) if clip_db is None else clip_db)

    def run(x: np.ndarray, **settings) -> tuple[np.ndarray, dict]:
        # the master reports what these lose (kick, snare, clap at the score's own times); naming them changes no sample
        chain = devices.master(kind, lufs=lufs, max_limit_db=levels.MOST_LIMITING_DB, **{"clip_db": clip_db, "hits": hits, **settings})
        return desk.run("master", chain, x), dict(chain.report)

    rows = score.get("sections") or []
    if stem:
        mix, mastered, said_of_sections, into = levels.at_levels(mix, clock, rows, stem.master, run)
    else:
        mix, mastered, said_of_sections, into = levels.master(mix, clock, rows, lufs, run, _written(rows, as_played, as_unmoved),
                                                              hits, clip_db)
    mastered.setdefault("clip_db", 0.0 if stem else clip_db)          # the master says what it granted
    warnings += said_of_sections
    if as_made is not None and not stem:
        # for the report only, on the gate's reading of kick, snare and clap at the score's own times: the floors are the master's
        at = np.array(hits)
        went, came_out = attack_db(into, at, rate), attack_db(mix, at, rate)
        lost = _lost(as_made, came_out)
        mastered["attack"] = {"hits": len(hits), "attack_db": None if came_out is None else round(came_out, 2), "lost_db": lost,
                              "before_master_db": _lost(as_made, went), "in_master_db": _lost(went, came_out),
                              "warn_over_db": levels.MOST_ATTACK_LOST_DB}
        if lost is not None and lost > levels.MOST_ATTACK_LOST_DB:
            named = ", ".join(f"{bus!r} {row['attack_lost_db']:.1f} dB" for bus, row in sorted(through.items()) if row.get("attack_lost_db") is not None)
            warnings.append(f"master: kick and snare lose {lost:.1f} dB of attack from the tracks to the mix: "
                            f"{mastered['attack']['before_master_db']:.1f} before the master (buses: {named}), "
                            f"{mastered['attack']['in_master_db']:.1f} in it")
    # the master warns when a mix stays quiet; which bus keeps it there only the desk can tell
    reached = mastered.get("lufs")
    if not stem and through and reached is not None and reached < min(lufs - levels.REACHED_DB, QUIET_LUFS):
        spiky = max(through, key=lambda bus: through[bus]["peak_over_average_db"])
        warnings.append(f"master: under {QUIET_LUFS:g} LUFS ({reached:.1f}): the mix is too peaky or too thin for its master, which is "
                        f"cured in the balance; the bus with the highest peak over average is {spiky!r} "
                        f"({through[spiky]['peak_over_average_db']:.1f} dB)")
    premaster = np.maximum.reduceat(np.maximum(np.abs(into[:, 0]), np.abs(into[:, 1])), np.arange(0, total, rate // 100))
    # where nothing is let through, the silence is digital: the master's filters ring into none
    whole = silences({"fx": [f for f in score.get("fx") or [] if not f.get("but")]}, None, clock, total)
    desk.mute(mix, 0, whole, rate)
    edge = int(END_FADE_S * rate)
    mix[-edge:] *= np.linspace(1, 0, edge, dtype=np.float32)[:, None]

    limiting = mastered.get("max_limiting_db", 0)
    if mastered.get("asked_lufs") and (not mastered.get("reached") or limiting > CLEAN_LIMITING_DB):
        said = f"master: {mastered['said']}"
        if limiting > CLEAN_LIMITING_DB:
            # where the gain into the limiter would put the peaks over the ceiling by more than attacks take cleanly
            over = 10 ** ((mastered["ceiling_dbtp"] + CLEAN_LIMITING_DB - mastered["gain_db"]) / 20)
            where = sorted({int(clock.bar_of(i * (rate // 100))) for i in np.flatnonzero(premaster > over)})
            peakiest = sorted((t for t in told if told[t].get("peak_db") is not None), key=lambda t: -told[t]["peak_db"])[:3]
            said += (f"; attacks are not clean past {CLEAN_LIMITING_DB:g} dB of limiting and this takes {limiting:g}"
                     + (f", in bars {desk.bar_ranges(where)}" if where else "") + "; the highest peaks are of "
                     + ", ".join(f"{t!r} ({told[t]['peak_db']:.0f} dBFS)" for t in peakiest))
        warnings.append(said)
    if mastered.get("lufs") is None and "gain_db" not in mastered:
        warnings.append("the whole remix is silent")
    del premaster
    for who, hidden in desk.masked(energy, roles).items():
        told[who]["masked_bars"] = desk.bar_ranges(hidden)
        warnings.append(f"track {who!r} may be masked in bars {desk.bar_ranges(hidden)}")

    report = {"bars": [a, b], "bpm": clock.bpm, "seconds": round((fb - fa) / rate, 3), "master": mastered, "tracks": told,
              "buses": through, "fx": effects, "warnings": warnings, "credits": credits.credits(score), "made": made_anew, "kept": len(jobs) - made_anew,
              "render_seconds": round(time.monotonic() - began, 2)}
    heard = {n: s for n, s in strips.items() if not stem or n in stem.heard}
    return Rendered(rate, np.array(mix[fa:fb], np.float32), Tracks(heard, fa, fb), lambda bar: clock.frame(bar) - fa, report,
                    np.array(into[fa:fb], np.float32), came_back, gone)
