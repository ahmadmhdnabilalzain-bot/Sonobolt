"""A style's rule whose cure is one fixed step is repaired by the tool and told, never paid for with a turn (DJAI-683; the
lead after the first paid run on a song, where five refusals that named their own cure cost US$5.87).

``repair(score, material, style_faults=None) -> (score, notes)``: the score as the producer or the draft wrote it (its
"bass_line" and the like still in it), each cure the rules' own words name applied, and what was done in words. A cure is
kept only when it leaves fewer lines and none of a new kind; what needs taste stays for him. Nothing is rendered: the rules
are read from the score. The draft uses the same as its last step.

The cures: the "level" a line names; the take a line writes under the singer ("Write: add {...}"), or, where none is clean, a
pad on the score's chords of those bars; two sections that do the same job made one, where they touch."""
from __future__ import annotations

import copy
import json
import math
import re

ROUNDS = 8                  # cures applied at most, one at a time, the rules read after each
PAD, PAD_LEVEL = "pad.warm", -6.0
SHAKER_HZ, CLAP_HZ = 2500, 700          # an old hit this high is hidden by a shaker, this high by a soft clap, lower by neither
COVER_LEVEL, HARD_DB = -3.0, -3.0       # the new hit's level; an old one standing this high gets a hard stroke
_LEVEL = re.compile(r"track '([^']+)'.*write \"level\": (-?\d+(?:\.\d+)?)", re.S)
_TAKE = re.compile(r"Write: add (\{.*\})\s*$", re.S)
_BARE = re.compile(r"^bars (\d+(?:\.\d+)?) to (\d+(?:\.\d+)?): the singer has none of the song's own instruments under them")
_TWICE = re.compile(r"^'([^']+)' \(bars [^)]*\) does the job of '([^']+)' again with nothing new")


def _kinds(lines: list[str]) -> set[str]:
    return {re.sub(r"-?\d+(\.\d+)?", "#", x.split(". Write: add ")[0]) for x in lines}


def _read(score: dict, material) -> list[str]:
    """What the style's rules say of the score written out; [] where it cannot be read (the check says that itself)."""
    from . import agent, score as remix_score, style_rules      # deferred: the agent calls this module

    written = agent.written_out({k: v for k, v in score.items() if k != "bass_line"}, material)
    if not written.get("style") or remix_score.check(written, material.facts()):
        return []
    return style_rules.faults(written, material, line=agent._song_bass(material))


def _named(score: dict, name: str) -> dict | None:
    return next((t for t in score.get("tracks") or [] if isinstance(t, dict) and t.get("name") == name), None)


def _level(score: dict, lines: list[str]) -> list[tuple[dict, str]]:
    """One change a track: the quietest of the levels its lines name."""
    asked: dict[str, float] = {}
    for line in lines:
        if found := _LEVEL.search(line):
            name, level = found.group(1), float(found.group(2))
            asked[name] = min(level, asked.get(name, level))
    out = []
    for name, level in asked.items():
        if _named(score, name) is not None:
            new = copy.deepcopy(score)
            _named(new, name)["level"] = level
            out.append((new, f"the studio wrote level {level:g} on {name!r}"))
    return out


def _take(score: dict, line: str) -> tuple[dict, str] | None:
    """The track a line writes out, added; where the score already holds it, the take goes on it."""
    if not (found := _TAKE.search(line)):
        return None
    try:
        track = json.loads(found.group(1))
    except ValueError:
        return None
    new = copy.deepcopy(score)
    had = _named(new, track["name"])
    if had is None:
        new.setdefault("tracks", []).append(track)
    elif had.get("part") == track.get("part"):
        had.setdefault("play", []).extend(track["play"])
    else:
        new["tracks"].append({**track, "name": f"{track['name']} 2"})
    play = track["play"][0]
    bars = f"song bars {play['take'][0]:g} to {play['take'][1]:g}"
    return new, f"the studio laid {track['name']!r} (the song's {track.get('part')}, {bars}) under the singer"


