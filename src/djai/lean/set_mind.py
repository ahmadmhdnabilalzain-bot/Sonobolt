"""The DJ's part in ordering a set (DJAI-526, ``docs/DJ-BRAIN.md`` "the DJ orders the set").

The solver (``setplan``) orders the songs from costs. Here a model reads what was measured of every song, the solver's
order with its reasons and the knowledge pool, and may choose another order. The solver's limits stay above it:
``allowed`` is code, and the model only chooses among orders that pass.

1. ``facts`` reads one flat record per song from saved analysis; ``symptoms`` names what is wrong with an order.
2. ``candidates``: the solver's order, the best one without its worst pair, the solver's with two equal singers parted,
   and one the model proposes.
3. ``think`` asks twice about the choice, the labels reversed the second time. Another order than the solver's plays
   only when both answers name it.

Anything else (no answer, no permission to send, bad JSON, two answers that differ) keeps the solver's order, with the
reason. At most ``MAX_REQUESTS`` requests a set. No title or artist name is put in a question.

The model's sentence on a pair is written down, never weighed: only the label it picks chooses an order. With the
sentence it names the facts it relies on; code keeps the names that were sent for one of the two songs, and a sentence
left with none is marked ``NOT_BACKED``. That shows a fact was named, not that the sentence is true.

Limits: implemented and tested with made-up songs. No order has been heard. The symptom thresholds are first guesses,
and two answers to the same facts from one model are not two independent opinions.
"""
from __future__ import annotations

import hashlib
import json
import logging
import random
import re
from collections.abc import Callable
from pathlib import Path

import numpy as np

from . import ear_audit, knowledge, setplan
from .reason import setlogic

log = logging.getLogger(__name__)

Ask = Callable[[str, Callable[[dict], dict]], tuple[dict, int]]

SHAPES = ("build", "descend")          # the customer's two directions; the other shapes are not put to the DJ
JOBS = ("opening", "build", "breather", "peak", "last")
STYLE_OF_FAMILY = {"hip_hop": "hip hop", "dnb": "drum and bass"}     # ``genre`` families whose pool name differs
MAX_REQUESTS = 3                       # one proposal, then the choice asked in both label orders
MAX_CANDIDATES = 4
NOT_BACKED = "not backed by a fact"
UNKNOWN = "unknown"                    # what a question shows for a value that was not measured
NAMED_LIMIT = 12                       # entries opened because the model named them
LOOKUP_LIMIT = 6                       # entries opened for the symptoms
TIMEOUT_S = 360                        # a question in words with some 20 entries passed 150 s (groove_build, 27 Dec 2026)
LABEL_SEED = 526                       # the labels are drawn from a fixed seed: the same set gets the same question
VERSE_BARS = 8
VERSE_DROP_DB = -6.0                   # first guess: the next verse this far under its own chorus lets the floor down
FLAT_RHO = 0.5                         # first guess: an energy trend weaker than this does not read as a climb
FLAT_MIN_SONGS = 5                     # first guess: fewer songs make no trend
FATIGUE_RUN = 3                        # first guess: this many top songs in a row with more to come
RHO_SLACK = 0.2                        # first guess: how much of the solver's energy trend another order may give up


class NotAnswered(RuntimeError):
    """The model gave no usable answer. ``requests``: how many were sent."""

    def __init__(self, reason: str, requests: int = 0):
        super().__init__(reason)
        self.requests = requests


def _json(data: dict) -> dict:
    """The JSON object in a chat answer."""
    return json.loads(re.search(r"\{.*\}", data["choices"][0]["message"]["content"], re.S).group(0))


def ask_model(prompt: str, read: Callable[[dict], dict]) -> tuple[dict, int]:
    """``(answer, requests)``: one question in words. ``ear_audit.ask_gemini`` decides whether anything may be sent."""
    allowed_, reason = ear_audit.sending_allowed()
    if not allowed_:
        raise NotAnswered(reason)
    try:
        answer, usage = ear_audit.ask_gemini(ear_audit.MODEL, None, prompt, tries=1, read=read, timeout_s=TIMEOUT_S)
    except ear_audit.EarUnavailable as exc:
        raise NotAnswered(str(exc), int(exc.usage.get("attempts") or 0)) from exc
    return answer, int(usage.get("attempts") or 1)


