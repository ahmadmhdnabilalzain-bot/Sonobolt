"""The mixer: moves, master, the side-to-side fader, declarations, held notes, thrown pieces and the colour effects.

Limits: made-up sounds, both channels alike, so width is read on top of a left-right swing; the two declarations change no
sound, so their checks ask the booth's own judge (``check_score``) about a sound measured here."""
from __future__ import annotations

from collections.abc import Callable

import numpy as np

from djai.lean.booth import check_score, engine

from .core import CACHE, Heard, Task, base, with_play

A1 = {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 16}


def _solo(**fields) -> dict:
    """Song 01 alone for 16 bars."""
    return base(bars=16, plays=[{**A1, **fields}])


def _ringout(**fields) -> dict:
    """Song 01 for 16 bars in a mix of 20, so that what hangs after it can be heard."""
    return base(bars=20, plays=[{**A1, **fields}])


def _plays(s: dict) -> list:
    return s.get("plays", [])


def _moved(s: dict, *names: str) -> bool:
    return any(set(names) & set(p.get("moves") or {}) for p in _plays(s))


def _fx(s: dict, prefix: str) -> bool:
    owners = [*_plays(s), *s.get("shots", []), s.get("master") or {}]
    return any(str(f.get("kind", "")).startswith(prefix) for o in owners for f in o.get("fx", []))


def _ref(h: Heard, score: dict) -> Heard:
    return Heard(score, h.songs)


def _diff(h: Heard, r: Heard, no: str, part: str, a: float, b: float) -> float:
    """How many dB the part is over what it is in ``r``."""
    return h.part(no, part, a, b) - r.part(no, part, a, b)


def _change(h: Heard, r: Heard, a: float, b: float) -> float:
    """The difference of the two renders against ``r``, in dB, both channels."""
    i, j = h.frame(a), h.frame(b)
    d, x = h.stereo[i:j] - r.stereo[i:j], r.stereo[i:j]
    return float(10 * np.log10((np.mean(d ** 2) + 1e-18) / (np.mean(x ** 2) + 1e-18)))


def _off(what, h, r, no, part, a, b, by=20):
    d = _diff(h, r, no, part, a, b)
    return (what, d < -by, f"{d:+.1f} dB")


def _same(what, h, r, no, part, a, b, within=3):
    d = _diff(h, r, no, part, a, b)
    return (what, abs(d) <= within, f"{d:+.1f} dB")


def _untouched(what, h, r, a, b, under=-35):
    d = _change(h, r, a, b)
    return (what, d < under, f"difference {d:.0f} dB")


# ---- moves -----------------------------------------------------------------------------------------------------------

def _span(control: str, value: float, a: float = 9, b: float = 13) -> dict:
    return {control: [[a, 0], [a, value], [b, value], [b, 0]]}


def _voice_out(h):
    r = _ref(h, _solo())
    return [*(_off(f"singing gone in bar {k}", h, r, "01", "voice", k, k + 0.3, 30) for k in (9, 12)),
            _same("bass stays", h, r, "01", "bass", 9, 13), _same("instruments stay", h, r, "01", "music", 9, 13),
            _same("kick stays", h, r, "01", "kick", 9, 13), _same("singing in bar 8", h, r, "01", "voice", 8, 8.3),
            _same("singing back in bar 13", h, r, "01", "voice", 13, 13.3)]


def _music_out(h):
    r = _ref(h, _solo())
    return [_off("instruments gone", h, r, "01", "music", 9.02, 12.98, 30), _same("bass stays", h, r, "01", "bass", 9, 13),
            _same("kick stays", h, r, "01", "kick", 9, 13), _same("singing stays", h, r, "01", "voice", 10, 10.3),
            _same("instruments before", h, r, "01", "music", 7, 9), _same("instruments after", h, r, "01", "music", 13.02, 15)]


def _acapella(h):
    r = _ref(h, _solo())
    return [*(_off(f"{part} gone", h, r, "01", part, 9.02, 12.98, 30) for part in ("kick", "tick", "bass", "music")),
            _same("singing stays", h, r, "01", "voice", 10, 10.3), _same("bass before", h, r, "01", "bass", 7, 9),
            _same("bass back", h, r, "01", "bass", 13.02, 15)]


def _old_down(h):
    r = _ref(h, base())
    out = []
    for part, a, b in (("bass", 17.05, 20.95), ("voice", 19, 19.3)):
        d = _diff(h, r, "01", part, a, b)
        out.append((f"old {part} down 12 dB", -15 <= d <= -9, f"{d:+.1f} dB"))
    return [*out, _same("new song untouched", h, r, "02", "bass", 17.05, 20.95, 1.5),
            _same("old before", h, r, "01", "bass", 15, 17, 1.5), _same("old back at 21", h, r, "01", "bass", 21.05, 24, 1.5)]


