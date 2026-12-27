"""The DJ's mind at a join: what is measured, what the knowledge pool says about it, what the mixer can do there, and which of
the best versions a listener prefers (DJAI-519, DJAI-501, DJAI-512, DJAI-513).

``think`` starts from the chooser's pick (``chooser.plan_transitions``), then walks the joins in order. For each it names the
``symptoms`` its measured facts and refusals show and lists the ``candidates``. Where there is something to compare, the
model is first given one line for every entry of the pool's stages (``knowledge.catalogue``) and names those that fit; they
are opened and join what ``look_up`` finds (``advice``), so no entry is out of reach (DJAI-524). The candidates are: the
rulebook's choice first, then the regular transition, the other techniques the rulebook did not refuse, and, only when the
caller allows them, the loop roll, the word loop and the scratch. The best two or three are rendered around the join and put
to the listening model two at a time, in both orders. A challenger plays only when it wins both times; a tie, no answer or an
error keeps the rulebook's choice. Every step is written into the account.

A version of a join is newly made audio, so it is compared by ear only with ``owner_heard`` and ``hear_rebuilds``
(``owner_gate``, DJAI-476). Without them no audio is sent: the pool is still read in words and the rulebook's choice plays.

By default only the owner's regular transition plays (DJAI-521): the versions compared are its riser sound and level, and a
pair it cannot serve as asked is reported with the measured reason, never given another technique by the DJ.

Limits: an entry the model names is its reading of one line, and nothing shows the choice was better for it.
The symptoms are readings of the decks and the rulebook's thresholds, several of them first guesses. The pool's
entries are advice in words, and most were not judged by the owner. The listening model is not a proven judge of transitions
(``decide`` has the little that was measured, on intros). Asking both orders removes a plain position bias, not noise.
Nothing here has been accepted by ear.
"""
from __future__ import annotations

import copy
import json
import logging
import re
import tempfile
from collections.abc import Callable
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
import soundfile as sf

from . import SAMPLE_RATE, chooser, ear_audit, knowledge, mind, owner_gate
from .mix import deck as md
from .mix.deck import Deck, Shape
from .reason import rules

log = logging.getLogger(__name__)

EXTRAS = ("roll", "word_loop", "scratch")    # played only when the caller allows them; the owner approved none by ear (DJAI-438)
REGULAR_VERSIONS = {"regular": md.REGULAR, "regular_whoosh": replace(md.REGULAR, riser="whoosh"),
                    "regular_quiet_riser": replace(md.REGULAR, riser_db=-4.0)}
EXTRA_SHAPES = {"regular": md.REGULAR, "roll": md.ROLL, "word_loop": md.WORD_LOOP, "scratch": md.SCRATCH}
MAX_CANDIDATES = 3               # versions of one join that are compared
MAX_REQUESTS_PER_JOIN = 5        # one reading of the pool's list, then two comparisons, each asked in both orders
MAX_REQUESTS_PER_MIX = 30
NAMED_LIMIT = 12                 # entries opened because the model named them
LIMITS = {"mix": 6, "effects": 4, "scratch": 3}     # pool entries per stage
LEAD_BARS = 4                    # bars of the leaving song rendered before the overlap, so the mixer has its usual run-up
GAP_S = 1.5                      # silence between the two versions in one clip
STYLE_OF_FAMILY = {"hip_hop": "hip hop", "dnb": "drum and bass"}     # ``genre`` families whose pool name differs
# A rulebook refusal that names a fault of the join itself, and not only of one technique.
REFUSAL_SYMPTOMS = {"owner_no_cut_mid_word": "cut_phrase", "owner_no_two_voices": "cut_phrase", "owner_dirty_bed": "voice_leak",
                    "owner_dirty_bed_no_intro": "voice_leak", "cut_drops_the_floor": "energy_drop"}
QUESTION = """You are a demanding club DJ. You will hear two versions of the same transition between two songs: version 1 plays \
first, then {gap:g} seconds of silence, then version 2. Each starts with the last bars of the song that leaves and ends in the \
next song's first bars. Say in a few words what you hear in each, then which one you would rather play. If you cannot tell them \
apart or neither is better, answer 0. What is measured about this join: {measured}. What is known about such moments, as advice \
to weigh and not a verdict:

{advice}

JSON only: {{"version1":"what you hear","version2":"what you hear","better":1 or 2 or 0,"why":"...","cites":["ids of the \
advice you used"]}}"""


