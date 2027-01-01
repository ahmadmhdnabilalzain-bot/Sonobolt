"""How loud the remix is (DJAI-683). The loudness a score asks is that of its loudest 8 bars, and each section stands under
that by what its kind says.

A mix squeezed whole into a limiter loses the lift between its sections (on one real song 3 dB set before the master came out
as 0.3 dB). So each section's level is set before the master, the master is run, what comes out is measured again, and the
levels and the gain are put right, ``ROUNDS`` times at most.

``SECTION_DB`` is dB under the drop. The drop, the verse and the break come from measures of one human remix (store song 66:
drops -6.6 to -7.4 LUFS, sung verses without the full beat -9.5 to -10.3); the other kinds are our judgement. None is heard.

Limits: one level a section (a build's rise inside it is the score's own "level" move); a section cut by a ``silence`` is
measured over what sounds; the limiter's cap is kept even where the asked loudness then stays out of reach.
"""
from __future__ import annotations

from collections.abc import Callable

import numpy as np

from ..mastering import HOP_S, hop_energy, integrated_lufs
from .render_parts import Clock

SECTION_DB = {"drop": 0.0, "chorus": -1.5, "pre": -2.5, "build": -2.5, "verse": -2.5, "bridge": -3.0, "intro": -4.0, "outro": -4.0,
              "break": -4.0}
WINDOW_BARS = 8
SAME_DB = 1.0                   # a section of the highest kind may sit this far under the loudest: a second drop may be bigger
MOST_CUT_DB, MOST_LIFT_DB = 9.0, 6.0
MOST_LIMITING_DB = 5.0
MOST_CLIP_DB = 4.0              # a clipper no score has set goes this deep rather than the limiter past its cap
ROUNDS = 4
NEAR_DB = 0.4                   # the rounds stop here
QUIET = ("verse", "pre", "bridge", "break")
MOST_FLATTENED_DB = 1.0         # of peak over average a quiet section may lose: the loudness gives way first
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


def _lost(x: np.ndarray, out: np.ndarray, clock: Clock, sections: list) -> float:
    """dB by which the worst quiet section is flattened past what it may be (under 0: that much is still to spare)."""
    worst = -MOST_FLATTENED_DB
    for s in sections:
        if s["kind"] in QUIET:
            before, after = _peak_over_average(x, clock, s), _peak_over_average(out, clock, s)
            if before is not None and after is not None:
                worst = max(worst, before - after - MOST_FLATTENED_DB)
    return worst


def _off(under: float, asked: float) -> float:
    """dB a section needs, ``under`` being where it lies against the loudest 8 bars."""
    if asked == 0:
        return max(-SAME_DB - under, 0.0)
    return asked - under


