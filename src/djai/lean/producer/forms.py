"""Whole-song forms as data (``forms.toml``), read from measured and released remixes, and fitted to a song (DJAI-683, 712).

``names()``, ``form(name)``, ``problems()``: the data. ``adapt(form, length)``: its sections as a radio, full or extended cut.
``plan(name, material, length=None, bpm=None)``: that cut laid on a song, bar by bar: what plays, what leaves, which of the
singer's takes go where (the song's order, each take in its place in the bar), the hook from its recording when it is played
and from the singer when it is sung, the verses made longer until 70 % of the singing stays (``kept_share``). ``tool`` is the producer's
tool "form". ``faults(score)``: a section that does an earlier section's job with nothing new, in words.

A plan is a proposal the producer changes, not a score: takes end at a breath only where the song folder's voice shows one
near, and nothing here has been heard.
"""
from __future__ import annotations

import copy
import json
import math
import tomllib
from collections import Counter
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from . import score as score_rules

FILE = Path(__file__).parent / "forms.toml"
JOBS = {"mix-in": "intro", "intro": "intro", "hook": "chorus", "verse": "verse", "ride": "chorus", "build": "build",
        "drop-chops": "drop", "drop-sung": "drop", "drop-hook": "drop", "turn": "drop", "break": "break", "mix-out": "outro", "outro": "outro"}
VOICES = ("none", "verses", "more", "hook-lines", "hook-bar", "every-second", "chops", "loop")
LENGTHS = ("radio", "full", "extended")
IDEAS = ("recorded hook", "short sung hook", "long tune", "chopped phrase")      # what a form's drops are built on
PLAYS = (*score_rules.ROLES, "chops")
OPENING = "opening hook"        # the name of a section that opens on the hook: its singing may come from anywhere in the song
LINES_KEPT, LONGER_BY, LONGEST_MORE = 0.7, 4, 64     # the share a plan must keep; bars a step, and the most a form grows
RADIO_S = 210.0                             # a radio cut grows to keep the words no further than this
FIRST_DROP = (8, 44)                        # bars from the end of the DJ intro (the mix-in) to the first drop
FIRST_DROP_S = 93.0                         # ... and the latest it comes in time
NEAREST = (16, 23)                          # the owner's release (DJAI-712): its DJ intro, and its first drop that many bars on
FIRST_DROP_READ = ("n = 7 released remixes, bars from 0 at each release's own tempo: the beat intro is where the low end is already the "
                   "drop's and 300 to 3400 Hz lie 5 dB or more under it; each bar's level under 120 Hz and from 300 to 3400 Hz is read "
                   "against the eight bars of the first drop (counted by the lead; nothing listened)")
BUILD_LEAST = 8                             # bars: the owner's least for a build (1 January 2027)
PIECE_BARS = 4                              # a long take is judged for old drums in stretches of this
CUTS = (120, 180, 250)                      # Hz: the high-passes tried on a dirty take, the lowest that reads clean is used
STOP_BEATS = 0.25                           # the way down of a chop that stops in a vowel, remix beats
DJ_BARE = 8                                 # bars a way in may open with no bass, and a way out may end with none
CARRIED_FROM = 180                          # Hz: from this cut the take has lost its body: our bass and a pad carry it
BREATH_REACH = 2.0                          # bars a stretch of singing may grow to end at a breath
VOICE_PARTS = ("voice", "lead", "backing")


@dataclass(frozen=True)
class Section:
    job: str
    bars: int
    energy: float
    plays: tuple[str, ...]
    voice: str
    leaves: tuple[str, ...] = ()
    new: str = ""              # what a repeated job brings that the first did not
    build: str = ""            # how the build works
    radio: bool = True         # False: left out of a radio cut
    full: bool = True          # False: only in the extended cut
    why: str = ""              # why a sung section, or one with a kick, has no bass
    build_kind: str = ""       # a build's kind, of the build tool's (buildups.KINDS): unlike the build before it
    opening: bool = False      # the hook a form opens on, before the song's order begins


@dataclass(frozen=True)
class Form:
    name: str
    length: str
    bpm: float
    source: str
    words: str
    sections: tuple[Section, ...]
    drop: str = ""             # what its drops are built on, of IDEAS

    @property
    def bars(self) -> int:
        return sum(s.bars for s in self.sections)


def _own(x):
    """A copy of what a TOML file held: dicts and lists anew, the rest as it is."""
    if isinstance(x, dict):
        return {k: _own(v) for k, v in x.items()}
    return [_own(v) for v in x] if isinstance(x, list) else x


@lru_cache(maxsize=64)
def _parsed(text: str) -> dict:
    return tomllib.loads(text)


def parsed(text: str) -> dict:
    """``tomllib.loads`` that parses a text once: naming the styles read the same files 130 times. What is handed out is
    the caller's own."""
    return _own(_parsed(text))


def read() -> dict:
    return parsed(FILE.read_text(encoding="utf-8"))


def names() -> list[str]:
    return [f["name"] for f in read()["forms"]]


def problems(data: dict | None = None) -> list[str]:
    """What is wrong with the forms, in words; [] when nothing is."""
    data, out = data or read(), []
    for f in data.get("forms") or []:
        said, seen = f"form {f.get('name')!r}", set()
        parts = f.get("sections") or []
        if f.get("length") not in LENGTHS:
            out.append(f"{said}: length is one of {', '.join(LENGTHS)}")
        if f.get("drop") not in IDEAS:
            out.append(f"{said}: drop says what its drops are built on, one of {', '.join(IDEAS)}")
        if not (f.get("source") and f.get("words") and parts):
            out.append(f"{said}: needs source, words and sections")
        for k, s in enumerate(parts, 1):
            here, job = f"{said}, section {k}", s.get("job")
            if job not in JOBS:
                out.append(f"{here}: job is one of {', '.join(JOBS)}")
            if s.get("voice") not in VOICES:
                out.append(f"{here}: voice is one of {', '.join(VOICES)}")
            if not (isinstance(s.get("bars"), int) and 1 <= s["bars"] <= 64 and 0 <= s.get("energy", -1) <= 1):
                out.append(f"{here}: bars 1 to 64 and energy 0 to 1")
            if not set(s.get("plays") or ["?"]) <= set(PLAYS) or not set(s.get("leaves", [])) <= set(PLAYS):
                out.append(f"{here}: plays and leaves are of {', '.join(PLAYS)}")
            if job == "build" and isinstance(s.get("bars"), int) and s["bars"] < BUILD_LEAST:
                out.append(f"{here}: a build is of {BUILD_LEAST} bars or more")
            bare = job not in ("mix-in", "mix-out", "intro", "outro", "build")
            if bare and (s.get("voice") != "none" or "kick" in s.get("plays", [])) and "bass" not in s.get("plays", []) and not s.get("why"):
                out.append(f"{here}: sung or beaten with no bass; add \"bass\" or say \"why\"")
            if job in seen and not s.get("new"):
                out.append(f"{here}: a second {job} says nothing new; write \"new\"")
            seen.add(job)
        out += [f"{said}: {w}" for w in _builds(parts)]
        if f.get("length") in ("full", "extended") and parts:                # step 34: the ways in and out are made
            for end, s in (("mix-in", parts[0]), ("mix-out", parts[-1])):
                if s.get("job") != end or s.get("bars", 0) < 8:
                    out.append(f"{said}: needs a {end} of 8 bars or more")
        if f.get("length") == "radio" and any(s.get("job") in ("mix-in", "mix-out") for s in parts):
            out.append(f"{said}: a radio form has no mix-in or mix-out")
    return out or ([] if data.get("forms") else ["there are no forms"])


def _builds(parts: list) -> list[str]:
    """Every run of drops has a build of its own right before it, and a build is of another kind than the one before."""
    from .buildups import KINDS

    out, kinds = [], []
    for k, s in enumerate(parts):
        if s.get("job") == "build":
            if s.get("build_kind") not in KINDS:
                out.append(f"section {k + 1}: a build says its build_kind, one of {', '.join(KINDS)}")
            elif kinds and kinds[-1] == s["build_kind"]:
                out.append(f"section {k + 1}: a build is of another kind than the one before ({s['build_kind']} again)")
            kinds.append(s.get("build_kind"))
        if JOBS.get(s.get("job")) == "drop" and (k == 0 or JOBS.get(parts[k - 1].get("job")) not in ("build", "drop")):
            out.append(f"section {k + 1}: this drop has no build of its own right before it")
    return out


# ---------------------------------------------------------------- a style's own arrangement, read as a form
NO_BASS = "no bass in the build: it leaves before the drop in every release read"


def _arranged(name: str):
    """``(style, arrangement)`` asked for as "style: name", or by a name only one style has; None where there is none."""
    from . import styles

    every = [(s, a) for s in styles.names() for a in styles.style(s).arrangements]
    found = [(s, a) for s, a in every if f"{s}: {a.name}" == name] or [(s, a) for s, a in every if a.name == name]
    return found[0] if len(found) == 1 else None


def _section(s, k: int, before: list[Section], radio: bool) -> Section:
    """One section of an arrangement as a form's: the job its kind and its singing make of it."""
    sung = "voice" in s.roles
    plays = tuple(r for r in s.roles if r in PLAYS)
    if s.kind == "intro":
        mixed = not sung and not radio and "kick" in plays and s.bars >= 8 and all(x.job == "mix-in" for x in before)
        job, voice = "mix-in" if mixed else "hook" if k else "intro", "more" if sung else "none"
    elif s.kind == "outro":
        job, voice = "mix-out" if not radio and s.bars >= 8 else "outro", "none"
    elif s.kind in ("verse", "pre"):
        job, voice = "verse", "verses" if sung else "none"
    elif s.kind in ("chorus", "bridge"):
        job, voice = ("ride", "more") if sung else ("hook" if s.kind == "chorus" else "break", "none")
    elif s.kind == "break":
        job, voice = "break", "verses" if sung else "none"
    elif s.kind == "build":
        job, voice = "build", "more" if sung else "none"
    else:
        job, voice = ("drop-sung", "hook-lines") if sung else ("drop-hook", "none")
    return Section(job, s.bars, s.energy, plays, voice, new=f"the arrangement's {s.kind}", build="as the style's arrangement has it"
                   if job == "build" else "", why=NO_BASS if job == "build" and "bass" not in plays else "")


def _lawful(parts: list[Section]) -> list[Section]:
    """The owner's rules on any arrangement: a build is of ``BUILD_LEAST`` bars or more, every run of drops has one right
    before it (made of the end of the part before, where there is none), and no build is of the kind of the one before."""
    out, k = list(parts), 0
    while k < len(out):
        s = out[k]
        if s.job == "build" and s.bars < BUILD_LEAST:
            if k and out[k - 1].bars - (BUILD_LEAST - s.bars) >= BUILD_LEAST:
                out[k - 1] = replace(out[k - 1], bars=out[k - 1].bars - (BUILD_LEAST - s.bars))
            out[k] = replace(s, bars=BUILD_LEAST)
        elif JOBS[s.job] == "drop" and (not k or JOBS[out[k - 1].job] not in ("build", "drop")):
            before = out[k - 1] if k else None
            made = Section("build", BUILD_LEAST, before.energy if before else 0.6, ("snare", "fx", *(
                ("song",) if before and "song" in before.plays else ())), "more" if before and before.voice != "none" else "none",
                new="the end of the part before as its build", build="the bass out, the drums thinning, a riser", why=NO_BASS)
            if before and before.bars > BUILD_LEAST and before.job not in ("mix-in", "intro"):
                out[k - 1] = replace(before, bars=before.bars - BUILD_LEAST)
            out.insert(k, made)
            k += 1
        k += 1
    last = ""
    for k, s in enumerate(out):
        if s.job == "build":
            kinds = ("loop", "held_word") if s.voice != "none" else ("riff", "snare")
            last = next(x for x in kinds if x != last)
            out[k] = replace(s, build_kind=last, voice="loop" if last == "loop" else s.voice)
    return out


