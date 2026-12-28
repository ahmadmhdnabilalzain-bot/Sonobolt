"""The DJ's own passage beside the same kind of passage of the owner's reference mix (DJAI-643): his ears must name the worse one and
say why.

``compare(kind, mine, reference, rate, ask)`` sends both to the listening model as one clip, at one loudness, twice, once in each
order, and never says which is which. Only what it says in both orders counts: ``yours``, ``reference`` or ``same``; anything else is
``not sure``. ``figures`` puts the course of level, low end and attacks through both beside it.

The reference is private research data: it is read from a folder outside this repository (``load``: ``passages.json``
``{"file", "passages": [{"kind", "from_s", "to_s"}]}``), and nothing of it is written anywhere but the caller's own folder. Its figures
are shown, never made a limit: a mix that only matches numbers is what failed before.

    python -m djai.lean.booth.beside KIND MIX FROM_S TO_S REFERENCE_FOLDER      (sends audio to the listening model: two paid requests
                                                                                 for each reference passage of the kind)

THE EAR CAN ONLY REJECT. On a sample the owner had refused it was right on one passage of three: the change he called off in all aspects
came out as "cannot tell", and the opening as better than the reference (28 December 2026, docs/research/AI-EAR.md). So "yours is worse"
in both orders sends a passage back, and nothing it says is ever a yes: that is the owner's.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

from .. import ear_audit, reviewer

Ask = reviewer.Ask
KINDS = {"opening": "the opening of a DJ mix: a scratch, then the beat comes in",
         "word_change": "a change from one song to the next that hangs on a word",
         "change": "a change from one song to the next",
         "blend": "a change from one song to the next by blending them",
         "scratched_change": "a change from one song to the next with a scratch",
         "vocal_loop": "a change where a looped voice of one song runs over the start of the next",
         "beat_drop": "a place where the beat is taken away and comes back",
         "ending": "the end of a DJ mix"}
WORSE = {"yours": "YOURS IS WORSE", "reference": "THE REFERENCE IS WORSE", "same": "NO DIFFERENCE HEARD", "not sure": "YOUR EARS CANNOT TELL"}
NO_YES = "This ear can only reject. That it did not is no sign of quality: it has let through what the owner refused."
STEP_S = 0.5            # the course is read in steps this long
LOW_HZ = 150.0
QUESTION = """You are a demanding club DJ. One clip holds two recordings with {gap:g} s of silence between them. Each is {what}. They are \
matched in overall loudness, so do not judge which is louder; do judge how level, beat and energy run on INSIDE each.

First say for each recording what happens, with times in seconds from its own start. Then say which is the worse piece of DJ work: 1, 2, \
or 0 when they are of the same quality. Judge: does the beat carry on without a stumble, do level and energy carry the listener through, \
does the hand sound like a hand, does it sound finished. Do not choose for the style or the songs. For the worse one name up to three \
reasons, the heaviest first, each with its time.

