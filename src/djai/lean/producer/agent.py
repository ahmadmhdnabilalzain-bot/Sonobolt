"""The producer's loop: he writes a remix score, the studio plays it, checks answer, he writes it again (DJAI-683).

``make(task, folder, out, ask, hear=None) -> {"done", "turns", "best", "stopped", "usd", "ask", "delivery"}``

* ``ask(system, question)`` is the model behind him, one question and one answer; ``ask.spent`` (``[{"usd": ...}]``) when it costs.
* ``hear`` is the ears, None when they are off, and they are asked only about the SONG, before he plans:
  ``hear.meet(material) -> text`` and ``hear.know(material) -> {"text", ...}``; ``hear.spent`` as above. **No listener judges
  a remix**: the model there is failed its exam as a judge, so no score is heard, no rehearsed way is ranked and no gate
  passes a run. The result and the delivery say "taste: not judged".
* Every answer is one turn with a folder of its own in ``out/turns/``: the answer as it came, then ``turn.json``, the audio, the
  renderer's report. Run again with the same ``out`` it goes on where it stood: a finished turn is neither asked nor played
  again, and an answer that was paid for and not yet played is played. Every dollar a call reported is in ``out/spent.jsonl``.
* ``out/best_score.json`` and ``out/remix.flac`` are the best score so far: fewest faults, then the one he signed, then fewest
  unsure, then the latest. A later, worse one never takes its place.
* It ends when he signs a score the checks find no fault in (``done``), when he hands the same faulty score in again and stands
  by it, when no score is left, when too many answers could not be used, or when ``cap_usd`` (one total, thinking and
  listening together) no longer covers another call, or when the style's rules were not kept.

* With the working order on (the default), his first answer is a plan of the whole song (``working_order.check_plan``), every
  score is also measured for the lyric lines it keeps and for all fifty steps being accounted for, ``out/steps.md`` holds the
  account and ``ask`` what he left to a person. At the end the run makes the delivery (``_delivery``).

The protocol between him and this loop is all here: ``ANSWER`` (what he may answer), ``read``, ``varied`` (a rehearsed way),
``TOOLS`` (what he may ask the studio to show him).

Limits: "done" means he signed it and nothing measured was a fault; it does not mean anybody likes it. Which score is
"best" is counted in faults, so a thin remix that trips no check can rank over a fuller one that trips one.
"""
from __future__ import annotations

import copy
import functools
import hashlib
import inspect
import json
import os
import logging
import math
import re
import shutil
import subprocess
import sys
import tempfile
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import numpy as np

from .. import knowledge
from ..loudness import rms_db
from . import answer_form, brief, credits, repair, score as remix_score, sound_registry, working_order

log = logging.getLogger("djai.lean.producer")

Ask = Callable[[str, str], str]
TURNS, REHEARSALS, LOOKS, MENDS = 4, 3, 4, 4      # scores handed in, rehearsals, turns of only looking, answers that cannot be used
PLANS = 2                                          # plans of the whole song a run takes: the first and one change of mind
WAYS, REHEARSED_BARS, LOOKED_BARS = 4, 32, 64
# a line of the checks -> the pool's symptom for it, so that the entries on that are the ones he reads next
SYMPTOM_OF = {
    "energy_loud": "energy_drop", "energy_low": "too_empty", "energy_hits": "dull", "energy_bright": "dull", "energy_pulse": "off_beat",
    "energy_sections": "energy_drop", "energy_curve": "energy_drop", "drop_strongest": "energy_drop", "breaks_lower": "dull",
    "tension": "dull", "second_drop": "loop_obvious", "unchanged": "loop_obvious", "hook": "dull", "tune": "dull",
    "lyrics_kept": "cut_phrase", "voice_masked": "too_full", "voice_time": "off_beat", "drums_time": "off_beat", "flam": "off_beat", "tuning": "key_clash",
    "pitch_clash": "key_clash", "kick_bass": "bass_clash", "low_mono": "mono_bass", "sibilance": "harsh", "clipping": "harsh",
    "balance": "uneven", "gaps": "too_empty", "width": "too_full", "phrases": "phrase_out_of_step", "mix_ends": "weak_ending"}
TOOL_CHARS = 6000                                  # what one tool may put before him
LONG_TOOLS = {"style": 30_000, "vocal_plan": 16_000, "improve": 16_000, "form": 16_000, "builds": 16_000,
              "draft": 60_000}                                                               # read whole
TASTE = {"verdict": "not judged", "why": "no listener is trusted to judge a remix: it failed its exam"}
RULE_REFUSALS = 4                                  # scores said back for the style's rules (never rendered); then the run ends
BODY_HZ = (300, 1000)                              # where a drop too thin is a missing part, not a fault of the mix
NO_BODY = "Where it is too little between 300 and 1000 Hz, the drop has no body there: add or change the chord part."
TONE_BANDS = 4                                     # of a tone fault's third octaves whose filling parts are named
ENGINEER_ENTRIES = 6                               # of the engineer's entries for what was found, brought to the next turn
FOUND_ENTRIES = 12                                 # of a search of the pool
EARS_LEDGER = "ears_spend.json"                    # the file of ``hearing``'s own ledger, in the run's folder
OUTPUT_GUESS = 20000                               # tokens he is taken to write before a first call is known, thinking included
USD_PER_M = (4.0, 20.0)                            # dollars a million tokens in and out, for the estimate before the first call

ANSWER = f"""Answer with ONE JSON object and nothing else, in one of three forms.

1. HAND IN THE REMIX. It is played and measured, and you get what was found, by remix bar.
   {{"score": {{...the whole score, as the manual says...}},
    "decisions": [{{"what": "...", "because": "...", "entries": ["topic.name"]}}],   # the choices that make this remix; [] where the pool has nothing
    "needs": ["..."],          # what you miss in the studio or in what you were told; [] if nothing
    "content": false}}          # true only when you would hand this to the owner as it is
   PREFERRED once a score has been shown to you: send only what changes, with "on_last": true beside "score". It is laid over
   the last score you sent that could not be played, else over the one you are told to start from: a top-level key replaces
   that one ("sections" whole), in "tracks" a track replaces the one of its name, {{"name": "x", "remove": true}} takes it
   out. To sign that score as it is: {{"score": {{}}, "on_last": true, "content": true}}. What you send is what costs most.
2. REHEARSE before you decide: the same bars in 1 to {WAYS} ways, played and measured side by side. It costs no score.
   {{"rehearse": {{"from": 33, "to": 41,          # remix bars, "to" not included, at most {REHEARSED_BARS}
                  "ways": {{"dry": {{...}}, "wide": {{...}}}},
                  "base": {{...}}}}}}                   # a whole score; left out, your last score
   A way is a whole score, or only what differs from the base: a top-level key replaces the base's; in "tracks" a track
   replaces the one of its name, {{"name": "x", "remove": true}} takes it out, a new name is added.
3. ASK THE STUDIO. {{"tools": [{{"tool": "name", "args": {{...}}}}]}}. The results come with your next turn. "tools" may also
   stand beside a score or a rehearsal.

A score that cannot be played is said back to you in words and costs no score, but only a few such answers are borne."""


RULES_SAID = "The style's rules are not kept:\n"
DRAFT_ROUNDS = 2                                    # ``engineer.mend`` on a draft: at most three renders; the kept score gets all
NOT_SAID = "ask: the producer did not say why"
NOT_MADE = "We could not make a remix of this song that passes our quality checks, so nothing has been delivered."
READ_BACKS = 2                                      # scores said back for what they alone show, before any render
WITHOUT_SURGE = "DJAI_WITHOUT_SURGE"                # "1": run with the older sounds where Surge XT is not installed
NEED_THE_SINGER = ("sung", "gaps", "answer")        # writing tools that place notes round the singer


def surge_missing() -> str:
    """Why a run may not pay for anything here, or "": Surge XT is not installed and nobody has said to run without it."""
    missing = getattr(sound_registry, "without_surge", lambda: [])()
    if not missing or os.environ.get(WITHOUT_SURGE) == "1":
        return ""
    return (f"Surge XT is not installed: {', '.join(missing)} are missing and the remix would sound cheaper. bash "
            f"tools/ops/setup_surge.sh, or {WITHOUT_SURGE}=1 to run with the older sounds")


class NoAnswer(ValueError):
    """The answer holds nothing that can be used."""


class Studio(NamedTuple):
    load: Callable            # folder -> Material
    render: Callable          # (score, material, bars=None) -> Rendered
    check: Callable           # (rendered, score, material) -> [Line]


def load(folder):
    """The song's ``Material``."""
    from . import material      # deferred: slow, and a stand-in needs none of it

    return material.load(folder)


def studio() -> Studio:
    """The neighbours' parts by the contract, all read before anything is asked."""
    from . import checks, render      # deferred, as above

    return Studio(load, render.render, checks.check)


def _object(answer: str) -> dict:
    """The answer's own JSON object, whatever talk and other braces stand around it."""
    decoder, first = json.JSONDecoder(), None
    for text in (answer, answer_form.loose(answer)):
        for at in (m.start() for m in re.finditer(r"\{", text)):
            try:
                found = decoder.raw_decode(text, at)[0]
            except ValueError as exc:
                first = first or exc
                continue
            if isinstance(found, dict) and (set(found) & {"score", "rehearse", "tools", "plan"}
                                            or "tracks" in found and {"bars", "sections"} & set(found)):      # a bare score
                return found
    if "{" not in answer:
        raise NoAnswer("there is no JSON object in the answer")
    if first:
        raise NoAnswer(f"the answer is not JSON: {first}")
    raise NoAnswer('the answer holds no "score", no "rehearse" and no "tools"')


def _decisions(given) -> list[dict]:
    return [{"what": str(d.get("what", "")), "because": str(d.get("because", "")),
             "entries": [str(e) for e in d["entries"]] if isinstance(d.get("entries"), list) else []}
            for d in (given if isinstance(given, list) else []) if isinstance(d, dict)]


def read(answer: str) -> dict:
    """``{"score" | "rehearse" | "tools" | "plan", "decisions", "needs", "content", "steps"}``; ``NoAnswer`` says what is wrong in
    words."""
    said = answer_form.answer(_object(answer))
    out = {}
    if "score" in said:
        if not isinstance(said["score"], dict):
            raise NoAnswer('"score" is not an object')
        out["score"] = answer_form.score(said["score"])
    elif "rehearse" in said:
        wish = said["rehearse"]
        if not (isinstance(wish, dict) and isinstance(wish.get("ways"), dict) and wish["ways"]
                and all(isinstance(w, dict) for w in wish["ways"].values())):
            raise NoAnswer('"rehearse" needs "from", "to" and "ways", each way an object with a name')
        out["rehearse"] = {**wish, "ways": {name: answer_form.score(way) for name, way in wish["ways"].items()},
                           **({"base": answer_form.score(wish["base"])} if isinstance(wish.get("base"), dict) else {})}
    if "tools" in said:
        if not (isinstance(said["tools"], list) and said["tools"] and all(isinstance(t, dict) for t in said["tools"])):
            raise NoAnswer('"tools" is a list of {"tool": name, "args": {...}}')
        out["tools"] = said["tools"]
    if "plan" in said:
        out["plan"] = said["plan"]
    out["steps"] = said.get("steps") if isinstance(said.get("steps"), list) else []
    out["decisions"] = _decisions(said.get("decisions"))
    out["needs"] = [str(x) for x in said.get("needs") or []] if isinstance(said.get("needs"), list) else []
    out["content"] = said.get("content") is True
    out["on_base"] = said.get("on_base") is True
    out["on_last"] = said.get("on_last") is True
    return out


def _named(tracks) -> dict:
    return {t.get("name"): t for t in tracks or [] if isinstance(t, dict)}


def varied(base: dict, change: dict) -> dict:
    """The base score with what a way changes: top-level keys replaced, tracks merged by name."""
    out = {**base, **{k: v for k, v in change.items() if k != "tracks"}}
    if isinstance(change.get("tracks"), list):
        tracks = _named(base.get("tracks"))
        for t in change["tracks"]:
            if isinstance(t, dict):
                if t.get("remove"):
                    tracks.pop(t.get("name"), None)
                else:
                    tracks[t.get("name")] = t
        out["tracks"] = list(tracks.values())
    return out


def difference(base: dict, other: dict) -> dict:
    """What ``varied(base, it)`` needs to give ``other``: the short way to show him what a later score changed."""
    out = {k: other.get(k) for k in {*base, *other} - {"tracks"} if base.get(k) != other.get(k)}
    a, b = _named(base.get("tracks")), _named(other.get("tracks"))
    tracks = [t for name, t in b.items() if a.get(name) != t] + [{"name": name, "remove": True} for name in a if name not in b]
    return {**out, "tracks": tracks} if tracks else out


# ------------------------------------------------------------------------------------------------------------- what he may ask to see

def _bars(a, b, last: int) -> range:
    a, b = int(a), math.ceil(float(b))
    if not (1 <= a < b <= last + 1 and b - a <= LOOKED_BARS):
        raise ValueError(f"from {a} to {b} is not 1 to {LOOKED_BARS} bars inside 1 to {last + 1}")
    return range(a, b)


