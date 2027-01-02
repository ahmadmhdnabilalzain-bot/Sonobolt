"""Which of the song's singing a remix keeps, and where it goes (DJAI-716): read the whole song first, then plan.

``share``       THE way the kept share is counted, for the planner and for the checks alike
``song_lines``  every line of the song between two pauses, with what speaks for and against it
``choose``      for a form that asks a length: which lines go so that the singing fits the bars it has
``plans``       two or three vocal plans: lines by section, lines left out and why, the loops of the builds and drops
``check``       what is wrong with a plan; under ``KEEP`` of the singing it is refused
``faults``      the plan's voice rendered with the singer's chain: clicks at the cuts, cut breaths, timing, level jumps
``tool``        the agent's one tool: the reading and the plans, or one plan as score fragments

**The share** counts sung seconds, not lines or words, a line that comes back once: the share of the singer's sung time in
the song that is heard in the remix, the lines that sound alike being one group that weighs as long as it is first sung
and counts as heard as far as the most-heard of its places is. Lines keep their own order within a section; only loops repeat.

**Where it goes.** The lines keep the song's order through the whole remix. A line of the song's chorus is sung on the
first drop (or later in a section of its own kind "chorus"); the others make the verses. The later drops are another
thing than the first: one sung bar, one free (``call and answer``), as released remixes do, over 8 bars where a radio cut
needs the room. Lines that follow each other
in the song are one take, so no bars are lost to rounding. Where a radio cut cannot fit so, every drop sings.

**Length.** Plan A has every line and is as long as the song asks. B and C are radio cuts: at most ``RADIO_S`` seconds;
where ``KEEP`` of the singing cannot fit that, the plan says how many bars it needs. A cut that would keep more than
``MOST`` drops lines and gives its first build twice the bars.

**Level.** Within a section every line is brought within ``SPREAD_DB`` of the others by clip gain on its take (before the
chain; at most ``UP_DB`` up, any amount down), the movement inside a line untouched. A line so weak that this cannot do it
is no lead line: the plans leave it out unless the owner's share needs it.

**Tempo.** ``speed`` = (remix bpm / song bpm) / stretch. The reading (half, own or double) is the one nearest the singer's
own speed, faster counting double: words cannot be spread when a song is made faster (every phrase must end before the
next), while a slowed song keeps the words' pace and opens holes in the lines.

Limits: a line is what lies between two pauses, not a sentence of the text; two lines count as one when their pitches run
alike, which a spoken or rapped line gives little to judge by. Nothing here has been heard.
"""
from __future__ import annotations

import functools
import json
import math

import numpy as np

from . import voice, voice_chain, voice_loops, voice_tune

KEEP = 0.7                       # of the sung time, at the least (the owner: 70 to 80 %)
LINE_BARS = (1.0, 4.0)           # a line is put together of pauses' pieces until it is this long
REST_BARS = 1.0                  # a silence this long ends a line whatever its length
EDGE_BARS = 0.5                  # of the pause on either side that goes with a line
RADIO_S = 240                    # the longest a radio cut may last
MOST = 0.82                      # of the sung time in a radio cut: over this, the room is worth more to the build
SPREAD_DB, UP_DB = 3.0, 6.0      # between the lines of a section, and the most a line is turned up
MOVE_S = 0.013                   # the most a stretched take is set back
ALIKE = 0.55                     # of the moments either sings, both on the same pitch
FAST, SLOW = 0.15, 0.15          # a voice this much off its own speed is still sung whole
DEFAULT_FORM = (("intro", 8), ("verse", 0), ("build", 8), ("drop", 16), ("verse", 0), ("build", 8), ("drop", 16), ("outro", 8))
RADIO_FORM = (("intro", 4), ("verse", 0), ("build", 8), ("drop", 16), ("verse", 0), ("build", 8), ("drop", 16), ("outro", 4))


def _bar(song, frame: float) -> float:
    return (frame - song.beat0) / (4 * 60.0 * voice.RATE / song.bpm) + 1


def _sung(song) -> list[tuple[float, float]]:
    """Where the singer sings, in song bars."""
    return [(_bar(song, a), _bar(song, b)) for a, b in voice._kept(song, "voice")[1]]


def _inside(spans: list, a: float, b: float) -> list[tuple[float, float]]:
    return [(max(x, a), min(y, b)) for x, y in spans if min(y, b) > max(x, a)]


def _length(spans: list) -> float:
    return sum(b - a for a, b in spans)


def _heard(spans: list, ranges: list) -> float:
    """How much of ``spans`` lies inside any of ``ranges``."""
    got = 0.0
    for a, b in spans:
        at = a
        for x, y in sorted(ranges):
            lo, hi = max(at, x), min(b, y)
            if hi > lo:
                got, at = got + hi - lo, hi
    return got


