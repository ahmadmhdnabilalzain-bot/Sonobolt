"""How loud the remix is (DJAI-683). The loudness a score asks is that of its loudest 8 bars, and each section stands under
that. **Loudness gives way, not the hits.**

A mix squeezed whole into a limiter loses the lift between its sections (on one real song 3 dB set before the master came out
as 0.3 dB). So each section's level is set before the master, the master is run, what comes out is measured again, and the
levels and the gain are put right, ``ROUNDS`` times at most.

A section's level, in dB under the loudest 8 bars: the ``level`` the score names for it; else ``SECTION_DB`` of its kind, and
on top of that what the score's own ``level`` moves write there, so a move is heard as written. ``SECTION_DB`` is our
judgement, started from measures of one human remix; the figures of many releases are to take its place
(``producer/standards.toml``, not there yet).

**One owner of clip and limit depth: the devices' master.** It lowers any gain that would take more than 1 dB of the hits'
attack or leave under 9 dB of peak over average in the loudest stretches, and grants no more clipping than that allows. Here
the gain is asked for and what the master did is reported. Two things are the renderer's: the limiter takes
``MOST_LIMITING_DB`` at most, and a quiet section, which the master does not judge, loses ``MOST_FLATTENED_DB`` of peak
over average at most.

What the whole chain takes from the kick's and snare's attack is measured from the tracks to the mix (``attack_lost``), on
the measure the master judges by (``mastering.attack_crest_db``): the first 10 ms of a hit over the body after it.

Limits: one level a section; a section cut by a ``silence`` is measured over what sounds; attack is a ratio of levels on
1 ms peaks, not how a hit feels, and what a reverb adds under a hit counts as loss.
"""
from __future__ import annotations

from collections.abc import Callable

import numpy as np

from ..mastering import HOP_S, _env_1ms, attack_crest_db, hop_energy, integrated_lufs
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
MOST_FLATTENED_DB = 1.0         # of peak over average a quiet section may lose
DROP_PEAK_OVER_AVERAGE_DB = 9.0
MOST_ATTACK_LOST_DB = 1.0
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


def crests(x: np.ndarray, rate: int, hits: list) -> np.ndarray:
    """Attack over body of each hit (``hits``: frames), dB; NaN where the recording is too short around it."""
    env = _env_1ms(np.asarray(x, np.float32), rate)
    at = np.array(hits, int) // max(1, int(round(rate / 1000)))     # its bins are a whole number of frames, not a true 1 ms
    out = np.full(len(at), np.nan)
    whole = (at >= 5) & (at + 121 < len(env))
    if whole.any():
        out[whole] = attack_crest_db(env, at[whole])
    return out


def attack_lost(before: np.ndarray, after: np.ndarray) -> float:
    """dB of attack the middle hit lost from ``before`` to ``after`` (two ``crests`` of the same hits)."""
    both = before - after
    both = both[np.isfinite(both)]
    return float(np.median(both)) if len(both) else 0.0


def _flattened(x: np.ndarray, out: np.ndarray, clock: Clock, sections: list) -> float:
    """dB by which the worst quiet section is flattened past what it may be (under 0: that much is to spare)."""
    worst = -MOST_FLATTENED_DB
    for s in sections:
        if s["kind"] in QUIET:
            before, after = _peak_over_average(x, clock, s), _peak_over_average(out, clock, s)
            if before is not None and after is not None:
                worst = max(worst, before - after - MOST_FLATTENED_DB)
    return worst


def under(sections: list) -> list[float]:
    """dB each section is to lie under the loudest 8 bars, before what the score's moves write."""
    table = [SECTION_DB[s["kind"]] for s in sections]
    return [float(s["level"]) if "level" in s else t - max(table) for s, t in zip(sections, table)]


def _off(at: float, asked: float) -> float:
    """dB a section needs, ``at`` being where it lies against the loudest 8 bars."""
    if asked == 0:
        return max(-SAME_DB - at, 0.0)
    return asked - at


