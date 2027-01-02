"""How loud the remix is (DJAI-683). The loudness a score asks is that of its loudest 8 bars, and each section stands under
that. **Loudness gives way, not the hits.**

A mix squeezed whole into a limiter loses the lift between its sections (on one real song 3 dB set before the master came out
as 0.3 dB). So each section's level is set before the master, the master is run, what comes out is measured again, and the
levels and the gain are put right, ``ROUNDS`` times at most.

A section's level, in dB under the loudest 8 bars: the ``level`` the score names for it; else ``SECTION_DB`` of its kind, and
on top of that what the score's own ``level`` moves write there, so a move is heard as written (a move in the loudest
kind of section is counted from the other moves there, and no section is asked over the loudest). A build that names no
``level`` counts from the next drop instead, never from the loudest: ``BUILD_UNDER_DB`` under that drop as it lands, so a
build before a weaker drop does not stand as loud as its own (``SECTION_DB["build"]`` when no drop follows). ``SECTION_DB``
is our judgement, started from measures of one human remix; the figures of many releases are to take its place
(``producer/standards.toml``, not there yet).

The gain into the limiter stops, and the mix stays under the asked loudness, before the limiter takes more than
``MOST_LIMITING_DB``, before a drop falls under ``DROP_PEAK_OVER_AVERAGE_DB`` (or 1 dB under what it had) or under
``LEAST_ATTACK_DB`` of attack (or under what it had, where that is less), and before a quiet section has both lost more than
``MOST_FLATTENED_DB`` of peak over average and fallen under ``QUIET_LEAST_DB`` of it. What a drop's attack loses is reported,
and warned of over ``MOST_ATTACK_LOST_DB``. The clipper's depth is the score's or the style's and is never changed here; what it takes by itself is
said, not made up for.

Limits: one level a section; a section cut by a ``silence`` is measured over what sounds; attack is the gate's reading, the
level of 10 ms from a kick over the 10 ms before it, not how a hit feels.
"""
from __future__ import annotations

from collections.abc import Callable

import numpy as np

from ..mastering import HOP_S, hop_energy, integrated_lufs
from . import limits
from .devices_base import spread
from .devices_master import attack_db, forget, kicks_of
from .render_parts import Clock

SECTION_DB = {"drop": 0.0, "chorus": -2.0, "pre": -2.5, "build": -2.5, "verse": -2.5, "bridge": -3.0, "intro": -4.0, "outro": -4.0,
              "break": -4.0}
WINDOW_BARS = 8
SAME_DB = 1.0                   # a section of the highest kind may sit this far under the loudest: a second drop may be bigger
MOST_CUT_DB, MOST_LIFT_DB = 9.0, 6.0
MOST_LIMITING_DB = 5.0
IDLE_DB = 0.1                   # a limiter taking less than this is not what takes anything
ROUNDS = 6
NEAR_DB = 0.4                   # the rounds stop here
QUIET = ("verse", "pre", "bridge", "break")
MOST_FLATTENED_DB = 1.0         # of peak over average a quiet section may lose, whatever it keeps
QUIET_LEAST_DB = 11.0           # a quiet section keeping this much may lose more: the lower quarter of seven released remixes'
                                # quiet blocks (2.5 to 9 dB under the loudest), read by _peak_over_average over 8 bars: 33 blocks,
                                # median 11.9, lower quarter 10.9, 5 % point 9.8 (50 loud blocks: median 9.3, 5 % point 8.7)
DROP_PEAK_OVER_AVERAGE_DB = limits.of("peak_over_average", "low")
BUILD_UNDER_DB = limits.of("drop_over_build", "low")   # a build under the drop it leads into: what the tools aim at
MOST_ATTACK_LOST_DB = 3.0       # warned of, no longer a limit
LEAST_ATTACK_DB = limits.of("attack", "low")           # of a drop in the finished mix, as the gate reads it
SPARE_DB = 0.25                 # what the limiter may still add where the clipper and glue alone are past a limit
REACHED_DB = 0.5
RAMP_S = 0.02                   # a level changes over this long before the section's first beat


def _loudest(energy: np.ndarray, a: int, b: int, bar: float) -> float | None:
    """The loudest ``WINDOW_BARS`` inside hops [a, b), a bar apart; the whole stretch when it is shorter."""
    b, width = min(b, len(energy)), int(round(WINDOW_BARS * bar))
    if b - a <= width:
        return integrated_lufs(energy[a:b])
    starts = [a + int(round(k * bar)) for k in range(int((b - a - width) / bar) + 1)] + [b - width]
    return max((v for s in starts if (v := integrated_lufs(energy[s:s + width])) is not None), default=None)


