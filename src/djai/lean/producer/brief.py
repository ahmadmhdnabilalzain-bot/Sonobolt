"""What the producer reads (DJAI-683), in an order that suits prompt caching.

``blocks(task, material, ...) -> [(name, text)]`` is the part that stays the same at every turn of a run: first what is the
same for every song (who he is, how to think, what he may answer, the score, sounds, effects, devices, styles), then this
song, what was heard in it, how the styles fit it, an example score in the fitting style, and the task. ``text`` joins them; one cache mark at its end covers all of it.

``knowledge_text(...)`` gives the pool's entries of stage ``remix``: the many for planning are a block of the brief, cached
with it; a question adds only what bears on the findings of the last score and was not among them.

``sizes(blocks)`` states how large each block is. ``tokens`` is an estimate (characters / ``CHARS_A_TOKEN``, every non-Latin
character one token), not a tokenizer: the true count is what the model's door reports after a call.

A neighbour's part that is not in the checkout is said to be missing in its block; it is never made up.
"""
from __future__ import annotations

import importlib
import json
import re

from .. import knowledge
from ..booth import fx_registry
from . import score, sound_registry, working_order

PLANNING_ENTRIES, REVISING_ENTRIES = 60, 12
CHARS_A_TOKEN = 2.0          # measured on the first paid run (song 66): brief 2.04, questions 1.97 (much of it is JSON)
MOST_TOKENS = 170_000                               # of the cached part: over this, ``plan`` says so
FULL_STYLES, SHORT_STYLE = 2, 220                  # of the styles that fit the song best, whole; of each other, this much
POOL_STYLES = {"club": ("edm",), "afro_house": ("house", "afro house"), "reggaeton": ("moombahton",)}   # the pool's names, where they differ

WHO = """You are a senior music producer and remixer, the producer of this studio. You are given one song, already split into its parts,
and you make a new record out of it: a total remix. You write it as a score; the studio plays your score exactly, measures
the result. No listener judges it: what you hand in stands on your own reasons and the measured checks. You revise until you
would put your name to it.

THE OWNER'S RULES FOR A REMIX
- The song must still be recognised at once.
- The singer's voice stays, and whatever of the words suits your remix. You need not use all of them.
- The song's tune may stay whole or in part, on any instrument.
- The drums are all new: other kicks, snares, hats, everything. Never carry the old drums through.
- Bass, chords, arrangement and effects are yours to decide.
- More energy than the original.
- The style is your choice, unless the task names one; say why you chose it.

HOW YOUR WORK IS JUDGED
Measurements say whether something is wrong, not whether it is good; "unsure" and "not measured" are not passes. Nobody has
heard your score until a person does. Say what you are unsure of rather than claim it."""

THINK = """HOW TO THINK, in this order
1. Listen to the song's facts: tempo, key or maqam, tuning, where the voice is, which tune people would sing back, how dense the words are.
2. Choose the ONE idea of this remix: what the listener will remember. One sentence.
3. Then the style, the tempo (and how the song's tempo is taken: straight, half or double), and the form: sections with an energy each,
   a DJ's intro and outro, a build that earns its drop.
4. Then the sounds, then the parts: drums first, bass with the kick, harmony that fits the voice, the hook.
5. Then the details: fills, transitions, chops, moves, automation. Something changes at least every 8 bars.
6. The mix comes last: levels are balanced for you by role; change "level", "pan", sends and ducking only with a reason.
The voice is the most fragile thing you have: stretch and shift it little, give it room, and never let the new harmony fight it."""


def optional(name: str):
    """A neighbour's module, or None while it is not in the checkout."""
    try:
        return importlib.import_module(f"{__package__}.{name}")
    except ModuleNotFoundError as exc:
        if exc.name != f"{__package__}.{name}":
            raise
        return None


def _sounds() -> str:
    """Every ready sound; the long run of recorded one-shots grouped, where their module can (``sound`` gives one whole)."""
    hits = optional("sounds_hits")
    listed = sound_registry.manual()
    instruments = optional("sounds_instruments")
    return (hits.compact(listed) if hits else listed) + ("\n\n" + instruments.GUIDE if instruments else "")


def _hook_on_instrument(material) -> str:
    """The recorded instruments that could carry the sung hook (``instrument_fit.sung``), where the song's instrument has no
    figure of its own; "" otherwise. How the play is written is in the score's manual."""
    fit = optional("instrument_fit")
    if not hasattr(fit, "sung") or fit.facts(material) is not None:
        return ""
    got = fit.sung(material)
    rows = [f"- {c['sound']} (\"octave\": {c['octave']}{', values ' + json.dumps(c['values']) if c.get('values') else ''}): "
            f"{c['reason']}; allows {c['ornaments']}" for c in got["candidates"]]
    if not rows:
        return ""
    refused = "; ".join(f"{sound} ({why})" for sound, why in got["refused"])
    return "\n".join(["THE SUNG HOOK ON A REAL INSTRUMENT (the song's instrument has no figure of its own; you choose one, or "
                      "none)", *rows, *([f"Refused: {refused}"] if refused else [])])


