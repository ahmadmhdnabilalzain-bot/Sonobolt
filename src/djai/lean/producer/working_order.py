"""The owner's working order for a remix (DJAI-699 and his notes on the first trial): a plan of the whole song before any
sound is chosen, and an account of each of his fifty steps. The loop (``agent``) holds him to it; ``brief`` shows it.

**The steps** are read from ``docs/PRODUCER-FIFTY-STEPS.md``, the one list there is: whoever maps a step to a tool or a check
writes it there and it shows on the step's line. A cell left empty shows as "not mapped".

**The plan** (``PLAN_FORM``) names what the song is known by, its own instrument tune, the best two-bar voice loop, where each
distinct lyric line goes or why it is left out, and three or more instruments to try as the lead. ``check_plan`` measures what
can be measured of it. ``lines_kept`` measures the same share of lines again in the score itself, by what its voice takes.

Limits: the lines are read from the song's transcribed words and grouped by likeness of spelling, so a misheard line can be
counted twice. Whether the lead instrument fits is not measured; here only that three real ones were named.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from pathlib import Path

from . import sound_registry

TABLE = Path(__file__).resolve().parents[4] / "docs" / "PRODUCER-FIFTY-STEPS.md"
KEEP = 0.7                       # of the song's distinct lyric lines, at the least (the owner's word)
SAME_LINE = 0.75                 # two lines this alike (difflib) are the same words coming back, as ``material`` takes it
HEARD = 0.5                      # of a line must be inside a take for the line to count as kept
LEADS = 3
VOICE_PARTS = ("voice", "lead", "backing")
HOWS = ("did", "out", "ask")

RULES = """THE WHOLE SONG FIRST. These hold before any sound is chosen.
- Your first answer is a PLAN of the whole song. Know it whole, and what comes later, before the first cut: what it is known by;
  its own instrument tune (where nobody sings); its best two-bar voice loop; the form; where every lyric line goes, and which you
  leave out and why. Keep at least 70 % of the song's singing (by sung time; a line that comes back counts once).
- The drop's tune, in this order: the song's own recorded hook as it is; that recording with one fitting real instrument at
  least 6 dB under it; a loop of the singer; a new instrument alone only when it is plainly preferred. Never the whole sung line
  copied onto a synth.
- Build into the drop from loops of the best part of the singing: the loop whole, then half, quarter, eighth, then one silent
  beat.
- Each build-up is 8 bars or more and never dry: effects that grow toward the drop. The two builds differ, and so do the two
  drops.
- Every section with a beat or the singer has bass.
- A new instrument belongs to the song's family and region. Rehearse at least three candidates in the full mix (as ways) and
  choose by your own reasons and the measured checks. When none clearly fits, stay with the song's own recording and the
  voice loop.
- Somewhere an instrument carries the song's own hook or the sung line; the drop's tune is still never the whole sung line
  copied onto a synth.
- When loudness and the hits disagree, give up loudness, not the hits.
- Work in this order: read the song, hear it, choose the style and the rhythms, plan the voice,
  choose the kick and the bass together, then the tune, the builds, the borders between the sections ("section_turns"), the mix, the checks,
  revise.
- Nothing that sounds stuck on. You have to make it work with nobody there to judge: when in doubt, stay with the song."""

FINISHED = """THE FINISHED RECORD (measured on the file you hand over)
- In the drop: peak over average 9 dB or more, and attack 5 dB or more. Aim at -9 LUFS in the loudest 8 bars;
  under -11 is a warning.
- The bass is out, at least 5 dB down, before every drop; the drop is at least 3 dB over its build; the second build is
  clearly unlike the first. Missing any of these is a fault, not a remark.
