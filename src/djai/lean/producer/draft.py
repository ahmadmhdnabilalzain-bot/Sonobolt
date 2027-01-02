"""Draft: one whole score from what the other tools answer (DJAI-683). It joins; it picks nothing of its own.

    python -m djai.lean.producer.draft FOLDER --style house [--form "built drops"] [--variant piano] [--bpm B] [--seed N] --out OUT.json

``draft(material, style, form=None, variant=None, bpm=None, seed=0)`` gives ``{"score", "choices", "not_known"}``. Each line of
``choices`` is ``{"what", "tool", "answer", "tracks"}``; a line of ``not_known`` is ``{"what", "tool", "why"}``: a tool gave
nothing, and the score holds its documented default there or nothing. The producer changes this draft instead of writing a
score from nothing; checks and renders judge it. OUT.choices.txt holds the two lists.

Who answers what: tempo and drum, chord, master tables ``styles``; sections, takes and what plays ``forms``; kick
``kick_choice``; clap, hat and percussion sounds and the numbers groove and fills are drawn with ``drum_sets``, so that two
songs do not get the same drums; hats and percussion ``drum_groove``; the region's rhythm ``rhythm_choice``; bass ``"bass_line"``; builds
the build proposer (``buildups_fit``: only builds that pass on this song); borders ``section_turns``; the recording's strip ``style_rules``. The chords are the song's own, read where its
takes lie.

Limits: where a style names several patterns for one energy the first in its file is taken, since no tool chooses among
them. Nothing here was heard, and a draft is not a finished remix.
"""
from __future__ import annotations

import argparse
import copy
import inspect
import json
import math
import re
import sys
import time
from pathlib import Path

from . import agent, bass_line, buildups_fit, checks, chord_body, devices_presets, drum_sets, engineer, forms, hook_part, kick_choice, lead_level, pattern_tools, render, rhythm_choice, score as scores, short_score, sound_registry, style_rules, styles, tone_sets

BOUND_S = 600.0                   # the time a draft may take; over it is a named fault, never a different score
PHRASED = "bass.log"              # a style whose bass is a log drum plays its own phrases, not the song's bass line
LOWEST = 28                       # E1: the lowest note of a phrased bass
LONG_MIX_IN, MIX_BARS = 16, 8     # a mix-in this long has the low end from its ninth bar (the lead's rule on the owner's wish)
MIX_IN_SOFT = 0.85                # how hard the log drum knocks there against its usual (our judgement)
SUNG_ENERGY = 0.4                 # the quietest phrase a section with a bass takes (our judgement)
KICK = kick_choice.choose
OFFERS = buildups_fit.offers
DRUM_NAMES = {"kick": "kick", "snare": "clap"}


def _load(folder):
    from . import material      # deferred: slow

    return material.load(folder)


class _Said:
    """The choices and the gaps as they come, and track names kept one each."""

    def __init__(self):
        self.choices, self.not_known, self.tracks = [], [], []
        self.bass = False               # the song's bass as the style rules read it: not yet read
        self.until = time.monotonic() + BOUND_S

    def timed(self) -> None:
        """Every step does a fixed amount of work, so a busy machine drafts the same score; only the time is said."""
        if time.monotonic() >= self.until:
            self.gap("time", "draft", f"the draft ran over its {BOUND_S / 60:g} minutes; nothing was left out for it")

    def add(self, track: dict) -> str:
        name, k = track["name"], 2
        while any(t["name"] == name for t in self.tracks):
            name, k = f"{track['name']} {k}", k + 1
        self.tracks.append({**track, "name": name})
        return name

    def chose(self, what: str, tool: str, answer, tracks: list | None = None) -> None:
        self.choices.append({"what": what, "tool": tool, "answer": str(answer), "tracks": tracks or []})

    def gap(self, what: str, tool: str, why) -> None:
        line = {"what": what, "tool": tool, "why": str(why)}
        if line not in self.not_known:
            self.not_known.append(line)


LEAD_IN_S = 0.01                # a take begins this long before the word it starts on, so the fade-in takes none of it


def _on_the_one(material, plan: dict) -> None:
    """A drop's sung line begins at the drop's bar 1: the silence before it is cut, a pickup stands in the hole before, and
    where the line ends more than a bar early it comes again. A take in double or half time ("stretch": remix bars a song
    bar) is placed by the count the forms laid it on, ``k`` bars to each of the song's."""
    for s in plan["sections"]:
        sung = sorted((t for t in s["takes"] if t["part"] == "voice"), key=lambda t: t["at"])
        if s["kind"] != "drop" or s.get("voice") == "chops" or not sung:
            continue
        k = sung[0].get("stretch", 1)
        on = lambda x: (x - 1) * k + 1                  # a song bar in that count, and back
        back = lambda x: (x - 1) / k + 1
        take = sung[0]["take"]
        begin, over = on(take[0]), on(take[1])
        lead = LEAD_IN_S * material.bpm / 240 * k
        onset = next((x for x, y in sorted(material.phrases) if y > take[0] + 1e-6 and x < take[1] - 1e-6), None)
        onset = None if onset is None else on(onset)
        first = begin if onset is None else max(begin, onset)
        down = math.ceil(first - 0.5)                   # a line that starts late in a bar is a pickup to the next one
        start = first if first < down else max(begin, down)
        if onset is not None and onset > begin - lead and first - start < lead:      # begun on a word: a breath before it
            start = first - lead
        at = max(round(s["from"] + start - down, 4), 1)
        moved = (at - start) - (sung[0]["at"] - begin)       # whole bars: every other take keeps its place in the bar
        sung[0]["take"], sung[0]["at"] = [round(back(start), 4), take[1]], at
        for t in sung[1:]:
            t["at"] = round(t["at"] + moved, 4)
        end = max(t["at"] + (t["take"][1] - t["take"][0]) * k for t in sung)
        if s["to"] - end > 1 and over - down > 0.5:
            again = max(begin, down)
            while s["to"] - (end := math.ceil(end - 1e-6)) > 1:
                last = min(over, again + s["to"] - end)
                s["takes"].append({**sung[0], "take": [round(back(again), 4), round(back(last), 3)], "at": end + max(again - down, 0)})
                end += last - down


SIXTEENTH = 1 / 16


def _on_the_grid(rows: list, singer: bool) -> list:
    """The pieces of one part of the recording as they can be played: the music's edges lie on the song's sixteenths (the
    singer's stay, with the breath before a word), a piece shorter than a sixteenth is joined to the one it goes on from or
    into, else left out, and each stands at the song's own place in the bar."""
    pieces = []
    for p in sorted(rows, key=lambda p: p.get("at", p.get("from", 0))):
        if "take" in p:
            (a, b), k, at = p["take"], p.get("stretch", 1), p["at"]
            if not singer:
                x, y = round(a * 16) * SIXTEENTH, round(b * 16) * SIXTEENTH
                a, b, at = x, y, at + (x - a) * k
            p = {**p, "take": [round(a, 4), round(b, 4)], "at": round(round((at - a * k) * 16) * SIXTEENTH + a * k, 4)}
        pieces.append(p)
    length = lambda p: (p["take"][1] - p["take"][0]) * p.get("stretch", 1)
    goes_on = lambda p, q: ("take" in p and "take" in q and p.get("stretch", 1) == q.get("stretch", 1)
                            and abs(p["take"][1] - q["take"][0]) < 1e-3 and abs(p["at"] + length(p) - q["at"]) < 1e-3)
    out = []
    for i, p in enumerate(pieces):
        if "take" not in p or length(p) >= SIXTEENTH - 1e-9:
            out.append(p)
        elif out and goes_on(out[-1], p):
            out[-1] = {**out[-1], "take": [out[-1]["take"][0], p["take"][1]]}
        elif i + 1 < len(pieces) and goes_on(p, pieces[i + 1]):
            pieces[i + 1] = {**pieces[i + 1], "take": [p["take"][0], pieces[i + 1]["take"][1]], "at": p["at"]}
    return out


def _laid_clear(said: _Said, material, s: dict) -> list[dict]:
    """A section's takes as they may be laid: each take of the song's music read whole, as the check will read it
    (``forms.clear_under``: a higher high-pass, else the bars with old drums left out). The edges are on the grid by now."""
    if material is None:
        return s["takes"]
    out = []
    for t in s["takes"]:
        light = next(d["highpass"] for d in style_rules.LIGHT_STRIP if d["kind"] == "eq") if "lead" in s["plays"] else None
        got = forms.clear_under(material, t, light)
        if not got and t["take"][1] > 1:
            said.gap(f"take of the song at bar {t['at']:g}", "material", f"song bars {t['take'][0]:g} to {t['take'][1]:g} of the "
                     "song's music hold old drums under every high-pass: left out there")
        out += got
    return out


