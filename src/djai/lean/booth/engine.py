"""Plays a score: every play is four parts on tracks into one mixer channel (EQ, filters, fader, echo, reverb), then the master.

Audio comes from ``stretch.warp``, everything else from ``lean.daw``. At another tempo the drums run faster or slower as on a
record, so every hit stays in place (their pitch moves: 6 % is one semitone), and the other parts keep their pitch (Rubber
Band, over 2 %). A play at the song's own tempo whose parts are never moved plays the song's mix, not the sum of its parts.

``render(score, songs, first, last)`` renders only some bars: the same sound as in the whole mix except for echo and reverb
tails that started before ``first`` (tested). Stretched passages are kept in ``cache``, so a second render is fast.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .. import fx, stretch
from ..daw import Arrangement, AudioClip, DJEQ3, Fade, Filter, Lane, LazySource, MasterLimiter, Reverb, TempoDelay
from ..daw.clips import fade_curve
from ..daw.devices import Compressor, Device, Gain
from ..daw.render import RenderResult, render as daw_render
from ..daw.timeline import TempoMap
from .. import scratch as S
from ..scratch import read_groove
from . import censor, chains, cues, crossfader, fx_registry, score as sc, soundshot, tuning
from .colour import Colour
from .song import BEATS, CONTROLS, COVERS, DeckSong

EDGE_S = 0.004              # every cut: this much earlier in, faded; the end fades over the same time, so loops cross over
GATE_S = 0.003              # a gate opens and shuts in this long, ending on its mark
JUMP_S = 0.005              # a jump of a control takes this long and ends on its beat
CEILING_DBTP = -1.0
FX_REF_DB = -16.0           # an effect at 0 dB: its loudest 400 ms has this RMS, a little under a song's full passage
CUE_REACH_S = 0.04           # a scratch cue this far ahead of its sound is moved onto it
DUCK_VOICE_DB = -40.0        # the other play's voice is singing when it is over this
ECHO_FEEDBACK, RESONANCE, REVERB_SIZE, REVERB_DAMPING = 0.55, 0.8, 0.7, 0.4        # when the play does not say
SILENT_DB = -120.0          # what a control at "off" is held at
SHAPES = {"linear": lambda u: u, "scurve": lambda u: u * u * (3 - 2 * u), "slow": lambda u: u * u,      # of a move
          "fast": lambda u: u * (2 - u)}


@dataclass
class Rendered:
    result: RenderResult
    first: float
    frames: list[int]                               # of every bar line from ``first`` on
    receipts: list[dict] = field(default_factory=list)

    @property
    def audio(self) -> np.ndarray:
        return self.result.audio


def _lane(points, tempo: TempoMap, zero: int, hz: bool) -> Lane:
    """Points at places -> frames. A jump is a short ramp ending on the beat; Hz moves evenly in pitch, not in Hz."""
    jump = int(JUMP_S * tempo.rate)
    out: list[tuple[int, float]] = []
    shape = "linear"            # of the way from the point before to this one
    for k, (bar, v, *rest) in enumerate(points):
        f = sc.frame(tempo, bar) - zero
        if k + 1 < len(points) and points[k + 1][0] - bar < 1e-6:
            f -= jump
        if out and v != out[-1][1]:
            f0, v0 = out[-1]
            if shape == "hold":
                out.append((max(f - jump, f0), v0))
            elif hz or shape != "linear":
                for u in np.linspace(0, 1, 17)[1:-1]:
                    w = SHAPES[shape](u)
                    out.append((int(f0 + (f - f0) * u), float(v0 * (v / v0) ** w if hz else v0 + (v - v0) * w)))
        shape = rest[0] if rest else "linear"
        out.append((max(f, out[-1][0]) if out else f, float(v)))
    return Lane(out if hz else _off_is_silence(out, jump))


def _off_is_silence(out: list[tuple[int, float]], jump: int) -> list[tuple[int, float]]:
    """A control resting at ``sc.OFF`` or below is held at ``SILENT_DB``; the way down to it and up from it stay as written."""
    full = [(out[0][0] - 3 * jump, out[0][1]), *out, (out[-1][0] + 3 * jump, out[-1][1])]       # held before and after
    made = []
    for (f0, v0), (f1, v1) in zip(full, full[1:]):
        made.append((f0, v0))
        if v0 <= sc.OFF and v1 <= sc.OFF and f1 - f0 > 2 * jump:
            made += [(f0 + jump, SILENT_DB), (f1 - jump, SILENT_DB)]
    made.append(full[-1])
    if made[0][1] <= sc.OFF:
        made[0] = (made[0][0], SILENT_DB)
    if made[-1][1] <= sc.OFF:
        made[-1] = (made[-1][0], SILENT_DB)
    return made


def _pieces(play: dict) -> list[tuple[float, float, float]]:
    """(mix bar, length in bars, song bar it starts on) of every pass of the play: one, or one per loop, and a roll's slices."""
    n, loop, at = float(play["bars"]), float(play.get("loop") or 0), float(play["at"])
    src = float(play["from"])
    out, done = [], 0.0
    while loop and n - done > 1e-6:
        out.append((at + done, min(loop, n - done), src))
        done += loop
    return _rolled(out or [(at, n, src)], play)