CONSULT = """You are a demanding club DJ preparing one transition between two songs. This is a question in words: no audio is \
attached. Below are what is measured about the join, what the rulebook refused and why, the versions that can \
be played, and one line for every entry of your knowledge. Name the ids of the entries that bear on this join, the most \
important first, at most {limit}. Name only ids from the list.

Measured: {facts}
Songs: {songs}
Refused: {refused}
Versions: {versions}

Knowledge:
{catalogue}

JSON only: {{"ids":["...", "..."],"order":"one sentence: should these two songs sit next to each other, and why"}}"""


class NotHeard(RuntimeError):
    """The ear gave no usable answer. ``requests``: how many were sent."""

    def __init__(self, reason: str, requests: int = 0):
        super().__init__(reason)
        self.requests = requests


def symptoms(f: rules.JoinFacts, refused: list[dict] = ()) -> dict[str, str]:
    """``{knowledge symptom: the fact or rule that shows it}``. Only what was measured or ruled: nothing is inferred."""
    found: dict[str, str] = {}
    if f.clash_trusted and f.clash is not None and f.clash >= rules.RUB_CLASH:
        found["key_clash"] = f"trusted chord clash {f.clash:g}, at or over {rules.RUB_CLASH:g}"
    if f.entry_db < -rules.QUICK_ENTRY_DB:
        found["energy_drop"] = f"the next song enters {-f.entry_db:g} dB under the leaving one"
    if f.entry_db > rules.QUICK_ENTRY_DB:
        found["abrupt_change"] = f"the next song enters {f.entry_db:g} dB over the leaving one"
    if not f.exit_line_clean:
        found["cut_phrase"] = "the leaving song is still singing at its last bar line"
    if f.bed_coupling is not None and abs(f.bed_coupling) >= rules.BED_COUPLING_DIRTY:
        found["voice_leak"] = f"the next song's drum loop follows a voice ({f.bed_coupling:g})"
    for row in refused:
        kind = REFUSAL_SYMPTOMS.get(row.get("rule"))
        if kind:
            found.setdefault(kind, f"rule {row['rule']}")
    return found


def styles_of(decks) -> tuple[str, ...]:
    """The pool's names for what the songs are known to be (``info['genre']``); a family the pool has no name for is left out."""
    names = set()
    for d in decks:
        g = d.info.get("genre")
        family = g.get("family") if isinstance(g, dict) else g
        name = STYLE_OF_FAMILY.get(family, family)
        if name in knowledge.STYLES:
            names.add(name)
    return tuple(sorted(names))


def stages_of(allowed=frozenset()) -> tuple[str, ...]:
    return ("mix", "effects", *(("scratch",) if "scratch" in allowed else ()))


def advice(found, *, styles=(), allowed=frozenset(), named=()) -> tuple[list[str], str]:
    """``(entry ids, their text)`` for this join: the entries ``named``, then the pool's mix and effects entries that bear on
    ``found``, its scratch entries only when a scratch is allowed. With nothing found, each stage's strongest entries."""
    entries: dict[str, knowledge.Entry] = {e.id: e for e in named}
    for stage in stages_of(allowed):
        for e in knowledge.look_up(stage, tuple(found), LIMITS[stage], styles=styles):
            entries.setdefault(e.id, e)
    return list(entries), knowledge.brief(list(entries.values()))


def _has(name: str, a: Deck, b: Deck) -> bool:
    """Does the deck have what this technique needs?"""
    if name == "roll":
        return a.beats_per_bar == 4
    if name == "word_loop":
        return (a.info.get("words") or {}).get("leave") is not None
    if name == "scratch":
        return b.scratch_word is not None
    return True


def rulebook_shape(f: rules.JoinFacts, technique: str, bass_run: int = 0) -> Shape:
    """A rulebook technique's shape, with the incoming bass held where the rule asks, as the chooser does."""
    if technique == md.TEMPO_CUT.technique:
        return md.TEMPO_CUT
    shape = chooser.SHAPES[technique](f)
    if (technique in rules.BY_ID["incoming_bass_waits"].then.only and rules.bass_waits(f) and bass_run < rules.BASS_RUN_MAX
            and (technique != "filter_fade" or rules.has_line(f))):
        shape = replace(shape, bass_in_bars=rules.BASS_IN_BARS)
    return shape


