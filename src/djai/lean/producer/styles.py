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
    lufs = -8.0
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

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from . import forms, score

FOLDER = Path(__file__).parent / "styles"
TAKES = {"straight": 1.0, "half": 2.0, "double": 0.5}     # the score's "stretch": remix bars a song bar
DRUMS = ("kick", "snare", "hats", "percussion")
DEGREES = ("1", "b2", "2", "b3", "3", "4", "b5", "5", "b6", "6", "b7", "7", "8")
SECONDS = (150.0, 240.0)
EXTENDED = 480.0                                          # the longest a DJ edit may be
RADIO = 120.0                                             # the shortest a radio form may be
TIE = 0.10                                                # variants this close in tempo fit are named together
FORMS = ("club", "radio")
OVERRIDES = {"tempo": ("low", "high", "usual", "takes", "most_stretch", "lift", "words"), "swing": ("usual", "most", "words"),
             "balance": score.ROLES, "duck": score.ROLES, "master": ("lufs", "clip_db"), "bass": ("sound",)}     # what a variant may change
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
        return tomllib.loads(source)
    path = Path(source)
    if path.suffix != ".toml":
        path = FOLDER / f"{source}.toml"
    return tomllib.loads(path.read_text(encoding="utf-8"))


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


def _variant_tables(data: dict) -> list[str]:
    tables, out = data.get("variants", {}), []
    if not isinstance(tables, dict) or not all(isinstance(t, dict) for t in tables.values()):
        return ["variants: a table for each, [variants.<name>]"]
    for name, over in tables.items():
        said = f"variant {name!r}"
        wrong = [] if name in _tags(data) else [f"{said}: no pattern and no arrangement carries it"]
        wrong += [f"{said}: may change {', '.join(OVERRIDES)} (their own keys), not {key} = {change}" for key, change in over.items()
                  if key not in OVERRIDES or not isinstance(change, dict) or set(change) - set(OVERRIDES[key])]
        if not wrong:
            merged = _merged(data, name)
            if not _SOUND.match(str(merged["bass"].get("sound"))):
                wrong.append(f"{said}: bass sound is a family or family.name")
            wrong += [f"{said}: {w}" for w in _tempo(merged) + _mix(merged)]
        out += wrong
    return out


def _rules(data: dict) -> list[str]:
    """``[rules]``, what a score of the style must keep (``style_rules``), and the arrangements against it."""
    rules = data.get("rules")
    if rules is None:
        return []
    light = rules.get("light") if isinstance(rules, dict) else None
    if not (isinstance(light, dict) and _texts(rules.get("drop_lead")) and _texts(rules.get("new_chords"))
            and set(rules["new_chords"]) <= set(score.KINDS) and _range(rules.get("under_singer_db"), 0, 30)
            and _num(rules.get("layer_under_db"), 0, 30) and _num(rules.get("bass_line_match"), 0, 1)
            and isinstance(rules.get("build_bars"), list) and rules["build_bars"] and all(_num(x, 1, 32) for x in rules["build_bars"]) and _num(rules.get("lines_kept"), 0, 1) and _texts(light.get("never"))
            and _num(light.get("most_ratio"), 1, 20) and _num(light.get("most_duck_db"), 0, 40)):
        return ["rules: needs drop_lead, layer_under_db, light {most_ratio, most_duck_db, never}, under_singer_db, new_chords, "
                "bass_line_match, build_bars and lines_kept"]
    out = []
    for a in data["arrangements"]:
        said, parts = f"arrangement {a.get('name')!r}", a.get("sections") or []
        builds = [s["bars"] for s in parts if s["kind"] == "build"]
        if not builds or set(builds) - set(rules["build_bars"]):
            out.append(f"{said}: a build, each of {', '.join(map(str, rules['build_bars']))} bars")
        for s in parts:
            if s["kind"] not in rules["new_chords"] and set(s["roles"]) & {"chords", "texture"}:
                out.append(f"{said}: new chords and pads only in the drops, not in a {s['kind']}")
            if s["kind"] not in ("drop", "build") and "voice" in s["roles"] and "song" not in s["roles"]:
                out.append(f"{said}: the singer in a {s['kind']} has the song's own instruments under them (role \"song\")")
    return sorted(set(out), key=out.index)