def master(mix: np.ndarray, clock: Clock, sections: list, asked: float, run: Callable, written: list,
           hits: list) -> tuple[np.ndarray, dict, list, np.ndarray]:
    """``(the mastered mix, its report, warnings, the mix as it went into the master)``. ``run(x, **settings)`` gives
    ``(mastered, the chain's report)``; ``asked``: LUFS of the loudest 8 bars; ``written``: dB the score's level moves write
    in each section; ``hits``: the frames of the kick's and snare's hits."""
    rel = under(sections)
    target = [r if "level" in s else r + w for s, r, w in zip(sections, rel, written)]
    top, parts = measure(mix, clock.rate, clock.bpm, sections)
    if top is None:
        out, told = run(mix)
        return out, told, [], mix
    limit = (-MOST_CUT_DB, MOST_LIFT_DB)
    gains = [0.0 if p is None else float(np.clip(_off(p - top, t), *limit)) for p, t in zip(parts, target)]
    y = _levelled(mix, clock, sections, gains)
    gain = asked - (top if y is mix else measure(y, clock.rate, clock.bpm)[0])
    bore, broke, before = None, None, None      # the gains the quiet sections bore and did not
    for round_ in range(1, ROUNDS + 1):
        gain = float(np.clip(gain, -39.0, 60.0))
        out, told = run(y, fixed_gain_db=gain)
        got, parts = measure(out, clock.rate, clock.bpm, sections)
        if got is None:
            break
        limiting = float(told.get("max_limiting_db", 0.0))
        used = gain - float(told.get("gain_held_db", 0.0))          # the master lowers a gain that would cost the hits
        short = asked - got
        off = [0.0 if p is None else _off(p - got, t) for p, t in zip(parts, target)]
        moved = [float(np.clip(g + d, *limit)) for g, d in zip(gains, off)]
        shifted = any(abs(m - g) > NEAR_DB for m, g in zip(moved, gains))
        too_much = _flattened(y, out, clock, sections) if limiting > IDLE_DB else -1.0
        if shifted:                     # other levels: what they bear is not known yet
            bore, broke = None, None
        elif too_much > 0.05:
            broke = used if broke is None else min(broke, used)
        else:
            bore = used if bore is None else max(bore, used)
        # past the limiter a dB in is less than a dB out: how much less is read from the last two rounds
        slope = 1.0 if before is None or abs(used - before[0]) < 0.2 else float(np.clip((got - before[1]) / (used - before[0]), 0.35, 1.0))
        before = (used, got)
        nxt = used + min(short / slope, MOST_LIMITING_DB - limiting)
        if told.get("held_by_the_hits"):
            nxt = min(nxt, used)                                    # asking for more gets no more
        if too_much > 0.05:
            nxt = min(nxt, used - min(too_much, limiting + 0.5))
        if broke is not None:
            nxt = min(nxt, broke - 0.1 if bore is None else (bore + broke) / 2)
        done = not shifted and too_much <= 0.05 and limiting <= MOST_LIMITING_DB + 0.05 and abs(nxt - used) <= 0.25
        if done or round_ == ROUNDS:
            break
        if moved != gains:
            gains, y = moved, _levelled(mix, clock, sections, moved)
        gain = nxt
    for _ in range(3):                  # whatever the rounds came to, the renderer's two limits hold
        limiting = float(told.get("max_limiting_db", 0.0))
        excess = max(limiting - MOST_LIMITING_DB - 0.05, _flattened(y, out, clock, sections) if limiting > IDLE_DB else -1.0)
        if got is None or excess <= 0.0:
            break
        gain = float(np.clip(gain - float(told.get("gain_held_db", 0.0)) - excess - 0.1, -39.0, 60.0))
        out, told = run(y, fixed_gain_db=gain)
        got, parts = measure(out, clock.rate, clock.bpm, sections)
    if got is None:
        return out, told, [], y

    rows, warnings = [], []
    went_in, came_out = crests(y, clock.rate, hits), crests(out, clock.rate, hits)
    limiting = float(told.get("max_limiting_db", 0.0))
    for s, p, r, w, t, g in zip(sections, parts, rel, written, target, gains):
        had, has = _peak_over_average(y, clock, s), _peak_over_average(out, clock, s)
        row = {"name": s.get("name"), "kind": s["kind"], "from": s["from"], "to": s["to"], "asked_db": r,
               "written_db": round(w, 2), "lufs": None if p is None else round(float(p), 2), "level_db": round(g, 2),
               "peak_over_average_db": [had, has]}
        here = [i for i, h in enumerate(hits) if clock.frame(float(s["from"])) <= h < clock.frame(float(s["to"]))]
        if s["kind"] == "drop" and here:
            row["attack_lost_db"] = round(attack_lost(went_in[here], came_out[here]), 2)
        rows.append(row)
        if p is None:
            continue
        off = _off(p - got, t)
        said = f"master: section {s.get('name')!r} ({s['kind']}, bars {s['from']:g}-{s['to']:g})"
        if off > NEAR_DB and g >= MOST_LIFT_DB - 1e-6:
            warnings.append(f"{said} lies {off:.1f} dB under its level even lifted {MOST_LIFT_DB:g} dB: it is too thin")
        elif off < -NEAR_DB and g <= -MOST_CUT_DB + 1e-6:
            warnings.append(f"{said} lies {-off:.1f} dB over its level even cut {MOST_CUT_DB:g} dB")
        taken = []
        if row.get("attack_lost_db", 0.0) > MOST_ATTACK_LOST_DB + 0.1:
            taken.append(f"loses {row['attack_lost_db']:.1f} dB of its hits' attack")
        if s["kind"] == "drop" and had is not None and has is not None and has < min(DROP_PEAK_OVER_AVERAGE_DB, had - MOST_FLATTENED_DB) - 0.1:
            taken.append(f"ends at {has:.1f} dB of peak over average (it had {had:.1f})")
        if s["kind"] in QUIET and had is not None and has is not None and had - has > MOST_FLATTENED_DB + 0.1:
            taken.append(f"loses {had - has:.1f} dB of peak over average")
        if taken:
            warnings.append(f"{said} {' and '.join(taken)} in the master, whose clipper is at {told.get('clip_db', 0.0):g} dB and "
                            f"whose limiter takes {limiting:.1f} dB: a shallower master.clip_db keeps the hits")
    reached = abs(asked - got) <= REACHED_DB
    said = (f"{got:.1f} LUFS in the loudest {WINDOW_BARS} bars (asked {asked:g}), true peak "
            f"{told.get('true_peak_dbtp', float('nan')):.2f} dBTP, limiter {limiting:.1f} dB at most")
    held_back = None
    if not reached and got < asked:
        by, why = (("the hits", told["said"]) if told.get("held_by_the_hits")
                   else ("the limiter's 5 dB", "it takes no more") if limiting >= MOST_LIMITING_DB - 0.2
                   else ("a quiet section", "more would flatten it") if broke is not None
                   else ("the master", told.get("said", "it gave no more")))
        held_back = {"by": by, "db": round(float(asked - got), 2)}
        said = (f"asked {asked:.1f} LUFS for the loudest {WINDOW_BARS} bars, reached {got:.1f}, {asked - got:.1f} dB under, held "
                f"back by {by}: {why}. To make it denser: compression or gentle clipping on the bass and music buses, less peaky drums")
    report = {**told, "lufs": round(float(got), 2), "asked_lufs": asked, "whole_lufs": told.get("lufs"), "reached": bool(reached),
              "held_back": held_back, "sections": rows, "rounds": round_, "said": said}
    return out, report, warnings, y


def at_levels(mix: np.ndarray, clock: Clock, sections: list, whole: dict, run: Callable) -> tuple[np.ndarray, dict, list, np.ndarray]:
    """Part of a remix at the levels of the whole: its section levels and its gain into the limiter (``whole``, the whole
    mix's ``report["master"]``), with no glue, no clipper and no rule for the hits, which would work by this part's own
    level and give it a gain of its own."""
    rows = whole.get("sections") or []
    y = _levelled(mix, clock, sections, [r["level_db"] for r in rows]) if rows else mix
    if "gain_db" not in whole:
        out, told = run(y)
        return out, told, [], y
    out, told = run(y, glue_ratio=1.0, clip_db=0.0, keep_db=18.0, least_crest_db=0.0, fixed_gain_db=whole["gain_db"])
    got = measure(out, clock.rate, clock.bpm)[0]
    report = {**told, "lufs": None if got is None else round(float(got), 2), "asked_lufs": None, "gain_db": whole["gain_db"],
              "clip_db": 0.0, "sections": rows, "said": "at the levels of the whole mix"}
    return out, report, [], y