JSON only: {{"heard":{{"1":"...","2":"..."}},"worse":0,"why":[{{"at_s":0.0,"what":"..."}}]}}"""


def load(folder: str | Path) -> tuple[dict[str, list[np.ndarray]], int]:
    """``({kind: [mono passages]}, rate)``. Refuses a folder inside a Git repository."""
    from .. import audio_io
    import soundfile as sf

    folder = Path(folder).resolve()
    if any((p / ".git").exists() for p in (folder, *folder.parents)):
        raise ValueError("the reference is private: keep its folder outside any Git repository")
    record = json.loads((folder / "passages.json").read_text(encoding="utf-8"))
    audio, rate = sf.read(str(folder / record["file"]), dtype="float32", always_2d=True)
    mono, out = np.asarray(audio_io.to_mono(audio), np.float32), {}
    for p in record["passages"]:
        if p["kind"] not in KINDS:
            raise ValueError(f"no kind of passage called {p['kind']!r}: {', '.join(KINDS)}")
        piece = mono[int(p["from_s"] * rate):int(p["to_s"] * rate)]
        if not len(piece) or len(piece) > reviewer.MAX_CLIP_S * rate:
            raise ValueError(f"a passage is inside the file and at most {reviewer.MAX_CLIP_S:g} s long: {p}")
        out.setdefault(p["kind"], []).append(piece)
    return out, rate


def _read(data: dict) -> dict:
    return _checked(json.loads(re.search(r"\{.*\}", data["choices"][0]["message"]["content"], re.S).group(0)))


def _checked(answer) -> dict:
    """``answer`` when it says what it heard in both and names a side with a reason; else ``ValueError``."""
    heard = answer.get("heard") if isinstance(answer, dict) else None
    if not isinstance(heard, dict) or not all(str(heard.get(k) or "").strip() for k in ("1", "2")):
        raise ValueError("no word on what happens in both: nothing shows that it listened")
    worse, why = answer.get("worse"), answer.get("why")
    if type(worse) is not int or worse not in (0, 1, 2):
        raise ValueError("no choice between the two")
    why = [w for w in why if isinstance(w, dict) and str(w.get("what") or "").strip()] if isinstance(why, list) else []
    if worse and not why:
        raise ValueError("a worse one without a reason")
    return {"heard": heard, "worse": worse, "why": why}


def _named(text: str, mine_at: int) -> str:
    """"recording 1" in the listener's words, as yours or the reference."""
    return re.sub(r"\b(?:recording|clip|number)\s*#?([12])\b",
                  lambda m: "yours" if int(m.group(1)) == mine_at else "the reference", str(text), flags=re.I)[:300]


def _once(kind: str, mine: np.ndarray, reference: np.ndarray, rate: int, mine_at: int, ask: Ask) -> dict:
    pair = [mine, reference] if mine_at == 1 else [reference, mine]
    clip = np.concatenate([pair[0], np.zeros(int(reviewer.GAP_S * rate), np.float32), pair[1]])
    answer, sent = ask(ear_audit.wav_bytes(clip, rate, 0.0, len(clip) / rate), QUESTION.format(gap=reviewer.GAP_S, what=KINDS[kind]), _read)
    try:
        answer = _checked(answer)
    except ValueError as exc:
        raise reviewer.NotHeard(str(exc), sent) from exc
    worse = "same" if not answer["worse"] else "yours" if answer["worse"] == mine_at else "reference"
    return {"worse": worse, "sent": sent, "heard": {("yours" if int(k) == mine_at else "reference"): _named(answer["heard"][k], mine_at)
                                                  for k in ("1", "2")},
            "why": [{"at_s": w.get("at_s"), "what": _named(w["what"], mine_at)} for w in answer["why"][:3]]}


def compare(kind: str, mine: np.ndarray, reference: np.ndarray, rate: int, ask: Ask = reviewer.ask_model) -> dict:
    """``{worse, why, heard, requests, text}``. Two requests. Raises ``reviewer.NotHeard`` when an answer cannot be used."""
    if kind not in KINDS:
        raise ValueError(f"no kind of passage called {kind!r}: {', '.join(KINDS)}")
    longest = int(reviewer.MAX_CLIP_S * rate)
    if not 0 < len(mine) <= longest or not 0 < len(reference) <= longest:
        raise ValueError(f"a passage is at most {reviewer.MAX_CLIP_S:g} s long, and not empty")
    a, b = reviewer.matched([np.asarray(mine, np.float32), np.asarray(reference, np.float32)], rate)
    rounds = [_once(kind, a, b, rate, at, ask) for at in (1, 2)]
    said = {r["worse"] for r in rounds}
    worse = said.pop() if len(said) == 1 else "not sure"
    why = [w for r in rounds for w in r["why"]] if worse in ("yours", "reference") else []
    out = {"worse": worse, "why": why, "heard": [r["heard"] for r in rounds], "said": [r["worse"] for r in rounds],
           "requests": sum(r["sent"] for r in rounds)}
    return {**out, "text": text(kind, out) + "\n" + figures(a, b, rate)}