def _rolled(passes: list, play: dict) -> list:
    """The passes with the roll cut in: what comes at its start repeats; after it each pass is where it would have been."""
    if "roll" not in play:
        return passes
    spec, time = play["roll"], float(play.get("time", 1))
    a = float(spec["at"])
    b, piece = a + float(spec["beats"]) / BEATS, float(spec["slice"]) / BEATS
    first = next(src + (a - at) / time for at, n, src in passes if at - 1e-9 <= a < at + n - 1e-9)
    out = []
    for at, n, src in passes:
        if at < a - 1e-9:
            out.append((at, min(n, a - at), src))
        if at + n > b + 1e-9:
            start = max(at, b)
            out.append((start, at + n - start, src + (start - at) / time))
    out += [(a + k * piece, min(piece, b - a - k * piece), first) for k in range(int(np.ceil((b - a) / piece - 1e-6)))]
    return sorted(out)


def _gate(spec: dict, tempo: TempoMap, zero: int) -> Lane:
    """dB over time: 0 while the gate is open, silent while it is shut, ``GATE_S`` to get there."""
    ramp = int(GATE_S * tempo.rate)
    a, every = float(spec["at"]), float(spec["every"]) / BEATS
    points = []
    for k in range(int(float(spec["beats"]) / float(spec["every"]) + 1e-6)):
        shut = sc.frame(tempo, a + (k + float(spec["open"])) * every) - zero
        again = sc.frame(tempo, a + (k + 1) * every) - zero
        points += [(shut - ramp, 0.0), (shut, SILENT_DB), (again - ramp, SILENT_DB), (again, 0.0)]
    return Lane(points)


def _lock(control: str, pitch: float, stretcher: str) -> stretch.KeyLock:
    """How a control is stretched: voice and music each by their own settings; beat and bass, a kick and a bass at once,
    as a whole mix is. All of them keep their pitch when the tempo moves and follow ``key``."""
    if control == "mix":
        return stretch.KeyLock(pitch=pitch)
    part = {"voice": "vocals", "music": "other"}.get(control, "bass")   # what holds the bass takes the setting that keeps it
    if pitch != 1 and stretcher != "signalsmith":
        part = "bass"       # voice and music too: their own setting shifts a small move wrongly (-35 cents came out -59 or -21)
    return stretch.part_lock(part, pitch, stretcher)


def _cut(song: DeckSong, part: str, play: dict, at: float, n: float, begin: float, tempo: TempoMap,
         cache: Path | None) -> tuple[int, int, callable]:
    """(mix frame, frames, maker) of one pass, starting ``EDGE_S`` early."""
    rate = tempo.rate
    # cut where the tempo may change: at every mix beat, merged when the speed is the same
    marks = [at + k / BEATS for k in range(int(np.ceil(n * BEATS - 1e-6)))] + [at + n]
    out = np.array([sc.frame(tempo, b) for b in marks])
    off = at - float(play["at"])
    src = np.array([song.at(begin + float(sc.used(play, off + b - at) - sc.used(play, off))) for b in marks])
    speed = np.diff(src) / np.diff(out)
    keep = [0] + [k for k in range(1, len(speed)) if abs(speed[k] - speed[k - 1]) > 2e-4] + [len(speed)]
    out, src = out[keep], src[keep]
    edge = int(EDGE_S * rate)
    rev = bool(play.get("reverse"))
    a, b = np.rint(src).astype(int), out.copy()
    lens = np.diff(b)
    # the extra ``edge`` of audio lies before the start of the pass; a reversed pass is flipped, so it takes it after its end
    end = -1 if rev else 0
    extra = int(round(edge * (src[end] - src[end - 1 if rev else 1]) / (out[end] - out[end - 1 if rev else 1])))
    a[end] += extra if rev else -extra
    lens[end] += edge
    key = float(play.get("key") or 0)
    control = COVERS.get(part, part)                       # a measuring stem goes as the control it is heard under goes
    lock = None if part == "mix" else _lock(control, 2 ** (key / 12), play.get("stretcher", "standard"))
    name = hashlib.sha1((repr((song.no, part, a.tolist(), lens.tolist(), key, rev, stretch.VARISPEED_MAX, lock, 7))
                         + (repr(song.muted) if song.muted else "")).encode()).hexdigest()

    def make() -> np.ndarray:
        path = cache / f"{name}.npy" if cache else None
        if path and path.exists():
            return np.load(path)
        pad = int(stretch.PAD_S * rate) + stretch.XFADE
        x = song.read(part, int(a[0]) - pad, int(a[-1]) + pad)
        y = stretch.warp(x, list(a - a[0] + pad), [int(v) for v in lens], rate, resample=lock is None, keylock=lock)
        if rev:
            y = y[::-1].copy()
        if path:
            tmp = path.with_suffix(f".{id(y)}.tmp.npy")
            np.save(tmp, y)
            tmp.replace(path)
        return y

    return int(out[0]) - edge, int(lens.sum()), make