def measure(x: np.ndarray, rate: int, bpm: float, sections: list = ()) -> tuple[float | None, list]:
    """``(the loudest 8 bars of x, the same inside each of the score's sections)`` in LUFS; None where nothing sounds."""
    energy = hop_energy(np.asarray(x, np.float32), rate)
    bar = 240.0 / bpm / HOP_S
    spans = [(int(round((s["from"] - 1) * bar)), int(round((s["to"] - 1) * bar))) for s in sections]
    return _loudest(energy, 0, len(energy), bar), [_loudest(energy, a, b, bar) for a, b in spans]


def _levelled(mix: np.ndarray, clock: Clock, sections: list, gains: list) -> np.ndarray:
    """``mix`` with each section at its gain."""
    if not any(abs(g) > 1e-3 for g in gains):
        return mix
    db = np.zeros(len(mix), np.float32)
    ramp = int(RAMP_S * clock.rate)
    for k, (s, g) in enumerate(zip(sections, gains)):
        a = clock.frame(float(s["from"]))
        db[a:clock.frame(float(s["to"]))] = g
        if k:
            n = min(ramp, a)
            db[a - n:a] = np.linspace(gains[k - 1], g, n, dtype=np.float32)
    return mix * np.power(10.0, db / 20, dtype=np.float32)[:, None]


def _peak_over_average(x: np.ndarray, clock: Clock, section: dict) -> float | None:
    """dB of a bar's highest sample over its mean power, the middle one of the section's bars: one stray hit does not speak
    for a section. None where nothing sounds."""
    found = []
    for bar in np.arange(float(section["from"]), float(section["to"])):
        part = x[clock.frame(bar):clock.frame(min(bar + 1, float(section["to"])))]
        power = float(np.mean(np.square(part, dtype=np.float32), dtype=np.float64)) if len(part) else 0.0
        if power > 1e-9:
            found.append(20 * np.log10(float(np.abs(part).max())) - 10 * np.log10(power))
    return round(float(np.median(found)), 2) if found else None


def _attack(x: np.ndarray, clock: Clock, section: dict) -> float | None:
    """The gate's attack of a section: its kicks on the beats, 10 ms from each over the 10 ms before (``attack_db``)."""
    part = x[clock.frame(float(section["from"])):clock.frame(float(section["to"]))]
    beat = 60.0 / clock.bpm * clock.rate
    at = kicks_of(part, clock.rate)
    return attack_db(part, at[np.abs((at + beat / 2) % beat - beat / 2) < 0.07 * clock.rate], clock.rate)


def _least_attack(had: float) -> float:
    """The floor for a drop that went into the master with ``had`` dB of attack."""
    return min(LEAST_ATTACK_DB, had)            # what came in under the floor loses nothing more


def _quiet_spare(before: float, after: float) -> float:
    """dB a quiet section may still lose, having gone into the master with ``before`` dB of peak over average."""
    return max(MOST_FLATTENED_DB - (before - after), after - QUIET_LEAST_DB)


class _Before:
    """What the sections of the part going into the master are: read once for each part, however often the loop asks."""

    def __init__(self):
        self.part, self.got = None, {}

    def now(self, x: np.ndarray) -> None:
        """``x`` is the part going in from here on; what was read of another one is dropped."""
        if x is not self.part:
            self.part, self.got = x, {}

    def of(self, read: Callable, x: np.ndarray, clock: Clock, section: dict):
        key = (read, float(section["from"]), float(section["to"]))
        if key not in self.got:
            self.got[key] = read(x, clock, section)
        return self.got[key]


def _spare(x: np.ndarray, out: np.ndarray, clock: Clock, sections: list, before_: _Before | None = None) -> dict:
    """dB each limit of the sections still has to spare between ``x`` and ``out``, the tightest section's; under 0: past it."""
    known = before_ or _Before()
    known.now(x)                                        # before the sections go side by side

    def one(s: dict) -> list[tuple[str, float]]:
        if s["kind"] not in QUIET and s["kind"] != "drop":
            return []
        before, after = known.of(_peak_over_average, x, clock, s), _peak_over_average(out, clock, s)
        if before is None or after is None:
            return []
        if s["kind"] in QUIET:
            return [("a quiet section", _quiet_spare(before, after))]
        got = [("peak over average", after - min(DROP_PEAK_OVER_AVERAGE_DB, before - MOST_FLATTENED_DB))]
        if (had := known.of(_attack, x, clock, s)) is not None and (has := _attack(out, clock, s)) is not None:
            got.append(("the attack floor", has - _least_attack(had)))
        return got

    spare = {"peak over average": 99.0, "the attack floor": 99.0, "a quiet section": 99.0}
    for found in spread(one, sections):
        for name, db in found:
            spare[name] = min(spare[name], db)
    return spare