def candidates(decision: rules.Decision, f: rules.JoinFacts, a: Deck, b: Deck, *, allowed=frozenset(), used=None,
               last: str | None = None, bass_run: int = 0) -> list[tuple[str, Shape]]:
    """``[(name, shape)]``, the rulebook's choice first. Then, a shape not played on the last join before one that was, and the
    less often played before the more often: an allowed extra, the regular transition, the rulebook's other open techniques
    by score. A refused technique is never here; the regular transition and the extras are eight-bar blends, so they are out
    whenever the rulebook refuses the long blend."""
    head = (decision.technique, rulebook_shape(f, decision.technique, bass_run))
    if decision.technique == md.TEMPO_CUT.technique:
        return [head]
    used = used or {}
    others = []       # (name, shape, group, score)
    if "long_blend" not in decision.refused:
        for name, shape in EXTRA_SHAPES.items():
            if name == "regular" or (name in allowed and _has(name, a, b)):
                others.append((name, shape, 1 if name == "regular" else 0, 0.0))
    for name in rules.TECHNIQUES:
        if name not in decision.refused and name != decision.technique:
            others.append((name, rulebook_shape(f, name, bass_run), 2, decision.ranked[name]["score"]))
    others.sort(key=lambda c: (c[0] == last, used.get(c[0], 0), c[2], -c[3]))
    return [head, *((name, shape) for name, shape, _, _ in others)]


# --------------------------------------------------------------------------- what is heard
def _bars(d: Deck, first: int, last: int, **changes) -> Deck:
    """Prepared bars [first, last) of ``d`` as a deck of their own. ``changes`` override the deck's fields."""
    f0, f1 = int(d.bar_frames[first]), int(d.bar_frames[last])
    info = copy.deepcopy(d.info)
    words = info.get("words") or {}
    if words.get("leave"):
        words["leave"]["at"] -= f0
    if info.get("exit"):
        info["exit"]["prepared_bar"] -= first
    stems = d.exit_stems
    if stems:
        stems = {**stems, "start": stems["start"] - f0}
        if stems["start"] < 0:            # the stems begin before the cut: their first frames go with it
            stems = {"start": 0, "drums": stems["drums"][-stems["start"]:], "bass": stems["bass"][-stems["start"]:]}
    return replace(d, **{"mix": np.array(d.mix[f0:f1], np.float32), "vocals": np.array(d.vocals[f0:f1], np.float32),
                         "bar_frames": [int(x) - f0 for x in d.bar_frames[first:last + 1]], "info": info, "exit_stems": stems,
                         "intro_other": None if d.intro_other is None or first else d.intro_other, **changes})


def join_clip(a: Deck, b: Deck, shape: Shape, *, rate: int = SAMPLE_RATE, overlap: int = 8) -> np.ndarray:
    """One version of a join as mono: from eight bars before the hand-over to eight bars into ``b``, rendered by the mixer
    itself on trimmed copies of the two decks, without the master. Levels are close to the mix's, not the delivered file's."""
    from .mix import plan, render          # deferred: the renderer is only needed when there is something to hear
    exit_bar = a.exit_bar if a.exit_bar is not None else len(a.bar_frames) - 1
    start = max(0, exit_bar - 8 - LEAD_BARS)
    end = min(md.cue_bar(b) + 8, len(b.bar_frames) - 1)
    ta = _bars(a, start, min(exit_bar + 1, len(a.bar_frames) - 1), exit_bar=exit_bar - start)
    tb = _bars(b, 0, end, exit_bar=None, exit_stems=None)
    planned = plan([ta, tb], overlap=overlap, allow_cuts=True, techniques=[shape], rate=rate)
    skip = int(ta.bar_frames[max(0, exit_bar - start - 8)])
    with tempfile.TemporaryDirectory() as tmp:
        render([ta, tb], planned, tmp, rate=rate, master=False)
        audio, _ = sf.read(Path(tmp) / "mix.wav", start=skip, dtype="float32", always_2d=True)
    return audio.mean(axis=1)


def read_answer(data: dict) -> dict:
    """The JSON of a comparison. ``ValueError`` when it shows no listening or no choice."""
    answer = json.loads(re.search(r"\{.*\}", data["choices"][0]["message"]["content"], re.S).group(0))
    if answer.get("better") not in (0, 1, 2) or isinstance(answer.get("better"), bool):
        raise ValueError("no choice")
    if not answer.get("version1") or not answer.get("version2"):
        raise ValueError("no word on what each version sounds like")
    return answer