def _tune(material, name: str) -> str:
    """name: a tune of the song whole, note by note."""
    if name not in material.tunes:
        raise ValueError(f"no tune {name!r}: {', '.join(material.tunes) or 'none was read'}")
    t = material.tunes[name]
    return (f"tune {name}: {t.bars} bar(s), read at song bar {getattr(t, 'from', getattr(t, 'start', '?'))}, returns at "
            f"{list(t.where)}, how sure the reading is {t.sure}\nnotes [bar, step, length, pitch, velocity]: "
            + json.dumps([list(n) for n in t.notes]))


def _chords(material, **span) -> str:
    """from, to: the song's chords over those song bars."""
    bars = _bars(span["from"], span["to"], material.bars)
    now = [c for c in material.chords if c[0] <= bars.start][-1:]
    return "chords [song bar, name]: " + json.dumps(now + [c for c in material.chords if bars.start < c[0] < bars.stop])


def _song(material, **span) -> str:
    """from, to: how loud each part of the song is in each of those song bars (dB of full scale, RMS): who plays where."""
    rows = []
    for bar in _bars(span["from"], span["to"], material.bars):
        levels = [f"{part} {rms_db(material.take(part, bar, bar + 1, material.bpm)):.0f}" for part in material.parts]
        rows.append(f"bar {bar}: " + ", ".join(levels))
    return "\n".join(rows)


def _sung(material, **span) -> str:
    """from, to: the words sung from those song bars on, each with where it begins and ends."""
    bars = _bars(span["from"], span["to"], material.bars)
    if said := getattr(material, "words_between", None):             # says why, where the words were not read
        return said(bars.start, bars.stop)
    return "words [from, to, word]: " + json.dumps([[w["from"], w["to"], w["word"]] for w in material.words
                                                    if bars.start <= w["from"] < bars.stop], ensure_ascii=False)


def _sound(material, name: str) -> str:
    """name: one sound's whole line, with its range and settings; a "*" after a name in a grouped list is not part of it."""
    if hits := brief.optional("sounds_hits"):
        return hits.line(name)
    wanted = f"- {name.rstrip('*')} ("
    if line := next((x for x in sound_registry.manual(everything=True).splitlines() if x.startswith(wanted)), None):
        return line
    raise ValueError(f"there is no sound {name!r}")


def _how(material, name: str) -> str:
    """name: one writing tool in full, with the usual value of each argument."""
    writing = _writing()
    if not (writing and name in writing.TOOLS):
        raise ValueError(f"there is no writing tool {name!r}")
    fn = writing.TOOLS[name]
    return f"{name}{inspect.signature(fn)}: {' '.join((fn.__doc__ or '').split())}"


def _step(material, number: int) -> str:
    """number: one of the fifty steps whole, with what it asks and what is mapped to it."""
    return working_order.row(int(number))


def _drum(material, like: str = "", want: list | str = (), n: int = 5) -> str:
    """like: a drum sound's name; want: what the other one must do; n: how many. The measured one-shots nearest to it."""
    from . import drum_map                  # deferred: it reads its table of measurements

    return drum_map.tool(material, like, want, n)


def _engineer(material, stage: str = "", trouble: str = "") -> str:
    """trouble: a word for what is wrong (muddy, boomy, harsh, thin, small, the voice is buried, squashed, the drop is weaker than
    the break): causes, how to measure each, the move; or stage: one stage of the mix and master; neither: the stages in order."""
    from . import mix

    if trouble:
        return mix.trouble(trouble)
    if stage:
        return mix.stage(stage)
    return mix.order() + "\nTrouble words: " + ", ".join(mix.words())


def _song_bass(material):
    """``style_rules.bass_line``, read from the audio once and kept with the material."""
    from . import style_rules

    if not hasattr(material, "_song_bass"):
        object.__setattr__(material, "_song_bass", style_rules.bass_line(material))
    return material._song_bass


def _bass_line(material, **span) -> str:
    """from, to: the song's own bass in those song bars, as the studio reads it; lift or drop whole octaves of any notes you
    write yourself so that the lowest partial lies between 41 and 78 Hz."""
    if bass := brief.optional("bass_line"):
        return bass.tool(material, **span)
    from . import style_rules

    bars = _bars(span["from"], span["to"], material.bars)
    line = _song_bass(material)
    if line is None:
        return "there is no bass part of this song to read"
    notes = style_rules.bass_clip(line, bars.start, bars.stop)
    return f"the song's bass, song bars {bars.start} to {bars.stop - 1}, notes [bar, step, length, pitch, velocity]: " + json.dumps(notes)


def _rhythm(material, name: str = "", at: int = 1, bars: int = 4, bpm: float = 0, style: str = "", origin: str = "") -> str:
    """name: a played rhythm of the region, at: remix bar it begins, bars, bpm: the remix's - its score tracks; without a name:
    the ones that suit this song (style: the remix's; origin: khaleeji, arabic, egyptian, iraqi or desi when known)."""
    from . import rhythms

    if name:
        return "tracks to put in the score: " + json.dumps(rhythms.tracks(name, int(at), int(bars), float(bpm or material.bpm)))
    if choice := brief.optional("rhythm_choice"):
        return choice.tool(material, style=style, origin=origin)
    return rhythms.manual()


def _loops(material, line: int = 0, shape: str = "", drop: float = 33, bars: int | None = None,
           variant: int | None = None) -> str:
    """The song's best sung lines to loop in a drop (no arguments), or one of them (line 1, 2...) in one shape ("whole then
    halved", "call and answer", "chopped syllables", "held word", "build") as tracks and chops, the drop at remix bar drop; bars: how long a build is ({builds}); variant: 0 or 1,
    two ways of the same shape."""
    if not (loops := brief.optional("voice_loops")):
        raise ValueError("the loops (producer/voice_loops.py) are not in this studio yet")
    more = {k: int(v) for k, v in (("bars", bars), ("variant", variant)) if v is not None}
    return loops.tool(material, line=int(line), shape=shape, drop=drop, **more)


def _pool(material, words: str = "", step: int = 0, id: str = "") -> str:  # noqa: A002 - the pool's own word for it
    """words: search every entry of what the profession knows; or step: the entries of one of the fifty steps; or id: one entry."""
    if id:
        found, unknown = knowledge.entries([id])
    elif step:
        row = working_order.row(int(step))
        named = re.findall(r"\b[a-z_]+\.[a-z0-9]+(?:-[a-z0-9]+)+\b", row)
        found, unknown = knowledge.entries(named, limit=FOUND_ENTRIES)
    else:
        asked = {w for w in re.findall(r"[a-z0-9]+", words.lower()) if len(w) > 2}
        scored = []
        for e in knowledge.pool():
            said = set(re.findall(r"[a-z0-9]+", f"{e.id} {e.when} {e.do} {e.because} {' '.join(e.symptoms)}".lower()))
            if hit := len(asked & said):
                scored.append((-hit, "remix" not in e.stages, e.id, e))
        found, unknown = [x[-1] for x in sorted(scored, key=lambda x: x[:3])[:FOUND_ENTRIES]], []
    if not found:
        return "no entry found" + (f": the pool has none named {', '.join(unknown)}" if unknown else "")
    return knowledge.brief(found).removeprefix(knowledge.FIRST_MIXES).lstrip()


def _kick_choice(material, style: str = "club", bass: str = "bass.sub", key: str | None = None, bpm: float | None = None,
                 line: dict | None = None, chords: list | None = None) -> str:
    """style, bass: your bass sound, chords: your score's, line: your whole bass track as the score writes it: the kick to write,
    tuned to a note of the home chord, lined up and set against the bass, and what to change where the line crowds it."""
    if not (kicks := brief.optional("kick_choice")):
        raise ValueError("the kick chooser (producer/kick_choice.py) is not in this studio yet")
    more = {k: v for k, v in (("line", line), ("chords", chords)) if v is not None}
    return kicks.tool(material, key=key, style=style, bpm=bpm, bass=bass, **more)


def _vocal_plan(material, bpm: float = 0, plan: str = "") -> str:
    """bpm: the remix's. Vocal plans for the whole song; plan ("A", "B" or "C"): that one's sections, voice takes and loops as
    JSON for the score."""
    if not (voice := brief.optional("voice_plan")):
        raise ValueError("the vocal plan (producer/voice_plan.py) is not in this studio yet")
    return voice.tool(material, bpm=bpm, plan=plan)


def _form(material, name: str = "", length: str = "", bpm: float = 0, style: str = "") -> str:
    """name, length (radio, full, extended), bpm, style: the whole-song forms (with a style, its own arrangements first), or with
    a name one fitted to this song: sections, jobs, the singer's takes."""
    if not (forms := brief.optional("forms")):
        raise ValueError("the forms (producer/forms.py) are not in this studio yet")
    return forms.tool(material, name, length, bpm, **({"style": style} if style else {}))


def _fit_instrument(material, originals: list | tuple = ()) -> str:
    """originals: the instruments heard in the song. The recorded instruments that suit its own tune, best first, each with its
    reason and the play that puts it under the recording; none where none fits."""
    if not (fit := brief.optional("instrument_fit")):
        raise ValueError("the instrument choice (producer/instrument_fit.py) is not in this studio yet")
    got = fit.best(material, list(originals))
    return json.dumps(got, ensure_ascii=False, default=str) if got else "no recorded instrument fits: keep the song's own recording alone"


def _style(material, name: str, variant: str = "") -> str:
    """name: one style whole (its drums, bass, chords, hook and arrangements); variant: as that variant plays it."""
    if not ((styles := brief.optional("styles")) and name in styles.names()):
        raise ValueError(f"there is no style {name!r}" + (f": {', '.join(styles.names())}" if styles else ""))
    return styles.manual(name, variant or None)


def _suits(material, mood: str = "", hand_drums: str = "") -> str:
    """mood (words for the song or the wish), hand_drums (yes, no): the three styles that suit this song, and one that does not."""
    return brief.optional("styles").tool(material, mood, hand_drums)


def _present(name: str) -> bool:
    """Whether the neighbour a tool of ``TOOLS`` needs is in the studio: its module, or its module's function."""
    module, _, function = NEEDS.get(name, "").partition(".")
    found = brief.optional(module) if module else True
    return bool(found) and (not function or hasattr(found, function))


def _builds(material, first: float, music_bar: float, second: float = 0, bars: int = 8, voice_line: list | None = None,
            tune: str = "hook", style: str = "club", bpm: float = 0, not_like: list | None = None, second_music_bar: float = 0,
            second_voice_line: list | None = None, beat: list | None = None) -> str:
    """first, second: remix bars where your builds begin; music_bar: the song bar under them; voice_line: [from, to] of the
    loops tool; bpm: yours; beat: your drum tracks, which the build carries on. Offers only a build that passes on THIS song
    (rendered and checked, a minute or more), the second unlike the first, each with its build_up call; those left out are named
    with why."""
    return brief.optional("buildups_fit").tool(material, first, music_bar, second, bars, voice_line, tune, style, bpm, not_like,
                                               second_music_bar, second_voice_line, beat)


def _draft(material, style: str, form: str | None = None, variant: str | None = None, bpm: float | None = None, seed: int = 0) -> str:
    """style, and if you like form, variant, bpm, seed: a whole first score made by the studio's tools, with what each chose and
    what none could know. A start to change, not a finished remix."""
    return _drafted(material, style, form, variant, bpm, seed)[0]


def _drafted(material, style: str, form: str | None = None, variant: str | None = None, bpm: float | None = None,
             seed: int = 0) -> tuple[str, dict]:
    """What he is shown of a draft, and the score itself, which the studio keeps as his base."""
    drafts = brief.optional("draft")
    got = drafts.draft(material, style, form=form, variant=variant, bpm=bpm, seed=int(seed))
    said = (f"DRAFT SCORE: {json.dumps(got['score'], ensure_ascii=False)}\nWHO CHOSE WHAT\n{drafts.told(got)}\n"
            'It is kept as your BASE SCORE: to use it, hand in {"score": {only what you change}, "on_base": true}.')
    return said, got["score"]


TOOLS: dict[str, Callable] = {"tune": _tune, "chords": _chords, "song": _song, "words": _sung, "sound": _sound,      # tool(material, **args) -> text
                              "drum": _drum, "how": _how, "step": _step, "engineer": _engineer, "bass_line": _bass_line,
                              "rhythm": _rhythm, "knowledge": _pool, "loops": _loops, "style": _style, "kick_choice": _kick_choice, "vocal_plan": _vocal_plan, "form": _form,
                              "fit_instrument": _fit_instrument, "suits": _suits,
                              "builds": _builds, "draft": _draft}
NEEDS = {"loops": "voice_loops", "kick_choice": "kick_choice", "vocal_plan": "voice_plan", "form": "forms",
         "fit_instrument": "instrument_fit", "suits": "styles.tool", "builds": "buildups_fit",
         "draft": "draft"}                                                                         # listed only with what they need
IMPROVE = """- improve: (no arguments) the mix engineer works on your last played score - he measures, moves, renders, up to four rounds,
which takes minutes - and gives what he changed and what is still off."""


def _writing():
    """The studio's writing tools (``pattern_tools``: pure functions over the score's notation), or None."""
    return brief.optional("pattern_tools")