def _scoop(h):
    r = _ref(h, _solo())
    return [_off("singing gone", h, r, "01", "voice", 10, 10.3, 18), _off("instruments gone", h, r, "01", "music", 9.05, 12.95, 18),
            _same("bass stays", h, r, "01", "bass", 9.05, 12.95, 4), _same("hats stay", h, r, "01", "tick", 9, 13, 8),
            _same("instruments back", h, r, "01", "music", 13.05, 15)]


def _no_top(h):
    r = _ref(h, _solo())
    return [_off("hats gone", h, r, "01", "tick", 9, 13, 10), _same("bass stays", h, r, "01", "bass", 9.05, 12.95),
            _same("singing stays", h, r, "01", "voice", 10, 10.3), _same("instruments stay", h, r, "01", "music", 9.05, 12.95),
            _same("hats back", h, r, "01", "tick", 13, 15)]


def _bottom_cut(h):
    r = _ref(h, _solo())
    return [_off("bass filtered off", h, r, "01", "bass", 9.05, 12.95), _off("kick filtered off", h, r, "01", "kick", 9.05, 12.95),
            _same("instruments stay", h, r, "01", "music", 9.05, 12.95, 4), _same("singing stays", h, r, "01", "voice", 10, 10.3),
            _same("hats stay", h, r, "01", "tick", 9, 13), _same("bass back", h, r, "01", "bass", 13.05, 15)]


def _muffled(h):
    r = _ref(h, _solo())
    return [_off("singing gone", h, r, "01", "voice", 10, 10.3), _off("instruments gone", h, r, "01", "music", 9.05, 12.95),
            _off("hats gone", h, r, "01", "tick", 9, 13), _same("bass stays", h, r, "01", "bass", 9.05, 12.95, 4),
            _same("open again", h, r, "01", "music", 13.05, 15)]


def _hall(h):
    tail, later = h.amp(1000, 17, 17.25), h.amp(1000, 18.5, 18.75)
    gaps = [h.amp(1000, 17 + k / 32, 17 + (k + 2) / 32) for k in range(0, 12, 2)]
    return [("the word still hangs after the song has stopped", tail > -55, f"{tail:.0f} dB"),
            ("it dies away", later < tail - 6, f"{later:.0f} dB"),
            ("a smooth tail, no separate repeats", min(gaps) > -65, f"lowest {min(gaps):.0f} dB"),
            ("the song itself has stopped", h.part("01", "bass", 17.5, 18.5) < -40, ""),
            ("dry before the last bar", h.amp(1000, 15.5, 16) < -55, f"{h.amp(1000, 15.5, 16):.0f} dB")]


def _voice_muffled(h):
    r = _ref(h, _solo())
    top = h.amp(2000, 10, 10.3) - r.amp(2000, 10, 10.3)
    third = h.amp(3000, 10, 10.3) - r.amp(3000, 10, 10.3)
    return [("the singing's second overtone is down", top < -10, f"{top:+.1f} dB"), ("the third too", third < -18, f"{third:+.1f} dB"),
            _same("the singing's note stays", h, r, "01", "voice", 10, 10.3, 5),
            _same("hats stay bright", h, r, "01", "tick", 9, 13, 1.5), _same("instruments stay", h, r, "01", "music", 9, 13, 1.5),
            ("clear again after", abs(h.amp(2000, 13, 13.3) - r.amp(2000, 13, 13.3)) < 2, "")]


def _late_drop(h):
    r = _ref(h, base())
    early, mid, end = (_diff(h, r, "01", "bass", a, b) for a, b in ((17.75, 18.25), (18.75, 19.25), (20.8, 21)))
    return [("nearly full a quarter in", early > -5, f"{early:+.1f} dB"), ("still strong half way", -11 < mid < -3, f"{mid:+.1f} dB"),
            ("far down at the end", end < -20, f"{end:+.1f} dB"), _off("gone after 21", h, r, "01", "bass", 21.05, 24, 25),
            _same("new song untouched", h, r, "02", "bass", 17, 21, 1.5)]


def _shaped(s: dict) -> bool:
    return any(len(pt) == 3 for p in _plays(s) for pts in (p.get("moves") or {}).values() for pt in pts)


# ---- master ----------------------------------------------------------------------------------------------------------

_HELD = base(tones=[{"note": "E3", "at": 15, "beats": 32, "level": -6}])
_E3 = 440.0 * 2 ** ((52 - 69) / 12)


def _room_down(h):
    r = _ref(h, _HELD)
    got = [("old bass", _diff(h, r, "01", "bass", 19.05, 20.95)), ("new bass", _diff(h, r, "02", "bass", 19.05, 20.95)),
           ("the held note", h.amp(_E3, 19.05, 20.95) - r.amp(_E3, 19.05, 20.95))]
    return [*((f"{n} down 12 dB", -14 <= d <= -10, f"{d:+.1f} dB") for n, d in got),
            _untouched("as it was before", h, r, 17, 18.98), _untouched("as it was after", h, r, 21.02, 22.5)]