def read_named(data: dict) -> dict:
    """The JSON of a reading of the list. ``ValueError`` without a list of ids."""
    answer = json.loads(re.search(r"\{.*\}", data["choices"][0]["message"]["content"], re.S).group(0))
    if not isinstance(answer.get("ids"), list):
        raise ValueError("no list of ids")
    return answer


def hear_gemini(wav: bytes | None, prompt: str, read: Callable[[dict], dict] = read_answer, **limits) -> tuple[dict, int]:
    """``(answer, requests)``: one request, to the listening model when ``wav`` is a clip and to the mind (``mind.think``)
    when it is None; ``limits`` go to ``ear_audit.ask_gemini``, which decides whether anything may leave."""
    allowed, reason = ear_audit.sending_allowed()
    if not allowed:
        raise NotHeard(reason)
    try:
        if wav is None:
            answer, usage = mind.think(prompt, read, tries=1, **limits)
        else:
            answer, usage = ear_audit.ask_gemini(ear_audit.MODEL, wav, prompt, tries=1, read=read, **limits)
    except ear_audit.EarUnavailable as exc:
        raise NotHeard(str(exc), 1) from exc
    return answer, int(usage.get("attempts", 1))


def pair_wav(first: np.ndarray, second: np.ndarray, rate: int) -> bytes:
    """Both versions in one clip, ``GAP_S`` of silence between them."""
    both = np.concatenate((first, np.zeros(int(GAP_S * rate), np.float32), second))
    return ear_audit.wav_bytes(both, rate, 0.0, len(both) / rate)


class _Listening:
    """The ear and its budget for one mix."""

    def __init__(self, hear: Callable[..., tuple[dict, int]], rate: int, deaf: str = ""):
        self.hear, self.rate, self.sent, self.off = hear, rate, 0, ""
        self.deaf = deaf                  # why no audio may be sent; questions in words still go

    def ask(self, wav: bytes, prompt: str, read: Callable[[dict], dict]) -> dict:
        """One question, counted. Raises ``NotHeard``."""
        try:
            answer, sent = self.hear(wav, prompt, read)
        except NotHeard as exc:
            self.sent += exc.requests
            if not exc.requests:              # nothing may be sent at all: don't render any more of this mix
                self.off = str(exc)
            raise
        self.sent += sent
        return answer

    def compare(self, champion: np.ndarray, challenger: np.ndarray, prompt: str, log_: list) -> bool:
        """True when the challenger wins in both orders. Raises ``NotHeard``."""
        votes = []
        for swapped in (False, True):
            first, second = (challenger, champion) if swapped else (champion, challenger)
            answer = self.ask(pair_wav(first, second, self.rate), prompt, read_answer)
            better = answer["better"]
            log_.append({"order": "challenger first" if swapped else "champion first", "better": better,
                         "version1": str(answer["version1"])[:200], "version2": str(answer["version2"])[:200],
                         "why": str(answer.get("why", ""))[:200], "cites": [str(i)[:80] for i in answer.get("cites") or []][:12]})
            votes.append(better and ("challenger" if (better == 1) == swapped else "champion"))
        return votes == ["challenger", "challenger"]


def objections(f: rules.JoinFacts) -> list[dict]:
    """Every rule that refuses the regular transition's eight-bar blend for this pair."""
    return [{"technique": "regular", "rule": r.id, "reason": r.because} for r in rules.RULEBOOK
            if isinstance(r.then, rules.Refuse) and not callable(r.then.techniques) and "long_blend" in r.then.techniques and r.when(f)]


def _pair_numbers(f: rules.JoinFacts) -> str:
    return (f"tempo gap {f.gap_bpm:g} BPM ({f.gap_pct:g} %), tempo {'trusted' if f.tempo_trusted else 'not trusted'}, "
            f"{'same' if f.same_meter else 'different'} meter, held over the last bars: {f.hold or 'nothing'}, "
            f"shorter song {min(f.a_bars, f.b_bars)} bars")