def _short(name: str, fn: Callable) -> str:
    """A writing tool in one line: its arguments (``?``: may be left out) and the first sentence of what it does."""
    args = ", ".join(p.name + ("" if p.default is p.empty else "?") for p in inspect.signature(fn).parameters.values())
    return f"- {name}({args}): {re.split(r'(?<=[.!]) ', ' '.join((fn.__doc__ or '').split()))[0]}"


def tools_manual() -> str:
    here = {name: fn for name, fn in TOOLS.items() if _present(name)}
    builds = " or ".join(map(str, getattr(brief.optional("voice_loops"), "BUILDS", (8, 16))))      # their own, said once
    looks = "THE STUDIO'S TOOLS, to look at the song\n" + "\n".join(
        f"- {name}: {' '.join((fn.__doc__ or '').replace('{builds}', builds + ' bars').split())}" for name, fn in here.items())
    if (engineer := brief.optional("engineer")) and not hasattr(engineer, "mend"):      # mend runs by itself after a score
        looks += "\n" + IMPROVE
    if not (writing := _writing()):
        return looks
    head = ("THE WRITING TOOLS (called the same way; \"how\" gives one in full, with each usual value)\nA clip is a play of notes or of hits, "
            f"a pattern a drum's string, chords the score's list. Scales for \"key\": a tonic and one of {', '.join(writing.SCALES)}.")
    return "\n".join([looks, "", head, *(_short(name, fn) for name, fn in writing.TOOLS.items())])


COMP = """IN A SCORE YOU WRITE, a play may also be {"comp": "..x...x...x...x.", "from": 9, "to": 17}: the score's "chords" struck on
every x (sixteenths, over and over) and held to the next, voiced for you; also "style" close/open/drop2/spread, "low", "high",
"velocity". Write this instead of chord notes."""
COMP_SETTINGS = ("style", "low", "high", "velocity")


BASS = """THE BASS: you may write "bass_line": true in the score and no bass track of your own. The studio then writes the song's
own bass, low, in two layers ducked by the kick, wherever there is a beat or the singer (a section whose "why" says "no bass"
gets none)."""


BASE_SCORE = """A BASE SCORE: the "draft" tool's score is kept in the studio. Hand it in changed with
{"score": {only what differs}, "on_base": true}: a top-level key replaces the base's and "tracks" merge by name, as in a
rehearsal; {"score": {}, "on_base": true} plays it as it is. A rehearsal before your first score starts from it too."""


def protocol(order: bool = False) -> str:
    """``order``: the owner's working order is on (a plan first, the fifty steps)."""
    return "\n\n".join(x for x in (ANSWER, working_order.PLAN_FORM if order else "",
                                    COMP if hasattr(_writing(), "chords_clip") else "",
                                    BASS if brief.optional("bass_line") else "",
                                    BASE_SCORE if _present("draft") else "", tools_manual()) if x)


def written_out(score: dict, material=None) -> dict:
    """The score as the studio takes it: every "rhythm" track written out as stroke tracks, every "comp" play as notes, and
    with the song's ``material`` the "bass_line" as its tracks; a take marked "double" gets its double. ``ValueError`` says
    what is wrong."""
    if expand := getattr(brief.optional("doubling"), "expand", None):
        score = expand(score)
    if material is not None and "bass_line" in score and (bass := brief.optional("bass_line")):
        score = bass.written_out(score, material)
    if choice := brief.optional("rhythm_choice"):
        score = choice.written_out(score)
    tracks = score.get("tracks")
    plays = [p for t in (tracks if isinstance(tracks, list) else []) if isinstance(t, dict) for p in t.get("play") or []]
    if not any(isinstance(p, dict) and "comp" in p for p in plays):
        return score

    def out(p):
        if not (isinstance(p, dict) and "comp" in p):
            return p
        if unknown := set(p) - {"comp", "from", "to", "why", *COMP_SETTINGS}:
            raise ValueError(f"it has no {', '.join(map(repr, sorted(unknown)))}")
        if not (_writing() and score.get("chords")):
            raise ValueError("it needs the score's \"chords\"")
        play = _writing().chords_clip(score["chords"], p["from"], p["to"], rhythm=p["comp"], **{k: p[k] for k in COMP_SETTINGS if k in p})
        if not play["notes"]:
            raise ValueError(f"{p['comp']!r} from {p['from']} to {p['to']} strikes no chord")
        return play

    return {**score, "tracks": [{**t, "play": [out(p) for p in t["play"]]} if isinstance(t, dict) and "play" in t else t for t in tracks]}


def read_score(path: str | Path, material) -> dict:
    """A score file as every command takes it: written out on reading, so that the short form a draft saves needs no step."""
    return written_out(json.loads(Path(path).read_text(encoding="utf-8")), material)


def look(material, wishes: list) -> str:
    """The results of the tools he asked for, each under its call; one that fails says why and does not stop the others."""
    writing = _writing()
    written = writing.TOOLS if writing else {}
    out = []
    for wish in wishes:
        name, args = wish.get("tool"), wish.get("args") or {}
        head = f"TOOL {name} {json.dumps(args, ensure_ascii=False)[:200]}"
        try:
            if name in TOOLS:
                inspect.signature(TOOLS[name]).bind(material, **args)
                said = str(TOOLS[name](material, **args))
            elif name in NEED_THE_SINGER and (why := getattr(material, "not_read", {}).get("words")):
                raise ValueError(f"words: not read ({why}): where the singer is, is unknown, so nothing is written round them")
            elif name in written:
                inspect.signature(written[name]).bind(**args)
                said = json.dumps(written[name](**args), ensure_ascii=False, default=str)
            else:
                raise ValueError(f"there is no tool {name!r}: {', '.join([*TOOLS, *written])}")
        except Exception as exc:  # noqa: BLE001 - his arguments are his: whatever they break is said back
            said = f"could not: {type(exc).__name__}: {exc}"
        most = LONG_TOOLS.get(name, TOOL_CHARS)
        out.append(f"{head}\n{said[:most]}" + ("\n(cut off: ask for less at once)" if len(said) > most else ""))
    return "\n\n".join(out)


# --------------------------------------------------------------------------------------------------------------------- what was found

def _line(x) -> dict:
    return dict(x) if isinstance(x, dict) else {"name": x.name, "state": x.state, "bar": x.bar, "text": x.text}


def findings(lines: list[dict]) -> str:
    """What was not passed, the whole remix first, then bar by bar."""
    bad = sorted((x for x in lines if x["state"] != "ok"), key=lambda x: (x["bar"] is not None, x["bar"] or 0))
    out, at = [], object()
    for x in bad:
        if x["bar"] != at:
            at = x["bar"]
            out.append("Of the whole remix:" if at is None else f"bar {at:g}:")
        out.append(f"- {x['state'].upper()} {x['name']}: {x['text']}")
    ok = sum(x["state"] == "ok" for x in lines)
    return "\n".join([*out, f"{ok} other measurement(s) passed." if bad else f"All {ok} measurement(s) passed."])


def desk(report) -> str:
    """How each track stood in the mix and how loud the master came out, from the renderer's report; "" when it says neither.
    What the limiter had to do is among the renderer's warnings."""
    if not isinstance(report, dict):
        return ""
    out = []
    for name, t in (report.get("tracks") or {}).items():
        said = "silent" if t.get("loudness") is None else f"{t['loudness']:g} LUFS, peak {t['peak_db']:g} dB, bars {t['plays']}"
        out.append(f"- {name} ({t.get('role')}): {said}" + (f", level {t['level_db']:+g} dB of yours" if t.get("level_db") else "")
                   + (f", masked in bars {t['masked_bars']}" if t.get("masked_bars") else ""))
    m = report.get("master") or {}
    figures = (("lufs", "master: {:g} LUFS"), ("asked_lufs", " (asked {:g})"), ("true_peak_dbtp", ", true peak {:g} dB"))
    if m.get("lufs") is not None:
        out.append("".join(said.format(m[key]) for key, said in figures if m.get(key) is not None))
    return "\n".join(out)


def _count(turn: dict, state: str) -> int:
    return sum(x["state"] == state for x in turn["lines"])


def _best(turns: list[dict]) -> dict | None:
    scores = [t for t in turns if t["kind"] == "score"]
    return min(scores, key=lambda t: (_count(t, "fault"), not t["content"], _count(t, "unsure") + _count(t, "not measured"), -t["no"]),
               default=None)


def _used(turns: list[dict], *kinds: str) -> int:
    return sum(t["kind"] in kinds for t in turns)


def _mends(turns: list[dict]) -> int:
    """Answers that could not be used; what the style's rules or the score's own reading sent back has its own allowance."""
    return sum(t["kind"] in ("refused", "unreadable") and not (t.get("rules") or t.get("early")) for t in turns)


def _over(turns: list[dict], scores: int) -> str:
    """Why nothing more is asked; "" while he has something left."""
    if not (turns and turns[-1].get("sent_back")):          # sent back: what ended it no longer does
        if turns and turns[-1].get("done"):
            return "signed: he is content and nothing measured or heard is a fault"
        if turns and turns[-1].get("stands"):
            return "he stands by it with faults left"
    if _used(turns, "score") >= _scores(turns, scores):
        return "no score is left"
    if _mends(turns) >= MENDS:
        return "too many answers could not be used"
    if sum(bool(t.get("rules")) for t in turns) >= RULE_REFUSALS:
        return "the style's rules were not kept: nothing is handed over that breaks them"
    return ""


def _scores(turns: list[dict], scores: int) -> int:
    """Being sent back is worth one score more, so that it can be answered when none was left."""
    return scores + any(t.get("sent_back") for t in turns)


def _faults(lines: list[dict]) -> list[dict]:
    return [x for x in lines if x["state"] == "fault"]


def _send_back(best: dict, full: dict) -> str:
    """Neither version is clean: both faults and what each mend did, for him to change the score."""
    tried = findings(_faults(full["lines"])) if full["lines"] else "it made no version that could be played"
    return (f"NEITHER VERSION IS CLEAN, so nothing is delivered: change the score so that both faults go.\n"
            f"YOUR VERSION WITH THE LIGHT MEND (turn {best['no']}) still has:\n{findings(_faults(best['lines']))}\n"
            f"What the light mend did:\n{best.get('engineer', '')[:TOOL_CHARS] or 'nothing'}\n"
            f"THE FULL MEND OF IT has:\n{tried}\nWhat the full mend did:\n{full.get('engineer', '')[:TOOL_CHARS] or 'nothing'}")


def _told(x: dict) -> str:
    """One fault for us, with its bar."""
    at = "" if x["bar"] is None else f", bar {x['bar']:g}"
    return f"{x['name']}{at}: {x['text']}"


def _left_out(out: list[dict]) -> str:
    return "; ".join(f"{x['track']}, bars {x['from']:g} to {x['to']:g} ({x['why']})" for x in out)


def _symptoms(lines: list[dict]) -> set[str]:
    """The knowledge pool's words for what was not passed: for the faults, or without any for what is unsure."""
    bad = [x["name"] for x in lines if x["state"] == "fault"] or [x["name"] for x in lines if x["state"] == "unsure"]
    known = set(knowledge.SYMPTOMS) | set(knowledge.CHECKS)
    return {SYMPTOM_OF.get(name, name) for name in bad} & known


def _plan_of(turns: list[dict]) -> dict | None:
    """The plan that holds: the latest one accepted."""
    return next((t["plan"] for t in reversed(turns) if t.get("plan")), None)


def _steps_of(turns: list[dict]) -> dict:
    """His account of the fifty steps so far: a later line takes the place of an earlier one."""
    said: dict = {}
    for t in turns:
        said.update(working_order.account(t.get("steps")))
    return said


def _engineers(lines: list[dict]) -> list[str]:
    """The mix engineer's entries that a failed check is linked to: the faults', or without any the unsure ones'."""
    if not (mix := brief.optional("mix")):
        return []
    bad = [x["name"] for x in lines if x["state"] == "fault"] or [x["name"] for x in lines if x["state"] == "unsure"]
    return [entry for entry, link in mix.manual()["links"].items() if set(bad) & set(link.get("checks", []))][:ENGINEER_ENTRIES]