def _stopped(passes: list, halt: int, spec: dict, speed: float, tempo: TempoMap, edge: int) -> tuple[int, int, callable]:
    """(mix frame, frames, maker) of the braked or spun-back deck from ``halt``: what the passes would play, read along the
    record's way, which starts at ``speed`` and reaches 0 in a straight line. Starts ``edge`` early, where it is the same."""
    length = sc.frame(tempo, spec["at"] + spec["beats"] / BEATS) - halt
    reach = int(max(-speed, 0) * length / 2) + edge

    def make() -> np.ndarray:
        line = _line_of(passes, halt - reach, halt + length, edge)
        t = np.arange(-edge, length, dtype=np.float64)
        u = np.clip(t / length, 0, 1)
        place = np.where(t < 0, t, speed * length * (u - u * u / 2))
        going = np.where(t < 0, 1.0, speed * (1 - u))
        return (read_groove(line, place + reach, going) * _needle(going)).astype(np.float32)

    return halt - edge, length + edge, make


def _faded(make, t0: int, frames: int, span: tuple[int, int], ends: list, shape: str, sign: int):
    """A cut's audio under the play's own fades, which run over the whole play however many cuts it has."""
    into, out = ends

    def source() -> np.ndarray:
        audio = make()[:frames]         # a cut shortened by a brake still makes its whole pass
        if into is None and out is None and sign > 0:
            return audio
        t = np.arange(t0, t0 + frames, dtype=np.float64)
        gain = np.full(frames, float(sign))
        if into is not None:
            gain *= fade_curve((t - span[0]) / min(into, span[1] - span[0]), shape)
        if out is not None:
            gain *= fade_curve((span[1] - 1 - t) / min(out, span[1] - span[0]), shape)
        return audio * gain[:, None].astype(np.float32)

    return source


def _chain(items: list, tempo: TempoMap, zero: int) -> list:
    """The devices of an ``fx`` list, in its order."""
    def at_frame(bar: float) -> int:
        return sc.frame(tempo, bar) - zero

    def lane_of(points: list, hz: bool) -> Lane:
        return _lane(points, tempo, zero, hz)

    return [fx_registry.make(item, at_frame, lane_of) for item in items]


def _colour(item: dict, tempo: TempoMap, zero: int) -> Colour:
    a, b = float(item["at"]), float(item["at"]) + float(item["beats"]) / BEATS
    # where each quarter of a sweep falls, so that a sweep stays on the beat while the tempo moves
    quarter = float(item.get("every", 4)) / 4 / BEATS
    marks = [sc.frame(tempo, a + k * quarter) - zero for k in range(int(np.ceil((b - a) / quarter - 1e-6)) + 1)]
    mix = [(sc.frame(tempo, bar) - zero, v) for bar, v in item.get("mix", [])]
    return Colour(item["kind"], sc.frame(tempo, a) - zero, sc.frame(tempo, b) - zero, item["amount"], marks, mix)


def _needle(speed: np.ndarray) -> np.ndarray:
    """A record that stands still is silent: the last tenth of the way to a standstill fades."""
    return np.clip(np.abs(speed) / 0.1, 0, 1)[:, None]


def _from(clip: tuple, t: int) -> tuple:
    """A cut without what it has before mix frame ``t``."""
    t0, frames, make = clip
    skip = max(t - t0, 0)
    if not skip:
        return clip
    return t0 + skip, frames - skip, lambda: make()[skip:]


def _spun_up(passes: list, begin: int, up: int, edge: int) -> tuple[int, int, callable]:
    """The record from standstill at ``begin`` to full speed at ``up``, where it is where it is written to be."""
    length = up - begin

    def make() -> np.ndarray:
        line = _line_of(passes, begin, up, edge)
        u = np.clip(np.arange(-edge, length, dtype=np.float64) / length, 0, 1)
        going = u.copy()
        place = length / 2 * (1 + u * u)        # half as far behind at the start, none when up to speed
        return (read_groove(line, place, going) * _needle(going)).astype(np.float32)

    return begin - edge, length + edge, make