def mixer_would(decks: list[Deck], rate: int, overlap: int) -> list[tuple[str, int]]:
    """What the mixer itself does with the regular transition on every join: ``("regular", bars)`` or ``("tempo_cut", 0)``."""
    from .mix import plan          # deferred: as ``join_clip``
    planned = plan([replace(d, info=copy.deepcopy(d.info)) for d in decks], overlap=overlap, allow_cuts=True,
                   techniques=[md.REGULAR] * (len(decks) - 1), rate=rate)
    return [("tempo_cut", 0) if cut else ("regular", int(s.overlap)) for s, cut in zip(planned["shapes"], planned["cuts"])]


def cut_joins(decks: list[Deck], planned: dict, *, rate: int = SAMPLE_RATE, overlap: int = 8) -> list[dict]:
    """Every join ``planned`` cuts although the regular transition was asked: the pair, the mixer's measured reason, and
    which other songs of the set the mixer would blend in that place. Neighbours are judged by the mixer alone (tempo, meter,
    length, voices): not by key or the rulebook, and moving a song changes its other joins too."""
    from .mix import plan          # deferred: as ``join_clip``

    def blends(a: Deck, b: Deck) -> bool:
        try:
            got = plan([replace(d, info=copy.deepcopy(d.info)) for d in (a, b)], overlap=overlap, allow_cuts=True,
                       techniques=[md.REGULAR], rate=rate)
        except ValueError:
            return False
        return not got["cuts"][0] and int(got["shapes"][0].overlap) == overlap

    found = []
    for k, cut in enumerate(planned.get("cuts") or []):
        if not cut:
            continue
        a, b, why = decks[k], decks[k + 1], planned["joins"][k]
        after = [c.name for c in decks if c is not a and c is not b and blends(a, c)]
        before = [c.name for c in decks if c is not a and c is not b and c.exit_bar is not None and blends(c, b)]
        found.append({"join": k, "from": a.name, "to": b.name, "reason": why.get("reason", "the mixer cut it"),
                      "exit_entry_bpm": why.get("exit_entry_bpm"), "would_blend_after_leaving": after,
                      "would_blend_before_next": before,
                      "not_checked": [c.name for c in decks if c.exit_bar is None and c is not b]})
    return found


def attention_lines(cut: list[dict]) -> list[str]:
    """``cut_joins`` in words, one line a join."""
    lines = []
    for c in cut:
        ways = []
        if c["would_blend_after_leaving"]:
            ways.append(f"{', '.join(c['would_blend_after_leaving'])} would blend after {c['from']}")
        if c["would_blend_before_next"]:
            ways.append(f"{', '.join(c['would_blend_before_next'])} would blend before {c['to']}")
        lines.append(f"NEEDS ATTENTION: join {c['join'] + 1}, {c['from']} -> {c['to']}, was cut, not the regular transition: "
                     f"{c['reason']}. " + ("Order: " + "; ".join(ways) + " (tempo and length only, other joins move too)."
                                           if ways else "No other song of this set would blend in that place."))
    return lines


def _measured(f: rules.JoinFacts, found: dict) -> str:
    return "; ".join(found.values()) or f"tempo gap {f.gap_pct:g} %, the next song enters {f.entry_db:+g} dB against the leaving one"


def consult(ear: _Listening, f: rules.JoinFacts, songs: str, refused: list[dict], versions: list[str],
            allowed=frozenset()) -> tuple[list, dict]:
    """``(entries to open, the record)``: the model reads the whole list of the pool's stages and names what fits. No answer
    opens nothing, and ``look_up``'s entries stand alone. No song name is sent."""
    catalogue = knowledge.catalogue(*stages_of(allowed))
    offered = {line[1:line.index("]")] for line in catalogue.splitlines() if line.startswith("[")}
    record = {"offered": len(offered), "named": [], "opened": [], "invented": [], "not_offered": [], "why": ""}
    if ear.off or ear.sent + 3 > MAX_REQUESTS_PER_MIX:       # no use without a comparison after it
        record["why"] = f"not asked: {ear.off or 'the listening budget is spent'}"
        return [], record
    prompt = CONSULT.format(
        limit=NAMED_LIMIT, songs=songs, versions=", ".join(versions), catalogue=catalogue,
        facts=json.dumps({k: v for k, v in asdict(f).items() if k not in ("a", "b")}),
        refused="; ".join(f"{r['technique']}: {rules.BY_ID[r['rule']].because}" for r in refused) or "nothing")
    try:
        answer = ear.ask(None, prompt, read_named)
    except NotHeard as exc:
        record["why"] = f"no answer, look_up only: {exc}"
        return [], record
    record["order_advice"] = str(answer.get("order", ""))[:300]       # advice only: nothing reorders the set here
    record["named"] = list(dict.fromkeys(str(i)[:80] for i in answer["ids"]))[:3 * NAMED_LIMIT]
    found, record["invented"] = knowledge.entries(record["named"], limit=len(record["named"]))
    record["not_offered"] = [e.id for e in found if e.id not in offered]
    opened = [e for e in found if e.id in offered][:NAMED_LIMIT]
    record["opened"] = [e.id for e in opened]
    return opened, record


