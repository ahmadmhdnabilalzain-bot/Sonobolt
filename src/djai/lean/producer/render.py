"""Plays a remix score: ``render(score, material, bars=None) -> Rendered``.

A track is made on its own (``render_track``): the instrument or the takes, its channel cleaning, its moves and effects.
Made tracks are kept, keyed by all that went into them, so a revised score only makes what changed; they are made side by
side in forked processes. Then the desk (``render_mix``): each track to the level its role has in the style, the score's
level on top, duck, pan, width, room between the parts, sends, buses, the whole-remix effects, the master.

``bars=(a, b)`` gives remix bars a up to b, not included: the same samples as in the whole remix (it is mixed whole and
cut, so tails and the master's gain are those of the whole). The remix is exactly its bars long.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import multiprocessing
import os
import time
import zlib
from collections import OrderedDict
from collections.abc import Callable, Mapping
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ..daw.devices import Pan
from . import render_mix as desk
from . import score as sc
from . import sound_registry
from .render_parts import Clock, RenderError, envelope, notes_of, silences
from .render_track import FLOOR, Built, Job, build

__all__ = ["Cache", "RenderError", "Rendered", "render"]

OFF_DB = -60.0                  # a level move this low is silence
PARALLEL_FROM_S = 600.0         # tracks x seconds of remix from which forked workers pay for themselves
FX_BARS = {"impact": 2.0, "crash": 2.0, "reverse": 1.0}
END_FADE_S = 0.02
PRESENCE_ROLES = ("lead", "chords", "texture")


class Cache:
    """Made tracks by what went into them, the longest unused dropped first when they pass ``budget`` bytes."""

    def __init__(self, budget: int = 1_500_000_000):
        self.budget, self.size, self.kept = budget, 0, OrderedDict()

    def get(self, key: str) -> Built | None:
        if key in self.kept:
            self.kept.move_to_end(key)
            return self.kept[key][0]
        return None

    def put(self, key: str, built: Built, owner=None) -> None:
        if key in self.kept or built.nbytes > self.budget:
            return
        self.kept[key] = (built, owner)      # ``owner``: held so that its identity stays its own
        self.size += built.nbytes
        while self.size > self.budget:
            self.size -= self.kept.popitem(last=False)[1][0].nbytes


CACHE = Cache()


@dataclass
class _Strip:
    """How one made track stands in the mix."""
    built: Built
    clock: Clock
    gain_db: float
    level: list | None              # the "level" move
    duck: np.ndarray | None         # over the whole remix
    pan: float | list
    width: float | list

    def placed(self) -> np.ndarray:
        """The track after fader, duck, width and pan, its frames [built.start, built.end)."""
        a, b = self.built.start, self.built.end
        x = self.built.audio * np.float32(10 ** (self.gain_db / 20))
        if self.level:
            db = envelope(self.level, a, b, self.clock)
            x *= np.where(db <= OFF_DB, 0.0, 10 ** (db / 20)).astype(np.float32)[:, None]
        if self.duck is not None:
            x *= self.duck[a:b][:, None]
        width = envelope(self.width, a, b, self.clock) if isinstance(self.width, list) else self.width
        if isinstance(self.width, list) or self.width != 1.0:
            mid, side = 0.5 * (x[:, 0] + x[:, 1]), 0.5 * (x[:, 0] - x[:, 1]) * np.asarray(width, np.float32)
            x = np.stack((mid + side, mid - side), axis=1)
        if isinstance(self.pan, list) or self.pan:
            pan = envelope(self.pan, a, b, self.clock) if isinstance(self.pan, list) else self.pan
            left, right = Pan.gains(pan)
            x[:, 0] *= np.asarray(left, np.float32)
            x[:, 1] *= np.asarray(right, np.float32)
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


@dataclass
class Rendered:
    rate: int
    mix: np.ndarray                             # (frames, 2) float32
    tracks: Mapping                             # {name: (frames, 2)}
    at: Callable[[float], int]                  # the frame in ``mix`` of a remix bar
    report: dict


# ---------------------------------------------------------------- what the neighbours give
def _neighbour(name: str):
    """A part of the producer that may not be here yet."""
    try:
        return importlib.import_module(f"{__package__}.{name}")
    except ModuleNotFoundError as exc:
        if exc.name != f"{__package__}.{name}":
            raise
        return None


def _style(name: str | None):
    styles = _neighbour("styles")
    if styles is None or not name or name not in styles.names():
        return None
    return styles.style(name)


def _chop_of_take(material, name: str, chop: dict) -> sound_registry.Sound:
    """A cut of the song as a sound, until ``voice.chop`` is here: repitched by speed from its ``root``."""
    import soxr

    from .score import midi

    first = float(chop["from"])
    root = midi(chop.get("root", 60))

    def make(events, rate, values):
        cut = np.asarray(material.take(chop["part"], first, first + float(chop["beats"]) / 4, material.bpm), np.float32)
        made = []
        for e in events:
            speed = 2 ** ((e.pitch - root) / 12) if e.pitch else 1.0
            y = cut if speed == 1 else soxr.resample(cut, rate * speed, rate)
            n = min(len(y), max(int(round(e.length * rate)), 1)) if e.pitch else len(y)
            y = np.array(y[:n], np.float32) * np.float32(e.velocity)
            fade = min(int(0.003 * rate), n)
            y[n - fade:] *= np.linspace(1, 0, fade, dtype=np.float32)[:, None]
            made.append((int(round(e.start * rate)), y))
        out = np.zeros((max((at + len(y) for at, y in made), default=0), 2), np.float32)
        for at, y in made:
            out[at:at + len(y)] += y
        return out

    role = "voice" if chop["part"] in ("voice", "lead", "backing") else "song"
    return sound_registry.Sound(f"chop.{name}", "notes", role, "a cut of the song", make, "the song itself")


def _chop_sound(material, name: str, chop: dict) -> sound_registry.Sound:
    voice = _neighbour("voice")
    if voice is not None and hasattr(voice, "chop") and getattr(material, "song", None) is not None:
        try:
            return voice.chop(material.song, chop)
        except Exception as exc:  # noqa: BLE001
            raise RenderError(f"chop {name!r}: {type(exc).__name__} {exc}") from exc
    return _chop_of_take(material, name, chop)


# ---------------------------------------------------------------- the tracks
def _job(track: dict, score: dict, material, clock: Clock, total: int) -> tuple[Job, dict]:
    """The track to make and what identifies it."""
    name, bars = track["name"], score["bars"]
    moves = track.get("moves") or {}
    made_moves = {k: moves[k] for k in ("lowpass", "highpass") if moves.get(k)}
    chain = track.get("fx") or []
    spans = silences(score, name, clock, total)
    job = Job(name=name, role="song", clock=clock, total=total, bars=bars, moves=made_moves, fx=chain, spans=spans)
    told = {"clock": [clock.bpm, clock.rate], "total": total, "bars": bars, "moves": made_moves, "fx": chain, "spans": spans}
    if "sound" in track:
        chop = (score.get("chops") or {}).get(track["sound"][5:]) if track["sound"].startswith("chop.") else None
        if chop:
            job.sound = _chop_sound(material, track["sound"][5:], chop)
            told["chop"] = chop
        else:
            job.sound = sound_registry.sounds()[track["sound"]]
            told["make"] = id(job.sound.make)
        job.role = track.get("role") or job.sound.role
        job.values = track.get("values") or {}
        job.notes = notes_of(track, job.sound, score, material, clock, tuned=not chop)
        if not job.notes:
            raise RenderError(f"track {name!r}: nothing of it falls in the remix")
        told |= {"sound": job.sound.name, "values": job.sound.values(job.values),
                 "notes": [(n.start, n.length, n.pitch, n.velocity) for n in job.notes]}
    else:
        job.part, job.takes = track["part"], track.get("play") or []
        job.role = track.get("role") or ("voice" if job.part in ("voice", "lead", "backing") else "song")
        if not job.takes:
            raise RenderError(f"track {name!r}: it has no take to play")
        told |= {"part": job.part, "takes": job.takes}
    told["role"] = job.role
    return job, told


def _identity(material) -> str:
    folder = getattr(material, "folder", None)
    if folder and (Path(folder) / "song.json").is_file():
        return f"{Path(folder).resolve()} {(Path(folder) / 'song.json').stat().st_mtime_ns} {material.bpm}"
    return f"object {id(material)}"


def _key(told: dict, material) -> str:
    return hashlib.sha256(json.dumps([told, _identity(material)], sort_keys=True, default=repr).encode()).hexdigest()


_SHARED: tuple = ()             # (jobs, material), read by the forked workers


def _work(k: int) -> Built:
    jobs, material = _SHARED
    return build(jobs[k], material)


def _build_all(jobs: list[Job], material, workers: int) -> list[Built]:
    global _SHARED
    if workers < 2 or len(jobs) < 2 or "fork" not in multiprocessing.get_all_start_methods():
        return [build(job, material) for job in jobs]
    _SHARED = (jobs, material)
    try:
        with ProcessPoolExecutor(min(workers, len(jobs)), mp_context=multiprocessing.get_context("fork")) as pool:
            order = sorted(range(len(jobs)), key=lambda k: -len(jobs[k].notes) - 50 * len(jobs[k].takes))
            made = dict(zip(order, pool.map(_work, order)))
        return [made[k] for k in range(len(jobs))]
    finally:
        _SHARED = ()


def _onsets(built: Built, rate: int) -> list[tuple[int, float]]:
    """Where a take hits: a 5 ms block 6 dB over the 30 ms before it, within 24 dB of the loudest, 100 ms apart."""
    hop = int(0.005 * rate)
    n = len(built.audio) // hop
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
def _effect(item: dict, score: dict, clock: Clock) -> tuple[int, np.ndarray]:
    risers = _neighbour("risers")
    kind = item["kind"]
    where = float(item.get("at", item.get("from")))
    said = f"fx {kind} at bar {where:g}"
    if risers is None:
        raise RenderError(f"{said}: this studio has no transition sounds (producer/risers.py)")
    if kind in sc.FX_SPAN:
        seconds = (clock.frame(float(item["to"])) - clock.frame(where)) / clock.rate
    else:
        seconds = FX_BARS[kind] * 240.0 / clock.bpm
    speed = 2 ** (float(score.get("cents", 0)) / 1200)          # tuned as all new sound is: made long, played faster
    seed = zlib.crc32(f"{kind} {where:g}".encode())
    try:
        x = np.asarray(risers.make(kind, seconds * speed, clock.bpm, clock.rate, key=score.get("key"), seed=seed), np.float32)
        peak = float(risers.peak_at(kind, seconds * speed)) / speed
    except Exception as exc:  # noqa: BLE001
        raise RenderError(f"{said}: {type(exc).__name__} {exc}") from exc
    if x.ndim != 2 or x.shape[1] != 2 or not np.isfinite(x).all():
        raise RenderError(f"{said}: no finite (frames, 2) audio came back")
    if speed != 1:
        import soxr

        x = np.asarray(soxr.resample(x, clock.rate * speed, clock.rate), np.float32)
    start = clock.frame(where) - (0 if kind in sc.FX_SPAN else int(round(peak * clock.rate)))
    return start, x


def _cut_by_silence(x: np.ndarray, start: int, spans: tuple, rate: int) -> np.ndarray:
    edge = int(0.003 * rate)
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
           workers: int | None = None) -> Rendered:
    """Play ``score`` with the song ``material``. ``bars=(a, b)``: only remix bars a up to b. ``cache``: where made tracks are
    kept (the module's own when None). ``workers``: processes that make tracks side by side (None: as many as cores, one for a
    small job)."""
    began = time.monotonic()
    if wrong := sc.check(score, material.facts()):
        raise RenderError("; ".join(wrong))
    cache = CACHE if cache is None else cache
    rate = int(material.rate)
    clock = Clock(float(score["bpm"]), rate)
    length = score["bars"]
    total = clock.frame(length + 1)
    a, b = (1.0, length + 1.0) if bars is None else (float(bars[0]), float(bars[1]))
    if not 1 <= a < b <= length + 1:
        raise RenderError(f"bars {bars} do not lie in 1 to {length + 1}")
    warnings: list[str] = []
    style = _style(score.get("style"))
    if style is None and score.get("style"):
        warnings.append(f"style {score['style']!r} is not known here: the usual balance is used")
    table = {**desk.BALANCE, **(getattr(style, "balance", None) or {})}
    widths = {"kick": 0.0, "bass": 0.0, **(getattr(style, "width", None) or {})}
    lufs = float((score.get("master") or {}).get("lufs", getattr(style, "lufs", desk.DEFAULT_LUFS)))

    tracks = score["tracks"]
    jobs, keys = [], []
    for track in tracks:
        job, told = _job(track, score, material, clock, total)
        jobs.append(job)
        keys.append(_key(told, material))
    built: list[Built | None] = [cache.get(k) for k in keys]
    todo = [i for i, x in enumerate(built) if x is None]
    if workers is None:
        workers = (os.cpu_count() or 1) if len(todo) * total / rate >= PARALLEL_FROM_S else 1
    for i, made in zip(todo, _build_all([jobs[i] for i in todo], material, min(workers, 4))):
        built[i] = made
        cache.put(keys[i], made, material)
    names = {job.name: i for i, job in enumerate(jobs)}

    strips: dict[str, _Strip] = {}
    told: dict[str, dict] = {}
    for track, job, made in zip(tracks, jobs, built):
        moves = track.get("moves") or {}
        level = float(track.get("level", 0))
        duck, ducked_by = None, None
        if spec := track.get("duck"):
            other = names[spec["by"]]
            duck = desk.duck_curve(_hits(jobs[other], built[other]), spec["depth_db"], spec["beats"], clock, total)
            ducked_by = f"{spec['depth_db']:g} dB under {spec['by']} for {spec['beats']:g} beats"
        gain = level
        row = {"role": job.role, **({"sound": job.sound.name} if job.sound else {"part": job.part}), "level_db": level}
        if made.loud is None:
            warnings.append(f"track {job.name!r} is silent: its sound or take has nothing in it where it plays")
            row["loudness"] = None
        else:
            wanted = desk.REFERENCE_LUFS + table[job.role]
            balance = float(np.clip(wanted - made.loud, -60, 40))
            if balance >= 40:
                warnings.append(f"track {job.name!r}: its source is so quiet that the balance cannot bring it up")
            gain = balance + level
            row |= {"loudness": round(made.loud + gain, 2), "balance_db": round(balance, 2)}
        if ducked_by:
            row["duck"] = ducked_by
        strips[job.name] = _Strip(made, clock, gain, moves.get("level"), duck,
                                  moves.get("pan") or float(track.get("pan", 0)), moves.get("width") or widths.get(job.role, 1.0))
        told[job.name] = row

    # kick and bass: a bass without a duck of its own under a kick gives up its lows on every hit
    kicks = [i for i, job in enumerate(jobs) if job.role == "kick"]
    kick_hits = sorted(h for i in kicks for h in _hits(jobs[i], built[i]))
    kick_names = {jobs[i].name for i in kicks}

    groups = {g: np.zeros((total, 2), np.float32) for g in (*dict.fromkeys(desk.GROUPS.values()), "bass free")}
    sends: dict = {}
    energy, roles, playing = {}, {}, set()
    for track, job, made in zip(tracks, jobs, built):
        strip, row = strips[job.name], told[job.name]
        if not len(made.audio):
            row |= {"peak_db": None, "plays": ""}
            continue
        x = strip.placed()
        start, end = made.start, made.end
        group = desk.GROUPS[job.role]
        if group == "bass" and kick_hits and (track.get("duck") or {}).get("by") not in kick_names:
            group = "bass free"
            row["room"] = f"lows under {desk.LOW_ROOM[0]:g} Hz give way to the kick by {desk.LOW_ROOM[1]:g} dB"
        elif group == "chords" and any(j.role in ("voice", "lead") for j in jobs):
            row["room"] = "presence dips while the voice or a lead sounds"
        elif group == "lead" and any(j.role == "voice" for j in jobs):
            row["room"] = "presence dips while the voice sings"
        groups[group][start:end] += x
        playing.add(group)
        moves = track.get("moves") or {}
        for kind in ("room", "hall", "echo"):
            if moves.get(kind):
                db = envelope(moves[kind], start, end, clock)
                amount = np.where(db <= OFF_DB, 0.0, 10 ** (db / 20)).astype(np.float32)[:, None]
            elif (track.get("sends") or {}).get(kind, OFF_DB) > OFF_DB:
                amount = np.float32(10 ** (track["sends"][kind] / 20))
            else:
                continue
            bus = sends.setdefault((kind, job.spans), np.zeros((total, 2), np.float32))
            bus[start:end] += x * amount
        row["peak_db"] = round(float(20 * np.log10(np.abs(x).max() + 1e-12)), 2)
        # per bar: how loud it sits in the mix, for where it plays and what it hides
        power = np.array([np.mean(np.square(x[max(i - start, 0):max(j - start, 0)])) if min(j, end) > max(i, start) else 0.0
                          for i, j in ((clock.frame(n), clock.frame(n + 1)) for n in range(1, length + 1))])
        row["plays"] = desk.bar_ranges((np.flatnonzero(power > FLOOR) + 1).tolist())
        raw = made.bands.sum(axis=1)          # the bands as made, brought to the level the track has in the mix
        energy[job.name] = made.bands * np.where(raw > 1e-12, power / np.maximum(raw, 1e-12), 0.0)[:, None]
        roles[job.name] = job.role
        del x

    effects = []
    spans = silences(score, None, clock, total)
    for item in score.get("fx") or []:
        if item["kind"] == "silence":
            effects.append({"kind": "silence", "from": item["from"], "to": item["to"], "but": item.get("but") or []})
            continue
        start, x = _effect(item, score, clock)
        where = float(item.get("at", item.get("from")))
        loud = desk.loudness(x, rate)
        x = np.array(_cut_by_silence(x, start, spans, rate), np.float32)
        lo, hi = max(-start, 0), min(len(x), total - start)
        said = f"fx {item['kind']} at bar {where:g}"
        if loud is None or hi <= lo or np.abs(x[lo:hi]).max() <= FLOOR:
            warnings.append(f"{said} is not heard" + (": a silence swallows it" if spans else ""))
            continue
        gain = desk.REFERENCE_LUFS + table["fx"] - loud + float(item.get("level", 0))
        groups["fx"][start + lo:start + hi] += x[lo:hi] * np.float32(10 ** (gain / 20))
        playing.add("fx")
        effects.append({"kind": item["kind"], "bar": where, "from_bar": round(clock.bar_of(start + lo), 3),
                        "to_bar": round(clock.bar_of(start + hi), 3), "loudness": round(loud + gain, 2)})

    # room between the parts
    voice = desk.activity(groups["voice"], rate) if "voice" in playing else None
    if voice is not None:
        for name, depth in desk.VOICE_DIP.items():
            if name in playing:
                desk.dip(groups[name], 1000, 4000, depth, voice, rate)
    if "lead" in playing and "chords" in playing:
        desk.dip(groups["chords"], 1500, 5000, desk.LEAD_DIP, desk.activity(groups["lead"], rate), rate)
    mix = groups.pop("fx")
    if "bass free" in playing:
        depth, beats = desk.LOW_ROOM[1], desk.LOW_ROOM[2]
        desk.low_room(groups["bass free"], desk.duck_curve(kick_hits, depth, beats, clock, total), rate)
    mix += groups.pop("bass")
    mix += groups.pop("bass free")
    mix += desk.returns(sends, clock, total)
    sends.clear()
    mix += groups.pop("voice")
    music = groups.pop("chords")
    music += groups.pop("lead")
    if playing & {"chords", "lead"}:
        desk.glue(music, "music", rate)
    mix += music
    del music
    drums = groups.pop("drums")
    if "drums" in playing:
        desk.glue(drums, "drums", rate)
    mix += drums
    del drums

    mix, mastered = desk.master(mix, lufs, rate)
    edge = int(END_FADE_S * rate)
    mix[-edge:] *= np.linspace(1, 0, edge, dtype=np.float32)[:, None]

    reduced = sorted({int(clock.bar_of(i * (rate // 100))) for i in mastered.pop("reduced")})
    if reduced:
        warnings.append(f"the limiter takes more than 6 dB in bars {desk.bar_ranges(reduced)}: peaks pile up there")
    if mastered["lufs"] is None:
        warnings.append("the whole remix is silent")
    elif abs(mastered["lufs"] - lufs) > 0.7:
        warnings.append(f"the master reaches {mastered['lufs']} LUFS, not {lufs:g}: the peaks do not allow more")
    for name, hidden in desk.masked(energy, roles).items():
        told[name]["masked_bars"] = desk.bar_ranges(hidden)
        warnings.append(f"track {name!r} may be masked in bars {desk.bar_ranges(hidden)}")

    fa, fb = clock.frame(a), clock.frame(b)
    report = {"bars": [a, b], "bpm": clock.bpm, "seconds": round((fb - fa) / rate, 3), "master": mastered, "tracks": told,
              "fx": effects, "warnings": warnings, "made": len(todo), "kept": len(jobs) - len(todo),
              "render_seconds": round(time.monotonic() - began, 2)}
    return Rendered(rate, np.array(mix[fa:fb], np.float32), Tracks(strips, fa, fb), lambda bar: clock.frame(bar) - fa, report)