def _squashed(h):
    r = _ref(h, base())
    out = []
    for bar in (9, 19):
        loud = h.db(bar, bar + 0.06) - r.db(bar, bar + 0.06)
        soft = h.db(bar + 0.42, bar + 0.49) - r.db(bar + 0.42, bar + 0.49)
        whole = h.db(bar, bar + 1) - r.db(bar, bar + 1)
        out += [(f"bar {bar} held down", whole < -4, f"{whole:+.1f} dB"),
                (f"bar {bar}: the hits held more than the quiet", loud < soft - 1.5, f"hit {loud:+.1f}, between {soft:+.1f} dB")]
    return out


def _side(h: Heard, hz: float, a: float, b: float) -> float:
    """Left over right, in dB, at ``hz``."""
    return h.amp(hz, a, b, "left") - h.amp(hz, a, b, "right")


def _room_swings(h):
    r = _ref(h, base())
    out = []
    for name, hz in (("old", 82.0), ("new", 98.0)):
        for bar in (19, 20):
            one, two = _side(h, hz, bar + 0.15, bar + 0.35), _side(h, hz, bar + 0.65, bar + 0.85)
            out.append((f"{name} song swings across bar {bar}", abs(one) > 8 and abs(two) > 8 and one * two < 0,
                        f"{one:+.0f} then {two:+.0f} dB"))
    return [*out, _untouched("still before", h, r, 17, 18.98), _untouched("still after", h, r, 21.02, 23)]


# ---- the side-to-side fader ------------------------------------------------------------------------------------------

_CHOPS = [[17 + k / 4, k % 2] for k in range(8)] + [[19, 1]]


def _fader(curve: str | None, points: list) -> dict:
    return base(crossfader=[{"a": "a", "b": "b", "points": points, **({"curve": curve} if curve else {})}])


def _chopped(h):
    r = _ref(h, base())
    out = []
    for k in range(8):
        a, b = 17 + k / 4 + 0.02, 17 + (k + 1) / 4 - 0.02
        on, off = ("01", "02") if k % 2 == 0 else ("02", "01")
        d_on, d_off = _diff(h, r, on, "bass", a, b), _diff(h, r, off, "bass", a, b)
        out.append((f"beat {k + 1}: only song {on}", abs(d_on) < 3 and d_off < -15, f"{d_on:+.0f} / {d_off:+.0f} dB"))
    return [*out, _off("old gone from 19", h, r, "01", "bass", 19.05, 24), _same("new from 19", h, r, "02", "bass", 19.05, 24),
            _same("old alone before 17", h, r, "01", "bass", 15, 16.95)]


def _blended(h):
    r = _ref(h, base())
    at = lambda no, a, b: _diff(h, r, no, "bass", a, b)                                     # noqa: E731
    old, new = at("01", 18.85, 19.15), at("02", 18.85, 19.15)
    q_old, q_new = at("01", 17.85, 18.15), at("02", 17.85, 18.15)
    return [("start: old full, new shut", at("01", 16.5, 17) > -1 and at("02", 17, 17.2) < -15, ""),
            ("half way both about 3 dB down", -6 < old < -1 and -6 < new < -1, f"{old:+.1f} / {new:+.1f} dB"),
            ("a quarter in: old ahead of new", -3 < q_old and -11 < q_new < -6, f"{q_old:+.1f} / {q_new:+.1f} dB"),
            ("end: only new", at("01", 21.05, 24) < -20 and abs(at("02", 21.05, 24)) < 1.5, "")]


# ---- declarations: no sound of their own -----------------------------------------------------------------------------

def _judge(h: Heard, *names: str) -> list:
    """The booth's own judge on the whole render: ``(name, ok, why)``; ok when passed, or set aside as wanted."""
    got = check_score.check_score(h.score, h.songs, engine.render(h.score, h.songs, cache=CACHE), cache=CACHE)
    return [(f"the booth's judge: {c.name}", bool(c.judged and (c.passed or c.advisory)), c.why) for c in got if c.name in names]


_GAP = {"level": [[16, 0], [16, -60], [17, -60], [17, 0]]}


def _silent_bar(h):
    r = _ref(h, base())
    quiet = h.db(16.02, 16.98)
    return [("bar 16 is silent", quiet < -50, f"{quiet:.0f} dB"), _untouched("bar 15 as it was", h, r, 15, 15.98),
            _untouched("bar 17 as it was", h, r, 17.02, 19), *_judge(h, "hole", "level_jump")]