def _line_of(passes: list, a: int, b: int, edge: int) -> np.ndarray:
    """What the passes play in mix frames ``[a, b)``, joined by their fades."""
    line = np.zeros((b - a, 2), np.float32)
    for t0, frames, source in passes:
        lo, hi = max(t0, a), min(t0 + frames, b)
        if hi > lo:
            i = np.arange(lo - t0, hi - t0)
            ramp = np.clip(np.minimum((i + 0.5) / edge, (frames - i - 0.5) / edge), 0, 1)
            line[lo - a:hi - a] += source()[lo - t0:hi - t0] * ramp[:, None].astype(np.float32)
    return line


def _ridden(passes: list, points: list, tempo: TempoMap, edge: int) -> tuple[int, int, callable]:
    """``(mix frame, frames, maker)`` of the play with the hand on the pitch: what it would play, read a little later or
    earlier as ``points`` ``[[mix bar, ms later]]`` say."""
    start, end = min(t0 for t0, _, _ in passes), max(t0 + frames for t0, frames, _ in passes)
    pad = int((max(sc.RIDE_MAX_MS, *(abs(float(ms)) for _, ms in points)) / 1000 + 0.02) * tempo.rate)
    marks = [sc.frame(tempo, bar) for bar, _ in points]
    late = [float(ms) / 1000 * tempo.rate for _, ms in points]

    def make() -> np.ndarray:
        line = _line_of(passes, start - 2 * pad, end + 2 * pad, edge)
        t = np.arange(start - pad, end + pad, dtype=np.float64)
        off = np.interp(t, marks, late)
        return read_groove(line, t - off - (start - 2 * pad), 1 - np.gradient(off)).astype(np.float32)

    return start - pad, end - start + 2 * pad, make


def _sends(arr: Arrangement, channel, play: dict, lane: dict, prefix: str) -> None:
    """Echo and reverb sends of a channel (``prefix`` "") or of one part ("voice.")."""
    if f"{prefix}echo" in lane:
        beats = float(play.get("echo_beats", 0.75))
        feedback = float(play.get("echo_feedback", ECHO_FEEDBACK))
        pingpong = bool(play.get("echo_pingpong"))
        name = f"echo {beats:g} {feedback:g}{' pingpong' * pingpong}"
        if name not in arr.buses:
            arr.bus(name, inserts=[TempoDelay(beats, feedback, pingpong=pingpong)])
        channel.send(name, lane[f"{prefix}echo"])
    if f"{prefix}reverb" in lane:
        size = float(play.get("reverb_size", REVERB_SIZE))
        damping = float(play.get("reverb_damping", REVERB_DAMPING))
        name = f"reverb {size:g} {damping:g}"
        if name not in arr.buses:
            arr.bus(name, inserts=[Reverb(size, damping)], fader=-6.0)
        channel.send(name, lane[f"{prefix}reverb"])