def _compact(value) -> str:
    """A score as he is shown it: no space he would pay to read."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


WHOLE_OVER = 0.6                    # a change this large beside its score is not worth laying over: the score is written whole
HISTORY = ("YOUR SCORES so far, in the order you wrote them. Each is whole, or is an earlier one with only what is said laid over "
           "it, as \"on_last\" lays a change.")


class Asked(str):
    """A question, with the parts it is made of: everything but the last is what earlier questions already said, word for
    word, so that a door can mark it for the cache. As a string it is what every door sends."""

    parts: tuple[str, ...]

    def __new__(cls, parts) -> "Asked":
        made = super().__new__(cls, "".join(parts))
        made.parts = tuple(parts)
        return made


def _history(turns: list[dict], order: bool) -> tuple[list[str], list[tuple[int, dict]]]:
    """``(the history, [(turn, score) in it])``: the plan and every score he sent, each once and never said differently
    later."""
    out, written = [], []
    for i, t in enumerate(turns):
        if order and t.get("plan"):
            out.append("YOUR PLAN\n" + _compact(t["plan"]))
        if not isinstance(score := t.get("score"), dict):
            continue
        shown = _shown(turns[:i])
        base = next((no for no, had in reversed(written) if had == shown), None) if shown is not None else None
        head = f"TURN {t['no']}" + ("" if t["kind"] == "score" else " (could not be played)")
        change = None if base is None else _compact(difference(shown, score))
        out.append(f"{head}, whole:\n{_compact(score)}" if change is None or len(change) > WHOLE_OVER * len(_compact(score))
                   else f"{head}, turn {base}'s with this laid over it:\n{change}")
        written.append((t["no"], score))
    return ([HISTORY, *out] if written else out), written


CUTS = 3                            # old hits cut out again while a take is still named
SHORT = "ONE FAULT LEFT"            # how the short question begins
SHORT_TRIES = 2                     # short questions in a row that did not cure it: then the whole one again


def _bars_named(line: dict) -> list[int]:
    """The remix bars a check names (its own and those in its words; song bars are not remix bars)."""
    found = {int(line["bar"])} if line.get("bar") is not None else set()
    for a, b in re.findall(r"(?<!song )\bbars? (\d+)(?:\s*(?:to|-)\s*(\d+))?", line["text"]):
        found.update(range(int(a), int(b or a) + 1))
    return sorted(found)


def _plays_in(track: dict, bars: list[int]) -> bool:
    for play in track.get("play") or []:
        try:
            a = play["at"] if "take" in play else play["from"]
            b = a + (play["take"][1] - play["take"][0]) * play.get("stretch", 1) if "take" in play else play["to"]
        except (KeyError, TypeError, IndexError):
            continue
        if any(a < bar + 1 and b > bar for bar in bars):
            return True
    return False


def _short_question(turns: list[dict], scores: int) -> Asked | None:
    """When the score he is told to start from, a second or later one, has one fault and nothing else wrong: the fault, its
    places and the parts that play there, and "change nothing else", instead of everything again (a first score gets the
    whole review). None where that cannot be asked."""
    played = [t for t in turns if t["kind"] == "score"]
    shown = _shown(turns)
    at = next((t for t in reversed(played) if t["score"] == shown), None)
    if at is None or at is not played[-1] or len(played) < 2 or len(turns) >= SHORT_TRIES and all(t.get("short") for t in turns[-SHORT_TRIES:]):
        return None
    faults = [x for x in at["lines"] if x["state"] == "fault"]
    if len(faults) != 1 or not (bars := _bars_named(faults[0])):
        return None
    tracks = [t for t in shown.get("tracks") or [] if isinstance(t, dict)]
    near = [t for t in tracks if _plays_in(t, bars)]
    if not near:
        return None
    sections = [x for x in shown.get("sections") or [] if any(x.get("from", 0) <= bar < x.get("to", 0) for bar in bars)]
    left = _scores(turns, scores) - len(played)
    out = [f'{SHORT}: your score of turn {at["no"]} has nothing else wrong. Cure it and change nothing else: answer '
           '{"score": {"tracks": [only the tracks you change, each whole]}, "on_last": true, "content": true}. A track you send '
           'replaces the one of its name; {"name": "x", "remove": true} takes it out; a take you leave out is a rest.',
           "THE FAULT\n" + findings(faults),
           f"THE PARTS THAT PLAY AT bar(s) {', '.join(map(str, bars))}, as they stand ({', '.join(str(x.get('name')) for x in sections)})\n"
           + _compact(near),
           "The other tracks, by name: " + ", ".join(str(t.get("name")) for t in tracks if t not in near)]
    if back := next((t for t in reversed(turns) if t.get("sent_back")), None):
        if not any(t["no"] > back["no"] for t in played):
            out.append(back["sent_back"])
    if found := _free_steps(turns):
        out.append(found)
    if turns[-1]["kind"] in ("refused", "unreadable"):
        out.append(f"YOUR LAST ANSWER COULD NOT BE USED:\n{turns[-1]['said']}")
    out.append(f"LEFT: {left} score(s) to hand in." + (" This is your last score." if left == 1 else ""))
    return Asked(("\n\n".join(out),))


def _old_drums(lines: list[dict]) -> bool:
    return any(x["name"] == "old_drums" and x["state"] == "fault" for x in lines)


def _free_steps(turns: list[dict]) -> str:
    """What the steps that cost nothing found on his best score, while no later score was played."""
    played = [t for t in turns if t["kind"] == "score"]
    since = turns[turns.index(played[-1]):] if played else turns
    return next((t["free_steps"] for t in reversed(since) if t.get("free_steps")), "")


def _question(turns: list[dict], scores: int, style: str, order: bool = False) -> Asked:
    """What he is asked now: the history (``_history``), then what changes from turn to turn. It follows from the turns so far
    alone, so that a run that was stopped asks the same again."""
    if (short := _short_question(turns, scores)) is not None:
        return short
    played = [t for t in turns if t["kind"] == "score"]
    last, best = (played[-1] if played else None), _best(turns)
    styles = (style,) if style != "any" else ((last["score"].get("style"),) if last else ())
    named = [i for d in (last or {}).get("decisions", []) for i in d.get("entries") or []]
    history, written = _history(turns, order)
    out = [brief.knowledge_text(symptoms=_symptoms(last["lines"]), styles=tuple(s for s in styles if isinstance(s, str)),
                                revising=True, named=[*_engineers(last["lines"]), *named], given=brief.planned(style))] if last else []
    plan = _plan_of(turns) if order else None
    if last:
        out.append("SO FAR: " + "; ".join(f"turn {t['no']}: {_count(t, 'fault')} fault(s), {_count(t, 'unsure')} unsure" for t in played))
        if best is not last:
            out.append(f"Your last score (turn {last['no']}) came out worse: turn {best['no']} is still your best. Start from turn "
                       f"{best['no']}'s.")
        else:
            out.append(f"YOUR LAST SCORE is turn {last['no']}'s, above.")
        if last["decisions"]:
            out.append("WHAT YOU DECIDED IN IT\n" + "\n".join(f"- {d.get('what')}: {d.get('because')}" for d in last["decisions"]))
        if last.get("unknown"):
            out.append("The pool has no entry named: " + ", ".join(last["unknown"]))
        out.append(f"WHAT WAS FOUND IN TURN {last['no']} (measured; unsure and not measured are not passes)\n{findings(last['lines'])}")
        if last.get("desk"):
            out.append("THE TRACKS AS PLAYED (loudness of each while it plays, in the mix)\n" + last["desk"])
        if last.get("engineer"):
            out.append("THE ENGINEER, after your score (your last score below is what he left: build on it)\n" + last["engineer"][:TOOL_CHARS])
        if last.get("reference"):
            out.append("THE REFERENCE DESK (your remix beside released ones)\n" + last["reference"][:TOOL_CHARS])
    if back := next((t for t in reversed(turns) if t.get("sent_back")), None):
        if not any(t["no"] > back["no"] for t in played):
            out.append(back["sent_back"])
    out += [t["said"] for t in turns[(last["no"] if last else 0):] if t.get("said") and t["kind"] in ("rehearsal", "tools", "plan")]
    out += [last["looked"]] if last and last.get("looked") else []
    out.append(_free_steps(turns))
    if turns and turns[-1]["kind"] in ("refused", "unreadable"):
        t = turns[-1]
        out.append(f"YOUR LAST ANSWER COULD NOT BE USED:\n{t['said']}")
    if (shown := _shown(turns)) is not None:
        out.append(f"\"on_last\" lays your change over turn {next(no for no, had in reversed(written) if had == shown)}'s.")
    left = _scores(turns, scores) - len(played)
    out.append(f"LEFT: {left} score(s) to hand in, {max(REHEARSALS - _used(turns, 'rehearsal'), 0)} rehearsal(s), "
               f"{max(LOOKS - _used(turns, 'tools'), 0)} turn(s) of only looking, {MENDS - _mends(turns)} unusable answer(s)."
               + (" This is your last score: hand in the best you can." if left == 1 else "")
               + (' Answer with what changes and "on_last": true (or the whole score); {"score": {}, "on_last": true, "content": '
                  'true} signs it as it is.' if last else
                  " Your first answer is the PLAN of the whole song." if order and not plan else " Begin."))
    return Asked([*(x + "\n\n" for x in history), "\n\n".join(x for x in out if x)])


# ------------------------------------------------------------------------------------------------------------------------- on disk

def _write(path: Path, text: str) -> None:
    new = path.with_name(path.name + ".new")
    new.write_text(text, encoding="utf-8")
    new.replace(path)


def _plain_value(x):
    if isinstance(x, np.generic):
        return x.item()
    return x.tolist() if isinstance(x, np.ndarray) else str(x)


def _json(value) -> str:
    return json.dumps(value, indent=1, ensure_ascii=False, default=_plain_value)


def _audio(path: Path, rendered) -> None:
    import soundfile as sf      # deferred: only a real write needs it

    new = path.with_name(path.name + ".new")
    sf.write(str(new), np.asarray(rendered.mix, np.float32), rendered.rate, format="FLAC", subtype="PCM_24")
    new.replace(path)


def _ledger(out: Path) -> list[dict]:
    file = out / "spent.jsonl"
    rows = []
    for row in file.read_text(encoding="utf-8").splitlines() if file.is_file() else []:
        try:
            rows.append(json.loads(row))
        except ValueError:      # a line cut off when a run was killed while writing it
            log.warning("a torn line of the cost account is left out")
    return rows


def _book(out: Path, rows: list[dict]) -> None:
    """Rows added to the account, which is never left half written."""
    _write(out / "spent.jsonl", "".join(json.dumps(row) + "\n" for row in [*_ledger(out), *rows]))


def spent(out: Path) -> float:
    """Dollars of this run, thinking and listening: what every call reported. The ears keep a ledger of their own, which also
    holds what a request that was cut short had set aside: where it says more, it counts."""
    rows = _ledger(out)
    heard = sum(float(r.get("usd") or 0) for r in rows if r.get("who") == "ears")
    book = out / EARS_LEDGER
    booked = float(json.loads(book.read_text(encoding="utf-8")).get("run_usd") or 0) if book.is_file() else 0.0
    return round(sum(float(r.get("usd") or 0) for r in rows if r.get("who") != "ears") + max(heard, booked), 4)


def _billed(out: Path, who: str, door, call: Callable, keep: Callable | None = None, **tag):
    """``call()``, with what ``door`` says it cost written down, also when the call fails. ``keep(result, rows)`` saves a paid
    result before its cost is booked, so that a run killed in between neither pays for it again nor loses the dollars."""
    had = len(getattr(door, "spent", None) or [])

    def new() -> list[dict]:
        return [{"who": who, **tag, **row} for row in (getattr(door, "spent", None) or [])[had:]]
    try:
        got = call()
        if keep:
            keep(got, new())
        return got
    finally:
        if rows := new():
            _book(out, rows)


def _dearest(out: Path) -> float | None:
    return max((float(r.get("usd") or 0) for r in _ledger(out) if r.get("who") == "producer"), default=None)


def _same_run(out: Path, now: dict, also: dict) -> None:
    """``now`` must be what the run in ``out`` began with; ``also`` is only written down."""
    file = out / "run.json"
    if file.is_file():
        then = json.loads(file.read_text(encoding="utf-8"))
        if differs := [k for k in now if then.get(k) != now[k]]:
            raise ValueError(f"{out} holds a run with another {', '.join(differs)}: give it another --out, or the same as before")
    else:
        _write(file, _json({**now, **also}))


def _keep(out: Path, score: Path, mix: Path) -> None:
    """``score`` and ``mix`` become the run's: ``best_score.json``, ``remix.flac`` and the credits owed for it."""
    _write(out / "best_score.json", score.read_text(encoding="utf-8"))
    if (owed := mix.with_name("mix.credits.txt")).is_file():
        _write(out / "CREDITS.txt", owed.read_text(encoding="utf-8"))
    if mix.is_file():
        new = out / "remix.flac.new"
        new.write_bytes(mix.read_bytes())
        new.replace(out / "remix.flac")


def _keep_best(out: Path, turns: list[dict]) -> None:
    if best := _best(turns):
        folder = out / "turns" / f"{best.get('same_as') or best['no']:02d}"
        if (played := folder / "score.json").is_file():                                  # as played, written out
            _keep(out, played, folder / "mix.flac")
        else:
            _write(out / "best_score.json", _json(written_out(best["score"])))


# ------------------------------------------------------------------------------------------------------------------------ the turns

# --------------------------------------------------------------------------------------------- the heavy stages, apart or here