def form(name: str) -> Form:
    found = next((f for f in read()["forms"] if f["name"] == name), None)
    if not found:
        got = _arranged(name)
        if not got:
            raise ValueError(f"there is no form {name!r}: {', '.join(names())}, or a style's arrangement as \"style: name\"")
        from . import styles

        style, made = got
        parts: list[Section] = []
        for k, s in enumerate(made.sections):
            parts.append(_section(s, k, parts, made.form == "radio"))
        length = "radio" if made.form == "radio" else "extended" if made.extended else "full"
        drop = "long tune" if any(s.job == "drop-sung" for s in parts) else "recorded hook"
        return Form(name, length, styles.style(style).tempo.usual, f"the {style} style's own arrangement", made.words, tuple(_lawful(parts)),
                    drop)
    sections = tuple(Section(**{**s, "plays": tuple(s["plays"]), "leaves": tuple(s.get("leaves", []))}) for s in found["sections"])
    return Form(found["name"], found["length"], found["bpm"], found["source"], found["words"], sections, found.get("drop", ""))


def _short(parts: list[Section]) -> list[Section]:
    """The radio cut of a longer form: it gets short without losing words. The DJ's way in and out become 4 bars, a build is
    of the least a build may be, of a run of drops one stays (the one that is sung, if one is) at 8 bars at most, and what
    has no singing and is no drop goes. The sung parts stay whole."""
    out: list[Section] = []
    for k, s in enumerate(parts):
        if s.job in ("mix-in", "mix-out"):
            job = "intro" if s.job == "mix-in" else "outro"
            if not any(x.job == job for x in out):
                out.append(replace(s, job=job, bars=4, voice="none"))
        elif JOBS[s.job] == "drop":
            if out and JOBS[out[-1].job] == "drop":
                continue
            run = parts[k:next((j for j in range(k, len(parts)) if JOBS[parts[j].job] != "drop"), len(parts))]
            one = next((x for x in run if x.voice == "hook-lines"), run[0])
            out.append(replace(one, bars=min(one.bars, 8)))
        elif s.job == "build":
            out.append(replace(s, bars=BUILD_LEAST))
        elif s.voice in ("verses", "more") or s.job in ("intro", "outro"):
            out.append(s)
    return out


def adapt(made: Form, length: str | None = None) -> list[Section]:
    """The form's sections as a radio, full or extended cut; None or its own length: as it is written."""
    length = length or made.length
    if length not in LENGTHS:
        raise ValueError(f"length is one of {', '.join(LENGTHS)}")
    parts = list(made.sections)
    if length == made.length:
        return parts
    if length == "radio":
        return _short(parts)
    if made.length == "radio":
        back = {"intro": "mix-in", "outro": "mix-out"}
        beat = ("kick", "snare", "hats", "percussion")
        if parts[0].job != "intro":
            parts.insert(0, Section("intro", 8, 0.5, beat, "none"))
        if parts[-1].job != "outro":
            parts.append(Section("outro", 8, 0.5, beat, "none"))
        parts = [replace(s, job=back[s.job], bars=8, plays=beat, voice="none") if s.job in back else s for s in parts]
    size = 16 if length == "extended" else 8
    parts = [replace(s, bars=size) if s.job in ("mix-in", "mix-out") else s for s in parts]
    return parts if length == "extended" else [s for s in parts if s.full]


def drop_time(sections: list[Section], bpm: float) -> tuple[int, int, float]:
    """``(bars of DJ intro, bars from its end to the first drop, seconds to the first drop)``."""
    intro = 0
    for s in sections:
        if s.job != "mix-in":
            break
        intro += s.bars
    start = 0
    for s in sections:
        if JOBS[s.job] == "drop":
            break
        start += s.bars
    return intro, start - intro, start * 240 / bpm


def _in_time(sections: list[Section], bpm: float) -> bool:
    if not any(JOBS[s.job] == "drop" for s in sections):          # a song form with no drop: the rule has nothing to time
        return True
    _, after, seconds = drop_time(sections, bpm)
    return after <= FIRST_DROP[1] and seconds <= FIRST_DROP_S + 1e-6


def _early(sections: list[Section], bpm: float) -> list[Section]:
    """The sections with the first drop no later than the releases have it: the sung sections before it are shortened four
    bars at a time, the longest first; a way in that is still too long gives up bars last."""
    parts = list(sections)
    while not _in_time(parts, bpm):
        first = next(k for k, s in enumerate(parts) if JOBS[s.job] == "drop")
        sung = [k for k in range(first) if parts[k].job in ("verse", "ride", "hook", "break")]
        long = [k for k in sung if parts[k].bars > 8]
        spare = [k for k in sung if parts[k].job != "verse"]
        way_in = [k for k in range(first) if parts[k].job == "mix-in" and parts[k].bars > 8]
        short = [k for k in sung if parts[k].bars > 4]
        if long or (short and not spare and not way_in):
            k = max(long or short, key=lambda k: (parts[k].bars, parts[k].job == "verse"))
            parts[k] = replace(parts[k], bars=parts[k].bars - 4 if parts[k].bars >= 8 else 4)
        elif spare:
            del parts[spare[0]]
        elif way_in:
            parts[way_in[-1]] = replace(parts[way_in[-1]], bars=parts[way_in[-1]].bars - 8)
        else:
            break
    return parts


# ---------------------------------------------------------------- a form laid on a song
def _frac(bar: float) -> float:
    return round(bar - math.floor(bar), 3)


def _tidy(x: float) -> float | int:
    return int(round(x)) if abs(x - round(x)) < 1e-6 else round(x, 3)


def _take(part: str, a: float, b: float, at: float) -> dict:
    tidy = [_tidy(x) for x in (a, b, at)]
    return {"part": part, "take": tidy[:2], "at": tidy[2]}


def _once(song) -> dict:
    """What has been read of this song's voice, kept with it for the next plan; a song that can keep nothing is read anew."""
    return song.__dict__ if hasattr(song, "__dict__") else {}


