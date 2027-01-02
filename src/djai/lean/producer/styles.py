"""What each style is, as data: ``styles/<name>.toml``, one file a style (DJAI-685). ``styles/club.toml`` is the pattern to copy.

``names()``, ``style(name) -> Style``, ``manual(name)`` (the text the producer reads), ``fits(material) -> [(name, how well
0 to 1, why)]`` and ``problems(toml) -> [what is wrong]``. A style with variants: ``style(name, variant)`` is the style as that
variant plays it, ``Style.patterns(role, energy, variant=None)`` what a section may take.

A style file (every number with a comment: its source, a key of ``sources``, or "our judgement")::

    name = "club"                  # the file's own name
    title = "..."
    words = \"\"\"what the style is\"\"\"
    known_by = ["how listeners know it", ...]
    kills = ["what ruins it", ...]
    sources = ["S1 https://... : what was taken from it", ...]

    [tempo]
    low, high, usual               # BPM of the remix
    takes = ["straight", "half", "double"]   # how a source tempo s may be taken: as s; as 2s (the song runs in half time,
                                             # score "stretch": 2); as s/2 (the song counts double, score "stretch": 0.5)
    most_stretch = 0.08            # most |bpm / (s taken that way) - 1| the song's own parts bear
    lift = 0.02                    # optional: the style plays a song this much faster than it was (within low and high)
    words = "..."
    [swing]
    usual, most                    # a track's "swing" in the score (0 to 0.6)
    words = "..."                  # which roles swing
    [fits]
    maqam = 0.8                    # how well a melody outside major and minor sits in the style, 0 to 1
    swung = 0.4                    # how well a swung source sits, 0 to 1
    words_a_second = [0.5, 2.5]    # how densely sung a source it likes

    [[drums]]                      # as many as wanted; several for a role
    role = "kick"                  # kick, snare, hats or percussion (a clap is role "snare")
    name = "four"                  # its own within the role
    sound = "kick"                 # the sound family, or "family.name": kick, snare, clap, hat, perc ...
    want = "..."                   # what that sound should be like
    energy = [0.6, 1.0]            # section energies it is for
    pattern = "X...x...x...x..."   # the score's notation: X x o g . , 16 a bar (or 12, 24, 32), bars apart by |
    fill = true                    # optional: only for the last bar of a phrase; a fill may be empty (the drum leaves)
    variant = "..."                # optional, also on bass and chord patterns and on arrangements: what belongs together.
                                   # A pattern without one serves all; an arrangement with one takes those of its own and those.

    [bass]
    sound = "bass"
    words = "..."                  # how it follows the chords, what it avoids
    [[bass.patterns]]
    name = "offbeat"
    energy = [0.6, 1.0]
    bars = 1
    notes = [[1, 3, 2, "1", 0.9]]  # the score's notes with a chord degree for the pitch: [bar, step, length, degree, velocity];
                                   # degrees "1" "b2" "2" "b3" "3" "4" "b5" "5" "b6" "6" "b7" "7" "8", "-5" an octave down

    [chords]
    sound = "pad"
    words = "..."                  # voicings, range
    every_bars = [1, 2]            # how often the chord changes
    maqam = "..."                  # what to do under a maqam melody
    progressions = [["i", "VI", "III", "VII"]]
    [[chords.patterns]]            # when the chord is struck: [bar, step, length, velocity]
    name, energy, bars, notes

    [hook]
    sounds = ["lead", ...]         # what plays the song's tune
    octave = [0, 1]
    words = "..."

    [[arrangements]]               # three or more, each 2:30 to 4:00 at the usual tempo
    name = "..."                   # sections without "voice" or "song" are 1, 2 or fours of bars; sung ones and breaks any length
    extended = true                # optional: a long DJ edit, up to 8:00; it does not count among the three
    form = "radio"                 # optional: no mix-in or mix-out for a DJ (intro and outro under 8 bars), from 2:00
    words = "when to take it"
    sections = [{kind = "intro", bars = 16, energy = 0.5, roles = ["kick", "hats"]}, ...]   # score's kinds and roles

    [[transitions]]
    into = "drop"                  # the section kind it leads into
    fx = ["riser", "impact"]       # the score's fx kinds
    bars = 4                       # how long before the change it begins
    words = "..."

    [balance]                      # dB of each role against the kick while it plays (kick = 0), K-weighted; all of score.ROLES
    [duck.bass]                    # a role that goes down under the kick
    depth_db, beats
    [sends.voice]                  # dB into room, hall, echo
    [width]                        # per role 0 to 1.5
    [master]
    lufs = -9.0
    clip_db = 3                    # optional: only a style that lives on clipping; left out, the desk's own for the style
    [variants.piano]               # optional, one table a variant: what it changes of the above. Only these:
    tempo = {usual = 124}          # keys of [tempo]
    swing = {usual = 0.14}         # keys of [swing]
    balance = {chords = -8}        # roles of [balance]
    duck = {bass = {depth_db = 9, beats = 0.5}}       # roles of [duck.*], each written whole
    master = {lufs = -9.0}
    bass = {sound = "bass.pluck"}

A role that an arrangement lets play must have a pattern for that section's energy (drums, bass, chords). An arrangement's
length is judged at its variant's usual tempo.
"""
from __future__ import annotations

import copy
import hashlib
import json
import importlib.util
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import devices, forms, score, sound_registry

FOLDER = Path(__file__).parent / "styles"
TAKES = {"straight": 1.0, "half": 2.0, "double": 0.5}     # the score's "stretch": remix bars a song bar
BUS_TABLES = {"drum_bus": "drums", "bass_bus": "bass", "music_bus": "music", "voice_bus": "voice"}   # table -> the studio's bus
DRUMS = ("kick", "snare", "hats", "percussion")
DEGREES = ("1", "b2", "2", "b3", "3", "4", "b5", "5", "b6", "6", "b7", "7", "8")
SECONDS = (150.0, 240.0)
EXTENDED = 480.0                                          # the longest a DJ edit may be
RADIO = 120.0                                             # the shortest a radio form may be
TIE = 0.10                                                # variants this close in tempo fit are named together
FORMS = ("club", "radio")
OVERRIDES = {"tempo": ("low", "high", "usual", "takes", "most_stretch", "lift", "words"), "swing": ("usual", "most", "words"),
             "balance": score.ROLES, "duck": score.ROLES, "master": ("lufs", "clip_db"), "bass": ("sound",), "chords": ("first",)}     # what a variant may change
SEMITONE_MODES = ("major", "minor", "major or minor")
MAQAMAT = ("maqam", "quarter", "hijaz", "bayati", "rast", "saba", "sikah", "huzam", "kurd", "nahawand", "ajam", "phrygian")
_NUMERAL = re.compile(r"^[b#]?(?:VII|VI|V|IV|III|II|I|vii|vi|v|iv|iii|ii|i)(?:[a-z0-9+°ø/]*)$")
_SOUND = re.compile(r"^[a-z][a-z0-9]*(?:\.[a-z0-9_]+)?$")
_ASKED = {"name": str, "title": str, "words": str, "known_by": list, "kills": list, "sources": list, "tempo": dict, "swing": dict,
          "fits": dict, "drums": list, "bass": dict, "chords": dict, "hook": dict, "arrangements": list, "transitions": list,
          "balance": dict, "duck": dict, "sends": dict, "width": dict, "master": dict}


@dataclass(frozen=True)
class Tempo:
    low: float
    high: float
    usual: float
    takes: tuple[str, ...]
    most_stretch: float
    words: str = ""
    lift: float | None = None


@dataclass(frozen=True)
class Pattern:
    """A drum pattern. ``pattern`` goes into a score's play as it is."""
    role: str
    name: str
    sound: str
    want: str
    energy: tuple[float, float]
    pattern: str
    fill: bool = False
    variant: str = ""
    level: float = 0.0            # dB against the role's usual level, where the style says one drum lies under another


@dataclass(frozen=True)
class Clip:
    """A bass or chord rhythm. ``notes``: [bar, step, length, degree, velocity] (bass) or [bar, step, length, velocity] (chords)."""
    name: str
    energy: tuple[float, float]
    bars: int
    notes: tuple[tuple, ...]
    words: str = ""
    variant: str = ""


@dataclass(frozen=True)
class Section:
    kind: str
    bars: int
    energy: float
    roles: tuple[str, ...]


@dataclass(frozen=True)
class Arrangement:
    name: str
    words: str
    sections: tuple[Section, ...]
    extended: bool = False
    form: str = "club"
    variant: str = ""

    @property
    def bars(self) -> int:
        return sum(s.bars for s in self.sections)