def compare_by_ear(options: list[tuple[str, Shape]], clip: Callable[[Shape], np.ndarray], ear: _Listening, prompt: str,
                   asked: int = 0) -> tuple[int, list, str]:
    """``(index of the version to play, what was heard, why)`` among ``options``, the first being the rulebook's choice.
    Each later version meets the winner so far. Any failure returns the rulebook's choice."""
    heard: list[dict] = []
    options = options[:MAX_CANDIDATES]
    if len(options) < 2:
        return 0, heard, "only one version is possible here"
    if ear.deaf:
        return 0, heard, f"chosen from facts and knowledge, not by ear: {ear.deaf}"
    if ear.off:
        return 0, heard, f"not heard: {ear.off}"
    best, clips = 0, {}
    try:
        for k in range(1, len(options)):
            if asked + 2 > MAX_REQUESTS_PER_JOIN or ear.sent + 2 > MAX_REQUESTS_PER_MIX:
                return best, heard, "the listening budget is spent"
            for i in (best, k):
                if i not in clips:
                    clips[i] = clip(options[i][1])
            round_: list[dict] = []
            heard.append({"champion": options[best][0], "challenger": options[k][0], "answers": round_})
            before = ear.sent
            wins = ear.compare(clips[best], clips[k], prompt, round_)
            asked += ear.sent - before
            if wins:
                best = k
    except NotHeard as exc:
        return 0, heard, f"not heard, the rulebook's choice stays: {exc}"
    except Exception as exc:     # noqa: BLE001 - a version that cannot be rendered never costs the mix
        log.warning("join not compared: %s: %s", type(exc).__name__, exc)
        return 0, heard, f"not compared, the rulebook's choice stays: {type(exc).__name__}: {exc}"
    return best, heard, ("won in both orders" if best else "no other version won in both orders: the rulebook's choice stays")


