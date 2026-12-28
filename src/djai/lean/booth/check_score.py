"""A booth score and its render, put to the independent check (``check.py``, which knows nothing of the booth).

``check_score(score, songs, rendered)`` writes the plan from the score and renders, by itself, only what the checks read:
each deck's parts where two decks sound together, around every exit, and the first bars of every play. Plays that never
sound together share a deck channel, as on a real mixer, so a long mix needs few channels. ``score["stops"]``
(``[[from_bar, to_bar]]``, mix bars) is handed on, and so are the gates and rolls (``chops``). Scratches, shots and
effects are in the mix that is measured, not in the channels; shots also count among the songs' own sound.
``cut_words``: the places where the score starts or stops a voice in the middle of a word (a play, a loop's pass, a jump,
a fade of the voice or the deck within half a beat, a shot). With the song's ``words`` (``{song: {"words": [(start_s, end_s)],
"lines": [...]}}``) a place is inside a word by the word times; with or without them, it is also a cut where the song's
own voice is singing straight through it (a transcription's times are coarse). A cut between the words of a line, where
the voice rests, is reported apart (``line_cut``, advisory). Meant, and so no fault: inside a gate or a roll, a brake, a
spinback, or the bar a scratch starts on. Word times are a transcription's and may be wrong.
A play at half or double time, reversed, or looped under a bar gets no drum pattern, so ``bar_phase`` does not judge it.
"""
from __future__ import annotations

import os
import numpy as np

from .. import beat_layer
from ..groove_types import Check
from . import check, engine, kicks, mode
from .sheet import shifted

PARTS = {"drums": "drums", "bass": "bass", "voice": "vocals", "melody": "other"}      # the score's name, the checker's
HEAD_BARS = 8           # of every play, for the drum pattern
NO_DRUMS_DB = 20.0      # a drum stem this far under the song holds no kicks of its own: what is detected there is leak
SUNG_UNDER_DB, SUNG_S = 15.0, 0.06      # singing through a place: within this of the voice's loud level on both sides of it
JUMP_S = 0.05           # a step in the song's frames this far from the last one is a jump, not the tempo
ON_DB, OFF_DB = -6.0, -20.0     # the deck's voice gain: heard above the first, gone below the second
FAST_BEATS = 0.5                # a way from one to the other within this is a cut; a longer one is a fade
EDGE_S = 0.04                   # this far inside a word's ends: word times are not exact
STEP_S = 0.005


def check_rate(rendered) -> int:
    return int(getattr(rendered.result, "rate", 44100))


_PATTERNS: dict = {}
PATTERNS_KEPT = 512


def pattern(play: dict, song, role: str = "kick") -> list[float] | None:
    """How often the song's own kick (or snare) falls in each sixteenth of its bar, over the bars the play takes."""
    loop = float(play.get("loop") or 0)
    if float(play.get("time", 1)) != 1 or play.get("reverse") or 0 < loop < 1:
        return None
    a, b = int(song.at(play["from"])), int(song.at(play["from"] + min(loop or play["bars"], HEAD_BARS * 2)))
    path = getattr(song.audio["drums"], "filename", None)      # a part read from a file is the same until the file changes
    if path is None:
        return _read_pattern(song, a, b, role)
    stat = os.stat(path)
    key = (str(path), stat.st_mtime_ns, stat.st_size, a, b, role, song.beat0, song.bpm, song.scale)
    if key not in _PATTERNS:
        if len(_PATTERNS) >= PATTERNS_KEPT:
            _PATTERNS.clear()
        _PATTERNS[key] = _read_pattern(song, a, b, role)
    return _PATTERNS[key]