@dataclass(frozen=True)
class Style:
    name: str
    title: str
    words: str
    known_by: tuple[str, ...]
    kills: tuple[str, ...]
    sources: tuple[str, ...]
    tempo: Tempo
    swing: dict                   # usual, most, words
    likes: dict                   # the file's [fits]
    drums: tuple[Pattern, ...]
    bass: dict                    # sound, words, patterns: tuple[Clip]
    chords: dict                  # sound, words, every_bars, maqam, progressions, patterns: tuple[Clip]
    hook: dict                    # sounds, octave, words
    arrangements: tuple[Arrangement, ...]
    transitions: tuple[dict, ...]  # into, fx, bars, words
    balance: dict                 # role -> dB against the kick
    duck: dict                    # role -> {depth_db, beats}, under the kick
    sends: dict                   # role -> {room, hall, echo}
    width: dict                   # role -> 0 to 1.5
    lufs: float
    variants: tuple[str, ...] = ()      # the style's variants
    variant: str = ""                   # the one this reading of the style is for, or none
    rules: dict = field(default_factory=dict)     # what a score of it must keep (``style_rules``), or nothing
    clip_db: float | None = None        # the master's clipper where the style names it, else the desk's own for the style
    forms: tuple[str, ...] = ()                   # the whole-song forms it likes (``forms``), best first
    buses: dict = field(default_factory=dict)     # the studio's bus -> the strip the style puts on it in place of the desk's own

    def patterns(self, role: str, energy: float, variant: str | None = None, fill: bool = False) -> list:
        """The drum patterns (or, for "bass" and "chords", the clips) of a role for a section of this energy. With a
        ``variant`` (or on a style read for one): its own and those of no variant; without: all."""
        variant = variant or self.variant
        if role in DRUMS:
            found = [p for p in self.drums if p.role == role and p.fill == fill]
        else:
            found = list({"bass": self.bass, "chords": self.chords}.get(role, {}).get("patterns", ()))
        return [p for p in found if p.energy[0] <= energy <= p.energy[1] and (not variant or p.variant in ("", variant))]


def names() -> list[str]:
    return sorted(p.stem for p in FOLDER.glob("*.toml"))


def _read(source: str | Path | dict) -> dict:
    if isinstance(source, dict):
        return source
    if isinstance(source, str) and "\n" in source:
        return forms.parsed(source)
    path = Path(source)
    if path.suffix != ".toml":
        path = FOLDER / f"{source}.toml"
    return forms.parsed(path.read_text(encoding="utf-8"))


def _tags(data: dict) -> set[str]:
    """The variant names its patterns and arrangements carry."""
    tagged = [*data["drums"], *(data["bass"].get("patterns") or []), *(data["chords"].get("patterns") or []), *data["arrangements"]]
    return {p["variant"] for p in tagged if isinstance(p.get("variant"), str) and p["variant"]}


def _variants(data: dict) -> list[str]:
    return sorted(_tags(data) | set(data.get("variants") or {}))


def _merged(data: dict, variant: str | None) -> dict:
    """The style's table with what the variant changes laid over it."""
    tables = data.get("variants")
    over = tables.get(variant) if isinstance(tables, dict) else None
    if not isinstance(over, dict):                          # nothing to lay over it, or a wrong shape that problems() names
        return data
    return {**data, **{key: {**data[key], **over[key]} for key in OVERRIDES if isinstance(over.get(key), dict)}}


def _num(x, low: float, high: float) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and low <= x <= high


def _range(x, low: float, high: float) -> bool:
    return isinstance(x, list) and len(x) == 2 and all(_num(v, low, high) for v in x) and x[0] <= x[1]


def _texts(x) -> bool:
    return isinstance(x, list) and bool(x) and all(isinstance(v, str) and v.strip() for v in x)


def _tempo(data: dict) -> list[str]:
    t, out = data["tempo"], []
    if not (all(_num(t.get(k), *score.BPM) for k in ("low", "high", "usual")) and t["low"] <= t["usual"] <= t["high"]):
        out.append(f"tempo: low <= usual <= high, each {score.BPM[0]} to {score.BPM[1]} BPM")
    if not (_texts(t.get("takes")) and set(t["takes"]) <= set(TAKES)):
        out.append(f"tempo.takes: some of {', '.join(TAKES)}")
    if not _num(t.get("most_stretch"), 0, 0.25):
        out.append("tempo.most_stretch: 0 to 0.25")
    if not _num(t.get("lift", 0), -0.1, 0.1):
        out.append("tempo.lift: -0.1 to 0.1")
    swing = data["swing"]
    if not (_num(swing.get("usual"), 0, 0.6) and _num(swing.get("most"), 0, 0.6) and swing["usual"] <= swing["most"]):
        out.append("swing: usual <= most, each 0 to 0.6")
    likes = data["fits"]
    if not (_num(likes.get("maqam"), 0, 1) and _num(likes.get("swung"), 0, 1) and _range(likes.get("words_a_second"), 0, 8)):
        out.append("fits: maqam and swung 0 to 1, words_a_second [low, high]")
    return out


def _drums(data: dict) -> list[str]:
    out, seen = [], set()
    for p in data["drums"]:
        said = f"drums {p.get('role')}/{p.get('name')}"
        if p.get("role") not in DRUMS:
            out.append(f"{said}: role is one of {', '.join(DRUMS)}")
        if not p.get("name") or (p.get("role"), p.get("name")) in seen:
            out.append(f"{said}: needs a name of its own")
        seen.add((p.get("role"), p.get("name")))
        if not (isinstance(p.get("sound"), str) and _SOUND.match(p["sound"]) and p.get("want")):
            out.append(f"{said}: needs \"sound\" (family or family.name) and \"want\"")
        if not _range(p.get("energy"), 0, 1):
            out.append(f"{said}: energy is [low, high] from 0 to 1")
        if "level" in p and not _num(p["level"], -24, 12):
            out.append(f"{said}: level is dB from -24 to 12")
        bars = str(p.get("pattern") or "").split("|")
        if any(len(bar) not in score.BAR_OF or set(bar) - set("Xxog.") for bar in bars):
            out.append(f"{said}: a pattern is 16 characters (or 12, 24, 32) of X x o g . a bar, bars apart by |")
        elif not score.hits(p["pattern"]) and not p.get("fill"):
            out.append(f"{said}: the pattern has no hit (only a fill may be empty: the drum leaves)")
    return out


def _clips(data: dict, what: str) -> list[str]:
    table, out = data[what], []
    if not (isinstance(table.get("sound"), str) and _SOUND.match(table["sound"]) and table.get("words")):
        out.append(f"{what}: needs \"sound\" and \"words\"")
    clips = table.get("patterns") or []
    if not clips:
        out.append(f"{what}: needs patterns")
    size = 5 if what == "bass" else 4
    for c in clips:
        said = f"{what} pattern {c.get('name')!r}"
        if not c.get("name") or not _range(c.get("energy"), 0, 1) or not (isinstance(c.get("bars"), int) and 1 <= c["bars"] <= 16):
            out.append(f"{said}: needs name, energy [low, high] and bars")
            continue
        if not c.get("notes"):
            out.append(f"{said}: has no notes")
        for n in c.get("notes") or []:
            good = (isinstance(n, list) and len(n) == size and _num(n[0], 1, c["bars"]) and _num(n[1], 1, score.STEPS + 0.99)
                    and _num(n[2], 0.1, 16 * c["bars"]) and _num(n[-1], 0, 1))
            if good and what == "bass":
                good = isinstance(n[3], str) and n[3].removeprefix("-") in DEGREES
            if not good:
                out.append(f"{said}: note {n} is not [bar, step 1 to 16, length, " + ("degree, " if what == "bass" else "") + "velocity]")
    if what == "chords":
        if not (_range(table.get("every_bars"), 0.5, 32) and table.get("maqam")):
            out.append("chords: needs every_bars [fewest, most] and \"maqam\"")
        for row in table.get("progressions") or [[]]:
            if not (_texts(row) and all(_NUMERAL.match(c) for c in row)):
                out.append(f"chords.progressions: rows of Roman numerals, not {row}")
        named = [x.get("name") for x in table.get("patterns") or [] if isinstance(x, dict)]
        if "body" in table and table["body"] not in named:
            out.append(f"chords.body: the name of one of the chord patterns ({', '.join(map(str, named))}), not {table['body']!r}")
    return out


def _arrangements(data: dict) -> list[str]:
    out, many = [], data["arrangements"]
    if sum(not a.get("extended") for a in many) < 3:
        out.append("arrangements: at least three of a song's length (not extended)")
    if len({a.get("name") for a in many}) != len(many):
        out.append("arrangements: each needs a name of its own")
    tagged = [*data["drums"], *(data["bass"].get("patterns") or []), *(data["chords"].get("patterns") or [])]
    variants = {p.get("variant") for p in tagged}
    if any(not isinstance(p.get("variant", "-"), str) or p.get("variant") == "" for p in [*tagged, *many]):
        out.append("variant: a name, or leave it out")
    for a in many:
        said, parts, mine = f"arrangement {a.get('name')!r}", a.get("sections") or [], a.get("variant")
        fits_it = (None, mine) if mine else variants
        if mine and mine not in variants:
            out.append(f"{said}: no pattern is of the variant {mine!r}")
        if (form := a.get("form", "club")) not in FORMS:
            out.append(f"{said}: form is one of {', '.join(FORMS)}")
        bad = [s for s in parts if not (s.get("kind") in score.KINDS and isinstance(s.get("roles"), list) and set(s["roles"]) <= set(score.ROLES)
               and _num(s.get("energy"), 0, 1) and isinstance(s.get("bars"), int) and 1 <= s["bars"] <= 64
               and (set(s["roles"]) & {"voice", "song"} or s["kind"] == "break" or s["bars"] in (1, 2) or s["bars"] % 4 == 0))]
        if bad or not parts or not a.get("words"):
            out += [f"{said}: section {s} needs a kind of the score, bars (without the song and outside a break: 1, 2 or fours), energy 0 to 1 and roles of the score" for s in bad]
            out += [] if parts and a.get("words") else [f"{said}: needs words and sections"]
            continue
        usual = _merged(data, mine)["tempo"].get("usual")
        total, longest = sum(s["bars"] for s in parts), EXTENDED if a.get("extended") else SECONDS[1]
        shortest = RADIO if form == "radio" else SECONDS[0]
        if _num(usual, *score.BPM) and not shortest <= total * 240 / usual <= longest:
            out.append(f"{said}: {total} bars are {total * 240 / usual:.0f} s at {usual} BPM, not {shortest:.0f} to {longest:.0f}")
        for end, s in (("intro", parts[0]), ("outro", parts[-1])):
            if form == "radio" and (s["kind"] != end or s["bars"] >= 8):           # longer ends are read as a DJ's by the checks
                out.append(f"{said}: a radio form begins with an intro and ends with an outro, each under 8 bars")
            elif form != "radio" and (s["kind"] != end or s["bars"] < 8 or not set(s["roles"]) & set(DRUMS)):
                out.append(f"{said}: a DJ needs an {end} of 8 bars or more with drums, {'first' if end == 'intro' else 'last'}")
        if not any(s["kind"] in ("drop", "chorus") for s in parts):
            out.append(f"{said}: has no drop and no chorus")
        for s in parts:
            for role in s["roles"]:
                if role in DRUMS:
                    fitting = [p for p in data["drums"] if p.get("role") == role and not p.get("fill") and p.get("variant") in fits_it
                               and _range(p.get("energy"), 0, 1) and p["energy"][0] <= s["energy"] <= p["energy"][1]]
                elif role in ("bass", "chords"):
                    fitting = [c for c in data[role].get("patterns") or [] if c.get("variant") in fits_it and _range(c.get("energy"), 0, 1)
                               and c["energy"][0] <= s["energy"] <= c["energy"][1]]
                else:
                    continue
                if not fitting:
                    out.append(f"{said}: no {role} pattern for the energy {s['energy']} of its {s['kind']}")
    return sorted(set(out), key=out.index)