def _play(arr: Arrangement, play: dict, song: DeckSong, tempo: TempoMap, zero: int, length: int, cache: Path | None,
          duck: np.ndarray | None = None, measure: str | None = None) -> None:
    """``measure``: a measuring stem instead of what is played, under the controls of the file it is heard from."""
    moves = play.get("moves") or {}
    parted = ("part" in play.get("duck", {}) or any("part" in item for item in play.get("fx", [])) or any((sc.split_control(c)[0] or c) in CONTROLS for c in moves)
              or any("part" in item for item in play.get("colour", [])))
    lo, hi = sc.stretch_of(play, song, tempo)
    if measure == "drums":      # where the hits fall is read before the low cuts: they take a kick's weight, not its hit
        moves = {c: v for c, v in moves.items() if sc.split_control(c)[1] not in ("low", "hp")}
    off = {c for c in CONTROLS if all(pt[1] <= sc.OFF for pt in moves.get(c, [[0, 0]]))}
    if "beat" in off:
        off.add("music")                                        # the music is never played without its beat
    if measure:
        parts = {} if COVERS[measure] in off else {COVERS[measure]: measure}
    elif play.get("key") or parted or hi - 1 > stretch.VARISPEED_MAX or 1 - lo > stretch.VARISPEED_MAX:
        parts = {c: c for c in CONTROLS if c not in off}
    else:
        parts = {"mix": "mix"}
    lane = {c: _lane(v, tempo, zero, sc.split_control(c)[1] in sc.HZ) for c, v in moves.items()}
    q = float(play.get("resonance", RESONANCE))
    inserts = []
    if {"low", "mid", "high"} & set(moves):
        inserts.append(DJEQ3(*(lane.get(b, 0.0) for b in ("low", "mid", "high")),
                             **dict(zip(("low_hz", "high_hz"), map(float, play.get("eq_hz", ()))))))
    inserts += [Filter(c, lane[c], q=q, slope=24) for c in ("hp", "lp") if c in moves]
    inserts += [_colour(item, tempo, zero) for item in play.get("colour", []) if "part" not in item]
    inserts += _chain([i for i in play.get("fx", []) if "part" not in i], tempo, zero)
    if play.get("compressor"):
        inserts.append(Compressor(**{k: float(v) for k, v in play["compressor"].items()}))
    if duck is not None and "part" not in play["duck"]:
        inserts.append(Ducking(duck))
    bus = arr.bus(play["id"], inserts=inserts, fader=lane.get("level", 0.0))
    _sends(arr, bus, play, lane, "")
    edge = Fade(int(EDGE_S * tempo.rate))
    shape, sign = play.get("fade_shape", "linear"), int(play.get("polarity", 1))
    ends = [int(float(play[k]) / 1000 * tempo.rate) if k in play else None for k in ("fade_in_ms", "fade_out_ms")]
    kind = next((k for k in sc.STOPPERS if k in play), None)
    halt = sc.frame(tempo, play[kind]["at"]) if kind else None
    speed = -float(play[kind]["speed"]) if kind and "speed" in play[kind] else sc.STOPPERS.get(kind)
    up = sc.frame(tempo, play["at"] + play["spinup"]["beats"] / BEATS) if "spinup" in play else None
    for part, stem in parts.items():
        own = [Filter(c, lane[f"{part}.{c}"], q=q, slope=24) for c in ("hp", "lp") if f"{part}.{c}" in moves]
        track = arr.track(f"{play['id']}.{part}", output=play["id"], fader=lane.get(part, 0.0), inserts=own)
        if part == "music" and "beat" in moves:          # it lies over the beat, so it goes down as the beat does
            track.inserts.append(Gain(_lane([[b, min(v, 0.0), *how] for b, v, *how in moves["beat"]], tempo, zero, False)))
        track.inserts += [_colour(item, tempo, zero) for item in play.get("colour", []) if item.get("part") == part]
        track.inserts += _chain([i for i in play.get("fx", []) if i.get("part") == part], tempo, zero)
        if duck is not None and play["duck"].get("part") == part:
            track.inserts.append(Ducking(duck))
        _sends(arr, track, play, lane, f"{part}.")
        if "gate" in play:
            track.inserts.insert(0, Gain(_gate(play["gate"], tempo, zero)))
        passes = [_cut(song, stem, play, at, n, begin, tempo, cache) for at, n, begin in _pieces(play)]
        clips = [(t0, frames if halt is None else min(frames, halt - t0), make) for t0, frames, make in passes]
        if kind:
            clips.append(_stopped(passes, halt, play[kind], speed, tempo, edge.frames))
        if up is not None:      # what comes before the platter is up to speed is read along its way instead
            begin = sc.frame(tempo, play["at"])
            clips = [_from(clip, up - edge.frames) for clip in clips]
            clips.insert(0, _spun_up(passes, begin, up, edge.frames))
        along = sc.bend_points(play, tempo) if "bend" in play else play.get("ride")
        if along and any(frames > 0 for _, frames, _ in clips):
            clips = [_ridden([c for c in clips if c[1] > 0], along, tempo, edge.frames)]
        nudge = int(round(float(play.get("nudge_ms", 0)) / 1000 * tempo.rate))
        heard = [(t0, frames) for t0, frames, _ in clips if frames > 0]
        span = (min(t0 for t0, _ in heard), max(t0 + frames for t0, frames in heard)) if heard else (0, 0)
        for i, (t0, frames, make) in enumerate(clips):
            joins = up is not None and (i == 0 or t0 == up - edge.frames)
            if frames <= 0 or t0 + nudge - zero >= length or t0 + nudge - zero + frames <= 0:
                continue
            into = out = edge
            if joins:                             # the spin-up hands over to the same audio
                into, out = (into, Fade(edge.frames, shape="linear")) if i == 0 else (Fade(edge.frames, shape="linear"), out)
            if kind and i == len(clips) - 1:      # the brake takes over from the same audio: straight fades add to one
                into = Fade(edge.frames, shape="linear")
            elif kind and t0 + frames == halt:    # the pass it takes over from: not the last one, in a loop or roll
                out = Fade(edge.frames, shape="linear")
            source = _faded(make, t0, frames, span, ends, shape, sign)
            track.add(AudioClip(LazySource(source, frames, tempo.rate), t0 + nudge - zero, length=frames, gain_db=song.trim_db + float(play.get("trim_db", 0)),
                                fade_in=into, fade_out=out))


def _effect(arr: Arrangement, k: int, e: dict, tempo: TempoMap, zero: int) -> None:
    at, beats = float(e["at"]), float(e["beats"])
    family = [p for p in fx.PRESETS if p.family == e["kind"]]
    preset = family[int(e.get("variant", 0)) % len(family)]
    a, b = (at, at + beats / BEATS) if preset.anchor == "start" else (at - beats / BEATS, at)
    f0, f1 = sc.frame(tempo, max(a, 1)), sc.frame(tempo, b)
    x = fx.render_fx(preset, f1 - f0, tempo.rate, seed=k, beats=beats)
    gain = 10 ** ((FX_REF_DB + float(e.get("level", 0))) / 20) / max(fx.loudest_window_rms(x, tempo.rate), 1e-9)
    arr.track(f"effect {k + 1}").add(AudioClip(x * gain, f0 - zero))