def rejected(result: dict) -> bool:
    """Whether the ear found his the worse one in both orders. The only answer of it that counts."""
    return result["worse"] == "yours"


def text(kind: str, result: dict) -> str:
    lines = [f"BESIDE THE REFERENCE ({kind}; asked in both orders, without saying which is whose): {WORSE[result['worse']]}"]
    if result["worse"] == "not sure":
        lines.append(f"one order: {result['said'][0]} worse; the other order: {result['said'][1]} worse. That is no judgement")
    if not rejected(result):
        lines.append(NO_YES)
    lines += [f"- why, at {w['at_s']} s: {w['what']}" for w in result["why"]]
    lines += [f"heard in {whose} ({k}): {h[whose]}" for whose in ("yours", "reference") for k, h in enumerate(result["heard"], 1)]
    return "\n".join(lines)


def course(x: np.ndarray, rate: int) -> list[tuple[float, float, float]]:
    """``(level, low end, attacks)`` of each step: the first two in dB against the passage's own loudest step, attacks as the mean rise
    of the spectrum against the passage's own mean."""
    import librosa

    n = int(STEP_S * rate)
    steps = [x[k:k + n] for k in range(0, len(x) - n + 1, n)]
    if not steps:
        return []
    freq, window = np.fft.rfftfreq(n, 1 / rate), np.hanning(n)
    power = [np.abs(np.fft.rfft(s * window)) ** 2 for s in steps]
    whole, low = (10 * np.log10([p[pick].sum() + 1e-12 for p in power]) for pick in (freq >= 20, (freq >= 20) & (freq < LOW_HZ)))
    rise = librosa.onset.onset_strength(y=np.asarray(x, np.float32), sr=rate, hop_length=512)
    each = [float(rise[int(k * n / 512):max(int((k + 1) * n / 512), int(k * n / 512) + 1)].mean()) for k in range(len(steps))]
    mean = max(float(np.mean(each)), 1e-9)
    return [(max(a - whole.max(), -60.0), max(b - low.max(), -60.0), c / mean) for a, b, c in zip(whole, low, each)]


def figures(mine: np.ndarray, reference: np.ndarray, rate: int) -> str:
    """The course of both, a line a figure. Facts to look at, not targets: other songs, another tempo."""
    out = [f"HOW IT RUNS, a figure every {STEP_S:g} s (level and low end in dB under its own loudest moment, attacks against its own mean; "
           "look at the shape, do not aim at the numbers)"]
    for name, x in (("yours", mine), ("reference", reference)):
        rows = course(x, rate)
        for label, k, form in (("level", 0, "{:.0f}"), ("low end", 1, "{:.0f}"), ("attacks", 2, "{:.1f}")):
            out.append(f"{name}, {label}: " + " ".join(form.format(r[k]) for r in rows))
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    import argparse

    import soundfile as sf

    from .. import audio_io

    parser = argparse.ArgumentParser(description="Put a passage of a mix beside the reference's of the same kind.")
    parser.add_argument("kind", choices=sorted(KINDS))
    parser.add_argument("mix", type=Path)
    parser.add_argument("from_s", type=float)
    parser.add_argument("to_s", type=float)
    parser.add_argument("reference", type=Path)
    a = parser.parse_args(argv)
    known, rate = load(a.reference)
    audio, own = sf.read(str(a.mix), dtype="float32", always_2d=True)
    if own != rate or a.kind not in known:
        parser.error(f"the reference runs at {rate} samples a second (the mix at {own}) and holds: {', '.join(sorted(known))}")
    mine = np.asarray(audio_io.to_mono(audio), np.float32)[int(a.from_s * rate):int(a.to_s * rate)]
    results = [compare(a.kind, mine, passage, rate) for passage in known[a.kind]]
    print("\n\n".join(r["text"] for r in results))
    return 2 if any(map(rejected, results)) else 0


if __name__ == "__main__":
    raise SystemExit(main())