def _mix(data: dict) -> list[str]:
    out = []
    for t in data["transitions"]:
        if not (t.get("into") in score.KINDS and _texts(t.get("fx")) and set(t["fx"]) <= set(score.FX_SPAN + score.FX_AT)
                and _num(t.get("bars"), 0.25, 32) and t.get("words")):
            out.append(f"transition {t}: into a section kind, fx of {', '.join(score.FX_SPAN + score.FX_AT)}, bars, words")
    if not data["transitions"]:
        out.append("transitions: none")
    balance = data["balance"]
    if set(balance) != set(score.ROLES) or not all(_num(v, -40, 12) for v in balance.values()) or balance.get("kick") != 0:
        out.append(f"balance: a number for each of {', '.join(score.ROLES)}, kick = 0")
    for role, d in data["duck"].items():
        if role not in score.ROLES or role == "kick" or not (_num(d.get("depth_db"), 0, 40) and _num(d.get("beats"), 0.05, 4)):
            out.append(f"duck.{role}: a role but the kick, depth_db 0 to 40, beats 0.05 to 4")
    for role, d in data["sends"].items():
        if role not in score.ROLES or not d or not all(k in ("room", "hall", "echo") and _num(v, -60, 6) for k, v in d.items()):
            out.append(f"sends.{role}: room, hall, echo in dB, -60 to 6")
    if bad := [k for k, v in data["width"].items() if k not in score.ROLES or not _num(v, 0, 1.5)]:
        out.append(f"width {bad}: per role, 0 to 1.5")
    if not _num(data["master"].get("lufs"), *score.LUFS):
        out.append(f"master.lufs: {score.LUFS[0]} to {score.LUFS[1]}")
    if not _num(data["master"].get("clip_db", 0), *score.CLIP_DB):
        out.append(f"master.clip_db: {score.CLIP_DB[0]} to {score.CLIP_DB[1]}")
    hook = data["hook"]
    octave = hook.get("octave")
    if not (_texts(hook.get("sounds")) and all(_SOUND.match(s) for s in hook["sounds"]) and hook.get("words")
            and isinstance(octave, list) and octave and all(_num(o, -3, 3) for o in octave)):
        out.append("hook: needs sounds, octave [..] and words")
    return out


WHEN = {"maqam": bool, "arabic": bool, "bright": bool, "hand_drums": bool, "plucked": bool, "sung_share": (0, 1),
        "energy": (0, 1), "tempo": (20, 400)}                                                                   # what a variant may want


def _when_problems(said: str, when) -> list[str]:
    if isinstance(when, dict) and when and set(when) <= set(WHEN) and all(
            isinstance(v, bool) if WHEN[k] is bool else _range(v, *WHEN[k]) for k, v in when.items()):
        return []
    return [f"{said}: when says some of {', '.join(WHEN)} (true or false; [low, high])"]


def _variant_tables(data: dict) -> list[str]:
    tables, out = data.get("variants", {}), []
    if not isinstance(tables, dict) or not all(isinstance(t, dict) for t in tables.values()):
        return ["variants: a table for each, [variants.<name>]"]
    for name, over in tables.items():
        said = f"variant {name!r}"
        wrong = [] if name in _tags(data) else [f"{said}: no pattern and no arrangement carries it"]
        wrong += [f"{said}: may change {', '.join(OVERRIDES)} (their own keys), not {key} = {change}" for key, change in over.items()
                  if key != "when" and (key not in OVERRIDES or not isinstance(change, dict) or set(change) - set(OVERRIDES[key]))]
        if "when" in over:
            wrong += _when_problems(said, over["when"])
        if not wrong:
            merged = _merged(data, name)
            if not _SOUND.match(str(merged["bass"].get("sound"))):
                wrong.append(f"{said}: bass sound is a family or family.name")
            first = merged["chords"].get("first", [])
            if not (isinstance(first, list) and all(isinstance(s, str) and _SOUND.match(s) for s in first)):
                wrong.append(f"{said}: chords first is a list of sounds, family or family.name")
            wrong += [f"{said}: {w}" for w in _tempo(merged) + _mix(merged)]
        out += wrong
    return out


# every rule is a key of its own: a style takes the ones that hold for it
RULES = {"drop_lead": _texts, "layer_under_db": lambda x: _num(x, 0, 30), "light": lambda x: isinstance(x, dict) and _texts(x.get("never"))
         and _num(x.get("most_ratio"), 1, 20) and _num(x.get("most_duck_db"), 0, 40), "under_singer_db": lambda x: _range(x, 0, 30),
         "new_chords": lambda x: _texts(x) and set(x) <= set(score.KINDS), "bass_line_match": lambda x: _num(x, 0, 1),
         "build_tonal_layers": lambda x: _num(x, 1, 4),
         "bass_with_beat": lambda x: isinstance(x, bool), "build_least_bars": lambda x: _num(x, 1, 64), "build_growing": lambda x: _num(x, 0, 6),
         "lines_kept": lambda x: _num(x, 0, 1), "first_drop_latest": lambda x: _num(x, 8, 128), "lead_alone": lambda x: isinstance(x, bool)}


def _rules(data: dict) -> list[str]:
    """``[rules]``, what a score of the style must keep (``style_rules``), and the arrangements against it."""
    rules = data.get("rules")
    if rules is None:
        return []
    if not isinstance(rules, dict):
        return ["rules: a table"]
    out = [f"rules.{key}: {'there is no such rule, only ' + ', '.join(RULES) if key not in RULES else 'wrong value'}"
           for key, value in rules.items() if key not in RULES or not RULES[key](value)]
    if "drop_lead" in rules and not {"layer_under_db", "light"} <= set(rules):
        out.append("rules: drop_lead comes with layer_under_db and light")
    if out:
        return out
    for a in data["arrangements"]:
        said, parts = f"arrangement {a.get('name')!r}", a.get("sections") or []
        builds = [s["bars"] for s in parts if s["kind"] == "build"]
        if "build_least_bars" in rules:
            if not builds or min(builds) < rules["build_least_bars"]:
                out.append(f"{said}: a build of {rules['build_least_bars']:g} bars or more")
            if any(s["kind"] == "drop" and parts[k - 1]["kind"] not in ("build", "drop") for k, s in enumerate(parts) if k):
                out.append(f"{said}: every drop has a build of its own right before it")
        for s in parts:
            tonal = set(s["roles"]) & {"chords", "texture"}
            if "new_chords" in rules and s["kind"] not in rules["new_chords"] and tonal:
                if not (s["kind"] == "build" and "build_tonal_layers" in rules):
                    out.append(f"{said}: new harmony only in the drops, not in a {s['kind']}")
                elif len(tonal) > rules["build_tonal_layers"]:
                    out.append(f"{said}: one tonal layer in a build, not {' and '.join(sorted(tonal))}")
            if "under_singer_db" in rules and s["kind"] not in ("drop", "build") and "voice" in s["roles"] and "song" not in s["roles"]:
                out.append(f"{said}: the singer in a {s['kind']} has the song's own instruments under them (role \"song\")")
    return sorted(set(out), key=out.index)


def _forms(data: dict) -> list[str]:
    liked = data.get("forms", [])
    if not isinstance(liked, list):
        return ["forms: a list of names"]
    own = {f"{data.get('name')}: {a.get('name')}" for a in data.get("arrangements", []) if isinstance(a, dict)}
    return [f"forms: there is no form {name!r}: {', '.join(forms.names())}, or one of the style's own as \"style: name\""
            for name in liked if name not in forms.names() and name not in own]


