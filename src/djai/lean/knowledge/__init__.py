"""The knowledge pool: what a producer or DJ knows, one topic per file, looked up per judgement (DJAI-513).

``topics/<topic>.toml`` holds ``[[entry]]`` tables. ``look_up`` returns the entries that bear on a judgement and ``brief``
writes them as the text a reviewing agent is given. The entries inform a judgement; they do not make it: ``unless`` says
where an entry stops holding, and the song in hand decides (DJAI-512). Hard limits stay in ``file_check`` and ``grid_view``.

An entry:

* ``id``        unique, ``topic.short-name``
* ``stages``    where it bears: any of ``STAGES``
* ``symptoms``  what is heard or measured that makes it bear: any of ``SYMPTOMS``, or a check's name in ``CHECKS``
* ``when``      the situation; ``unless`` where it does not hold (may be empty)
* ``do``        what to do about it, in the engine's reach
* ``because``   why it sounds better
* ``listen_for``  how to hear that it is wrong, and that the fix worked
* ``basis``     one of ``BASES``: how the entry is known, strongest first. ``practice`` is a named DJ, teacher or engineer, ``vendor`` the
  page of a shop, a maker or an unnamed writer, ``judgement`` our own reasoning
* ``source``    a link, a DJAI number, or a document of this repository
* ``styles``    optional: any of ``STYLES``, for an entry that holds for those kinds of song only
* ``cases``     optional: what the owner accepted or rejected, without a title
* ``own``       optional: which part of the advice no source says and we add ourselves, so that nobody takes it for the source's word
* ``limit``     optional: what the owner's rules allow of a piece of craft here. ``Closed (DJAI-...)`` at its start: known, not to be used
* ``setting``   optional: ``live`` when it needs a crowd or a stage in front of the DJ, so that it says nothing about a finished mix

An entry is either a **house** rule (the owner's word) or **craft** (what the profession knows): ``Entry.kind``. ``look_up`` serves a
decision about a customer's mix, so craft that is closed or live stays out of it unless it is asked for: ``kind="craft"`` gives the
whole craft and no house rule (DJAI-544). ``catalogue`` lists every entry and marks those.

* a source that was only read as a search engine's extract, not opened, says ``(search extract)`` after the link; one that nobody
  could open says ``(not readable)``, and the entry is then our own judgement

Two things sit beside the entries. ``mentality`` is one short text on how a senior DJ thinks, read before every decision. A worked
example (``examples/<step>.toml``) is one situation with its options, the pick, what it turns on and what would change it;
``examples`` finds those whose ``fits`` hold for the measured facts, and ``for_situation`` opens the entries they rest on.

Limits: an entry is advice in words. Only ``owner`` entries were judged by his ear, on a phone speaker (DJAI-495)."""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, fields
from functools import cache
from pathlib import Path

FOLDER = Path(__file__).parent / "topics"
EXAMPLES = Path(__file__).parent / "examples"
MENTALITY = Path(__file__).parent / "mentality.md"
WAYS = Path(__file__).parent / "ways.md"
STAGES = ("set", "intro", "mix", "effects", "scratch", "mastering", "analysis", "genre", "remix")
PRODUCER = "remix"                     # the producer's stage and step: the DJ is not given what bears on a remix alone (``dj_pool``)
DJ_STAGES = tuple(s for s in STAGES if s != PRODUCER)
OPTIONAL = {"styles", "cases", "limit", "setting", "own"}
KINDS = ("craft", "house")
OWN_PAGE = "docs/KNOWLEDGE-SENIOR-20261227.md"       # where reasoning of our own is listed: no witness
FIRST_MIXES = ("The first mixes join every pair by the regular transition (DJAI-521). Craft below that joins songs another way, or adds "
               "an effect to a join, is known but not in use, except where the regular transition cannot be played: over 10 BPM apart, "
               "another metre or an untrusted grid (DJAI-304).")     # said once in ``brief`` instead of in every entry's ``limit``