def _wall(h):
    r = _ref(h, base())
    return [_same("old bass runs to 21", h, r, "01", "bass", 17.05, 20.95), _same("new bass runs to 21", h, r, "02", "bass", 17.05, 20.95),
            _off("old bass out from 21", h, r, "01", "bass", 21.05, 24), _same("new bass stays", h, r, "02", "bass", 21.05, 24),
            *_judge(h, "two_basses")]


_WALL_MOVE = {"low": [[21, 0], [21, -60]]}


def _wall_score(what: str | None) -> dict:
    s = with_play("a", moves=_WALL_MOVE)
    if what:
        s["meant"] = [{"what": what, "from": 17, "to": 21, "why": "a wall of bass before the swap"}]
    return s


# ---- held notes and thrown pieces ------------------------------------------------------------------------------------

def _note(h):
    inside, first = h.amp(_E3, 17.6, 20.4), h.amp(_E3, 17, 17.1)
    before, after = h.amp(_E3, 14, 17), h.amp(_E3, 21.02, 24)
    return [("an E3 sounds from 17 to 21", inside > -35, f"{inside:.0f} dB"), ("soft start", first < inside - 8, f"{first:.0f} dB"),
            ("not before", before < inside - 30, f"{before:.0f} dB"), ("not after", after < inside - 30, f"{after:.0f} dB"),
            ("in both halves", min(h.amp(_E3, 17.6, 18.5), h.amp(_E3, 19.5, 20.4)) > inside - 3, ""),
            _same("songs carry on", h, _ref(h, base()), "01", "bass", 17, 21, 1.5)]


def _shot(**fields) -> dict:
    return {"song": "02", "part": "voice", "from": 1, "beats": 1, "at": [9], **fields}


def _thrown(h):
    r = _ref(h, _solo())
    hits = [h.amp(1400, k, k + 0.2) for k in (9, 11)]
    others = [h.amp(1400, k, k + 0.2) for k in (8, 10, 12)]
    return [("the word lands on 9 and 11", min(hits) > -30, " / ".join(f"{v:.0f}" for v in hits)),
            ("nowhere else", max(others) < min(hits) - 25, " / ".join(f"{v:.0f}" for v in others)),
            ("only the singing: no bass of that song", h.part("02", "bass", 9, 9.25) < -40, f"{h.part('02', 'bass', 9, 9.25):.0f} dB"),
            _same("old song carries on", h, r, "01", "bass", 9, 12, 1.5)]


_STEPS = (0, 3, 5, 7)


def _tune(h):
    out = []
    for k, step in enumerate(_STEPS):
        a, want = 9.5 + k, 1400 * 2 ** (step / 12)
        hz = h.peak_hz(1300, 2300, a + 0.02, a + 0.22)
        level = h.amp(hz, a + 0.02, a + 0.22)
        out.append((f"hit {k + 1} is {step} semitones up", abs(1200 * np.log2(hz / want)) < 40 and level > -32,
                    f"{hz:.0f} Hz, {level:.0f} dB"))
    return out


def _stretched(h):
    one, two = h.amp(1150, 9, 9.2), h.amp(1150, 10.02, 10.18)
    late = h.amp(1150, 10.3, 10.45)
    return [("first word on bar 9", one > -30, f"{one:.0f} dB"), ("second word on the 1 of bar 10", two > -30, f"{two:.0f} dB"),
            ("not late", late < two - 15, f"{late:.0f} dB"), ("its pitch is kept", abs(h.peak_hz(1080, 1350, 9, 9.2) - 1150) < 15, ""),
            ("only the singing", h.part("03", "bass", 9, 11) < -40, "")]


def _phone(h):
    low, top = h.amp(1400, 9.5, 9.7), h.amp(2800, 9.5, 9.7)
    repeats = [h.amp(2800, 9.5 + k * 0.1875 + 0.01, 9.5 + k * 0.1875 + 0.12) for k in (2, 3, 4)]
    return [("thin: the bottom of the word is gone", low < top - 3 and top > -35, f"{low:.0f} against {top:.0f} dB"),
            ("it repeats after the word, every three quarters of a beat", min(repeats[:2]) > -50,
             " / ".join(f"{v:.0f}" for v in repeats)),
            ("the repeats die away", repeats[2] < top - 6 and h.amp(2800, 11.5, 11.7) < repeats[0] - 6, ""),
            _same("old song carries on", h, _ref(h, base()), "01", "bass", 9, 11, 1.5)]


# ---- colour ----------------------------------------------------------------------------------------------------------

def _colour(kind: str, amount: float = 1.0, at: float = 9, **more) -> dict:
    return {"kind": kind, "at": at, "beats": 16, "amount": amount, **more}


def _coloured(kind: str, amount: float = 1.0, **more) -> dict:
    return _solo(colour=[_colour(kind, amount, **more)])