def song_lines(song) -> list[dict]:
    """``{"no", "from", "to" (song bars, both in pauses), "start", "sung": [...], "same_as", "level_db", "clear",
    "leak_db"}`` of every line, in the order sung; ``same_as`` is the number of the line it repeats, or None."""
    cache = song.__dict__
    if "_producer_plan_lines" in cache:
        return cache["_producer_plan_lines"]
    x = voice._kept(song, "voice")[0]
    sung = _sung(song)
    cuts = voice.breaks(song, LINE_BARS[1])
    ends = [1 + (len(x) - song.beat0) / (4 * 60.0 * voice.RATE / song.bpm)]
    marks = [min(1.0, sung[0][0] if sung else 1.0), *cuts, *ends]
    pieces = [(a, b, _inside(sung, a, b)) for a, b in zip(marks, marks[1:]) if _inside(sung, a, b)]
    joined: list[list] = []
    for a, b, inside in pieces:
        if joined:
            first, last, have = joined[-1]
            if have[-1][1] - have[0][0] < LINE_BARS[0] and inside[0][0] - have[-1][1] < REST_BARS and inside[-1][1] - have[0][0] <= LINE_BARS[1]:
                joined[-1] = [first, b, have + inside]
                continue
        joined.append([a, b, inside])
    hop = voice._s(0.01)
    level = voice._blocks(x.mean(axis=1), hop)
    left = voice._blocks(voice.read_part(song, "voice", 0, len(x)).mean(axis=1), hop)
    loud = float(np.percentile(level[level > 1e-4], 90)) if (level > 1e-4).any() else 1.0
    quiet, tune = voice.hush(x), voice_tune.pitches(x)
    words, bar = voice.words(song), 4 * 60.0 * voice.RATE / song.bpm / hop
    out: list[dict] = []
    for a, b, inside in joined:
        i, j = (int(round(song.at(v))) // hop for v in (inside[0][0], inside[-1][1]))
        there = ~quiet[i:j]
        around = slice(max(i - 300, 0), j + 300)
        gaps = left[around][quiet[around]]
        a, b = max(a, inside[0][0] - EDGE_BARS), min(b, inside[-1][1] + EDGE_BARS)     # a long rest is not part of the line
        a, b = voice.breath_free(song, a), voice.breath_free(song, b)
        line = {"no": len(out) + 1, "from": round(a, 3), "to": round(b, 3), "start": round(inside[0][0], 3), "sung": inside, "same_as": None,
                "level_db": round(20 * math.log10(float(np.percentile(level[i:j][there], 75)) / loud + 1e-9), 1) if there.any() else -60.0,
                "clear": round(float(np.mean(~np.isnan(tune[i:j][there]))), 2) if there.any() else 0.0,
                "leak_db": round(20 * math.log10(float(np.median(gaps)) / loud + 1e-9), 1) if len(gaps) else -90.0,
                "span": (i, j)}
        # a repeat is found wherever it lies: the same tune an earlier whole number of beats back, however that was cut
        if line["clear"] > 0.3 and j - i >= 0.8 * bar:
            for at in voice_loops._returns(tune, i, j - i, bar / 4):
                other = next((o for o in out if at < i and min(at + j - i, o["span"][1]) - max(at, o["span"][0]) > 0.5 * (j - i)), None)
                if other is not None:
                    line["same_as"] = other["same_as"] or other["no"]
                    break
        line["lead_db"] = round(_level(song, a, b), 1)
        line["said"] = " ".join(w["word"] for w in (voice.words_of(song.folder) or []) if words and a <= _bar(song, voice._s(w["start"])) < b) \
            if song.folder else ""
        out.append(line)
    cache["_producer_plan_lines"] = out
    return out


def _cut(song, a: float, b: float) -> np.ndarray:
    return voice._kept(song, "voice")[0][max(int(round(song.at(a))), 0):int(round(song.at(b)))]


def _level(song, a: float, b: float) -> float:
    """dB of the cleaned voice while it sings, between song bars ``a`` and ``b``."""
    return _sung_db(_cut(song, a, b))


def _sung_db(x: np.ndarray) -> float:
    if not len(x):
        return -90.0
    blocks = voice._blocks(x.mean(axis=1), voice._s(0.01))
    heard = blocks[~voice.hush(x, voice.PAUSE_DB)[:len(blocks)]]
    return 20 * math.log10(float(np.sqrt(np.mean(np.square(heard)))) + 1e-9) if len(heard) else -90.0


def _leads(lines: list[dict]) -> list[dict]:
    """The first place of every line that is strong enough to lead; a line too weak at its first place is taken where it is
    sung again strongly enough. "Too weak": more under the usual line than ``UP_DB`` of clip gain can make good."""
    usual = float(np.median(np.repeat([r["lead_db"] for r in lines], [max(int(_length(r["sung"]) * 8), 1) for r in lines]))) if lines else 0.0
    least = usual - UP_DB - SPREAD_DB / 2
    out = []
    for first in (line for line in lines if line["same_as"] is None):
        strong = next((r for r in lines if (r is first or r["same_as"] == first["no"]) and r["lead_db"] >= least), None)
        if strong is not None:
            out.append(strong)
    return sorted(out, key=lambda r: r["no"])


def share(song, ranges: list) -> float:
    """The kept share of a remix that plays the song bars ``ranges`` [(from, to), ...] of the singing: 0 to 1."""
    groups: dict[int, list[dict]] = {}
    for line in song_lines(song):
        groups.setdefault(line["same_as"] or line["no"], []).append(line)
    got = whole = 0.0
    for members in groups.values():
        weight = _length(members[0]["sung"])
        whole += weight
        got += weight * max(_heard(m["sung"], ranges) / max(_length(m["sung"]), 1e-9) for m in members)
    return min(got / whole, 1.0) if whole else 1.0


def readings(song, bpm: float) -> list[dict]:
    """``{"stretch", "speed", "words"}`` for half, own and double reading, the best first."""
    out = []
    for stretch in (1, 2, 0.5):
        speed = bpm / song.bpm / stretch
        if speed > 1 + FAST:
            said = f"words run {speed - 1:.0%} fast, nothing can spread them"
        elif speed < 1 - SLOW:
            hole = 1.2 * 4 * 60 / song.bpm * (1 / speed - 1 / 0.9)
            said = f"words keep their pace, up to {max(hole, 0):.1f} s holes inside long lines"
        else:
            said = f"sung whole, {speed - 1:+.0%}"
        out.append({"stretch": stretch, "speed": round(speed, 2), "words": said, "bpm": bpm})
    return sorted(out, key=lambda r: 2 * (r["speed"] - 1) if r["speed"] > 1 else 1 - r["speed"])


def _weakness(line: dict) -> list[str]:
    why = []
    if line["level_db"] < -9:
        why.append("weak")
    if line["leak_db"] > -30:
        why.append("buried: music leaks round it")
    if line["clear"] < 0.3:
        why.append("not clearly pitched")
    return why


def _worth(line: dict) -> float:
    """Higher is kept longer: strong, clear, clean, and heard again in the song."""
    return line["level_db"] / 6 + line["clear"] * 2 - max(line["leak_db"] + 40, 0) / 10 + 0.7 * line.get("again", 0)


def _slot(line: dict, stretch: float) -> tuple[float, int]:
    """``(where the take begins against its first bar line, the remix bars it needs)``."""
    down = math.floor(line["start"] + 0.25)
    return (line["from"] - down) * stretch, max(math.ceil((line["sung"][-1][1] - down) * stretch - 0.1), 1)


def _chorus_of(material) -> list[tuple[float, float]]:
    return [(s["from"], s["to"]) for s in getattr(material, "sections", None) or [] if s.get("kind") == "chorus"]


def _in_chorus(line: dict, chorus: list) -> bool:
    middle = (line["start"] + line["sung"][-1][1]) / 2
    return any(a <= middle < b for a, b in chorus)


def _takes(kept: list[dict], chorus: list) -> list[dict]:
    """``kept`` as takes: lines that meet in the song, both in its chorus or both not, are one, of 8 bars at the most."""
    out: list[dict] = []
    for line in kept:
        hook = _in_chorus(line, chorus)
        last = out[-1] if out else None
        if last and last["hook"] == hook and line["no"] == last["lines"][-1] + 1 and line["from"] - last["to"] < 0.25 \
                and line["to"] - last["from"] <= 8.5:
            last.update(to=line["to"], sung=last["sung"] + line["sung"], lines=[*last["lines"], line["no"]])
        else:
            out.append({"from": line["from"], "to": line["to"], "start": line["start"], "sung": list(line["sung"]),
                        "lines": [line["no"]], "hook": hook})
    return out


def _lay(takes: list[dict], stretch: float, form) -> list[tuple[str, int, list[dict]]]:
    """``(kind, bars, takes)`` of every section: the form's, with the takes laid in the song's order; sections that no
    take and no loop needs stay as the form has them."""
    rows = [[kind, bars, []] for kind, bars in form]
    at = 0                                                              # the section the singing has reached
    room = {"verse": 24, "drop": 16, "chorus": 16}
    need = [_slot(t, stretch)[1] for t in takes]
    whole = sum(n for t, n in zip(takes, need) if not t["hook"])
    verses = max(sum(kind == "verse" for kind, _ in form), 1)
    share_out = min(room["verse"], 8 * math.ceil(whole / verses / 8)) if whole else 8

    def used(row) -> int:
        return sum(_slot(t, stretch)[1] for t in row[2])

    for take, bars in zip(takes, need):
        want = "drop" if take["hook"] else "verse"
        limit = room["drop"] if take["hook"] else share_out
        j = at
        open_ = set(_singing_drops(rows, False))
        while j < len(rows) and not (j in open_ and rows[j][0] in ((want, "chorus") if take["hook"] else (want,))
                                     and (not rows[j][2] or used(rows[j]) + bars <= limit)):
            j += 1
        if j == len(rows):                                              # the form has no place left: one more before the outro
            j = next((k for k in range(len(rows) - 1, -1, -1) if rows[k][0] != "outro"), len(rows) - 1) + 1
            rows.insert(j, ["chorus" if take["hook"] else "verse", 0, []])
        rows[j][2].append(take)
        at = j
    out = []
    for kind, bars, mine in rows:
        if mine:
            bars = max(bars, 8 * math.ceil(sum(_slot(t, stretch)[1] for t in mine) / 8), 8)
        elif kind in ("verse", "chorus"):
            continue                                                     # nothing to sing: the section is not there
        out.append((kind, bars, mine))
    return out


def _singing_drops(rows: list, every: bool) -> list[int]:
    """The sections of the form that takes may go into: a drop after the first, and the build into it, only when
    ``every`` (so that nothing comes between a build and its drop)."""
    later = [k for k, row in enumerate(rows) if row[0] == "drop"][1:]
    shut = [] if every else [*later, *(k - 1 for k in later if k and rows[k - 1][0] == "build")]
    return [k for k, row in enumerate(rows) if row[0] not in ("intro", "outro") and k not in shut]


def _pour(takes: list[dict], stretch: float, form, step: int = 4, every: bool = False) -> list[tuple[str, int, list[dict]]]:
    """A radio cut's layout: the takes poured in the song's order through verse, build and drop alike, a chorus line
    starting the next drop. No bar of a verse, build or drop is spent twice: a build or drop that sings loops nothing."""
    rows = [[kind, bars, []] for kind, bars in form]
    places = _singing_drops(rows, every)
    need = [_slot(t, stretch)[1] for t in takes]
    verse = min(24, max(8, step * math.ceil((sum(need) - 48) / 2 / step)))                  # what builds and drops do not hold

    def room(row) -> int:
        return {"verse": verse, "chorus": 16}.get(row[0], row[1])

    at = 0
    for take, bars in zip(takes, need):
        row = rows[places[at]]
        if take["hook"] and row[0] != "drop" and (row[2] or row[0] == "build"):
            at = next((k for k in range(at, len(places)) if rows[places[k]][0] == "drop"), at)
        while True:
            row = rows[places[at]]
            used = sum(_slot(t, stretch)[1] for t in row[2])
            if used + bars <= room(row) or (not row[2] and row[0] != "build"):
                break
            k = places[at]
            if row[0] == "build" and k + 1 < len(rows) and rows[k + 1][0] == "drop" and (at + 1 == len(places) or places[at + 1] != k + 1):
                break                                  # nothing comes between a build and its drop: the build takes it and grows
            if at + 1 == len(places):                                                       # one more before the outro
                here = places[at] + 1
                rows.insert(here, ["chorus" if take["hook"] else "verse", 0, []])
                places = [k for k in places if k < here] + [here] + [k + 1 for k in places if k >= here]
            at += 1
        rows[places[at]][2].append(take)
    out = []
    for kind, bars, mine in rows:
        if mine:
            bars = max(bars if kind in ("build", "drop") else 0, step * math.ceil(sum(_slot(t, stretch)[1] for t in mine) / step), 8)
        elif kind in ("verse", "chorus"):
            continue
        out.append((kind, bars, mine))
    return out


def _plan(name: str, idea: str, material, reading: dict, kept: list[dict], left: list[tuple[dict, str]], loops: list[dict], form,
          lay=_lay) -> dict:
    song, stretch = material.song, reading["stretch"]
    sections, at, drop, build = [], 1, 0, 0
    for kind, bars, takes in lay(_takes(kept, _chorus_of(material)), stretch, form):
        row = {"kind": kind, "from": at}
        if takes:
            row["lines"] = [no for take in takes for no in take["lines"]]
            row["takes"] = [[take["from"], take["to"]] for take in takes]
        if kind == "drop":
            if not takes and loops:
                row["loop"] = loops[drop % len(loops)]                   # each drop has its own
                row["shape"] = "call and answer" if drop else "whole then halved"
                if drop:
                    row["pieces"] = [[p["from"], p["to"]] for p in voice_loops.pieces(song, row["loop"], material=material)]
            drop += 1
        elif kind == "build" and not takes and loops:
            row["loop"] = loops[(build + 1) % len(loops)]                # never the loop of the drop it leads to
            build += 1
        row["to"] = at = at + bars
        sections.append(row)
    plan = {"name": name, "idea": idea, "bpm": reading["bpm"], "stretch": stretch, "speed": reading["speed"], "words": reading["words"],
            "sections": sections, "left_out": [{"line": line["no"], "why": why} for line, why in left]}
    plan["share"] = round(share(song, [r for r, _ in ranges_of(song, plan)]), 2)
    plan["bars"] = at - 1
    plan["hook_in_first_drop"] = _hook_first(material, plan)
    return plan


def _hook_first(material, plan: dict) -> bool:
    """Does the first drop hold a line of the hook or chorus (one that lies more than half inside it)?"""
    drop = next((s for s in plan["sections"] if s["kind"] == "drop"), None)
    if drop is None:
        return False
    lines = {line["no"]: line for line in song_lines(material.song)}
    played = [(lines[no]["from"], lines[no]["to"]) for no in drop.get("lines", [])] + [tuple(p) for p in drop.get("pieces", [])]
    if loop := drop.get("loop"):
        played = played or [(loop["from"], loop["to"])]
    hooks = voice_loops._hooks(material)
    return any(min(b, h1) - max(a, h0) > 0.5 * (b - a) for a, b in played for h0, h1 in hooks)


def _seconds(plan: dict, bpm: float) -> float:
    return plan["bars"] * 240 / bpm


def _usable(song, lines: list[dict]) -> list[dict]:
    """The lines a plan chooses among: those that can lead; where they hold less than ``KEEP``, weak ones too, the
    strongest first."""
    for line in lines:
        line["again"] = sum(other["same_as"] == line["no"] for other in lines)
    out = _leads(lines)
    taken = {line["same_as"] or line["no"] for line in out}
    for line in sorted((r for r in lines if r["same_as"] is None and r["no"] not in taken), key=lambda r: -r["lead_db"]):
        if share(song, [(r["from"], r["to"]) for r in out]) >= KEEP:
            break
        out.append(line)
    return sorted(out, key=lambda r: r["no"])


def choose(material, bars: float, bpm: float, stretch: float | None = None) -> dict:
    """Which lines go so that the singing fits ``bars`` remix bars (a form asks the length, this says what is sung):
    ``{"lines": [numbers, in order], "takes": [[from, to] song bars], "left_out": [numbers], "bars": what they need,
    "share": ...}``. Never under ``KEEP``: then ``bars`` in the answer is over what was asked."""
    song = material.song
    lines = song_lines(song)
    for line in lines:
        line["again"] = sum(other["same_as"] == line["no"] for other in lines)
    stretch = stretch or readings(song, bpm)[0]["stretch"]
    chorus = _chorus_of(material)
    kept = _usable(song, lines)

    def need(some: list[dict]) -> int:
        return sum(_slot(t, stretch)[1] for t in _takes(some, chorus))

    def kept_share(some: list[dict]) -> float:
        return share(song, [(line["from"], line["to"]) for line in some])

    while need(kept) > bars:
        now, size = kept_share(kept), need(kept)
        best = None
        for line in kept:
            fewer = [other for other in kept if other is not line]
            left = kept_share(fewer)
            if left < KEEP:
                continue
            saved = size - need(fewer)
            price = (now - left) * (1 + 0.2 * max(_worth(line), -2)) / max(saved, 0.25)      # least lost per bar saved
            if best is None or price < best[0]:
                best = (price, fewer)
        if best is None:
            break
        kept = best[1]
    return {"lines": [line["no"] for line in kept], "takes": [[t["from"], t["to"]] for t in _takes(kept, chorus)],
            "left_out": [line["no"] for line in _usable(song, lines) if line not in kept], "bars": need(kept),
            "share": round(kept_share(kept), 2)}


def ranges_of(song, plan: dict) -> list[tuple[tuple[float, float], str]]:
    """``((from, to) song bars, what plays it)`` of all the singing a plan uses."""
    lines = {line["no"]: line for line in song_lines(song)}
    out = []
    for section in plan["sections"]:
        out += [((lines[no]["from"], lines[no]["to"]), section["kind"]) for no in section.get("lines", [])]
        if loop := section.get("loop"):
            if section.get("pieces"):
                out += [((a, b), "drop") for a, b in section["pieces"]]
            elif section["kind"] == "drop":
                out.append(((loop["from"], loop["to"]), "drop"))
            else:
                out.append(((loop["start"], min(loop["start"] + 1, loop["to"])), "build"))
    return out


def check(plan: dict, song) -> list[str]:
    """What is wrong with a plan, in sentences; [] when it holds."""
    out = []
    kept = share(song, [r for r, _ in ranges_of(song, plan)])
    if kept < KEEP - 1e-9:
        out.append(f"this plan keeps {kept:.0%} of the singing; the owner asked for at least {KEEP:.0%}")
    for section in plan["sections"]:
        given = section.get("lines", [])
        if given != sorted(given):
            out.append(f"the {section['kind']} at bar {section['from']} sings its lines out of their order")
    return out


def _loops(material, n: int = 3) -> list[dict]:
    """The best lines to loop that are not each other's repeat, so that the second build has something new."""
    song = material.song
    tune, hop = voice_tune.pitches(voice._kept(song, "voice")[0]), voice._s(0.01)
    out: list[dict] = []
    for found in voice_loops.ranked(song, material, n=4 * n):
        run = tune[int(round(song.at(found["start"]))) // hop:int(round(song.at(found["to"]))) // hop]
        if all(max(voice_loops._same(run[max(d, 0):], other[max(-d, 0):]) for d in (-12, -6, 0, 6, 12)) <= ALIKE for _, other in out):
            out.append((found, run))
        if len(out) == n:
            break
    return [{k: found.get(k, "") for k in ("from", "to", "start", "why", "words")} for found, _ in out]


def plans(material, bpm: float, form=None) -> list[dict]:
    """Two or three vocal plans for a remix at ``bpm``, each holding; ``form``: ``[(kind, bars)]`` instead of the usual
    one, a verse's bars 0 to let its lines say."""
    song = material.song
    lines = song_lines(song)
    for line in lines:
        line["again"] = sum(other["same_as"] == line["no"] for other in lines)
    first = _usable(song, lines)
    taken = {line["same_as"] or line["no"] for line in first}
    repeats = [(line, f"repeats line {line['same_as']}") for line in lines if line["same_as"] is not None and line not in first]
    repeats += [(line, "too weak to lead: clip gain cannot bring it up to the others") for line in lines
                if line["same_as"] is None and line not in first and line["no"] not in taken]
    loops = _loops(material)
    ways = readings(song, bpm)
    best = ways[0]
    radio, longest = form or RADIO_FORM, RADIO_S * bpm / 240
    out = [_plan("A", "the whole song: every line once that can lead", material, best, first, repeats, loops, form or DEFAULT_FORM)]

    def cut(name: str, idea: str, reading: dict, least: float, short: bool = False) -> dict:
        """A radio cut: the most singing that fits ``RADIO_S``, down to ``least`` of it; ``short``: no more than ``least``."""
        most = 0 if short else max(longest - sum(bars for kind, bars in radio if kind in ("intro", "outro")), 16)
        drops = [k for k, (kind, _) in enumerate(radio) if kind == "drop"][1:]
        halved = [(kind, 8 if k in drops else bars) for k, (kind, bars) in enumerate(radio)]
        # a second drop without words; where that is too long, one of 8 bars; only then does every drop sing
        for lay, shape in ((_pour, radio), (_pour, halved), (functools.partial(_pour, every=True), radio)):
            room, fit = most, None
            while True:
                chosen = choose(material, room, bpm, reading["stretch"])
                kept = [line for line in first if line["no"] in chosen["lines"]]
                left = []
                for line in first:
                    if line["no"] not in chosen["lines"]:
                        why = _weakness(line)
                        if reading["speed"] > 1 + FAST:
                            why.append(f"the words would run {reading['speed'] - 1:.0%} fast")
                        left.append((line, ", ".join(why) or "to make room: the least for the bars it takes"))
                made = _plan(name, idea, material, reading, kept, left + repeats, loops, shape, lay=lay)
                if made["bars"] <= longest and made["share"] >= least:
                    if fit is not None and made["share"] <= MOST:                  # lines went: the first build has their room
                        at = next(k for k, (kind, _) in enumerate(shape) if kind == "build")
                        longer = [(kind, 16 if k == at else bars) for k, (kind, bars) in enumerate(shape)]
                        more = _plan(name, idea, material, reading, kept, left + repeats, loops, longer, lay=lay)
                        return more if more["bars"] <= longest and more["share"] >= least else made
                    if short or made["share"] <= MOST or room <= 8:
                        return made
                    fit = made                                                     # more than is needed: try with fewer lines
                elif chosen["bars"] > room or room <= 8:
                    break
                room -= 4
            if fit is not None:
                return fit
        return made

    out.append(cut("B", "radio, the usual choice: as much singing as fits", best, KEEP))
    other = next((w for w in ways[1:] if w["speed"] <= 1.3), None)
    reading = other if best["speed"] > 1 + FAST and other else best
    idea = (f"short radio, {'half' if reading['stretch'] == 2 else 'double' if reading['stretch'] == 0.5 else 'own'} reading, as few lines as "
            "the owner allows" if reading is not best else "short radio: the fewest lines allowed, most room for the new rhythm")
    third = cut("C", idea, reading, KEEP, short=True)
    if third["bars"] < out[1]["bars"] or third["stretch"] != out[1]["stretch"]:              # a third plan only if it is another
        out.append(third)
    for plan in out[1:]:
        if plan["bars"] > longest:
            sung = sum(s["to"] - s["from"] for s in plan["sections"] if s.get("lines"))
            plan["too_long"] = (f"{_clock(_seconds(plan, bpm))}, not under {_clock(RADIO_S)}: keeping {plan['share']:.0%} of this song's "
                                f"singing takes {sung} bars of sung sections beside {plan['bars'] - sung} without words")
    return [plan for plan in (_without_weak(material, plan) for plan in out) if not check(plan, song)]


def _clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def _gain(level: float, usual: float) -> float:
    """Clip gain, dB, that brings a line of ``level`` within ``SPREAD_DB`` of the section's other lines."""
    half = 0.4 * SPREAD_DB                   # aimed inside it: the desk's own reading of a line differs by some tenths
    if level > usual + half:
        return round(usual + half - level, 1)
    return round(min(usual - half - level, UP_DB), 1) if level < usual - half else 0.0


def _level_takes(song, sections: list[list[dict]], lines: list[dict], style: str = "house", weak: set | None = None) -> list[dict]:
    """Every section's takes with each line's clip gain on it. The lines are read as they leave the chain, all of them
    one after the other as on the track (its compressors take more or less of a line after a loud one), and the gains are
    put right twice. A run of lines that needs one gain stays one take; else it is parted between them, each in its place.
    ``weak`` gets the numbers of the lines that stay under their section's others with all the gain there is."""
    parts = []                                                          # (section, take, from, to, audio)
    for k, takes in enumerate(sections):
        for take in takes:
            a, b = take["take"]
            inside = [r for r in lines if a - 0.02 <= r["from"] < b - 0.02]
            marks = [a, *(r["from"] for r in inside[1:]), b] if len(inside) > 1 else [a, b]
            parts += [(k, take, x, y, voice.take(song, "voice", x, y, song.bpm)) for x, y in zip(marks, marks[1:])]
    if not parts:
        return []
    gains = [0.0] * len(parts)

    def heard() -> list[float]:
        out = voice_chain.dry(np.concatenate([x * np.float32(10 ** (g / 20)) for (*_, x), g in zip(parts, gains)]), style)
        ends = np.cumsum([len(x) for *_, x in parts])
        return [_sung_db(out[end - len(x):end]) for end, (*_, x) in zip(ends, parts)]

    levels = heard()
    usual = {k: float(np.median([v for v, part in zip(levels, parts) if part[0] == k and v > -80] or [-90.0])) for k, *_ in parts}
    gains = [_gain(v, usual[part[0]]) if v > -80 else 0.0 for v, part in zip(levels, parts)]
    for _ in range(2):
        if any(gains):
            gains = [round(min(g + _gain(v, usual[part[0]]), UP_DB), 1) if v > -80 else 0.0 for g, v, part in zip(gains, heard(), parts)]
    if weak is not None and any(g >= UP_DB for g in gains):
        for v, (k, _, x, _y, _audio), g in zip(heard(), parts, gains):
            if g >= UP_DB and v < usual[k] - SPREAD_DB / 2 - 0.5:
                weak |= {r["no"] for r in lines if abs(r["from"] - x) < 0.02}
    out: list[dict] = []
    for (_, take, x, y, _audio), gain in zip(parts, gains):
        last = out[-1] if out else None
        if last and last["of"] is take and abs(last["gain"] - gain) < 0.5:
            last["take"][1] = y
            continue
        at = take["at"] + (x - take["take"][0]) * take.get("stretch", 1)
        out.append({"of": take, "gain": gain, "take": [x, y], "at": round(max(at, 1), 3)})
    return [{**{k: v for k, v in part["of"].items() if k != "gain"}, "take": part["take"], "at": part["at"],
             **({"gain": part["gain"]} if part["gain"] else {})} for part in out]


def _without_weak(material, plan: dict) -> dict:
    """The plan without the lines that clip gain cannot bring up to their section, where the owner's share allows it."""
    song, weak = material.song, set()
    fragments(material, plan, weak=weak)
    chorus, lines = _chorus_of(material), {line["no"]: line for line in song_lines(song)}
    for no in sorted(weak, key=lambda n: lines[n]["lead_db"]):
        sections = [dict(row) for row in plan["sections"]]
        row = next((row for row in sections if no in row.get("lines", []) and len(row["lines"]) > 1), None)
        if row is None:
            continue
        row["lines"] = [n for n in row["lines"] if n != no]
        row["takes"] = [[t["from"], t["to"]] for t in _takes([lines[n] for n in row["lines"]], chorus)]
        fewer = {**plan, "sections": sections, "left_out": [*plan["left_out"], {"line": no, "why": "too weak to lead beside its section's lines"}]}
        kept = share(song, [r for r, _ in ranges_of(song, fewer)])
        if kept >= KEEP:
            plan = {**fewer, "share": round(kept, 2), "hook_in_first_drop": _hook_first(material, fewer)}
    return plan


def _first(song, a: float, b: float) -> int | None:
    """The first syllable of the take ``a`` to ``b``, as frames into it."""
    at, end = song.at(a), song.at(b)
    onset = next((o for o in voice._kept(song, "voice")[2] if at <= o < end), None)
    return None if onset is None else int(onset - at)


def _set_back(song, takes: list[dict], bpm: float) -> list[dict]:
    """A take whose stretch moved its first syllable is put back by what it moved, measured on the stretched audio. At most
    ``MOVE_S``: a take stays within the sixteenths the score holds it to."""
    for take in takes:
        a, b = take["take"]
        stretch = take.get("stretch", 1)
        factor = stretch * song.bpm / bpm
        first = _first(song, a, b)
        if first is None or abs(factor - 1) < 1e-3:
            continue
        moved = _shift(voice._kept(song, "voice")[0][int(round(song.at(a))):int(round(song.at(b)))],
                       voice.take(song, "voice", a, b, bpm, stretch), first, factor)
        if moved is not None and abs(moved) >= 0.006 * voice.RATE:
            by = float(np.clip(moved / voice.RATE, -MOVE_S, MOVE_S))
            take["at"] = round(max(take["at"] - by * bpm / 240, 1), 4)
    return takes


def fragments(material, plan: dict, style: str = "house", weak: set | None = None) -> dict:
    """The plan as ``{"sections", "chops", "tracks"}`` that go into a score (the song's own sound only), the voice track with
    the singer's chain of ``style``."""
    song = material.song
    lines = {line["no"]: line for line in song_lines(song)}
    stretch = plan["stretch"]
    takes, chops, tracks, sections, count, groups = [], {}, [], [], {}, []
    for row in plan["sections"]:
        count[row["kind"]] = count.get(row["kind"], 0) + 1
        sections.append({"name": f"{row['kind']} {count[row['kind']]}", "kind": row["kind"], "from": row["from"], "to": row["to"],
                         "energy": {"intro": 0.4, "verse": 0.6, "chorus": 0.75, "build": 0.75, "drop": 0.95, "outro": 0.4}.get(row["kind"], 0.6)})
        at, before = row["from"], len(takes)
        groups.append(before)
        for a, b in row.get("takes", []):
            mine = [lines[no] for no in row["lines"] if a - 1e-6 <= lines[no]["from"] < b]
            lead, bars = _slot({"from": a, "start": mine[0]["start"], "sung": mine[-1]["sung"]}, stretch)
            take = {"take": [a, b], "at": round(max(at + lead, 1), 3), "fade": [0.05, 0.25]}
            takes.append({**take, **({"stretch": stretch} if stretch != 1 else {})})
            at += bars
        if loop := row.get("loop"):
            made = voice_loops.shapes(song, loop, drop=row["to"] if row["kind"] == "build" else row["from"], material=material,
                                      bars=max((b for b in voice_loops.BUILDS if b <= row["to"] - row["from"]), default=4),
                                      variant=(count[row["kind"]] - 1) % 2)
            shape = "build" if row["kind"] == "build" else row.get("shape", "whole then halved")
            part = made.get(shape) or made.get("whole then halved")
            part = part or {"chops": {}, "tracks": []}
            tag = f"{row['kind'][0]}{count[row['kind']]}"
            names = {name: f"{name}_{tag}" for name in part["chops"]}
            chops |= {names[k]: v for k, v in part["chops"].items()}
            for track in part["tracks"]:
                if "part" in track:
                    takes += [p for p in track["play"] if p["at"] + (p["take"][1] - p["take"][0]) <= row["to"]]
                else:
                    tracks.append({**track, "name": names[track["sound"][5:]], "sound": f"chop.{names[track['sound'][5:]]}"})
    takes = _level_takes(song, [takes[a:b] for a, b in zip(groups, [*groups[1:], len(takes)])], list(lines.values()), style, weak)
    takes = _set_back(song, takes, plan["bpm"]) if "bpm" in plan else takes
    if takes:
        chain = voice_chain.singer(style)
        tracks.insert(0, {"name": "voice", "part": "voice", "strip": chain["strip"], "sends": chain["sends"],
                          "play": sorted(takes, key=lambda p: p["at"])})
    return {"sections": sections, "chops": chops, "tracks": tracks}


def _shift(source: np.ndarray, played: np.ndarray, at: float, factor: float, reach_s: float = 0.1) -> float | None:
    """Frames by which ``played`` is late around the syllable at frame ``at`` of ``source``, whose time runs ``factor``
    times as long in ``played``: the best match of the two loudness shapes (1 ms steps); None where either is silent."""
    step = voice._s(0.001)
    a, b = max(int(at) - voice._s(0.1), 0), min(int(at) + voice._s(0.7), len(source))
    if b - a < 10 * step:
        return None
    want = voice._blocks(np.abs(source[a:b].mean(axis=1)), step)
    n = int(round(len(want) * factor))
    want = np.interp(np.arange(n) / factor, np.arange(len(want)), want)
    first, reach = int(round(a * factor / step)), int(reach_s / 0.001)
    got = voice._blocks(np.abs(played.mean(axis=1)), step)
    got = np.pad(got, (reach, reach + n))[first:first + n + 2 * reach]
    want = want - want.mean()
    scores = [float(want @ (part - part.mean())) / (np.linalg.norm(part - part.mean()) + 1e-12)
              for part in (got[k:k + n] for k in range(2 * reach + 1))]
    return float((int(np.argmax(scores)) - reach) * step) if max(scores) > 0 else None


def faults(material, plan: dict, bpm: float, style: str = "house") -> dict:
    """The plan's voice as the desk renders it at ``bpm`` with the singer's chain, and what is measured wrong in it:

    ``takes``        takes of the singer; ``clicks``: cuts with a click the remix's own check would refuse, ``worst_click`` its
                     spike (the limit is 28)
    ``breaths_cut``  ends of takes inside a breath; ``words_cut``: ends where the singer sings
    ``placed_ms``    how far a take's first syllable lands from where the plan puts it: what the stretch moved it (the
                     stretched take against the song, loudness shapes), what it was set back, and where it lies on the
                     rendered track against that take; median and 90th percentile; ``late``: takes 10 ms or more off, as
                     ``(song bar, ms)``. Read before the compressors, which change the shape and not the place
    ``grid_ms``      median distance of that syllable's planned place from the nearest eighth: in the remix, and in the song
    ``jump_db``      level change between lines that follow within a bar: median, largest, how many are over 3 dB, of how many
    ``added_db``     how much of that the remix added: the same lines' change in the song taken off; median and largest
    ``within_db``    the widest spread of level between the takes of one section

    The syllable finder and the breath finder miss soft ones; none of this says how it sounds."""
    from .. import file_check
    from . import render

    song, rate = material.song, voice.RATE
    made = fragments(material, plan, style)
    out = render.render({"bpm": bpm, "bars": plan["bars"], **made}, material)
    takes = sorted((p for t in made["tracks"] if t.get("part") == "voice" for p in t["play"]), key=lambda p: p["at"])
    sung = out.tracks["voice"]
    x, _, onsets = voice._kept(song, "voice")
    breaths, quiet, hop = voice.breaths(x), voice.hush(x, voice.PAUSE_DB), voice._s(0.01)
    beat, new_beat = 60.0 * rate / song.bpm, 60.0 * rate / bpm
    spans, cuts, placed, here, there, late, inside, cut_words = [], set(), [], [], [], [], 0, 0
    for p in takes:
        a, b = p["take"]
        stretch = p.get("stretch", 1)
        start, end = out.at(p["at"]), out.at(p["at"] + (b - a) * stretch)
        spans.append((start, end))
        cuts |= {start, end}
        for edge in (int(round(song.at(a))), int(round(song.at(b)))):
            inside += any(s + voice._s(0.02) < edge < e - voice._s(0.02) for s, e in breaths)
            around = quiet[max(edge - voice._s(0.03), 0) // hop:(edge + voice._s(0.03)) // hop + 1]
            cut_words += bool(len(around)) and not around.any()
        first = next((o for o in onsets if song.at(a) <= o < song.at(b)), None)
        if first is None:
            continue
        factor = stretch * song.bpm / bpm                                     # remix frames to a frame of the song
        planned = out.at(round(p["at"] - a * stretch) + a * stretch)          # a take keeps the song's fraction of a bar
        want = planned + (first - song.at(a)) * factor
        source = x[int(round(song.at(a))):int(round(song.at(b)))]
        plain = voice.take(song, "voice", a, b, bpm, stretch)
        moved = _shift(source, plain, first - song.at(a), factor)
        on_track = _shift(plain, sung[start:end], (first - song.at(a)) * factor, 1.0)
        if moved is None or on_track is None:
            continue
        off = start - planned + moved + on_track
        placed.append(abs(off))
        if abs(off) >= voice._s(0.01):
            late.append((a, round(1000 * off / rate, 1)))
        here.append(abs((want - out.at(1)) / (new_beat / 2) - round((want - out.at(1)) / (new_beat / 2))) * new_beat / 2)
        there.append(abs((first - song.beat0) / (beat / 2) - round((first - song.beat0) / (beat / 2))) * beat / 2)
    clicks, worst, reach = 0, 0.0, voice._s(0.01)
    for cut in sorted(cuts):
        lo = max(cut - rate, 0)
        near = out.mix[lo:cut + rate]
        if len(near) <= 1 << 15:
            continue
        score_ = np.max([file_check.spike_scores(near[:, c].astype(np.float64), rate) for c in (0, 1)], axis=0)
        piece = score_[max(cut - reach - lo, 0):cut + reach - lo]
        peak = float(piece.max()) if len(piece) else 0.0
        clicks, worst = clicks + (peak > file_check.CLICK_LIMIT), max(worst, peak)

    def level(audio: np.ndarray, a: int, b: int) -> float:
        blocks = voice._blocks(audio[a:b].mean(axis=1), hop)
        heard = blocks[~voice.hush(audio[a:b], voice.PAUSE_DB)[:len(blocks)]]
        return 20 * math.log10(float(np.sqrt(np.mean(np.square(heard)))) + 1e-9) if len(heard) else -90.0

    new = [level(sung, *span) for span in spans]
    old = [level(x, int(round(song.at(p["take"][0]))), int(round(song.at(p["take"][1])))) for p in takes]
    near = [k for k in range(len(spans) - 1) if spans[k + 1][0] - spans[k][1] <= 4 * new_beat]
    jumps = [abs(new[k + 1] - new[k]) for k in near]
    added = [abs((new[k + 1] - new[k]) - (old[k + 1] - old[k])) for k in near]
    ms = lambda values: round(1000 * float(np.median(values)) / rate, 1) if values else None
    return {"takes": len(takes), "clicks": int(clicks), "worst_click": round(worst, 1), "breaths_cut": int(inside),
            "words_cut": int(cut_words), "placed_ms": (ms(placed), round(1000 * float(np.percentile(placed, 90)) / rate, 1)) if placed else None,
            "late": late, "grid_ms": (ms(here), ms(there)),
            "jump_db": (round(float(np.median(jumps)), 1), round(max(jumps), 1), sum(j > 3 for j in jumps), len(jumps)) if jumps else None,
            "added_db": (round(float(np.median(added)), 1), round(max(added), 1)) if added else None, "within_db": round(float(max(
                (np.ptp(mine) for s in plan["sections"]
                 if (mine := [v for v, p in zip(new, takes) if v > -80 and s["from"] - 1 <= p["at"] < s["to"] - 1 + 1e-6])), default=0.0)), 1)}


def tool(material, bpm: float = 0, plan: str = "") -> str:
    """Read the whole song's singing and propose vocal plans for a remix at bpm; with plan ("A", "B" or "C") that plan's
    sections, voice takes and loops as JSON for the score."""
    if not bpm:
        raise ValueError("give bpm, the remix's tempo")
    made = plans(material, float(bpm))
    if plan:
        chosen = next((p for p in made if p["name"] == str(plan).upper()), None)
        if chosen is None:
            raise ValueError(f"plan is one of {', '.join(p['name'] for p in made)}")
        return json.dumps(fragments(material, chosen), separators=(",", ":"))
    lines = song_lines(material.song)
    rows = [f"{r['no']}:{r['start']:g}+{r['sung'][-1][1] - r['start']:.1f}" + (f"={r['same_as']}" if r["same_as"] else "")
            + ("".join(f" {w.split(':')[0]}" for w in _weakness(r))) + (f' "{r["said"][:30]}"' if r["said"] else "") for r in lines]
    out = [voice_loops.numbering(material.song), f"THE SINGING: {len(lines)} lines (number:song bar+bars, =n repeats line n). The share is sung time heard, a repeat once.",
           "; ".join(rows), "READINGS: " + "; ".join(f"stretch {r['stretch']} (speed {r['speed']}): {r['words']}" for r in readings(material.song, bpm))]
    for p in made:
        where = " | ".join(f"{s['kind']} {s['from']}-{s['to']}"
                           + (f" lines {','.join(map(str, s['lines']))}" if s.get("lines") else "")
                           + (f" {s['shape']}" if s.get("shape") else "")
                           + (f" loop of song bar {s['loop']['start']:g}" + (f" \"{s['loop']['words'][:30]}\"" if s['loop'].get('words') else "")
                              if s.get("loop") else "") for s in p["sections"])
        gone: dict[str, list] = {}
        for row in p["left_out"]:
            if not row["why"].startswith("repeats"):
                gone.setdefault(row["why"], []).append(row["line"])
        out.append(f"PLAN {p['name']} ({p['idea']}), stretch {p['stretch']}, keeps {p['share']:.0%}, {p['bars']} bars "
                   f"({_clock(_seconds(p, bpm))}): {where}. Left out besides repeats: "
                   + ("; ".join(f"{','.join(map(str, no))} ({why})" for why, no in gone.items()) or "nothing")
                   + (f". TOO LONG for radio: {p['too_long']}" if p.get("too_long") else "")
                   + ("" if p["hook_in_first_drop"] else ". The first drop holds no line of the hook or chorus: put one there"))
    out.append("Ask again with bpm and plan to get its score fragments.")
    return "\n".join(out)