def _takes(said: _Said, plan: dict, material=None) -> tuple[list, list]:
    """The form's takes as tracks: the singer (his lines and his chops in a drop), the song's tune where it leads, the song under the singer."""
    rows, hook_takes = {}, []
    for s in plan["sections"]:
        for t in _laid_clear(said, material, s):
            if t["take"][0] < 1:            # a pickup from before the song's first bar: the take begins at bar 1, in its place
                a, b = t["take"]
                if b <= 1:
                    continue
                t = {**t, "take": [1, b], "at": round(t["at"] + (1 - a) * t.get("stretch", 1), 3)}
            clip = {k: v for k, v in t.items() if k not in ("part", "highpass")}
            cut = t.get("highpass")
            if t["part"] == "voice" and s["kind"] in ("build", "drop") and material is not None \
                    and t["take"][1] - t["take"][0] <= 1 + 1e-6 and not hook_part.sung_there(material, *t["take"]):
                what = f"loop of the singer at bar {s['from']:g}"
                if not any(x["what"] == what for x in said.not_known):          # once a section, not once a repeat
                    said.gap(what, "material", f"song bars {t['take'][0]:g} to {t['take'][1]:g}: he hardly sings there; not looped")
                continue
            if t["part"] == "voice":
                chop = (t["take"][1] - t["take"][0]) * t.get("stretch", 1) <= 1 + 1e-6
                key = (("voice chops" if chop else "voice in drops") if s["kind"] == "drop" else "voice", t["part"], "voice")
            elif "lead" in s["plays"]:
                key = ("hook", t["part"], "lead")
                hook_takes.append(clip)
            else:
                key = ("song under him" if t["part"] in ("melody", "music") else t["part"], t["part"], "song")
            if cut:                                             # the form cleans this take: a track of its own
                key = (f"{key[0]} above {cut:g} Hz", key[1], key[2], cut)
            rows.setdefault(key, []).append(clip)
    names = []
    for (name, part, role, *cut), plays in rows.items():
        track = {"name": name, "part": part, "role": role, "play": plays}
        if role == "lead":                                  # the recording stays light; a higher cut of the form's holds
            track["strip"] = [dict(d) for d in style_rules.LIGHT_STRIP]
            if cut:
                track["strip"][0]["highpass"] = max(cut[0], track["strip"][0]["highpass"])
        elif cut:
            track["strip"] = [{"kind": "eq", "highpass": cut[0]}]
        names.append(said.add(track))
    said.chose("takes", "form", f"{sum(len(v) for v in rows.values())} takes of the song", names)
    if hook_takes:
        said.chose("recorded hook's chain", "style_rules", "its light strip", ["hook"])
    return hook_takes, [p for (_, _, role, *_cut), plays in rows.items() if role == "voice" for p in plays]


def _under(plan: dict):
    """The song bar heard at a remix bar, from the form's takes (the singer's first); the last one where nothing plays."""
    takes = [(t["take"], t["at"], t.get("stretch", 1)) for s in plan["sections"]
             for t in sorted(s["takes"], key=lambda t: t["part"] != "voice")]

    def at(bar: float):
        here = next((a + (bar - to) / stretch for (a, b), to, stretch in takes if to <= bar < to + (b - a) * stretch), None)
        if here is None:
            before = [(to + (b - a) * stretch, b) for (a, b), to, stretch in takes if to + (b - a) * stretch <= bar]
            here = max(before)[1] if before else None
        return here

    return at


FOREIGN_SHARE = 0.1               # of the song: a chord outside the key that sounds less than this was misread (our judgement)