def _pad(score: dict, line: str) -> tuple[dict, str] | None:
    """A pad on the score's chords where the singer stands alone and no take of the song is clean."""
    if not (found := _BARE.search(line)) or "Write: add" in line or not score.get("chords"):
        return None
    from .pattern_tools import voice_chord          # deferred: it reads the score

    a, b = float(found.group(1)), float(found.group(2))
    chords = sorted((float(bar), name) for bar, name in score["chords"])
    marks = [a, *[bar for bar, _ in chords if a < bar < b], b]
    plays = []
    for start, end in zip(marks, marks[1:]):
        name = ([n for bar, n in chords if bar <= start] or [chords[0][1]])[-1]
        first, last = math.floor(start), math.ceil(end)
        notes = [[1, 1, 16, pitch, 0.6] for pitch in voice_chord(name, "spread")]
        plays.append({"notes": notes, "bars": 1, "from": first, "to": last})
    new = copy.deepcopy(score)
    had = _named(new, "pad under him")
    if had is None:
        sound = next((t["sound"] for t in new.get("tracks") or [] if t.get("role") == "chords" and "sound" in t), PAD)
        new.setdefault("tracks", []).append({"name": "pad under him", "sound": sound, "role": "chords", "level": PAD_LEVEL, "play": plays})
    else:
        had["play"].extend(plays)
    return new, f"the studio held the song's chords on a pad under the singer in bars {a:g} to {b:g}"


def _one(score: dict, line: str) -> tuple[dict, str] | None:
    """Two sections that do the same job and touch, made one."""
    if not (found := _TWICE.search(line)):
        return None
    new = copy.deepcopy(score)
    sections = new.get("sections") or []
    later, earlier = found.group(1), found.group(2)
    a = next((s for s in sections if s.get("name") == earlier), None)
    b = next((s for s in sections if s.get("name") == later), None)
    if a is None or b is None or a.get("to") != b.get("from"):
        return None
    a["to"] = b["to"]
    sections.remove(b)
    return new, f"the studio made {later!r} one with {earlier!r}"


def cover(score: dict, places: list[dict]) -> tuple[dict, str | None]:
    """A new percussion hit laid on each old one no cut removes (``places``: ``hits_out.left``): ``(the score, what was laid
    in words; None where nothing can be)``. Whether it hides the old hit is for the checks to say."""
    hits: dict[str, dict[int, dict[int, str]]] = {}
    low = 0
    for place in places:
        hz = sorted(place["hz"])[len(place["hz"]) // 2]
        if hz < CLAP_HZ:
            low += 1
            continue
        bar, step = divmod(round(float(place["bar"]) * 16), 16)
        steps = hits.setdefault("shaker" if hz >= SHAKER_HZ else "clap", {}).setdefault(bar, {})
        steps[step] = "X" if place["db"] >= HARD_DB or steps.get(step) == "X" else "x"
    if not hits:
        return score, None
    new, count, bars = copy.deepcopy(score), 0, set()
    for kind, sound in (("shaker", "shaker.soft"), ("clap", "clap.afro")):
        if kind not in hits:
            continue
        name = f"{kind} over old hits"
        if (track := _named(new, name)) is None:
            track = {"name": name, "sound": sound, "role": "percussion", "level": COVER_LEVEL, "play": []}
            new.setdefault("tracks", []).append(track)
        for bar, steps in sorted(hits[kind].items()):
            track["play"].append({"pattern": "".join(steps.get(k, ".") for k in range(16)), "from": bar, "to": bar + 1})
            count += len(steps)
            bars.add(bar)
    words = (f"the studio laid {count} new hit{'s' * (count != 1)} (shaker, soft clap) over old drum hits a cut does not remove, in bars "
             f"{', '.join(map(str, sorted(bars)))}")
    return new, words + (f"; {low} too low to hide so" if low else "")


def repair(score: dict, material, style_faults=None, takes: bool = True) -> tuple[dict, list[str]]:
    """See the module. ``style_faults(score, material)``: the rules' lines, the studio's own unless given. Without ``takes``
    no take of the song is laid (a take just taken away stays away): only a pad where the singer is left bare."""
    read, notes = style_faults or _read, []
    if not takes:
        whole = read
        read = lambda s, m: [x.split(". Write: add ")[0] for x in whole(s, m)]      # noqa: E731
    try:
        lines = read(score, material)
        for _ in range(ROUNDS):
            cures = [*_level(score, lines), *filter(None, (cure(score, x) for x in lines for cure in (_take, _pad, _one)))]
            for new, said in cures:
                after = read(new, material)
                if len(after) < len(lines) and _kinds(after) <= _kinds(lines):
                    score, lines = new, after
                    notes.append(said)
                    break
            else:
                break
    except Exception:  # noqa: BLE001 - a score of any shape: what cannot be repaired is said by the check
        return score, notes
    return score, notes