def master(mix: np.ndarray, clock: Clock, sections: list, asked: float, run: Callable, clip_db: float,
           clip_set: bool) -> tuple[np.ndarray, dict, list, np.ndarray]:
    """``(the mastered mix, its report, warnings, the mix as it went into the master)``. ``run(x, **settings)`` gives
    ``(mastered, the chain's report)``; ``asked``: LUFS of the loudest 8 bars; ``clip_db``: the clipper's depth, which the
    score has set (``clip_set``) or the style, and then it may go deeper."""
    wanted = [SECTION_DB[s["kind"]] for s in sections]
    rel = [w - max(wanted) for w in wanted]
    top, parts = measure(mix, clock.rate, clock.bpm, sections)
    if top is None:
        out, told = run(mix, clip_db=clip_db)
        return out, {**told, "clip_db": clip_db}, [], mix
    started = clip_db
    limit = (-MOST_CUT_DB, MOST_LIFT_DB)
    gains = [0.0 if p is None else float(np.clip(_off(p - top, r), *limit)) for p, r in zip(parts, rel)]
    y = _levelled(mix, clock, sections, gains)
    gain = asked - (top if y is mix else measure(y, clock.rate, clock.bpm)[0])
    before = None
    most = 60.0                 # the gain the quiet sections bear: closed in on between what they bore and what they did not
    bore, broke = None, None
    round_, rounds = 0, ROUNDS
    while round_ < rounds:
        round_ += 1
        gain = float(np.clip(min(gain, most), -39.0, 60.0))
        out, told = run(y, clip_db=clip_db, fixed_gain_db=gain)
        got, parts = measure(out, clock.rate, clock.bpm, sections)
        if got is None:
            break
        limiting = float(told.get("max_limiting_db", 0.0))
        short, room = asked - got, MOST_LIMITING_DB - limiting
        off = [0.0 if p is None else _off(p - got, r) for p, r in zip(parts, rel)]
        moved = [float(np.clip(g + d, *limit)) for g, d in zip(gains, off)]
        held = short > NEAR_DB and room < 0.05                          # the limiter is at its most
        lost = _lost(y, out, clock, sections)
        if lost > 0.05 and clip_db > started:           # a clipper that went deeper comes back before the gain gives way
            clip_db, clip_set, rounds, before = started, True, ROUNDS + 2, None
            continue
        if lost > 0.05:
            broke = gain if broke is None else min(broke, gain)
            rounds = ROUNDS + 2
        else:
            bore = gain if bore is None else max(bore, gain)
        if broke is not None:
            most = broke - max(lost, 0.0) - 0.1 if bore is None else (bore + broke) / 2
        if held and not clip_set and clip_db < MOST_CLIP_DB and lost < -0.3:
            # the clipper takes what the limiter may not; two rounds more, for the room it gives the gain
            clip_db, rounds, before = min(MOST_CLIP_DB, clip_db + short + 0.5), ROUNDS + 2, None
            continue
        held = held or (short > NEAR_DB and broke is not None and bore is not None and broke - bore < 0.5)
        done = (abs(short) <= NEAR_DB or held) and room > -0.05 and lost <= 0.05 and all(abs(m - g) <= NEAR_DB for m, g in zip(moved, gains))
        if done or round_ >= rounds:
            break
        # past the limiter a dB in is less than a dB out: how much less is read from the last two rounds
        slope = 1.0 if before is None or abs(gain - before[0]) < 0.2 else float(np.clip((got - before[1]) / (gain - before[0]), 0.35, 1.0))
        before = (gain, got)
        if any(abs(m - g) > NEAR_DB for m, g in zip(moved, gains)):         # other levels: what they bear is not known yet
            bore, broke, most = None, None, 60.0 if lost <= 0.05 else gain - lost
        if moved != gains:
            gains, y = moved, _levelled(mix, clock, sections, moved)
        gain = min(gain + min(short / slope, room), most)
    for _ in range(3):                  # whatever the rounds came to, the two limits hold
        over = max(float(told.get("max_limiting_db", 0.0)) - MOST_LIMITING_DB - 0.05, _lost(y, out, clock, sections))
        if got is None or over <= 0.0:
            break
        gain = float(np.clip(gain - over - 0.1, -39.0, 60.0))
        out, told = run(y, clip_db=clip_db, fixed_gain_db=gain)
        got, parts = measure(out, clock.rate, clock.bpm, sections)
    if got is None:
        return out, {**told, "clip_db": clip_db}, [], y

    rows, warnings = [], []
    if clip_db > started:
        warnings.append(f"master: the clipper went from {started:g} to {clip_db:g} dB under the highest peak, so that the limiter "
                        f"stays at {MOST_LIMITING_DB:g} dB: the hits are blunter (a score's master.clip_db holds it)")
    for s, p, r, g in zip(sections, parts, rel, gains):
        before, after = _peak_over_average(y, clock, s), _peak_over_average(out, clock, s)
        rows.append({"name": s.get("name"), "kind": s["kind"], "from": s["from"], "to": s["to"], "asked_db": r,
                     "lufs": None if p is None else round(float(p), 2), "level_db": round(g, 2),
                     "peak_over_average_db": [before, after]})
        if p is None:
            continue
        off = _off(p - got, r)
        said = f"master: section {s.get('name')!r} ({s['kind']}, bars {s['from']:g}-{s['to']:g})"
        if off > NEAR_DB and g >= MOST_LIFT_DB - 1e-6:
            warnings.append(f"{said} lies {off:.1f} dB under its level even lifted {MOST_LIFT_DB:g} dB: it is too thin")
        elif off < -NEAR_DB and g <= -MOST_CUT_DB + 1e-6:
            warnings.append(f"{said} lies {-off:.1f} dB over its level even cut {MOST_CUT_DB:g} dB")
        if s["kind"] in QUIET and before is not None and after is not None and before - after > MOST_FLATTENED_DB + 0.1:
            warnings.append(f"{said} loses {before - after:.1f} dB of peak over average in the master")
    limiting = float(told.get("max_limiting_db", 0.0))
    reached = abs(asked - got) <= REACHED_DB
    said = (f"{got:.1f} LUFS in the loudest {WINDOW_BARS} bars (asked {asked:g}), true peak "
            f"{told.get('true_peak_dbtp', float('nan')):.2f} dBTP, limiter {limiting:.1f} dB at most")
    if not reached and got < asked and broke is not None and limiting < MOST_LIMITING_DB - 0.1:
        said = (f"asked {asked:.1f} LUFS for the loudest {WINDOW_BARS} bars, reached {got:.1f}: more would flatten the quiet "
                f"sections past {MOST_FLATTENED_DB:g} dB of peak over average. Tame the peaks in them (clips or compression on "
                "the buses) or ask for less")
    elif not reached and got < asked and limiting >= MOST_LIMITING_DB - 0.1:
        said = (f"asked {asked:.1f} LUFS for the loudest {WINDOW_BARS} bars, reached {got:.1f}: the limiter is at its "
                f"{MOST_LIMITING_DB:g} dB. Make the mix denser (clip_db, clips on the buses, less peaky drums) or ask for less")
    report = {**told, "lufs": round(float(got), 2), "asked_lufs": asked, "whole_lufs": told.get("lufs"), "reached": bool(reached),
              "clip_db": round(float(clip_db), 2), "sections": rows, "rounds": round_, "said": said}
    return out, report, warnings, y


def at_levels(mix: np.ndarray, clock: Clock, sections: list, whole: dict, run: Callable) -> tuple[np.ndarray, dict, list, np.ndarray]:
    """Part of a remix at the levels of the whole: its section levels and its gain into the limiter (``whole``, the whole
    mix's ``report["master"]``), with no glue and no clipper, which would work by this part's own level."""
    rows = whole.get("sections") or []
    y = _levelled(mix, clock, sections, [r["level_db"] for r in rows]) if rows else mix
    if "gain_db" not in whole:
        out, told = run(y)
        return out, told, [], y
    out, told = run(y, glue_ratio=1.0, clip_db=0.0, fixed_gain_db=whole["gain_db"])
    got = measure(out, clock.rate, clock.bpm)[0]
    report = {**told, "lufs": None if got is None else round(float(got), 2), "asked_lufs": None, "gain_db": whole["gain_db"],
              "clip_db": 0.0, "sections": rows, "said": "at the levels of the whole mix"}
    return out, report, [], y