def _attack(x: np.ndarray, rate: int) -> int:
    """Frames from a cue to where its sound starts, when the cue sits just ahead of it (a word list's time is 7 to 18 ms
    early or late): a sound that comes within ``CUE_REACH_S`` out of near silence. 0 when the cue needs no move."""
    mono = np.abs(x).max(axis=1)
    peak = float(mono.max(initial=0.0))
    if peak <= 1e-4:
        return 0
    first = int(np.argmax(mono > 0.1 * peak))
    if not 0.004 * rate < first <= CUE_REACH_S * rate:
        return 0
    return first            # onto it: the hand starts slowly, so any lead left in the record would be heard as late


def _tone(arr: Arrangement, k: int, t: dict, reference: float, tempo: TempoMap, zero: int) -> None:
    """A held note: a soft tone with two quiet overtones that rises and falls over ``fade_beats``, at the mix's tuning."""
    at, beats = float(t["at"]), float(t["beats"])
    f0, f1 = sc.frame(tempo, at), sc.frame(tempo, at + beats / BEATS)
    n = f1 - f0
    hz = 440.0 * 2 ** ((soundshot.midi(t["note"]) - 69) / 12 + (reference + float(t.get("cents", 0))) / 1200)
    s = np.arange(n) / tempo.rate
    x = sum(g * np.sin(2 * np.pi * hz * h * s) for h, g in ((1, 1.0), (2, 0.25), (3, 0.125)))
    fade = max(int(round(n * float(t.get("fade_beats", 1)) / beats)), 1)
    edge = np.clip(np.minimum(np.arange(n), np.arange(n)[::-1]) / fade, 0, 1)
    x = x * (0.5 - 0.5 * np.cos(np.pi * edge))
    gain = 10 ** ((FX_REF_DB + float(t.get("level", 0))) / 20) / np.sqrt(sum(g * g for g in (1.0, 0.25, 0.125)) / 2)
    arr.track(f"tone {k + 1}").add(AudioClip(np.repeat((x * gain)[:, None], 2, axis=1).astype(np.float32), f0 - zero))


def _scratch(arr: Arrangement, k: int, s: dict, song: DeckSong, tempo: TempoMap, zero: int) -> dict:
    from . import turntable      # deferred: only a score with scratches needs it

    at, spec = float(s["at"]), dict(s["spec"])
    f0 = sc.frame(tempo, at)
    bpm = 60.0 * tempo.rate * BEATS / (sc.frame(tempo, at + 1) - f0)
    # as much record around the cue as the hand could reach in the time the scratch lasts: no length limit (DJAI-639)
    reach = float(spec.get("beats") or 0) * 60.0 / bpm * S.MAX_SPEED
    pre, post = int((1.0 + reach) * song.rate), int((4.0 + reach) * song.rate)
    cue = int(round(song.at(float(s["cue_bar"]))))
    late = _attack(song.read(s["part"], cue, cue + int(0.15 * song.rate)), song.rate)
    cue += late
    audio = song.read(s["part"], cue - pre, cue + post)
    if s.get("_cents"):                                  # tuned with its song, before the hand takes it
        n = len(audio)
        audio = stretch.warp(audio, [0, n], [n], song.rate, keep_pitch=True, resample=False,
                             keylock=_lock(s["part"], 2 ** (float(s["_cents"]) / 1200), "standard"))[:n]
    y, receipt = turntable.perform({**spec, "cue_s": pre / song.rate}, audio, song.rate, bpm)
    if late:
        receipt["differs"].append(f"cue_bar moved {1000 * late / song.rate:.0f} ms later, to where the sound starts")
    arr.track(f"scratch {k + 1}", inserts=_chain(s.get("fx", []), tempo, zero)).add(AudioClip(y * 10 ** ((song.trim_db + float(s.get("level", 0))) / 20), f0 - zero))
    return {"scratch": k + 1, "at": at, **receipt}