def _read_pattern(song, a: int, b: int, role: str) -> list[float] | None:
    """``pattern`` of frames [a, b) of the song: the slow part, so a rehearsal after the first does not do it again."""
    pad = song.rate // 2
    drums = song.read("drums", a - pad, b + pad).mean(axis=1)
    found = check._kicks(drums, song.rate) if role == "kick" else beat_layer._Drums(drums, song.rate).onsets(role)[0]
    hits = found + a - pad
    hits = hits[(hits >= a - song.rate // 50) & (hits < b - song.rate // 50)]
    if not len(hits):
        return None
    place = (hits - song.at(1)) / (song.at(2) - song.at(1))
    return np.bincount(np.round(place * 16).astype(int) % 16, minlength=16).astype(float).tolist()


def laid(play: dict, song, frames: list[int], length: int) -> tuple[int, np.ndarray]:
    """``(mix frame, song frame of every mix frame)`` of a play: the score's arithmetic on the deck file, without the booth
    engine, so that what the engine does wrong cannot excuse itself."""
    at, bars = float(play["at"]), float(play["bars"])
    lines = np.asarray(frames, float)
    lo, hi = (int(np.interp(v - 1, np.arange(len(lines)), lines)) for v in (at, at + bars))
    place = np.interp(np.arange(lo, min(hi, length)), lines, np.arange(1, len(lines) + 1)) - at      # bars into the play
    loop = float(play.get("loop") or 0)
    if loop:
        place = np.mod(place, loop)
    if play.get("reverse"):
        place = (loop or bars) - place
    bar = float(play["from"]) + place / float(play.get("time", 1))
    where = np.rint(song.beat0 + (bar - 1) * (song.at(2) - song.at(1))).astype(int)
    lo += int(round(float(play.get("nudge_ms", 0)) / 1000 * song.rate))          # the hand on the platter
    where = where[max(-lo, 0):]
    lo = max(lo, 0)
    return lo, where[: max(length - lo, 0)]


def mix_frame(frames: list[int], bar: float) -> int:
    return int(np.interp(bar - 1, np.arange(len(frames)), np.asarray(frames, float)))


def chops(score: dict) -> list[list[float]]:
    """``[from_bar, to_bar]`` of every gate and roll."""
    return [[p[k]["at"], p[k]["at"] + p[k]["beats"] / 4] for p in score.get("plays", []) for k in ("gate", "roll") if k in p]


def own_and_hits(score: dict, songs: dict, frames: list[int], length: int) -> tuple[np.ndarray, list[list[int]]]:
    """The songs as they are, laid where the score plays them (its shots too), and for every play where its song's strong
    kicks belong."""
    own, every = np.zeros(length, np.float32), []
    for play in sorted(score.get("plays", []), key=lambda p: p["at"]):
        song = songs[play["song"]]
        lo, where = laid(play, song, frames, length)
        first, last = int(where.min()), int(where.max()) + 1
        mix, drums = (song.read(part, first, last).mean(axis=1) for part in ("mix", "drums"))
        gain = np.float32(10 ** ((song.trim_db + float(play.get("trim_db", 0))) / 20))
        own[lo:lo + len(where)] += mix[where - first] * gain
        own_drums = np.sqrt(np.mean(drums ** 2)) > np.sqrt(np.mean(mix ** 2)) * 10 ** (-NO_DRUMS_DB / 20)
        kicks = check._kicks(drums, song.rate, strong=check.STRONG) + first if own_drums else np.zeros(0, int)
        hits = []
        if not play.get("reverse"):
            step = np.flatnonzero(np.diff(where) < 0) + 1                    # each pass of a loop by itself
            for a, b in zip(np.concatenate(([0], step)), np.concatenate((step, [len(where)]))):
                seen = kicks[(kicks >= where[a]) & (kicks < where[b - 1])]
                hits += (lo + a + np.searchsorted(where[a:b], seen)).tolist()
        halt = next((mix_frame(frames, play[k]["at"]) for k in ("brake", "spinback") if k in play), None)
        spans = [(mix_frame(frames, a), mix_frame(frames, b)) for a, b in chops({"plays": [play]})]
        every.append([h for h in hits if (halt is None or h < halt) and not any(a <= h < b for a, b in spans)])
    for shot in score.get("shots", []):
        song = songs[shot["song"]]
        a = int(round(song.at(shot["from"])))
        n = int(round(shot["beats"] * 60.0 * song.rate / song.bpm))
        piece = song.read(PARTS.get(shot["part"], "mix"), a, a + n).mean(axis=1)
        piece = piece * np.float32(10 ** ((song.trim_db + float(shot.get("level", 0))) / 20))
        for at in shot["at"]:
            t = mix_frame(frames, at)
            own[t:t + len(piece)] += piece[: max(length - t, 0)]
    return own, every


def _singing(song) -> callable:
    """``at(song frame)``: is the song's own voice sounding on both sides of it?"""
    whole = song.read("vocals", 0, int(song.at(song.bars + 1))).mean(axis=1)
    loud, side = check._loud_voice(whole, song.rate), int(SUNG_S * song.rate)

    def at(frame: int) -> bool:
        if not side <= frame <= len(whole) - side:
            return False
        return all(check._db(np.mean(np.square(x, dtype=np.float64))) > loud - SUNG_UNDER_DB
                   for x in (whole[frame - side:frame], whole[frame:frame + side]))
    return at


def cuts_on_purpose(score: dict) -> list[list[float]]:
    """``[from_bar, to_bar]`` where the score cuts on purpose."""
    spans = [[p[k]["at"], p[k]["at"] + p[k]["beats"] / 4] for p in score.get("plays", []) for k in ("brake", "spinback") if k in p]
    return spans + [[s["at"], s["at"] + 1] for s in score.get("scratches", [])]


def _line(points: list, bars: np.ndarray) -> np.ndarray:
    """A move's value at every one of ``bars``: straight between points (their curves are read as straight), except "hold"."""
    out = np.interp(bars, [p[0] for p in points], [p[1] for p in points])
    for a, b in zip(points, points[1:]):
        if len(a) > 2 and a[2] == "hold":
            out[(bars >= a[0]) & (bars < b[0])] = a[1]
    return out


def _switches(play: dict, master: dict, frames: list[int], rate: int) -> list[tuple[int, int]]:
    """``(mix frame, +1 heard / -1 gone)`` wherever the moves turn the deck's voice on or off within ``FAST_BEATS``."""
    moves, over = play.get("moves") or {}, (master.get("moves") or {}).get("level")
    lines = [moves[k] for k in ("voice", "level") if k in moves] + ([over] if over else [])
    if not lines:
        return []
    lo, hi = (mix_frame(frames, v) for v in (play["at"], play["at"] + play["bars"]))
    at = np.arange(lo, hi, int(STEP_S * rate))
    bars = np.interp(at, frames, np.arange(1, len(frames) + 1))
    gain = sum(_line(points, bars) for points in lines)
    out, state, last = [], bool(gain[0] > OFF_DB) if len(gain) else False, 0
    for i, g in enumerate(gain):
        if (g >= ON_DB and state) or (g <= OFF_DB and not state):
            last = i
        elif (g <= OFF_DB and state) or (g >= ON_DB and not state):
            if (bars[i] - bars[last]) * 4 <= FAST_BEATS:
                out.append((int(at[(i + last + 1) // 2]), -1 if state else 1))
            state, last = not state, i
    return out


def places(score: dict, songs: dict, frames: list[int], length: int, channels: dict[str, list[dict]]) -> list[tuple]:
    """``(channel, mix frame, song, song frame, +1 in / -1 out)`` of every place where the score starts or stops a voice:
    where a play or a pass of it begins and ends, and where its moves switch the voice. Channel "shot" for a shot."""
    ends: list[tuple[str, str, int, int, int]] = []          # song, channel, mix frame, song frame, +1 in / -1 out
    for name, mine in channels.items():
        for play in mine:
            if play.get("reverse"):
                continue
            song = songs[play["song"]]
            lo, where = laid(play, song, frames, length)
            if len(where) < 2:
                continue
            step = np.diff(where)
            jumps = (np.flatnonzero(np.abs(step - np.median(step)) > JUMP_S * song.rate) + 1).tolist()
            for a, b in zip([0, *jumps], [*jumps, len(where)]):
                ends.append((name, lo + a, play["song"], int(where[a]), 1))
                ends.append((name, lo + b, play["song"], int(where[b - 1]) + 1, -1))
    near = lambda name: 0.02 * songs[name].rate
    ends = [e for e in ends if not any(o[2] == e[2] and o[4] == -e[4] and abs(o[1] - e[1]) <= near(e[2])
                                       and abs(o[3] - e[3]) <= near(e[2]) for o in ends)]    # one record running on
    for name, mine in channels.items():
        for play in mine:
            if play.get("reverse"):
                continue
            lo, where = laid(play, songs[play["song"]], frames, length)
            ends += [(name, t, play["song"], int(where[t - lo]), way)
                     for t, way in _switches(play, score.get("master") or {}, frames, songs[play["song"]].rate)
                     if 0 <= t - lo < len(where)]
    for shot in score.get("shots", []):
        song = songs[shot["song"]]
        if shot["part"] not in ("voice", "mix"):
            continue
        a = int(round(song.at(shot["from"])))
        n = int(round(shot["beats"] * 60.0 * song.rate / song.bpm))
        for bar in shot["at"]:
            t = mix_frame(frames, bar)
            ends += [("shot", t, shot["song"], a, 1), ("shot", t + n, shot["song"], a + n, -1)]
    return ends


def cut_words(score: dict, songs: dict, frames: list[int], length: int, channels: dict[str, list[dict]],
              words: dict | None = None) -> tuple[list[list], list[int]]:
    """``([channel, mix frame] of every place that starts or stops a voice inside a word, mix frames of those that fall
    between the words of a line)``."""
    sung: dict = {}
    spans = [(mix_frame(frames, a), mix_frame(frames, b)) for a, b in chops(score) + cuts_on_purpose(score)]
    cut, line = [], []
    for name, at, song_name, frame, _ in places(score, songs, frames, length, channels):
        if any(a - 0.05 * songs[song_name].rate <= at <= b + 0.05 * songs[song_name].rate for a, b in spans):
            continue
        known, t = (words or {}).get(song_name) or {}, frame / songs[song_name].rate
        inside = lambda spans: any(a + EDGE_S < t < b - EDGE_S for a, b in spans)
        if inside(known.get("words", [])) or sung.setdefault(song_name, _singing(songs[song_name]))(frame):
            cut.append([name, int(at)])
        elif inside(known.get("lines", [])):
            line.append(int(at))
    return cut, line


def voices(score: dict, songs: dict, frames: list[int], length: int, channels: dict[str, list[dict]]) -> dict:
    """Each channel's songs' own voices, dry, laid where the score plays them: what should be heard there but for moves."""
    out = {}
    for name, mine in channels.items():
        line = out[name] = np.zeros(length, np.float32)
        for play in mine:
            song = songs[play["song"]]
            lo, where = laid(play, song, frames, length)
            first, last = int(where.min()), int(where.max()) + 1
            x = song.read("vocals", first, last).mean(axis=1)
            line[lo:lo + len(where)] += x[where - first] * np.float32(10 ** ((song.trim_db + float(play.get("trim_db", 0))) / 20))
    return out


def deck_keys(play: dict, song) -> list[tuple[float, str | None]]:
    """``(mix bar, key as the deck sounds it)``: the song's own key, or its known changes, moved by the play's ``key``."""
    time, start, end = float(play.get("time", 1)), float(play["from"]), float(play["from"]) + float(play.get("loop") or play["bars"])
    bars = [start, *(b for b, _ in song.key_changes if start < b < end)]
    out, known = [], mode.on_wheel(song.mode)               # a song that is not in major or minor has no key to give
    for bar in bars:
        code = song.key_at(bar) if known else None
        out.append((float(play["at"]) + (bar - start) * time, shifted(code, int(play.get("key") or 0)) if code else None))
    return out


def plan_of(score: dict, songs: dict, rendered) -> tuple[dict, dict[str, list[dict]]]:
    """``(plan, plays of each channel)`` for a render of the whole mix."""
    ends: list[float] = []
    channels: dict[str, list[dict]] = {}
    decks = []
    for play in sorted(score.get("plays", []), key=lambda p: p["at"]):
        end = play["at"] + play["bars"]
        free = next((i for i, last in enumerate(ends) if last <= play["at"] - 1), None)       # a bar to change the record
        if free is None:
            free = len(ends)
            ends.append(end)
        ends[free] = end
        channels.setdefault(str(free + 1), []).append(play)
        decks.append({"id": play.get("id"), "song": play["song"], "from_bar": play["at"], "kick_db": songs[play["song"]].kick_db_in(play), "to_bar": end, "channel": str(free + 1),
                      "pattern": pattern(play, songs[play["song"]]),
                      "snare_pattern": pattern(play, songs[play["song"]], "snare"), "keys": deck_keys(play, songs[play["song"]]),
                      "mode": songs[play["song"]].mode, "key_move": float(play.get("key") or 0)})
    joins = []
    for one, two in zip(decks, decks[1:]):
        if two["from_bar"] < one["to_bar"]:
            joins.append({"from_bar": two["from_bar"], "to_bar": min(one["to_bar"], two["to_bar"])})
    frames = list(rendered.frames)
    bpm = [60.0 * check_rate(rendered) * 4 / max(b - a, 1) for a, b in zip(frames, frames[1:])]
    return {"bars": frames, "bpm": bpm, "decks": decks, "joins": joins, "stops": list(score.get("stops", [])),
            "chops": chops(score), "partial_channels": True,
            "meant": list(score.get("meant", []))}, channels


def windows(play: dict, others: list[dict], total: float) -> list[tuple[int, int]]:
    """Whole-bar stretches ``[first, last)`` of a play that a check reads, merged."""
    start, end = play["at"], play["at"] + play["bars"]
    want = [(start, min(start + HEAD_BARS, end)), (end - 1, end + 1)]
    for other in others:
        lo, hi = max(start, other["at"]), min(end, other["at"] + other["bars"])
        if other is not play and hi > lo:
            want.append((lo, hi))
    out: list[list[int]] = []
    for lo, hi in sorted((max(int(np.floor(a)), 1), int(min(np.ceil(b), total + 1))) for a, b in want):
        if out and lo <= out[-1][1]:
            out[-1][1] = max(out[-1][1], hi)
        elif hi > lo:
            out.append([lo, hi])
    return [(a, b) for a, b in out]


def alone(score: dict, play: dict, part: str) -> dict:
    """The score with, of ``play``, only ``part``. The other plays stay in it, because a play may duck under one of them: render
    it with ``only={play["id"]}``, which also leaves the scratches and shots silent (a play may duck under one)."""
    muted = {n: [[play["at"], -60]] for n in PARTS if n != part}
    mine = {**play, "moves": {**(play.get("moves") or {}), **muted}}
    return {**score, "plays": [mine if q["id"] == play["id"] else q for q in score["plays"]], "effects": [], "master": {}}


def channels_of(score: dict, songs: dict, rendered, channels: dict, *, cache=None) -> dict[str, np.ndarray]:
    plays, total = score.get("plays", []), float(score["bars"])
    heard = {f"{name}.{key}": np.zeros(len(rendered.audio), np.float32) for name in channels for key in PARTS.values()}
    for name, mine in channels.items():
        for play in mine:
            read = windows(play, plays, total)
            whole = [(int(np.floor(play["at"])), int(min(np.ceil(play["at"] + play["bars"]), total + 1)))]
            for part, key in PARTS.items():
                for first, last in whole if part in ("drums", "voice") else read:     # grid and cut words read all of it
                    at = rendered.frames[first - 1]
                    audio = engine.render(alone(score, play, part), songs, first, last, only={play["id"]}, limit=False,
                                          cache=cache).audio
                    piece = np.asarray(audio, np.float32).mean(axis=1)[: len(rendered.audio) - at]
                    heard[f"{name}.{key}"][at:at + len(piece)] = piece
    return heard


def kick_offsets(plan: dict, heard: dict, rate: int, mix: np.ndarray | None = None) -> list:
    """The two decks' kicks over every overlap, with what to do (a note, never a fault)."""
    bars = plan["bars"]
    frame = lambda bar: int(np.interp(bar - 1, np.arange(len(bars)), bars))       # noqa: E731
    out = []
    decks = plan["decks"]
    heard_over = None if mix is None else kicks.low_loud(np.asarray(mix).mean(axis=1) if np.ndim(mix) == 2 else mix, rate)
    for i, one in enumerate(decks):
        for two in decks[i + 1:]:
            lo, hi = max(one["from_bar"], two["from_bar"]), min(one["to_bar"], two["to_bar"])
            if hi <= lo:
                continue
            found = []
            for d in (one, two):
                k = kicks.times(heard[f"{d['channel']}.drums"], rate, kicks.least(d.get("kick_db"), heard_over))
                found.append(k[(k >= frame(lo)) & (k < frame(hi))])
            paired = kicks.pairs(*found, rate)[0]
            line = kicks.summary([v for _, v in paired], ("the first deck", "the second"), float(two.get("nudge_ms", 0)))
            out.append(check.Check("kick_offset", True, None, None, f"bars {lo:g} to {hi:g}: {line}.", None, int(lo),
                                   advisory=True))
    return out


def check_score(score: dict, songs: dict, rendered, *, cache=None, words: dict | None = None) -> list:
    plan, channels = plan_of(score, songs, rendered)
    frames, length = plan["bars"], len(rendered.audio)
    plan["own"], hits = own_and_hits(score, songs, frames, length)
    plan["own_voice"] = voices(score, songs, frames, length, channels)
    plan["cuts_on_purpose"] = cuts_on_purpose(score)
    plan["cut_words"], between = cut_words(score, songs, frames, length, channels, words)
    for deck, mine in zip(plan["decks"], hits):
        deck["hits"] = mine
    for deck, play in zip(plan["decks"], sorted(score.get("plays", []), key=lambda p: p["at"])):
        deck["nudge_ms"] = play.get("nudge_ms", 0)
    heard = channels_of(score, songs, rendered, channels, cache=cache)
    out = [*check.check_mix(rendered.audio, check_rate(rendered), plan, heard),
           *kick_offsets(plan, heard, check_rate(rendered), rendered.audio)]
    if words:
        first = between[0] if between else None
        out.append(Check("line_cut", not between, len(between), 0.0, f"A voice is cut between the words of a line in "
                         f"{len(between)} places." if between else "No line is cut.",
                         None if first is None else round(first / check_rate(rendered), 2),
                         None if first is None else int(np.searchsorted(frames, first, side="right")), advisory=True))
    return out