def _filled(rendered, s: dict, lines: list[dict]) -> None:
    """A tone fault also says which parts fill its third octaves in the section of its bar, so that he has something to act
    on. One track at a time."""
    at, tracks = getattr(rendered, "at", None), getattr(rendered, "tracks", None)
    if not (callable(at) and tracks):
        return
    for line in lines:
        if line["name"] != "tone" or line["state"] != "fault" or line["bar"] is None:
            continue
        section = next((x for x in s.get("sections") or [] if x["from"] <= line["bar"] < x["to"]), None)
        a, b = at(section["from"] if section else line["bar"]), at(section["to"] if section else line["bar"] + 8)
        bands = list(dict.fromkeys(int(x) for x in re.findall(r"at (\d+) Hz", line["text"])))[:TONE_BANDS]
        found: dict = {hz: {} for hz in bands}
        for name in tracks:
            x = np.asarray(tracks[name], np.float32)[a:b]
            if not len(x) or not bands:
                continue
            power = np.abs(np.fft.rfft(x.mean(axis=1) if x.ndim > 1 else x)) ** 2
            hertz = np.fft.rfftfreq(len(x), 1 / rendered.rate)
            for hz in bands:
                found[hz][name] = float(power[(hertz >= hz / 2 ** (1 / 6)) & (hertz < hz * 2 ** (1 / 6))].sum())
        said = []
        for hz, by in found.items():
            if whole := sum(by.values()):
                top = sorted(by, key=by.get, reverse=True)[:2]
                said.append(f"{hz} Hz is filled by " + ", ".join(f"{n} {by[n] / whole:.0%}".replace("%", " %")
                                                                   for n in top if by[n] >= 0.05 * whole))
        if said:
            line["text"] += " In those third octaves: " + "; ".join(said) + "."


def _played(material, tools: Studio, s: dict, folder: Path, audio: str, bars=None, broken: list | tuple = ()) -> dict:
    """A written-out score rendered, written, measured and set beside the releases: ``{"lines", "reference"}``, or ``{"error"}``
    in words when the studio cannot play it."""
    try:
        rendered = tools.render(s, material, bars=bars)
    except Exception as exc:  # noqa: BLE001 - a score the renderer cannot play is said back to him, the trace is kept
        _write(folder / "error.txt", traceback.format_exc())
        log.warning("the studio could not play it (%s)", type(exc).__name__)
        return {"error": f"- the studio could not play it: {type(exc).__name__}: {exc}"}
    _audio(folder / f"{audio}.flac", rendered)
    report = getattr(rendered, "report", None)
    _write(folder / f"{audio}.report.json", _json(report))
    if "credits" in (report or {}):
        _write(folder / f"{audio}.credits.txt", credits.text(report["credits"]))
    rows = getattr(brief.optional("checks"), "REHEARSAL_ROWS", None) if bars else None   # a stretch is asked only what means
    lines = [_line(x) for x in tools.check(rendered, s, material, **({"only": rows} if rows else {}))]      # something on it
    warned = report.get("warnings", []) if isinstance(report, dict) else []
    lines += [{"name": "studio", "state": "unsure", "bar": None, "text": str(w)} for w in warned]
    lines += [{"name": "style_rules", "state": "fault", "bar": None, "text": x} for x in broken]
    first = folder / "first.json"
    first.unlink(missing_ok=True)               # never one of an earlier render
    if not (bars or broken or warned) and (measured := getattr(brief.optional("engineer"), "measured", None)):
        try:                                    # the engineer's own reading, so that his full mend need not render it again
            _write(first, _json(measured(s, material, rendered)))
        except Exception as exc:  # noqa: BLE001 - his mend then renders for itself
            log.warning("the engineer could not measure the render (%s)", type(exc).__name__)
    if not bars:
        _filled(rendered, s, lines)
    for line in lines:                  # a thin body is a missing part (the lead, 2 January): his to write, no mix move mends it
        if line["name"] == "tone" and line["state"] == "fault" and any(
                BODY_HZ[0] <= int(hz) <= BODY_HZ[1] for hz in re.findall(r"too little at (\d+) Hz", line["text"])):
            line["text"] += f" {NO_BODY}"
    if bars:
        x = np.asarray(rendered.mix, np.float32)
        lines.append({"name": "level of these bars", "state": "ok", "bar": None, "text":
                      f"RMS {rms_db(x):.1f} dBFS, sample peak {20 * math.log10(float(np.abs(x).max(initial=0)) + 1e-9):.1f} dBFS"})
    return {"lines": lines, "reference": "" if bars else _beside(material, s, rendered)}


def _beside(material, s: dict, rendered) -> str:
    """The desk's report of a played remix, or "": the standards where they are, else the reference desk's examples."""
    if not (desk_of_releases := brief.optional("standards") or brief.optional("reference")):
        return ""
    try:
        return desk_of_releases.report(s, rendered)
    except Exception as exc:  # noqa: BLE001 - a comparison he can do without
        log.warning("the desk could not compare (%s)", type(exc).__name__)
        return ""


def _shown(turns: list[dict]) -> dict | None:
    """The score a patch ("on_last") is laid over: the last one he sent that was not played, else the one he is told to start
    from."""
    played = [t for t in turns if t["kind"] == "score"]
    since = turns[turns.index(played[-1]) + 1:] if played else turns
    if refused := next((t for t in reversed(since) if t["kind"] == "refused" and t.get("score")), None):
        return refused["score"]
    if not played:
        return None
    best = _best(turns)
    return (best if best is not played[-1] else played[-1])["score"]


def _without_unknown(s: dict, material) -> tuple[dict, list[str]]:
    """The score without the top-level keys of his own that the studio does not read, and what is said of each."""
    try:
        written = written_out({k: v for k, v in s.items() if k != "bass_line"}, material)
    except Exception:  # noqa: BLE001 - his JSON can have any shape: the check says so when it is played
        return s, []
    extra = [k for k in s if k in written and k != "why" and k not in remix_score.KEYS["the score"].split()]
    return {k: v for k, v in s.items() if k not in extra}, [f"the score's {k!r} is not read" for k in extra]


def _with_whys(s: dict, material) -> tuple[dict, list[str]]:
    """A "why" the form asks for and the score lacks is filled in, so that a formal field costs no turn: ``(the score, what
    lacked one)``. The score as it was where that is not what is wrong with it."""
    def wrong(score: dict) -> list[str]:
        return remix_score.check(written_out({k: v for k, v in score.items() if k != "bass_line"}, material), material.facts())

    try:
        if not (before := wrong(s)):
            return s, []
        filled, said = copy.deepcopy(s), " ".join(before)
        for section in filled.get("sections") or []:
            if repr(section.get("name")) in said and not section.get("why"):
                section["why"] = NOT_SAID
        for track in filled.get("tracks") or []:
            for play in track.get("play") or [] if repr(track.get("name")) in said else []:
                if "take" in play and not play.get("why"):
                    play["why"] = NOT_SAID
        lacked = [x for x in before if x not in wrong(filled)]
    except Exception:  # noqa: BLE001 - his JSON can have any shape: the check says so when it is played
        return s, []
    return (filled, lacked) if lacked else (s, [])


def _as_asked(s: dict, style: str) -> dict:
    """The score with "asked" saying that its style is the run's own (``--style``), so that the rules do not hold it against
    him; only the run can say so. A score form without the key is left as it is."""
    if "asked" not in remix_score.KEYS["the score"].split():
        return s
    s = {key: value for key, value in s.items() if key != "asked"}
    return {**s, "asked": "the run's --style"} if style != "any" and s.get("style") == style else s


@functools.cache
def _code() -> str:
    """The producer's code and tables, and the version of the song's readings: what a kept result was made by."""
    from .material import VERSION      # deferred: slow

    found = hashlib.sha256(str(VERSION).encode())
    for file in sorted(p for p in Path(__file__).parent.rglob("*") if p.suffix in (".py", ".toml", ".json")):
        found.update(file.name.encode())
        found.update(file.read_bytes())
    return found.hexdigest()


def _rule_faults(s: dict, material) -> list[str]:
    """What breaks the rules of the score's style; [] where they cannot be read."""
    if not (s.get("style") and (style_rules := brief.optional("style_rules"))):
        return []
    try:
        return style_rules.faults(s, material, line=_song_bass(material))
    except Exception as exc:  # noqa: BLE001 - the checks still judge it
        log.warning("the style's rules could not be read (%s)", type(exc).__name__)
        return []


def _read_faults(s: dict, material) -> list[dict]:
    """The faults a written-out score shows by itself (``checks.from_score``)."""
    if not (reader := getattr(brief.optional("checks"), "from_score", None)):
        return []
    try:
        return _faults([_line(x) for x in reader(s, material)])
    except Exception as exc:  # noqa: BLE001 - the render and its checks still judge it
        log.warning("the score could not be read before the render (%s)", type(exc).__name__)
        return []


def _vetted(material, s: dict, whole: bool) -> dict:
    """``s`` written out; for a ``whole`` score also the style's rules it breaks and what it shows before a render."""
    try:
        written = written_out(s, material)
    except Exception as exc:  # noqa: BLE001 - whatever his rhythm and chords break is said back
        return {"error": f"{type(exc).__name__}: {exc}"}
    if not whole or remix_score.check(written, material.facts()):       # a score out of form is read no further
        return {"score": written}
    return {"score": written, "broken": _rule_faults(written, material), "early": _read_faults(written, material)}


def _work(request: dict) -> dict:
    """One heavy stage from what is on disk: a score written out and read, his tools, a play, the engineer's moves, or the
    delivery. Run in a process of its own."""
    if request["stage"] == "delivery":
        return brief.optional("delivery").make(Path(request["out"]), Path(request["folder"]))
    material = load(request["folder"])
    for name, value in (request.get("attrs") or {}).items():
        object.__setattr__(material, name, value)
    if request["stage"] == "vet":
        return _vetted(material, request["score"], request["whole"])
    if request["stage"] == "repair":
        return {"got": repair.repair(request["score"], material, takes=request.get("takes", True))}
    if request["stage"] == "hits_left":
        return {"got": brief.optional("hits_out").left(request["score"], material)}
    if request["stage"] == "tools":
        room = _Room(material, studio(), None, Path(request["out"]), None, request["order"], folder=request["folder"])
        return {"got": room.looks(request["wishes"], request["last"])}
    if request["stage"] == "hits":
        return {"got": brief.optional("hits_out").cures(request["score"], material, request["lines"])}
    if request["stage"] == "take":
        return {"got": brief.optional("engineer").take_away(request["score"], material, request["lines"])}
    if request["stage"] == "cures":
        return {"got": brief.optional("engineer").lead_cures(request["score"], material, request["lines"])}
    if request["stage"] == "mend":
        try:
            more = {key: request[key] for key in ("rounds", "first") if request.get(key)}
            if request.get("kept"):
                more["kept"] = Path(request["kept"])
            return {"got": brief.optional("engineer").mend(request["score"], material, **more)}
        except Exception as exc:  # noqa: BLE001 - said to the run, which goes on without the mend
            log.warning("the engineer's mend crashed", exc_info=True)          # the trace, for whoever has to cure it
            return {"error": f"{type(exc).__name__}: {exc}"}
    bars = request.get("bars")
    return _played(material, studio(), request["score"], Path(request["into"]), request["audio"], bars and tuple(bars),
                   request.get("broken") or ())


def _spawn(request: dict) -> dict:
    """``_work`` in a new process: what it held is gone when it ends."""
    with tempfile.TemporaryDirectory() as room:
        asked, answered = Path(room) / "request.json", Path(room) / "response.json"
        asked.write_text(_json(request), encoding="utf-8")
        done = subprocess.run([sys.executable, "-m", "djai.lean.producer", "stage", str(asked), str(answered)])
        if done.returncode or not answered.is_file():
            why = " (killed: out of memory?)" if done.returncode in (-9, 137) else ""
            raise RuntimeError(f"the {request['stage']} stage ended with code {done.returncode}{why}")
        return json.loads(answered.read_text(encoding="utf-8"))


def run_stage(request: Path, response: Path) -> None:
    """What the command's ``stage`` does: read the request, do it, write the answer."""
    _write(response, _json(_work(json.loads(request.read_text(encoding="utf-8")))))


