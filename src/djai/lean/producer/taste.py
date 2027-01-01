"""The taste gate (board row 12, DJAI-703): a remix reaches the customer only when the listener, asked in words, takes its drop
for the same song.

* ``know(material, ask)``: before the plan, the original heard passage by passage.
* ``gate(run_folder, song_folder, ask)``: after the run. Candidates for the drop's lead (the song's own recorded hook first) are
  rendered in the full mix and each heard beside the original; the first that passes becomes the remix. When none passes,
  nothing is delivered and ``text`` says so for the customer.
* ``exam(folder, result, ask)``: the gate's own test on released, refused and planted clips, with its pass rules fixed.

Every question is put twice: a pair in both orders, a single clip two ways round. A claim counts only when both agree; anything
else is "not judged", which is never a pass. Each run carries planted clips: the original itself, an unrelated made tune and
our own drop with a wrong lead. If the listener takes a planted wrong one for the song, or turns the original away, the run is
void. No marks are asked and no candidate fails on an instrument's name.

Limits: the listener is weak (it hears mono at 16 kHz, names instruments loosely, and did not notice a missing bass). It judges
taste and likeness only and never stands in for the measured checks.

    python -m djai.lean.producer.taste know SONG_FOLDER --out DIR
    python -m djai.lean.producer.taste gate RUN_FOLDER SONG_FOLDER
    python -m djai.lean.producer.taste exam EXAM_FOLDER RESULT.json [--repeats 3] [--dry-run]
"""
from __future__ import annotations

import argparse
import copy
import json
import shutil
from collections import Counter
from pathlib import Path

import numpy as np
import soundfile as sf
import soxr

from ..loudness import rms_db
from . import hearing

try:
    from . import instrument_fit                  # the instruments builder's choice of recorded instruments for the song's tune
except ImportError:
    instrument_fit = None

GATING = ("same_song", "remixed", "same_family", "belongs", "not_generic", "hits")
MOST_S, LEAST_S = 15.0, 5.0        # one clip; two of them and the gap stay under the 40 s that has timed out
QUIET_DB = -50.0
SYNTH = "lead.pluck"
WRONG_LEAD = [[1, 1, 3, "F#4", 0.9], [1, 5, 3, "A#4", 0.9], [1, 9, 3, "C5", 0.9], [1, 13, 3, "G#4", 0.9], [2, 1, 6, "E5", 0.9], [2, 9, 6, "D5", 0.9]]
REFUSAL = ("We could not make a remix of this song that passes our listening check, so nothing is delivered. "
           "You can try another song.")
NOT_JUDGED = "The listening check could not be completed, so nothing is delivered yet. Please try again later."

PAIRS = {
    "same_song": "Is the {cand} recording the same song as the {orig} one, remixed with new drums and instruments? Listen for the same tune or the same singer.",
    "remixed": ("Is the {cand} recording a new dance remix of the {orig} one, with new drums or new instruments, rather than the same recording "
                "again?"),
    "same_family": ("Do the {cand} recording and the {orig} one belong to the same family of music, by region and tradition (for example Arabic, "
                    "Indian, Western pop, Western trance), even if one of them is a dance remix?"),
    "belongs": ("Listen to the instrument or sound that carries the tune in the {cand} recording. Does it belong to the music of the {orig} one? "
                "Answer no if it sounds foreign to it."),
}
HITS = "Which of the two recordings hits harder, with more energy and weight, as a dance drop should?"
GENERIC = (("Does the music in this recording sound generic, like a factory preset anyone could use?", False),
           ("Does the music in this recording sound made for this song, with a character of its own?", True))
KNOW = (hearing.HEAD + '{"family": "the family of music, e.g. Arabic pop", "region": "the region or tradition", "carrier": "what carries the tune '
        'here: the singer, or which instrument", "own_hook": "yes or no: does an instrumental figure return here", "singback": "yes or no: '
        'would people sing this part back"}')
KNOW_KEYS = ("family", "region", "carrier", "own_hook", "singback")