def _setting(name: str, p) -> str:
    """A device's setting in a few characters: its range or choices, the usual value in brackets."""
    if hasattr(p, "low"):
        return f"{name} {p.low:g}..{p.high:g} ({p.default:g})"
    if hasattr(p, "options"):
        said = [o if isinstance(o, str) else json.dumps(o) for o in (*p.options, p.default)]
        return f"{name} {'|'.join(said[:-1])} ({said[-1]})"
    shape = re.search(r"\[.*\]", p.words)
    return f"{name} {shape.group(0)}, ..." if shape and "..." not in shape.group(0) else f"{name} {shape.group(0) if shape else ''}".strip()


def _devices(ranked: list[str]) -> str:
    """One line a device a ``strip`` may hold, and the usual chain of each role. Only once a score can ask for one (its
    manual names them then): telling him of them before would only mislead."""
    devices = optional("devices") if "devices" in (score.__doc__ or "") else None
    if not devices:
        return ""
    rows = ['THE DEVICES (in a "strip": [{"kind": ..., setting: value}]; a setting left out is at its usual value, in brackets)']
    rows += [f"- {kind} ({re.split(r'[:;.]', device.words)[0]}): "
             + ", ".join(_setting(name, p) for name, p in device.PARAMS.items() if name != "key")
             for kind, device in devices.KINDS.items() if kind not in devices.NOT_IN_A_STRIP]
    style = next((s for s in (*ranked, "house") if s in devices.STYLES), devices.STYLES[0])
    chains = {role: ">".join(d.kind for d in devices.preset(role, style).set["steps"]) for role in score.ROLES}
    rows.append(f"The usual chain of each role in {style}, what a track without \"strip\" gets: "
                + "; ".join(f"{role} {chain}" for role, chain in chains.items() if chain))
    return "\n".join(rows)


def _in_short(manual: str) -> str:
    """A style's manual in one line: its title, and how it begins to describe itself."""
    head = [x for x in manual.splitlines() if x and not x.startswith("VARIANTS")]
    return f"- {head[0]} - {head[1][:SHORT_STYLE] if len(head) > 1 else ''}"


def _styles(material, style: str) -> tuple[str, str, list[str]]:
    """``(the styles, how they fit this song, their names, best fit first)``."""
    styles = optional("styles")
    if not styles:
        return "THE STYLES\nnone is in the studio yet: choose from your own knowledge", "", []
    wanted = [style] if style != "any" else styles.names()
    found = [(name, how, why) for name, how, why in styles.fits(material) if name in wanted]
    full = [name for name, _, _ in found][:FULL_STYLES] or wanted
    manuals = "\n\n".join(styles.manual(name) for name in full)
    if short := [name for name in wanted if name not in full]:
        manuals += ('\n\nTHE OTHER STYLES, in short (the "style" tool gives one in full; take one of them only when you have read it)\n'
                    + "\n".join(_in_short(styles.manual(name)) for name in short))
    if hasattr(styles, "tool") and style == "any":
        manuals += ('\n\nThe "suits" tool names the three styles that suit this song and one that does not; choosing another than the '
                    'three needs a top-level "why" in the score.')
    fits = "\n".join(f"- {name}: {how:.2f} of 1: {why}" for name, how, why in found)
    return (manuals, "HOW THE STYLES FIT THIS SONG (a rule of thumb from tempo, feel and mode; not a probability, and you may differ)\n"
            + fits, [name for name, _, _ in found])


def _example(wanted: list[str]) -> str:
    """One finished score, to show the form: in the first of the ``wanted`` styles that has one, else in any."""
    examples = optional("examples")
    have = examples.names() if examples else []
    if not have:
        return ""
    name = next((n for n in wanted if n in have), have[0])
    said = examples.text(name)
    if not (read := getattr(examples, "example", None)):
        return said
    known = sound_registry.sounds()
    away = sorted({s for t in read(name).get("tracks", []) if (s := t.get("sound")) and not s.startswith("chop.")
                   and not (s in known and known[s].ready())})
    return said + (f"\nOf its sounds these are not on this machine, so take others from the list: {', '.join(away)}" if away else "")


def _score_manual() -> str:
    said = (score.__doc__ or "").strip()
    if getattr(optional("doubling"), "expand", None):      # offered only where it can be written out
        said += ("\n* A take of the song's instrument that lies under the drums in a drop: add \"double\": \"band\" to its "
                 "track (a recorded hook under the drums is better doubled than turned up far).")
    return said