def _uses(kind: str) -> Callable:
    def used(s: dict) -> bool:
        owners = [*_plays(s), s.get("master") or {}]
        return any(c.get("kind") == kind for o in owners for c in o.get("colour", [])) or _fx(s, f"colour.{kind}")

    return used


def _only_there(h: Heard, r: Heard) -> list:
    inside = _change(h, r, 9, 13)
    return [("changed in bars 9 to 12", inside > -18, f"difference {inside:.0f} dB"),
            _untouched("as it was before", h, r, 6, 8.98), _untouched("as it was after", h, r, 13.02, 16)]


def _word(h: Heard, r: Heard, hz: float, bar: float) -> float:
    """What the effect does to ``hz`` at the very start of a bar."""
    return h.amp(hz, bar + 0.005, bar + 0.045) - r.amp(hz, bar + 0.005, bar + 0.045)


def _sweeps(h: Heard, r: Heard) -> tuple[list, list]:
    """What the effect does to an instrument note, each eighth of a bar, over the two sweeps."""
    one, two = ([h.amp(659.0, a + k / 8, a + (k + 1) / 8) - r.amp(659.0, a + k / 8, a + (k + 1) / 8) for k in range(16)]
                for a in (9, 11))
    return one, two


def _swept(h: Heard, r: Heard) -> list:
    one, two = _sweeps(h, r)
    apart, swing = float(np.median(np.abs(np.subtract(one, two)))), max(one) - min(one)
    return [("it moves", swing > 5, f"{swing:.0f} dB"), ("the same again after two bars", apart < 1.5, f"{apart:.1f} dB"),
            ("both sides alike", float(np.abs(h.stereo[:, 0] - h.stereo[:, 1]).max()) < 1e-3, "")]


def _jet(h):
    r = _ref(h, _solo())
    dips = [_word(h, r, 1000, k) for k in (9, 11)]
    return [*_only_there(h, r), *_swept(h, r),
            ("each sweep starts with the word's note all but cancelled (a copy half a millisecond late)", max(dips) < -13,
             " / ".join(f"{v:+.0f}" for v in dips))]


def _swirl(h):
    r = _ref(h, _solo())
    dips = [_word(h, r, 1000, k) for k in (9, 11)]
    return [*_only_there(h, r), *_swept(h, r),
            ("softer: the word's note is thinned, not cancelled, as each sweep starts", -13 < min(dips) and max(dips) < -4,
             " / ".join(f"{v:+.0f}" for v in dips))]


def _walks(h):
    r = _ref(h, _solo())
    sides = [_side(h, 82.0, 9 + k / 2 + 0.15, 9 + k / 2 + 0.35) for k in range(8)]
    want = [abs(v) > 10 for v in sides[::2]] + [abs(v) > 10 for v in sides[1::2]]
    turn = all(sides[k] * sides[k + 1] < 0 for k in range(0, 8, 2))
    return [*_only_there(h, r), ("one side then the other, once a bar", all(want) and turn, " ".join(f"{v:+.0f}" for v in sides))]


def _held(h: Heard, a: float, b: float) -> float:
    """Share of samples that are the very same as the one before."""
    x = h.cut(a, b)
    return float(np.mean(np.diff(x) == 0))


def _crushed(h):
    r = _ref(h, _solo())
    inside, outside = _held(h, 9.1, 12.9), _held(h, 5, 8.9)
    grit = h.band(8000, 16000, 9.05, 12.95) - r.band(8000, 16000, 9.05, 12.95)
    return [*_only_there(h, r), ("the sound goes in steps, as at a low sample rate", inside > 0.8 and outside < 0.2,
                                 f"{inside:.2f} held"), ("new grit up top", grit > 12, f"{grit:+.0f} dB")]


def _overdriven(h):
    r = _ref(h, _solo())
    x = h.cut(9.05, 12.95)
    flat = float(np.mean(np.abs(x) > 0.85 * np.abs(x).max()))
    louder = h.db(9, 13) - r.db(9, 13)
    return [*_only_there(h, r), ("the peaks are flattened hard", flat > 0.2, f"{flat:.2f} of the time at the ceiling"),
            ("thicker and louder", louder > 2, f"{louder:+.1f} dB"), ("smooth, not stepped", _held(h, 9.1, 12.9) < 0.3, "")]


def _swing(amount: float, at: float = 9) -> dict:
    return _colour("autopan", amount, at, every=4)


_SWINGING = _solo(colour=[_swing(0.4)])