BASES = ("owner", "measured", "standard", "practice", "vendor", "judgement")
SYMPTOMS = {
    "abrupt_change": "the sound world changes at once", "cut_phrase": "a melody, word or phrase is cut short",
    "phrase_out_of_step": "phrases start a bar or more off the count", "loop_obvious": "the repeat draws attention",
    "loop_seam": "the join of a loop is heard", "voice_sudden": "the voice enters without preparation",
    "voice_leak": "a voice is heard where none belongs", "too_full": "no room for another record on top",
    "too_empty": "thin, bare or lifeless", "energy_drop": "the energy falls where it should hold or lift",
    "uneven": "bars differ in level or weight", "off_beat": "hits off the grid, flams, drift",
    "muddy": "low mids pile up", "harsh": "sharp highs or upper mids", "bass_clash": "two basses, or bass out of balance",
    "key_clash": "harmonies rub", "stray_sound": "a sound that belongs to nothing", "dull": "nothing happens, no tension",
    "too_long": "too long before something happens", "effect_too_loud": "an effect covers the music",
    "effect_unmotivated": "an effect with no reason", "sounds_artificial": "sounds processed or machine-made",
    # of a whole set, read from the planned order before anything is rendered
    "set_flat": "the set does not climb, or goes nowhere", "set_fatigue": "one peak after another with no room between",
    "set_sameness": "neighbours too alike: singer, feel or the way they are joined",
    "wrong_neighbour": "two songs that do not belong side by side", "tempo_gap": "neighbours too far apart in tempo to blend",
    "weak_opening": "the first song does not open the set", "weak_ending": "the set stops instead of ending"}
STYLES = frozenset({
    "afro house", "afrobeats", "amapiano", "arabic", "bachata", "ballad", "club", "dabke", "dancehall", "disco", "drum and bass",
    "dubstep", "edm", "eighties", "funk", "hip hop", "house", "iraqi", "khaleeji", "latin",
    "maghrebi", "mahraganat", "merengue", "moombahton", "pop", "punjabi", "reggaeton", "rnb", "rock", "salsa",
    "seventies", "shaabi", "soul", "techno", "trap", "turkish"})
WIDER = {"arabic": ("khaleeji", "mahraganat", "shaabi", "dabke", "iraqi", "maghrebi"),
         "house": ("afro house",),
         "latin": ("salsa", "bachata", "merengue", "reggaeton")}     # what holds for the first holds for these
CHECKS = frozenset({
    "one_tempo", "beat_one", "switch_on_bar", "switch_timing", "intro_level", "intro_bass", "intro_steady", "intro_phrase",
    "intro_crop", "intro_end", "intro_gaps", "intro_vocal", "song_gaps", "ending", "clicks", "true_peak", "mono_bass",
    "loudness", "grid_drift", "grid_offset", "grid_switch", "instrumental_start"})


@dataclass(frozen=True)
class Entry:
    id: str
    stages: tuple[str, ...]
    symptoms: tuple[str, ...]
    when: str
    unless: str
    do: str
    because: str
    listen_for: str
    basis: str
    source: str
    styles: tuple[str, ...] = ()
    cases: tuple[str, ...] = ()
    limit: str = ""
    setting: str = ""
    own: str = ""

    @property
    def kind(self) -> str:
        return "house" if self.basis == "owner" else "craft"

    @property
    def witnesses(self) -> int:
        """How many independent sources stand behind it: sites, documents of this repository, or the owner's word. A page nobody
        could open, and the page where we write down our own reasoning, count for nothing."""
        sites = {h.removeprefix("www.") for h in re.findall(r"https?://([^/ ]+)", re.sub(r"\S+ \(not readable\)", "", self.source))}
        return len(sites) + len(set(re.findall(r"docs/[\w./-]+", self.source)) - {OWN_PAGE}) + ("DJAI-" in self.source)

    @property
    def closed(self) -> bool:
        return self.limit.startswith("Closed (DJAI-")

    @property
    def topic(self) -> str:
        return self.id.split(".", 1)[0]