def _heard_in_key(said: _Said, material):
    """The song with the chord readings that cannot be its own taken out: fewer than two of the chord's notes lie in the
    key's scale and it sounds under ``FOREIGN_SHARE`` of the song. The chord before is held there; a loop of the singer at
    such a place would else hold the misread chord for whole drops."""
    rows, words = list(material.chords or []), str(getattr(material, "key", "") or "").split()
    scale = pattern_tools.SCALES.get(" ".join(words[1:]).lower()) if len(words) > 1 else None
    if not rows or scale is None or any(c % 100 for c in scale):
        return material
    tonic = pattern_tools._chord(words[0])[0]
    inside = {(tonic + c // 100) % 12 for c in scale}
    if words[-1].lower() == "minor":
        inside.add((tonic + 11) % 12)                                          # the raised seventh, as in its V chord

    def foreign(name: str) -> bool:
        try:
            root, steps, _ = pattern_tools._chord(name)
        except ValueError:
            return False
        return sum((root + step) % 12 in inside for step in sorted({x % 12 for x in steps})[:3]) < 2

    ends = [where for where, _ in rows[1:]] + [material.bars + 1]
    long = {name: sum(end - where for (where, n), end in zip(rows, ends) if n == name) for _, name in rows}
    wrong = {name for name in long if foreign(name) and long[name] < FOREIGN_SHARE * material.bars}
    if not wrong:
        return material
    held, out = next((name for _, name in rows if name not in wrong), None), []
    for where, name in rows:
        if name in wrong:
            said.gap("chords", "material", f"song bar {where:g} reads {name}, outside {material.key} and seldom heard: taken "
                     "as misread, the chord before it is held")
            name = held
        held = name
        if name is not None:
            out.append([where, name])
    own = copy.copy(material)
    own.chords = out
    return own


def _in_key(said: _Said, material):
    """The song with no chord note the checks would refuse: a tone outside the key that the song does not sound in that bar
    (the checks' own reading) is not written. Such a third leaves an open fifth, another such tone the triad, such a bass
    none. Held chords, pads, drop chords and build pulses are all written from these."""
    rows = sorted(material.chords or [], key=lambda c: c[0])
    inside = checks.key_pcs(material) if rows else None
    if inside is None:
        return material
    # the song played straight through, a remix bar a song bar, so that the checks' one reading can be asked
    straight = {"tracks": [{"name": "song", "part": "music", "play": [{"take": [1, material.bars + 1], "at": 1}]}]}
    read, unread = {}, []

    def there(pc: int, bar: float) -> bool:
        if pc in inside:
            return True
        try:
            return checks._the_songs_own(straight, material, bar, pc, read)
        except Exception as exc:  # noqa: BLE001 - what cannot be read changes no chord, and that is said
            if not unread:
                said.gap("chords in key", "checks", exc)
                unread.append(1)
            return True

    def mended(name: str, bar: float) -> str:
        try:
            root, steps, low = pattern_tools._chord(name)
        except ValueError:
            return name
        head, _, over = name.partition("/")
        letter, tones = re.match(r"[A-G][#b]?", head)[0], {s % 12 for s in steps}
        out = {t for t in tones if not there((root + t) % 12, bar)}
        if out & {3, 4}:
            head = f"{letter}5"
        elif out and not out & {0, 6, 7, 8}:                # an added tone: the triad under it stays
            head = letter + ("m" if 3 in tones else "" if 4 in tones else "5")
        return f"{head}/{over}" if low is not None and there(low, bar) else head

    ends = [where for where, _ in rows[1:]] + [material.bars + 1]
    out, changed = [], {}
    for (where, name), end in zip(rows, ends):
        at = where
        while at < end - 1e-6:
            stop = min(end, math.floor(at) + 1)
            here = mended(name, (at + stop) / 2)
            if here != name:
                changed.setdefault((here, name), []).append(at)
            if at == where or out[-1][1] != here:
                out.append([at, here])
            at = stop
    if not changed:
        return material
    said.chose("chords in key", "checks", "; ".join(
        f"{new} for {name} at song bar{'s' if len(bars) > 1 else ''} {', '.join(f'{b:g}' for b in bars[:8])}"
        f"{f' and {len(bars) - 8} more' if len(bars) > 8 else ''}" for (new, name), bars in changed.items())
        + ": the note left out lies outside the key and is not heard there")
    own = copy.copy(material)
    own.chords = out
    return own


def _chords(said: _Said, material, plan: dict) -> list:
    """The song's own chord where each take lies, half a bar at a time; where nothing of the song plays, the last is held."""
    if not material.chords:
        said.gap("chords", "material", "no chords were read for this song")
        return []
    takes = [(t["take"], t["at"], t.get("stretch", 1)) for s in plan["sections"]
             for t in sorted(s["takes"], key=lambda t: t["part"] != "voice")]
    out, last = [], material.chords[0][1]
    for half in range(2, 2 * plan["bars"] + 2):
        bar = half / 2
        here = next((a + (bar - at) / stretch for (a, b), at, stretch in takes if at <= bar < at + (b - a) * stretch), None)
        if here is not None:
            before = [name for where, name in material.chords if where <= here + 1e-6]
            last = before[-1] if before else material.chords[0][1]
        if not out or out[-1][1] != last:
            out.append([int(bar) if bar == int(bar) else bar, last])
    if not any(c["what"] == "chords" for c in said.choices):
        said.chose("chords", "material", "the song's own chords where its takes lie")
    return out


def _degree(chord: str, degree: str) -> int:
    """The note of a phrase's chord degree over a chord: the root between E1 and Eb2, a minor third or flat seventh only where
    the chord has one, and no step down under E1."""
    named = chord[:2] if chord[1:2] in ("#", "b") else chord[:1]
    rest = chord[len(named):]
    minor = rest.startswith("m") and not rest.startswith("maj")
    root = LOWEST + (scores.midi(f"{named}2") - LOWEST) % 12
    step = degree.removeprefix("-")
    if rest.startswith("5") and step in ("3", "b3"):        # an open fifth has no third to play
        step = "5"
    step = "3" if step == "b3" and not minor else "7" if step == "b7" and "maj7" in rest else step
    note = root + styles.DEGREES.index(step)
    return note - 12 if degree.startswith("-") and note - 12 >= LOWEST else note


def _enters(plan: dict) -> float | None:
    """The bar at which the low end comes into a mix-in of ``LONG_MIX_IN`` bars or more (the owner wants it running through
    the song; a DJ mixes over the first eight), else None."""
    first = []
    for s in plan["sections"]:
        if s.get("job") != "mix-in":
            break
        first.append(s)
    return first[0]["from"] + MIX_BARS if first and first[-1]["to"] - first[0]["from"] >= LONG_MIX_IN else None


def _phrased_bass(said: _Said, table, material, plan: dict, chords: list, rows: list) -> str:
    """The bass of a style that writes it from its own phrases (amapiano's log drum): one track, in every section with a bass
    a phrase of its energy over the score's chords, none in a build, the bars before a drop left empty. Which phrase comes
    where is the song's own number, so that two songs do not knock alike; the last drop takes the "last drop" phrase. In a long
    mix-in it enters at the ninth bar with its thinnest phrase, soft, and that section's row in ``rows`` says so. The track's
    name."""
    number, gap = styles._number(material), int(table.bass.get("out_before_drop", 0))
    played = [s for s in plan["sections"] if "bass" in s["plays"] and s["kind"] != "build"]
    last = next((s for s in reversed(played) if s["kind"] == "drop"), None)
    heard = [(at, name) for at, name in chords if name != "N"] or [(1, "C")]
    plays, used = [], []
    enter = _enters(plan)
    thinnest = min((c for c in table.patterns("bass", SUNG_ENERGY) if c.name != "tease"),
                   key=lambda c: len(c.notes) / c.bars, default=None)
    low = [s for s in plan["sections"] if enter and thinnest and s.get("job") == "mix-in" and "bass" not in s["plays"] and s["to"] > enter]
    for s in sorted(low + played, key=lambda s: s["from"]):
        k = next((i for i, x in enumerate(played) if x is s), 0)
        soft, a = (MIX_IN_SOFT, max(s["from"], enter)) if any(x is s for x in low) else (1.0, s["from"])
        energy = max(s["energy"], SUNG_ENERGY)          # a quiet break still has the singer over it: a verse phrase, no tease
        found = table.patterns("bass", energy) or table.patterns("bass", 0.6)
        solo = [c for c in found if s is last and c.name.startswith("last drop")]
        rest = [c for c in found if not c.name.startswith("last drop")] or found
        clip = thinnest if soft < 1 else solo[0] if solo else rest[(number + k) % len(rest)]
        bars = s["to"] - a
        before_drop = s["kind"] != "drop" and any(n["from"] == s["to"] and n["kind"] == "drop" for n in plan["sections"])
        end = bars - (gap if before_drop else 0)
        notes = []
        for bar in range(end):
            for b, step, length, degree, velocity in clip.notes:
                if (b - 1) % clip.bars == bar % clip.bars:
                    at = a + bar + (step - 1) / 16
                    chord = next((name for where, name in reversed(heard) if where <= at + 1e-6), heard[0][1])
                    notes.append([bar + 1, step, min(length, (end - bar) * 16 - step + 1), _degree(chord, degree), round(velocity * soft, 2)])
        if notes:
            plays.append({"notes": notes, "bars": bars, "from": a, "to": s["to"]})
            used.append(f"{s['name']}: {clip.name}" + (f" from bar {a:g}, soft" if soft < 1 else ""))
            if soft < 1:
                next(r for r in rows if r["from"] == s["from"])["why"] = f"the low end comes in at bar {a:g} (bar 9 of the mix-in), thin"
    sound = _sound(said, table.bass["sound"], "bass sound", scores.USUAL_NOTES["bass"])
    name = said.add({"name": "log drum" if sound.startswith(PHRASED) else "bass", "sound": sound, "role": "bass", "play": plays})
    said.chose("bass", "style", "; ".join(used), [name])
    return name


def _level_bass(said: _Said, material, score: dict, name: str) -> None:
    """The phrased bass is levelled section by section from the low end between the kicks, as the studio's own bass is."""
    try:
        made, done = bass_line.levelled(agent.written_out(score, material), material, names=(name,))
    except Exception as exc:  # noqa: BLE001 - no render, no level from it
        said.gap("bass level", "bass_line", exc)
        return
    got = next((t for t in made["tracks"] if t["name"] == name and "moves" in t), None)
    if got is None:
        said.gap("bass level", "bass_line", "; ".join(done) or "nothing to level")
        return
    next(t for t in said.tracks if t["name"] == name).update(moves=got["moves"], why=got["why"])
    said.chose("bass level", "bass_line", "; ".join(done), [name])


LEVEL = _level_bass


def _sound(said: _Said, name: str, what: str, usual: str) -> str:
    known = sound_registry.sounds().get(name)
    if known is not None and known.ready():
        return name
    why = f"the style names only the family {name!r}" if known is None else f"the recordings of {name!r} are not on this machine"
    said.gap(what, "style", f"{why}; the score's usual sound {usual!r} is written")
    return usual


def _beat(said: _Said, table, plan: dict, beat: list, heard: list, kick_sound: str | None, groove, drums: dict) -> list:
    """Kick and clap from the style's patterns; hats and percussion from the groove tool, section by section."""
    rows, levels = {}, {}
    for s in beat:
        for role in ("kick", "snare"):
            if role not in s["plays"]:
                continue
            found = table.patterns(role, s["energy"])
            if not found:
                said.gap(f"{role} pattern", "style", f"no {role} pattern for the energy {s['energy']:g}")
                continue
            key = (role, found[0].sound, found[0].name)
            levels[key] = float(getattr(found[0], "level", 0) or 0)
            rows.setdefault(key, []).append({"pattern": found[0].pattern, "from": s["from"], "to": s["to"]})
    for role in ("kick", "snare"):
        mine = {key: plays for key, plays in rows.items() if key[0] == role}
        if not mine:
            continue
        family = next(iter(mine))[1]
        own = kick_sound if role == "kick" else _ready(drums["sounds"]["clap"])
        sound = own or _sound(said, family, f"sound {family}", scores.USUAL_DRUM[role])
        level = next((levels[key] for key in mine if levels.get(key)), 0.0)          # the style's own, where its row names one
        name = said.add({"name": DRUM_NAMES[role], "sound": sound, "play": [p for plays in mine.values() for p in plays],
                         **({"level": level} if level else {})})
        said.chose(f"{DRUM_NAMES[role]} pattern", "style", ", ".join(sorted({key[2] for key in mine})), [name])
        if role == "snare" and (layer := _ready(drums["sounds"].get("layer", ""))):     # a clap and a snare as one backbeat
            under = next(t for t in said.tracks if t["name"] == name)
            under["level"] = drum_sets.LAYER_DB
            said.chose("backbeat layer", "drum_sets", f"{layer} under the clap, no hats: the two carry the drop's drums",
                       [said.add({**under, "name": "snare layer", "sound": layer})])
    shake = _ready(drums["sounds"]["shaker"]) if "shaker" in drums["sounds"] else None
    rows = []
    for s in beat if shake else []:         # a style whose shaker is its signature: its own row, on the set's shaker
        found = [p for p in table.patterns("hats", s["energy"]) if "shaker" in p.sound]
        if found and {"hats", "percussion"} & set(s["plays"]):
            rows.append({"pattern": found[drums["groove_seed"] % len(found)].pattern, "from": s["from"], "to": s["to"]})
    if rows:
        asked = _asks(shake)
        name = said.add({"name": "shaker", "sound": shake, "role": "hats", "play": rows, **({} if asked is None else {"level": asked}),
                         **({"swing": drums["swing"]} if drums["swing"] else {})})
        said.chose("shaker", "drum_sets", f"{shake} on the style's shaker rows", [name])
    names = []
    for i, s in enumerate(beat, 1):
        if "layer" in drums["sounds"] or not {"hats", "percussion"} & set(s["plays"]):
            continue
        sung = [[int(a), round((a % 1) * 16) + 1] for a, _ in heard if s["from"] <= a < s["to"]]
        try:
            made = groove(table.name, s["from"], s["to"], voice=sung or None, seed=drums["groove_seed"], busy=drums["busy"],
                          different=drums["different"])
        except Exception as exc:  # noqa: BLE001 - a tool that cannot answer is said, the rest is still drafted
            said.gap(f"hats {s['name']}", "drum_groove", exc)
            continue
        names += [said.add(_of_the_set({**t, "name": f"{t['name']} {i}"}, drums)) for t in made]
    if names:
        said.chose("hats and percussion", "drum_groove", f"{len(names)} tracks, section by section", names)
    return [t for t in said.tracks if t["name"] in {*DRUM_NAMES.values(), "shaker", "snare layer", *names}]


def _asks(name: str) -> float | None:
    """The level a sound's own words ask to be written with it (a recorded kit piece that is loud as it comes), else None."""
    known = sound_registry.sounds().get(name)
    found = known and re.search(r'write "level": (-?\d+)', known.words)
    return float(found[1]) if found else None


def _ready(name: str) -> str | None:
    known = sound_registry.sounds().get(name)
    return name if known is not None and known.ready() else None


def _of_the_set(track: dict, drums: dict) -> dict:
    """A groove track on the set's sound for that piece; hats and percussion take the song's swing, the open hat stays straight."""
    piece = str(track.get("sound", "")).rsplit("_", 1)[-1]
    if piece not in ("hat", "openhat", "perc"):
        return track
    swung = {"swing": drums["swing"]} if drums["swing"] and piece != "openhat" else {}
    return {**track, "sound": _ready(drums["sounds"][piece]) or track["sound"], **swung}


def _rhythm(said: _Said, material, style: str, bpm: float, sections: list) -> None:
    try:
        heard = material.take("drums", 1, material.bars + 1, material.bpm)
        beat = rhythm_choice.read_beat(heard, material.rate, material.bpm)
        origin = rhythm_choice.origin_of(material.words, material.maqam)
        found = rhythm_choice.placed(rhythm_choice.propose(beat, bpm, style, origin, 1), sections)
    except Exception as exc:  # noqa: BLE001 - no drums to read, or no rhythm for them
        said.gap("regional rhythm", "rhythm_choice", exc)
        return
    if not found or not found[0]["sections"]:
        said.gap("regional rhythm", "rhythm_choice", rhythm_choice.why_none(beat) or "no rhythm fits this song's drums")
        return
    first = found[0]
    name = said.add({"name": f"{first['name']} layer", "rhythm": first["name"],
                     "play": [{"from": s["from"], "to": s["to"]} for s in first["sections"]]})
    said.chose("regional rhythm", "rhythm_choice", f"{first['name']}: {first['reason']}", [name])


def _comps(said: _Said, table, plan: dict, chords: list, chosen: str | None = None) -> None:
    plays, used = [], set()
    for s in plan["sections"]:
        if "chords" not in s["plays"] or s["kind"] == "build" or not chords:
            continue
        found = table.patterns("chords", s["energy"])
        if not found:
            said.gap(f"chord rhythm {s['name']}", "style", f"no chord pattern for the energy {s['energy']:g}")
            continue
        clip = found[0]
        steps = ["."] * (16 * clip.bars)
        for note in clip.notes:
            steps[(int(note[0]) - 1) * 16 + int(note[1]) - 1] = "x"
        plays.append({"comp": "".join(steps), "from": s["from"], "to": s["to"]})
        used.add(clip.name)
    if plays:
        sound = _sound(said, table.chords["sound"], "chord sound", scores.USUAL_NOTES["chords"])
        if chosen and sound == table.chords["sound"]:          # where the style's own cannot play, that is said and it stays so
            sound = chosen
        name = said.add({"name": "chords", "sound": sound, "role": "chords", "play": plays})
        said.chose("chord rhythm", "style", ", ".join(sorted(used)), [name])


def _clean(said: _Said, material, track: dict) -> bool:
    """A build's take of the song that carries its old drums is taken out of the track; False where nothing is left of it."""
    part = track.get("part")
    if part and part != "voice":
        cut = next((d.get("highpass") for d in track.get("strip") or [] if d.get("kind") == "eq" and d.get("highpass")), None)
        kept = [p for p in track["play"] if "take" not in p or material.clean_take(part, *p["take"], highpass=cut) is not None]
        if len(kept) < len(track["play"]):
            said.gap(f"take of {track['name']}", "material", "it carries the song's old drums: left out of the build")
        track["play"] = kept
    return bool(track.get("play"))


def _builds(said: _Said, material, plan: dict, score: dict, beat: list, offers, seed: int) -> None:
    """The build proposer's offers: it renders each and passes only what works on this song, the second unlike the first.
    Every build section is asked for at its own length ("builds"); a section it leaves empty or part empty is named, and one
    with no build at all keeps the kick and clap to its last bar, never nothing."""
    builds = [s for s in plan["sections"] if s["kind"] == "build"]
    if not builds:
        return
    under = _under(plan)
    first, second = builds[0], builds[1] if len(builds) > 1 else None
    bars = first["to"] - first["from"]
    bar = lambda s, long=bars: max(1, min(int(under(s["from"]) or 1), int(material.bars) + 1 - long))   # the build takes that much of the song
    taken = inspect.signature(offers).parameters
    every = {"builds": [(s["from"], s["to"] - s["from"], bar(s, s["to"] - s["from"]), None) for s in builds]} \
        if "builds" in taken or any(x.kind == x.VAR_KEYWORD for x in taken.values()) else {}
    try:
        offered, left, _ = offers(material, first["from"], bar(first), second["from"] if second else 0,
                                  bars=bars, style=score["style"], bpm=score["bpm"],
                                  second_music_bar=bar(second) if second else 0, beat=_joined(beat, {"kick"})[0] or None, **every)
    except Exception as exc:  # noqa: BLE001 - the tool's refusal is its answer
        said.gap("builds", "buildups_fit", exc)
        offered, left = [], []
    for i, one in enumerate(offered, 1):
        made = one["build"]
        names = [said.add(t) for t in made["tracks"] if _clean(said, material, t)]
        score["fx"] += made.get("fx") or []
        score["chops"].update(made.get("chops") or {})
        said.chose(f"build {i}", "buildups_fit", f"{made['kind']}: {one['said']}", names)
        if one.get("fault"):
            said.gap(f"build at bar {made['from']:g}", "buildups_fit", f"none passes here; written is the nearest, with: {one['fault']}")
    if left:
        said.chose("builds left out", "buildups_fit", "; ".join(f"{kind}: {why}" for kind, why in left))
    for s in builds:
        long = s["to"] - s["from"]
        here = [x["build"] for x in offered if s["from"] - 1e-6 <= x["build"]["from"] < s["to"]
                or abs(x["build"].get("drop_at", -1) - s["to"]) < 1e-6]
        if not here:
            carried = "the kick and clap carry these bars to the last" if _carry(said, s) else f"the {long:g} bars before the drop hold none"
            said.gap(f"build at bar {s['from']:g}", "buildups_fit", f"no build written: {carried}")
            continue
        got = here[0].get("drop_at", s["to"]) - here[0]["from"]
        if got < long - 1e-6:
            said.gap(f"build at bar {s['from']:g}", "buildups_fit", f"the build is {got:g} bars in a section of {long:g}: "
                     f"the rest holds none")


def _carry(said: _Said, section: dict) -> bool:
    """A build section nothing was written for: the kick and clap of the bars before go on to its last bar but one."""
    done = False
    for track in [t for t in said.tracks if t["name"] in (DRUM_NAMES["kick"], DRUM_NAMES["snare"])]:
        rows = [p for p in track["play"] if "pattern" in p]
        if not rows:
            continue
        before = [p for p in rows if p["to"] <= section["from"]]
        pattern = max(before, key=lambda p: p["to"])["pattern"] if before else rows[0]["pattern"]
        track["play"] = [*track["play"], {"pattern": pattern, "from": section["from"], "to": section["to"] - 1}]
        done = True
    return done


def _doubling(said: _Said, material, score: dict, table, hook_takes: list, chosen: str | None = None) -> None:
    if not hook_takes:
        return
    known = sound_registry.sounds()
    sound = chosen or next((s for s in table.hook.get("sounds", []) if s in known and known[s].ready()), None)
    if "under" not in scores.WAYS or sound is None:
        said.gap("hook doubling", "doubling", "this studio cannot write an instrument under the recording yet" if "under" not in scores.WAYS
                 else "none of the sounds the style lists can be played here")
        return
    plays = [{"under": "melody", "song": list(t["take"]), "from": t["at"], "to": t["at"] + t["take"][1] - t["take"][0]} for t in hook_takes]
    track = {"name": "hook doubling", "sound": sound, "role": "lead", "play": plays}
    if line := _would_refuse(said, material, score, track):
        said.gap("hook doubling", "style_rules", f"refused by style_rules: {line}")
        return
    name = said.add(track)
    said.chose("hook doubling", *(("tone_sets", f"{sound}: chosen for this song") if chosen else
                                 ("style", f"{sound}: the first the style lists")), [name])


def _lead_by_hand(said: _Said, material, score: dict, tones: dict, seed: int) -> None:
    """The instrument that plays the song's tune where no recording of it lies starts where it stands over the drums, on a
    narrow strip, and plays it as a hand would: written out note by note, never the same twice."""
    track = next((t for t in score["tracks"] if t["name"] == hook_part.ON_INSTRUMENT), None)
    if track is None:
        return
    sound = sound_registry.sounds()[track["sound"]]
    width = min(sound_registry.width_to_lead(sound) or 1.0, tones["lead_width"])
    track["strip"] = [*[{"kind": kind, **settings} for kind, settings in devices_presets.chain_for("lead", score["style"])],
                      {"kind": "width", "width": width}]
    from .render_parts import _into, tune_rows         # deferred: the renderer imports much

    written = []
    for play in track["play"]:
        tune = material.tunes.get(play.get("tune"))           # the tune this play names: not always the riff
        if not getattr(tune, "notes", None):
            written.append(play)
            continue
        rows = [list(r) for r in tune_rows(tune)]
        bars = int(math.ceil(play["to"] - play["from"] - 1e-9))
        up = 12 * play.get("octave", 0)
        notes = [[b, s, n, _into(p + up, sound.low, sound.high), v] for b, s, n, p, v in tone_sets.played(rows, bars, seed)]
        written.append({"notes": notes, "bars": bars, "from": play["from"], "to": play["to"]})
    track["play"] = written
    told = _lead_level(score, track, tones["lead_db"])
    said.chose("the lead's hand", "tone_sets", f"{told}, width {width:g}, each bar struck anew", [track["name"]])


# what a lead gives way to the singer by, where he sings over it (the lead's rule: 2 to 4 dB at 1 to 4 kHz)
UNDER_HIM = {"kind": "dynamic_eq", "shape": "band", "hz": 1000, "top_hz": 4000, "range_db": 3, "ratio": 4, "threshold_db": -24}
# where a style's lead stands so far over the drums that the duck alone leaves him covered, it also steps back this much
# while he sings: measured on six test songs, singer clarity .33 to .47 at the usual level, .48 to .72 this much under it
UNDER_DB = {"future_rave": -10.0}


def _lead_level(score: dict, track: dict, up_db: float) -> str:
    """The raise belongs to the bars where the lead leads. Where the singer sings over it he leads: it stays at its usual
    level there and its 1 to 4 kHz give way while he sounds."""
    sung = [(p["at"], p["at"] + (p["take"][1] - p["take"][0]) * p.get("stretch", 1), t["name"])
            for t in score["tracks"] if t.get("part") == "voice" and t.get("role") == "voice"
            for p in t.get("play") or [] if "take" in p]
    free, over = [], []
    for play in track["play"]:
        at = play["from"]
        for a, b, name in sorted(sung):
            if b <= at or a >= play["to"]:
                continue
            over.append(name)
            if a - at >= 1:
                free.append((int(math.ceil(at)), int(a)))
            at = b
        if play["to"] - at >= 1:
            free.append((int(math.ceil(at)), int(play["to"])))
    if not over:
        track["level"] = up_db
        return f"{up_db:g} dB"
    track["strip"].append({**UNDER_HIM, "key": max(set(over), key=over.count)})
    free = [(a, b) for a, b in free if b > a]
    if free and not engineer._section_level(score, track["name"], free, up_db):
        engineer._level(score, track["name"], up_db)
    under = UNDER_DB.get(score.get("style"), 0.0)
    if under:
        held = []                  # the rest of what it plays: the bars where he sings
        for play in track["play"]:
            at = int(play["from"])
            for a, b in sorted(x for x in free if play["from"] <= x[0] < play["to"]):
                if a > at:
                    held.append((at, a))
                at = b
            if at < play["to"]:
                held.append((at, int(math.ceil(play["to"]))))
        if not engineer._section_level(score, track["name"], held, under):
            engineer._level(score, track["name"], under)
    stands = f"{under:g} dB" if under else "the usual level"
    return f"{up_db:g} dB where nobody sings, {stands} and a 3 dB duck under the singer"


def _chords_alone(score: dict, plan: dict, up_db: float, pad: str | None = None, said: _Said | None = None) -> None:
    """In a drop with no take of the recording the middle is ours: the chords stand ``up_db`` higher there, and ``pad``
    holds the score's chords under them."""
    alone = [(s["from"], s["to"]) for s in plan["sections"] if s["kind"] == "drop" and not s.get("takes") and "chords" in s["plays"]]
    if alone and any(t["name"] == "chords" for t in score["tracks"]):
        if not engineer._section_level(score, "chords", alone, up_db):
            engineer._level(score, "chords", up_db)
        plays = []
        held = sound_registry.sounds().get(pad) if pad else None
        for a, b in alone if held is not None and said is not None and held.ready() else []:
            for bar in range(int(a), int(b)):
                here = [name for where, name in score.get("chords") or [] if where <= bar]
                if here:
                    from .render_parts import _into          # deferred: the renderer imports much

                    notes = [[1, 1, 16, _into(scores.midi(pitch), held.low, held.high), 0.7]
                             for pitch in pattern_tools.voice_chord(here[-1], "spread")]
                    plays.append({"notes": notes, "bars": 1, "from": bar, "to": bar + 1})
        if plays:
            name = said.add({"name": "pad under the chords", "sound": pad, "role": "chords", "play": plays})
            said.chose("pad where nothing of the song plays", "tone_sets", f"{pad}: holds the chords", [name])


def _wanted(material, table) -> dict:
    """The style file's instruments for a tune (a song known to be Arabic takes its ``arabic`` ones) and its register."""
    arabic = styles.song_facts(material).get("arabic")
    names = (arabic and table.hook.get("arabic")) or table.hook.get("recorded") or table.hook.get("sounds", [])
    return {"sounds": list(names), "octave": list(table.hook.get("octave") or (-2, 2))}


def _something_leads(said: _Said, material, table, plan: dict, score: dict) -> None:
    """``hook_part`` fills every drop and hook section that has no hook. The song under the singer is not a hook, and a
    verse sung over a drop does not lead it, so neither is shown to it as one."""
    sections = [{k: v for k, v in s.items() if not (k == "voice" and s["kind"] == "drop" and v in ("verses", "more"))}
                for s in plan["sections"]]
    view = {**score, "tracks": [t for t in said.tracks if t.get("role") != "song"]}
    had = len(view["tracks"])
    lines = hook_part.write(material, {**plan, "sections": sections}, view, _wanted(material, table))
    said.tracks += view["tracks"][had:]
    said.tracks[:] = [t for t in said.tracks if t.get("play") != []]                  # a take track left with nothing
    for what, why, names in lines:
        if names:
            said.chose(what, "hook_part", why, names)
        else:
            said.gap(what, "hook_part", why)


def _voice_sends(said: _Said, table) -> None:
    """The style's sends for the singer, written out: the renderer gives them anyway, but the check reads the score."""
    names = [t["name"] for t in said.tracks if t.get("part") == "voice"]
    if names and table.sends.get("voice"):
        for t in said.tracks:
            if t["name"] in names:
                t["sends"] = dict(table.sends["voice"])
        said.chose("singer's sends", "style", ", ".join(f"{k} {v:g} dB" for k, v in table.sends["voice"].items()), names)


def _song_harmony(said: _Said, material, score: dict) -> None:
    """A chord or pad track a rule refuses for harmony of its own plays the song's chords where it stands instead."""
    if not score["chords"]:
        return
    try:
        wrong = [line for line in _rules(said, material, score) if "new harmony" in line]
    except Exception as exc:  # noqa: BLE001 - the rules cannot be read on this song, and that is said
        said.gap("harmony of the builds", "style_rules", exc)
        return
    for t in said.tracks:
        if any(repr(t["name"]) in line for line in wrong) and any("notes" in p for p in t["play"]):
            t["play"] = [x for p in t["play"] for x in (_held(score["chords"], p["from"], p["to"]) if "notes" in p else [p])]
            said.chose(f"chords of {t['name']}", "style_rules", "its own chords were not the song's: it holds the song's", [t["name"]])


def _rules(said: _Said, material, score: dict) -> list[str]:
    """What the style's rules say of the score; the song's bass is read for them once a draft."""
    if said.bass is False:
        said.bass = style_rules.bass_line(material)
    return style_rules.faults(score, material, line=said.bass)


def _handed_out(said: _Said, material, score: dict) -> list[str]:
    """The style's rules over the finished draft, every line said: the first mix adds layers after they were first asked, and
    a draft its own studio refuses must say so."""
    try:
        wrong = _rules(said, material, score)
    except Exception as exc:  # noqa: BLE001 - the rules cannot be read on this song, and that is said
        said.gap("the style's rules on what is handed out", "style_rules", exc)
        return []
    for line in wrong:
        said.gap("the style's rules on what is handed out", "style_rules", line)
    return wrong


def _would_refuse(said: _Said, material, score: dict, track: dict) -> str:
    """The first line the style's rules would say of ``track`` if it were added; "" when none, or when they cannot be read."""
    try:
        wrong = _rules(said, material, {**score, "tracks": [*said.tracks, track]})
    except Exception as exc:  # noqa: BLE001 - the track is offered, and that the rules could not be read is said
        said.gap(f"{track['name']} against the style's rules", "style_rules", exc)
        return ""
    return next((line for line in wrong if repr(track["name"]) in line), "")


def _refused(said: _Said, wrong: list, name: str) -> None:
    """A draft never offers what a check refuses: a track its style's rules will not have is taken out and said."""
    lines = [line for line in wrong if repr(name) in line]
    if lines and any(t["name"] == name for t in said.tracks):
        said.tracks[:] = [t for t in said.tracks if t["name"] != name]
        said.choices[:] = [c for c in said.choices if c["tracks"] != [name]]
        said.gap(name, "style_rules", f"refused by style_rules: {lines[0]}")


def _pad_under(said: _Said, material, table, plan: dict, chords: list, score: dict) -> None:
    """Outside builds and drops the singer has the song's own instruments under them; where no take of them is clean, a pad
    holds the song's own chords (the style's ``chords.under_singer``, or its rule ``under_singer_db``)."""
    wanted = table.chords.get("under_singer") or "under_singer_db" in (table.rules or {})
    if not (wanted and chords and {"music", "melody"} & set(material.parts)):
        return
    span = lambda p: (p["at"], p["at"] + (p["take"][1] - p["take"][0]) * p.get("stretch", 1))
    takes = [(t["part"], span(p)) for t in said.tracks if "part" in t for p in t["play"] if "take" in p]
    own = sorted(x for part, x in takes if part in ("music", "melody"))
    plays = []
    for s in plan["sections"]:
        if s["kind"] in ("drop", "build"):
            continue
        for a, b in sorted(x for part, x in takes if part == "voice"):
            at, end = max(a, s["from"]), min(b, s["to"])
            for x, y in own + [(end, end)]:
                if x > at + 0.05:
                    plays += _held(chords, at, min(x, end))
                at = max(at, min(y, end))
    if not plays:
        return
    sound = _sound(said, table.chords["sound"], "pad sound", scores.USUAL_NOTES["chords"])
    pad = {"name": "pad under him", "sound": sound, "role": "chords", "play": plays}
    if line := _would_refuse(said, material, score, pad):
        said.gap("pad under him", "style_rules", f"refused by style_rules: {line}")
        return
    track = said.add(pad)
    said.chose("pad under the singer", "style", "the song's chords where no take of its instruments is clean", [track])


def _held(chords: list, a: float, b: float) -> list[dict]:
    """The chords from bar a to bar b, each held, a clip a bar at most."""
    out, at = [], a
    while at < b - 0.05:
        here = [name for where, name in chords if where <= at + 1e-6]
        name = here[-1] if here else chords[0][1]
        end = min([b, float(int(at)) + 1] + [where for where, _ in chords if where > at + 1e-6])
        if name != "N":
            steps = max(int(round((end - at) * 16)), 1)
            out.append({"notes": [[1, 1, steps, p] for p in pattern_tools.voice_chord(name, "close", low="C3")], "bars": 1,
                        "from": at, "to": end})
        at = end
    return out


LEVEL_LINE = re.compile(r"track '([^']+)' .*\(write \"level\": (-?\d+(?:\.\d+)?)\)")


def _balance_levels(said: _Said, wrong: list) -> None:
    """The style's balance lines that name a level are taken as they say (``style_rules``)."""
    wanted = {m[1]: float(m[2]) for m in map(LEVEL_LINE.search, wrong) if m}
    taken = {}
    for t in said.tracks:
        if t["name"] in wanted and float(t.get("level", 0)) != wanted[t["name"]]:
            t["level"] = taken[t["name"]] = wanted[t["name"]]
    if taken:
        said.chose("levels of the balance", "style_rules", ", ".join(f"{n} {v:g}" for n, v in taken.items()), list(taken))


def _only_heard(said: _Said, material, score: dict) -> None:
    """The last pass over the written notes, each judged where it sounds by the checks' reading: one outside the key that is
    not heard there is left out. The chords alone do not settle it: a build's pulse takes its chords from another place of
    the song, and what is the song's own there may not be here."""
    moves = sorted({p.get("pitch", 0) for t in score["tracks"] if t.get("part") == "voice" for p in t.get("play") or []
                    if "take" in p}, key=abs)
    inside = checks.key_pcs(material, moves[0] if moves else 0)
    if inside is None:
        return
    sounds, read, gone, unread = sound_registry.sounds(), {}, {}, []

    def heard(pc: int, bar: float) -> bool:
        try:
            return checks._the_songs_own(score, material, bar, pc, read)
        except Exception as exc:  # noqa: BLE001 - what cannot be read takes no note away, and that is said
            if not unread:
                said.gap("notes not of the song", "checks", exc)
                unread.append(1)
            return True

    for track in list(score["tracks"]):
        sound = sounds.get(track.get("sound"))
        if sound is None or sound.kind == "drum" or not any("notes" in p for p in track.get("play") or []):
            continue
        plays = []
        for play in track["play"]:
            if "notes" not in play:
                plays.append(play)
                continue
            begin, long = play.get("from", play.get("at", 1)), play.get("bars", 1)
            end = play.get("to", begin + long)

            def foreign(note) -> bool:
                pc = round(scores.midi(note[3]) if isinstance(note[3], str) else note[3]) % 12
                at = begin + (note[0] - 1) + (note[1] - 1) / 16
                while pc not in inside and at < end - 1e-6:             # every time the clip comes round
                    if not heard(pc, min(at + note[2] / 32, end - 0.01)):
                        return True
                    at += long
                return False

            kept = [note for note in play["notes"] if not foreign(note)]
            if len(kept) < len(play["notes"]):
                gone.setdefault(track["name"], []).extend([begin] * (len(play["notes"]) - len(kept)))
            if kept:
                plays.append({**play, "notes": kept})
        track["play"] = plays
        if not plays:
            score["tracks"].remove(track)
    if gone:
        said.chose("notes not of the song", "checks", "; ".join(
            f"{name}: {len(bars)} note{'s' if len(bars) > 1 else ''} at bar{'s' if len(set(bars)) > 1 else ''} "
            f"{', '.join(f'{b:g}' for b in sorted(set(bars))[:8])}" for name, bars in gone.items())
            + " left out: outside the key and not heard there", list(gone))


LEAD_AIM_DB = 4.5     # the lead over its drums in the draft: later steps take about a dB of it, and 3 is the floor


def _first_mix(said: _Said, material, score: dict) -> None:
    """Each drop is played by itself, as a score of its own (``short_score``), and read: the level tool's answer is written
    into the draft, so that whoever mixes next starts with each lead over its drums, and then the chord part where a drop has
    a hole in the middle (``chord_body``). The whole remix is never rendered here: the engineer's pass does that."""
    wish = score.get("bass_line")
    if wish:                                # written, not levelled: levelling it here would read the whole remix
        score_to_write = {**score, "bass_line": {**(wish if isinstance(wish, dict) else {}), "level": False}}
    else:
        score_to_write = score
    try:
        full = agent.written_out(score_to_write, material)
    except Exception as exc:  # noqa: BLE001 - what cannot be written out cannot be read
        said.gap("first mix", "lead_level", exc)
        return
    like = None                                                                # one chord sound for the remix
    for drop in [s for s in full["sections"] if s["kind"] == "drop"]:
        like = _drop_mix(said, material, score, full, drop, like)


def _drop_mix(said: _Said, material, score: dict, full: dict, drop: dict, like: tuple | None) -> tuple | None:
    """One drop read; returns the chord sound and register the remix has by now."""
    a = drop["from"]
    try:
        short = short_score.window(full, a, drop["to"])
        if score.get("bass_line"):
            short = bass_line.levelled(short, material)[0]                     # its level, read on this drop
        made = render.render(short, material)
        answers = lead_level.for_render(short, made, material, aim=LEAD_AIM_DB)
    except Exception as exc:  # noqa: BLE001 - no render, no levels from it
        said.gap(f"first mix at bar {a:g}", "lead_level", exc)
        return like
    names = {t["name"] for t in said.tracks}
    for answer in answers:
        there = _there(answer, a)
        if not answer["moves"]:
            if answer.get("fault"):
                said.gap(f"lead at bar {there['from']:g}", "lead_level", answer["say"])
            continue
        moves = []
        for move, moved in zip(answer["moves"], there["moves"]):
            name = move["add"]["name"] if "add" in move else move["track"]
            if "add" in move or name in names:
                moves.append((move, moved))
                names.add(name)
            else:
                said.gap("first mix", "lead_level", f"{name!r} is written only when the studio plays: its move is not in the draft")
        _written_in(said, score, lead_level.apply(score, {**there, "moves": [m for _, m in moves]}))
        short = lead_level.apply(short, {**answer, "moves": [m for m, _ in moves]})
        said.chose(f"lead at bar {there['from']:g}", "lead_level", answer["say"])
    try:
        bodies = chord_body.for_render(short, made, material, like=like)
    except Exception as exc:  # noqa: BLE001 - the lead's levels stand without it
        said.gap("chord part of the drops", "chord_body", exc)
        return like
    went_in = False
    for answer in bodies:
        if answer.get("add") or (answer.get("move") and answer["move"]["track"] in {t["name"] for t in said.tracks}):
            there = _there(answer, a)
            _written_in(said, score, chord_body.apply(score, there))
            short, went_in = chord_body.apply(short, answer), True
            said.chose(f"chord part at bar {there['from']:g}", "chord_body", answer["say"])
        if like is None and answer.get("add"):
            like = (answer.get("sound"), answer.get("register"))
    if went_in:
        _lead_again(said, material, score, short, a)
    return like


def _lead_again(said: _Said, material, score: dict, short: dict, a: float) -> None:
    """The draft's last step: the drop is played once more with what was put in after its lead was set, and the lead is
    turned up where it no longer stands at the aim. Only levels: nothing is cut or added this late."""
    try:
        answers = lead_level.for_render(short, render.render(short, material), material, aim=LEAD_AIM_DB)
    except Exception as exc:  # noqa: BLE001 - the first reading stands
        said.gap(f"lead read again at bar {a:g}", "lead_level", exc)
        return
    names = {t["name"] for t in said.tracks}
    for answer in answers:
        there = _there(answer, a)
        moves = [m for m in there["moves"] if "level_db" in m and m["track"] in names]
        if moves:
            _written_in(said, score, lead_level.apply(score, {**there, "moves": moves}))
            said.chose(f"lead at bar {there['from']:g}, read again", "lead_level", answer["say"])


def _there(answer: dict, a: float) -> dict:
    """An answer given on a short score that starts at remix bar ``a``, in the bars of the whole remix."""
    def moved(track: dict) -> dict:
        points = {k: [[p[0] + a - 1, *p[1:]] for p in m] for k, m in (track.get("moves") or {}).items()}
        return {**track, "play": short_score.back(track["play"], a), **({"moves": points} if points else {})}

    out = {**answer, "from": answer["from"] + a - 1, "to": answer["to"] + a - 1}
    if "moves" in answer:
        out["moves"] = [{**m, "add": moved(m["add"])} if "add" in m else m for m in answer["moves"]]
    if answer.get("add"):
        out["add"] = moved(answer["add"])
    return out


def _written_in(said: _Said, score: dict, new: dict) -> None:
    """A tool's copy of the score becomes the draft's, its tracks kept in the one list."""
    said.tracks[:] = new.pop("tracks")
    score.update(new, tracks=said.tracks)


MIX = _first_mix


def _span(play: dict) -> tuple[float, float]:
    if "take" in play:
        a, b = play["take"]
        return play["at"], play["at"] + (b - a) * play.get("stretch", 1)
    return play["from"], play["to"]


def _family(track: dict) -> str:
    """The song's part a take is of; else the track's name without a section's number or a build's bar."""
    return track.get("part") or re.sub(r"^b\d+ | \d+$", "", track["name"])


def _joined(rows: list, named: set) -> tuple[list, dict]:
    """``(the tracks, {old name: new name})``: those of one family that are alike in everything but when they play, and their
    note, are one track, unless their plays would sound at once. A name in ``named`` is kept."""
    groups: dict[str, list[list[dict]]] = {}
    for t in rows:
        key = json.dumps([_family(t), {k: v for k, v in t.items() if k not in ("name", "play", "why")}], sort_keys=True)
        spans = [_span(p) for p in t.get("play") or []]
        for group in groups.setdefault(key, []):
            if not any(a < d and c < b for a, b in spans for c, d in (_span(p) for u in group for p in u["play"])):
                group.append(t)
                break
        else:
            groups[key].append([t])
    as_new, tracks = {}, []
    for group in (g for same in groups.values() for g in same):
        name = next((t["name"] for t in group if t["name"] in named), None)
        if name is None:
            name = re.sub(r"^b\d+ | \d+$", "", group[0]["name"]) if len(group) > 1 else group[0]["name"]
            if name in {t["name"] for t in tracks} or name != group[0]["name"] and any(t["name"] == name for t in rows):
                name = group[0]["name"]
        as_new.update({t["name"]: name for t in group})
        notes = "; ".join(dict.fromkeys(t["why"] for t in group if t.get("why")))
        tracks.append({**group[0], "name": name, "play": [p for t in group for p in t["play"]], **({"why": notes} if notes else {})})
    order = [as_new[t["name"]] for t in rows]
    return sorted(tracks, key=lambda t: order.index(t["name"])), as_new


def _as_one(said: _Said, material, score: dict) -> None:
    """Alike tracks become one (``_joined``): the sound is the same, the render holds less. Left apart where the forms' rules
    would then say something they did not (the style's rules read a track's settings and plays, which joining keeps)."""
    named = {(t.get("duck") or {}).get("by") for t in said.tracks}      # a name something else points to is kept
    named |= {n for bus in (score.get("buses") or {}).values() for n in bus["tracks"]} | {x.get("track") for x in score.get("fx") or []}
    tracks, as_new = _joined(said.tracks, named)
    if len(tracks) == len(said.tracks):
        return
    try:
        if len(forms.faults({**score, "tracks": tracks})) > len(forms.faults({**score, "tracks": said.tracks})):
            return
    except Exception as exc:  # noqa: BLE001 - the rules cannot be read on this song: the tracks stay apart
        said.gap("tracks as one", "draft", exc)
        return
    for track in tracks:          # a device that listens to a track that was joined listens to what it became
        if "strip" in track:
            track["strip"] = [{**d, "key": as_new.get(d["key"], d["key"])} if "key" in d else d for d in track["strip"]]
    for choice in said.choices:
        choice["tracks"] = list(dict.fromkeys(as_new.get(n, n) for n in choice.get("tracks", [])))
    said.chose("tracks", "draft", f"{len(said.tracks)} alike but for when they play are {len(tracks)}")
    said.tracks[:] = tracks




def _playable(said: _Said) -> None:
    """A track whose sound's recordings are not on this machine gets the nearest made sound, and that is said: the tools
    (groove, turns, builds) write the style's recorded kit whether it is here or not."""
    known = sound_registry.sounds()
    for t in said.tracks:
        sound = known.get(t.get("sound"))
        if sound is None or sound.ready() or not (made := scores.made_instead(sound)):
            continue
        dropped = ", without its settings (they are the old sound's)" if t.pop("values", None) is not None else ""
        said.gap(f"sound {sound.name} on {t['name']}", "draft", f"its recordings are not on this machine; {made!r} is written{dropped}")
        t["sound"] = made


def draft(material, style: str, form: str | None = None, variant: str | None = None, bpm: float | None = None, seed: int = 0,
          kick=None, offers=None, groove=None, mix=None, without=(), asked: str = "") -> dict:
    """``{"score", "choices", "not_known"}``; ``kick``, ``offers``, ``groove`` and ``mix`` stand for those tools (the
    defaults: the studio's own); ``without``: claps not to take (the engineer names one it cannot hold). ``ValueError`` when
    there is no such style or form."""
    said = _Said()
    as_read = material                                  # what the checks will read of it
    material = _in_key(said, _heard_in_key(said, material))
    if variant is None:                                 # the style tool's pick of its own kinds, where it has any
        try:
            variant, why = styles.propose_variant(style, material)[0]
            if variant:
                said.chose("variant", "styles", f"{variant}: {why}")
        except Exception as exc:  # noqa: BLE001 - it cannot say: the style as it is, and that is said
            said.gap("variant", "styles", exc)
    variant = variant or None
    table = styles.style(style, variant)
    if bpm is None:
        _, bpm, _, way = styles._taken(table.tempo, material.bpm)
        bpm = round(bpm, 2)
        said.chose("tempo", "style", f"{bpm:g} BPM, the song taken {way}")
    else:
        said.chose("tempo", "asked", f"{bpm:g} BPM")
    drums = drum_sets.choose(style, drum_sets.card(material), seed, without)
    said.chose("drum set", "drum_sets", f"{drums['kit']}: clap {drums['sounds']['clap']}, hats {drums['sounds']['hat']}, "
               f"percussion {drums['sounds']['perc']}; {drums['why']}")
    by, why = "form", ""
    if form is None and hasattr(styles, "form_for"):    # the style tool picks and says why
        picked = styles.form_for(material, table, bpm)
        form, by, why = picked["name"], "styles", picked["why"]
    if form is None:                                    # no "form_for" yet: the form that follows the song, as "suits" takes it
        form, by = styles._form_for(table, material, bpm, []), "styles"
    try:
        plan = forms.plan(form, material, "full", bpm)
    except KeyError as exc:
        raise ValueError(f"there is no form {form!r}: {', '.join(forms.names())}") from exc
    said.chose("form", by, f"{form}: {plan['bars']} bars" + "".join(f"; {n}" for n in [why, *plan["notes"]] if n))
    _on_the_one(material, plan)
    for row in plan["sections"]:                            # before anything reads them: the takes, the doubling, the chords
        row["takes"] = [t for part in dict.fromkeys(x["part"] for x in row["takes"])
                        for t in _on_the_grid([x for x in row["takes"] if x["part"] == part], part == "voice")]
    sections = []
    for s in plan["sections"]:
        row = {k: s[k] for k in ("name", "kind", "from", "to", "energy")}
        if "bass" not in s["plays"]:
            row["why"] = f"no bass: {s.get('why') or 'the form leaves it out'}"
        elif s.get("why"):
            row["why"] = s["why"]
        sections.append(row)
    gap = table.bass.get("out_before_drop")
    score = {"style": style, **({"variant": variant} if variant else {}), "bpm": bpm, "bars": plan["bars"], "key": material.key,
             "cents": material.cents, "sections": sections, "chords": [], "bass_line": {"gap": gap} if gap else True,
             "buses": {}, "chops": {}, "fx": [],
             "master": {"lufs": table.lufs, **({"clip_db": table.clip_db} if table.clip_db is not None else {})}}
    said.chose("master", "style", f"{table.lufs:g} LUFS")
    if asked:                                           # the style was not our pick: the check takes it and says so
        score["asked"] = asked
        for line in style_rules.remarks(score, material):
            said.chose("style", "asked", line)
    said.chose("levels", "style", "the renderer puts every role where the style wants it; written after: only what the "
               "balance lines and lead_level ask")

    hook_takes, voice = _takes(said, plan, material)
    score["chords"] = _chords(said, material, plan)
    own = None
    if table.bass["sound"].startswith(PHRASED) and score["chords"]:     # the style's bass is its own instrument and phrases
        del score["bass_line"]
        own = _phrased_bass(said, table, material, plan, score["chords"], score["sections"])
    else:
        said.chose("bass", "bass_line", "the song's own, written when the studio plays" + (f"; out for {gap} bars before a drop" if gap else ""))
    words = [[w["from"], w["to"]] for w in material.words] or [p for line in material.lyrics["lines"] for p in line["places"]]
    heard = pattern_tools.sung({"play": voice}, words)

    score["tracks"] = said.tracks
    # the kick is chosen against the bass's sound alone: what it would say of the written line is not read here, and writing
    # the line renders the song
    under = next((t["sound"] for t in said.tracks if t.get("role") == "bass" and "sound" in t), "bass.sub")
    chosen = None
    try:
        chosen = (kick or KICK)(material.key, material.chords, bpm, style, under, None, material)
    except Exception as exc:  # noqa: BLE001 - the tool's refusal is its answer
        said.gap("kick", "kick_choice", exc)

    beat = [s for s in plan["sections"] if "kick" in s["plays"] and s["kind"] != "build"]
    played = _beat(said, table, plan, beat, heard, chosen and chosen["sound"], groove or pattern_tools.drum_groove, drums)
    if chosen and own and chosen.get("bass_level") is not None:
        next(t for t in said.tracks if t["name"] == own)["level"] = chosen["bass_level"]
    if chosen:
        drum = next((t for t in said.tracks if t["name"] == "kick"), None)
        if drum is not None:
            drum.update({"values": chosen["values"], "level": chosen["level"]})
            if own:             # the kick is soft under a log drum, and on song 99 it held half of the drop's highest peaks
                drum["strip"] = [dict(devices_presets.SOFT_KICK_CLIP)]
                said.chose("kick peaks", "devices", f"clipped {-devices_presets.SOFT_KICK_CLIP['ceiling_db']:g} dB under its own on its "
                           "track: a soft kick under a log drum", ["kick"])
        answer = f"{chosen['sound']} on {chosen.get('note')}" + "".join(f"; {f}" for f in chosen.get("faults") or [])
        if chosen.get("bass_level") is not None:
            answer += f"; bass level {chosen['bass_level']:g}" + ("" if own else " not written: bass_line sets its own")
        said.chose("kick", "kick_choice", answer, ["kick"] if drum is not None else [])
    _rhythm(said, material, style, bpm, sections)
    tones = tone_sets.choose(style, tone_sets.card(material), seed, variant)
    said.chose("tones", "tone_sets", f"lead {tones['lead']}, chords {tones['chords']}, pad {tones['pad']}; {tones['why']}")
    _comps(said, table, plan, score["chords"], tones["chords"])
    _builds(said, material, plan, score, played, offers or OFFERS, seed)


    turns = pattern_tools.section_turns(sections, heard, style, drums["fill_seed"], voice_tracks=["voice"] if voice else None)
    names = [said.add(t) for t in turns["tracks"]]
    score["fx"] += turns["fx"]
    for t in said.tracks:
        if t["name"] == "voice" and turns.get("voice_fx"):
            t["fx"] = turns["voice_fx"]
    said.chose("borders", "section_turns", ", ".join(f"bar {x['at']:g} {x.get('way') or x.get('means')}" for x in turns["turns"]), names)
    _doubling(said, material, score, table, hook_takes, tones["lead"])
    _something_leads(said, material, table, plan, score)
    for t in said.tracks:                                   # what the builds and the fallback cut, as the form's takes were
        if "part" in t:
            t["play"] = _on_the_grid(t["play"], t["part"] == "voice")
    said.tracks[:] = [t for t in said.tracks if t.get("play")]
    taken = [{**p, "part": t["part"]} for t in said.tracks if "part" in t for p in t["play"] if "take" in p]
    score["chords"] = _chords(said, material, {"bars": plan["bars"], "sections": [{"takes": taken}]})    # the fallback's too
    _pad_under(said, material, table, plan, score["chords"], score)    # after every take is written, the hook's fallback too
    _song_harmony(said, material, score)
    _lead_by_hand(said, material, score, tones, seed)
    _chords_alone(score, plan, tones["chords_db_alone"], tones["pad_alone"], said)
    _voice_sends(said, table)
    _playable(said)
    try:
        wrong = _rules(said, material, score)                # asked once for all that follows
    except Exception as exc:  # noqa: BLE001 - the rules cannot be read on this song, and that is said
        said.gap("the style's rules on the draft", "style_rules", exc)
        wrong = []
    for name in ("hook on an instrument", "instrument answering him", "sung hook again"):
        _refused(said, wrong, name)
    _balance_levels(said, wrong)
    if own:
        LEVEL(said, material, score, own)
    _as_one(said, material, score)
    (mix or MIX)(said, material, score)
    _only_heard(said, as_read, score)                   # after everything that writes a note
    broken = _handed_out(said, material, score)
    said.timed()
    return {"score": score, "choices": said.choices, "not_known": said.not_known, "broken": broken}


def told(got: dict) -> str:
    rows = [f"{c['what']} | {c['tool']} | {c['answer']}" for c in got["choices"]]
    rows += [f"NOT KNOWN {x['what']} | {x['tool']} | {x['why']}" for x in got["not_known"]]
    return "\n".join(rows) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.producer.draft", description=__doc__.splitlines()[0])
    ap.add_argument("folder", help="the song's booth folder")
    ap.add_argument("--style", required=True, choices=styles.names())
    ap.add_argument("--form", help=f"one of: {', '.join(forms.names())}; left out, the first the style likes")
    ap.add_argument("--variant")
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--without", default="", help="claps not to take, comma between")
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        got = draft(_load(a.folder), a.style, a.form, a.variant, a.bpm, a.seed, without=[x for x in a.without.split(",") if x],
                    asked="the run's --style")
    except ValueError as exc:
        print(exc)
        return 1
    a.out.write_text(json.dumps(got["score"], indent=1), encoding="utf-8")
    a.out.with_suffix(".choices.txt").write_text(told(got), encoding="utf-8")
    wrong = scores.check(agent.written_out({k: v for k, v in got["score"].items() if k != "bass_line"}), None)
    print(told(got) + ("" if not wrong else "CANNOT BE PLAYED: " + "; ".join(wrong)))
    return int(bool(wrong))


if __name__ == "__main__":
    sys.exit(main())