class _Room:
    """What one turn works with."""

    def __init__(self, material, tools: Studio, hear, out: Path, cap_usd: float | None, order: bool = False, *, folder=None,
                 apart: bool = False):
        self.material, self.studio, self.hear, self.out, self.cap_usd = material, tools, hear, out, cap_usd
        self.order = order                           # the owner's working order: a plan first, the fifty steps accounted for
        self.folder, self.apart, self.attrs, self.style = folder, apart, {}, "any"

    def affordable(self) -> bool:
        return self.cap_usd is None or spent(self.out) < self.cap_usd

    def ears(self, call: Callable, save: Callable | None = None):
        """``call()`` on the ears, its cost written down; they are first told what the run has left. ``save(answer)`` keeps a
        paid answer before its cost is booked."""
        if self.cap_usd is not None and (allow := getattr(self.hear, "allow", None)):
            allow(max(self.cap_usd - spent(self.out), 0.0))
        return _billed(self.out, "ears", self.hear, call, save and (lambda got, rows: save(got)))

    def vet(self, s: dict, whole: bool = True) -> dict:
        """``_vetted`` in a process of its own, once a score: writing out its bass renders the song, and reading it holds the
        audio (measured on a 161-bar song: 3.9 GB and 145 s), none of which the run keeps."""
        request = self.apart_request("vet", score=s, whole=whole)
        name = hashlib.sha256(_json(request).encode("utf-8")).hexdigest()[:16]
        return self.once(self.out / "done" / f"vet-{name}.json", request, lambda: _spawn(request))

    def write(self, s: dict, whole: bool = True) -> dict:
        """``written_out`` on this song; in a run apart, one with a bass line to write is written in a process of its own."""
        if not (self.apart and s.get("bass_line")):
            return written_out(s, self.material)
        got = self.vet(s, whole)
        if "error" in got:
            raise ValueError(got["error"])
        return got["score"]

    def rules(self, s: dict) -> list[str]:
        """What breaks the rules of the score's style; [] where they cannot be read."""
        if not self.apart:
            return _rule_faults(s, self.material)
        return self.vet(s).get("broken", []) if s.get("style") else []

    def repaired(self, s: dict, takes: bool = True) -> tuple[dict, list[str]]:
        """The style's rules with one fixed cure, cured by the studio at no turn (``repair.repair``): ``(the score, what was
        done in words)``. Asked only where a rule is broken; in a process of its own when the run is apart, once a score."""
        if not (s.get("style") and brief.optional("style_rules")):
            return s, []
        try:
            if not self.rules(s):
                return s, []
        except Exception:  # noqa: BLE001 - a score that cannot be written out is said back by the check
            return s, []
        if not self.apart:
            return repair.repair(s, self.material, takes=takes)
        request = self.apart_request("repair", score=s, takes=takes)
        name = hashlib.sha256(_json(request).encode("utf-8")).hexdigest()[:16]
        score, notes = self.once(self.out / "done" / f"repair-{name}.json", request, lambda: _spawn(request))["got"]
        return score, notes

    def cut(self, score: dict, lines: list[dict], folder: Path) -> tuple[dict, list[dict], list[str], Path] | None:
        """Old hits the checks name in the takes, cut out by the studio at no cost (``hits_out.cures``): played, and cut again
        while a take is still named; what no cut removes gets a new percussion hit laid on it. ``(the score, its lines,
        what was done, where it was played)`` when the old drums are gone and no fault of a new kind appeared; else None,
        and he is asked as before."""
        if not (brief.optional("hits_out") and _old_drums(lines)):
            return None
        had, now, said, here = {x["name"] for x in _faults(lines)}, lines, [], folder
        try:
            for k in range(1, CUTS + 1):
                request = self.apart_request("hits", score=self.write(score), lines=now)
                found = (self.once(self.out / "done" / f"hits-{hashlib.sha256(_json(request).encode('utf-8')).hexdigest()[:16]}.json",
                                   request, lambda: _spawn(request))["got"] if self.apart
                         else brief.optional("hits_out").cures(request["score"], self.material, now))
                if not found:
                    break
                there = folder / f"cut{k}"
                there.mkdir(exist_ok=True)
                got, _, _ = self.try_play(found[0]["score"], there)
                if got is None:
                    break
                score, now, here = found[0]["score"], got, there
                said.append(found[0]["what"])
                if not _old_drums(now):
                    break
            if _old_drums(now) and (covered := self.cover(score, folder)):
                score, now, here, words = covered
                said.append(words)
        except Exception as exc:  # noqa: BLE001 - the run goes on with the score as it is
            if self.apart and isinstance(exc, RuntimeError):
                raise
            log.warning("the old hits could not be cut (%s)", type(exc).__name__)
        if said and not _old_drums(now) and {x["name"] for x in _faults(now)} <= had:
            return score, now, said, here
        return None

    def cover(self, score: dict, folder: Path) -> tuple[dict, list[dict], Path, str] | None:
        """A new percussion hit on each old one still named (``hits_out.left``, ``repair.cover``), played: ``(the score, its
        lines, where, what was done)``; None where nothing can be laid or it cannot be played."""
        if not (reader := getattr(brief.optional("hits_out"), "left", None)):
            return None
        request = self.apart_request("hits_left", score=self.write(score))
        places = (self.once(self.out / "done" / f"hitsleft-{hashlib.sha256(_json(request).encode('utf-8')).hexdigest()[:16]}.json",
                            request, lambda: _spawn(request))["got"] if self.apart else reader(request["score"], self.material))
        new, words = repair.cover(score, places)
        if words is None:
            return None
        there = folder / "covered"
        there.mkdir(exist_ok=True)
        got, _, _ = self.try_play(new, there)
        return None if got is None else (new, got, there, words)

    def looks(self, wishes: list, last: dict | None) -> str:
        """What his tools say, the engineer's ``improve`` on his ``last`` played score among them; in a run apart, in a
        process of their own, since some of them render."""
        if not wishes:
            return ""
        if self.apart:
            return _spawn(self.apart_request("tools", wishes=wishes, last=last, out=str(self.out), order=self.order))["got"]
        drafted = "\n\n".join(self.draft_base(w) for w in wishes if w.get("tool") == "draft")
        rest = [w for w in wishes if w.get("tool") not in ("improve", "draft")]
        better = self.improve(last) if any(w.get("tool") == "improve" for w in wishes) else ""
        return "\n\n".join(x for x in (look(self.material, rest) if rest else "", better, drafted) if x)

    def playable(self, s: dict, bars=None, strict: bool = False) -> tuple[str, dict, list]:
        """What can be told without a render: ``(why not, the score written out, the style's rules it breaks)``."""
        his = s
        try:
            s = self.write(s, whole=not bars)
        except Exception as exc:  # noqa: BLE001 - his rhythm and chords: whatever they break is said back
            return f"- a \"comp\" play, a \"rhythm\" track, a \"double\" or the \"bass_line\" cannot be written out: {type(exc).__name__}: {exc}", s, []
        try:
            wrong = remix_score.check(s, self.material.facts())
        except Exception as exc:  # noqa: BLE001 - his JSON can have any shape: one the check cannot walk is refused too
            wrong = [f"the score is out of the manual's form ({type(exc).__name__}: {exc})"]
        if wrong:
            return "\n".join(f"- {x}" for x in wrong), s, []
        broken = [] if bars else self.rules(his if self.apart else s)   # a stretch cannot keep the rules of a whole form
        if broken and strict:
            return RULES_SAID + "\n".join(f"- {x}" for x in broken), s, broken
        return "", s, broken

    def once(self, file: Path, request: dict, make: Callable, there: Path | None = None) -> dict:
        """``make()``, kept in ``file`` under the hash of what went in and of the code that ran it (``_code``), so that a run
        that was killed does not do a finished stage again, and one carried on by mended code does not read an old verdict;
        ``there``: a file the stage must also have left. A failure is not kept."""
        key = hashlib.sha256((_json(request) + _code()).encode("utf-8")).hexdigest()
        if file.is_file() and (there is None or there.is_file()):
            done = json.loads(file.read_text(encoding="utf-8"))
            if done["of"] == key:
                return done["result"]
        result = json.loads(_json(make()))
        if "error" not in result:
            file.parent.mkdir(parents=True, exist_ok=True)
            _write(file, _json({"of": key, "result": result}))
        return result

    def apart_request(self, stage: str, **more) -> dict:
        return {"stage": stage, "folder": str(self.folder), "attrs": self.attrs, **more}

    def play(self, s: dict, folder: Path, audio: str, bars=None, strict: bool = False) -> tuple[list[dict] | str, str]:
        """``(the lines of what was found, the desk's report)``; in place of the lines, in words why it could not be played."""
        why, s, broken = self.playable(s, bars, strict)
        if why:
            return why, ""
        request = self.apart_request("play", score=s, into=str(folder), audio=audio, bars=bars and list(bars), broken=broken)
        got = self.once(folder / f"{audio}.done.json", request,
                        lambda: _spawn(request) if self.apart else _played(self.material, self.studio, s, folder, audio, bars, broken),
                        folder / f"{audio}.flac")
        return (got["error"], "") if "error" in got else (got["lines"], got["reference"])

    def mend(self, s: dict, rounds: int | None = None, first: dict | None = None) -> dict:
        """The mix engineer's loop on a score (``engineer.mend``; ``rounds``: how many moves he may try, None: his full loop):
        ``{"engineer": what is said, "report", "score": his version}``, without "score" where he changes nothing, fails, or
        hands back one that breaks the form or a rule."""
        engineer = brief.optional("engineer")
        if not (engineer and hasattr(engineer, "mend")):
            return {}
        try:
            before = self.write(s)
            more = {key: value for key, value in (("rounds", rounds), ("first", first)) if value}
            # where the engineer keeps each finished round, a mend that was killed goes on from it (one folder a song)
            kept = self.out / "done" / "rounds" if "kept" in inspect.signature(engineer.mend).parameters else None
            request = self.apart_request("mend", score=before, rounds=rounds, first=first, kept=kept and str(kept))
            if kept:
                more["kept"] = kept
            name = hashlib.sha256(_json(request).encode("utf-8")).hexdigest()[:16]
            answered = self.once(self.out / "done" / f"mend-{name}.json", request,
                                 lambda: _spawn(request) if self.apart else {"got": engineer.mend(before, self.material, **more)})
            if "error" in answered:
                raise RuntimeError(answered["error"])
            got = answered["got"]
            mended = got["score"]
            rows = [f"- {r['mark']}: {r['before']} -> {r['after']} (asked {r['asked']}"
                    + ("" if r["met"] is None else ", met" if r["met"] else ", NOT met") + ")" for r in got.get("table", [])]
            hands = [f"- {n['hand']}{', bars {:g} to {:g}'.format(*n['bars']) if n.get('bars') else ''}: {n['why']}"
                     for n in got.get("next") or []]                   # first, so that it is never cut off
            said = "\n".join([*(["WHAT ONLY YOU CAN CHANGE, the heaviest first:", *hands] if hands else []), "What he changed: " + ("; ".join(map(str, got.get("notes") or [])) or "nothing"), *rows,
                              *map(str, got.get("unmet") or [])])
            if mended == before:
                return {"engineer": said, "report": got.get("report", "")}
            if wrong := remix_score.check(mended, self.material.facts()) or self.rules(mended):
                return {"engineer": said + "\nHis version is not kept, it breaks: " + "; ".join(wrong)}
        except Exception as exc:  # noqa: BLE001 - the score as written is played and measured all the same
            log.warning("the engineer could not mend the score (%s)", type(exc).__name__)
            return {"engineer": f"the engineer could not mend it: {type(exc).__name__}: {exc}"}
        return {"score": mended, "engineer": said, "report": got.get("report", "")}

    def try_play(self, s: dict, folder: Path) -> tuple[list[dict] | None, str, str]:
        """The engineer's version played and measured, or ``(None, None, why not)``: it never stops the run."""
        try:
            got, reference = self.play(s, folder, "mix")
        except Exception as exc:  # noqa: BLE001 - his own is played instead
            if self.apart and isinstance(exc, RuntimeError):         # a stage that died stops the run: the next start does it again
                raise
            return None, None, f"His version could not be measured ({type(exc).__name__}: {exc}), so yours is kept."
        if isinstance(got, str):
            return None, None, f"His version could not be played, so yours is kept: {got}"
        return got, reference, ""

    def early(self, s: dict) -> list[dict]:
        """The faults the score alone shows (``checks.from_score``), before a render or a mend is spent on them."""
        if self.apart:
            return self.vet(s).get("early", [])
        try:
            return _read_faults(written_out(s, self.material), self.material)
        except Exception as exc:  # noqa: BLE001 - the render and its checks still judge it
            log.warning("the score could not be read before the render (%s)", type(exc).__name__)
            return []

    def lines_heard(self, s: dict) -> bool:
        """Whether a score keeps enough of the song's lines: a check that needs no render."""
        return not self.order or working_order.kept_enough(self.write(s), self.material)

    def finish(self, best: dict, steps: dict) -> dict | None:
        """The full loop of the engineer on the kept score, once: his version in ``out/final`` and whether it is taken."""
        if not hasattr(brief.optional("engineer"), "mend"):
            return None
        folder = self.out / "final"
        file = folder / "turn.json"
        of = best.get("same_as") or best["no"]            # the same score handed in again is not mended again
        if file.is_file() and (done := json.loads(file.read_text(encoding="utf-8")))["of"] == of:
            return done
        folder.mkdir(exist_ok=True)
        kept_render = self.out / "turns" / f"{of:02d}" / "first.json"
        first = json.loads(kept_render.read_text(encoding="utf-8")) if kept_render.is_file() else None
        fix = self.mend(best["score"], first=first)
        record = {"of": of, "kept": False, "engineer": fix.get("engineer", ""), "score": best["score"], "lines": []}
        if "score" in fix:
            got, _, why = self.try_play(fix["score"], folder)
            if got is None:
                record["engineer"] += "\n" + why
            else:
                written = self.write(fix["score"])
                if self.order:
                    own = working_order.found(written, self.material, steps)
                    got = [x for x in got if x["name"] not in ("steps", "lyrics_kept")] + own
                record["lines"] = got
                faults, had = [x["name"] for x in got if x["state"] == "fault"], [x["name"] for x in best["lines"] if x["state"] == "fault"]
                if len(faults) <= len(had) and set(faults) <= set(had):             # never a worse one: no fault of a new kind
                    record.update(kept=True, score=fix["score"])
                    _write(folder / "score.json", _json(written))
        _write(file, _json(record))
        return record

    def cure(self, of: int, score: dict, faults: list[dict], steps: dict) -> dict | None:
        """A lead that is too quiet is never cured by taking away: ``engineer.lead_cures`` gives scores to try in the owner's
        order (the lead lifted once more, another instrument on the hook, the looped singer); the first with no fault is kept."""
        engineer = brief.optional("engineer")
        if not (hasattr(engineer, "lead_cures") and any(x["name"] == "lead_share" for x in faults)):
            return None
        folder = self.out / "cured"
        file = folder / "turn.json"
        if file.is_file() and (done := json.loads(file.read_text(encoding="utf-8")))["of"] == of:
            return done
        folder.mkdir(exist_ok=True)
        record = {"of": of, "kept": False, "cured": "", "folder": "", "said": ""}
        tried = []
        try:
            written = self.write(score)
            found = (_spawn(self.apart_request("cures", score=written, lines=faults))["got"] if self.apart
                     else engineer.lead_cures(written, self.material, faults))
            for k, cure in enumerate(found, 1):
                here = folder / str(k)
                here.mkdir(exist_ok=True)
                lines, _, why = self.try_play(cure["score"], here)
                if lines is None:
                    tried.append(f"{cure['what']}: {why}")
                    continue
                played = self.write(cure["score"])
                if self.order:
                    own = working_order.found(played, self.material, steps)
                    lines = [x for x in lines if x["name"] not in ("steps", "lyrics_kept")] + own
                if left := _faults(lines):
                    tried.append(f"{cure['what']}: still {', '.join(x['name'] for x in left)}")
                    continue
                _write(here / "score.json", _json(played))
                record.update(kept=True, cured=cure["what"], folder=str(k))
                break
        except Exception as exc:  # noqa: BLE001 - the run goes on to the next step
            if self.apart and isinstance(exc, RuntimeError):
                raise
            tried.append(f"{type(exc).__name__}: {exc}")
        record["said"] = "the quiet lead: " + ("; ".join(tried) or "there was nothing to try")
        _write(file, _json(record))
        return record

    def take_away(self, of: int, score: dict, faults: list[dict], steps: dict) -> dict | None:
        """Before giving up: the engineer mutes the part behind each fault in its bars; kept only when no fault is left."""
        if not (mute := getattr(brief.optional("engineer"), "take_away", None)):
            return None
        folder = self.out / "taken"
        file = folder / "turn.json"
        if file.is_file() and (done := json.loads(file.read_text(encoding="utf-8")))["of"] == of:
            return done
        folder.mkdir(exist_ok=True)
        record = {"of": of, "kept": False, "out": [], "said": "taking away: no part of it could be taken away"}
        try:
            written = self.write(score)
            got = (_spawn(self.apart_request("take", score=written, lines=faults))["got"] if self.apart
                   else mute(written, self.material, faults))
            if got.get("out") and "score" in got:
                got["score"], padded = self.repaired(got["score"], takes=False)       # the singer is not left bare by it
                lines, _, why = self.try_play(got["score"], folder)
                if lines is None:
                    record["said"] = f"taking away: it could not be played: {why}"
                else:
                    written = self.write(got["score"])
                    if self.order:
                        own = working_order.found(written, self.material, steps)
                        lines = [x for x in lines if x["name"] not in ("steps", "lyrics_kept")] + own
                    if left := _faults(lines):
                        record["said"] = "with the part taken away there is still: " + "; ".join(map(_told, left))
                    else:
                        record.update(kept=True, out=got["out"], padded=padded)
                        _write(folder / "score.json", _json(written))
        except Exception as exc:  # noqa: BLE001 - the run goes on to say why nothing is delivered
            record["said"] = f"taking away failed: {type(exc).__name__}: {exc}"
        _write(file, _json(record))
        return record

    def base(self) -> dict | None:
        """The drafted score he may change instead of writing one whole."""
        file = self.out / "base.json"
        return json.loads(file.read_text(encoding="utf-8")) if file.is_file() else None

    def draft_base(self, wish: dict) -> str:
        head = f"TOOL draft {json.dumps(wish.get('args') or {}, ensure_ascii=False)}\n"
        if not _present("draft"):
            return head + "could not: the draft is not in the studio yet"
        try:
            said, score = _drafted(self.material, **(wish.get("args") or {}))
        except Exception as exc:  # noqa: BLE001 - it says in words where it cannot, and the run goes on
            return head + f"could not: {exc}"
        _write(self.out / "base.json", _json(score))
        return (head + said)[:LONG_TOOLS["draft"]]

    def improve(self, last: dict | None) -> str:
        """The mix engineer on the last played score: what he changed, as a difference from it."""
        head = "TOOL improve {}\n"
        if not (engineer := brief.optional("engineer")):
            return head + "could not: the mix engineer (producer/engineer.py) is not in this studio yet"
        if not last:
            return head + "could not: no score has been played yet"
        try:
            before = self.write(last)
            got = engineer.improve(before, self.material)
            changed = json.dumps(difference(before, got["score"]), ensure_ascii=False)
        except Exception as exc:  # noqa: BLE001 - the run goes on without him
            return head + f"could not: {type(exc).__name__}: {exc}"
        said = (head + "the engineer's notes: " + "; ".join(map(str, got.get("notes") or [])) + "\nstill off: "
                + ("; ".join(map(str, got.get("faults") or [])) or "nothing") + f"\nwhat he changed, for your next score: {changed}")
        return said[:LONG_TOOLS["improve"]]

    def rehearse(self, wish: dict, base: dict | None, folder: Path) -> str:
        a, b = wish.get("from"), wish.get("to")
        if not (isinstance(a, int) and isinstance(b, int) and a >= 1 and 1 <= b - a <= REHEARSED_BARS):
            return f'REHEARSAL: "from" and "to" are whole remix bars, 1 to {REHEARSED_BARS} apart, "to" not included'
        base = wish["base"] if isinstance(wish.get("base"), dict) else base
        out = [f"REHEARSAL, remix bars {a} to {b - 1} (what is said of the whole remix was judged on these bars alone and may mislead)"]
        for k, (name, change) in enumerate(list(wish["ways"].items())[:WAYS], 1):
            got, _ = self.play(varied(base, change) if base else change, folder, f"way{k}", bars=(a, b))
            if isinstance(got, str):
                out.append(f'WAY "{name}" could not be played:\n{got}')
                continue
            said = "\n".join(f"- {x['name']}: {x['text']}" for x in got if x["state"] == "ok" and x["name"] == "level of these bars")
            out.append(f'WAY "{name}"\n{findings([x for x in got if x["name"] != "level of these bars"])}\n{said}')
        if len(wish["ways"]) > WAYS:
            out.append(f"Only the first {WAYS} ways were played.")
        return "\n\n".join(out)

    def turn(self, answer: str, turns: list[dict], no: int, folder: Path) -> dict:
        """One answer acted on: the record of the turn."""
        turn = {"no": no, "lines": [], "decisions": [], "needs": [], "content": False}
        try:
            said = read(answer)
            if "rehearse" in said and _used(turns, "rehearsal") >= REHEARSALS:
                raise NoAnswer("no rehearsal is left: hand in the remix")
            if "tools" in said and not {"score", "rehearse", "plan"} & set(said) and _used(turns, "tools") >= LOOKS:
                raise NoAnswer("no turn of only looking is left: hand in the remix")
        except NoAnswer as exc:
            return {**turn, "kind": "unreadable", "said": f"{exc}. Answer again, in the form asked for."}
        turn.update(decisions=said["decisions"], needs=said["needs"], content=said["content"], steps=said["steps"])
        looked = self.looks(said.get("tools") or [], next((t["score"] for t in reversed(turns) if t["kind"] == "score"), None))
        if self.order and ("plan" in said or {"score", "rehearse"} & set(said)):
            planned = _plan_of(turns)
            if "plan" in said:
                if isinstance(said["plan"], dict):
                    said["plan"] = answer_form.plan(said["plan"], working_order.OWN_LEAD)
                if wrong := working_order.check_plan(said["plan"], self.material):
                    return {**turn, "kind": "refused", "said": "The plan does not hold:\n" + "\n".join(f"- {x}" for x in wrong)}
                turn["plan"] = said["plan"]
            if not planned:                          # the plan comes before any sound: what stands beside it is not played
                if "plan" not in said:
                    return {**turn, "kind": "refused", "said": "- plan first: your first answer is the PLAN of the whole song"}
                beside = " What stood beside it was not played: hand it in now." if {"score", "rehearse"} & set(said) else ""
                return {**turn, "kind": "plan", "said": "Your plan holds." + beside + (f"\n\n{looked}" if looked else "")}
            if "plan" in said and not {"score", "rehearse"} & set(said):
                if _used(turns, "plan") >= PLANS:
                    return {**turn, "plan": None, "kind": "unreadable", "said": "the plan stands: hand in the remix"}
                return {**turn, "kind": "plan", "said": "Your new plan holds." + (f"\n\n{looked}" if looked else "")}
        if "rehearse" in said:
            played = [t for t in turns if t["kind"] == "score"]
            got = self.rehearse(said["rehearse"], played[-1]["score"] if played else self.base(), folder)
            return {**turn, "kind": "rehearsal", "said": "\n\n".join(x for x in (got, looked) if x)}
        if "score" not in said:
            if "tools" not in said:
                return {**turn, "kind": "unreadable", "said": "a plan is not asked for here: hand in a score, rehearse or look"}
            return {**turn, "kind": "tools", "said": looked}
        s = said["score"]
        if said["on_last"]:
            if (shown := _shown(turns)) is None and {"tracks", "sections"} <= set(s):    # whole after all: only the flag is wrong
                shown = {}
            if shown is None:
                return {**turn, "kind": "unreadable", "said": "there is no score to change yet: write the score whole." + (
                    f"\n\n{looked}" if looked else "")}
            s = varied(shown, s)
        elif said["on_base"]:
            base = self.base()
            if base is None and {"tracks", "sections"} <= set(s):         # whole after all: only the flag is wrong
                base = {}
            if base is None:
                return {**turn, "kind": "unreadable", "said": "there is no base score: ask the studio for a draft, or write the "
                                                              "score whole." + (f"\n\n{looked}" if looked else "")}
            s = varied(base, s)
        s, unread = _without_unknown(_as_asked(s, self.style), self.material)
        s, lacked = _with_whys(s, self.material)
        lacked = [*unread, *lacked]
        s, cured = self.repaired(s)
        told = "" if not cured else ("\n\nREPAIRED BY THE STUDIO already (a rule with one fixed cure; it stands in the score you "
                                     "change from, so ask nothing of it): " + "; ".join(cured))
        turn["score"] = s
        turn["looked"] = looked
        turn["unknown"] = knowledge.entries([i for d in said["decisions"] for i in d.get("entries") or []], limit=1000)[1]
        if same := next((t for t in turns if t["kind"] == "score" and s in (t["score"], t.get("his"))), None):      # played already
            turn.update(kind="score", score=same["score"], lines=same["lines"], desk=same.get("desk", ""),
                        reference=same.get("reference", ""), engineer=same.get("engineer", ""), same_as=same.get("same_as") or same["no"])
        else:
            refused = self.playable(s, strict=True)[0]
            if not refused and sum(bool(t.get("early")) for t in turns) < READ_BACKS and (found := self.early(s)):
                return {**turn, "kind": "refused", "early": True, "score": s,
                        "said": "BEFORE ANY RENDER, the score alone shows (fix these first):\n" + "\n".join(f"- {_told(x)}" for x in found) + told}
            fix = self.mend(s, DRAFT_ROUNDS) if not refused and self.lines_heard(s) else {}
            got, reference = None, ""
            if "score" in fix:                               # the checks are read on the mended file, never the one before
                got, reference, why = self.try_play(fix["score"], folder)
                if got is None:
                    fix["engineer"] += "\n" + why
                else:
                    turn.update(score=fix["score"], his=s)
            mended = got is not None
            if not mended:
                got, reference = self.play(s, folder, "mix", strict=True)
                if isinstance(got, str):
                    return {**turn, "kind": "refused", "said": got + told, "rules": got.startswith(RULES_SAID)}
            turn.update(kind="score", lines=got, desk=desk(json.loads((folder / "mix.report.json").read_text(encoding="utf-8"))),
                        engineer=fix.get("engineer", ""),
                        reference=(mended and fix.get("report")) or reference)
            if cut := self.cut(turn["score"], turn["lines"], folder):
                score, lines, said_cut, there = cut
                for name in ("mix.flac", "mix.report.json", "mix.credits.txt"):       # the turn's audio is what is kept
                    if (there / name).is_file():
                        shutil.copyfile(there / name, folder / name)
                turn.setdefault("his", turn["score"])
                turn.update(score=score, lines=lines, engineer="\n".join(x for x in (
                    turn["engineer"], "THE STUDIO cut old hits out of the takes itself, at no cost: " + "; ".join(said_cut)) if x))
        s = turn["score"]                            # what is kept: the engineer's where he mended it
        if cured:
            turn["lines"] = [*[x for x in turn["lines"] if x["name"] != "repaired"],
                             {"name": "repaired", "state": "unsure", "bar": None, "text": told.strip()}]
        if lacked:
            turn["lines"] = [*[x for x in turn["lines"] if x["name"] != "formal"],
                             {"name": "formal", "state": "unsure", "bar": None,
                              "text": "repaired by the studio; say it again with your next answer if it matters: " + "; ".join(lacked)}]
        written = self.write(s)
        _write(folder / "score.json", _json(written))                           # playable as it stands
        if self.order:                               # measured anew each time: his account grows while a score may not
            own = working_order.found(written, self.material, _steps_of([*turns, turn]))
            turn["lines"] = [x for x in turn["lines"] if x["name"] not in ("steps", "lyrics_kept")] + own
        faults = _count(turn, "fault")
        turn["done"] = turn["content"] and not faults
        turn["stands"] = bool(turn["content"] and faults and "same_as" in turn)
        return turn