def _entry(raw: dict, topic: str) -> Entry:
    """One checked entry; ``ValueError`` says which and why."""
    name = raw.get("id", "an entry without an id")
    known = {f.name for f in fields(Entry)}
    if wrong := set(raw) - known:
        raise ValueError(f"{topic}: {name}: unknown field {sorted(wrong)}")
    if missing := known - OPTIONAL - set(raw):
        raise ValueError(f"{topic}: {name}: missing {sorted(missing)}")
    entry = Entry(**{k: tuple(v) if isinstance(v, list) else v for k, v in raw.items()})
    if entry.topic != topic:
        raise ValueError(f"{topic}: {name}: the id must start with the topic")
    if empty := [k for k in known - OPTIONAL - {"unless"} if not getattr(entry, k)]:
        raise ValueError(f"{topic}: {name}: empty {sorted(empty)}")
    if bad := (set(entry.stages) - set(STAGES)) | (set(entry.symptoms) - set(SYMPTOMS) - CHECKS):
        raise ValueError(f"{topic}: {name}: unknown stage or symptom {sorted(bad)}")
    if bad := set(entry.styles) - STYLES:
        raise ValueError(f"{topic}: {name}: unknown style {sorted(bad)}")
    if entry.basis not in BASES:
        raise ValueError(f"{topic}: {name}: unknown basis {entry.basis!r}")
    if entry.setting not in ("", "live") or (entry.limit and entry.kind == "house"):
        raise ValueError(f"{topic}: {name}: setting is 'live' or left out, and only craft has a limit")
    return entry


def read_topic(path: Path) -> tuple[Entry, ...]:
    return tuple(_entry(raw, path.stem) for raw in tomllib.loads(path.read_text(encoding="utf-8")).get("entry", []))


@cache
def pool() -> tuple[Entry, ...]:
    """Every entry of every topic. ``ValueError`` for a broken file or an id used twice."""
    entries = tuple(e for path in sorted(FOLDER.glob("*.toml")) for e in read_topic(path))
    ids = [e.id for e in entries]
    if twice := sorted({i for i in ids if ids.count(i) > 1}):
        raise ValueError(f"ids used twice: {twice}")
    return entries


def dj_pool() -> tuple[Entry, ...]:
    """Every entry the DJ is given: all but those that bear on a remix alone, which are the producer's."""
    return tuple(e for e in pool() if set(e.stages) != {PRODUCER})


def _is_kind(entry: Entry, kind: str | None) -> bool:
    if kind is not None and kind not in KINDS:
        raise ValueError(f"unknown kind: {kind}")
    return kind is None or entry.kind == kind


def _advises(entry: Entry, stage: str, kind: str | None) -> bool:
    """Whether an entry is advice for ``stage``. Without a ``kind``, craft that is closed for the product or needs a crowd is left
    out, except where scratching itself is the question."""
    usable = kind is not None or stage == "scratch" or not (entry.closed or entry.setting)
    return stage in entry.stages and _is_kind(entry, kind) and usable


def look_up(stage: str, symptoms=(), limit: int = 12, *, styles=(), kind: str | None = None) -> list[Entry]:
    """The entries of ``stage`` that share a symptom, those that share most first, then by basis (the owner's word leads).
    Without symptoms: every entry of the stage, by basis. ``styles`` is what the song is known to be: an entry for one kind
    of song is given only when that kind is named, so advice for another genre never comes unasked. ``kind``: ``craft`` or
    ``house`` alone, closed and live craft included (``_advises``). An unknown name raises: a silent miss would read as no advice."""
    asked = {symptoms} if isinstance(symptoms, str) else set(symptoms)
    kinds = {styles} if isinstance(styles, str) else set(styles)
    unknown = ({stage} - set(STAGES)) | (asked - set(SYMPTOMS) - CHECKS) | (kinds - STYLES)
    if unknown:
        raise ValueError(f"unknown stage, symptom or style: {sorted(unknown)}")
    kinds |= {wide for wide, narrow in WIDER.items() if kinds & set(narrow)}
    found = [(len(asked & set(e.symptoms)), e) for e in pool()
             if _advises(e, stage, kind) and (not e.styles or kinds & set(e.styles))]
    found = [(n, e) for n, e in found if n or not asked]
    return [e for _, e in sorted(found, key=lambda x: (-x[0], BASES.index(x[1].basis), x[1].id))][:limit]