- The singer in the drops: the first may be sung straight. In a second drop, common in released remixes:
  6 to 7 bars without the voice and then one hook line. That is an example, not law."""

PLAN_FORM = """THE PLAN (your first answer; it costs no score), also in place of what follows when you change your mind:
{"plan": {"known_by": "...", "idea": "...",
          "tune": [41, 53],            # song bars of the song's own instrument tune, "to" not included; null when it has none
          "loop": [75, 77],            # the best voice loop: two song bars in which somebody sings
          "form": "...",               # which whole-song form ("form" tool) or arrangement of the style, and what you change
          "builds": ["...", "..."],    # the first build-up and the second ("build_up" kinds), and they differ
          "bass": "...",               # what plays the bass in every section with a beat or the singer
          "lines": [[1, 9], [2, "out: why"]],   # EVERY line of the song by its number: the remix bar it goes to, or why not
          "lead": ["own", "sound", "sound"],    # candidates for the drop's tune: "own" (the song's recorded hook) first when
          "lead_why": "..."}}                   # "tune" is given, then instruments from the sounds; three at least
THE STEPS: every score says for each of the fifty what you did: "steps": [[number, "did" | "out" | "ask", "a few words"]].
"did": what you did. "out": you left it out, and why. "ask": a person must decide or do it. The first time all fifty; on a
later score only the lines that changed. The run itself puts the questions of steps 1, 4 and 50 to the person."""

OWN_LEAD = "own"                 # in a plan's "lead": the song's own recording of its hook
# the steps only a person can answer -> (the question, in plain words; why the run goes on without the answer)
QUESTIONS = {
    1: ("Whose permission does this remix rest on: official stems, a contest's rules, or a bootleg or DJ edit that will not be sold?",
        "The run goes on: it publishes and sends out nothing."),
    4: ("Where do the source files come from: official stems, a bought download, or something else?",
        "The run goes on with the parts it was given."),
    50: ("No person has heard this remix: listen to it on what you will play it on (headphones, a car, a phone, a club) "
         "before you use it.",
         "The run does not wait: mono, the phone band, loudness and true peak are measured; hearing it is for whoever "
         "receives it."),
}


def questions_page(told: dict) -> str:
    """What the person is asked, once, leaving out what they have already said."""
    rows = [f"- step {n}: {asked} {why}" for n, (asked, why) in QUESTIONS.items() if n not in told]
    return "# What only a person can say\n\n" + "\n".join(rows) + "\n"


@dataclass(frozen=True)
class Step:
    number: int
    section: str
    name: str
    words: str
    knowledge: str
    tool: str
    check: str
    state: str


def steps() -> list[Step]:
    """The table's rows, in order; [] where the page is not there."""
    if not TABLE.is_file():
        return []
    out, section = [], ""
    for line in TABLE.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) == 7 and cells[0].isdigit():
            out.append(Step(int(cells[0]), section, *cells[1:]))
    return out


def block() -> str:
    """The steps as he reads them: one short line each; ``row`` gives one whole."""
    out, section = [], None
    for s in steps():
        if s.section != section:
            section = s.section
            out.append(section)
        out.append(f"{s.number}. {s.name} [{re.split(r'[;:(]', s.state)[0].strip() or 'not checked'}]")
    if not out:
        return ""
    return ('THE FIFTY STEPS, your working order. In brackets: how far our code does the step today; where it is not "works", look '
            'to it yourself. Ask the "step" tool by number for the whole words, the tool and the check.\n' + "\n".join(out))


def row(number: int) -> str:
    s = next((s for s in steps() if s.number == number), None)
    if s is None:
        raise ValueError(f"there is no step {number!r}")
    return (f"step {s.number}, {s.section}: {s.name}. {s.words}\nknowledge: {s.knowledge or 'not mapped'}; tool: {s.tool or 'not mapped'}; "
            f"check: {s.check or 'not mapped'}; state: {s.state or 'nobody has checked it'}")


def _plain(text: str) -> str:
    return re.sub(r"[\W_]+", " ", text.lower()).strip()