def play_score(folder: str | Path, s: dict, out: str | Path, bars: tuple[int, int] | None = None) -> tuple[bool, str]:
    """A score somebody wrote, rendered and measured into ``out``; nobody is asked. ``(it was played, what to say)``."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    tools = studio()
    room = _Room(tools.load(folder), tools, None, out, None)
    found, _ = room.play(s, out, "mix", bars=bars)
    if isinstance(found, str):
        return False, f"the score cannot be played:\n{found}"
    _write(out / "score.json", _json(written_out(s, room.material)))
    return True, "\n\n".join(x for x in (findings(found), desk(json.loads((out / "mix.report.json").read_text(encoding="utf-8"))), f"Written to {out}.") if x)


def _original(room: _Room) -> str:
    """What the ears say about the original, asked once a run and kept; "" when there is nobody to ask."""
    kept = room.out / "heard_original.txt"
    if kept.is_file():
        return kept.read_text(encoding="utf-8")
    if not (getattr(room.hear, "meet", None) and room.affordable()):
        return ""
    def save(said) -> None:
        if not said.startswith("NOT HEARD"):
            _write(kept, said)
    try:
        return room.ears(lambda: room.hear.meet(room.material), save)
    except Exception as exc:  # noqa: BLE001 - he can plan without having heard it
        log.warning("the ears did not hear the original (%s)", type(exc).__name__)
        return ""


def _known(room: _Room) -> dict:
    """The original heard passage by passage before the plan (``taste.know``), asked once a run and kept; {} without ears."""
    kept = room.out / "know.json"
    if kept.is_file():
        return json.loads(kept.read_text(encoding="utf-8"))
    if not (getattr(room.hear, "know", None) and room.affordable()):
        return {}
    def save(got) -> None:
        if not str(got.get("text", "NOT HEARD")).startswith("NOT HEARD"):
            _write(kept, _json(got))
    try:
        return room.ears(lambda: room.hear.know(room.material), save)
    except Exception as exc:  # noqa: BLE001 - he can plan without it
        log.warning("the ears did not hear the original passage by passage (%s)", type(exc).__name__)
        return {}


def _affordable(ask: Ask, out: Path, before: str, question: str, left: float, usd_per_m: tuple[float, float]) -> bool:
    """Whether another call fits what is left. A door with ``afford`` answers for itself, by the worst the call can cost, and
    holds its output to that; one without is judged by the dearest call so far."""
    if afford := getattr(ask, "afford", None):
        return afford(before, question, left)
    guess = _dearest(out)
    if guess is None:
        guess = (brief.tokens(before + question) * usd_per_m[0] + OUTPUT_GUESS * usd_per_m[1]) / 1e6
    return guess <= left


def _delivery(out: Path, folder: str | Path, best: int | None, before: dict, apart: bool = False) -> dict:
    """What every remix is shown with (DJAI-700), made by ``delivery`` from the run's folder; not made again for the same
    best score. It is the run that makes it, not something the model has to remember."""
    if not best:
        return {"ok": False, "why": ["no score was played"]}
    if before.get("best") == best and (before.get("delivery") or {}).get("ok"):
        return before["delivery"]
    if not (delivery := brief.optional("delivery")):
        return {"ok": False, "why": ["the delivery (producer/delivery.py) is not in this studio"]}
    try:
        if apart:
            return _spawn({"stage": "delivery", "out": str(out), "folder": str(folder)})
        return delivery.make(out, Path(folder))
    except Exception as exc:  # noqa: BLE001 - the run and its remix are on disk whatever the delivery does
        _write(out / "delivery_error.txt", traceback.format_exc())
        return {"ok": False, "why": [f"{type(exc).__name__}: {exc}"]}


def make(task: str, folder: str | Path, out: str | Path, ask: Ask, hear: Callable | None = None, *, style: str = "any", turns: int = TURNS,
         cap_usd: float | None = None, model: str = "", usd_per_m: tuple[float, float] = USD_PER_M, studio: Studio | None = None,
         order: bool = True, told: dict[int, str] | None = None, apart: bool = False) -> dict:
    """See the module. ``model`` is only written down, so that a run is never carried on by another one. ``order``: the owner's
    working order (a plan of the whole song first, the fifty steps accounted for). ``told``: what the person has already said to
    the steps only they can answer (``working_order.QUESTIONS``). ``apart``: each heavy stage (render and checks, the engineer,
    the delivery) in a process of its own, so that none holds what another did."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    _same_run(out, {"task": task, "song": Path(folder).name, "style": style, "model": model}, {"folder": str(Path(folder).resolve())})
    if (why := surge_missing()) and any(hasattr(door, "spent") for door in (ask, hear) if door):     # before anything is paid
        raise RuntimeError(why)
    tools = studio or globals()["studio"]()
    material = tools.load(folder)
    room, done_turns = _Room(material, tools, hear, out, cap_usd, order, folder=Path(folder).resolve(), apart=apart), []
    room.style = style
    told = {int(n): str(said) for n, said in (told or {}).items() if str(said).strip()}
    if order:
        _write(out / "questions.md", working_order.questions_page(told))
        if told:
            task += "\nWHAT THE PERSON HAS SAID: " + "; ".join(f"step {n}: {said}" for n, said in sorted(told.items()))
    from ..booth import notes      # deferred: the booth is heavy

    if language := notes.read(folder).get("language"):          # said by hand; the words read carry their own letters
        object.__setattr__(material, "language", str(language))
        room.attrs["language"] = str(language)
    known = _known(room)
    for fact in ("family", "region"):                # what the ears agreed on, for the choice of style (``styles.song_facts``)
        if known.get(fact):
            object.__setattr__(material, fact, known[fact])
            room.attrs[fact] = known[fact]
    heard = "\n\n".join(x for x in (_original(room), known.get("text", "")) if x)
    before = brief.text(brief.blocks(task, material, style=style, protocol=protocol(order), heard=heard, order=order))
    _write(out / "brief.txt", before)
    while (out / "turns" / f"{len(done_turns) + 1:02d}" / "turn.json").is_file():
        done_turns.append(json.loads((out / "turns" / f"{len(done_turns) + 1:02d}" / "turn.json").read_text(encoding="utf-8")))

    def acted(answer: str, no: int, here: Path) -> None:
        short = _short_question(done_turns, turns) is not None         # what he was asked, which follows from the turns alone
        turn = room.turn(answer, done_turns, no, here)
        if short:
            turn["short"] = True
        if turn["kind"] == "refused":
            turn["code"] = _code()                   # by what it was refused
        _write(here / "turn.json", _json(turn))
        done_turns.append(json.loads(_json(turn)))          # exactly what a later run would read
        _keep_best(out, done_turns)

    # a refusal by older code is judged again, which is free, before he is told to mend what may no longer be wrong
    if done_turns and done_turns[-1]["kind"] == "refused" and done_turns[-1].get("code") != _code():
        no = len(done_turns)
        here, after = out / "turns" / f"{no:02d}", out / "turns" / f"{no + 1:02d}"
        if (here / "answer.txt").is_file() and not any((after / name).is_file() for name in ("answer.txt", "paid.json")):
            done_turns.pop()
            acted((here / "answer.txt").read_text(encoding="utf-8"), no, here)

    while True:
        stopped = _over(done_turns, turns)
        while not stopped:
            no = len(done_turns) + 1
            here = out / "turns" / f"{no:02d}"
            here.mkdir(parents=True, exist_ok=True)
            if (here / "paid.json").is_file():                  # paid for before the run stopped
                paid = json.loads((here / "paid.json").read_text(encoding="utf-8"))
                answer = paid["answer"]
                if paid["rows"] and not any(r.get("who") == "producer" and r.get("turn") == no for r in _ledger(out)):
                    _book(out, paid["rows"])
            elif (here / "answer.txt").is_file():
                answer = (here / "answer.txt").read_text(encoding="utf-8")
            else:
                question = _question(done_turns, turns, style, order)
                if cap_usd is not None and not _affordable(ask, out, before, question, cap_usd - spent(out), usd_per_m):
                    stopped = f"${max(cap_usd - spent(out), 0):.2f} of the cap of ${cap_usd:.2f} is left: not enough for another call"
                    break
                _write(here / "question.txt", question)
                answer = _billed(out, "producer", ask, lambda q=question: ask(before, q),
                                 lambda got, rows, at=here: _write(at / "paid.json", _json({"answer": got, "rows": rows})), turn=no)
                _write(here / "answer.txt", answer)
            acted(answer, no, here)
            stopped = _over(done_turns, turns)

        best = _best(done_turns)
        _keep_best(out, done_turns)
        final = room.finish(best, _steps_of([t for t in done_turns if t["no"] <= best["no"]])) if best else None
        chosen = final["lines"] if final and final["kept"] else best["lines"] if best else []
        faults = [x["name"] for x in _faults(chosen)]
        if not (faults and final) or any(t.get("sent_back") for t in done_turns):     # once a run he is sent back
            break
        last = done_turns[-1]
        last["sent_back"] = _send_back(best, final)
        _write(out / "turns" / f"{last['no']:02d}" / "turn.json", _json(last))
    if final and final["kept"]:
        _keep(out, out / "final" / "score.json", out / "final" / "mix.flac")
    taken = cured = None
    if faults:                                  # the last steps before giving up cost no thinking
        cured = room.cure(best.get("same_as") or best["no"], final["score"] if final and final["kept"] else best["score"],
                          _faults(chosen), _steps_of([t for t in done_turns if t["no"] <= best["no"]]))
        if cured and cured["kept"]:
            _keep(out, out / "cured" / cured["folder"] / "score.json", out / "cured" / cured["folder"] / "mix.flac")
            faults = []
    if faults:
        taken = room.take_away(best.get("same_as") or best["no"], final["score"] if final and final["kept"] else best["score"], _faults(chosen),
                               _steps_of([t for t in done_turns if t["no"] <= best["no"]]))
        if taken and taken["kept"]:
            _keep(out, out / "taken" / "score.json", out / "taken" / "mix.flac")
            faults = []
    if faults and done_turns and (found := "; ".join(x["said"] for x in (cured, taken) if x and x.get("said"))):
        done_turns[-1]["free_steps"] = "WHAT THE FREE LAST STEPS FOUND on your best score, at no cost: " + found
        _write(out / "turns" / f"{done_turns[-1]['no']:02d}" / "turn.json", _json(done_turns[-1]))
    file = out / "result.json"
    before_now = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}
    done = bool(done_turns and done_turns[-1].get("done"))
    if final and final["kept"]:                          # what is handed over is what is judged
        done = bool(done_turns[-1].get("content") or best.get("content")) and not any(x["state"] == "fault" for x in final["lines"])
    result = {"done": done, "best": best and best["no"], "stopped": stopped, "usd": spent(out)}
    if best:
        result["taste"] = dict(TASTE)
    if order:
        account = _steps_of([t for t in done_turns if best and t["no"] <= best["no"]])
        _write(out / "steps.md", working_order.page(account))
        asked = {n: words for n, (how, words) in account.items() if how == "ask" and n not in working_order.QUESTIONS}
        asked.update({n: question for n, (question, _) in working_order.QUESTIONS.items()
                      if n not in told and not (n == 50 and (faults or not best))})     # nothing delivered, nothing to hear
        result["ask"] = [list(x) for x in sorted(asked.items())]
    if taken and taken["kept"]:
        result["left_out"] = taken["out"]
    if cured and cured["kept"]:
        result["cured"] = cured["cured"]
    _write(file, _json(result))                      # the delivery reads it
    if faults:                                       # nothing with a fault is delivered
        result["faults"] = faults
        why = [f"no version is clean ({', '.join(faults)}): nothing is delivered; the work so far is {out / 'remix.flac'}",
               *map(_told, _faults(chosen)), *([cured["said"]] if cured else []), *([taken["said"]] if taken else [])]
        result.update(customer=NOT_MADE, delivery={"ok": False, "why": why})
    else:
        result["delivery"] = _delivery(out, folder, result["best"], before_now, apart)
    if best and result["delivery"].get("ok") and (out / "delivery").is_dir():       # whoever opens it reads that too
        _write(out / "delivery" / "TASTE.txt", f"taste: {TASTE['verdict']}\n{TASTE['why']}. Only the measured checks speak for "
                                               "this remix; a person has still to listen.\n")
    if result.get("left_out") and (out / "delivery").is_dir():
        _write(out / "delivery" / "LEFT_OUT.txt", f"Left out of the remix so that it passes the checks: {_left_out(result['left_out'])}\n")
    _write(file, _json(result))
    return {**result, "turns": done_turns}