def _bus_tables(data: dict) -> list[str]:
    """``[drum_bus]`` and its like: a ``strip`` in a score's notation, which the studio puts on that bus."""
    out = []                                    # a bus table there is none of is refused with every other unread key
    for key in BUS_TABLES:
        if key not in data:
            continue
        table = data[key]
        if not (isinstance(table, dict) and set(table) == {"strip"} and isinstance(table["strip"], list) and table["strip"]):
            out.append(f"{key}: strip = [{{kind = ...}}, ...], and nothing else")
            continue
        out += [f"{key}: {wrong}" for wrong in devices.problems(table["strip"])]
    return out


# Every table and key a style file may hold. Each is read by the studio, by the choice of a style or by the text the
# producer reads (a test holds that to the source); anything else is refused by name, so that no setting is silently ignored.
# ``balance``, ``sends`` and ``width`` are keyed by role and ``rules`` and ``variants`` by their own lists, checked above.
_PATTERN_CLIP = ("name", "energy", "bars", "notes", "words", "variant")
HOLDS = {
    "a style": (*_ASKED, "variants", "rules", "forms", *BUS_TABLES),
    "tempo": OVERRIDES["tempo"],
    "swing": OVERRIDES["swing"],
    "fits": ("maqam", "swung", "words_a_second", "moods", "against", "energy", "sung_share", "hand_drums", "asked"),
    "drums": ("role", "name", "sound", "want", "energy", "pattern", "fill", "variant", "level"),
    "bass": ("sound", "words", "patterns", "out_before_drop"),
    "bass.patterns": _PATTERN_CLIP,
    "chords": ("sound", "words", "every_bars", "maqam", "progressions", "patterns", "under_singer", "body", "first"),
    "chords.patterns": _PATTERN_CLIP,
    "hook": ("sounds", "octave", "words", "recorded", "arabic"),
    "arrangements": ("name", "words", "sections", "extended", "form", "variant"),
    "arrangements.sections": ("kind", "bars", "energy", "roles"),
    "transitions": ("into", "fx", "bars", "words"),
    "duck": ("depth_db", "beats"),                  # of each role
    "master": ("lufs", "clip_db"),
}


def _unread(data: dict) -> list[str]:
    """Every table and key of a style that nothing reads, named."""
    out = []

    def held(table, where: str, kind: str):
        if isinstance(table, dict):
            out.extend(f"{where}{key}: nothing reads it; {kind} holds {', '.join(HOLDS[kind])}" for key in table if key not in HOLDS[kind])

    def rows(table, key: str) -> list:
        got = table.get(key) if isinstance(table, dict) else None
        return got if isinstance(got, list) else []

    held(data, "", "a style")
    for name in ("tempo", "swing", "fits", "bass", "chords", "hook", "master"):
        held(data.get(name), f"{name}.", name)
    for name in ("drums", "arrangements", "transitions"):
        for row in rows(data, name):
            held(row, f"{name}.", name)
    for row in rows(data, "arrangements"):
        for section in rows(row, "sections"):
            held(section, "arrangements.sections.", "arrangements.sections")
    for name in ("bass", "chords"):
        for clip in rows(data.get(name), "patterns"):
            held(clip, f"{name}.patterns.", f"{name}.patterns")
    def roles(table) -> list:                       # a wrong shape is named by its own check
        return list(table.items()) if isinstance(table, dict) else []

    for role, d in roles(data.get("duck")):
        held(d, f"duck.{role}.", "duck")
    for name, over in roles(data.get("variants")):
        for role, d in roles(over.get("duck") if isinstance(over, dict) else None):
            held(d, f"variants.{name}.duck.{role}.", "duck")
    return out


def problems(toml: str | Path | dict) -> list[str]:
    """What is wrong with a style, in plain words; [] when nothing is. Takes a name, a path, the text of a file or the read table."""
    try:
        data = _read(toml)
        out = [f"{key}: missing or not a {kind.__name__}" for key, kind in _ASKED.items() if not isinstance(data.get(key), kind)]
        if out:
            return out
        if not (data["words"].strip() and all(_texts(data[k]) for k in ("known_by", "kills", "sources"))):
            out.append("words, known_by, kills and sources may not be empty")
        if isinstance(toml, str) and "\n" not in toml and Path(toml).stem != data["name"]:
            out.append(f"name is {data['name']!r}, the file {Path(toml).stem!r}")
        out += _tempo(data) + _drums(data) + _clips(data, "bass") + _clips(data, "chords") + _arrangements(data) + _mix(data) + _unread(data)
        return out or _rules(data) + _forms(data) + _variant_tables(data) + _bus_tables(data)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        return [f"cannot be read: {exc}"]
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        return [f"a value has the wrong shape: {exc!r}"]


def _clip(c: dict) -> Clip:
    return Clip(c["name"], tuple(c["energy"]), c["bars"], tuple(tuple(n) for n in c["notes"]), c.get("words", ""), c.get("variant", ""))


def _tempo_of(t: dict) -> Tempo:
    return Tempo(t["low"], t["high"], t["usual"], tuple(t["takes"]), t["most_stretch"], t.get("words", ""), t.get("lift"))


def style(name: str, variant: str | None = None) -> Style:
    """The style of that name, as ``variant`` plays it: its tempo, swing, balance, ducking, loudness and bass sound, and the
    patterns and arrangements of that variant and of none. ``ValueError`` when there is no such style or variant, or the
    file is wrong."""
    if name not in names():
        raise ValueError(f"there is no style {name!r}: {', '.join(names())}")
    if wrong := problems(name):
        raise ValueError(f"style {name}: {'; '.join(wrong)}")
    d = _read(name)
    variants = tuple(_variants(d))
    if variant:
        if variant not in variants:
            raise ValueError(f"style {name} has no variant {variant!r}: {', '.join(variants) or 'none'}")
        d = _merged(d, variant)
        mine = {key: [x for x in rows if x.get("variant") in (None, variant)] for key, rows in
                (("drums", d["drums"]), ("arrangements", d["arrangements"]), ("bass", d["bass"]["patterns"]), ("chords", d["chords"]["patterns"]))}
        d = {**d, "drums": mine["drums"], "arrangements": mine["arrangements"], "bass": {**d["bass"], "patterns": mine["bass"]},
             "chords": {**d["chords"], "patterns": mine["chords"]}}
    return Style(
        d["name"], d["title"], d["words"].strip(), tuple(d["known_by"]), tuple(d["kills"]), tuple(d["sources"]),
        _tempo_of(d["tempo"]),
        dict(d["swing"]), dict(d["fits"]),
        tuple(Pattern(p["role"], p["name"], p["sound"], p["want"], tuple(p["energy"]), p["pattern"], bool(p.get("fill")), p.get("variant", ""),
                      float(p.get("level", 0.0)))
              for p in d["drums"]),
        {**d["bass"], "patterns": tuple(_clip(c) for c in d["bass"]["patterns"])},
        {**d["chords"], "patterns": tuple(_clip(c) for c in d["chords"]["patterns"])},
        dict(d["hook"]),
        tuple(Arrangement(a["name"], a["words"], tuple(Section(s["kind"], s["bars"], s["energy"], tuple(s["roles"])) for s in a["sections"]),
                          bool(a.get("extended")), a.get("form", "club"), a.get("variant", "")) for a in d["arrangements"]),
        tuple(dict(x) for x in d["transitions"]), dict(d["balance"]), dict(d["duck"]), dict(d["sends"]), dict(d["width"]), d["master"]["lufs"], variants, variant or "", dict(d.get("rules") or {}),
        clip_db=d["master"].get("clip_db"), forms=tuple(d.get("forms", [])),
        buses={bus: [dict(x) for x in d[key]["strip"]] for key, bus in BUS_TABLES.items() if key in d})


def _energy(x) -> str:
    return f"energy {x[0]:g}-{x[1]:g}"


def _of_variant(p) -> str:
    return f" [{p.variant}]" if p.variant else ""


def _changes(name: str, variant: str) -> str:
    """What a variant changes, in words."""
    base, s = style(name), style(name, variant)
    out = [f"tempo {s.tempo.low:g} to {s.tempo.high:g}, usually {s.tempo.usual:g}"] if s.tempo != base.tempo else []
    out += [f"swing {s.swing['usual']:g}"] if s.swing != base.swing else []
    out += [f"bass sound {s.bass['sound']}"] if s.bass["sound"] != base.bass["sound"] else []
    out += [f"a drop's chords first on {' or '.join(s.chords['first'])}"] if s.chords.get("first") != base.chords.get("first") else []
    out += [f"master {s.lufs:g} LUFS"] if s.lufs != base.lufs else []
    out += [f"{role} {s.balance[role]:g} dB" for role in s.balance if s.balance[role] != base.balance[role]]
    out += [f"{role} ducked {d['depth_db']:g} dB" for role, d in s.duck.items() if d != base.duck.get(role)]
    return ", ".join(out) or "patterns and arrangements only"


