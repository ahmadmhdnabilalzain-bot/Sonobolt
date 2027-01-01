"""The taste gate (board row 12, DJAI-703): a remix reaches the customer only when the listener, asked in words, takes its drop
for the same song.

* ``know(material, ask)``: before the plan, the original heard passage by passage.
* ``gate(run_folder, song_folder, ask)``: after the run. Candidates for the drop's lead (the song's own recorded hook first) are
  rendered in the full mix and each heard beside the original; the first that passes becomes the remix. When none passes,
  nothing is delivered and ``text`` says so for the customer.
* ``exam(manifest, ask)``: the gate's own test on clips whose truth is known; it says which questions to keep.

Every question is put twice: a pair in both orders, a single clip two ways round. A claim counts only when both agree; anything
else is "not judged", which is never a pass. Each run carries planted clips: the original itself, an unrelated made tune and
our own drop with a wrong lead. If the listener takes a planted wrong one for the song, or turns the original away, the run is
void. No marks are asked and no candidate fails on an instrument's name.

Limits: the listener is weak (it hears mono at 16 kHz, names instruments loosely, and did not notice a missing bass). It judges
taste and likeness only and never stands in for the measured checks.

    python -m djai.lean.producer.taste know SONG_FOLDER --out DIR
    python -m djai.lean.producer.taste gate RUN_FOLDER SONG_FOLDER
    python -m djai.lean.producer.taste exam MANIFEST.json --out DIR [--plant]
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
from . import hearing, sound_registry

GATING = ("same_song", "same_family", "belongs", "not_generic", "hits")
MOST_S, LEAST_S = 15.0, 5.0        # one clip; two of them and the gap stay under the 40 s that has timed out
QUIET_DB = -50.0
UNDER_DB = -9.0                    # the instrument under the recorded hook (the lead's trial)
INSTRUMENT, SYNTH = "string.qanun", "lead.pluck"
WRONG_LEAD = [[1, 1, 3, "F#4", 0.9], [1, 5, 3, "A#4", 0.9], [1, 9, 3, "C5", 0.9], [1, 13, 3, "G#4", 0.9], [2, 1, 6, "E5", 0.9], [2, 9, 6, "D5", 0.9]]
REFUSAL = ("We could not make a remix of this song that passes our listening check, so nothing is delivered. "
           "You can try another song.")
NOT_JUDGED = "The listening check could not be completed, so nothing is delivered yet. Please try again later."

PAIRS = {
    "same_song": "Is the {cand} recording the same song as the {orig} one, remixed with new drums and instruments? Listen for the same tune or the same singer.",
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


def own_hook(score: dict, material) -> dict | None:
    """The score with the drops led by the song's own recording: its instrument where there is one, a loop of the singer where
    the written score has none there."""
    drops = _drops(score)
    out = _without_lead(score, drops)
    instrument = _tune(material, "riff", "hook") if "melody" in material.parts else None
    sung = _tune(material, "sung", "hook", "verse")
    added = []
    if instrument:
        added.append({"name": "own_hook", "part": "melody", "role": "lead", "play": _takes(instrument[1]["from"], instrument[1]["bars"], drops)})
    if "voice" in material.parts and sung and not _voice_in(out, drops):
        added.append({"name": "own_voice_loop", "part": "voice", "play": _takes(sung[1]["from"], sung[1]["bars"], drops)})
    if not added:
        return None
    out["tracks"] += added
    return out


def candidates(score: dict, material) -> list[tuple[str, dict]]:
    """``(name, score)`` in the order of preference."""
    out = []
    own = own_hook(score, material)
    if own:
        out.append(("the song's own hook", own))
        tune = _tune(material, "riff", "hook")
        if tune and INSTRUMENT in sound_registry.sounds():
            under = copy.deepcopy(own)
            under["tracks"].append({"name": "under_hook", "sound": INSTRUMENT, "level": UNDER_DB,
                                    "play": [{"tune": tune[0], "from": a, "to": b} for a, b in _drops(score)]})
            out.append(("the song's own hook with an instrument under it", under))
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


def gate(out: str | Path, folder: str | Path, ask, *, studio=None, extra: tuple = (), questions: tuple[str, ...] = GATING) -> dict:
    """The run in ``out`` heard and decided: ``{"ok", "verdict": "passed" | "refused" | "not judged" | "not listened", "chosen",
    "why", "text" (for the customer), "rows", "requests", "usd"}``, also written to ``out/taste.json``. When another candidate
    than the written score passes, it is rendered whole into ``best_score.json`` and ``remix.flac``; the former are kept as
    ``*.before_gate.*``. ``extra``: more ``(name, score)`` candidates, tried after the song's own hook."""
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
    tried = candidates(score, material)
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
def _clip(path: Path, seconds, rate: int | None = None) -> tuple[np.ndarray, int]:
    x, sr = sf.read(path, dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if seconds:
        x = x[int(seconds[0] * sr):int(seconds[1] * sr)]
    if rate and sr != rate:
        x, sr = soxr.resample(x, sr, rate).astype(np.float32), rate
    return x[:int(MOST_S * sr)], sr


def _planted(cases: list[dict]) -> list[dict]:
    """For every good case: another song's remix beside this original, and this remix under a loud wrong tune."""
    good = [c for c in cases if c["truth"] == "good"]
    out = []
    for i, case in enumerate(good):
        clip, rate = case["audio"]
        other = good[(i + 1) % len(good)]["audio"][0] if len(good) > 1 else hearing._decoy(rate, len(clip))
        out.append({**case, "id": f"{case['id']}-unrelated", "truth": "bad", "bad_on": ["same_song"], "audio": (other, rate)})
        t = np.arange(len(clip)) / rate
        notes = 440.0 * 2 ** ((np.array([-3, 1, 3, -1, 7, 5])[(t * 4).astype(int) % 6]) / 12)
        phase = 2 * np.pi * np.cumsum(notes) / rate
        lead = sum(np.sin(k * phase) / k for k in range(1, 6)).astype(np.float32)
        lead *= 10 ** ((rms_db(clip) + 3 - rms_db(lead)) / 20)
        out.append({**case, "id": f"{case['id']}-wrong-lead", "truth": "bad", "bad_on": ["same_family", "belongs"], "audio": (clip + lead, rate)})
    return out


def exam(manifest: str | Path, ask, *, plant: bool = False, questions: tuple[str, ...] = GATING) -> dict:
    """The gate on clips whose truth is known. ``manifest``: a JSON list of ``{"id", "original": file, "clip": file, "truth":
    "good" | "bad", "bad_on": [questions a bad one should fail], "original_s": [a, b], "clip_s": [a, b]}``, files beside it.
    A question is kept when it is right more often than a coin on the good cases and on the bad ones; the gate is then scored
    with the kept questions. ``plant``: add an unrelated song and a wrong lead for every good case."""
    manifest = Path(manifest)
    cases = json.loads(manifest.read_text(encoding="utf-8"))
    for c in cases:
        original, rate = _clip(manifest.parent / c["original"], c.get("original_s"))
        c["audio"] = (_clip(manifest.parent / c["clip"], c.get("clip_s"), rate)[0], rate)
        c["against"] = original
    if plant:
        cases += _planted(cases)
    usd = getattr(ask, "usd", 0.0)
    rows = [{"id": c["id"], "truth": c["truth"], "bad_on": c.get("bad_on", []), "said": judge(c["audio"][0], c["against"], ask, c["audio"][1], questions)}
            for c in cases]
    table, kept = {}, []
    for q in questions:
        good = [r["said"][q] for r in rows if r["truth"] == "good"]
        bad = [r["said"][q] for r in rows if r["truth"] == "bad" and q in r["bad_on"]]
        right = sum(v is True for v in good), sum(v is False for v in bad)
        answered = sum(v is not None for v in good), sum(v is not None for v in bad)
        table[q] = {"right": sum(right), "answered": sum(answered), "asked": len(good) + len(bad), "right_on_good": f"{right[0]} of {len(good)}",
                    "right_on_bad": f"{right[1]} of {len(bad)}"}
        if all(n and hit * 2 > n for hit, n in zip(right, answered)):
            kept.append(q)
    verdicts = [(r["truth"], bool(kept) and passes(r["said"], tuple(kept))) for r in rows]
    for row, (_, passed) in zip(rows, verdicts):
        row["passed"] = passed
    good, bad = [p for t, p in verdicts if t == "good"], [p for t, p in verdicts if t == "bad"]
    return {"rows": rows, "questions": table, "kept": kept, "cases": len(rows), "right": sum(good) + sum(not p for p in bad),
            "good_passed": f"{sum(good)} of {len(good)}", "bad_failed": f"{sum(not p for p in bad)} of {len(bad)}",
            "usd": round(getattr(ask, "usd", 0.0) - usd, 5)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.producer.taste")
    ap.add_argument("what", choices=("know", "gate", "exam"))
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--out", help="folder outside the repository for answers and the spending record (gate: the run folder)")
    ap.add_argument("--cap-usd", type=float, default=20.0, help="a stop against a runaway loop; the real cost is printed")
    ap.add_argument("--plant", action="store_true")
    args = ap.parse_args(argv)
    keep = Path(args.paths[0] if args.what == "gate" else args.out or ".")
    if any((p / ".git").exists() for p in (keep.resolve(), *keep.resolve().parents)):
        ap.error("answers and audio are not kept inside a Git repository: give --out elsewhere")
    ask = hearing.from_environment(keep, args.cap_usd)
    if args.what == "know":
        got = know(Studio().load(args.paths[0]), ask)
        print(got["text"])
    elif args.what == "gate":
        got = gate(args.paths[0], args.paths[1], ask)
        print(json.dumps({k: v for k, v in got.items() if k != "rows"}, indent=1))
        for row in got["rows"]:
            print(f"  {row['name']:<52} {'pass' if row['passed'] else 'no  '}  {row['said']}")
    else:
        got = exam(args.paths[0], ask, plant=args.plant)
        (keep / "exam_result.json").write_text(json.dumps(got, indent=1), encoding="utf-8")
        print(json.dumps({k: v for k, v in got.items() if k != "rows"}, indent=1))
        for row in got["rows"]:
            print(f"  {row['id']:<24} {row['truth']:<5} {'pass' if row['passed'] else 'fail'}  {row['said']}")
    print(ask.account())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