def blocks(task: str, material, *, style: str = "any", protocol: str, heard: str = "", order: bool = False) -> list[tuple[str, str]]:
    """The cached part, block by block, in the order he reads it. ``heard``: what the ears said about the original. ``order``:
    the owner's working order (the rules for the whole song, the fifty steps, the song's lines by number)."""
    styles, fits, ranked = _styles(material, style)
    effects = fx_registry.manual()
    if effects:
        effects = ("ON A TRACK of yours an effect is {\"fx\": [{\"kind\": ..., \"at\": remix bar, \"beats\": how long, settings}]}; \"mix bar\" below "
                   "means remix bar.\n" + effects)
    rules, steps, lines = (working_order.RULES, working_order.block(), working_order.lines_block(material)) if order else ("", "", "")
    finished = working_order.FINISHED if order else ""
    out = [("who you are", WHO), ("how to think", THINK), ("the whole song first", rules), ("the finished record", finished), ("the fifty steps", steps), ("the answer", protocol), ("the score", _score_manual()),
           ("the sounds", _sounds()), ("the effects", effects), ("the devices", _devices(ranked)), ("the styles", styles),
           ("what the profession knows", knowledge_text(styles=() if style == "any" else (style,))),
           ("the song", "THE SONG\n" + material.text()), ("the lines of the song", lines), ("the hook on an instrument", _hook_on_instrument(material)), ("what was heard", heard), ("how the styles fit", fits),
           ("an example score", _example(ranked)),
           ("your task", f"YOUR TASK\n{task}" + (f"\nThe style is {style}." if style != "any" else ""))]
    return [(name, body) for name, body in out if body]


def text(found: list[tuple[str, str]]) -> str:
    return "\n\n".join(body for _, body in found)


def tokens(body: str) -> int:
    """An estimate: see the module."""
    other = sum(ord(c) > 0x24F for c in body)
    return round((len(body) - other) / CHARS_A_TOKEN) + other


def sizes(found: list[tuple[str, str]]) -> list[tuple[str, int, int]]:
    """``(block, characters, estimated tokens)``."""
    return [(name, len(body), tokens(body)) for name, body in found]


def _entries(symptoms, styles, named) -> list:
    """The pool's entries of stage ``remix`` in the order they are given: those he named before first, then those that share
    a symptom with what was found; after that the topics take turns (the remixer's decisions, the studio's craft), each by how
    its entries are known. An entry for one style is there only when no style is chosen yet or it is that one."""
    mine = {s for style in styles for s in (style, *POOL_STYLES.get(style, ()))}
    asked, kept = set(symptoms), set(named)
    found = [e for e in knowledge.pool() if "remix" in e.stages and (not e.styles or not mine or mine & set(e.styles))]
    found.sort(key=lambda e: (knowledge.BASES.index(e.basis), e.id))
    turn, counted = {}, {}
    for e in found:
        turn[e.id] = counted[e.topic] = counted.get(e.topic, -1) + 1
    found.sort(key=lambda e: (e.id not in kept, -len(asked & set(e.symptoms)), turn[e.id], e.topic))
    return found


def planned(style: str = "any") -> frozenset:
    """The ids of the entries the brief of a run in this style holds."""
    return frozenset(e.id for e in _entries((), () if style == "any" else (style,), ())[:PLANNING_ENTRIES])


def knowledge_text(*, symptoms=(), styles=(), revising: bool = False, named=(), given=frozenset()) -> str:
    """The entries of stage ``remix`` for this turn (see ``_entries``). ``given``: what he already holds from the brief; then
    only what bears on the findings is said, by its id where he has it, in full where he does not; "" when nothing does."""
    found = _entries(symptoms, styles, named)
    if given:
        asked, kept = set(symptoms), set(named)
        bearing = [e for e in found if asked & set(e.symptoms) or e.id in kept]
        had = [f"[{e.id}]" for e in bearing if e.id in given][:REVISING_ENTRIES]
        new = [e for e in bearing if e.id not in given][:REVISING_ENTRIES]
        out = ([f"Of the entries the brief gave you, these bear on it: {', '.join(had)}"] if had else []) + (
            [knowledge.brief(new).removeprefix(knowledge.FIRST_MIXES).lstrip()] if new else [])
        return "\n\n".join(["WHAT BEARS ON WHAT WAS FOUND", *out]) if out else ""
    found = found[:REVISING_ENTRIES if revising else PLANNING_ENTRIES]
    if not found:
        return "WHAT THE PROFESSION KNOWS\nThe pool holds no entry on remixing yet."
    out = ["WHAT BEARS ON WHAT WAS FOUND" if revising else "WHAT THE PROFESSION KNOWS ABOUT REMIXING",
           knowledge.brief(found).removeprefix(knowledge.FIRST_MIXES).lstrip()]
    if not revising and "remix" in knowledge.STEPS:
        out += ["WORKED EXAMPLES", knowledge.lessons(knowledge.all_examples("remix"))]
    return "\n\n".join(out)