def _taken(x: np.ndarray, out: np.ndarray, clock: Clock, sections: list, before_: _Before | None = None) -> float:
    """dB by which the worst section has lost more than it may between ``x`` and ``out`` (under 0: that much is to spare)."""
    return -min(_spare(x, out, clock, sections, before_).values())


def under(sections: list) -> list[float]:
    """dB each section is to lie under the loudest 8 bars, before what the score's moves write."""
    table = [SECTION_DB[s["kind"]] for s in sections]
    return [float(s["level"]) if "level" in s else t - max(table) for s, t in zip(sections, table)]


def _off(at: float, asked: float) -> float:
    """dB a section needs, ``at`` being where it lies against the loudest 8 bars."""
    if asked == 0:
        return max(-SAME_DB - at, 0.0)
    return asked - at


def _targets(sections: list, rel: list, written: list) -> list:
    """dB each section is to lie under the loudest 8 bars: its place, and on it what the score's moves write. A move in a
    section of the highest kind is counted against the other moves there, not against itself: the loudest cannot be asked to
    lie under the loudest."""
    own = [w for s, r, w in zip(sections, rel, written) if r == 0 and "level" not in s]
    at = max(own, default=0.0)
    return [r if "level" in s else min(r + w - (at if r == 0 else 0.0), 0.0) for s, r, w in zip(sections, rel, written)]


def _into(sections: list) -> list:
    """For each section, the drop it is a build into (the next one; None where it names its own level or none follows)."""
    return [next((j for j in range(k + 1, len(sections)) if sections[j]["kind"] == "drop"), None)
            if s["kind"] == "build" and "level" not in s else None for k, s in enumerate(sections)]


def _aimed(target: list, into: list, written: list, parts: list, top: float, moved: list | None = None) -> list:
    """``target`` with each build counted from its drop: where the drop lies in ``parts``, and the dB it is ``moved`` by."""
    return [t if j is None or parts[j] is None else parts[j] - top + (moved[j] if moved else 0.0) - BUILD_UNDER_DB + w
            for t, j, w in zip(target, into, written)]


