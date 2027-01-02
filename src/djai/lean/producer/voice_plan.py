"""Which of the song's singing a remix keeps, and where it goes (DJAI-716): read the whole song first, then plan.

``share``       THE way the kept share is counted, for the planner and for the checks alike
``song_lines``  every line of the song between two pauses, with what speaks for and against it
``plans``       two or three vocal plans: lines by section, lines left out and why, the loops of the builds and drops
``check``       what is wrong with a plan; under ``KEEP`` of the singing it is refused
``tool``        the agent's one tool: the reading and the plans, or one plan as score fragments

**The share** is sung time heard in the remix against sung time of the song, a line that comes back counted once: the
lines that sound alike are one group, a group weighs as long as it is first sung, and it counts as heard as far as the
most-heard of its places is. Lines keep their own order within a section; only loops repeat.

**Tempo.** ``speed`` = (remix bpm / song bpm) / stretch. The reading (half, own or double) is the one nearest the singer's
own speed, faster counting double: words cannot be spread when a song is made faster (every phrase must end before the
next), while a slowed song keeps the words' pace and opens holes in the lines.

Limits: a line is what lies between two pauses, not a sentence of the text; two lines count as one when their pitches run
alike, which a spoken or rapped line gives little to judge by. Nothing here has been heard.
"""
from __future__ import annotations

import json
import math

import numpy as np

from . import voice, voice_loops, voice_tune

KEEP = 0.7                       # of the sung time, at the least (the owner: 70 to 80 %)
LINE_BARS = (1.0, 4.0)           # a line is put together of pauses' pieces until it is this long
REST_BARS = 1.0                  # a silence this long ends a line whatever its length
EDGE_BARS = 0.5                  # of the pause on either side that goes with a line
ALIKE = 0.55                     # of the moments either sings, both on the same pitch
FAST, SLOW = 0.15, 0.15          # a voice this much off its own speed is still sung whole
DEFAULT_FORM = (("intro", 8), ("verse", 0), ("build", 8), ("drop", 16), ("verse", 0), ("build", 8), ("drop", 16), ("outro", 8))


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
    cuts = voice.cut_points(song)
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
        line["said"] = " ".join(w["word"] for w in (voice.words_of(song.folder) or []) if words and a <= _bar(song, voice._s(w["start"])) < b) \
            if song.folder else ""
        out.append(line)
    cache["_producer_plan_lines"] = out
    return out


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
        out.append({"stretch": stretch, "speed": round(speed, 2), "words": said})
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


def _verses(kept: list[dict], stretch: float, count: int) -> list[list[dict]]:
    """``kept`` in its order in ``count`` runs of about the same length."""
    need = [_slot(line, stretch)[1] for line in kept]
    total, out, at = sum(need), [[] for _ in range(count)], 0
    for line, bars in zip(kept, need):
        out[min(int((at + bars / 2) * count / max(total, 1)), count - 1)].append(line)
        at += bars
    return out


def _plan(name: str, idea: str, song, reading: dict, kept: list[dict], left: list[tuple[dict, str]], loops: list[dict], form) -> dict:
    stretch = reading["stretch"]
    runs = _verses(kept, stretch, max(sum(kind == "verse" for kind, _ in form), 1))
    sections, at, verse, drop, build = [], 1, 0, 0, 0
    for kind, bars in form:
        row = {"kind": kind, "from": at}
        if kind == "verse":
            row["lines"] = [line["no"] for line in runs[verse]]
            bars = max(bars, 8 * math.ceil(sum(_slot(line, stretch)[1] for line in runs[verse]) / 8), 8)
            verse += 1
        elif kind in ("build", "drop") and loops:
            # the drop sings the best line; the second build loops another one
            row["loop"] = loops[(build if kind == "build" else 0) % len(loops)]
            build, drop = build + (kind == "build"), drop + (kind == "drop")
        row["to"] = at = at + bars
        sections.append(row)
    plan = {"name": name, "idea": idea, "stretch": stretch, "speed": reading["speed"], "words": reading["words"],
            "sections": sections, "left_out": [{"line": line["no"], "why": why} for line, why in left]}
    plan["share"] = round(share(song, [r for r, _ in ranges_of(song, plan)]), 2)
    return plan


def ranges_of(song, plan: dict) -> list[tuple[tuple[float, float], str]]:
    """``((from, to) song bars, what plays it)`` of all the singing a plan uses."""
    lines = {line["no"]: line for line in song_lines(song)}
    out = []
    for section in plan["sections"]:
        out += [((lines[no]["from"], lines[no]["to"]), section["kind"]) for no in section.get("lines", [])]
        if loop := section.get("loop"):
            if section["kind"] == "drop":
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
    return [{k: found[k] for k in ("from", "to", "start", "why")} for found, _ in out]