class _Song:
    """What a plan reads of a song."""

    def __init__(self, material):
        self.material, self.bars = material, material.bars
        self.phrases = _within(material.phrases, material.bars)
        self.lines = [_within(line["places"], material.bars) for line in material.lyrics["lines"]]
        hook = material.tunes.get("riff")
        self.hook = hook if hook is not None and hook.part not in VOICE_PARTS else None
        self.chorus = [(s["from"], s["to"]) for s in material.sections if s["kind"] == "chorus"]
        if not self.chorus and self.lines:
            a, _ = max(self.lines, key=len)[0]
            self.chorus = [(a, min(a + 8, self.bars + 1))]
        loops = sorted((x for x in getattr(material, "loops", []) if x["bars"] == 1),
                       key=lambda x: (x.get("strength", 0) <= 0, not x.get("clean_start"), not x.get("clean_end"), -x.get("strength", 0)))
        self.heard = getattr(getattr(material, "song", None), "audio", None) is not None          # the voice itself can be read
        # the pieces of the singer that can be played alone and again (``clean_piece``), the best first: what is chopped and
        # looped, and what a repeated section may answer with. One bar of the loops, the chorus, the lines, else of any beat
        # in them; where no one-bar piece is clean, a two-bar one is chopped; where none is, nothing is
        bars = [*(x["bar"] for x in loops), *(math.floor(a) + k for a, z in self.chorus for k in range(max(1, int(z - a)))),
                *(math.floor(a) for a, _ in self.phrases)]
        self.places = list(dict.fromkeys([*bars, *(x + k / 4 for x in bars for k in (1, 2, 3))]))
        self.pieces = [x for x in self.places if self.clean_piece(x, x + 1)]
        self.loop, self.span = (self.pieces[0], 1) if self.pieces else (self.piece(2), 2)
        self.held = self.span                   # the bars of the loop that sound
        if self.loop is None and self.heard:    # no piece of whole words: a bar that stops as its vowel dies away, sung
            for x in self.places:               # from its first half beat, or the stutters cut from it are silent
                if self.on_beat(x, x + 0.125) and (held := self._short(x, 1.0, True)):
                    self.loop, self.span, self.held = x, 1, held
                    break
        self.unchopped = False                  # a section wanted a chop and no piece is clean
        self.breaths: list[float] = []
        self.pauses: list[float] = []           # every place where nothing is heard: where a take may begin or end
        self.cut_anyway: list[str] = []
        # no instrument take is laid from the silence a recording may begin with, and the hook is taken where it sounds
        self.begins = _first_heard(material.song) if self.heard else 1.0
        self.hook_at = None
        if self.hook is not None:
            self.hook_at = next((w for w in [self.hook.from_, *self.hook.where] if w >= self.begins - 0.05), self.hook.from_)
        if getattr(material, "song", None) is not None:
            from . import voice

            read = _once(material.song)
            if "_forms_breaths" not in read:                    # half a second and more a reading, asked by every plan
                read["_forms_breaths"] = voice.cut_points(material.song)
                read["_forms_pauses"] = sorted({*read["_forms_breaths"], *(_pauses(material.song) if self.heard else [])})
            self.breaths, self.pauses = list(read["_forms_breaths"]), list(read["_forms_pauses"])

    def clean_piece(self, a: float, b: float) -> bool:
        """Can song bars ``a`` to ``b`` of the singer be chopped or looped? They must pass voice's two tests: quiet where they
        begin and end (``voice.cut_clean``), and starting on a beat (``voice_loops.on_beat``)."""
        if not (1 <= a and b <= self.bars + 1):
            return False
        if not self.heard:
            return True
        from . import voice

        return self.sung(a, b) and self.on_beat(a, b) and voice.cut_clean(self.material.song, a, b)

    def sung(self, a: float, b: float) -> bool:
        """Does he surely sing from song bar ``a`` to ``b``? The draft's one rule for a loop of the singer
        (``hook_part.sung_there``), asked here so that a form picks another bar rather than lose its loop."""
        song = self.material.song
        if not (self.heard and "mix" in song.audio):             # read on a loaded song only
            return True
        from . import hook_part

        read = _once(song).setdefault("_forms_sung", {})        # it reads the whole voice each time
        if (a, b) not in read:
            read[a, b] = hook_part.sung_there(self.material, a, b)
        return read[a, b]

    def piece(self, length: float) -> float | None:
        """The first place whose ``length`` bars are a clean piece, or None."""
        return next((x for x in self.places if self.clean_piece(x, x + length)), None)

    def in_hook(self, a: float, b: float) -> bool:
        """Is song bars ``a`` to ``b`` of the hook line?"""
        return any(x - 0.25 <= a and b <= y + 0.25 for x, y in self.hook_spans())

    def hook_spans(self) -> list[tuple[float, float]]:
        """Where the hook is, in song bars, for what is chopped or looped in a drop. First the material's one list
        (``hook_places``: the most sung line, else the strongest melody); where that gives no clean piece, the recorded and
        the sung hook and the chorus; where those give none either, nowhere: the drop is led by an instrument."""
        if "_spans" not in self.__dict__:
            wider = [*self.chorus]
            for tune in (self.hook, _sung_hook(self)):
                if tune is not None:
                    wider += [(w, w + tune.bars) for w in (tune.where or [tune.from_])]
            line = self.material.hook_places("chop") if hasattr(self.material, "hook_places") else []
            for tier, spans in (("line", [(a, b) for a, b in line]), ("wider", wider), ("none", [])):
                for read in ("_hook_pieces", "_drop_loop", "_shorts", "_ranked"):
                    self.__dict__.pop(read, None)
                self.__dict__["_spans"], self.__dict__["_tier"] = spans, tier       # set first: what follows reads them
                if tier == "none" or self.drop_loop() or self.shorts():
                    break
        return self.__dict__["_spans"]

    def hook_said(self, chopped: bool) -> str:
        """Why a drop's chop comes from where it does, or why it has none: for the score."""
        self.hook_spans()
        if not chopped:
            return "no chop: the hook gives no clean piece, so the drop is led by an instrument or the recording"
        if self.__dict__["_tier"] == "line":
            return "chops cut from the most sung line (or the strongest melody where no line repeats)"
        return "chops cut from the recorded or sung hook or the chorus: the most sung line gives no clean piece"

    def from_start(self, x: float) -> bool:
        """Is the singer there from song bar ``x`` on: a syllable on a beat within the first half beat?"""
        return self.on_beat(x, x + 0.125)

    def hook_pieces(self, length: float = 1) -> list[float]:
        """The places whose ``length`` bars are a clean piece of the hook line that sings from its start: all that a drop
        may chop or loop (the owner: the best part that makes sense in a drop)."""
        kept = self.__dict__.setdefault("_hook_pieces", {})
        if length not in kept:
            first = [p["from"] for p in self.ranked() if abs(p["to"] - p["from"] - length) < 0.02]
            kept[length] = list(dict.fromkeys([*first, *(x for x in self.hook_starts() if self.in_hook(x, x + length)
                                                         and self.from_start(x) and self.clean_piece(x, x + length))]))
        return kept[length]

    def hook_starts(self) -> list[float]:
        """Where a piece of the hook line may begin: the places a piece is looked for, best first, then every beat of the line."""
        beats = [k / 4 for a, b in self.hook_spans() for k in range(math.floor(a * 4), int(b * 4) + 1) if k >= 4]
        return list(dict.fromkeys([*self.places, *beats]))

    def ranked(self) -> list[dict]:
        """The pieces of the hook's line that serve a drop, in voice's order (``voice_loops.hook_order``: the cleanest first):
        two bars at most, starting on a beat, not inside a word, ending where nothing cuts through singing, no old drums."""
        if "_ranked" not in self.__dict__:
            got = []
            if self.heard and "mix" in self.material.song.audio and hasattr(self.material, "hook_places"):   # a loaded song
                got = [p for p in _hook_order(self.material) if p["on_beat"] and p["start"] != "through" and p["end"] != "through"
                       and p["drums"] != "fault" and p["to"] - p["from"] <= 2.02 and self.in_hook(p["from"], p["to"])
                       and self.sung(p["from"], p["to"])]
            self.__dict__["_ranked"] = got
        return self.__dict__["_ranked"]

    def drop_loop(self) -> tuple[float, int, float] | None:
        """``(song bar, bars of the figure, bars of it that sound)`` of what a drop of chops repeats: one clean bar of the
        hook line, of whole words or ending in a vowel's fall; else, where it has no two short pieces either, two bars."""
        if "_drop_loop" not in self.__dict__:
            got = None
            if self.__dict__.get("_tier") == "line" and self.ranked():
                best = self.ranked()[0]
                long = round(best["to"] - best["from"], 3)
                got = (best["from"], 1 if long <= 1.02 else 2, long if long <= 1.02 else min(long, 2.0))
            got = got or next(((x, 1, 1.0) for x in self.hook_pieces()), None)
            for ends in (lambda x: self._short(x, 1.0, True), lambda x: self._at_word(x, 1.0)):
                if got is None and self.heard:
                    got = next(((x, 1, held) for x in self.hook_starts() if self.in_hook(x, x + 1) and self.from_start(x)
                                and (held := ends(x))), None)
            if got is None and not self.shorts():
                got = next(((x, 2, 2.0) for x in self.hook_pieces(2)), None)
            self.__dict__["_drop_loop"] = got
        return self.__dict__["_drop_loop"]

    def _at_word(self, x: float, n: float) -> float | None:
        """The bars of a piece of ``n`` bars at most begun at song bar ``x`` where a word of the transcript starts there
        (connected singing leaves no silence before it), ended where nothing is sung or a vowel dies away; None where ``x``
        lies inside a word or no such end comes in its second half."""
        song = self.material.song
        if not (getattr(song, "folder", None) and 1 <= x and x + n <= self.bars + 1 and self.sung(x, x + n)):
            return None
        from . import voice

        kept = _once(song).setdefault("_forms_at_word", {})
        if (x, n) not in kept:
            kept[x, n] = None
            lo, said = int(round(song.at(x))), voice.words(song)
            slack, late = int(0.03 * voice.RATE), int(0.08 * voice.RATE)
            if not any(a + slack < lo < b - slack for a, b in said) and any(lo - slack <= a <= lo + late for a, _ in said):
                hi, least = int(round(song.at(x + n))), int(round(song.at(x + n / 2)))
                bar = int(round(song.at(x + 1))) - lo
                for end in range(hi, least - 1, -int(0.01 * voice.RATE)):       # voice's two ways an end is clean
                    if voice._quiet(song, end - int(0.03 * voice.RATE), end) or voice._falls(song, end):
                        kept[x, n] = math.floor((end - lo) / bar * 1000 + 1e-6) / 1000
                        break
        return kept[x, n]

    def _short(self, x: float, n: float, fall: bool) -> float | None:
        """The bars of a short piece begun at song bar ``x``, ``n`` at most: ``n`` where both ends are quiet; with ``fall``,
        as far as its vowel dies away (``voice.piece_end``); None where it cannot be played."""
        if not fall:
            return n if self.clean_piece(x, x + n) else None
        if not (1 <= x and x + n <= self.bars + 1 and self.on_beat(x, x + n) and self.sung(x, x + n)):
            return None
        from . import voice

        ends = _once(self.material.song).setdefault("_forms_ends", {})      # read once: every form asks the same places
        if (x, n) not in ends:
            ends[x, n] = voice.piece_end(self.material.song, x, n)
        end = ends[x, n]
        if end is None:
            return None
        end = math.floor(end * 1000 + 1e-6) / 1000               # as a score holds it, and never past where it may stop
        return end - x if voice.cut_clean(self.material.song, x, end, fall=True) else None

    def shorts(self) -> list[tuple[float, float]]:
        """``[(song bar, bars), ...]``: two pieces of the hook line under a bar, that sing from their start and do not
        overlap, half a bar before one beat; whole words first, and where two are not to be had, ones that end in a vowel's
        fall. [] where two do not exist, or the voice is not read."""
        if not self.heard:
            return []
        if "_shorts" not in self.__dict__:
            got: list[tuple[float, float]] = []
            for x, size in self._hook_shorts():
                if len(got) < 2 and all(x + size <= y or x >= y + m for y, m in got):
                    got.append((x, size))
                if len(got) == 2:
                    break
            self.__dict__["_shorts"] = got if len(got) == 2 else []
        return self.__dict__["_shorts"]

    def _hook_shorts(self):
        """Every short piece of the hook line that sings from its start, best first: whole words, then ends in a fall."""
        grid = sorted({k / 16 for a, b in self.hook_spans() for k in range(int(a * 16) - 2, int(b * 16) + 1) if k >= 16})
        # whole words, then an end in a vowel's fall (the consonant after it is lost), then a start where a word starts
        for ends in (lambda x, n: self._short(x, n, False), lambda x, n: self._short(x, n, True), self._at_word):
            for x in grid:
                for n in (0.5, 0.25):
                    if self.in_hook(x, x + n) and self.from_start(x) and (size := ends(x, n)):
                        yield x, size

    def new_short(self, theirs: set) -> tuple[float, float] | None:
        """A short piece of the hook line that no take of ``theirs`` (their song bars) begins with, beside the first one."""
        a, n = self.shorts()[0]
        return next(((x, m) for x, m in self._hook_shorts() if x not in theirs and (x + m <= a or x >= a + n)), None)

    def on_beat(self, a: float, b: float | None = None) -> bool:
        """Does the singer start on a beat from song bar ``a``? Where the voice is not read, nothing is known against
        it. A piece that starts off it drags against the kick each time it comes back."""
        if not self.heard:
            return True
        from . import voice_loops

        return voice_loops.on_beat(self.material.song, a, a + 1 if b is None else b)

    def clean(self, bar: float, side: str) -> bool:
        """Does a take that ``side`` ("starts" or "ends") at song ``bar`` cut no singing? The studio's own reading of it."""
        if not self.heard:
            return True
        from . import voice

        frame = int(round(self.material.song.at(bar)))
        lo, hi = (frame, frame + voice.RATE) if side == "starts" else (max(frame - voice.RATE, 0), frame)
        read = _once(self.material.song).setdefault("_forms_edges", {})        # one reading costs a fifth of a second
        if (lo, side) not in read:
            read[lo, side] = not any(f" {side} " in note for note in voice._edges(self.material.song, "voice", lo, hi)[1])
        return read[lo, side]

    def edges(self, a: float, b: float, at: float, low: float, high: float) -> tuple[float, float, float]:
        """``(a, b, at)`` with an end that falls in singing moved to the nearest pause, the take staying in its place in the
        bar and inside remix bars ``low`` to ``high``; where no pause serves, it is left and said in the plan's notes."""
        for side in ("starts", "ends"):
            edge = a if side == "starts" else b
            if self.clean(edge, side):
                continue
            fits = (lambda x: x < b - 0.5 and at + x - a >= low - 1e-9) if side == "starts" else (
                lambda x: x > a + 0.5 and at + x - a <= high + 1e-9)
            found = next((x for x in sorted(self.pauses, key=lambda x: abs(x - edge)) if fits(x) and self.clean(x, side)), None)
            if found is None:
                self.cut_anyway.append(f"the singing runs through: the take of song bars {a:g} to {b:g} {side} inside it "
                                       "(a longer section, or other bars, would avoid it)")
            elif side == "starts":
                a, at = found, at + found - a
            else:
                b = found
        return a, b, at

    def snap(self, a: float, b: float) -> tuple[float, float]:
        """``(a, b)`` with an end that falls in singing moved to the nearest breath; as given where the voice is not read."""
        if getattr(self.material, "song", None) is None:
            return a, b
        from . import voice

        read = _once(self.material.song).setdefault("_forms_snaps", {})
        if (a, b) not in read:
            try:
                x, y = voice.snap(self.material.song, a, b)
            except ValueError:                              # the singing runs through: the take stays
                x, y = a, b
            read[a, b] = (x, y) if y - x >= 1 else (a, b)
        return read[a, b]

    def cut(self, bar: float, low: float, high: float) -> float:
        """The breath nearest ``bar`` between ``low`` and ``high``, else ``bar``."""
        near = [x for x in self.breaths if low <= x <= high]
        return min(near, key=lambda x: abs(x - bar)) if near else bar