def _said(r: dict) -> list[str]:
    """The rules of a style in words."""
    out = []
    if "drop_lead" in r:
        out.append(f"a drop is led by, in this order, {', then '.join(r['drop_lead'])}; an instrument over the recording lies "
                   f"{r['layer_under_db']:g} dB or more under it; the recording takes no {' or '.join(r['light']['never'])}, compression "
                   f"{r['light']['most_ratio']:g}:1 and ducking {r['light']['most_duck_db']:g} dB at most")
    if "under_singer_db" in r:
        out.append(f"under the singer the song's own instruments {r['under_singer_db'][0]:g} to {r['under_singer_db'][1]:g} dB under the voice")
    if "new_chords" in r:
        out.append(f"new harmony only in the {' and '.join(r['new_chords'])} (a build, or a pad where no take of the song is clean, may hold "
                   "the song's own chords at that place)")
    if "build_tonal_layers" in r:
        out.append(f"{'one tonal layer' if r['build_tonal_layers'] == 1 else str(r['build_tonal_layers']) + ' tonal layers'} in a build "
                   "(chords, a pad or the riff, on the song's own chords), never two at once; wanted where only the singer has a pitch: up "
                   "to the drop's own level at 300 to 1000 Hz, thinning out over its last two bars")
    if "bass_line_match" in r:
        out.append("new bass is the song's own line")
    if r.get("bass_with_beat"):
        out.append("every section with a beat has bass (builds and a bare mix-in or mix-out aside), or says why")
    if "build_least_bars" in r:
        out.append(f"builds of {r['build_least_bars']:g} bars or more, 3 to 9 dB under their drop, not dry, with {r.get('build_growing', 0):g} "
                   "growing things or more; the bass leaves early, late or stays; no silence is asked, a hole is a bar at most; the "
                   "second build unlike the first")
    if "first_drop_latest" in r:
        out.append(f"the first drop at most {r['first_drop_latest']:g} bars after the DJ intro, as the latest of seven releases has it "
                   f"(over {r['first_drop_latest'] + 16:g} is refused)")
    if "lines_kept" in r:
        out.append(f"the song's order; {r['lines_kept']:.0%} of its singing or more (sung seconds, a line that comes back once)")
    return out + ["no section doing an earlier one's job with nothing new"]


def manual(name: str, variant: str | None = None) -> str:
    """One style as the producer reads it; with a ``variant``, as that variant plays it."""
    s = style(name, variant)
    t = s.tempo
    head = [f"STYLE {s.name}" + (f", variant {s.variant}" if s.variant else "") + f": {s.title}"]
    if s.variants and not s.variant:
        head.append("VARIANTS (a score names one as \"variant\"): " + "; ".join(f"{v}: {_changes(name, v)}" for v in s.variants))
    out = [*head, s.words, "Known by: " + "; ".join(s.known_by), "Kills it: " + "; ".join(s.kills),
           f"Tempo {t.low:g} to {t.high:g} BPM, usually {t.usual:g}. A source tempo is taken {' or '.join(t.takes)} and the song's own sound "
           f"stretched {t.most_stretch:.0%} at most. {t.words}",
           f"Swing {s.swing['usual']:g} (at most {s.swing['most']:g}). {s.swing.get('words', '')}", "", "DRUMS (16 characters a bar unless written otherwise, bars apart by |)"]
    out += [f"- {p.role} \"{p.name}\"{_of_variant(p)}{' (fill)' if p.fill else ''}, {_energy(p.energy)}, sound {p.sound} ({p.want})" + (f", level {p.level:g} dB" if p.level else "") + f": {p.pattern}"
            for p in s.drums]
    out += ["", "THE LOW END runs through: the bass is there under the singer too, lighter than in the drop, and leaves only in the last "
            "bars before a drop." + (' Write "bass_line": true and the studio writes the song\'s own bass; the patterns below are for '
                                     "when you write it yourself." if importlib.util.find_spec(f"{__package__}.bass_line") else "")]
    out += ["", f"BASS, sound {s.bass['sound']}: {s.bass['words']}", "notes are [bar, step, length in sixteenths, chord degree, velocity]"]
    out += [f"- \"{c.name}\"{_of_variant(c)}, {_energy(c.energy)}, {c.bars} bar(s): {[list(n) for n in c.notes]} {c.words}".rstrip() for c in s.bass["patterns"]]
    out += ["", f"CHORDS, sound {s.chords['sound']}: {s.chords['words']}",
            f"A chord every {s.chords['every_bars'][0]:g} to {s.chords['every_bars'][1]:g} bars. Under a maqam: {s.chords['maqam']}",
            "Progressions: " + "; ".join("-".join(r) for r in s.chords.get("progressions", [])), "struck at [bar, step, length, velocity]"]
    out += [f"- \"{c.name}\"{_of_variant(c)}, {_energy(c.energy)}, {c.bars} bar(s): {[list(n) for n in c.notes]} {c.words}".rstrip() for c in s.chords["patterns"]]
    if body := s.chords.get("body"):
        out.append(f"A drop led by the voice or its chops always has \"{body}\" on the song's chords, its body at 300 to 1000 Hz.")
    out += ["", f"HOOK on {', '.join(dict.fromkeys(sound_registry.current(x) for x in s.hook['sounds']))}, octave {s.hook['octave']}: {s.hook['words']}", "", "ARRANGEMENTS (kind bars energy: roles)"]
    for a in s.arrangements:
        long = " (EXTENDED: only when a long DJ edit is asked for)" if a.extended else ""
        long += " (radio form: no mix-in or mix-out)" if a.form == "radio" else ""
        out.append(f"- \"{a.name}\"{_of_variant(a)}{long}, {a.bars} bars = {a.bars * 240 / t.usual:.0f} s: {a.words}")
        at = 1
        for x in a.sections:
            out.append(f"    bar {at}-{at + x.bars}: {x.kind} {x.bars} {x.energy:g}: {', '.join(x.roles)}")
            at += x.bars
    out += ["", "TRANSITIONS"] + [f"- into a {x['into']}, {x['bars']:g} bar(s) before: {', '.join(x['fx'])}. {x['words']}" for x in s.transitions]
    out += ["", "BALANCE in dB against the kick: " + ", ".join(f"{k} {v:g}" for k, v in s.balance.items()),
            "Ducked under the kick: " + ", ".join(f"{k} {d['depth_db']:g} dB over {d['beats']:g} beat" for k, d in s.duck.items()),
            "Sends (dB): " + "; ".join(f"{k} " + " ".join(f"{a} {b:g}" for a, b in d.items()) for k, d in s.sends.items()),
            "Width: " + ", ".join(f"{k} {v:g}" for k, v in s.width.items()), f"Master {s.lufs:g} LUFS"]
    if FINISHES.is_file() and (row := forms.parsed(FINISHES.read_text(encoding="utf-8")).get(s.name)):
        out += ["", "FINISH: a sound of " + ", ".join(row["elements"]) + " that you give no \"strip\" gets the desk's finishing chain "
                "for it (colour, width, space; lows stay mono). Write a strip to say otherwise."]
    if s.forms:
        out += ["", "FORMS it likes (tool \"form\" fits one to the song): " + ", ".join(s.forms)]
    if s.rules:
        out += ["", "RULES a score of this style must keep (checked): " + "; ".join(_said(s.rules))]
    return "\n".join(out)


def _of(material, key: str):
    return material.get(key) if isinstance(material, dict) else getattr(material, key, None)


def _facts(material) -> dict:
    """What ``fits`` reads: ``bpm``; ``mode`` or ``key`` (a name, or the booth's mode record); ``cents`` is tuning and not a
    mode; ``swing`` 0 to 0.6; ``words`` (any list, one entry a word) with ``bars``, or ``words_a_second``."""
    bpm = _of(material, "bpm")
    if not _num(bpm, 20, 400):
        raise ValueError("fits needs the song's tempo, \"bpm\"")
    mode = _of(material, "mode") or _of(material, "key") or ""
    if isinstance(mode, dict):
        mode = mode.get("kind") or mode.get("mode") or mode.get("key") or ""
    density, words, bars = _of(material, "words_a_second"), _of(material, "words"), _of(material, "bars")
    if density is None and isinstance(words, (list, tuple)) and words and _num(bars, 1, 10000):
        density = len(words) / (bars * 240 / bpm)
    return {"bpm": float(bpm), "mode": str(mode).lower(), "swing": _of(material, "swing"), "density": density}


def _taken(t: Tempo, bpm: float) -> tuple[float, float, float, str]:
    """``(how well 0 to 1, the remix tempo, the stretch it needs, the way it is taken)`` of a song of ``bpm`` in a tempo table."""
    best = None
    for way in t.takes:
        taken = bpm * TAKES[way]
        target = min(max(taken * (1 + (t.lift or 0)), t.low), t.high)        # the nearest the style plays
        if t.lift is None and abs(target / taken - 1) < abs(t.usual / taken - 1) <= t.most_stretch / 2 + 1e-9:
            target = t.usual                                   # the usual tempo is a small step away: take it
        need = target / taken - 1
        within = abs(need) <= t.most_stretch + 1e-9           # exactly the most is still allowed: not a rounding's victim
        if within:
            how = 1 - 0.4 * abs(need) / max(t.most_stretch, 1e-9)
        else:
            how = max(0.0, 0.3 - 2 * (abs(need) - t.most_stretch))
        how *= 1.0 if way == "straight" else 0.8
        if best is None or how > best[0]:
            best = (how, target, need, way)
    return best


def _tempo_fit(t: Tempo, bpm: float) -> tuple[float, str]:
    how, target, need, way = _taken(t, bpm)
    as_ = "" if way == "straight" else f" taken in {way} time"
    within = abs(need) <= t.most_stretch + 1e-9
    return how, f"{bpm:g} BPM{as_} to {round(target, 1):g} is {need:+.1%}" + ("" if within else ", too much stretch")