def _widened(h):
    r = _ref(h, _SWINGING)
    near = [abs(_side(h, 82.0, 9 + k / 2 + 0.15, 9 + k / 2 + 0.35)) for k in range(4)]
    wide = [abs(_side(h, 82.0, 11 + k / 2 + 0.15, 11 + k / 2 + 0.35)) for k in range(4)]
    return [("bars 9 and 10 swing as before", all(2 < v < 6 for v in near), " ".join(f"{v:.0f}" for v in near)),
            ("bars 11 and 12 swing about twice as wide", all(8 < v < 12 for v in wide), " ".join(f"{v:.0f}" for v in wide)),
            _untouched("untouched before 11", h, r, 9, 10.98), _untouched("untouched after", h, r, 13.02, 16)]


def _colour_task(kind: str, text: str, check, amount: float = 1.0, wrong: dict | None = None, **more) -> Task:
    return Task(id=f"colour-{kind}", control=f"colour.{kind}", text=text, start=_solo(), used=_uses(kind), check=check,
                solution=_coloured(kind, amount, **more), wrong=wrong or _coloured(kind, amount, **more))


TASKS = [
    Task(id="voice-out", control="moves.voice", start=_solo(),
         text="Take the singing off the song from the 1 of mix bar 9 to the 1 of bar 13, the whole band carrying on; then "
              "the singer comes back.",
         solution=_solo(moves=_span("voice", -60)), wrong=_solo(moves=_span("music", -60)),
         used=lambda s: _moved(s, "voice"), check=_voice_out),
    Task(id="instruments-out", control="moves.music", start=_solo(),
         text="From the 1 of bar 9 to the 1 of bar 13 drop the instruments: just drums, bass and the singer. Then bring "
              "them back.",
         solution=_solo(moves=_span("music", -60)), wrong=_solo(moves=_span("beat", -60)),
         used=lambda s: _moved(s, "music"), check=_music_out),
    Task(id="acapella", control="moves.beat", start=_solo(),
         text="Give me an acapella from the 1 of bar 9 to the 1 of bar 13: the singing on its own, no drums, no bass, no "
              "instruments. Everything back on 13.",
         solution=_solo(moves=_span("beat", -60)), wrong=_solo(moves=_span("music", -60)),
         used=lambda s: _moved(s, "beat"), check=_acapella),
    Task(id="old-song-back", control="moves.level",
         text="From the 1 of bar 17 to the 1 of bar 21 sit the whole of the old song (a) 12 dB back, the new one (b) left "
              "where it is. At 21 the old one comes up again.",
         solution=with_play("a", moves=_span("level", -12, 17, 21)), wrong=with_play("a", moves=_span("level", -6, 17, 21)),
         used=lambda s: _moved(s, "level"), check=_old_down),
    Task(id="scoop", control="moves.mid", start=_solo(),
         text="On the channel's three-band EQ turn the middle knob all the way off from bar 9 to the 1 of bar 13, bottom "
              "and top left alone. Back to normal at 13.",
         solution=_solo(moves=_span("mid", -60)), wrong=_solo(moves=_span("music", -60)),
         used=lambda s: _moved(s, "mid"), check=_scoop),
    Task(id="top-off", control="moves.high", start=_solo(),
         text="Turn the treble knob on the channel EQ fully off from bar 9 to the 1 of bar 13 so the hats go; bass, singing "
              "and instruments stay. Back at 13.",
         solution=_solo(moves=_span("high", -60)), wrong=_solo(moves=_span("mid", -60)),
         used=lambda s: _moved(s, "high"), check=_no_top),
    Task(id="thin-out", control="moves.hp", start=_solo(),
         text="Using the filter, not the EQ: from the 1 of bar 9 to the 1 of bar 13 cut away everything under about 250 Hz, "
              "so the song goes thin. Full again on 13.",
         solution=_solo(moves={"hp": [[9, 20], [9, 250], [13, 250], [13, 20]]}),
         wrong=_solo(moves={"hp": [[9, 20], [9, 60], [13, 60], [13, 20]]}),
         used=lambda s: _moved(s, "hp"), check=_bottom_cut),
    Task(id="next-door", control="moves.lp", start=_solo(),
         text="Make it sound like the party next door from bar 9 to the 1 of bar 13: with the filter, let through only what "
              "is under about 180 Hz. Open again on 13.",
         solution=_solo(moves={"lp": [[9, 20000], [9, 180], [13, 180], [13, 20000]]}),
         wrong=_solo(moves={"lp": [[9, 20000], [9, 8000], [13, 8000], [13, 20000]]}),
         used=lambda s: _moved(s, "lp"), check=_muffled),
    Task(id="last-word-hall", control="moves.reverb", start=_ringout(),
         text="The song stops at the end of bar 16. Throw its last word, the one in bar 16, into a big hall so it hangs on "
              "and fades after the song has gone. A smooth wash, not separate repeats, and nothing on it before bar 16.",
         solution=_ringout(reverb_size=0.95, reverb_damping=0.1, moves={"reverb": [[16, -60], [16, 3], [17, 3]]}),
         wrong=_ringout(echo_beats=2, echo_feedback=0.6, moves={"echo": [[16, -60], [16, -3], [17, -3]]}),
         used=lambda s: _moved(s, "reverb", "voice.reverb") or _fx(s, "reverb"), check=_hall),      # the voice's own send counts
    Task(id="muffled-singer", control="moves.part.control", start=_solo(),
         text="From the 1 of bar 9 to the 1 of bar 13 make only the singer sound muffled, cut off above roughly 1300 Hz. "
              "The hats and the instruments stay as bright as they were.",
         solution=_solo(moves={"voice.lp": [[9, 20000], [9, 1300], [13, 1300], [13, 20000]]}),
         wrong=_solo(moves={"lp": [[9, 20000], [9, 1300], [13, 1300], [13, 20000]]}),
         used=lambda s: any("." in c for p in _plays(s) for c in (p.get("moves") or {})) or any(
             "part" in f for p in _plays(s) for f in p.get("fx", [])), check=_voice_muffled),
    Task(id="late-drop", control="moves.shapes",
         text="Take the old song (a) out between the 1 of bar 17 and the 1 of bar 21, but hang on to it: barely down a "
              "quarter of the way, only about 7 dB down half way, and then let it fall away fast to 30 dB down by 21, and "
              "gone after that. Draw it as one bending curve, not a straight line.",
         solution=with_play("a", moves={"level": [[17, 0, "slow"], [21, -30], [21, -60]]}),
         wrong=with_play("a", moves={"level": [[17, 0], [21, -30], [21, -60]]}),
         used=_shaped, check=_late_drop),
    Task(id="room-down", control="master.moves", start=_HELD,
         text="For bars 19 and 20 pull the whole room down 12 dB, everything that comes out of the speakers, both songs and "
              "the note I am holding, then straight back on 21.",
         solution={**_HELD, "master": {"moves": _span("level", -12, 19, 21)}},
         wrong={**with_play("b", with_play("a", _HELD, moves=_span("level", -12, 19, 21)), moves=_span("level", -12, 19, 21))},
         used=lambda s: bool((s.get("master") or {}).get("moves")), check=_room_down),
    Task(id="glue", control="master.compressor",
         text="Glue the whole mix from start to end: squash everything over -24 dB at 4 to 1, quick to grab (5 ms), letting "
              "go in 100 ms, no make-up gain.",
         solution=base(master={"compressor": {"threshold_db": -24, "ratio": 4, "attack_ms": 5, "release_ms": 100}}),
         wrong=base(master={"moves": {"level": [[1, -8]]}}),
         used=lambda s: "compressor" in (s.get("master") or {}) or any(
             "compress" in str(f.get("kind", "")) for f in (s.get("master") or {}).get("fx", [])), check=_squashed),
    Task(id="room-swings", control="master.colour",
         text="For bars 19 and 20 send the whole mix, both songs together, walking from one speaker to the other and back, "
              "as far as it goes, one round trip a bar. Still in the middle either side of that.",
         solution=base(master={"colour": [{"kind": "autopan", "at": 19, "beats": 8, "amount": 1, "every": 4}]}),
         wrong=with_play("a", colour=[{"kind": "autopan", "at": 19, "beats": 8, "amount": 1, "every": 4}]),
         used=lambda s: bool((s.get("master") or {}).get("colour") or (s.get("master") or {}).get("fx")), check=_room_swings),
    Task(id="fader-chops", control="crossfader.cut",
         text="With the side-to-side fader on the mixer, chop between the two songs hard, one beat each, for bars 17 and 18: "
              "old (a) on the first beat, new (b) on the second, and so on. From 19 stay on the new one.",
         solution=_fader("cut", _CHOPS), wrong=_fader("blend", _CHOPS),
         used=lambda s: any(x.get("curve", "cut") == "cut" for x in s.get("crossfader", [])), check=_chopped),
    Task(id="fader-ride", control="crossfader.blend",
         text="Ride the side-to-side fader smoothly from the old song (a) to the new one (b), leaving on the 1 of bar 17 and "
              "arriving on the 1 of bar 21, at an even speed and without the middle dipping in loudness.",
         solution=_fader("blend", [[17, 0], [21, 1]]), wrong=_fader(None, [[17, 0], [19, 0.5], [21, 1]]),
         used=lambda s: any(x.get("curve") == "blend" for x in s.get("crossfader", [])), check=_blended),
    Task(id="silent-bar", control="stops",
         text="Kill everything dead for the whole of bar 16, then slam back in on 17. It is on purpose, so write it down as "
              "a deliberate break in the sound and the booth does not report a hole.",
         solution=with_play("a", moves=_GAP) | {"stops": [[16, 17]]},
         wrong=with_play("a", moves=_GAP) | {"stops": [[14, 15]]},
         used=lambda s: bool(s.get("stops")), check=_silent_bar),
    Task(id="bass-wall", control="meant",
         text="I want a wall of bass: let both songs' basses run together from bar 17 to the 1 of bar 21, then take the old "
              "one's (a) out. Tell the booth the double bass there is deliberate, with the reason.",
         solution=_wall_score("basses"), wrong=_wall_score("voices"),
         used=lambda s: any(m.get("what") == "basses" for m in s.get("meant", [])), check=_wall),
    Task(id="held-note", control="tones",
         text="Hold a note of your own under the mix, the E below middle C (E3), from the 1 of bar 17 for four bars, "
              "6 dB back, swelling in and dying away over two beats.",
         solution=base(tones=[{"note": "E3", "at": 17, "beats": 16, "level": -6, "fade_beats": 2}]),
         wrong=base(tones=[{"note": "D3", "at": 17, "beats": 16, "level": -6, "fade_beats": 2}]),
         used=lambda s: bool(s.get("tones")), check=_note),
    Task(id="throw-word", control="shots", start=_solo(),
         text="Stab the first word of song 02, the singing only, one beat of it, on top of the old song on the 1 of bar 9 "
              "and again on the 1 of bar 11. Do not bring the rest of song 02 in.",
         solution={**_solo(), "shots": [_shot(at=[9, 11])]}, wrong={**_solo(), "shots": [_shot(part="mix", at=[9, 11])]},
         used=lambda s: bool(s.get("shots")), check=_thrown),
    Task(id="word-tune", control="shots.key",
         text="Play me a little tune with song 02's first word (singing only, one beat): on the third beat of bars 9, 10, 11 "
              "and 12, first as sung, then 3 semitones up, then 5, then 7.",
         solution=base(shots=[_shot(at=[9.5, 10.5, 11.5, 12.5], key=list(_STEPS))]),
         wrong=base(shots=[_shot(at=[9.5, 10.5, 11.5, 12.5])]),
         used=lambda s: any(x.get("key") for x in s.get("shots", [])), check=_tune),
    Task(id="fit-phrase", control="shots.time",
         text="Drop the first two bars of song 03's singing, just the singing, over the mix on the 1 of bar 9. It is a slower "
              "song, so fit the phrase to our tempo: its second word has to land on the 1 of bar 10, at its own pitch.",
         solution=base(shots=[_shot(song="03", beats=8, time="mix")]), wrong=base(shots=[_shot(song="03", beats=8)]),
         used=lambda s: any(x.get("time") == "mix" for x in s.get("shots", [])), check=_stretched),
    Task(id="phone-word", control="shots.filter_echo",
         text="Fire song 02's first word (singing only, one beat) on the third beat of bar 9, thin as if down a phone line "
              "with nothing under 2000 Hz, and let it bounce, a repeat every three quarters of a beat, dying away.",
         solution=base(shots=[_shot(at=[9.5], hp=2000, echo=0, echo_beats=0.75, echo_feedback=0.6)]),
         wrong=base(shots=[_shot(at=[9.5], hp=2000)]),
         used=lambda s: any(("echo" in x or x.get("fx")) and ("hp" in x or x.get("fx")) for x in s.get("shots", [])),
         check=_phone),
    _colour_task("flanger", "Put that jet-plane whoosh on the song for bars 9 to 12, as strong as it goes, one sweep every "
                            "two bars, starting on the 1 of 9.", _jet, every=8, wrong=_coloured("phaser", every=8)),
    _colour_task("phaser", "I want the gentler swirl, the one made with phase shifting rather than the jet plane, on bars 9 "
                           "to 12, full strength, one sweep every two bars from the 1 of 9.", _swirl, every=8,
                 wrong=_coloured("flanger", every=8)),
    _colour_task("autopan", "For bars 9 to 12 make the song walk from one speaker to the other and back, all the way, one "
                            "round trip every bar.", _walks, every=4, wrong=_coloured("autopan", every=16)),
    _colour_task("bitcrusher", "Crush bars 9 to 12 down to an old 8-bit machine, as crushed as it gets.", _crushed,
                 wrong=_coloured("distortion")),
    _colour_task("distortion", "Overdrive bars 9 to 12, flat out, gritty and fat like a blown amp, no digital stepping.",
                 _overdriven, wrong=_coloured("bitcrusher")),
    Task(id="colour-width", control="colour.width", start=_SWINGING,
         text="The song is already swaying gently between the speakers in bars 9 to 12. For bars 11 and 12 only, spread "
              "the two sides twice as far apart, so the sway is that much bigger.",
         solution=_solo(colour=[_swing(0.4), {"kind": "width", "at": 11, "beats": 8, "amount": 1}]),
         wrong=_solo(colour=[_swing(0.4), {"kind": "width", "at": 11, "beats": 8, "amount": 0.25}]),
         used=_uses("width"), check=_widened),
]