def lines(material) -> list[dict]:
    """The distinct lyric lines in the order first sung: ``{"no", "text", "places": [[song bar, song bar], ...]}``."""
    out: list[dict] = []
    for a, b in getattr(material, "phrases", []) or []:
        said = " ".join(w["word"] for w in material.words if a - 0.125 <= w["from"] < b)
        if not _plain(said):
            continue
        same = next((x for x in out if difflib.SequenceMatcher(None, _plain(x["text"]), _plain(said)).ratio() >= SAME_LINE), None)
        if same:
            same["places"].append([a, b])
        else:
            out.append({"no": len(out) + 1, "text": said, "places": [[a, b]]})
    return out


def lines_block(material) -> str:
    found = lines(material)
    if not found:
        return ""
    return ("THE LINES OF THE SONG (distinct, as transcribed; song bars where each is sung)\n" + "\n".join(
        f"{x['no']}. \"{x['text']}\" at {', '.join(f'{a:g}' for a, _ in x['places'])}" for x in found))


def _number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _span(x, last: float) -> bool:
    return isinstance(x, list) and len(x) == 2 and all(_number(v) for v in x) and 1 <= x[0] < x[1] <= last


def check_plan(plan, material) -> list[str]:
    """What is wrong with a plan, in words; [] when it holds."""
    if not isinstance(plan, dict):
        return ['"plan" is an object']
    out = [f'"{key}" is missing' for key in ("known_by", "idea", "form", "bass", "lead_why") if not str(plan.get(key) or "").strip()]
    builds = plan.get("builds")
    if not (isinstance(builds, list) and len(builds) == 2 and all(_plain(str(b)) for b in builds)):
        out.append('"builds" is two build-ups in words: the first and the second')
    elif _plain(str(builds[0])) == _plain(str(builds[1])):
        out.append('the two "builds" must differ')
    last, sung = material.bars + 1, getattr(material, "phrases", []) or []
    if plan.get("tune") is not None and not _span(plan.get("tune"), last):
        out.append(f'"tune" is [song bar, song bar after the last] within 1 to {last}, or null')
    loop = plan.get("loop")
    if sung:
        if not (_span(loop, last) and abs(loop[1] - loop[0] - 2) < 1e-6):
            out.append('"loop" is two bars of the song: [song bar, that bar + 2]')
        elif not any(min(b, loop[1]) - max(a, loop[0]) > 0.5 for a, b in sung):
            out.append(f'"loop" {loop}: nobody sings there')
    said = {}
    for entry in plan.get("lines") if isinstance(plan.get("lines"), list) else []:
        if isinstance(entry, list) and len(entry) == 2:
            said[entry[0]] = entry[1]
    if found := lines(material):
        if missing := [x["no"] for x in found if x["no"] not in said]:
            out.append(f'"lines" does not say line {", ".join(map(str, missing))}: every line goes somewhere or is left out with a reason')
        else:
            placed = [x for x in found if _number(said[x["no"]])]
            share = share_kept(material, [list(p) for x in placed for p in x["places"]])
            if share is not None and share < KEEP:
                out.append(f"the lines you place hold {share:.0%} of the song's singing: 70 % is the least")
            elif share is None and len(placed) < KEEP * len(found):
                out.append(f"{len(placed)} of {len(found)} distinct lines are kept: 70 % is the least")
    lead = [str(n) for n in plan["lead"]] if isinstance(plan.get("lead"), list) else []
    known = sound_registry.sounds()
    if wrong := [n for n in lead if n != OWN_LEAD and not (n in known and known[n].ready() and known[n].kind == "notes")]:
        out.append(f'"lead": no instrument {", ".join(map(repr, wrong))} among the sounds')
    elif plan.get("tune") is not None and lead[:1] != [OWN_LEAD]:
        out.append(f'"lead" begins with "{OWN_LEAD}": the song has its own hook, and its own recording is tried first')
    elif plan.get("tune") is None and OWN_LEAD in lead:
        out.append(f'"lead" has "{OWN_LEAD}" but "tune" is null')
    elif len(set(lead)) < LEADS:
        out.append('"lead" names at least three different candidates to try')
    return out