# ------------------------------------------------------------------------------------------------------- asking
def _fits(x: np.ndarray, rate: int) -> bool:
    """A clip worth sending: long enough, not over the most, and not silence. A clip at a wrong rate shows here."""
    return LEAST_S <= len(x) / rate <= MOST_S + 0.01 and rms_db(x) > QUIET_DB


def _level(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    target = min(rms_db(a), rms_db(b))
    return tuple(x * 10 ** ((target - rms_db(x)) / 20) for x in (a, b))


def _paired(ask, clip, original, rate: int, question: str) -> bool | None:
    """One pair question in both orders: True only when both say the good thing about the candidate."""
    got = []
    for first, second, cand in ((original, clip, "second"), (clip, original, "first")):
        head = f"One file holds two recordings, the first and the second, with {hearing.GAP_S:g} second of silence between them. "
        if question == "hits":
            prompt = head + HITS + ' Answer with one JSON object and nothing else: {"answer": "1" or "2" or "neither", "why": "a few words"}'
        else:
            prompt = (head + PAIRS[question].format(cand=cand, orig="first" if cand == "second" else "second")
                      + ' Answer with one JSON object and nothing else: {"answer": "yes or no", "why": "a few words"}')
        said = (hearing._ask(ask, hearing._joined(first, second, rate), rate, prompt, "answer") or {}).get("answer")
        if question == "hits":
            word = str(said).strip().lower()
            got.append(None if word not in ("1", "2", "neither") else word == ("2" if cand == "second" else "1"))
        else:
            got.append(hearing._yes(said))
    return got[0] if got[0] == got[1] else None


def _alone(ask, clip, rate: int) -> bool | None:
    got = []
    for question, good in GENERIC:
        prompt = f'Listen to the file. {question} Answer with one JSON object and nothing else: {{"answer": "yes or no", "why": "a few words"}}'
        said = hearing._yes((hearing._ask(ask, clip, rate, prompt, "answer") or {}).get("answer"))
        got.append(None if said is None else said == good)
    return got[0] if got[0] == got[1] else None


def judge(clip: np.ndarray, original: np.ndarray, ask, rate: int, only: tuple[str, ...] = GATING) -> dict:
    """``question -> True (good), False (bad) or None (not judged)`` for a candidate clip beside the original, at one loudness."""
    clip, original = (hearing._mono(x)[:int(MOST_S * rate)] for x in (clip, original))
    if not (_fits(clip, rate) and _fits(original, rate)):
        return dict.fromkeys(only)
    one, two = _level(clip, original)
    return {q: _alone(ask, one, rate) if q == "not_generic" else _paired(ask, one, two, rate, q) for q in only}


def passes(said: dict, questions: tuple[str, ...] = GATING) -> bool:
    return all(said.get(q) is True for q in questions)


# ------------------------------------------------------------------------------------------------------- the song
def original_clip(material) -> np.ndarray:
    """The part of the original a drop is set beside: its chorus, else where its hook is."""
    chorus = next((a for kind, a, _ in hearing._sections(material) if kind == "chorus"), None)
    at = chorus if chorus is not None else hearing._hook_bar(material)
    n = hearing.cut_bars(material.bpm)
    return hearing._recording(material, at, at + n)[:int(MOST_S * material.rate)]


def know(material, ask) -> dict:
    """The original passage by passage, before the plan: ``{"family", "region", "own_hook_bars", "singback_bars", "passages",
    "text"}``. Family and region are what most passages said."""
    rate, n, rows = material.rate, hearing.cut_bars(material.bpm), []
    for a in range(1, material.bars + 1, n):
        clip = hearing._recording(material, a, min(a + n, material.bars + 1))[:int(MOST_S * rate)] if ask is not None else np.zeros(0)
        if not _fits(clip, rate):
            continue
        got = hearing._ask(ask, clip, rate, KNOW, *KNOW_KEYS)
        if got is not None:
            rows.append({"from": a, "carrier": hearing._words(got["carrier"], 60), "family": hearing._words(got["family"], 60),
                         "region": hearing._words(got["region"], 60), "own_hook": hearing._yes(got["own_hook"]),
                         "singback": hearing._yes(got["singback"])})
    if not rows:
        why = "no ears were given" if ask is None else ask.off or "the listener gave no usable answer"
        return {"family": None, "region": None, "own_hook_bars": [], "singback_bars": [], "passages": [],
                "text": f"NOT HEARD: {why}. Nobody has listened to the original."}
    most = {key: Counter(r[key] for r in rows).most_common(1)[0] for key in ("family", "region")}
    hooks, sung = [r["from"] for r in rows if r["own_hook"]], [r["from"] for r in rows if r["singback"]]
    text = "\n".join([
        "THE ORIGINAL, HEARD PASSAGE BY PASSAGE (a lead from a listening model, not a verdict; measured facts outrank it)",
        f"family: {most['family'][0]} ({most['family'][1]} of {len(rows)} passages); region: {most['region'][0]} ({most['region'][1]} of {len(rows)})",
        f"an instrumental figure returns around song bars: {', '.join(map(str, hooks)) or 'none heard'}",
        f"people would sing back around song bars: {', '.join(map(str, sung)) or 'none heard'}",
        *(f"song bar {r['from']}: carried by {r['carrier']}" for r in rows)])
    return {"family": most["family"][0], "region": most["region"][0], "own_hook_bars": hooks, "singback_bars": sung, "passages": rows, "text": text}


# ------------------------------------------------------------------------------------------------------- candidates
def _drops(score: dict) -> list[tuple[float, float]]:
    found = [(s["from"], s["to"]) for s in score.get("sections") or [] if s.get("kind") == "drop"]
    if found:
        return found
    loudest = max(score.get("sections") or [{"from": 1, "to": score["bars"] + 1}], key=lambda s: s.get("energy", 0))
    return [(loudest["from"], loudest["to"])]


def _is_lead(track: dict) -> bool:
    return (str(track.get("sound", "")).startswith("lead.") or track.get("role") == "lead" or track.get("part") in ("melody", "lead", "music")
            or any("tune" in p for p in track.get("play") or []))


def _outside(play: dict, drops: list) -> list[dict]:
    """What is left of one play when the drops are taken out of it."""
    if "take" in play:
        return [] if any(a <= play["at"] < b for a, b in drops) else [play]
    pieces = [(play["from"], play["to"])]
    for a, b in drops:
        pieces = [piece for lo, hi in pieces for piece in ((lo, min(hi, a)), (max(lo, b), hi)) if piece[0] < piece[1]]
    return [{**play, "from": lo, "to": hi} for lo, hi in pieces]


def _without_lead(score: dict, drops: list) -> dict:
    out = copy.deepcopy(score)
    for track in out["tracks"]:
        if _is_lead(track):
            track["play"] = [left for play in track["play"] for left in _outside(play, drops)]
    gone = {t["name"] for t in out["tracks"] if not t["play"]}
    out["tracks"] = [t for t in out["tracks"] if t["name"] not in gone]
    for bus in (out.get("buses") or {}).values():
        bus["tracks"] = [n for n in bus["tracks"] if n not in gone]
    out["buses"] = {k: v for k, v in (out.get("buses") or {}).items() if v["tracks"]}
    if not out["buses"]:
        del out["buses"]
    return out


def _tune(material, *names) -> tuple[str, dict] | None:
    return next(((n, material.tunes[n]) for n in names if n in (material.tunes or {})), None)


def _takes(bar: float, bars: float, drops: list) -> list[dict]:
    """The song's bars ``bar`` on, round and round over every drop."""
    out = []
    for a, b in drops:
        at = a
        while at < b:
            n = min(bars, b - at)
            out.append({"take": [bar, bar + n], "at": at})
            at += n
    return out


def _voice_in(score: dict, drops: list) -> bool:
    return any(t.get("part") in ("voice", "backing") and "take" in p and any(p["at"] < b and p["at"] + p["take"][1] - p["take"][0] > a for a, b in drops)
               for t in score["tracks"] for p in t["play"])


def _figure(material) -> tuple[float, float] | None:
    """``(song bar, bars)`` of the song's instrumental figure; None where the material holds none."""
    figure = getattr(material, "figure", None)
    if figure and figure.get("part") == "melody" and figure.get("take"):
        return figure["take"][0], figure["take"][1] - figure["take"][0]
    tune = _tune(material, "riff", "hook")
    return None if tune is None else (tune[1]["from"], tune[1]["bars"])


def own_hook(score: dict, material) -> dict | None:
    """The score with the drops led by the song's own recording: its instrument where there is one, a loop of the singer where
    the written score has none there."""
    drops = _drops(score)
    out = _without_lead(score, drops)
    figure = _figure(material) if "melody" in material.parts else None
    sung = _tune(material, "sung", "hook", "verse")
    added = []
    if figure:
        added.append({"name": "own_hook", "part": "melody", "role": "lead", "play": _takes(*figure, drops)})
    if "voice" in material.parts and sung and not _voice_in(out, drops):
        added.append({"name": "own_voice_loop", "part": "voice", "play": _takes(sung[1]["from"], sung[1]["bars"], drops)})
    if not added:
        return None
    out["tracks"] += added
    return out


def candidates(score: dict, material, originals: tuple[str, ...] = ()) -> list[tuple[str, dict]]:
    """``(name, score)`` in the order of preference: the recorded hook alone, then with each recorded instrument that fits it
    laid under, then the score as written. ``originals``: the instruments heard in the song."""
    out = []
    own = own_hook(score, material)
    if own:
        out.append(("the song's own hook", own))
        fits = instrument_fit.best(material, originals) if instrument_fit else []
        for fit in fits:
            under = copy.deepcopy(own)
            under["tracks"].append({"name": "under_hook", "sound": fit["sound"], "values": fit["values"],
                                    "play": [{**fit["play"], "from": a, "to": b} for a, b in _drops(score)]})
            out.append((f"the song's own hook with {fit['sound']} under it", under))
    return [*out, ("as written", score)]


def wrong_lead(score: dict) -> dict:
    """The planted bad one: the drop's lead replaced by a loud tune that is not the song's."""
    drops = _drops(score)
    out = _without_lead(score, drops)
    out["tracks"].append({"name": "planted_wrong_lead", "sound": SYNTH, "level": 3,
                          "play": [{"notes": WRONG_LEAD, "bars": 2, "from": a, "to": b} for a, b in drops]})
    return out


# ------------------------------------------------------------------------------------------------------- the gate
class Studio:
    def load(self, folder):
        from . import material

        return material.load(folder)

    def render(self, score, material, bars=None):
        from . import render

        return render.render(score, material, bars=bars)


def gate(out: str | Path, folder: str | Path, ask, *, studio=None, extra: tuple = (), originals: tuple[str, ...] = (),
         questions: tuple[str, ...] = GATING) -> dict:
    """The run in ``out`` heard and decided: ``{"ok", "verdict": "passed" | "refused" | "not judged" | "not listened", "chosen",
    "why", "text" (for the customer), "rows", "requests", "usd"}``, also written to ``out/taste.json``. When another candidate
    than the written score passes, it is rendered whole into ``best_score.json`` and ``remix.flac``; the former are kept as
    ``*.before_gate.*``. ``extra``: more ``(name, score)`` candidates, tried after the song's own hook. ``originals``: the
    instruments heard in the song (``know``'s carriers), for the choice of one to lay under the hook."""
    out, studio = Path(out), studio or Studio()
    had = (getattr(ask, "requests", 0), getattr(ask, "usd", 0.0))

    def done(verdict: str, why: str, chosen: str | None = None, rows: list = ()) -> dict:
        result = {"ok": verdict == "passed", "verdict": verdict, "chosen": chosen, "why": why, "rows": list(rows),
                  "text": "" if verdict == "passed" else REFUSAL if verdict == "refused" else NOT_JUDGED,
                  "requests": getattr(ask, "requests", 0) - had[0], "usd": round(getattr(ask, "usd", 0.0) - had[1], 5)}
        (out / "taste.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
        return result

    if ask is None:
        return done("not listened", "no ears were given")
    material = studio.load(folder)
    score = json.loads((out / "best_score.json").read_text(encoding="utf-8"))
    a, b = _drops(score)[0]
    window = (a, min(b, a + hearing.cut_bars(score["bpm"])))
    original, rate, rows = original_clip(material), material.rate, []

    def played(s: dict) -> np.ndarray:
        got = studio.render(s, material, bars=window)
        x = hearing._mono(got.mix)
        return x if got.rate == rate else soxr.resample(x, got.rate, rate).astype(np.float32)

    def heard(name: str, make, only: tuple) -> dict:
        try:
            said = judge(make(), original, ask, rate, only)
        except Exception as exc:  # noqa: BLE001 - a candidate that cannot be played is not judged, and the others still are
            said, name = dict.fromkeys(only), f"{name} (could not be played: {type(exc).__name__}: {exc})"
        rows.append({"name": name, "said": said, "passed": passes(said, only)})
        return said

    kick = hearing._decoy_kick(rate, len(original), material.bpm)
    good = heard("planted: the original itself", lambda: original + kick, tuple(q for q in ("same_song", "same_family", "belongs") if q in questions))
    other = heard("planted: an unrelated tune", lambda: hearing._decoy(rate, len(original)), ("same_song",))
    wrong = heard("planted: a wrong lead", lambda: played(wrong_lead(score)), ("same_song",))
    if other["same_song"] or wrong["same_song"]:
        return done("not judged", "the run is void: the listener took a planted wrong one for the song", rows=rows)
    if False in good.values():
        return done("not judged", "the run is void: the listener turned the planted original away", rows=rows)
    tried = candidates(score, material, originals)
    tried = [*tried[:-1], *extra, tried[-1]]
    said = [heard(name, lambda s=s: played(s), questions) for name, s in tried]
    chosen = next(((name, s) for (name, s), got in zip(tried, said) if passes(got, questions)), None)
    if chosen is None:
        if any(False in got.values() for got in said):
            return done("refused", "no candidate passed", rows=rows)
        return done("not judged", ask.off or "the listener gave no agreeing answer on any candidate", rows=rows)
    name, winner = chosen
    if winner != score:
        full = studio.render(winner, material)
        for file in ("best_score.json", "remix.flac"):
            if (out / file).is_file() and not (out / file.replace(".", ".before_gate.", 1)).is_file():
                shutil.copy(out / file, out / file.replace(".", ".before_gate.", 1))
        (out / "best_score.json").write_text(json.dumps(winner, indent=1), encoding="utf-8")
        sf.write(out / "remix.flac", full.mix, full.rate)
    return done("passed", f"{name} passed", name, rows)


# ------------------------------------------------------------------------------------------------------- the exam
KINDS = {"released": True, "refused": False, "between": None}        # what the gate should say of each
EXAM_DB = -18.0                                                      # every clip is heard at one level, so that level cannot decide
USD_A_REQUEST = 0.0023                                               # measured by the lead on 1 January 2027: 7 questions, US$0.016
WEAK = ("What is weak or wrong in the {cand} recording compared with the {orig} one? Name up to three things in plain words.")
REASONS = {"tune": ("tune", "melody", "match", "different song", "not the same"), "instrument": ("instrument", "synth", "sound", "preset", "lead", "timbre"),
           "taste": ("generic", "cheap", "preset", "bland", "taste", "feel"), "kick": ("kick",), "build": ("build", "dry", "short", "riser", "transition"),
           "bass": ("bass", "low end", "bottom", "thin"), "mix": ("mix", "master", "muddy", "harsh", "clarity", "balance", "distort")}
CRITERIA = ("every released remix passes", "every refused one fails", "every refused one names a reason near what the owner said",
            "the original against itself never passes as a remix", "a released remix beside the wrong original is not taken for the same song")


def _reasons(text: str) -> set[str]:
    low = text.lower()
    return {name for name, words in REASONS.items() if any(w in low for w in words)}


class _Listening:
    """One repeat of the exam: the same questions asked anew (a kept answer would be no second opinion), what is said kept."""

    def __init__(self, ask, number: int):
        self.ask, self.suffix = ask, f" This is listening number {number + 1}." if number else ""
        self.texts: list[str] = []

    @property
    def off(self):
        return getattr(self.ask, "off", "")

    def __call__(self, mono, rate, prompt, accept=None):
        text = self.ask(mono, rate, prompt + self.suffix, accept=accept)
        self.texts.append(text)
        return text


def _weak(listening, clip, original, rate: int) -> list[str]:
    """What the listener says is wrong with the remix, asked in both orders: open words."""
    out = []
    for first, second, cand in ((original, clip, "second"), (clip, original, "first")):
        prompt = (f"One file holds two recordings, the first and the second, with {hearing.GAP_S:g} second of silence between them. "
                  + WEAK.format(cand=cand, orig="first" if cand == "second" else "second")
                  + ' Answer with one JSON object and nothing else: {"weak": ["a few words", "..."]}')
        got = hearing._ask(listening, hearing._joined(first, second, rate), rate, prompt, "weak") or {}
        out += [hearing._words(w, 120) for w in (got.get("weak") if isinstance(got.get("weak"), list) else [got.get("weak")]) if w]
    return out


def _read_exam(folder: Path) -> list[dict]:
    """The exam's cases with their clips: ``{"id", "kind", "original", "remix", "original_drop_s", "remix_drop_s", "store",
    "owner_said"}``; ``ValueError`` says what is wrong in the folder."""
    cases = json.loads((folder / "exam.json").read_text(encoding="utf-8"))
    for c in cases:
        name = c.get("id", "?")
        if c.get("kind") not in KINDS:
            raise ValueError(f"{name}: kind is one of {', '.join(KINDS)}")
        for side in ("original", "remix"):
            path = (folder / c[side]).resolve()
            if not path.is_relative_to(folder.resolve()):
                raise ValueError(f"{name}: {side} lies outside the folder")
            x, rate = sf.read(path, dtype="float32", always_2d=True)
            a, b = c[f"{side}_drop_s"]
            if not 0 <= a < b or b > len(x) / rate + 0.5:
                raise ValueError(f"{name}: {side}_drop_s {a} to {b} runs past the end of {len(x) / rate:.1f} s")
            piece = x.mean(axis=1)[int(a * rate):int(min(b, a + MOST_S) * rate)]
            if len(piece) < LEAST_S * rate:
                raise ValueError(f"{name}: {side}_drop_s gives {len(piece) / rate:.1f} s, too short: at least {LEAST_S:g} s")
            c[f"{side}_clip"], c[f"{side}_rate"], c[f"{side}_dbfs"] = piece, rate, round(float(rms_db(piece)), 1)
        rate = c["original_rate"]
        if c["remix_rate"] != rate:
            c["remix_clip"] = soxr.resample(c["remix_clip"], c["remix_rate"], rate).astype(np.float32)
        for side in ("original", "remix"):
            c[f"{side}_clip"] = c[f"{side}_clip"] * 10 ** ((EXAM_DB - rms_db(c[f"{side}_clip"])) / 20)
        c["rate"] = rate
    return cases


def _traps(cases: list[dict]) -> list[dict]:
    """From the released ones, per original: itself against itself, and a remix beside another song's original."""
    released = list({c["original"]: c for c in cases if c["kind"] == "released"}.values())
    out = []
    for i, c in enumerate(released):
        out.append({"id": f"{c['id']}-itself", "trap": "itself", "only": ("same_song", "remixed"), "clip": c["original_clip"],
                    "original": c["original_clip"], "rate": c["rate"]})
        other = released[(i + 1) % len(released)]
        if other is not c:
            wrong = other["original_clip"] if other["rate"] == c["rate"] else soxr.resample(other["original_clip"], other["rate"], c["rate"]).astype(np.float32)
            out.append({"id": f"{c['id']}-wrong-original", "trap": "wrong original", "only": ("same_song",), "clip": c["remix_clip"],
                        "original": wrong, "rate": c["rate"]})
    return out


def _most(values: list) -> bool | None:
    return True if values.count(True) * 2 > len(values) else False if values.count(False) * 2 > len(values) else None


def exam(folder: str | Path, result: str | Path, ask, *, repeats: int = 3, dry_run: bool = False, say=print) -> dict:
    """The gate's own test on a folder of released remixes (which it should pass), refused ones (which it should fail) and ones
    between (only reported), with traps made from the released ones. Each case is heard ``repeats`` times, both orders each
    time; a question holds when most repeats say so. The pass rules are ``CRITERIA`` and are not tuned on the outcome. Only
    ``folder`` is read (and the answers this command itself kept before); ``result`` holds ids and numbers, no file names."""
    folder, result = Path(folder), Path(result)
    cases = _read_exam(folder)
    traps = _traps(cases)
    open_words = [c for c in cases if c["kind"] != "released"]
    alone = len(GENERIC) * ("not_generic" in GATING)
    planned = repeats * (len(cases) * (2 * (len(GATING) - ("not_generic" in GATING)) + alone) + 2 * len(open_words)
                         + sum(2 * len(t["only"]) for t in traps))
    cost = {"requests_planned": planned, "before_usd_estimate": round(planned * USD_A_REQUEST, 2)}
    say(f"{len(cases)} cases and {len(traps)} traps, {repeats} times each: {planned} requests, about US${cost['before_usd_estimate']:.2f} "
        f"(at US${USD_A_REQUEST} a request; the real cost is printed after).")
    say("The gate passes the exam when: " + "; ".join(CRITERIA) + ".")
    said = {"cases": [], "traps": [], "criteria": list(CRITERIA), "repeats": repeats, "cost": cost,
            "note": f"a small exam: {sum(c['kind'] == 'released' for c in cases)} released and {sum(c['kind'] == 'refused' for c in cases)} "
                    "refused; reasons are matched by keywords, so read the words"}
    if dry_run:
        say("Dry run: every file and drop time was read; nothing is sent.")
        return said
    had = (getattr(ask, "requests", 0), getattr(ask, "usd", 0.0))

    def heard(clip, original, rate, only) -> tuple[list[dict], list]:
        takes = [_Listening(ask, k) for k in range(repeats)]
        return [judge(clip, original, t, rate, only) for t in takes], takes

    for c in cases:
        runs, takes = heard(c["remix_clip"], c["original_clip"], c["rate"], GATING)
        questions = {q: {"value": _most([r[q] for r in runs]), "answers": [r[q] for r in runs]} for q in GATING}
        passed = all(v["value"] is True for v in questions.values())
        row = {"id": c.get("id"), "kind": c["kind"], "questions": questions, "passed": passed,
               "dbfs": {"original": c["original_dbfs"], "remix": c["remix_dbfs"]}}
        if c["kind"] != "released":
            weak = [w for t in takes for w in _weak(t, c["remix_clip"], c["original_clip"], c["rate"])]
            named, owner = _reasons(" ; ".join(weak)), _reasons(str(c.get("owner_said", "")))
            row.update(weak=weak, reasons_named=sorted(named), reasons_owner=sorted(owner), near=bool(named & owner))
        said["cases"].append(row)
        say(f"  {c.get('id'):<14} {c['kind']:<9} {'pass' if passed else 'fail'}")
    for t in traps:
        runs, _ = heard(t["clip"], t["original"], t["rate"], t["only"])
        values = {q: _most([r[q] for r in runs]) for q in t["only"]}
        # itself: it must not pass as a remix. The wrong original: it must be said not to be the same song.
        held = values.get("remixed") is not True if t["trap"] == "itself" else values["same_song"] is False
        said["traps"].append({"id": t["id"], "trap": t["trap"], "said": values, "held": held})
    of = lambda rows, ok: f"{sum(map(ok, rows))} of {len(rows)}"                                       # noqa: E731
    released = [r for r in said["cases"] if r["kind"] == "released"]
    refused = [r for r in said["cases"] if r["kind"] == "refused"]
    itself = [t for t in said["traps"] if t["trap"] == "itself"]
    wrong = [t for t in said["traps"] if t["trap"] == "wrong original"]
    said["summary"] = {"released_passed": of(released, lambda r: r["passed"]), "refused_failed": of(refused, lambda r: not r["passed"]),
                       "refused_with_a_reason_near_the_owner_s": of(refused, lambda r: r["near"]),
                       "original_against_itself_refused": of(itself, lambda t: t["held"]), "wrong_original_told_apart": of(wrong, lambda t: t["held"]),
                       "between": [f"{r['id']}: {'passed' if r['passed'] else 'failed'}" for r in said["cases"] if r["kind"] == "between"]}
    said["exam_passed"] = bool(released and refused) and all(r["passed"] for r in released) and all(not r["passed"] and r["near"] for r in refused) \
        and all(t["held"] for t in said["traps"])
    said["per_question"] = {
        q: {"released_said_yes": of(released, lambda r: r["questions"][q]["value"] is True),
            "refused_said_no": of(refused, lambda r: r["questions"][q]["value"] is False),
            "answers_agreed": round(float(np.mean([v is not None for r in said["cases"] for v in r["questions"][q]["answers"]])), 2)}
        for q in GATING}
    cost.update(requests=getattr(ask, "requests", 0) - had[0], after_usd=round(getattr(ask, "usd", 0.0) - had[1], 4))
    result.write_text(json.dumps(said, indent=1), encoding="utf-8")
    say(json.dumps(said["summary"], indent=1))
    for q, row in said["per_question"].items():
        say(f"  {q:<12} released yes {row['released_said_yes']}, refused no {row['refused_said_no']}, orders agreed {row['answers_agreed']:.0%}")
    say(f"{'PASSED' if said['exam_passed'] else 'NOT PASSED'}. Cost: {cost['requests']} requests, US${cost['after_usd']:.4f} "
        f"(before the run: about US${cost['before_usd_estimate']:.2f}). Written to {result.name}.")
    return said


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.producer.taste")
    ap.add_argument("what", choices=("know", "gate", "exam"))
    ap.add_argument("paths", nargs="+", help="know SONG_FOLDER; gate RUN_FOLDER SONG_FOLDER; exam EXAM_FOLDER RESULT.json")
    ap.add_argument("--out", help="know: a folder outside the repository for the answers and the spending record")
    ap.add_argument("--cap-usd", type=float, default=20.0, help="a stop against a runaway loop; the real cost is printed")
    ap.add_argument("--repeats", type=int, default=3, help="exam: how often each case is heard")
    ap.add_argument("--dry-run", action="store_true", help="exam: read and check the folder, say the price, send nothing")
    args = ap.parse_args(argv)
    if len(args.paths) != (1 if args.what == "know" else 2):
        ap.error({"know": "know SONG_FOLDER", "gate": "gate RUN_FOLDER SONG_FOLDER", "exam": "exam EXAM_FOLDER RESULT.json"}[args.what])
    keep = Path(args.paths[0]) if args.what == "gate" else Path(args.paths[1]).resolve().parent if args.what == "exam" else Path(args.out or ".")
    if any((p / ".git").exists() for p in (keep.resolve(), *keep.resolve().parents)):
        ap.error("answers and audio are not kept inside a Git repository: give a place outside it")
    ask = hearing.from_environment(keep, args.cap_usd)
    if args.what == "know":
        print(know(Studio().load(args.paths[0]), ask)["text"])
    elif args.what == "gate":
        got = gate(args.paths[0], args.paths[1], ask)
        print(json.dumps({k: v for k, v in got.items() if k != "rows"}, indent=1))
        for row in got["rows"]:
            print(f"  {row['name']:<52} {'pass' if row['passed'] else 'no  '}  {row['said']}")
    else:
        exam(args.paths[0], args.paths[1], ask, repeats=args.repeats, dry_run=args.dry_run)
    print(ask.account())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