def _master(mix: np.ndarray, clock: Clock, sections: list, asked: float, run: Callable, written: list, hits: list,
           clip_db: float) -> tuple[np.ndarray, dict, list, np.ndarray]:
    """``(the mastered mix, its report, warnings, the mix as it went into the master)``. ``run(x, **settings)`` gives
    ``(mastered, the chain's report)``; ``asked``: LUFS of the loudest 8 bars; ``written``: dB the score's level moves write
    in each section; ``hits``: the frames of the kick's and snare's hits (the gate's reading finds the kicks itself);
    ``clip_db``: the clipper's depth, for what is said."""
    rel = under(sections)
    target = _targets(sections, rel, written)
    top, parts = measure(mix, clock.rate, clock.bpm, sections)
    if top is None:
        out, told = run(mix)
        return out, told, [], mix
    limit = (-MOST_CUT_DB, MOST_LIFT_DB)

    def offs(parts: list, aim: list, top: float) -> list:
        return [0.0 if p is None else _off(p - top, t) for p, t in zip(parts, aim)]

    def wanted(parts: list, top: float, gains: list) -> list:
        """dB each section needs: the drops first, since a build's place is counted from where its drop will be."""
        first = offs(parts, target, top)
        by = [float(np.clip(g + d, *limit)) - g for g, d in zip(gains, first)]
        return offs(parts, _aimed(target, into, written, parts, top, by), top)

    into = _into(sections)
    gains = [float(np.clip(d, *limit)) for d in wanted(parts, top, [0.0] * len(sections))]
    y = _levelled(mix, clock, sections, gains)
    gain = asked - (top if y is mix else measure(y, clock.rate, clock.bpm)[0])
    alone = None                # what the master takes without its limiter: the clipper and the glue
    known = _Before()           # the sections of ``y`` as it went in
    held = False                # by the sections, not by the limiter's cap

    def over(y: np.ndarray, out: np.ndarray, limiting: float) -> float:
        nonlocal alone
        if limiting <= IDLE_DB or (worst := _taken(y, out, clock, sections, known)) <= 0:
            return -1.0
        if alone is None:
            alone = max(_taken(y, run(y, fixed_gain_db=-30.0)[0], clock, sections, known), 0.0)
        return worst - alone - (SPARE_DB if alone > 0.1 else 0.0)

    bore, broke, before, lost_before = None, None, None, None
    for round_ in range(1, ROUNDS + 1):
        gain = float(np.clip(gain, -39.0, 60.0))
        out, told = run(y, fixed_gain_db=gain)
        got, parts = measure(out, clock.rate, clock.bpm, sections)
        if got is None:
            break
        limiting = float(told.get("max_limiting_db", 0.0))
        short = asked - got
        off = wanted(parts, got, gains)
        moved = [float(np.clip(g + d, *limit)) for g, d in zip(gains, off)]
        shifted = any(abs(m - g) > NEAR_DB for m, g in zip(moved, gains))
        too_much = over(y, out, limiting)
        if shifted:                     # other levels: what they bear is not known yet
            bore, broke = None, None
        elif too_much > 0.05:
            broke = gain if broke is None else min(broke, gain)
        else:
            bore = gain if bore is None else max(bore, gain)
        # past the limiter a dB in is less than a dB out: how much less is read from the last two rounds
        slope = 1.0 if before is None or abs(gain - before[0]) < 0.2 else float(np.clip((got - before[1]) / (gain - before[0]), 0.35, 1.0))
        before = (gain, got)
        nxt = gain + min(short / slope, MOST_LIMITING_DB - limiting)
        if too_much > 0.05:
            # a dB of gain gives back less than a dB of what is lost: how much is read from the last two rounds
            give = 1.0
            if lost_before is not None and abs(gain - lost_before[0]) > 0.2:
                give = float(np.clip((too_much - lost_before[1]) / (gain - lost_before[0]), 0.35, 1.0))
            lost_before = (gain, too_much)
            nxt = min(nxt, gain - min(too_much / give, limiting + 0.5))
        if broke is not None and nxt > (top_ := broke - 0.1 if bore is None else (bore + broke) / 2):
            nxt, held = top_, True
        held = held or too_much > 0.05
        done = not shifted and too_much <= 0.05 and limiting <= MOST_LIMITING_DB + 0.05 and abs(nxt - gain) <= 0.25
        if done or round_ == ROUNDS:
            break
        if moved != gains:
            gains, y = moved, _levelled(mix, clock, sections, moved)
        gain = nxt
    for _ in range(3):                  # whatever the rounds came to, the limits hold
        limiting = float(told.get("max_limiting_db", 0.0))
        excess = max(limiting - MOST_LIMITING_DB - 0.05, over(y, out, limiting))
        if got is None or excess <= 0.0:
            break
        gain = float(np.clip(gain - excess - 0.1, -39.0, 60.0))
        out, told = run(y, fixed_gain_db=gain)
        got, parts = measure(out, clock.rate, clock.bpm, sections)
    if got is None:
        return out, told, [], y

    rows, warnings = [], []
    aim = _aimed(target, into, written, parts, got)
    rel = [r if j is None else round(float(t - w), 2) for r, t, w, j in zip(rel, aim, written, into)]
    for s, p, r, w, t, g in zip(sections, parts, rel, written, aim, gains):
        had, has = _peak_over_average(y, clock, s), _peak_over_average(out, clock, s)
        row = {"name": s.get("name"), "kind": s["kind"], "from": s["from"], "to": s["to"], "asked_db": r,
               "written_db": round(w, 2), "lufs": None if p is None else round(float(p), 2), "level_db": round(g, 2),
               "peak_over_average_db": [had, has]}
        if s["kind"] == "drop" and (a := _attack(y, clock, s)) is not None and (b := _attack(out, clock, s)) is not None:
            row["attack_db"], row["attack_lost_db"] = round(b, 2), round(a - b, 2)
        rows.append(row)
        if p is None:
            continue
        off = _off(p - got, t)
        said = f"master: section {s.get('name')!r} ({s['kind']}, bars {s['from']:g}-{s['to']:g})"
        if off > NEAR_DB and g >= MOST_LIFT_DB - 1e-6:
            warnings.append(f"{said} lies {off:.1f} dB under its level even lifted {MOST_LIFT_DB:g} dB: it is too thin")
        elif off < -NEAR_DB and g <= -MOST_CUT_DB + 1e-6:
            warnings.append(f"{said} lies {-off:.1f} dB over its level even cut {MOST_CUT_DB:g} dB")
        # what the master took past the limits, whichever of its parts took it
        taken = []
        if "attack_db" in row and row["attack_db"] < _least_attack(row["attack_db"] + row["attack_lost_db"]) - 0.1:
            taken.append(f"ends at {row['attack_db']:.1f} dB of attack (the floor is {LEAST_ATTACK_DB:g})")
        if row.get("attack_lost_db", 0.0) > MOST_ATTACK_LOST_DB + 0.1:
            taken.append(f"loses {row['attack_lost_db']:.1f} dB of its hits' attack")
        if s["kind"] == "drop" and had is not None and has is not None and has < min(DROP_PEAK_OVER_AVERAGE_DB, had - MOST_FLATTENED_DB) - 0.1:
            taken.append(f"ends at {has:.1f} dB of peak over average (it had {had:.1f})")
        if s["kind"] in QUIET and had is not None and has is not None and _quiet_spare(had, has) < -0.1:
            taken.append(f"loses {had - has:.1f} dB of peak over average")
        if taken:
            warnings.append(f"{said} {' and '.join(taken)} in the master, whose clipper is at {clip_db:g} dB and whose limiter "
                            f"takes {float(told.get('max_limiting_db', 0.0)):.1f} dB: a shallower master.clip_db keeps the hits")
    limiting = float(told.get("max_limiting_db", 0.0))
    reached = abs(asked - got) <= REACHED_DB
    said = (f"{got:.1f} LUFS in the loudest {WINDOW_BARS} bars (asked {asked:g}), true peak "
            f"{told.get('true_peak_dbtp', float('nan')):.2f} dBTP, limiter {limiting:.1f} dB at most")
    held_back = None
    if not reached and got < asked:
        spare = _spare(y, out, clock, sections)
        by, why = ((told["floor_that_held"], told["said"]) if told.get("held_by_the_hits")
                   else ("the limiter's 5 dB", "it takes no more") if limiting >= MOST_LIMITING_DB - 0.2 and not held
                   else (min(spare, key=spare.get), "more would go past it") if held
                   else ("the master", told.get("said", "it gave no more")))
        held_back = {"by": by, "db": round(float(asked - got), 2)}
        said = (f"asked {asked:.1f} LUFS for the loudest {WINDOW_BARS} bars, reached {got:.1f}, {asked - got:.1f} dB under, held "
                f"back by {by}: {why}. "
                "To make it denser: clips or compression on the drum, bass and music buses, less peaky drums, or a deeper "
                "master.clip_db (blunter hits)")
    report = {**told, "lufs": round(float(got), 2), "asked_lufs": asked, "whole_lufs": told.get("lufs"), "reached": bool(reached),
              "held_back": held_back, "sections": rows, "rounds": round_, "said": said}
    return out, report, warnings, y