# ---------------------------------------------------------------- facts

def _read(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _try(read: Callable):
    """``read()``, or None: a value that cannot be read is never guessed and never stops the set."""
    try:
        return read()
    except Exception as exc:     # noqa: BLE001 - one missing fact costs nothing else
        log.debug("fact not read: %s", type(exc).__name__)
        return None


def _singer(record: dict, track_dir: Path) -> str | None:
    """A short hash of the artist tag, so that equal singers can be seen and no name is kept."""
    path = setplan.en.resolve_path(record["source"]["path"], track_dir.parent.parent)
    name = setplan._artist(path)
    return hashlib.sha256(name.strip().lower().encode()).hexdigest()[:8] if name and name.strip() else None


def _language(record: dict) -> str | None:
    code = str((record.get("lyrics") or {}).get("language") or "").lower()
    return code if re.fullmatch(r"[a-z]{2,3}", code) else None


def _style(track_dir: Path) -> str | None:
    from .genre import detect_track      # deferred: genre reads the stems and pulls the audio stack
    family = detect_track(track_dir, use_tags=False)["family"]
    name = STYLE_OF_FAMILY.get(family, family)
    return name if name in knowledge.STYLES else None


def _power_db(per_beat_db: dict) -> np.ndarray:
    """The level of the song per beat: the stems summed as power (``mix`` is left out, it is the same sound again)."""
    stems = [np.asarray(v, float) for k, v in per_beat_db.items() if k != "mix"]
    return 10.0 * np.log10(sum(10.0 ** (s / 10.0) for s in stems) + 1e-12)


def _bar_levels(features: dict, first: int, last: int, level: np.ndarray) -> float:
    beat0 = features["downbeat_index"]
    first, last = max(first, 0), min(last, int(features["nbars"]))
    a, b = int(beat0[first]), int(beat0[last]) if last < len(beat0) else len(level)
    if b <= a:
        raise ValueError("no beats in these bars")
    return float(10.0 * np.log10(np.mean(10.0 ** (level[a:b] / 10.0))))


def _sections(structure: dict) -> tuple[int, dict]:
    """``(first bar of verse 1, chorus 2)``."""
    from .djedit import chorus_two       # deferred: djedit loads the intro audio code
    choruses = sorted(structure["choruses"], key=lambda c: c["start_bar"])
    return int(structure["verse1"]["start_bar"]), chorus_two(structure["verse1"], choruses)[0]


def _verse_db(structure: dict, features: dict) -> float:
    verse, chorus = _sections(structure)
    level = _power_db(features["beat_db"])
    end = int(chorus["end_bar"])
    return round(_bar_levels(features, verse, verse + VERSE_BARS, level)
                 - _bar_levels(features, end - VERSE_BARS, end, level), 1)


def _opens_beatless(structure: dict, features: dict) -> bool:
    """No drums in the first bars of verse 1: they sit ``genre.QUIET_BAR_DB`` under the drums' loud bars."""
    from .genre import QUIET_BAR_DB      # deferred: as ``_style``
    verse = int((structure.get("verse1") or {}).get("start_bar", 0))
    drums = np.asarray(features["beat_db"]["drums"], float)
    return bool(_bar_levels(features, verse, verse + VERSE_BARS, drums) - np.percentile(drums, 95) <= QUIET_BAR_DB)


def _exit_sure(structure: dict) -> str:
    from .song_map import _level         # deferred: song_map pulls the structure step
    return _level(float(_sections(structure)[1]["confidence"]))


def facts(profile: dict, track_dir: Path, play_s: float | None = None) -> dict:
    """One flat record of a song from saved analysis; a value that cannot be read is None."""
    track_dir = Path(track_dir)
    record = _read(track_dir / "analysis.json") or {}
    structure = _read(track_dir / "structure.json")
    features = _read(track_dir / "structure_features.json")
    kept = ("bpm_in", "bpm_out", "beats_per_bar", "camelot", "key_conf", "energy", "energy_conf")
    return {"id": profile["id"], **{k: profile.get(k) for k in kept},
            "tuning_cents": (profile.get("key_detail") or {}).get("tuning_cents"),
            "singer": _try(lambda: _singer(record, track_dir)),
            "language": _try(lambda: _language(record)),
            "style": _try(lambda: _style(track_dir)),
            "verse_db": _try(lambda: _verse_db(structure, features)),
            "opens_beatless": _try(lambda: _opens_beatless(structure, features)),
            "play_s": play_s,
            "exit_sure": _try(lambda: _exit_sure(structure))}


# ---------------------------------------------------------------- symptoms

def _top_third(ordered: list[dict]) -> list[bool]:
    energies = [float(f["energy"]) for f in ordered]
    line = sorted(energies, reverse=True)[max(1, round(len(energies) / 3)) - 1]
    return [e >= line - 1e-9 for e in energies]


def symptoms(ordered: list[dict], plan: dict) -> dict[str, str]:
    """``{symptom of the knowledge pool: the fact that shows it}`` for songs (their ``facts``) in the planned order."""
    found: dict[str, str] = {}

    def note(name: str, fact: str) -> None:
        found.setdefault(name, fact)

    if not ordered:
        return found
    shape = plan.get("energy_shape", "build")
    top = _top_third(ordered)
    for k, pair in enumerate(plan["reasons"]["pairs"]):
        a, b = ordered[k], ordered[k + 1]
        ids = f"{a['id']} into {b['id']}"
        terms = {t["name"]: t for t in pair["terms"]}
        if terms["tempo_step"]["big_gap"]:
            note("tempo_gap", f"{ids}: {terms['tempo_step']['says']}")
        if terms["energy_role"]["rule_excess"] > 0 and terms["energy_role"]["energy_step"] < 0:
            note("energy_drop", f"{ids}: energy step {terms['energy_role']['energy_step']:+.2f}")
        if top[k] and b.get("verse_db") is not None and b["verse_db"] < VERSE_DROP_DB:
            note("energy_drop", f"{ids}: the next verse is {b['verse_db']:g} dB under its chorus after a top song")
        if a.get("singer") and a.get("singer") == b.get("singer"):
            note("set_sameness", f"{ids}: the same singer twice")
        clash = terms["chord_clash"]
        if clash["trusted"] and clash["clash"] >= setlogic.HIGH_CLASH:
            note("wrong_neighbour", f"{ids}: {clash['says']}")
        if "tuning" in terms:
            note("wrong_neighbour", f"{ids}: {terms['tuning']['says']}")
        if (a.get("beats_per_bar") or 4) != (b.get("beats_per_bar") or 4):
            note("wrong_neighbour", f"{ids}: different beats per bar")
    rho = plan.get("metrics", {}).get("spearman_energy_position")
    if rho is not None and len(ordered) >= FLAT_MIN_SONGS:
        rho = -rho if shape == "descend" else rho
        if rho < FLAT_RHO:
            note("set_flat", f"the energy trend is {rho:g} of 1")
    for k in range(len(ordered) - FATIGUE_RUN):
        if all(top[k:k + FATIGUE_RUN]):
            note("set_fatigue", f"{', '.join(f['id'] for f in ordered[k:k + FATIGUE_RUN])} are all top energy "
                                "with songs still to come")
    first, last = ordered[0], ordered[-1]
    if first.get("opens_beatless"):
        note("weak_opening", f"{first['id']} opens the set without drums")
    elif shape == "build" and top[0]:
        note("weak_opening", f"{first['id']} opens the set and is among the strongest")
    if shape == "build" and float(last["energy"]) < sorted(float(f["energy"]) for f in ordered)[-2:][0] - 1e-9:
        note("weak_ending", f"{last['id']} closes the set and is not one of the two strongest")
    return found


# ---------------------------------------------------------------- candidates and limits

def _candidate(name: str, profiles: list[dict], ids: list[str], shape: str, start, end, limits: dict) -> dict:
    return {"name": name, "order": list(ids),
            "score": setplan.score_order(profiles, ids, shape, start=start, end=end, **limits)}


def _metre_borders(score: dict, metres: dict[str, int]) -> int:
    return sum(metres[a] != metres[b] for a, b in zip(score["order"], score["order"][1:]))


def allowed(candidate: dict, base: dict, metres: dict[str, int] | None = None) -> str | None:
    """Why ``candidate`` is refused, or None. ``base`` is the solver's. ``metres``: beats per bar by song id."""
    order, score, held = candidate["order"], candidate["score"], base["score"]
    if sorted(order) != sorted(base["order"]):
        return "it does not play every song once"
    if held["start"] is not None and order[0] != held["start"]:
        return "the fixed first song moved"
    if held["end"] is not None and order[-1] != held["end"]:
        return "the fixed last song moved"
    if score["breaks"] > held["breaks"]:
        return "it has more joins the mixer cannot blend"
    if score["big_gaps"] > held["big_gaps"]:
        return "it has more big tempo gaps"
    sign = -1 if held["energy_shape"] == "descend" else 1
    rho, base_rho = (sign * s["metrics"]["spearman_energy_position"] for s in (score, held))
    if rho < 0 or rho < base_rho - RHO_SLACK - 1e-9:
        return "the energy no longer runs the chosen way"
    drop = held["max_energy_drop"]
    if drop is not None:
        def falls(s: dict) -> set:
            return {(v["from"], v["to"]) for v in s["violations"] if sign * v["energy_step"] < -drop}
        if falls(score) - falls(held):
            return "it adds a pair that lets the energy fall too far"
    if len(score["running_violations"]) > len(held["running_violations"]):
        return "more songs sit too far under the level already reached"
    energy = {}
    for t in held["transitions"]:
        energy[t["from"]], energy[t["to"]] = t["energy_a"], t["energy_b"]
    if energy:
        at = -1 if sign > 0 else 0                       # where the strongest end of the set belongs
        line = sorted(energy.values())[-2]
        if energy[held["order"][at]] >= line and energy[order[at]] < line:
            return "one of the two strongest songs no longer " + ("closes" if sign > 0 else "opens") + " the set"
    if metres and _metre_borders(score, metres) > _metre_borders(held, metres):
        return "it has more changes of beats per bar"
    return None


def _metres(profiles: list[dict]) -> dict[str, int]:
    return {p["id"]: int(p.get("beats_per_bar") or 4) for p in profiles}


def keeps_limits(profiles: list[dict], ids: list[str], base_ids: list[str], shape: str, start, end,
                 limits: dict) -> tuple[dict | None, str]:
    """``(the plan of ids, why)`` when the order ``ids`` stays inside the limits of ``base_ids``, else ``(None, why)``."""
    try:
        base = _candidate("solver", profiles, base_ids, shape, start, end, limits)
        other = _candidate("dj", profiles, ids, shape, start, end, limits)
        why = allowed(other, base, _metres(profiles))
    except Exception as exc:     # noqa: BLE001 - the mix never fails because of this step
        return None, f"not checked ({type(exc).__name__})"
    return (None, why) if why else (other["score"], "inside the solver's limits")


def _parted(profiles: list[dict], order: list[str], singers: dict, shape: str, start, end,
            limits: dict) -> list[str] | None:
    """The solver's order with the second song of an equal-singer pair moved to its cheapest other place."""
    def same(a: str, b: str) -> bool:
        return bool(singers.get(a)) and singers.get(a) == singers.get(b)

    moved = next((b for a, b in zip(order, order[1:]) if same(a, b)), None)
    if moved is None or moved in (start, end):
        return None
    rest = [i for i in order if i != moved]
    places = []
    for k in range(len(rest) + 1):
        new = rest[:k] + [moved] + rest[k:]
        beside = [new[j] for j in (k - 1, k + 1) if 0 <= j < len(new)]
        if (new != order and not any(same(moved, n) for n in beside)
                and (start is None or new[0] == start) and (end is None or new[-1] == end)):
            places.append(new)
    return min(places, key=lambda o: setplan.order_cost(profiles, o, shape, **limits), default=None)


def candidates(profiles: list[dict], plan: dict, shape: str, start: str | None = None, end: str | None = None, *,
               facts: dict | None = None, limits: dict | None = None) -> list[dict]:
    """The orders the code itself puts forward, the solver's first: ``{"name", "order", "score"}``."""
    limits = limits or {}
    found = [_candidate("solver", profiles, plan["order"], shape, start, end, limits)]
    worst = plan["reasons"]["worst_pair"]
    if worst:
        other = setplan.plan_order(profiles, energy_shape=shape, start=start, end=end,
                                   forbid=(worst["from"], worst["to"]), **limits)
        found.append(_candidate("without_worst_pair", profiles, other["order"], shape, start, end, limits))
    if facts:
        singers = {i: f.get("singer") for i, f in facts.items()}
        parted = _parted(profiles, plan["order"], singers, shape, start, end, limits)
        if parted:
            found.append(_candidate("singer_apart", profiles, parted, shape, start, end, limits))
    return found


# ---------------------------------------------------------------- the questions

PROPOSE = """You are a club DJ with many years on the floor, deciding how to play these songs: your playlist, your \
sequence. No audio is needed. The set goes {direction}. Code holds these limits and refuses an order that breaks them: \
every song once, fixed first or last songs stay, no extra wide tempo gap, the energy keeps its direction, the strongest \
end stays strong.

The songs, by number (energy 0 to 1; verse_db: first verse against its own chorus; singer: equal letters are the same \
singer; unknown: not measured, do not guess it):
{table}

The order the planner proposes, and why each pair:
{order}

What looks wrong with it:
{symptoms}

What you know, one line an entry:
{catalogue}

First name the entries that bear on this set, the most important first, at most {limit}, only ids from the list. Then, \
if you would play these songs in another order, give it; else null.
JSON only: {{"ids":["..."],"order":["song number", "..."] or null}}"""

CHOOSE = """You are a club DJ with many years on the floor. Choose the order you would play. No audio is needed. The set \
goes {direction}. Every order below is inside the limits.

The songs:
{table}

What you know:
{knowledge}

The orders:
{orders}

For the order you choose, give the job of every song (one of {jobs}), one sentence on why each song follows the one \
before it with the names of the song facts above that the sentence relies on (say only what those facts show), what this \
order gives up, and the ids of the entries it rests on.
JSON only: {{"best":"{labels}","jobs":{{"song number":"job"}},"why":{{"first>second":{{"say":"one sentence","facts":["fact name"]}}}},\
"gives_up":"one sentence","entries":["..."]}}"""


def _table(facts_: dict, order: list[str]) -> str:
    """The facts as one line a song, without any name: equal singer hashes become equal letters, and a value that was
    not measured reads ``UNKNOWN``."""
    letters: dict[str, str] = {}
    rows = []
    for i in order:
        row = dict(facts_.get(i) or {"id": i})
        if row.get("singer"):
            row["singer"] = letters.setdefault(row["singer"], f"S{len(letters) + 1}")
        rows.append(json.dumps({k: UNKNOWN if v is None else v for k, v in row.items()}, ensure_ascii=False))
    return "\n".join(rows)


def _described(score: dict) -> str:
    m = score["metrics"]
    lines = [" -> ".join(score["order"]), *(p["sentence"] for p in score["reasons"]["pairs"]),
             f"energy trend {m['spearman_energy_position']:g}, largest drop under the peak {m['max_running_drop']:g}, "
             f"big tempo gaps {score['big_gaps']}, joins that cannot blend {score['breaks']}"]
    return "\n".join(lines)


def read_proposal(data: dict) -> dict:
    answer = _json(data)
    if not isinstance(answer.get("ids"), list):
        raise ValueError("no list of ids")
    return answer


def _read_choice(labels) -> Callable[[dict], dict]:
    def read(data: dict) -> dict:
        answer = _json(data)
        if answer.get("best") not in labels:
            raise ValueError("no choice among the orders")
        return answer
    return read


def _short(text, limit: int = 300) -> str:
    return str(text)[:limit]


def _strings(value, limit: int) -> list[str]:
    return [_short(v, 80) for v in value][:limit] if isinstance(value, list) else []


def _relied_on(named, songs: list[dict]) -> list[str]:
    """The fact names the DJ gave that were sent with a value for one of these songs."""
    sent = {k for song in songs for k, v in song.items() if v is not None and k != "id"}
    return [k for k in dict.fromkeys(_strings(named, 20)) if k in sent]


def _written(account: dict, chosen: dict, answer: dict | None) -> None:
    """The job of every song and a reason for every pair of the order that plays: the DJ's where he gave them for it,
    else the planner's."""
    roles = chosen["score"]["reasons"]["roles"]
    jobs = answer.get("jobs") if answer and isinstance(answer.get("jobs"), dict) else {}
    why = answer.get("why") if answer and isinstance(answer.get("why"), dict) else {}
    account["jobs"] = {i: {"job": jobs[i], "by": "dj"} if jobs.get(i) in JOBS else {"job": roles[i], "by": "planner"}
                       for i in chosen["order"]}
    account["pairs"] = []
    for pair in chosen["score"]["reasons"]["pairs"]:
        said = why.get(f"{pair['from']}>{pair['to']}")
        said = said if isinstance(said, dict) else {"say": said}
        row = {"from": pair["from"], "to": pair["to"], "why": pair["sentence"], "by": "planner"}
        if said.get("say"):
            used = _relied_on(said.get("facts"), [account["facts"].get(i) or {} for i in (pair["from"], pair["to"])])
            row.update(why=_short(said["say"]), by="dj", facts=used, **({} if used else {"mark": NOT_BACKED}))
        account["pairs"].append(row)


def think(profiles: list[dict], facts: dict, plan: dict, *, shape: str, start: str | None = None,
          end: str | None = None, ask: Ask = ask_model, styles=(), limits: dict | None = None) -> tuple[list[str], dict]:
    """``(order, account)``. ``plan`` is ``setplan.plan_order``'s for these profiles, shape, fixed songs and ``limits``.
    Never raises: every failure keeps the solver's order and says why."""
    account = {"facts": facts, "symptoms": {}, "candidates": [], "refused": [], "entries": {}, "answers": [],
               "requests": 0, "choice": "solver", "order": list(plan["order"]), "why": ""}
    base = None

    def put(prompt: str, read: Callable[[dict], dict]) -> dict:
        if account["requests"] >= MAX_REQUESTS:
            raise NotAnswered("the request limit is reached")
        try:
            answer, sent = ask(prompt, read)
        except NotAnswered as exc:
            account["requests"] += exc.requests
            raise
        account["requests"] += sent
        return answer

    try:
        if shape not in SHAPES or len(profiles) < 3:
            account["why"] = "not asked: " + ("fewer than three songs" if len(profiles) < 3 else
                                              f"the DJ orders only {' and '.join(SHAPES)}, not {shape}")
        else:
            base, answer = _decide(profiles, facts, plan, account, put, shape, start, end, styles, limits or {})
            _written(account, base, answer)
            return account["order"], account
    except NotAnswered as exc:
        account["why"] = f"the solver's order: {exc}"
    except Exception as exc:     # noqa: BLE001 - the mix never fails because of this step
        log.warning("the DJ's order failed: %s: %s", type(exc).__name__, exc)
        account["why"] = f"the solver's order: the step failed ({type(exc).__name__})"
    account.update(choice="solver", order=list(plan["order"]))
    _try(lambda: _written(account, {"order": account["order"], "score": plan}, None))
    return account["order"], account


def _decide(profiles, facts_, plan, account, put, shape, start, end, styles, limits) -> tuple[dict, dict | None]:
    """``(the candidate that plays, the DJ's answer about it)``, the account filled in on the way."""
    base, *others = candidates(profiles, plan, shape, start, end, facts=facts_, limits=limits)
    found = account["symptoms"] = symptoms([facts_[i] for i in base["order"]], base["score"])
    direction = "from high energy to low" if shape == "descend" else "from low energy to high, the strongest last"
    table = _table(facts_, base["order"])
    catalogue = knowledge.catalogue("set")
    proposal = put(PROPOSE.format(direction=direction, table=table, order=_described(base["score"]),
                                  symptoms="\n".join(f"{k}: {v}" for k, v in found.items()) or "nothing",
                                  catalogue=catalogue, limit=NAMED_LIMIT), read_proposal)

    offered = set(re.findall(r"^\[([^\]]+)\]", catalogue, re.M))
    named = list(dict.fromkeys(_strings(proposal["ids"], 3 * NAMED_LIMIT)))
    real, invented = knowledge.entries(named, limit=len(named))
    opened = {e.id: e for e in [e for e in real if e.id in offered][:NAMED_LIMIT]}
    kinds = set(styles) | {f["style"] for f in facts_.values() if f.get("style")}
    for e in knowledge.look_up("set", tuple(found), LOOKUP_LIMIT, styles=kinds):
        opened.setdefault(e.id, e)
    account["entries"] = {"named": named, "opened": list(opened), "invented": invented}

    proposed = proposal.get("order")
    if proposed is not None:
        ids = [str(i) for i in proposed] if isinstance(proposed, list) else []
        if sorted(ids) == sorted(base["order"]):
            others.append(_candidate("model", profiles, ids, shape, start, end, limits))
        else:
            account["refused"].append({"name": "model", "why": "it does not play every song once"})

    kept = [base]
    for c in others:
        why = allowed(c, base, _metres(profiles))
        if why:
            account["refused"].append({"name": c["name"], "why": why, "order": c["order"]})
        elif all(c["order"] != k["order"] for k in kept):
            kept.append(c)
    kept = kept[:MAX_CANDIDATES]
    account["candidates"] = [{"name": c["name"], "order": c["order"], "cost": c["score"]["cost"],
                              "big_gaps": c["score"]["big_gaps"]} for c in kept]
    if len(kept) == 1:
        account["why"] = "nothing to choose: the solver's order is the only one inside the limits"
        return base, None

    shuffled = list(kept)
    random.Random(LABEL_SEED).shuffle(shuffled)
    picks = []
    for order_of in (shuffled, shuffled[::-1]):
        labels = dict(zip("ABCD", order_of))
        answer = put(CHOOSE.format(direction=direction, table=table, knowledge=knowledge.brief(list(opened.values())),
                                   orders="\n\n".join(f"{k}:\n{_described(c['score'])}" for k, c in labels.items()),
                                   jobs=", ".join(JOBS), labels='" or "'.join(labels)), _read_choice(labels))
        pick = labels[answer["best"]]
        picks.append((pick, answer))
        account["answers"].append({"labels": {k: c["name"] for k, c in labels.items()}, "best": answer["best"],
                                   "named": pick["name"], "gives_up": _short(answer.get("gives_up", "")),
                                   "entries": [i for i in _strings(answer.get("entries"), 30) if i in opened]})
    (first, answer), (second, _) = picks
    if first is not second:
        account["why"] = "the solver's order: the two answers differ"
        return base, None
    account.update(order=list(first["order"]), choice=first["name"],
                   why=("both answers keep the solver's order" if first is base else
                        f"both answers chose the order '{first['name']}' over the solver's"))
    return first, answer