# --------------------------------------------------------------------------- the set
def think(decks: list[Deck], *, hear: Callable[..., tuple[dict, int]] = hear_gemini, allowed=frozenset(),
          regular_only: bool = True, rate: int = SAMPLE_RATE, overlap: int = 8, clip: Callable[..., np.ndarray] = join_clip,
          plan: Callable[..., tuple] | None = None, owner_heard: bool = False, hear_rebuilds: bool = False,
          **chooser_args) -> tuple[list[Deck], list[Shape], dict]:
    """``(decks, shapes, account)`` in the shape of ``chooser.plan_transitions``, which it starts from. The account is the
    chooser's, its rows saying what plays, plus ``dj_mind``: one written entry per join."""
    allowed = frozenset(allowed)
    if unknown := allowed - set(EXTRAS):
        raise ValueError(f"unknown technique: {sorted(unknown)}; only {', '.join(EXTRAS)} can be allowed")
    if allowed and regular_only:
        raise ValueError("an extra technique cannot be allowed while only the regular transition plays")
    decks, shapes, acct = (plan or chooser.plan_transitions)(decks, rate=rate, **chooser_args)
    blocked = owner_gate.refusal(owner_heard, new_audio=True, hear_rebuilds=hear_rebuilds) or ""
    shapes, ear = list(shapes), _Listening(hear, rate, blocked)
    previous: list[str] = []          # what the rulebook's set history sees: the extras are long blends to it
    played: list[str] = []
    bass_run = 0
    notes = []
    mixer = None
    if regular_only:
        shapes = [md.REGULAR] * (len(decks) - 1)
        try:
            mixer = mixer_would(decks, rate, overlap)
        except Exception as exc:     # noqa: BLE001 - the render will say what is wrong with these decks
            log.warning("could not ask the mixer about the joins: %s: %s", type(exc).__name__, exc)
    for k, row in enumerate(acct["joins"]):
        a, b = decks[k], decks[k + 1]
        note = {"join": k, "from": a.name, "to": b.name, "facts": {}, "symptoms": {}, "entries": [], "candidates": [], "heard": []}
        name = row["chosen"]
        if regular_only:
            try:
                name = _regular_join(row, note, a, b, shapes, k, played, mixer[k] if mixer else None, ear, rate, overlap, clip)
            except Exception as exc:     # noqa: BLE001 - one join never costs the others, nor the mix
                log.exception("the DJ step failed on join %d: the regular transition plays as it is", k)
                name = "regular"
                row.update(chosen=name, family=md.REGULAR.family, bass_in_bars=0, semitones=0)
                note.update(choice=name, why=f"failed, the regular transition plays as it is: {type(exc).__name__}: {exc}")
            if not note.get("served", True):
                log.warning("join %d %s -> %s: the regular transition cannot serve this pair as asked: %s", k, a.name, b.name,
                            "; ".join(note["not_served_because"]))
        elif "facts" not in row or name == md.TEMPO_CUT.technique:
            note.update(choice=name, why="nothing else can play here" if "facts" in row else "no facts for this join")
        else:
            try:
                name = _one_join(row, note, k, a, b, shapes, previous, played, bass_run, acct, ear, allowed, rate, overlap, clip)
            except Exception as exc:     # noqa: BLE001 - one join never costs the others, nor the mix
                log.exception("the DJ step failed on join %d: the chooser's pick plays", k)
                note.update(choice=name, why=f"failed, the chooser's pick plays: {type(exc).__name__}: {exc}")
        notes.append(note)
        played.append(name)
        previous.append("long_blend" if name in EXTRA_SHAPES or name in REGULAR_VERSIONS else name)
        bass_run = bass_run + 1 if shapes[k].bass_in_bars else 0
        log.info("join %d %s -> %s: %s (%s)", k, a.name, b.name, name, note["why"])
    acct["family_counts"] = {fam: sum(s.family == fam for s in shapes) for fam in sorted({s.family for s in shapes})}
    acct["bass_held_joins"] = f"{sum(s.bass_in_bars > 0 for s in shapes)} of {len(shapes)}"
    acct["dj_mind"] = {"allowed": sorted(allowed), "regular_only": regular_only, "requests": ear.sent, "joins": notes,
                       "not_served": [n["join"] for n in notes if not n.get("served", True)],
                       "not_heard": blocked,
                       "note": (f"Chosen from facts and knowledge, no audio sent: {blocked}." if blocked else
                                "A listening model's preference between two renders of a join, not an acceptance by ear.")}
    return decks, shapes, acct


def _listen(f: rules.JoinFacts, found: dict, refused: list, options: list, a: Deck, b: Deck, allowed: frozenset,
            ear: _Listening, rate: int, overlap: int, clip) -> tuple:
    """Reads the pool for this join and compares ``options`` by ear: ``(best, heard, why, entry ids, reading, styles)``."""
    styles = styles_of((a, b))
    named, read = [], {"offered": 0, "named": [], "opened": [], "invented": [], "not_offered": [], "why": "nothing to compare"}
    before = ear.sent
    if len(options) > 1:
        songs = "; ".join(f"{side}: {d.bpm:g} BPM, key {d.info.get('camelot') or 'not known'}, kind {', '.join(styles_of((d,))) or 'not known'}"
                          for side, d in (("leaving", a), ("next", b)))
        named, read = consult(ear, f, songs, refused, [n for n, _ in options[:MAX_CANDIDATES]], allowed)
    ids, text = advice(found, styles=styles, allowed=allowed, named=named)
    prompt = QUESTION.format(gap=GAP_S, measured=_measured(f, found), advice=text)
    best, heard, why = compare_by_ear(options, lambda s: clip(a, b, s, rate=rate, overlap=overlap), ear, prompt, ear.sent - before)
    for comparison in heard:                 # only ids that were really in front of it count as cited
        for answer in comparison["answers"]:
            answer["cites"] = [i for i in answer["cites"] if i in ids]
    return best, heard, why, ids, read, styles


def _facts_of(row: dict) -> tuple[dict, rules.JoinFacts]:
    facts = dict(row["facts"])
    if facts.get("clash_shift"):
        facts["clash_shift"] = tuple(facts["clash_shift"])
    return facts, rules.JoinFacts(**facts)