def plans(material, bpm: float, form=DEFAULT_FORM) -> list[dict]:
    """Two or three vocal plans for a remix at ``bpm``, each holding; ``form``: ``[(kind, bars)]``, a verse's bars 0 to
    let its lines say."""
    song = material.song
    lines = song_lines(song)
    for line in lines:
        line["again"] = sum(other["same_as"] == line["no"] for other in lines)
    first = [line for line in lines if line["same_as"] is None]
    repeats = [(line, f"repeats line {line['same_as']}") for line in lines if line["same_as"] is not None]
    loops = _loops(material)
    ways = readings(song, bpm)
    best = ways[0]
    out = []

    def without(target: float, reading: dict) -> tuple[list[dict], list]:
        """The first places of every line, the least worth left out while the share stays over ``target``."""
        kept, left = list(first), []
        looped = [(loop["from"], loop["to"]) for loop in loops[:1]]
        for line in sorted(first, key=_worth):
            fewer = [other for other in kept if other is not line]
            if share(song, [(o["from"], o["to"]) for o in fewer] + looped) < target:
                continue
            kept = fewer
            why = _weakness(line)
            if reading["speed"] > 1 + FAST:
                why.append(f"the words would run {reading['speed'] - 1:.0%} fast")
            left.append((line, ", ".join(why) or "to make room: the least of what is left"))
        return kept, sorted(left, key=lambda pair: pair[0]["no"])

    out.append(_plan("A", "the whole story: every line once", song, best, first, repeats, loops, form))
    kept, left = without(0.78, best)
    out.append(_plan("B", "tighter: the weakest lines go", song, best, kept, left + repeats, loops, form))
    other = next((w for w in ways[1:] if w["speed"] <= 1.3), None)
    reading = other if best["speed"] > 1 + FAST and other else best
    kept, left = without(KEEP, reading)
    idea = (f"{'half' if reading['stretch'] == 2 else 'double' if reading['stretch'] == 0.5 else 'own'} reading, as few lines as the owner allows"
            if reading is not best else "the fewest lines allowed: most room for the new rhythm")
    out.append(_plan("C", idea, song, reading, kept, left + repeats, loops, form))
    return [plan for plan in out if not check(plan, song)]


def fragments(material, plan: dict) -> dict:
    """The plan as ``{"sections", "chops", "tracks"}`` that go into a score (the song's own sound only)."""
    song = material.song
    lines = {line["no"]: line for line in song_lines(song)}
    stretch = plan["stretch"]
    takes, chops, tracks, sections, count = [], {}, [], [], {}
    for row in plan["sections"]:
        count[row["kind"]] = count.get(row["kind"], 0) + 1
        sections.append({"name": f"{row['kind']} {count[row['kind']]}", "kind": row["kind"], "from": row["from"], "to": row["to"],
                         "energy": {"intro": 0.4, "verse": 0.6, "build": 0.75, "drop": 0.95, "outro": 0.4}.get(row["kind"], 0.6)})
        at = row["from"]
        for no in row.get("lines", []):
            lead, bars = _slot(lines[no], stretch)
            take = {"take": [lines[no]["from"], lines[no]["to"]], "at": round(max(at + lead, 1), 3), "fade": [0.05, 0.25]}
            takes.append({**take, **({"stretch": stretch} if stretch != 1 else {})})
            at += bars
        if loop := row.get("loop"):
            made = voice_loops.shapes(song, loop, drop=row["to"] if row["kind"] == "build" else row["from"], material=material,
                                      bars=max((b for b in voice_loops.BUILDS if b <= row["to"] - row["from"]), default=4),
                                      variant=(count[row["kind"]] - 1) % 2)
            part = made.get("build" if row["kind"] == "build" else "whole then halved")
            if not part:
                continue
            tag = f"{row['kind'][0]}{count[row['kind']]}"
            names = {name: f"{name}_{tag}" for name in part["chops"]}
            chops |= {names[k]: v for k, v in part["chops"].items()}
            for track in part["tracks"]:
                if "part" in track:
                    takes += [p for p in track["play"] if p["at"] + (p["take"][1] - p["take"][0]) <= row["to"]]
                else:
                    tracks.append({**track, "name": names[track["sound"][5:]], "sound": f"chop.{names[track['sound'][5:]]}"})
    if takes:
        tracks.insert(0, {"name": "voice", "part": "voice", "play": sorted(takes, key=lambda p: p["at"])})
    return {"sections": sections, "chops": chops, "tracks": tracks}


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
    out = [f"THE SINGING: {len(lines)} lines (number:song bar+bars, =n repeats line n). The share is sung time heard, a repeat once.",
           "; ".join(rows), "READINGS: " + "; ".join(f"stretch {r['stretch']} (speed {r['speed']}): {r['words']}" for r in readings(material.song, bpm))]
    for p in made:
        where = " | ".join(f"{s['kind']} {s['from']}-{s['to']}"
                           + (f" lines {','.join(map(str, s['lines']))}" if s.get("lines") else "")
                           + (f" loop of song bar {s['loop']['start']:g}" if s.get("loop") else "") for s in p["sections"])
        gone: dict[str, list] = {}
        for row in p["left_out"]:
            if not row["why"].startswith("repeats"):
                gone.setdefault(row["why"], []).append(row["line"])
        out.append(f"PLAN {p['name']} ({p['idea']}), stretch {p['stretch']}, keeps {p['share']:.0%}: {where}. Left out besides repeats: "
                   + ("; ".join(f"{','.join(map(str, no))} ({why})" for why, no in gone.items()) or "nothing"))
    out.append("Ask again with bpm and plan to get its score fragments.")
    return "\n".join(out)
