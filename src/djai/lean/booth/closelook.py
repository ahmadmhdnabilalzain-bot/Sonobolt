"""A close look at each scratch on its own (the DJ's need, 28 December 2026): the checks of the whole mix pass over a scratch
of a beat or two. Read from the audio where it can be.

``look(score, songs, k)`` judges scratch ``k`` (counted from 0) of a score as it is played:

* ``scratch_pattern``  says which documented strokes a hand-written scratch is made of and which match none. It fails nothing:
  strokes that differ, at any length, are what is wanted, and a scratch is judged by its sound (DJAI-286, 287, 639).
* ``scratch_start``    its first sound is on the grid of the playing song: a sixteenth or a triplet, within ``GRID_MS``.
* ``scratch_end``      where the fader cuts it off, that is on the grid too. A sound that dies away by itself is not judged.
* ``scratch_sample``   the cue sits on the sound's start: not inside a sound that is running, and not on silence.
* ``scratch_tune``     the song it is taken from and the song under it stand no more than ``tuning.APART`` cents apart.
* ``scratch_level``    no hole and no jump of level in the music under it as it opens and closes, and the scratch itself neither
  buried nor far over that music. ``meant`` beat_away or level_jump excuse it.
* ``scratch_change``   where another song comes in at its end, that song's drums are there on the first beat.

The turntable runs a pattern's record ahead of its fader so that each stroke is heard on its beat (``"raw": true`` leaves it
late, and ``scratch_start`` then says so and names the "at" that would mend it).

Limits: the grid is the mix's (songs are remade onto it), moved by the playing deck's nudge; a ride is not followed. The
thresholds are choices tried on made-up sounds with planted faults; none was set on real records and nobody has listened.
A pattern's name says what the hand does, not that it sounds like that scratch.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .. import scratch as S
from . import cues, engine, score as sc, tuning
from .song import BEATS

GRID_MS, END_MS = 10.0, 15.0        # how far off the grid a start and a cut may be
CUT_SHARE = 0.3                     # still this loud against the sound's own level in its last 10 ms: it was cut off
BEFORE_DB = 12.0                    # the 20 ms before a cue this near what follows: the cue is inside a sound
LATE_MS = 10.0                      # a sound this long after its cue: the cue is on silence
STEP_DB, HOLE_DB = 6.0, 20.0        # a jump of level at the fader; a half beat this far under the beat before is a hole
OVER_DB, BURIED_DB = 8.0, -20.0     # the scratch's own loudness against the music before it
DRUMS_DB = SOUNDS_DB = -45.0


def _check(name: str, passed: bool, why: str, bar: int | None = None, *, judged: bool = True, advisory: bool = False,
           value: float | None = None, limit: float | None = None) -> dict:
    return {"name": name, "passed": bool(passed), "value": value, "limit": limit, "why": why, "at_s": None, "bar": bar,
            "judged": judged, "advisory": advisory}


def _db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-12)) if len(x) else -120.0


def _off_grid(tempo, at: int, nudge: int) -> float:
    """Milliseconds from mix frame ``at`` to the nearest sixteenth or triplet of the grid."""
    bar = 1
    while sc.frame(tempo, bar + 1) + nudge <= at:
        bar += 1
    lines = [sc.frame(tempo, bar + k / n) + nudge for n in (16, 24) for k in range(n + 1)]
    return min((at - x for x in lines), key=abs) / tempo.rate * 1000


def _under(score: dict, at: float) -> dict | None:
    """The play that carries the mix at ``at``: of those sounding, the latest to begin."""
    on = [p for p in score.get("plays", []) if p["at"] - 1e-6 <= at < p["at"] + p["bars"] - 1e-6]
    return max(on, key=lambda p: p["at"], default=None)


def _sample(item: dict, song, rate: int, bar: int) -> dict:
    cue = int(round(song.at(float(item["cue_bar"]))))
    if item["spec"].get("pattern") == "spin_back":       # thrown backwards: it plays what lies BEFORE the cue
        before = song.read(item["part"], cue - int(0.1 * rate), cue).mean(axis=1)
        return _check("scratch_sample", _db(before) > SOUNDS_DB,
                      "The throw plays back what lies before the cue." if _db(before) > SOUNDS_DB else
                      "A spin back plays what lies before the cue, and that is silent: cue where the sound has just been.", bar)
    cue += engine._attack(song.read(item["part"], cue, cue + int(0.15 * rate)), rate)
    after = song.read(item["part"], cue, cue + int(0.15 * rate)).mean(axis=1)
    peak = float(np.abs(after).max(initial=0.0))
    if peak <= 1e-4:
        return _check("scratch_sample", False, "The cue is on silence.", bar)
    before = song.read(item["part"], cue - int(0.022 * rate), cue - int(0.002 * rate)).mean(axis=1)
    if _db(before) > _db(after[:int(0.05 * rate)]) - BEFORE_DB:
        return _check("scratch_sample", False, "The cue is inside a sound that is already running: cue on its start.", bar)
    late = 1000 * int(np.argmax(np.abs(after) > 0.1 * peak)) / rate
    return _check("scratch_sample", late <= LATE_MS, f"The sound starts {late:.0f} ms after the cue.", bar,
                  value=round(late, 1), limit=LATE_MS)


def _tune(score: dict, songs: dict, item: dict, under: dict | None, bar: int) -> dict:
    if under is None or item["part"] == "beat":
        return _check("scratch_tune", True, "Drums, or nothing under it: no pitch to hold against another.", bar)
    mine = tuning.reading(songs[item["song"]])
    theirs = tuning.cents(score, under, songs[under["song"]])
    if mine is None or theirs is None:
        who = item["song"] if mine is None else under["song"]
        return _check("scratch_tune", False, f"Not judged: the tuning of song {who} is not sure.", bar, judged=False)
    apart = abs(tuning.wrap(mine + float(item.get("_cents", 0)) - theirs))
    return _check("scratch_tune", apart <= tuning.APART,
                  f"The scratched song stands {apart:.0f} cents from the song under it.", bar, value=apart, limit=tuning.APART)


def _ends_on_a_fader(spec: dict) -> bool:
    """False where the record comes to rest by itself: such an end is no cut to be on the grid. Hand-written: the fader must
    shut while a move still runs; a pattern: its last stroke is one that runs on under the fader."""
    name = spec.get("pattern")
    if name == "chain":
        return S.TECHNIQUES[spec["chain"][-1][0]].lead
    if name is None:
        close = max((float(pair[1]) for pair in spec.get("fader") or []), default=None)
        return close is not None and any(float(m["at"]) + 0.02 < close < float(m["at"]) + float(m["beats"]) - 0.03
                                         for m in spec.get("moves") or [])
    parts = S.PHRASES.get(name)
    return S.TECHNIQUES[parts[-1].technique if parts else name].lead


STEPS_NEAR, SPEED_NEAR = 0.3, 0.4    # a hand stroke is "like" a documented one within this share of its length and speed


def _known_strokes() -> list[tuple[str, float, float]]:
    """``(technique, sixteenths, speed against nominal, + forward)`` of every documented stroke."""
    out = []
    for name, t in S.TECHNIQUES.items():
        here = 0.0
        for s in t.strokes:
            speed = -here / s.steps if s.speed is None else s.speed
            here += speed * s.steps
            out.append((name, float(s.steps), float(speed)))
    return out


def _strokes(spec: dict, bpm: float) -> str:
    """"move 1 like a baby's forward; ...; like none: 3" for hand-written moves."""
    known, like, none = _known_strokes(), [], []
    for i, m in enumerate(spec.get("moves") or [], 1):
        steps = float(m["beats"]) * 4
        speed = (float(m["to_ms"]) - float(m["from_ms"])) / 1000 / (float(m["beats"]) * 60.0 / bpm)
        near = [(abs(steps / k - 1) + abs(abs(speed) / abs(v) - 1), name) for name, k, v in known
                if v and speed * v > 0 and abs(steps / k - 1) <= STEPS_NEAR and abs(abs(speed) / abs(v) - 1) <= SPEED_NEAR]
        if near:
            like.append(f"{i} {'forward' if speed > 0 else 'back'} like {min(near)[1]}")
        elif not speed:
            like.append(f"{i} a stop, as in tear")
        else:
            none.append(str(i))
    return ("Hand-written strokes: " + (", ".join(like) if like else "none known")
            + (f"; like no documented stroke: {', '.join(none)}" if none else "") + ".")


def look(score: dict, songs: dict, k: int, *, cache: Path | None = None) -> list[dict]:
    """The checks of scratch ``k``. ``score`` is the score as played (crossfader, sounds and tuning already written in)."""
    score = tuning.apply(cues.apply(score, songs)[0], songs)
    item = score["scratches"][k]
    at, beats = float(item["at"]), float(item["spec"]["beats"])
    rate = next(iter(songs.values())).rate
    tempo = sc.tempo_map(score, rate)
    bar = int(at)
    end = at + beats / BEATS
    first, last = max(int(at) - 1, 1), min(int(np.ceil(end)) + 2, int(score["bars"]) + 1)
    zero = sc.frame(tempo, first)
    named = "pattern" in item["spec"]
    bpm = 60.0 * tempo.rate / max(sc.frame(tempo, at + 1 / BEATS) - sc.frame(tempo, at), 1)
    out = [_check("scratch_pattern", True, (f"The pattern {item['spec']['pattern']}" + (": " + ", ".join(f"{p[0]} x{p[1]}" for p in item["spec"]["chain"])
                                                                       if item["spec"]["pattern"] == "chain" else "") + ".") if named else _strokes(item["spec"], bpm),
                  bar, advisory=not named),
           _sample(item, songs[item["song"]], rate, bar), _tune(score, songs, item, _under(score, at), bar)]

    solo = {**score, "plays": [], "effects": [], "shots": [], "master": {}, "meant": [], "stops": [], "scratches": [item]}
    solo.pop("crossfader", None)
    heard = np.abs(engine.render(solo, songs, first, last, cache=cache, limit=False).audio).max(axis=1)
    peak = float(heard.max(initial=0.0))
    if peak <= 1e-4:
        return [*out, _check("scratch_start", False, "The scratch is silent.", bar)]
    on = np.flatnonzero(heard > 0.1 * peak)
    start, stop = zero + int(on[0]), zero + int(on[-1]) + 1
    under = _under(score, at)
    nudge = int(round(float((under or {}).get("nudge_ms", 0)) / 1000 * rate))
    off = _off_grid(tempo, start, nudge)
    fix = at - off / 1000 * rate / (sc.frame(tempo, bar + 1) - sc.frame(tempo, bar))
    out.append(_check("scratch_start", abs(off) <= GRID_MS, f"Its first sound is {off:+.0f} ms from the grid"
                      + (f': write "at": {fix:.4f}.' if abs(off) > GRID_MS else "."), bar, value=round(off, 1), limit=GRID_MS))
    body = float(np.sqrt(np.mean(heard[on[0]:on[-1] + 1] ** 2)))
    tail = heard[max(on[-1] - int(0.01 * rate), 0):on[-1] + 1]
    if not _ends_on_a_fader(item["spec"]):
        out.append(_check("scratch_end", True, "Not judged: the record comes to rest by itself.", bar, judged=False, advisory=True))
    elif float(np.sqrt(np.mean(tail ** 2))) > CUT_SHARE * body:
        off = _off_grid(tempo, stop, nudge)
        out.append(_check("scratch_end", abs(off) <= END_MS, f"It is cut off {off:+.0f} ms from the grid.", bar,
                          value=round(off, 1), limit=END_MS))
    else:
        out.append(_check("scratch_end", True, "Not judged: the sound dies away by itself.", bar, judged=False, advisory=True))

    def under_it(plays: list) -> np.ndarray:
        made = {**score, "scratches": [], "plays": plays}
        return engine.render(made, songs, first, last, cache=cache, limit=False).audio.mean(axis=1)

    music = under_it(score.get("plays", []))
    own = under_it([{key: v for key, v in p.items() if key not in ("moves", "duck")} for p in score.get("plays", [])])
    beat = sc.frame(tempo, at + 1 / BEATS) - sc.frame(tempo, at)
    a, b = start - zero, stop - zero

    def step(x: int, y: int, m: int, n: int) -> float:
        """The jump of level from [x, y) to [m, n) that the deck's handling makes, beyond what the songs do themselves."""
        heard_step, theirs = _db(music[m:n]) - _db(music[x:y]), _db(own[m:n]) - _db(own[x:y])
        return heard_step if abs(heard_step) <= abs(heard_step - theirs) else heard_step - theirs

    wrong = []
    if a >= beat // 2 and _db(music[max(a - beat, 0):a]) > SOUNDS_DB:
        opens = step(max(a - beat, 0), a, a, a + beat)
        closes = step(max(b - beat, a), b, b, b + beat) if len(music) - b >= beat // 2 else 0.0
        if abs(opens) > STEP_DB:
            wrong.append(f"the music under it jumps {opens:+.0f} dB as it opens")
        if abs(closes) > STEP_DB:
            wrong.append(f"the music under it jumps {closes:+.0f} dB as it closes")
        if any(_db(music[x:x + beat // 2]) - _db(own[x:x + beat // 2]) < -HOLE_DB
               for x in range(a, max(b - beat // 4, a + 1), beat // 2)):
            wrong.append("a hole under it")
    bar_frames = BEATS * beat
    reference = _db(own[max(a - bar_frames, 0):a]) if a >= beat // 2 else _db(own[a:a + bar_frames])
    if reference > SOUNDS_DB:
        over = _db(heard[on[0]:on[-1] + 1]) - reference
        if not BURIED_DB <= over <= OVER_DB:
            wrong.append(f"the scratch stands {over:+.0f} dB against the music before it: set its \"level\"")
    excused = next((m for m in score.get("meant", []) if m.get("what") in ("beat_away", "level_jump")
                    and m["from"] < end + 0.25 and m["to"] > at - 0.25), None)
    out.append(_check("scratch_level", not wrong, "; ".join(wrong).capitalize() + "." if wrong else
                      "No hole and no jump of level as it opens and closes, and it is neither buried nor far over the music.",
                      bar, advisory=bool(wrong and excused)))

    incoming = [p for p in score.get("plays", []) if under is not None and p["song"] != under["song"]
                and at - 1e-6 <= p["at"] <= end + 1 / BEATS + 1e-6]
    if incoming:
        play = incoming[0]
        done = engine.render(score, songs, int(play["at"]), min(int(play["at"]) + 2, int(score["bars"]) + 1),
                             only={play["id"]}, cache=cache, limit=False, measure="drums")
        x = done.audio.mean(axis=1)
        a = sc.frame(tempo, play["at"]) - sc.frame(tempo, int(play["at"]))
        there = _db(x[a:a + beat])
        away = any(m.get("what") == "beat_away" and m["from"] <= play["at"] < m["to"] for m in score.get("meant", []))
        out.append(_check("scratch_change", there > DRUMS_DB, f"Song {play['song']} comes in with "
                          + ("its drums." if there > DRUMS_DB else "no drums on its first beat."), int(play["at"]),
                          advisory=away and there <= DRUMS_DB))
    return out