def _best_variant(name: str, bpm: float) -> tuple[float, str]:
    """``(tempo fit, why)`` of the style's best variant, named when the variants' tempos tell them apart."""
    data = _read(name)
    found = []
    for variant in _variants(data) or [None]:
        t = _tempo_of(_merged(data, variant)["tempo"])
        how, why = _tempo_fit(t, bpm)
        off = min(abs(t.usual / (bpm * TAKES[way]) - 1) for way in t.takes)        # how far its usual tempo is
        found.append(((round(how, 3), -round(off, 3)), variant, why))                # the nearer usual tempo breaks a tie
    best, _, why = max(found, key=lambda x: x[0])
    winners = [v for (how, _), v, _ in found if how >= best[0] - TIE]          # a few percent does not decide within a style
    if len(winners) < len(found):
        why += f"; best variant{'s' if len(winners) > 1 else ''}: {', '.join(winners)}"
    return best[0], why


def fits(material) -> list[tuple[str, float, str]]:
    """``[(name, how well 0 to 1, why)]``, best first. Tempo decides most; the feel, the mode and how densely it is sung
    move it by up to 30%. A heuristic, not a probability."""
    facts, out = _facts(material), []
    for name in names():
        if problems(name):
            continue
        s = style(name)
        how, why = _best_variant(name, facts["bpm"])
        keep, reasons = 1.0, [why]
        if facts["mode"] and any(m in facts["mode"] for m in MAQAMAT) and facts["mode"] not in SEMITONE_MODES:
            keep -= 0.1 * (1 - s.likes["maqam"])
            reasons.append(f"a {facts['mode']} melody {'sits well' if s.likes['maqam'] >= 0.6 else 'sits uneasily'}")
        if _num(facts["swing"], 0.1, 0.6):
            keep -= 0.1 * (1 - s.likes["swung"])
            reasons.append(f"a swung source {'sits well' if s.likes['swung'] >= 0.6 else 'sits uneasily'}")
        if _num(facts["density"], 0, 20):
            low, high = s.likes["words_a_second"]
            if off := max(low - facts["density"], facts["density"] - high, 0.0):
                keep -= 0.1 * min(off, 1.0)
                reasons.append(f"{facts['density']:.1f} words a second is {'denser' if facts['density'] > high else 'sparser'} than it likes")
        out.append((name, round(how * keep, 3), "; ".join(reasons)))
    return sorted(out, key=lambda x: (-x[1], x[0]))


# ---------------------------------------------------------------- which styles suit a song
SUITS = Path(__file__).parent / "suits.toml"
FREE_STRETCH = 0.02
NOTE = "Our judgement, by rules on a few readings of the song; nobody has heard any of it."


def _heard_drums(material) -> tuple[float | None, bool | None, str]:
    """``(how busy the drums are 0 to 1, whether they strike like hand drums, the family of the rhythm they play)``; None or ""
    where it cannot be read."""
    song = getattr(material, "song", None)
    if song is None or "drums" not in material.parts:
        return None, None, ""
    import librosa       # deferred: slow to import

    x = song.read("drums", 0, len(song.audio["drums"])).mean(axis=1)
    y = librosa.resample(x.astype("float32"), orig_sr=song.rate, target_sr=11025, res_type="soxr_hq")   # read once, for both
    onsets = librosa.onset.onset_detect(y=y, sr=11025, units="time")
    per_beat = len(onsets) / max(len(y) / 11025 * material.bpm / 60, 1)
    energy = round(float(min(max((per_beat - 0.5) / 2.5, 0.0), 1.0)), 2)
    try:
        from . import rhythm_choice
    except ImportError:
        return energy, None, ""
    return (energy, *_hand_drums(rhythm_choice, y, 11025, material.bpm))


def _hand_drums(chooser, x, rate: int, bpm: float) -> tuple[bool | None, str]:
    """``(whether the drums strike like hand drums, the rhythm's family)``. The chooser names a rhythm only when one fits the
    drums (``why_none`` says why not); without that it says nothing."""
    if not hasattr(chooser, "why_none"):
        return None, ""
    found = chooser.propose(chooser.read_beat(x, rate, bpm), bpm, count=1)
    return bool(found), str(found[0].get("family", "")) if found else ""


BRIGHT_HZ, BRIGHT_SHARE = (2000.0, 6000.0), 0.057      # house's ask: the middle of six songs' readings (our judgement)


def _topped(material) -> bool | None:
    """Whether the original's 2 to 6 kHz holds over ``BRIGHT_SHARE`` of its power from 40 Hz up; None where it is not read."""
    song = getattr(material, "song", None)
    if song is None or "mix" not in getattr(song, "audio", {}):
        return None
    held = forms.run_cache(material)
    if (kept := held.get("topped")) is None:
        x = np.asarray(song.read("mix", 0, len(song.audio["mix"])), np.float32).mean(axis=1)
        size = 8192
        power = sum(np.abs(np.fft.rfft(x[a:a + size] * np.hanning(size))) ** 2 for a in range(0, len(x) - size + 1, size))
        hz = np.fft.rfftfreq(size, 1 / song.rate)
        whole = float(np.sum(power * (hz >= 40)))
        kept = float(np.sum(power * ((hz >= BRIGHT_HZ[0]) & (hz < BRIGHT_HZ[1])))) / max(whole, 1e-12)
        held["topped"] = kept                                           # read once a song
    return kept > BRIGHT_SHARE


_ARAB = ("arab", "khale", "gulf", "egypt", "iraq", "levant", "maghreb", "shami")


def _arabic(said: dict, maqam: bool, rhythm: str) -> str:
    """How the song is known to be Arabic, in words, or "": the script of its timed words first, then what the ears agreed on
    (``family``, ``region``), the family of the rhythm its drums play, and a maqam, which is one way to know and no condition."""
    try:
        from . import rhythm_choice
    except ImportError:
        rhythm_choice = None
    origin = rhythm_choice.origin_of(said.get("words")) if rhythm_choice and isinstance(said.get("words"), (list, tuple)) else ""
    if origin == "desi":
        return ""
    if origin == "arabic":
        return "its words are in Arabic"
    for heard in (said.get("family"), said.get("region")):
        if heard and any(word in str(heard).lower() for word in _ARAB):
            return f"the ears hear {heard}"
    if rhythm in ("arabic", "khaleeji"):
        return f"its drums play a {rhythm} rhythm"
    return "it is in a maqam" if maqam else ""


def song_facts(material, mood: str = "", hand_drums: bool | None = None, plucked: bool | None = None, heard: bool = True) -> dict:
    """What the choice reads of a song: ``bpm``, ``maqam``, ``sung_share``, ``energy``, ``hand_drums``, ``plucked``, ``swing``,
    ``density`` (words a second), ``mood`` (words). ``material``: the song's material, or a dict of these. None: not known."""
    said = material if isinstance(material, dict) else vars(material)
    base = _facts(material)
    maqam = said.get("maqam")
    if not isinstance(maqam, bool):
        maqam = bool(maqam) or (bool(base["mode"]) and base["mode"] not in SEMITONE_MODES and any(m in base["mode"] for m in MAQAMAT))
    sung = said.get("sung_share")
    if sung is None and said.get("phrases") and said.get("bars"):
        sung = round(float(min(sum(b - a for a, b in said["phrases"]) / said["bars"], 1.0)), 2)
    energy, hands, rhythm = said.get("energy"), said.get("hand_drums"), said.get("rhythm") or ""
    if heard and not isinstance(material, dict) and getattr(material, "song", None) is not None:
        kept = getattr(material, "_heard_drums", None)
        if kept is None:
            held, key = forms.run_cache(material), ("drums", float(material.bpm))
            if key not in held:
                held[key] = _heard_drums(material)
            kept = held[key]
            object.__setattr__(material, "_heard_drums", kept)          # read once a song
        energy, hands, rhythm = (kept[0] if energy is None else energy), (kept[1] if hands is None else hands), rhythm or kept[2]
    bright = said.get("bright")
    if bright is None:                       # a major key, or enough top in the original; None: neither is known
        bright = True if str(said.get("key") or "").lower().endswith(" major") else (
            _topped(material) if heard and not isinstance(material, dict) else None)
    return {"bpm": base["bpm"], "maqam": maqam, "bright": bright, "arabic": _arabic(said, maqam, rhythm), "sung_share": sung, "energy": energy,
            "hand_drums": hands if hand_drums is None else hand_drums,
            "plucked": said.get("plucked") if plucked is None else plucked, "swing": base["swing"], "density": base["density"],
            "mood": [w for w in re.split(r"[^\w-]+", mood.lower()) if w]}


_WANTS = {"maqam": ("the song is in a maqam", "the song is in no maqam"), "arabic": ("the song is Arabic", "the song is not Arabic"), "hand_drums": ("its drums are hand drums", "no hand drums"),
          "plucked": ("a plucked string leads it", "no plucked lead"), "bright": ("the song is bright", "dark")}