def _marks(e: Entry) -> str:
    marks = [f"only for: {', '.join(e.styles)}"] * bool(e.styles) + ["closed for our mixes"] * e.closed + ["needs a crowd or stage"] * bool(e.setting)
    return f" ({'; '.join(marks)})" if marks else ""


def catalogue(*stages: str, kind: str | None = None) -> str:
    """One line for every entry of ``stages`` (all stages when none is named), whatever its symptoms or style: what an agent
    reads first, so that no entry is out of its reach. It then names the ids that fit the song and opens them (``entries``).
    ``look_up`` cannot do this alone: its limit hides the entries that rank low for every symptom. What a customer's
    mix may not use is listed and marked."""
    if unknown := set(stages) - set(STAGES):
        raise ValueError(f"unknown stage: {sorted(unknown)}")
    return "\n".join(f"[{e.id}] {e.when}{_marks(e)}" for e in pool() if _is_kind(e, kind) and (not stages or set(stages) & set(e.stages)))


def entries(ids, limit: int = 12) -> tuple[list[Entry], list[str]]:
    """``(the entries named, the ids that do not exist)``, in the order asked, each once. An agent's list can hold an invented
    id: it is given back so that the decision can record it, and never raises."""
    known = {e.id: e for e in pool()}
    asked = list(dict.fromkeys(str(i) for i in ids))
    return [known[i] for i in asked if i in known][:limit], [i for i in asked if i not in known]


def brief(entries: list[Entry]) -> str:
    """The entries as text for a reviewing agent, each with how it is known, so that it can weigh and name them. When there is craft
    about joins among them, ``FIRST_MIXES`` stands in front."""
    joins = any(e.kind == "craft" and {"mix", "effects"} & set(e.stages) for e in entries)
    return (FIRST_MIXES + "\n\n") * joins + "\n\n".join(
        f"[{e.id}] ({e.basis}{', one source' * (e.kind == 'craft' and e.witnesses == 1)}; {e.source})\nWhen: {e.when}" + (f"\nUnless: {e.unless}" if e.unless else "")
        + f"\nDo: {e.do}\nBecause: {e.because}\nListen for: {e.listen_for}" + (f"\nOur own, not the source's: {e.own}" if e.own else "")
        + (f"\nHouse limit: {e.limit}" if e.limit else "")
        + "".join(f"\nCase: {c}" for c in e.cases) for e in entries)


def review_brief(entries: list[Entry]) -> str:
    """The entries as the reviewer gets them (DJAI-527): what to listen for and what the owner accepted or rejected, without
    ``do``, so that he judges what is heard and does not check whether advice was followed."""
    return "\n\n".join(
        f"[{e.id}] ({e.basis})\nWhen: {e.when}" + (f"\nNo fault when: {e.unless}" if e.unless else "")
        + f"\nListen for: {e.listen_for}" + (f"\nOur own, not the source's: {e.own}" if e.own else "")
        + (f"\nHouse limit: {e.limit}" if e.limit else "")
        + "".join(f"\nCase: {c}" for c in e.cases) for e in entries)


# --------------------------------------------------------------------------- how he thinks, and worked examples
STEPS = ("set", "mix", "intro", "showcase", "remix")     # showcase: closed for our mixes; remix: the producer's
DJ_STEPS = tuple(s for s in STEPS if s != PRODUCER)