def master(mix: np.ndarray, clock: Clock, sections: list, asked: float, run: Callable, written: list, hits: list,
           clip_db: float) -> tuple[np.ndarray, dict, list, np.ndarray]:
    """``(the mastered mix, its report, warnings, the mix as it went into the master)``: see ``_master``. What the master
    keeps between the loop's rounds is let go when the loop ends, so that it is not held while the next render mixes."""
    try:
        return _master(mix, clock, sections, asked, run, written, hits, clip_db)
    finally:
        forget()


def at_levels(mix: np.ndarray, clock: Clock, sections: list, whole: dict, run: Callable) -> tuple[np.ndarray, dict, list, np.ndarray]:
    """Part of a remix at the levels of the whole: its section levels and its gain into the limiter (``whole``, the whole
    mix's ``report["master"]``), with no glue, no clipper and no rule for the hits, which would work by this part's own
    level and give it a gain of its own."""
    rows = whole.get("sections") or []
    y = _levelled(mix, clock, sections, [r["level_db"] for r in rows]) if rows else mix
    if "gain_db" not in whole:
        out, told = run(y)
        return out, told, [], y
    out, told = run(y, glue_ratio=1.0, clip_db=0.0, keep_db=18.0, least_crest_db=0.0, least_attack_db=0.0,
                    fixed_gain_db=whole["gain_db"])
    got = measure(out, clock.rate, clock.bpm)[0]
    report = {**told, "lufs": None if got is None else round(float(got), 2), "asked_lufs": None, "gain_db": whole["gain_db"],
              "clip_db": 0.0, "sections": rows, "said": "at the levels of the whole mix"}
    return out, report, [], y