def propose_variant(name: str, material) -> list[tuple[str, str]]:
    """``[(variant or "", why), (second, why)]`` of a style for this song, by what each variant says it wants (``when``), the
    nearer tempo breaking a tie. A style with one kind: ``[("", ...)]``. ``material``: the song's, or ``song_facts``' own."""
    data, facts = _read(name), material if isinstance(material, dict) and "mood" in material else song_facts(material)
    found = _variants(data)
    if not found:
        return [("", "the style has one kind")]
    rated = []
    for variant in found:
        when = (data.get("variants") or {}).get(variant, {}).get("when", {})
        score_, met, refused = 0, [], False
        for key, wanted in when.items():
            have = facts["bpm"] if key == "tempo" else facts.get(key)
            if have is None:
                continue
            good = bool(have) == wanted if isinstance(wanted, bool) else wanted[0] <= have <= wanted[1]
            score_ += 1 if good else -1
            refused |= not good and key in ("sung_share", "tempo")     # a kind made for much singing, or a tempo, says no by itself
            if good:
                met.append(f"{have}" if key == "arabic" and wanted else _WANTS[key][0 if wanted else 1] if key in _WANTS else
                           f"it is sung {have:.0%} of the time" if key == "sung_share" else
                           ("calm" if wanted[0] == 0 else "busy") if key == "energy" else f"its tempo is {have:g} BPM")
        if {"dark", "calm"} <= set(met):                             # the lead's words for house's deep kind on the card
            met = ["dark, calm"]
        if not refused:
            fit = _taken(_tempo_of(_merged(data, variant)["tempo"]), facts["bpm"])[0]
            rated.append(((score_, round(fit, 3)), variant, " and ".join(met) or "its tempo fits best"))
    rated.sort(key=lambda x: (-x[0][0], -x[0][1], x[1]))
    return [(variant, why) for _, variant, why in rated[:2]] or [("", "none of its kinds asks for this song")]


def _likes(s: Style, name: str) -> dict:
    extra = forms.parsed(SUITS.read_text(encoding="utf-8")).get(name, {})
    return {**extra, **s.likes}


def _rate(s: Style, likes: dict, facts: dict) -> tuple[float, list[str], list[str]]:
    """``(how much the song's nature suits it, what speaks for it, what against)``, strongest first."""
    keep, pros, cons = 1.0, [], []

    def lose(amount: float, why: str):
        nonlocal keep
        if amount >= 0.03:
            keep -= amount
            cons.append((amount, why))

    if facts["maqam"]:
        lose(0.15 * (1 - likes.get("maqam", 0.5)), "a maqam melody sits uneasily in it")
        if likes.get("maqam", 0.5) >= 0.7:
            pros.append((0.05, "it carries a maqam melody"))
    if _num(facts["swing"], 0.1, 0.6):
        lose(0.1 * (1 - likes.get("swung", 0.5)), "a swung song sits uneasily in it")
    if facts["density"] is not None and "words_a_second" in likes:
        low, high = likes["words_a_second"]
        lose(0.1 * min(max(low - facts["density"], facts["density"] - high, 0.0), 1.0), "the words come too thick or too thin for it")
    # the remix brings its own drums: how busy the song's are counts half as much as how much it is sung
    for key, weight, said in (("sung_share", 0.3, ("it is sung as much as the style likes", "it is sung more or less than the style bears")),
                              ("energy", 0.15, ("its drums are as busy as the style's", "its drums are busier or calmer than the style's"))):
        if facts[key] is not None and key in likes:
            low, high = likes[key]
            off = max(low - facts[key], facts[key] - high, 0.0)
            lose(weight * min(off / 0.3, 1.0), said[1])
            if not off:
                pros.append((0.03, said[0]))
    if facts["hand_drums"]:
        lose(0.2 * (1 - likes.get("hand_drums", 0.5)), "its hand drums have no place in it")
        keep += 0.05 * likes.get("hand_drums", 0.5)
        pros.append((0.05 * likes.get("hand_drums", 0.5), "its hand drums sit in it"))
    if mine := [w for w in facts["mood"] if w in likes.get("moods", [])]:
        keep += min(0.08 * len(mine), 0.24)
        pros.append((0.08 * len(mine), f"it is made for {' and '.join(mine)}"))
    else:
        lose(likes.get("asked", 0), "it is a sound to be asked for, and nothing in the wish asks for it")
    if theirs := [w for w in facts["mood"] if w in likes.get("against", [])]:
        lose(min(0.2 * len(theirs), 0.4), f"it is wrong for {' and '.join(theirs)}")
    return keep, [why for _, why in sorted(pros, reverse=True)], [why for _, why in sorted(cons, reverse=True)]


def _off_middle(likes: dict, facts: dict) -> float:
    return sum(abs(facts[key] - sum(likes[key]) / 2) for key in ("sung_share", "energy") if facts[key] is not None and key in likes)


IDEA_TIE = 0.15          # drop ideas the song gives this nearly alike are told apart by its own number (our judgement)
UNSURE_LOOP = 0.7        # what a loop the material is not sure of counts against a sure one (our judgement)
SLOW_WORDS, QUICK_WORDS = 1.0, 2.0     # words a second of singing: none and all of a phrase to chop (our judgement; six songs: 0.8 to 1.9)
LONGER_MOST = 16         # bars a form may grow for a song's lines and still be said to hold it
NEAR_RELEASE = 21        # bars: how far a form's first drop may lie from the owner's release's and still be near it


def drop_ideas(material) -> dict[str, tuple[float, str]]:
    """``{idea: (how much the song gives it, 0 to 1, why)}``, of ``forms.IDEAS``: a recorded instrument hook that returns, a
    short sung hook, long sung lines, words quick enough to chop. Read from the material; nothing is listened to."""
    hook = (getattr(material, "tunes", None) or {}).get("hook")
    played = hook is not None and getattr(hook, "part", "voice") not in ("voice", "lead", "backing")
    times = len(getattr(hook, "where", None) or []) if played else 0
    out = {"recorded hook": (min(times / 4, 1.0) if times >= 2 else 0.0, f"its recorded instrument hook returns {times} times")}
    def worth(x):
        return x.get("strength", 0) * min(len(x.get("where") or []), 4) / 4 * (1.0 if x.get("state") == "sure" else UNSURE_LOOP)

    best = max((x for x in getattr(material, "loops", None) or [] if x.get("bars", 9) <= 2), key=worth, default=None)
    doubt = "" if not best or best.get("state") == "sure" else " (an unsure reading)"
    out["short sung hook"] = (worth(best) if best else 0.0,
                              f"a short sung hook (bar {best['bar']:g}) returns {len(best.get('where') or [])} times{doubt}" if best else "")
    phrases = [(a, b) for a, b in getattr(material, "phrases", None) or [] if b > a]
    sung = sum(b - a for a, b in phrases)
    long = sum(b - a for a, b in phrases if b - a >= 4) / sung if sung else 0.0
    out["long tune"] = (long, f"{long:.0%} of the singing is in phrases of 4 bars or more")
    words, bpm = len(getattr(material, "words", None) or []), getattr(material, "bpm", 0)
    rate = words / (sung * 240 / bpm) if sung and bpm else 0.0
    quick = min(max((rate - SLOW_WORDS) / (QUICK_WORDS - SLOW_WORDS), 0.0), 1.0)
    out["chopped phrase"] = (quick, f"its words come {rate:.1f} a second, quick enough to chop")
    return out


def _number(material) -> int:
    """A number made from the song itself, as the drum sets have it: the same song, the same number."""
    told = [round(float(getattr(material, "bpm", 0)), 1), getattr(material, "bars", 0), str(getattr(material, "key", "")),
            getattr(material, "cents", 0), [c[1] for c in getattr(material, "chords", None) or []]]
    return int.from_bytes(hashlib.sha256(json.dumps(told, default=str).encode()).digest()[:6], "big")


def _liked(s: Style, bpm: float, mood) -> list[str]:
    liked = list(s.forms) or sorted((n for n in forms.names() if forms.form(n).length != "radio"), key=lambda n: abs(forms.form(n).bpm - bpm))
    return sorted(liked, key=lambda n: forms.form(n).length != "radio") if "radio" in mood else liked


def _fit(material, name: str, bpm: float) -> tuple:
    """``(share of the lines kept, bars grown, mix-in bars, first drop's bar)`` of one form laid on one song. It does not
    depend on the style, and the laying is kept with the song (``forms.plan``): the draft does not lay it again."""
    made = forms.plan(name, material, bpm=bpm, measure=False)
    after = next((x["from"] for x in made["sections"] if x["kind"] == "drop"), None)
    intro = 0
    for x in made["sections"]:
        if x["job"] != "mix-in":
            break
        intro += x["to"] - x["from"]
    return made["kept"], made["bars"] - forms.form(name).bars, intro, after


def _as_written(name: str, bpm: float) -> tuple[int, int]:
    """``(mix-in bars, bars from their end to the first drop)`` of a form before any song is laid on it, its first drop
    brought inside the releases' latest as every laying brings it."""
    return forms.drop_time(forms._early(forms.adapt(forms.form(name)), bpm), bpm)[:2]


def _near(name: str, bpm: float) -> bool:
    return abs(_as_written(name, bpm)[1] - forms.NEAREST[1]) <= NEAR_RELEASE


def form_order(material, style_, bpm: float | None = None, mood=()) -> list[str]:
    """The style's forms in the order the song's card asks for them, nothing laid on the song: first those whose first drop
    is written near the owner's release, among them by the drop idea the song gives most (``drop_ideas``, ideas alike told
    apart by its own number), then by how near the release the first drop lies."""
    s = style(style_) if isinstance(style_, str) else style_
    bpm = bpm or s.tempo.usual
    liked = _liked(s, bpm, mood)
    if getattr(material, "lyrics", None) is None:
        return liked
    have = drop_ideas(material)
    ideas = [i for i in forms.IDEAS if any(forms.form(n).drop == i for n in liked)]
    most = max(have[i][0] for i in ideas)
    alike = [i for i in ideas if have[i][0] >= most - IDEA_TIE]
    turn = _number(material) % len(alike)
    wanted = alike[turn:] + alike[:turn] + sorted((i for i in ideas if i not in alike), key=lambda i: -have[i][0])

    def rank(name: str) -> tuple:
        intro, after = _as_written(name, bpm)
        short = forms.form(name).length == "radio"                  # a radio form holds a third to all of a long song
        edit = forms.form(name).length == "extended"                # a DJ's long edit is not the remix, unless asked for
        return (short != ("radio" in mood), edit != ("extended" in mood), not _near(name, bpm), wanted.index(forms.form(name).drop),
                abs(after - forms.NEAREST[1]), abs(intro - forms.NEAREST[0]), liked.index(name))

    return sorted(liked, key=rank)