@dataclass(frozen=True)
class Example:
    """One situation a professional has met, as a decision. ``fits``: fact to what it must be: ``[low, high]`` for a number (or several
    such ranges), a list of words of which one must be there, or true/false. ``options`` and ``pick`` use the engine's own names."""
    id: str
    fits: dict
    situation: str
    options: tuple[str, ...]
    pick: str
    because: str
    turns_on: str
    changes_if: str
    entries: tuple[str, ...]
    basis: str
    source: str


def mentality() -> str:
    """How a senior DJ thinks, short enough to be read before every decision."""
    return MENTALITY.read_text(encoding="utf-8").strip()


def ways() -> str:
    """The recipes for crossing from one given song to the next where they do not fit (DJAI-656): two for every gap."""
    return WAYS.read_text(encoding="utf-8").strip()


@cache
def _examples(step: str) -> tuple[Example, ...]:
    known = {f.name for f in fields(Example)}
    found = []
    for raw in tomllib.loads((EXAMPLES / f"{step}.toml").read_text(encoding="utf-8")).get("example", []):
        name = raw.get("id", "an example without an id")
        if set(raw) != known or not all(raw.values()):
            raise ValueError(f"{step}: {name}: missing, empty or unknown field {sorted(set(raw) ^ known)}")
        if raw["basis"] not in BASES or raw["pick"] not in raw["options"]:
            raise ValueError(f"{step}: {name}: unknown basis, or the pick is not among the options")
        found.append(Example(**{k: tuple(v) if isinstance(v, list) else v for k, v in raw.items()}))
    return tuple(found)


def all_examples(step: str) -> list[Example]:
    """Every worked example of ``step``, for an agent that reads the whole pool."""
    if step not in STEPS:
        raise ValueError(f"unknown step: {step}")
    return list(_examples(step))


def _holds(want, value) -> bool:
    if isinstance(want, bool):
        return bool(value) is want
    if isinstance(want[0], list):                                  # several ranges, one of which must hold
        return any(_holds(w, value) for w in want)
    if all(isinstance(w, (int, float)) for w in want):
        return isinstance(value, (int, float)) and want[0] <= value <= want[1]
    values = {value} if isinstance(value, str) else set(value)
    return bool(values & set(want))


def examples(step: str, facts: dict, limit: int = 3) -> list[Example]:
    """The worked examples of ``step`` whose every condition holds for ``facts``, the most specific first. A fact that is not
    known (absent or None) never counts as fulfilled, so an example is not offered on a guess."""
    if step not in STEPS:
        raise ValueError(f"unknown step: {step}")
    found = [e for e in _examples(step)
             if all(facts.get(k) is not None and _holds(want, facts[k]) for k, want in e.fits.items())]
    return sorted(found, key=lambda e: (-len(e.fits), BASES.index(e.basis), e.id))[:limit]


def lessons(found: list[Example]) -> str:
    """Worked examples as text for the deciding agent."""
    return "\n\n".join(
        f"[{e.id}] ({e.basis}; {e.source})\nSituation: {e.situation}\nCould play: {'; '.join(e.options)}\nPick: {e.pick}\n"
        f"Because: {e.because}\nIt turns on: {e.turns_on}\nAnother pick if: {e.changes_if}\nRests on: {', '.join(e.entries)}"
        for e in found)


def for_situation(step: str, facts: dict, symptoms=(), *, styles=(), limit: int = 12) -> tuple[list[Example], list[Entry]]:
    """``(worked examples, entries)`` for the situation in hand: first the entries the matching examples rest on, then what
    ``look_up`` finds for the symptoms. With no symptoms, the examples' entries alone."""
    found = examples(step, facts)
    opened = {e.id: e for e in entries([i for x in found for i in x.entries], limit)[0]}
    for e in look_up(step, symptoms, limit, styles=styles) if symptoms and step in STAGES else ():
        opened.setdefault(e.id, e)
    return found, list(opened.values())[:limit]