def _sung_in(score: dict) -> list[tuple[float, float]]:
    """Song bars of the voice that a score takes: its voice takes, and the voice chops its tracks play."""
    tracks = [t for t in score.get("tracks") or [] if isinstance(t, dict)]
    out = [(p["take"][0], p["take"][1]) for t in tracks if t.get("part") in VOICE_PARTS for p in t.get("play") or [] if "take" in p]
    played = {t.get("sound") for t in tracks}
    out += [(c["from"], c["from"] + c["beats"] / 4) for name, c in (score.get("chops") or {}).items()
            if c.get("part") in VOICE_PARTS and f"chop.{name}" in played]
    return out


def share_kept(material, ranges: list) -> float | None:
    """How much of the song's singing the song bars ``ranges`` play, by the one count the forms and the style's check use
    (``forms.kept_share``); None where that cannot be read, and then the lines are counted."""
    try:
        from . import forms      # deferred: it reads much of the studio
    except ImportError:
        return None
    return kept(material, ranges) if (kept := getattr(forms, "kept_share", None)) else None


def _voice_takes(score: dict) -> list:
    return [list(p["take"]) for t in score.get("tracks") or [] if isinstance(t, dict) and t.get("part") in VOICE_PARTS
            for p in t.get("play") or [] if "take" in p]


def kept_enough(score: dict, material) -> bool:
    """Whether a score keeps enough of the song's singing: a check that needs no render."""
    missing, many = lines_kept(score, material)
    if not many:
        return True
    share = share_kept(material, _voice_takes(score))
    return share >= KEEP if share is not None else many - len(missing) >= KEEP * many


def lines_kept(score: dict, material) -> tuple[list[int], int]:
    """``(the numbers of the lines the score leaves unheard, how many distinct lines there are)``."""
    takes, found = _sung_in(score), lines(material)

    def heard(a: float, b: float) -> bool:
        return sum(max(0.0, min(b, y) - max(a, x)) for x, y in takes) >= HEARD * (b - a)

    return [x["no"] for x in found if not any(heard(a, b) for a, b in x["places"])], len(found)


def account(given) -> dict[int, tuple[str, str]]:
    """``{step: (how, words)}`` from the ``steps`` of an answer; what is out of form is left out, and so stays owed."""
    out = {}
    for entry in given if isinstance(given, list) else []:
        if (isinstance(entry, list) and len(entry) == 3 and isinstance(entry[0], int) and 1 <= entry[0] <= 50
                and entry[1] in HOWS and str(entry[2]).strip()):
            out[entry[0]] = (entry[1], str(entry[2]).strip())
    return out


def found(score: dict, material, said: dict) -> list[dict]:
    """The two lines the loop itself measures on a score: the steps accounted for, and the lyric lines heard."""
    def line(name, ok, text):
        return {"name": name, "state": "ok" if ok else "fault", "bar": None, "text": text}

    owed = [s.number for s in steps() if s.number not in said]
    out = [{"name": "steps", "state": "unsure" if owed else "ok", "bar": None,     # a formal field costs no turn of its own
            "text": f"steps {', '.join(map(str, owed))} are not accounted for: say did, out or ask for each with your next answer"
            if owed else "every step is accounted for"}]
    missing, many = lines_kept(score, material)
    if many:
        share = share_kept(material, _voice_takes(score))
        heard = f"{many - len(missing)} of {many} distinct lines are" if share is None else f"{share:.0%} of the song's singing is"
        out.append(line("lyrics_kept", kept_enough(score, material), f"{heard} heard in the voice's takes"
                        + (f" (not heard: line {', '.join(map(str, missing))})" if missing else "") + "; 70 % is the least"))
    return out


def page(said: dict) -> str:
    """The account of the fifty steps as a page for a person."""
    rows = [f"| {s.number} | {s.name} | {said.get(s.number, ('not said', ''))[0]} | {said.get(s.number, ('', ''))[1]} |" for s in steps()]
    return "# The fifty steps, as the producer accounts for them\n\n| Step | What | | Words |\n|---|---|---|---|\n" + "\n".join(rows) + "\n"