def form_for(material, style_, bpm: float | None = None, mood=()) -> dict:
    """``{"name", "idea", "why"}``: THE form for this song in this style, which the draft takes. The forms are laid on the
    song one at a time in the order its card asks for (``form_order``) until one fits: the lines of the song kept, its sung
    sections not grown long, the first drop near the owner's release. ``style_``: a name or a ``Style``."""
    s = style(style_) if isinstance(style_, str) else style_
    bpm = bpm or s.tempo.usual
    order = form_order(material, s, bpm, mood)
    if getattr(material, "lyrics", None) is None:
        return {"name": order[0], "idea": forms.form(order[0]).drop, "why": "the song's lines are not read: the style's first form"}
    have = drop_ideas(material)

    def taken(name: str) -> dict:
        idea = forms.form(name).drop
        why = have[idea][1] if have[idea][0] > 0.3 else "the song gives no drop idea more than another: by its own number"
        return {"name": name, "idea": idea, "why": f"drop on a {idea}: {why}"}

    grown, far = [], None
    for name in order:
        # where a full form keeps the song's lines, however it has to grow, the DJ's edit is not taken in its place
        if forms.form(name).length == "extended" and "extended" not in mood and (far or any(not short for short, *_ in grown)):
            break
        if far and not _near(name, bpm):
            break
        kept, longer, intro, after = _fit(material, name, bpm)
        if (kept is None or kept >= forms.LINES_KEPT) and longer <= LONGER_MOST and after is not None:
            if abs(after - 1 - intro - forms.NEAREST[1]) <= NEAR_RELEASE:
                return taken(name)
            far = far or name
        short = (kept or 0) < forms.LINES_KEPT
        grown.append((short, 0 if short else longer, -(kept or 0), name))       # under 70 %: the one that keeps most
    if far:
        return taken(far)
    short, _, _, name = min(grown)
    why = (f"every form keeps under {forms.LINES_KEPT:.0%} of this song's singing: the one that keeps most" if short else
           f"no form holds this song's singing without growing more than {LONGER_MOST} bars: the one that grows least")
    return {"name": name, "idea": forms.form(name).drop, "why": why}


def _form_for(s: Style, material, bpm: float, mood: list[str]) -> str:
    return form_for(material, s, bpm, mood)["name"]


TIE = 0.02          # scores this near the first of their place share it: the rules cannot tell them apart (our judgement)


def suits(material, mood: str = "", hand_drums: bool | None = None, plucked: bool | None = None) -> dict:
    """The answer of ``_suits``, worked out once a run for the same files, wish and card, and handed out as a copy."""
    if isinstance(material, dict):
        return _suits(material, mood, hand_drums, plucked)
    held = forms.run_cache(material)
    card = (song_facts(material, mood, hand_drums, plucked, heard=False), drop_ideas(material), _number(material))
    key = ("suits", str(FOLDER), hand_drums, plucked, json.dumps(card, sort_keys=True, default=str))
    if key not in held:
        held[key] = _suits(material, mood, hand_drums, plucked)
    return copy.deepcopy(held[key])


def _suits(material, mood: str, hand_drums: bool | None, plucked: bool | None) -> dict:
    """``{"suits": [three of {"name", "variant", "bpm", "stretch", "score", "place", "form", "reason"}], "not": {"name", "reason"},
    "note"}``: the styles for this song, best first, ties sharing a ``place``, and one that does not suit it. A judgement by
    rules, not a probability."""
    facts, rated = song_facts(material, mood, hand_drums, plucked, heard=False), []          # the card alone: no audio
    for name in names():
        if problems(name):
            continue
        variant = propose_variant(name, facts)[0][0]
        s = style(name, variant or None)
        how, target, need, way = _taken(s.tempo, facts["bpm"])
        if abs(need) <= s.tempo.most_stretch + 1e-9:             # a stretch of 2 % is not heard in a voice: it costs nothing
            how = (1 - 0.4 * max(abs(need) - FREE_STRETCH, 0) / s.tempo.most_stretch) * (1.0 if way == "straight" else 0.8)
        keep, pros, cons = _rate(s, _likes(s, name), facts)
        within = abs(need) <= s.tempo.most_stretch + 1e-9
        tempo = f"{facts['bpm']:g} BPM{'' if way == 'straight' else f' in {way} time'} to {round(target, 1):g} ({need:+.1%}" + (
            ")" if within else ", more than the singer bears)")
        rated.append({"name": name, "variant": variant, "bpm": round(target, 1), "stretch": round(need, 4), "raw": how * keep,
                      "tempo": tempo, "pros": pros, "cons": cons, "within": within, "off": _off_middle(_likes(s, name), facts)})
    # between two that fit alike: the one whose ranges the song sits deeper inside
    rated.sort(key=lambda x: (-round(x["raw"], 3), x["off"], abs(x["stretch"]), x["name"]))
    best, worst = rated[:3], rated[-1]
    # an Arabic song whose drums were read and play no hand drums: they may be offered, never claimed to be the song's
    taste = []
    if facts["arabic"] and not facts["hand_drums"]:
        taste = ["hand drums would be your taste: " + ("the song's drums ask for none" if facts["hand_drums"] is False else
                                                       "its card does not say, and they are not read from the audio here")]
    out = [{"name": x["name"], "variant": x["variant"], "bpm": x["bpm"], "stretch": x["stretch"], "score": round(min(max(x["raw"], 0.0), 1.0), 3),
            "form": form_order(material, style(x["name"]), x["bpm"], facts["mood"])[0],
            "reason": "; ".join([x["tempo"], *x["pros"][:2], *x["cons"][:1], *taste])} for x in best]
    leader = None
    for k, x in enumerate(out, 1):
        if leader is None or leader["score"] - x["score"] > TIE + 1e-9:
            leader, x["place"] = x, k
        else:
            x["place"] = leader["place"]
    against = worst["cons"][:2] or (["nothing speaks against it but that the others fit it better"] if worst["within"] else [])
    return {"suits": out, "not": {"name": worst["name"], "reason": "; ".join([worst["tempo"], *against])},
            "note": NOTE}


def tool(material, mood: str = "", hand_drums: str = "") -> str:
    """mood (words for the song or the wish), hand_drums (yes, no): the three styles that suit this song, and one that does not."""
    known = {"yes": True, "no": False}.get(str(hand_drums).lower())
    found = suits(material, mood, known)
    places = [x["place"] for x in found["suits"]]
    rows = [f"{x['place']}{' (tied)' if places.count(x['place']) > 1 else ''}. {x['name']}" + (f", variant {x['variant']}" if x["variant"] else "")
            + f", form \"{x['form']}\": {x['reason']}." for x in found["suits"]]
    if len(set(places)) < len(places):
        rows.append("Tied styles fit equally by these rules: the order between them means nothing, so take the one your plan is better in.")
    return "\n".join([f"STYLES for this song. {found['note']}", *rows, f"Does not suit: {found['not']['name']}: {found['not']['reason']}.",
                      "Choose another only with a reason, written in the score's \"why\".",
                      "A form named here is the one tried first: the draft takes another where the song's lines do not fit it."])


# ---------------------------------------------------------------- the finish a sound brings along
FINISHES = Path(__file__).parent / "finishes.toml"
_ORIENTAL = ("zither.", "synth.pluck_wood", "synth.pluck_bright", "wind.", "reed.", "lute.", "fiddle.", "synth.reed_loud",
             "strings.violin", "synth.pluck_metal")
_KEYS = ("keys.", "piano.", "epiano.", "organ.")


def element_of(track: dict, role: str) -> str | None:
    """Which of the desk's finishes a track is. None for the song's own parts (the recordings are left as they are), but for
    the voice, and none for a doubling under a take."""
    if "part" in track:
        return "voice" if role == "voice" else None
    if any("under" in p for p in track.get("play", [])):     # a doubling follows its take: nothing of its own after it
        return None
    sound = track["sound"]
    if role == "bass":
        return "808" if sound.startswith("bass.808") else "bass"
    if role in ("chords", "texture"):
        return "pad" if role == "texture" or sound.startswith("pad.") else "keys" if sound.startswith(_KEYS) else "chords"
    if role == "lead":
        return "oriental_lead" if sound.startswith(_ORIENTAL) else "pluck" if "pluck" in sound else "lead"
    return {"kick": "kick", "snare": "clap", "hats": "hats", "percussion": "hand_percussion", "voice": "voice"}.get(role)


def finish_for(style_name: str | None, track: dict, role: str, bpm: float) -> list[dict] | None:
    """The finishing chain a style lays on this track when the score writes no strip; None where it lays none."""
    if not style_name or not FINISHES.is_file():
        return None
    row = forms.parsed(FINISHES.read_text(encoding="utf-8")).get(style_name, {})
    element = element_of(track, role)
    if element not in row.get("elements", []):
        return None
    from . import devices       # deferred: the desk is not needed to read a style

    offset = row.get("side_db", {}).get(element, 0)
    return [{**d, "side_db": max(d["side_db"] + offset, -60)} if d["kind"] == "widen" and offset else d for d in devices.finish(element, bpm)]