def _regular_join(row: dict, note: dict, a: Deck, b: Deck, shapes: list, k: int, played: list, would: tuple | None,
                  ear: _Listening, rate: int, overlap: int, clip) -> str:
    """Join ``k`` when only the regular transition plays: says whether it can serve the pair, then picks among its versions."""
    cannot = []
    if would and would[0] != "regular":
        cannot.append(f"the mixer cannot blend these two and will cut ({would[0].replace('_', ' ')})")
    elif would and would[1] < overlap:
        cannot.append(f"the mixer shortens the overlap to {would[1]} bars so that two voices never meet")
    f = _facts_of(row)[1] if "facts" in row else None
    against = objections(f) if f else []
    cannot += [f"{o['rule']}: {o['reason']}" for o in against]
    if cannot and f:
        cannot.append(f"measured: {_pair_numbers(f)}")
    note.update(served=not cannot, not_served_because=cannot, mixer_plays=would and {"technique": would[0], "bars": would[1]})
    name, shape = "regular", md.REGULAR
    if f is None:
        note.update(choice=name, why="no facts for this join")
    else:
        used = {n: played.count(n) for n in set(played)}
        options = sorted(REGULAR_VERSIONS.items(), key=lambda v: (bool(played) and v[0] == played[-1], used.get(v[0], 0)))
        if would and would[0] != "regular":
            options = [("regular", md.REGULAR)]          # a cut: there is no blend to choose within
        found = symptoms(f, against)
        best, heard, why, ids, read, styles = _listen(f, found, against, options, a, b, frozenset(), ear, rate, overlap, clip)
        name, shape = options[best]
        note.update(knowledge=read, symptoms=found, styles=list(styles), entries=ids, candidates=[n for n, _ in options],
                    refused=against, heard=heard, choice=name, why=why)
    shapes[k] = shape
    reason = "The regular transition." if not cannot else "Regular transition asked, not possible as described: " + "; ".join(cannot)
    row.update(chosen="regular", variant=name, rule="dj_mind", reason=reason, family=shape.family, bass_in_bars=0, semitones=0)
    return name


def _one_join(row: dict, note: dict, k: int, a: Deck, b: Deck, shapes: list, previous: list, played: list, bass_run: int,
              acct: dict, ear: _Listening, allowed: frozenset, rate: int, overlap: int, clip) -> str:
    """Decides join ``k``: writes ``note``, puts the shape in ``shapes``, updates the chooser's row, returns what plays."""
    facts, f = _facts_of(row)
    decision = rules.decide(f, rules.SetState(previous=tuple(previous), total_joins=len(acct["joins"]), want=acct.get("targets", rules.LONG_PLAY),
                                              rejected=tuple(row.get("rejected_by_dry_run") or ())))
    refused = [{"technique": t, "rule": r} for t, r in decision.refused.items()]
    found = symptoms(f, refused)
    used = {n: played.count(n) for n in set(played)}
    options = candidates(decision, f, a, b, allowed=allowed, used=used, last=played[-1] if played else None, bass_run=bass_run)
    chosen_shape = shapes[k]
    # a pitch the chooser applied to the incoming deck holds for every version of this join
    options = [(n, replace(s, semitones=chosen_shape.semitones, bed_harmony_out=chosen_shape.bed_harmony_out)
                if chosen_shape.semitones else s) for n, s in options]
    best, heard, why, ids, read, styles = _listen(f, found, refused, options, a, b, allowed, ear, rate, overlap, clip)
    note.update(knowledge=read, facts={x: facts[x] for x in ("gap_pct", "entry_db", "exit_line_clean", "b_has_line", "clash", "clash_trusted", "bed_coupling")},
                symptoms=found, styles=list(styles), entries=ids, candidates=[n for n, _ in options[:MAX_CANDIDATES]],
                also_possible=[n for n, _ in options[MAX_CANDIDATES:]], refused=refused)
    name, shape = options[best]
    shapes[k] = shape
    note.update(heard=heard, choice=name, why=why)
    if name != row["chosen"]:
        reason = (f"{name.replace('_', ' ').capitalize()} won the listening comparison in both orders." if best
                  else decision.reason)
        row.update(rulebook_chose=row["chosen"], chosen=name, rule="dj_mind" if best else decision.rule, reason=reason)
    row.update(family=shape.family, bass_in_bars=shape.bass_in_bars, semitones=shape.semitones)
    return name