def _shot(arr: Arrangement, k: int, s: dict, song: DeckSong, tempo: TempoMap, zero: int, length: int) -> None:
    """A piece of a song hit on every mix bar of ``at``: at its own speed or the mix's, pitched, filtered, echoed, faded."""
    part = s["part"]
    a = int(round(song.at(float(s["from"]))))
    beats = float(s["beats"])
    n = int(round(beats * 60.0 * song.rate / song.bpm))
    keys = s.get("key", 0)
    keys = keys if isinstance(keys, list) else [keys] * len(s["at"])
    own = [Filter(c, float(s[c]), q=RESONANCE, slope=24) for c in ("hp", "lp") if c in s]
    track = arr.track(f"shot {k + 1}", inserts=own + _chain(s.get("fx", []), tempo, zero))
    if "echo" in s:
        _sends(arr, track, s, {"echo": float(s["echo"])}, "")
    into, out = (Fade(int(float(s[f]) / 1000 * tempo.rate), shape="linear") if f in s else Fade(int(EDGE_S * tempo.rate))
                 for f in ("fade_in_ms", "fade_out_ms"))
    made: dict = {}
    ring = max((fx_registry.tail_beats(i) for i in s.get("fx", [])), default=0.0)
    for at, key in zip(s["at"], keys):
        at = float(at)
        t0 = sc.frame(tempo, at) - zero
        frames = sc.frame(tempo, at + beats / BEATS) - sc.frame(tempo, at) if s.get("time") == "mix" else n
        if t0 >= length or t0 + frames + int(ring * 60.0 * song.rate / song.bpm) <= 0:
            continue
        if (frames, key) not in made:
            made[frames, key] = _piece(song, part, a, n, frames, float(key), s.get("stretcher", "standard"))
        track.add(AudioClip(made[frames, key], t0, length=frames, gain_db=song.trim_db + float(s.get("level", 0)),
                            fade_in=into, fade_out=out))


def _piece(song: DeckSong, part: str, a: int, n: int, frames: int, key: float, stretcher: str) -> np.ndarray:
    """``n`` frames of a part from ``a``, made ``frames`` long and ``key`` semitones off."""
    if frames == n and not key:
        return song.read(part, a, a + n)
    pad = int(stretch.PAD_S * song.rate) + stretch.XFADE
    x = song.read(part, a - pad, a + n + pad)
    lock = _lock(part, 2 ** (key / 12), stretcher)
    return stretch.warp(x, [pad, pad + n], [frames], song.rate, keep_pitch=True, resample=lock is None, keylock=lock)


def _master(arr: Arrangement, master: dict, tempo: TempoMap, zero: int) -> None:
    """Compressor and moves of the whole mix, ahead of the limiter."""
    moves = master.get("moves") or {}
    lane = {c: _lane(v, tempo, zero, c in sc.HZ) for c, v in moves.items()}
    arr.master.inserts += [_colour(item, tempo, zero) for item in master.get("colour", [])]
    arr.master.inserts += _chain(master.get("fx", []), tempo, zero)
    if "compressor" in master:
        arr.master.inserts.append(Compressor(**{k: float(v) for k, v in master["compressor"].items()}))
    if {"low", "mid", "high"} & set(moves):
        arr.master.inserts.append(DJEQ3(*(lane.get(b, 0.0) for b in ("low", "mid", "high"))))
    arr.master.inserts += [Filter(c, lane[c], q=RESONANCE, slope=24) for c in ("hp", "lp") if c in moves]
    if "echo" in moves:
        arr.master.inserts.append(TempoDelay(float(master.get("echo_beats", 0.75)),
                                             float(master.get("echo_feedback", ECHO_FEEDBACK)), lane["echo"], dry=True))
    if "reverb" in moves:
        arr.master.inserts.append(Reverb(REVERB_SIZE, REVERB_DAMPING, wet_db=lane["reverb"], dry=True))
    if "level" in moves:
        arr.master.fader = lane["level"]


class Ducking(Device):
    """A gain that was worked out beforehand, frame by frame from the start of the render."""
    name = "duck"

    def __init__(self, gain: np.ndarray):
        self.gain = gain

    def process(self, x, a):
        t = np.clip(np.arange(a, a + len(x)), 0, len(self.gain) - 1)
        return x * self.gain[t][:, None]