def _forms(data: dict) -> list[str]:
    liked = data.get("forms", [])
    if not isinstance(liked, list):
        return ["forms: a list of names"]
    return [f"forms: there is no form {name!r}: {', '.join(forms.names())}" for name in liked if name not in forms.names()]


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
        out += _tempo(data) + _drums(data) + _clips(data, "bass") + _clips(data, "chords") + _arrangements(data) + _mix(data)
        return out or _rules(data) + _forms(data) + _variant_tables(data)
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
        tuple(Pattern(p["role"], p["name"], p["sound"], p["want"], tuple(p["energy"]), p["pattern"], bool(p.get("fill")), p.get("variant", ""))
              for p in d["drums"]),
        {**d["bass"], "patterns": tuple(_clip(c) for c in d["bass"]["patterns"])},
        {**d["chords"], "patterns": tuple(_clip(c) for c in d["chords"]["patterns"])},
        dict(d["hook"]),
        tuple(Arrangement(a["name"], a["words"], tuple(Section(s["kind"], s["bars"], s["energy"], tuple(s["roles"])) for s in a["sections"]),
                          bool(a.get("extended")), a.get("form", "club"), a.get("variant", "")) for a in d["arrangements"]),
        tuple(dict(x) for x in d["transitions"]), dict(d["balance"]), dict(d["duck"]), dict(d["sends"]), dict(d["width"]), d["master"]["lufs"], variants, variant or "", dict(d.get("rules") or {}),
        clip_db=d["master"].get("clip_db"), forms=tuple(d.get("forms", [])))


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
    out += [f"master {s.lufs:g} LUFS"] if s.lufs != base.lufs else []
    out += [f"{role} {s.balance[role]:g} dB" for role in s.balance if s.balance[role] != base.balance[role]]
    out += [f"{role} ducked {d['depth_db']:g} dB" for role, d in s.duck.items() if d != base.duck.get(role)]
    return ", ".join(out) or "patterns and arrangements only"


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
    out += [f"- {p.role} \"{p.name}\"{_of_variant(p)}{' (fill)' if p.fill else ''}, {_energy(p.energy)}, sound {p.sound} ({p.want}): {p.pattern}"
            for p in s.drums]
    out += ["", f"BASS, sound {s.bass['sound']}: {s.bass['words']}", "notes are [bar, step, length in sixteenths, chord degree, velocity]"]
    out += [f"- \"{c.name}\"{_of_variant(c)}, {_energy(c.energy)}, {c.bars} bar(s): {[list(n) for n in c.notes]} {c.words}".rstrip() for c in s.bass["patterns"]]
    out += ["", f"CHORDS, sound {s.chords['sound']}: {s.chords['words']}",
            f"A chord every {s.chords['every_bars'][0]:g} to {s.chords['every_bars'][1]:g} bars. Under a maqam: {s.chords['maqam']}",
            "Progressions: " + "; ".join("-".join(r) for r in s.chords.get("progressions", [])), "struck at [bar, step, length, velocity]"]
    out += [f"- \"{c.name}\"{_of_variant(c)}, {_energy(c.energy)}, {c.bars} bar(s): {[list(n) for n in c.notes]} {c.words}".rstrip() for c in s.chords["patterns"]]
    out += ["", f"HOOK on {', '.join(s.hook['sounds'])}, octave {s.hook['octave']}: {s.hook['words']}", "", "ARRANGEMENTS (kind bars energy: roles)"]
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
    if s.forms:
        out += ["", "FORMS it likes (tool \"form\" fits one to the song): " + ", ".join(s.forms)]
    if r := s.rules:
        out += ["", f"RULES a score of this style must keep (checked): a drop is led by, in this order, {', then '.join(r['drop_lead'])}; "
                f"an instrument over the recording lies {r['layer_under_db']:g} dB or more under it; the recording takes no "
                f"{' or '.join(r['light']['never'])}, compression {r['light']['most_ratio']:g}:1 and ducking {r['light']['most_duck_db']:g} dB at most; "
                f"under the singer the song's own instruments {r['under_singer_db'][0]:g} to {r['under_singer_db'][1]:g} dB under the voice; "
                f"new chords and pads only in the {' and '.join(r['new_chords'])}; new bass is the song's own line; builds of "
                f"{', '.join(map(str, r['build_bars']))} bars, each ending in a hole of a beat to a bar, a looped singer cut to a half, a quarter "
                "and an eighth; no section doing an earlier one's job with nothing new; the song's order; "
                f"{r['lines_kept']:.0%} of the distinct lines or more"]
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


def _tempo_fit(t: Tempo, bpm: float) -> tuple[float, str]:
    best = (0.0, "")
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
        if how > best[0] or not best[1]:
            as_ = "" if way == "straight" else f" taken in {way} time"
            best = (how, f"{bpm:g} BPM{as_} to {round(target, 1):g} is {need:+.1%}" + ("" if within else ", too much stretch"))
    return best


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