def _first_heard(song) -> float:
    """The song bar where the recording first sounds (-55 dBFS over 20 ms, the level the check calls nothing), 1 at least."""
    x = song.read("mix", 0, int(min(song.at(33), len(song.audio["mix"]))))
    x = np.asarray(x, np.float32).reshape(len(x), -1).mean(axis=1)
    hop = song.rate // 50
    loud = np.sqrt(np.mean(np.square(x[:len(x) // hop * hop].reshape(-1, hop)), axis=1)) >= 10 ** (-55 / 20)
    if not loud.any():
        return 1.0
    return max(1.0, round(float((np.argmax(loud) * hop - song.beat0) / (4 * 60.0 * song.rate / song.bpm) + 1), 3))


def _pauses(song) -> list[float]:
    """Song bars inside every stretch of 80 ms or more where the voice is not heard: its two ends and its middle."""
    from . import voice

    quiet, out = voice.quiet_of(song, "voice"), []
    hop, bar = 0.01 * voice.RATE, 4 * 60.0 * voice.RATE / song.bpm
    edges = np.flatnonzero(np.diff(np.concatenate(([0], quiet.astype(int), [0]))))
    for a, b in zip(edges[::2], edges[1::2]):
        if b - a >= 8:
            for frame in ((a + 4) * hop, (a + b) / 2 * hop, (b - 4) * hop):
                out.append(round(float((frame - song.beat0) / bar + 1), 3))
    return out


def _within(spans, bars: int) -> list[tuple]:
    """The spans of singing as far as the song goes: timed words can run past a recording's last sample."""
    return [(a, min(b, bars + 1)) for a, b in spans if a < bars + 1]


def _joined(spans: list) -> list[list[float]]:
    """Spans in order, those within a bar of each other made one stretch."""
    out: list[list[float]] = []
    for a, b in sorted(spans):
        if out and a - out[-1][1] <= 1:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _after(song: _Song, bar: float) -> list[list[float]]:
    """All the singing that begins after song ``bar``, repeats and all: what the singer goes on with, in the song's order,
    when the distinct lines have run out."""
    return _joined([(a, b) for a, b in song.every if a >= bar - 0.05])


def _words(song: _Song) -> list[list[float]]:
    """The singing the verses take, in the song's order: where each distinct line comes first, out to the phrase's breaths;
    what follows within a bar is one stretch. Instrumentals and lines sung again are left out."""
    if song.heard:                          # the lines as the one count has them (``kept_share``): first of each that returns
        from . import voice_plan

        first: dict = {}
        end = song.material.bars + 1
        lines = [x for x in voice_plan.song_lines(song.material.song) if x["from"] < end]
        for line in lines:
            first.setdefault(line["same_as"] or line["no"], (line["from"], min(line["to"], end)))
        song.every = [[line["from"], min(line["to"], end)] for line in lines]
        return _joined(first.values())
    spans = []
    for places in song.lines:
        a, b = min(places)
        a = min([x for x, y in song.phrases if x - 0.25 <= a < y], default=a)
        b = max([y for x, y in song.phrases if x < b <= y + 0.25], default=b)
        a = max([x for x in song.breaths if a - BREATH_REACH <= x <= a + 0.25], default=a)          # out to where the singer breathes
        b = min([x for x in song.breaths if b - 0.25 <= x <= b + BREATH_REACH], default=b)
        spans.append((a, b))
    song.every = sorted(list(p) for places in song.lines for p in places)
    return _joined(spans)


def _fill(song: _Song, queue: list, first: int, last: int, spare: bool = False) -> list[dict]:
    """Takes from the front of ``queue`` for remix bars first to last, each in its place in the bar. A stretch that cannot be
    taken without cutting singing waits for another section; ``spare`` (a build): the section may go without any."""
    takes, free, end_ = [], first, last
    while queue and free < last:
        waiting, said = [list(x) for x in queue], len(song.cut_anyway)
        a, b = queue[0]
        at = free + _frac(a)
        room = last - at
        if room < 1:
            break
        if b - a <= room:
            queue.pop(0)
        else:                                               # cut at the last breath or pause that fits
            ends = [x for x in song.breaths if a + 1 <= x <= a + room] or [y for _, y in song.phrases if a + 1 <= y <= a + room]
            whole = [x for x in {*ends, *(p for p in song.pauses if a + 1 <= p <= a + room)} if song.clean(x, "ends")]
            if not whole and takes:
                break                                       # no line is begun that cannot be finished: it waits for room
            cut = max(whole or ends, default=a + room)
            start = min([x for x, y in song.phrases if y > cut + 0.25 and x >= cut - 0.25], default=cut)
            queue[0] = [max([x for x in song.breaths if cut <= x <= start + 0.25], default=start), b]
            b, last = cut, free                             # the section is full
            if queue[0][1] - queue[0][0] < 0.25:
                queue.pop(0)
        x, y = song.snap(a, b)
        if x >= (takes[-1]["take"][1] if takes else 0) and (at - _frac(a)) + _frac(x) + (y - x) <= end_ + 1e-9:
            a, b, at = x, y, at - _frac(a) + _frac(x)
        before = takes[-1]["at"] + takes[-1]["take"][1] - takes[-1]["take"][0] if takes else first
        a, b, at = song.edges(a, b, at, before, end_)
        if len(song.cut_anyway) > said and (takes or spare):
            queue[:] = waiting                              # it is not cut here: it waits
            del song.cut_anyway[said:]
            break
        takes.append(_take("voice", a, b, at))
        free = math.ceil(at + b - a - 1e-6)
    return takes


def _under(song: _Song, takes: list[dict], s: Section, first: int, last: int) -> list[dict]:
    """The song's own instruments under a section that plays them: the same song bars as the singer's takes; where nobody
    sings, or the singer is looped, the hook's bars (else the chorus) run on."""
    part = next((p for p in ("melody", "music") if p in song.material.parts), None)
    if part is None:
        return []
    voice = sorted((t for t in takes if t["part"] == "voice"), key=lambda t: t["at"])
    if voice and s.voice not in ("loop", "chops"):
        return _through(song, part, voice, first, last)
    if song.hook is not None:
        a, size = song.hook_at, song.hook.bars
    elif song.chorus:
        a, size = math.floor(song.chorus[0][0]), max(1, int(song.chorus[0][1] - song.chorus[0][0]))
    else:
        return []
    return [_take(part, a, a + min(size, last - at), at) for at in range(first, last, size)]


def _through(song: _Song, part: str, voice: list[dict], first: int, last: int) -> list[dict]:
    """The song's instruments under the singer's takes and on between them, so that no hole opens where the singer waits:
    the same song bars as each take; before the first one the bars that lead into it, after a take the bars that follow it."""
    out, free = [], first
    for t in voice:
        a, b, at = *t["take"], t["at"]
        if at - free > 1e-6:
            if not out and a - (at - free) >= song.begins - 0.05:
                out.append(_take(part, a - (at - free), a, free))
            elif out:
                _on(out, song, part, free, at)
        out.append({**t, "part": part})
        free = at + b - a
    if out and last - free > 1e-6:
        _on(out, song, part, free, last)
    return out


def _on(out: list[dict], song: _Song, part: str, free: float, to: float) -> None:
    """The last take's song running on from remix bar ``free`` to ``to``."""
    b = out[-1]["take"][1]
    size = min(to - free, song.bars + 1 - b)
    if size > 1e-6:
        out.append(_take(part, b, b + size, free))


def _rhythm(a: tuple, b: tuple) -> list[tuple[float, tuple]]:
    """``[(bar fraction, piece)]`` of one bar of chops from two short pieces, none cut short: three hits on 3-3-2 where
    both are a beat, else two."""
    if a[1] <= 0.25 and b[1] <= 0.25:
        return [(0.0, a), (0.375, a), (0.75, b)]
    if a[1] <= 0.25:
        return [(0.0, a), (0.375, b)]
    return [(0.0, a), (0.5, b), (0.75, b)] if b[1] <= 0.25 else [(0.0, a), (0.5, b)]


def _hook_order(material) -> list[dict]:
    """``voice_loops.hook_order`` of the song, made once a run; a re-counted copy answers with the song's own, in its bars."""
    if hasattr(material, "hook_order"):
        return material.hook_order()
    done = run_cache(material)
    if "hook order" not in done:
        from . import voice_loops

        done["hook order"] = voice_loops.hook_order(material)
    return done["hook order"]


def _chop_of(song: _Song, s: Section, voice: str) -> tuple[tuple[float, int, float] | None, list]:
    """What a section of chops repeats: ``((song bar, bars of the figure, bars that sound) or None, the two short pieces or
    [])``. A drop's comes from the hook line, in this order: one bar of it, two short pieces, two bars. A break, a build
    or a way out may take any clean piece."""
    if JOBS[s.job] != "drop":
        return (None if song.loop is None else (song.loop, song.span, song.held)), []
    loop = song.drop_loop()
    short = song.shorts() if voice == "chops" else []
    whole = short and all(song.clean_piece(a, a + n) for a, n in short)
    if loop is None or loop[1] > 1 or whole and loop[2] < 1:      # whole words come before a bar that ends in a vowel
        return loop, short
    return loop, []


def _sing(song: _Song, sections: list[Section]) -> tuple[list[list[dict]], bool]:
    """The takes of every section (the singer's and, where the hook is played, its recording), and whether words are left over."""
    queue = _words(song)
    chorus_at, out, at_bar = 0, [], 1
    for s in sections:
        takes: list[dict] = []
        first, last = at_bar, at_bar + s.bars
        at_bar = last
        hooked = s.job in ("hook", "drop-hook")
        if hooked and song.hook is not None:
            a = song.hook_at
            part = "melody" if "melody" in song.material.parts else song.hook.part
            for at in range(first, last, song.hook.bars):
                takes.append(_take(part, a, a + min(song.hook.bars, last - at), at))
        voice = s.voice if not (hooked and song.hook is None and s.voice == "none") else "chops"
        drop = JOBS[s.job] == "drop"
        loop, short = _chop_of(song, s, voice)
        if voice in ("chops", "loop", "hook-bar") and loop is None and not short:      # no clean chop: his hook line
            voice, song.unchopped = "hook-lines" if s.bars >= 4 else "none", True    # a bar or two of it would be a chop
        if voice in ("verses", "more"):
            if not queue and s.job != "build":
                sung = [t["take"][1] for section in out for t in section if t["part"] == "voice"]
                queue += _after(song, sung[-1] if sung else 1.0)
            takes += _fill(song, queue, first, last, spare=s.job == "build")
        elif voice == "hook-lines" and song.chorus:
            a, z = song.snap(*song.chorus[chorus_at % len(song.chorus)])
            chorus_at += 1
            b = min(a + s.bars - _frac(a), z)
            a, b, at = song.edges(a, b, first + _frac(a), first, last)
            takes.append(_take("voice", a, b, at))
        elif voice == "hook-bar":                                   # one bar of the hook at each seventh bar, as a turn
            a, n, held = loop
            takes += [_take("voice", a, a + held, at + _frac(a))
                      for at in ([first] if s.bars == 1 else range(first + 6, last, 8)) if at + n <= last]
        elif voice == "every-second" and song.chorus:               # the chorus's bars one at a time, on every second bar
            a, z = song.chorus[chorus_at % len(song.chorus)]
            chorus_at += 1
            size = max(1, int(z - math.floor(a)))
            mine = [x for k in range(size) if song.clean_piece(x := math.floor(a) + k, x + 1) and (not drop or song.in_hook(x, x + 1))] or (
                song.hook_pieces() if drop else song.pieces)
            song.unchopped |= not mine
            takes += [_take("voice", x, x + 1, first + 1 + 2 * k + _frac(x)) for k in range(s.bars // 2) if mine
                      for x in [mine[k % len(mine)]]]
        elif short:                                                 # two short pieces, repeated into a rhythm of our own
            takes += [_take("voice", a, a + n, bar + at) for bar in range(first, last) for at, (a, n) in _rhythm(*short)]
        elif voice in ("chops", "loop"):
            a, n, held = loop
            if voice == "chops":        # in a drop it sounds in every bar but the last
                takes += [_take("voice", a, a + held, at + _frac(a)) for at in range(first, last - 1, n if drop else 2)]
            else:                       # the last three bars halve: 2 beats, 1 beat, half a beat, then the hole
                takes += [_take("voice", a, a + held, at) for at in range(first, last - 2 - n, n)]
                takes += [_take("voice", a, a + min(length, held), last - 3 + offset) for offset, length in
                          ((0, 0.5), (0.5, 0.5), (1, 0.25), (1.25, 0.25), (1.5, 0.25), (1.75, 0.25),
                           *((2 + k / 8, 0.125) for k in range(6)))]
        if "song" in s.plays:
            takes += _under(song, takes, s, first, last)
        out.append(_inside(takes, song.material.bars))
    return out, bool(queue)


def _inside(takes: list[dict], bars: int) -> list[dict]:
    """The takes as far as the song goes: a score holds nothing before the song's bar 1 (a pickup) or past its end, so
    the lines kept are counted on what is left."""
    out = []
    for t in takes:
        (a, b), at = t["take"], t["at"]
        x, y = max(a, 1), min(b, bars + 1)
        if y - x < 1 / 16 - 1e-9:      # under a sixteenth: no score holds it; the song's music runs on through it instead
            if out and t["part"] not in VOICE_PARTS and (p := out[-1])["part"] == t["part"] and abs(
                    p["at"] + p["take"][1] - p["take"][0] - at) < 1e-3 and p["take"][1] + y - x <= bars + 1 + 1e-9:
                out[-1] = {**p, "take": [p["take"][0], _tidy(p["take"][1] + y - x)]}
        elif (x, y) == (a, b):
            out.append(t)
        elif y - x >= 0.5:                      # less than half a bar left of a cut take is a sliver of nothing sung
            out.append(_take(t["part"], x, y, at + x - a))
    return out


def _clean_take(material, part: str, a: float, b: float):
    """``material.clean_take``, asked once a run for a take: every call of it reads the returns again."""
    done = run_cache(material).setdefault("clean", {})
    key = (part, round(a, 3), round(b, 3))
    if key not in done:
        done[key] = material.clean_take(part, a, b)
    return done[key]


def _cleaned(song: _Song, s: Section, takes: list[dict], tally: Counter) -> tuple[list[dict], list[str]]:
    """``(the takes of a section as the check will bear them, what was done in words)``. Each stretch of the song's
    instruments is measured for the old drums the way the check reads them (``material.take_drums``); a stretch over the
    limit is replaced, in this order: the same music from a clean place of the song; the same take on a track of its own with
    the lowest high-pass of ``CUTS`` that reads clean; for the hook where nobody sings, its tune on a recorded instrument;
    else nothing of the recording. A line of the singer that holds them is played as ``material.voice_take`` has it
    (high-passed, or the same line from a clean return); where that has none it is marked "old" for ``_drop_old``.
    ``tally``: what became of each stretch."""
    material, out, said = song.material, [], []
    for t in takes:
        part, (a, b), x = t["part"], t["take"], t["take"][0]
        before = len(out)                                   # the stretches of one take are made one again
        while x < b - 1e-6:
            y = b if part == "voice" else min(b, math.floor(x) + PIECE_BARS)
            if part == "voice" and s.voice not in ("chops", "loop"):
                y = next((p for p in _dirty_cuts(song, t["take"][0], b) if p > x + 1e-6), b)
            at = t["at"] + x - a
            got, where = material.take_drums(part, x, y), f"bars {round(at, 3):g}-{round(at + y - x, 3):g}"
            share = max(got.get("share") or 0.0, got.get("quiet_share") or 0.0)
            piece, cut, old = (x, y), None, False
            if got["state"] not in ("fault", "unsure"):
                tally["as it is"] += part != "voice"
            elif part == "voice":
                if got["state"] == "fault":
                    figure = s.voice in ("chops", "loop")       # the form's own figure on the singer, not a line of his
                    if figure:
                        cut = next((hz for hz in CUTS if material.take_drums(part, x, y, hz)["state"] == "ok"), None)
                    if cut:
                        tally[f"the singer's figure high-passed at {cut} Hz"] += 1
                    elif figure and y - x < 1:
                        piece = None
                        said.append(f"{where}: a stutter of the singer left out (old drums {share:.0%}, no high-pass reads clean)")
                    elif not figure and (swap := _voice_take(material, x, y)):
                        if swap["take"] is None:
                            old = True
                        else:
                            piece, cut = swap["take"], swap["highpass"]
                            tally["the singer's line high-passed or from a clean return"] += 1
                            said.append(f"{where}: song bars {piece[0]:g} to {piece[1]:g}"
                                        + (f" through a {cut} Hz high-pass" if cut else "") + f": {swap['why']}")
                    else:
                        said.append(f"{where}: the singer's own take holds old drums ({share:.0%}): high-pass their track higher, or "
                                    "take another line")
            else:
                piece = _clean_take(material, part, x, y)
                if not piece:
                    cut = next((hz for hz in CUTS if material.take_drums(part, x, y, hz)["state"] == "ok"), None)
                if piece:
                    tally["the same music from a clean place"] += 1
                    said.append(f"{where}: song bars {piece[0]:g} to {piece[1]:g} (the same music, clean) in place of {round(x, 3):g} to "
                                f"{round(y, 3):g}, which holds old drums ({share:.0%})")
                elif cut:
                    piece = (x, y)
                    tally[f"high-passed at {cut} Hz"] += 1
                elif got["state"] == "unsure":
                    piece = (x, y)
                    tally["kept, to be listened to"] += 1
                    said.append(f"{where}: song bars {round(x, 3):g} to {round(y, 3):g} may hold a little old drum ({share:.0%}) and no "
                                "clean place has this music: listen first")
                elif name := _figure(song, s, x, y):
                    tally["its tune on a recorded instrument"] += 1
                    play = json.dumps({"tune": name, "from": _tidy(at), "to": _tidy(at + y - x)})
                    said.append(f"{where}: the recording holds old drums ({share:.0%}) and no clean place has this music: play it on a "
                                f"recorded instrument instead, a track with a \"sound\" from the style's hook sounds and {play}")
                else:
                    tally["left out: our pad and bass"] += 1
                    said.append(f"{where}: nothing of the recording (old drums {share:.0%}, no clean place): only our own pad on the "
                                "song's chords and the bass there")
            if piece:
                _put(out, part, piece[0], piece[1], at, cut, join=len(out) > before and not old and not out[-1].get("old"))
                if old:
                    out[-1]["old"] = True
            x = y
    return out, list(dict.fromkeys(said))


def _old_hits(material, a: float, b: float, part: str = "voice", highpass: float | None = None) -> list[float]:
    """The song bars of the old drum hits the check hears in a take of song bars ``a`` to ``b`` of a part
    (``checks.old_heard``, the take alone, at the song's own tempo, through ``highpass``); [] where it cannot be asked."""
    done = run_cache(material).setdefault("old hits", {})
    key = (part, round(a, 3), round(b, 3), highpass)
    if key not in done:
        if hasattr(material, "old_hits"):
            done[key] = list(material.old_hits(a, b) if part == "voice" else material.old_hits(a, b, part))
        elif hasattr(material, "take"):
            from . import checks, take_clean

            x, d = (material.take(p, a, b, material.bpm).mean(axis=1) for p in (part, "drums"))
            if highpass:
                x = take_clean._filtered(x, [{"kind": "eq", "highpass": highpass}], material.rate)
            heard = checks.old_heard(x, d, x, rate=material.rate, bar_s=240.0 / material.bpm)
            done[key] = [a + at * material.bpm / 240.0 for at in heard["at"]]
        else:
            done[key] = []
    return done[key]


def _dirty_cuts(song: _Song, a: float, b: float) -> list[float]:
    """Where a run of the singer that cannot be played as one is cut, so that only the lines holding its old drums are
    swapped or left out: the ends of those lines; [] where the run is clean, can be played as one, or no line of it is to
    blame. A line ends where the next begins or nothing is heard."""
    material = song.material
    if material.take_drums("voice", a, b)["state"] != "fault" or (_voice_take(material, a, b) or {}).get("take"):
        return []
    hits = _old_hits(material, a, b)
    ends = [a]
    for p in sorted({*song.pauses, *(x for line in song.lines for x, _ in line)}):
        if ends[-1] + 0.5 <= p <= b - 0.5:              # never a sliver of a line
            ends.append(p)
    ends.append(b)
    dirty = [any(x <= h < y for h in hits) for x, y in zip(ends, ends[1:])]
    if not any(dirty):
        return []
    return [ends[k] for k in range(1, len(dirty)) if dirty[k] != dirty[k - 1]]


def clear_under(material, take: dict, highpass: float | None = None) -> list[dict]:
    """A take of the song's music as it may be laid under the singer: read whole, as it will play, through the high-pass it
    will have (``highpass``: one its track has besides). Where that reads as old drums: the lowest higher high-pass of
    ``CUTS`` that does not; else the bars that hold a hit are left out and the rest is read again. [] where nothing of it
    can be played. The singer's own takes have the plan's rule (``_drop_old``)."""
    if take["part"] in VOICE_PARTS or not hasattr(material, "take_drums"):
        return [take]
    (a, b), part = take["take"], take["part"]
    through = max(take.get("highpass") or 0, highpass or 0) or None
    if material.take_drums(part, a, b, through)["state"] != "fault":
        return [take]
    for hz in CUTS:
        if hz > (through or 0) and material.take_drums(part, a, b, hz)["state"] != "fault":
            return [{**take, "highpass": hz}]
    dirty = {math.floor(h) for h in _old_hits(material, a, b, part, through)}
    runs: list[list[float]] = []
    edges = [a, *range(math.floor(a) + 1, math.ceil(b)), b]
    for x, y in zip(edges, edges[1:]):
        if math.floor(x) in dirty:
            continue
        if runs and abs(runs[-1][1] - x) < 1e-6:
            runs[-1][1] = y
        else:
            runs.append([x, y])
    if not dirty or runs == [[a, b]]:                   # no bar to blame: nothing of it
        return []
    stretch = take.get("stretch", 1)
    return [piece for x, y in runs if y - x >= 0.25
            for piece in clear_under(material, {**take, "take": [_tidy(x), _tidy(y)], "at": _tidy(take["at"] + (x - a) * stretch)}, highpass)]


def _voice_take(material, a: float, b: float) -> dict | None:
    """``material.voice_take`` (the singer's take as it may be played), asked once a run; None where it has no such tool."""
    if not hasattr(material, "voice_take"):
        return None
    done = run_cache(material).setdefault("voice", {})
    key = (round(a, 3), round(b, 3))
    if key not in done:
        done[key] = material.voice_take(a, b)
    return done[key]


def _drop_old(song: _Song, sections: list, takes: list[list[dict]], instead: list[list[str]]) -> list:
    """A line of the singer that holds the song's old drums with no clean way to play it is left out, where the remix still
    keeps ``LINES_KEPT`` of the singing without it. Else it stays, never under that share and never unsaid: a named fault with
    its bars, and where its section is no build or break our kick and snare play under it, so that old hits fall on ours.
    Returns the sections with that."""
    sections = list(sections)
    for k in range(len(takes)):
        for t in [t for t in takes[k] if t.pop("old", False)]:
            (a, b), s = t["take"], sections[k]
            where = f"bars {round(t['at'], 3):g}-{round(t['at'] + b - a, 3):g}"
            share = _share(song, [[x for x in mine if x is not t] for mine in takes])
            if share is None or share >= LINES_KEPT:
                takes[k] = [x for x in takes[k] if x is not t]
                instead[k].append(f"{where}: left out: this line holds old drums and no return of it is clean")
                continue
            said = (f"{where} (counted in this remix, song bars {a:g}-{b:g}): a named fault: the singer's take holds old drums, no "
                    f"return of it is clean, and without it the remix would keep under {LINES_KEPT:.0%}")
            if JOBS[s.job] not in ("build", "break"):
                sections[k] = replace(s, plays=(*s.plays, *(r for r in ("kick", "snare") if r not in s.plays)),
                                      leaves=tuple(x for x in s.leaves if x not in ("kick", "snare")))
                said += "; our kick and snare are under it"
            instead[k].append(said)
    return sections


def _figure(song: _Song, s: Section, a: float, b: float) -> str | None:
    """The tune's name where song bars a to b are the hook's figure and nobody sings over it."""
    hook = song.hook
    if hook is None or s.voice not in ("none", "chops") or not any(w - 1e-6 <= a and b <= w + hook.bars + 1e-6 for w in hook.where):
        return None
    return next((n for n in ("hook", "riff") if song.material.tunes.get(n) is hook), None)


def _put(out: list[dict], part: str, a: float, b: float, at: float, cut: int | None, join: bool) -> None:
    """A take added, with the high-pass it needs; with ``join``, made one with the take before it where the song and the remix
    both run straight on under the same high-pass."""
    extra = {"highpass": cut} if cut else {}
    if join and out[-1].get("highpass") == cut:
        (x, y), was = out[-1]["take"], out[-1]["at"]
        if abs(y - a) < 1e-3 and abs(was + y - x - at) < 1e-3:
            out[-1] = {**_take(part, x, b, was), **extra}
            return
    out.append({**_take(part, a, b, at), **extra})


OWN_RECORDS = ("producer.json", "takes.json")       # what the studio itself writes into a song's folder
_RUN: dict = {}                 # (folder, its files) -> what has been read of that song in this run


def run_cache(material) -> dict:
    """What has been read of this song in this run, shared by every loading of the same files: a caller that loads the song
    again reads nothing again (a draft ran 40 minutes on readings made once a call). What the studio writes there itself
    (``OWN_RECORDS`` and their part files) is not one of the song's files. A song with no folder keeps its own with the object."""
    folder = getattr(material, "folder", None)
    if folder is None:
        return material.__dict__.setdefault("_run_cache", {}) if hasattr(material, "__dict__") else {}
    folder = Path(folder)
    files = tuple((p.name, was.st_mtime_ns, was.st_size) for p in sorted(folder.iterdir())
                  if p.is_file() and p.name not in OWN_RECORDS and p.suffix != ".part" for was in [p.stat()])
    return _RUN.setdefault((str(folder.resolve()), files), {})


def kept_share(material, ranges: list) -> float | None:
    """The one count of the kept lyrics, for the forms and the style's check alike: ``voice_plan.share``, the singer's sung
    seconds that the takes of song bars ``ranges`` play, a line that comes back counted once. Where the voice itself cannot be
    read (a stand-in), the material's own count of lines; None where there is neither."""
    song = getattr(material, "song", None)
    if getattr(song, "audio", None) is not None:
        from . import voice_plan

        held, key = run_cache(material), ("share", float(getattr(material, "bpm", 0)), tuple((float(a), float(b)) for a, b in ranges))
        if key not in held:
            held[key] = voice_plan.share(song, ranges)
        return held[key]
    kept = getattr(material, "kept", None)
    return kept(ranges)["lines"] if kept else None


def _share(song: _Song, takes: list[list[dict]]) -> float | None:
    return kept_share(song.material, [t["take"] for section in takes for t in section if t["part"] == "voice"])


def _laid(made: Form, material, length: str, bpm: float) -> tuple:
    """``(sections, what was read of the song, the takes of each section, the share of the singing kept, notes)``: the form's
    sections filled with the song. It takes 20 s on a real song and depends on nothing but these four, so it is made once a
    song: the chooser's look at a form and the draft's plan of it are one laying."""
    held = run_cache(material).setdefault("_forms_laid", {})
    key = repr(made), length, bpm
    if key not in held:
        held[key] = _lay(made, material, length, bpm)
    return held[key]


def _lay(made: Form, material, length: str, bpm: float) -> tuple:
    sections, song, notes = _early(adapt(made, length), bpm), _Song(material), []
    takes, over = _sing(song, sections)
    # a chorus sung again carries nothing new (the verses sing every line once): where the song needs the room, a later
    # chorus section takes new lines before the form is stretched; the first keeps its chorus
    again, spared = [k for k, s in enumerate(sections) if s.voice == "hook-lines"][1:], 0
    while (share := _share(song, takes)) is not None and share < LINES_KEPT and over and again:
        k = again.pop()
        sections[k] = replace(sections[k], voice="more")
        spared += 1
        song.cut_anyway.clear()
        takes, over = _sing(song, sections)
    longer = 0
    while (share := _share(song, takes)) is not None and share < LINES_KEPT and over and longer < LONGEST_MORE:
        first = next((k for k, s in enumerate(sections) if JOBS[s.job] == "drop"), len(sections))    # the drop does not wait for lines
        verses = [k for k, s in enumerate(sections) if s.voice in ("verses", "more") and (
            s.job in ("verse", "ride") and _in_time([*sections[:k], replace(s, bars=s.bars + LONGER_BY), *sections[k + 1:]], bpm)
            or k > first and (s.job == "break" or s.job == "build" and s.bars + LONGER_BY <= 16))]
        if length == "radio" and (sum(s.bars for s in sections) + LONGER_BY) * 240 / bpm > RADIO_S:
            break
        if not verses:
            break
        k = verses[(longer // LONGER_BY) % len(verses)]
        sections[k] = replace(sections[k], bars=sections[k].bars + LONGER_BY)
        longer += LONGER_BY
        song.cut_anyway.clear()
        takes, over = _sing(song, sections)
    if song.unchopped:
        notes.append("no clean chop of the singer (none passes voice's cut and beat tests): the hook line sung whole, or the "
                     "hook's recording, stands where a chop was")
    if song.hook is None:
        notes.append("a sung hook (no played figure was read): the hook sections take the singer's best line")
    if spared:
        notes.append(f"a repeated chorus is left out for lines not yet sung ({spared} of the later chorus sections)")
    if longer:
        notes.append(f"the sung sections are {longer} bars longer than the form's, to keep {LINES_KEPT:.0%} of the singing")
    if share is not None and share < LINES_KEPT:
        if length == "radio":
            notes.append(f"an extra version beside the full one, never the remix: it keeps {share:.0%} of the song's singing (the "
                         f"remix keeps {LINES_KEPT:.0%} or more); say on its page how much of the words it has")
        else:
            notes.append(f"only {share:.0%} of the song's singing stays: this form cannot hold this song (a style that asks "
                         f"{LINES_KEPT:.0%} refuses it); take another form, or lengthen a sung section yourself")
    at, looped = 1, 0
    for k, x in enumerate(sections):                                # no drop stands without something to lead it
        if JOBS[x.job] == "drop":
            takes[k], sections[k], looped = _led(song, x, takes[k], at, at + x.bars, looped)
        at += x.bars
    share = _share(song, takes)
    notes += dict.fromkeys(song.cut_anyway)
    return sections, song, takes, share, notes


def _sung_hook(song: _Song):
    """The singer's own hook as the checks read it (``tunes``' "sung", else "hook", of a voice part), or None."""
    tunes = song.material.tunes
    tune = tunes.get("sung") or tunes.get("hook")
    return tune if tune is not None and getattr(tune, "part", "voice") in VOICE_PARTS else None


SINGS = ("verses", "more", "hook-lines", "every-second")       # the section's singer sings lines, not a figure of chops


def _leader(song: _Song, s: Section, takes: list[dict]) -> str:
    """Who leads a drop, in words: the hook's recording in the "lead", the singer on their own hook (two bars of it, or half
    of a shorter one), the singer singing lines, else a lead instrument where the section plays one; "" where nobody."""
    if song.hook is not None and "lead" in s.plays and any(t["part"] not in VOICE_PARTS for t in takes):
        return "the recorded hook"
    voice = [t for t in takes if t["part"] in VOICE_PARTS]
    if (tune := _sung_hook(song)) is not None:
        need = min(2.0, tune.bars / 2)
        if any(min(t["take"][1], w + tune.bars) - max(t["take"][0], w) >= need - 1e-6
               for t in voice for w in (tune.where or [tune.from_])):
            return "the singer's hook"
    if voice and s.voice in SINGS:
        return "the singer's lines"
    return "a lead instrument on the tune" if "lead" in s.plays else ""


def _pieces(song: _Song) -> tuple[int, list[float]]:
    """``(bars, song bars)`` of the loops the singer's hook gives: its first and second half at each of its places, those
    that start on a beat; ``(0, [])`` where there is no sung hook."""
    if (tune := _sung_hook(song)) is None:
        return 0, []
    length = max(1, math.ceil(min(2.0, tune.bars / 2)))
    return length, [w + off for off in range(0, max(int(tune.bars) - length, 0) + 1, length)
                    for w in (tune.where or [tune.from_]) if song.clean_piece(w + off, w + off + length)]


def _holes(takes: list[dict], plays, first: int, last: int) -> list[tuple[float, float]]:
    """The stretches of a drop, its last bar excepted, that no take leads: any wait before the first one, and more than a
    bar after it. The singer leads, and the song's own take where the section has a "lead"."""
    end = last - 1
    spans = sorted((t["at"], t["at"] + t["take"][1] - t["take"][0]) for t in takes if t["part"] in VOICE_PARTS or "lead" in plays)
    out, free = [], first
    for a, b in [*spans, (end, end)]:
        if min(a, end) - free > (0.05 if free <= first else 1.0):
            out.append((free, min(a, end)))
        free = max(free, b)
    return out


def _led(song: _Song, s: Section, takes: list[dict], first: int, last: int, looped: int) -> tuple[list[dict], Section, int]:
    """``(takes, section, loops given so far)``. A drop that only chops, or nothing of the song, would lead is given a
    leader: the hook's recording where it is played; else a loop of the singer's hook, another piece of it each time; else
    a lead instrument. Then the stretches nothing leads are filled the same way, so that it is led from its first beat."""
    part = "melody" if "melody" in song.material.parts else getattr(song.hook, "part", None)
    length, pieces = _pieces(song)
    lead = lambda x: replace(x, plays=tuple(dict.fromkeys([*x.plays, "lead"])))
    if _leader(song, s, takes) not in ("the recorded hook", "the singer's hook", "the singer's lines"):
        voice = [t for t in takes if t["part"] in VOICE_PARTS]
        if song.hook is not None:
            a, size = song.hook_at, song.hook.bars
            takes = voice + [_take(part, a, a + min(size, last - at), at) for at in range(first, last, size)]
            s = lead(s)
        elif pieces and all(0.5 < t["take"][1] - t["take"][0] <= length for t in voice):       # short chops stay
            a = pieces[looped % len(pieces)]
            looped += 1
            takes = [t for t in takes if t["part"] not in VOICE_PARTS]
            takes += [_take("voice", a, a + length, at) for at in range(first, last - length + 1, 2)]
        else:
            s = lead(s)
    holes = _holes(takes, s.plays, first, last)
    if holes and song.hook is not None:                         # the recording, on the drop's own grid of the figure
        a, size = song.hook_at, song.hook.bars
        for at, y in holes:
            while y - at > 1e-6:
                off = (at - first) % size
                n = min(size - off, y - at)
                takes = [*takes, _take(part, a + off, a + off + n, at)]
                at += n
        s = lead(s)
    elif holes and pieces:
        for at, y in holes:
            a = pieces[looped % len(pieces)]
            looped += 1
            while y - at > 1e-6:
                n = min(length, y - at)
                x = a if n == length else next(iter(song.hook_pieces(max(round(n * 4) / 4, 0.25))), None)     # a short hole
                if x is None:
                    s = lead(s)
                    break
                takes = [*takes, _take("voice", x, x + n, at)]
                at += n
    elif holes:
        s = lead(s)
    chopped = s.voice in ("chops", "loop") or s.voice == "none" and song.hook is None       # a figure of chops, no lines
    if chopped and song.hook is None and _leader(song, s, takes) == "the singer's hook":    # his hook leads: no "lead" beside it,
        s = replace(s, plays=tuple(p for p in s.plays if p != "lead"))                      # which the song's takes would become
    if chopped and "lead" not in s.plays and not any(t["part"] not in VOICE_PARTS for t in takes):
        if under := _under(song, takes, s, first, last):          # chops, kick and bass alone leave the middle empty
            takes, s = [*takes, *under], replace(s, plays=(*s.plays, "song"))
    return _inside(takes, song.material.bars), s, looped


WAYS = (1.0, 0.5, 2.0)          # remix bars a song bar, the score's "stretch": as it is, in double time, in half time
OTHER_WAY = 0.1                 # what half or double time must be better by, in the log of the speed (our judgement)


def _way(song_bpm: float, bpm: float) -> float:
    """How a song of ``song_bpm`` is laid at ``bpm``: the ``WAYS`` that changes the singer's speed least."""
    return min(WAYS, key=lambda k: abs(math.log(bpm / (song_bpm * k))) + (0.0 if k == 1.0 else OTHER_WAY))


def _recounted(material, k: float):
    """The same song counted in remix bars, ``k`` of them a song bar: all that a form reads of it, on that grid. The audio
    is the same; what the voice reading keeps in bars is read anew, what it keeps in frames is shared."""
    held = run_cache(material).setdefault("_forms_views", {})
    if k in held:
        return held[k]
    on = lambda x: _tidy((x - 1) * k + 1)
    back = lambda x: _tidy((x - 1) / k + 1)
    bars = int(material.bars * k + 1e-9)
    song = getattr(material, "song", None)
    if hasattr(song, "__dict__"):
        for key in ("_producer_voice", "_producer_breaths", "_producer_quiet"):
            song.__dict__.setdefault(key, {})
        song = copy.copy(song)
        for key in [x for x in song.__dict__ if x.startswith("_forms_") or x in ("_producer_cuts", "_producer_plan_lines")]:
            del song.__dict__[key]
        if hasattr(song, "bpm"):
            object.__setattr__(song, "bpm", song.bpm * k)            # the engine's song is frozen; this is a copy of it
            object.__setattr__(song, "bars", bars)
    tunes: dict = {}
    recounted = {}
    for name, t in material.tunes.items():                    # one tune under two names stays one
        if id(t) not in recounted:
            fields = {x: getattr(t, x) for x in ("part",) if hasattr(t, x)}
            recounted[id(t)] = SimpleNamespace(**fields, bars=max(1, int(round(t.bars * k))), where=[on(w) for w in t.where or []],
                                               from_=on(t.from_))
        tunes[name] = recounted[id(t)]
    lyrics = material.lyrics
    if lyrics is not None:
        lyrics = {**lyrics, "lines": [{**x, "places": [[on(a), on(b)] for a, b in x["places"]]} for x in lyrics["lines"]]}
    loops = [{**x, "bar": on(x["bar"]), "bars": x["bars"] * k, "where": [on(w) for w in x.get("where") or []]}
             for x in getattr(material, "loops", None) or []]
    view = SimpleNamespace(
        recount=k, bpm=material.bpm * k, bars=bars, parts=material.parts, tunes=tunes, lyrics=lyrics, loops=loops, song=song,
        sections=[{**x, "from": on(x["from"]), "to": on(x["to"])} for x in material.sections],
        phrases=[(on(a), on(b)) for a, b in material.phrases],
        kept=lambda ranges: material.kept([(back(a), back(b)) for a, b in ranges]))
    if hasattr(material, "hook_places"):
        view.hook_places = lambda use: [(on(a), on(b)) for a, b in material.hook_places(use)]
    if hasattr(material, "take_drums"):
        view.take_drums = lambda part, a, b, highpass=None: material.take_drums(part, back(a), back(b), highpass)
    if hasattr(material, "clean_take"):
        def clean_take(part, a, b, highpass=None):
            found = material.clean_take(part, back(a), back(b), highpass)
            return None if not found else (on(found[0]), on(found[1]))

        view.clean_take = clean_take
    if hasattr(material, "voice_take"):
        def voice_take(a, b):
            got = material.voice_take(back(a), back(b))
            return {**got, "take": got["take"] and (on(got["take"][0]), on(got["take"][1]))}

        view.voice_take = voice_take
    view.old_hits = lambda a, b, part="voice": [on(h) for h in _old_hits(material, back(a), back(b), part)]
    view.hook_order = lambda: [{**p, "from": on(p["from"]), "to": on(p["to"])} for p in _hook_order(material)]
    held[k] = view
    return view


def _in_song_bars(made: dict, k: float) -> dict:
    """A plan laid on the recounted song, its takes back in the song's own bars with their ``stretch``."""
    back = lambda x: _tidy((x - 1) / k + 1)
    for s in made["sections"]:
        s["takes"] = [{**t, "take": [back(t["take"][0]), back(t["take"][1])], "stretch": k,
                       **({"fade": [round(x * k, 3) for x in t["fade"]]} if "fade" in t else {})}     # song beats to remix beats
                      for t in s["takes"]]
    made["notes"] = [f"the song is taken in {'double' if k < 1 else 'half'} time: {k:g} remix bars a song bar (\"stretch\"); song "
                     f"bars named in the notes below count the song that way", *made["notes"]]
    return made


def plan(name: str, material, length: str | None = None, bpm: float | None = None, measure: bool = True) -> dict:
    """The form laid on the song: ``{"form", "length", "bpm", "bars", "seconds", "kept", "notes", "sections"}``. ``measure``:
    each take is read for the song's old drums and replaced where the check would refuse it; False when only the lengths
    and the lines kept are wanted. The same plan of the same song is made once; each caller gets its own copy."""
    made = form(name)
    length, bpm = length or made.length, bpm or made.bpm
    if (k := _way(material.bpm, bpm)) != 1.0:
        return _in_song_bars(plan(name, _recounted(material, k), length, bpm, measure), k)
    held = run_cache(material).setdefault("_forms_plans", {})
    if (key := (name, repr(made), length, bpm, measure)) not in held:
        held[key] = _planned(name, made, material, length, bpm, measure)
    return copy.deepcopy(held[key])


def _planned(name: str, made: Form, material, length: str, bpm: float, measure: bool) -> dict:
    sections, song, takes, share, notes = _laid(made, material, length, bpm)
    takes, notes = copy.deepcopy(takes), list(notes)           # the layout is kept for the next plan: ours to change
    instead: list[list[str]] = [[] for _ in sections]
    tally: Counter = Counter()
    if measure and hasattr(material, "take_drums"):
        for k, s in enumerate(sections):
            takes[k], instead[k] = _cleaned(song, s, takes[k], tally)
        sections = _drop_old(song, sections, takes, instead)
        if any(instead):
            notes.append("some of the song's recording held its old drums: see \"instead\" under those sections")
    out, at, counts = [], 1, {}
    for s, mine, changed in zip(sections, takes, instead):
        counts[s.job] = counts.get(s.job, 0) + 1
        cut = None
        if JOBS[s.job] == "drop" and s.voice in ("chops", "loop", "hook-bar", "every-second"):
            cut = song.hook_said(s.voice == "every-second" or _chop_of(song, s, s.voice) != (None, []))
        if s.voice in ("chops", "loop", "hook-bar") and _chop_of(song, s, s.voice) == (None, []):     # what stands there instead
            s = replace(s, voice="hook-lines" if s.bars >= 4 else "none")
        out.append({"name": OPENING if s.opening else f"{s.job} {counts[s.job]}", "job": s.job, "kind": JOBS[s.job], "from": at, "to": at + s.bars,
                    "energy": s.energy, "plays": list(s.plays), "leaves": list(s.leaves), "voice": s.voice, "new": s.new,
                    "build": s.build, "build_kind": s.build_kind, "why": s.why, "takes": mine, "instead": changed})
        if JOBS[s.job] == "drop":
            out[-1]["leads"] = _leader(song, s, mine) or "a lead instrument on the tune"
            if cut:
                out[-1]["why"] = "; ".join(filter(None, [out[-1]["why"], cut]))
        at += s.bars
    for s in _bare_too_long(out, at - 1, lambda x: "bass" not in x["plays"]):       # the DJ's way in and out, any arrangement
        s["plays"].append("bass")
        if "no bass" in s["why"].lower():
            s["why"] = ""
    _carry(out)
    _differ(song, out)      # after the bass: what it made alike is given something of its own
    if drops := [s for s in out if s["kind"] == "drop"]:
        # the main drop, for the instrument to play the hook in, the chops answering in its gaps (the draft writes that)
        max(reversed(drops), key=lambda s: s["energy"])["main"] = True
    share = _share(song, [s["takes"] for s in out])         # counted on what the plan plays, after every swap
    _fade_chops(song, out)
    return {"form": name, "length": length, "bpm": bpm, "bars": at - 1, "seconds": round((at - 1) * 240 / bpm),
            "kept": share, "stretches": dict(tally), "notes": notes, "sections": out}


def _cannot(name: str, material) -> str:
    """"" where the form holds this song's singing (or the song is not read), else the words that say it does not."""
    if getattr(material, "lyrics", None) is None:
        return ""
    kept = plan(name, material, measure=False)["kept"]
    return "" if kept is None or kept >= LINES_KEPT else (f" NOT FOR THIS SONG: it keeps only {kept:.0%} of its singing (a "
                                                           f"remix keeps {LINES_KEPT:.0%} or more).")


def _listed(material=None) -> str:
    rows = []
    for name in names():
        f = form(name)
        outline = ", ".join(f"{s.job} {s.bars}" for s in f.sections)
        rows.append(f"- \"{name}\" ({f.length}, {f.bars} bars at {f.bpm:g} BPM): {f.words}{_cannot(name, material)}\n    {outline}")
    return "THE FORMS (call again with \"name\", and \"length\": radio, full or extended)\n" + "\n".join(rows)


def tool(material, name: str = "", length: str = "", bpm: float = 0, style: str = "") -> str:
    """name, length (radio, full, extended), bpm, style: the whole-song forms (with a style, its own arrangements first), or
    with a name one fitted to this song: sections, jobs, takes."""
    if not name:
        if not style:
            return _listed(material)
        from . import styles

        own = "".join(f"\n- \"{style}: {a.name}\": {a.words}{_cannot(f'{style}: {a.name}', material)}"
                      for a in styles.style(style).arrangements)
        return f"THE {style} STYLE'S OWN ARRANGEMENTS, your first choice (call again with \"name\"):{own}\n\n{_listed(material)}"
    p = plan(name, material, length or None, bpm or None)
    intro = sum(s["to"] - s["from"] for k, s in enumerate(p["sections"]) if all(x["job"] == "mix-in" for x in p["sections"][:k + 1]))
    start = next((s["from"] - 1 for s in p["sections"] if s["kind"] == "drop"), None)
    kept = "" if p["kept"] is None else f", keeps {p['kept']:.0%} of the song's singing (sung seconds, a line that comes back once)"
    out = [f"FORM \"{name}\", {p['length']}: {p['bars']} bars, {p['seconds'] // 60}:{p['seconds'] % 60:02d} at {p['bpm']:g} BPM{kept}"]
    out.append('The bass: write "bass_line": true in the score (the song\'s own line, lighter under the singer than in the drops; '
               "where it leaves before a drop is yours to choose, and a second build chooses differently; in a sung part longer than "
               "32 bars the releases drop it for one bar every 32).")
    if start is not None:
        out.append(f"The first drop comes {start - intro} bars after the DJ intro ({start * 240 / p['bpm']:.0f} s); releases have it "
               f"{FIRST_DROP[0]} to {FIRST_DROP[1]} bars after theirs, by {FIRST_DROP_S:.0f} s (n = 7).")
    out += [f"note: {x}" for x in p["notes"]]
    for s in p["sections"]:
        head = f"bars {s['from']}-{s['to']} {s['name']} (kind {s['kind']}, energy {s['energy']:g}): {', '.join(s['plays'])}"
        head += f"; leaves {', '.join(s['leaves'])}" if s["leaves"] else ""
        head += f"; led by {s['leads']}" if s.get("leads") else ""
        head += f"; build: {s['build']}" if s["build"] else ""
        head += f" (build_up kind \"{s['build_kind']}\", or another unlike the build before)" if s["build_kind"] else ""
        head += " (the takes below already cut the singer's line: leave the voice loop out of build_up)" if s["voice"] == "loop" else ""
        head += f"; new here: {s['new']}" if s["new"] else ""
        head += f"; why: {s['why']}" if s["why"] else ""
        out.append(head)
        if plain := [t for t in s["takes"] if "highpass" not in t]:
            out.append("    takes: " + " ".join(json.dumps(t) for t in plain))
        for cut in sorted({t["highpass"] for t in s["takes"] if "highpass" in t}):        # old drums lie under the cut
            own = [{k: v for k, v in t.items() if k != "highpass"} for t in s["takes"] if t.get("highpass") == cut]
            out.append(f'    takes on their own track, its strip {{"kind": "eq", "highpass": {cut}}} (else the check refuses them): '
                       + " ".join(json.dumps(t) for t in own))
        out += [f"    instead: {line}" for line in s["instead"]]
        out += [f"    bars {a:g}-{b:g}: the song's take is high-passed at {hz:g} Hz there: our bass line and a soft pad on the song's chords "
                "carry what was cut (keep both on these bars)" for a, b, hz in s["carry"]]
    return "\n".join(out)


# ---------------------------------------------------------------- no section without something of its own
def _moved(points: list, bar: float) -> float | None:
    if not points:
        return None
    before = [p for p in points if p[0] <= bar]
    after = [p for p in points if p[0] > bar]
    if not before or not after:
        return (before[-1] if before else after[0])[1]
    (a, x), (b, y) = before[-1][:2], after[0][:2]
    if len(after[0]) == 3 and after[0][2] == "hold":
        return x
    return x + (y - x) * (bar - a) / (b - a)


def _sounds(score: dict, first: float, to: float) -> list[set]:
    """What sounds in each bar of a section, as things that can be told apart: (track, what)."""
    bars = [set() for _ in range(max(1, int(round(to - first))))]
    for track in score.get("tracks") or []:
        for play in track.get("play") or []:
            for k, here in enumerate(bars):
                r = first + k
                if "take" in play:
                    a, b = play["take"]
                    stretch = play.get("stretch", 1)
                    if play["at"] < r + 1 and play["at"] + (b - a) * stretch > r:
                        here.add((track["name"], "take", round(a + max(r - play["at"], 0) / stretch, 2)))
                    continue
                if not play["from"] <= r < play["to"]:
                    continue
                if "pattern" in play:
                    rows = play["pattern"].split("|")
                    here.add((track["name"], "pattern", rows[int(r - play["from"]) % len(rows)]))
                elif "tune" in play:
                    here.add((track["name"], "tune", play["tune"], play.get("octave", 0)))
                else:
                    way = "notes" if "notes" in play else "hits"
                    bar = int(r - play["from"]) % play.get("bars", 1) + 1
                    here.add((track["name"], way, json.dumps([n[1:] for n in play.get(way, []) if n[0] == bar])))
        for what, points in (track.get("moves") or {}).items():
            for k, here in enumerate(bars):
                value = _moved(points, first + k + 0.5)
                if value is not None and any(x[0] == track["name"] for x in here):
                    octaves = what in ("lowpass", "highpass")
                    here.add((track["name"], what, round(math.log2(max(value, 1)) * 2) if octaves else round(value)))
    for fx in score.get("fx") or []:
        for k, here in enumerate(bars):
            r = first + k
            if fx.get("from", fx.get("at", -1)) < r + 1 and fx.get("to", fx.get("at", -1) + 0.01) > r:
                here.add(("", "fx", fx["kind"]))
    return bars


def _repeats(score: dict) -> list[tuple[dict, dict]]:
    """``(section, the earlier one)`` where a section does an earlier one's job with nothing new: no track of its own, and no
    more than a quarter of its bars holding anything the earlier one has nowhere (another pattern, words, move or effect)."""
    out, before = [], []
    for s in score.get("sections") or []:
        bars = _sounds(score, s["from"], s["to"])
        tracks = {x[0] for here in bars for x in here if x[0]}
        for other, pool, theirs in before:
            if other["kind"] == s["kind"] and not tracks - theirs and sum(bool(here - pool) for here in bars) * 4 <= len(bars):
                out.append((s, other))
                break
        before.append((s, set().union(*bars), tracks))
    return out


def faults(score: dict) -> list[str]:
    """A section that does an earlier one's job with nothing new, and a way in or out that is without bass too long."""
    out = [f"{s['name']!r} (bars {s['from']:g} to {s['to']:g}) does the job of {other['name']!r} again with nothing new: "
           "give it something of its own (other words or a chop, another pattern, layer or move) or make the two one"
           for s, other in _repeats(score)]
    sections = score.get("sections") or []
    end = score.get("bars") or max((s["to"] for s in sections), default=1) - 1
    for s in _bare_too_long(sections, end, lambda x: str(x.get("why") or "").startswith("no bass")):
        out.append(f"{s['name']!r} (bars {s['from']:g} to {s['to']:g}) has no bass: a DJ's way in may open with {DJ_BARE} bars "
                   f"without it and a way out may end with {DJ_BARE}, no more: write the bass line there")
    return out


def _bare_too_long(sections: list[dict], end: int, bare) -> list[dict]:
    """The sections that must get bass: counted from the start over those without it, whatever their job, what reaches past
    the first ``DJ_BARE`` bars; and the same from the end. A build is left: there the bass leaves before the drop by rule.
    ``bare``: is a section without bass; ``end``: the remix's bars."""
    out: list[dict] = []
    for run, past in ((sections, lambda s: s["to"] > 1 + DJ_BARE), (sections[::-1], lambda s: s["from"] < end + 1 - DJ_BARE)):
        for s in run:
            if s["kind"] == "build":
                continue
            if not bare(s):
                break
            if past(s) and not any(s is x for x in out):
                out.append(s)
    return out


def _carry(sections: list[dict]) -> None:
    """Where a kept take is high-passed at ``CARRIED_FROM`` or more, the section plays our bass and a pad on the song's chords
    (``carry``: the remix bars they are for). A build is left as it is: there the bass leaves before the drop by rule."""
    for s in sections:
        s["carry"] = []
        cut = [t for t in s["takes"] if t.get("highpass", 0) >= CARRIED_FROM]
        if s["kind"] == "build" or not cut:
            continue
        for a, b, hz in sorted((t["at"], t["at"] + t["take"][1] - t["take"][0], t["highpass"]) for t in cut):
            if s["carry"] and a <= s["carry"][-1][1] + 1e-3:
                s["carry"][-1][1:] = [max(s["carry"][-1][1], b), max(s["carry"][-1][2], hz)]
            else:
                s["carry"].append([a, b, hz])
        s["plays"] = list(dict.fromkeys([*s["plays"], "bass", "chords"]))
        if not {"kick", "snare", "hats", "percussion"} & set(s["plays"]) and not any(t["part"] == "voice" for t in s["takes"]):
            s["plays"].append("percussion")     # the studio writes the bass only where there is a beat or the singer
        if "no bass" in s["why"].lower():
            s["why"] = ""


def _plain(sections: list[dict]) -> dict:
    """The dullest score a plan can become: one pattern a role wherever it plays, the takes as given, a riser on a build."""
    drums = ("kick", "snare", "hats", "percussion", "bass", "chords")
    tracks = [{"name": role, "play": [{"pattern": "X...X...X...X...", "from": s["from"], "to": s["to"]} for s in sections if role in s["plays"]]}
              for role in drums]
    tracks += [{"name": part, "play": [t for s in sections for t in s["takes"] if t["part"] == part]}
               for part in dict.fromkeys(t["part"] for s in sections for t in s["takes"])]
    return {"sections": sections, "tracks": tracks, "fx": [{"kind": "riser", "from": s["from"], "to": s["to"]}
                                                          for s in sections if s["kind"] == "build"]}


def _other_cut(song: _Song, s: dict, theirs: set, led: bool) -> list[dict]:
    """The takes of a drop that cuts the hook line otherwise than the one before it: its two short pieces, the other one
    first, else two bars of it from another place; [] where the hook line gives neither. ``led``: the chop leads the drop,
    so it is in every bar but the last; else it is colour on every second bar."""
    bars = range(int(s["from"]), int(s["to"]) - 1) if led else range(int(s["from"]) + 1, int(s["to"]) - 1, 2)
    if song.shorts() and (new := song.new_short(theirs)):
        pair = (new, next(x for x in song.shorts() if x[0] + x[1] <= new[0] or x[0] >= new[0] + new[1]))
        return [_take("voice", a, a + n, bar + at) for bar in bars for at, (a, n) in _rhythm(*pair)]
    if two := [x for x in song.hook_pieces(2) if x not in theirs]:
        return [_take("voice", two[0], two[0] + 2, at) for at in (bars[::2] if led else bars[::2][:1])]
    return []


def _fade_chops(song: _Song, sections: list[dict]) -> None:
    """A chop of a drop cut inside sound is faded, however it was picked: in as voice reads that cut (over the vowel before
    its syllable), out over ``STOP_BEATS`` where it stops in a vowel rather than a gap. The take's ``fade`` is counted in
    the song's beats here; a half or double time plan scales it (``_in_song_bars``)."""
    ranked = {(round(p["from"], 2), round(p["to"], 2)): p for p in song.ranked()}
    real = song.heard and "mix" in song.material.song.audio
    k = getattr(song.material, "recount", 1)
    for s in sections:
        if s["kind"] != "drop":
            continue
        for t in s["takes"]:
            a, b = t["take"]
            if t["part"] != "voice" or b - a > 2.02:
                continue
            got = ranked.get((round(a, 2), round(b, 2)))
            if got is None and real:
                from . import voice_loops

                read = voice_loops._cuts(song.material.song, a, b)          # voice's reading of the two cuts, as for its list
                got = {**read, "fade": [read["fade"][0] / k, 0.0]}          # read on a re-counted song: back to its own beats
            if got is None:
                continue
            fade = [got["fade"][0], STOP_BEATS / k if got.get("end") in ("fall", "through") else got["fade"][1]]
            if any(fade):
                t["fade"] = [round(float(x), 3) for x in fade]


def _why_chopped(song: _Song, s: dict) -> None:
    """The score says where a drop's chop was cut from (a plan's section)."""
    said = song.hook_said(True)
    if said not in s["why"]:
        s["why"] = "; ".join(filter(None, [s["why"], said]))


def _differ(song: _Song, sections: list[dict]) -> None:
    """The tool offers no form its own check refuses: a section that would only repeat an earlier one answers with another bar
    of the singer, in place of its one-bar chops, or on every second bar where it has no singing. A drop answers with another
    bar of the hook line, else another cut of it; where that has neither, and under a sung run, another instrument joins it."""
    tried: Counter = Counter()
    done: set = set()
    while again := [(s, other) for s, other in _repeats(_plain(sections)) if s["name"] not in done]:
        s, other = again[0]
        drop = s["kind"] == "drop"
        theirs = {t["take"][0] for t in other["takes"] if t["part"] == "voice"}
        fresh = [b for b in (song.hook_pieces() if drop else song.pieces) if b not in theirs]
        mine = [t for t in s["takes"] if t["part"] == "voice"]
        sung = any(t["take"][1] - t["take"][0] > 1 for t in mine)       # a sung run is not torn up
        spent = tried[s["name"]] >= len(fresh)
        if sung or spent:                                       # no other bar to give it: another part joins, if one is left
            done.add(s["name"])
            if drop and not sung and (cut := _other_cut(song, s, theirs, bool(mine))):
                s["takes"] = [t for t in s["takes"] if t["part"] != "voice"] + cut
                s["plays"] = list(dict.fromkeys([*s["plays"], "chops"]))
                _why_chopped(song, s)
                s["new"] = f"{s['new']}; " * bool(s["new"]) + "another cut of the hook"
            elif more := next((r for r in ("chords", "percussion", "hats", "snare") if r not in s["plays"] and r not in other["plays"]), None):
                s["plays"].append(more)
                s["new"] = f"{s['new']}; " * bool(s["new"]) + f"the {more} come in"
            continue
        bar = fresh[tried[s["name"]]]
        tried[s["name"]] += 1
        places = sorted(t["at"] for t in mine)
        if drop and places:                                 # a drop its chop leads has it in every bar but the last
            places = list(range(int(s["from"]), int(s["to"]) - 1))
        elif len(places) * 4 <= s["to"] - s["from"]:        # more than a quarter of its bars must be its own
            places = sorted({*places, *range(s["from"] + 1, s["to"], 2)}) or [s["from"]]
        s["takes"] = [t for t in s["takes"] if t["part"] != "voice"] + [_take("voice", bar, bar + 1, at) for at in places]
        s["plays"] = list(dict.fromkeys([*s["plays"], "chops"]))
        if drop:
            _why_chopped(song, s)
        s["new"] = f"{s['new']}; " * bool(s["new"]) + f"its own chop: the singer's bar {bar:g}" if "its own chop" not in s["new"] else (
            s["new"].rsplit("its own chop", 1)[0] + f"its own chop: the singer's bar {bar:g}")