def _duck_gain(score: dict, songs: dict, play: dict, first: float, last: float, rate: int, cache: Path | None) -> np.ndarray:
    """The gain of ``play`` under the kick or voice of the play it ducks for, over the rendered bars."""
    spec = play["duck"]
    other = next((q for q in score["plays"] if q["id"] == spec["under"]), None)
    if other:
        alone = {**score, "plays": [{k: v for k, v in other.items() if k != "duck"}]}
        key = render(alone, songs, first, last, cache=cache, only={other["id"]}, limit=False,
                     measure="drums" if spec["of"] == "kick" else "vocals").audio.mean(axis=1)
    else:                                             # a scratch or a shot, played by itself
        listed, item = sc.thrown(score, spec["under"])
        solo = {**score, "plays": [], "effects": [], "scratches": [], "shots": [], "master": {}, listed: [item]}
        places = item["at"] if listed == "shots" else [item["at"]]
        begin = max(int(min(first, *(float(at) for at in places))), 1)    # it may start before the bars asked for
        done = render(solo, songs, begin, last, cache=cache, limit=False)
        tempo = sc.tempo_map(score, rate)
        key = done.audio.mean(axis=1)[sc.frame(tempo, first) - sc.frame(tempo, begin):]
    hop = int(0.002 * rate)
    level = np.sqrt(np.add.reduceat(np.square(key, dtype=np.float64), np.arange(0, len(key), hop)) / hop)
    if np.abs(key).max(initial=0.0) < 1e-3:              # nothing to duck under
        return np.ones(len(key), np.float32)
    if spec.get("of") == "kick":
        from .check import _kicks

        hit = np.zeros(len(level), bool)
        for k in _kicks(key.astype(np.float32), rate):
            hit[max(int(k // hop) - 2, 0):int(k // hop) + 25] = True        # down just ahead of it and for 50 ms
    else:
        hit = level > 10 ** (DUCK_VOICE_DB / 20)
    fall, rise = hop / (0.005 * rate), hop / (float(spec.get("release_ms", 250)) / 1000 * rate)
    how, out = 0.0, np.zeros(len(level))                                     # 0: not ducked, 1: all the way down
    for i, on in enumerate(hit):
        how = min(how + fall, 1.0) if on else max(how - rise, 0.0)
        out[i] = how
    db = -float(spec["depth_db"]) * np.interp(np.arange(len(key)), np.arange(len(out)) * hop, out)
    return (10 ** (db / 20)).astype(np.float32)


def render(score: dict, songs: dict[str, DeckSong], first: float = 1, last: float | None = None, *, cache: Path | None = None,
           only: set[str] | None = None, limit: bool = True, measure: str | None = None) -> Rendered:
    """Mix bars ``first`` up to ``last`` (not included; None: the end). ``only``: ids of the plays to sound, for measuring. ``measure``:
    a measuring stem ("drums", "bass", "vocals", "other") played by those plays instead of the three files."""
    rate = next(iter(songs.values())).rate
    songs = censor.guard(songs)                    # no way of playing a song sounds a censored word
    score = chains.expand(score, next((s.folder.parent for s in songs.values() if s.folder), None))
    score = crossfader.expand(score)
    refused, _ = sc.check(score, songs, rate)
    if refused:
        raise ValueError("; ".join(refused))
    if cache:
        cache.mkdir(parents=True, exist_ok=True)
    score = cues.apply(sc.own_tempo(score), songs)[0]
    score = tuning.apply(score, songs)             # before anything is read off it: every song at the mix's one tuning
    tempo = sc.tempo_map(score, rate)
    last = float(score["bars"]) + 1 if last is None else float(last)
    zero, end = sc.frame(tempo, first), sc.frame(tempo, last)
    local = TempoMap(np.asarray(tempo.beat_to_seconds(np.arange((first - 1) * BEATS, (last - 1) * BEATS + BEATS + 1e-6)), float)
                     - zero / rate, BEATS, rate)
    arr = Arrangement(local, rate=rate, length=end - zero)
    arr.master.limiter = MasterLimiter(CEILING_DBTP) if limit else None
    if only is None:
        _master(arr, score.get("master") or {}, tempo, zero)
    receipts = []
    for p in score.get("plays", []):
        if p["at"] < last and p["at"] + p["bars"] > first and (only is None or p["id"] in only):
            duck = _duck_gain(score, songs, p, first, last, rate, cache) if p.get("duck") else None
            _play(arr, p, songs[p["song"]], tempo, zero, end - zero, cache, duck, measure)
    if only is None:
        for k, e in enumerate(score.get("effects", [])):
            if first <= e["at"] + e["beats"] / BEATS and e["at"] - e["beats"] / BEATS < last:
                _effect(arr, k, e, tempo, zero)
        for k, t in enumerate(score.get("tones", [])):
            if t["at"] < last and t["at"] + t["beats"] / BEATS > first:
                _tone(arr, k, t, tuning.reference(score, songs), tempo, zero)
        for k, s in enumerate(score.get("shots", [])):
            _shot(arr, k, s, songs[s["song"]], tempo, zero, end - zero)
        for k, s in enumerate(score.get("scratches", [])):
            if first <= s["at"] < last:
                receipts.append(_scratch(arr, k, s, songs[s["song"]], tempo, zero))
    bars = [sc.frame(tempo, b) - zero for b in np.arange(np.ceil(first), last + 1e-6)]
    result = daw_render(arr, limit=limit)
    _ends(result.audio, int(EDGE_S * rate), start=first <= 1, stop=last >= float(score["bars"]) + 1)
    return Rendered(result, float(first), bars, receipts)


def _ends(audio: np.ndarray, n: int, *, start: bool, stop: bool) -> None:
    """The mix's own first and last ``EDGE_S``: a cut there has its lead-in or tail outside the file, so it is faded here.
    Nothing moves in time."""
    n = min(n, len(audio))
    ramp = (np.arange(n, dtype=np.float32) / n)[:, None]
    if start:
        audio[:n] *= ramp
    if stop:
        audio[len(audio) - n:] *= ramp[::-1]
