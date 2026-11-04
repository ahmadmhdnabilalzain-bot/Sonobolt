"""What reference lyrics do not settle: published label names and words they do not hold."""
from __future__ import annotations

from ..lyrics import drop_hallucinations
from .asr_lines import VOCABLES, pseudo_lines
from .tokens import tokenize

# published section kinds (``lyrics_ref.section_kind``) -> structure labels
REF_KIND_LABEL = {"verse": "verse", "prechorus": "prechorus", "chorus": "chorus", "postchorus": "postchorus",
                  "bridge": "bridge", "intro": "intro", "outro": "outro", "refrain": "verse", "inst": "verse",
                  "other": "verse"}
SPLICE_MIN_WORDS = 6      # this many sung words in a >= 2-bar gap of the reference lines are lines of their own
SPLICE_WEAK_MATCH = 0.4   # a line of untimed lyrics matched this weakly is not evidence it was sung


def splice_unreferenced(lines: list[dict], words: list[dict], env: tuple | None, bar_s: float) -> list[dict]:
    """Reference lyrics describe another edit as often as this file ("any track"): what
    Whisper hears outside the reference lines still counts. Stretches of >= ``SPLICE_MIN_WORDS``
    words in a >= 2-bar gap between lines become ASR lines (``pseudo_lines``; 37's last chorus,
    which LRCLIB does not hold); fewer words sung straight on from a line extend its end (a
    repeated tail "that you decide"). Lines of untimed lyrics matched under
    ``SPLICE_WEAK_MATCH`` lose their timing first (a stray "fire" is no line)."""
    for ln in lines:
        if ln["source"] == "asr" and ln.get("t_ref") is None and ln["match_ratio"] < SPLICE_WEAK_MATCH:
            ln.update(onset=None, end=None, source=None)
    ws = [w for w in drop_hallucinations(words) if w.get("p", 1) >= 0.3 and tokenize(w["word"])]
    timed = sorted((ln for ln in lines if ln["onset"] is not None), key=lambda ln: ln["onset"])
    new = []
    for k, ln in enumerate(timed):
        hi = timed[k + 1]["onset"] if k + 1 < len(timed) else float("inf")
        gap = [w for w in ws if ln["end"] < w["start"] < hi - 0.1]
        # sung straight on: this line's tail (vocables may open the next section: "whoa oh ..." not in the lyrics)
        while gap and gap[0]["start"] - ln["end"] <= 0.5 * bar_s and not set(tokenize(gap[0]["word"])) <= VOCABLES:
            ln["end"] = float(gap.pop(0)["end"])
        if len(gap) >= SPLICE_MIN_WORDS and gap[-1]["end"] - gap[0]["start"] >= 2 * bar_s:
            heard = pseudo_lines(gap, env=env)
            if sum(len(x["tokens"]) for x in heard) >= SPLICE_MIN_WORDS:
                new += [{k2: v for k2, v in x.items() if k2 not in ("cls", "rep_chorus", "prechorus_hint")}
                        for x in heard]
    if not new:
        return lines
    return _merge_timed(lines, new)


def _merge_timed(lines: list[dict], new: list[dict]) -> list[dict]:
    """Insert ``new`` by time; untimed reference lines stay right after their predecessor."""
    out = list(lines)
    for ln in sorted(new, key=lambda x: x["onset"]):
        k = max((i for i, x in enumerate(out) if x["onset"] is not None and x["onset"] <= ln["onset"]), default=-1)
        out.insert(k + 1, ln)
    return out
