"""Dev only: how well does our ASR hear a song, measured against a reference lyric. Numbers out, never lyric text.

Input is the output of ``structure.align_lines`` (reference lines, each tied to the ASR token span it matched) and the
ASR words it was run on. For lines matched on ASR evidence (``source == "asr"``) the reference tokens are compared with
the ASR tokens inside the line's span:

* word error rate = (substitutions + deletions + insertions) / reference tokens, word-level edit distance over folded
  tokens, summed over the matched lines;
* recall on listed explicit tokens = of the reference occurrences of those tokens in matched lines, the share the ASR
  span also contains (per line, counted as a multiset).

Limits: only lines the aligner matched are scored (a line it could not find counts in ``coverage``, not in the error
rate), so the WER is optimistic where coverage is low. The reference is a crowd-sourced third-party text (dev use,
LRCLIB off in production), so a reference error counts as an ASR error. Explicit occurrences are few per song; read
``n_ref_occurrences`` before trusting ``recall``. The explicit list is a file of one token per line supplied by the
caller; this tool ships none.

Output: a JSON file / stdout of numbers and counts only. Token strings, lines and words are never written.

    python tools/lyrics/asr_vs_ref.py --track-dir work/tracks/01 --explicit-list explicit.txt --out report.json
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from djai.lean.structure.tokens import clean_words, fold        # noqa: E402


def edit_distance(ref: list[str], hyp: list[str]) -> int:
    """Word-level Levenshtein distance."""
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        cur = [i]
        for j, h in enumerate(hyp, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h)))
        prev = cur
    return prev[-1]


def explicit_set(tokens) -> set[str]:
    """Folded token set from a list of words (the caller's list file or a literal list)."""
    return {f for f in (fold(str(t).strip()) for t in tokens) if f}


def compare(lines: list[dict], words: list[dict], explicit_tokens=()) -> dict:
    """Numbers for one song. ``lines``/``words`` as for ``align_lines`` (the words are the ones it was given)."""
    wtok = clean_words(words)
    explicit = explicit_set(explicit_tokens)
    n_ref = n_err = n_scored = 0
    occ = hit = 0
    for ln in lines:
        if ln.get("source") != "asr" or ln.get("w_first") is None or ln.get("w_last") is None:
            continue
        ref = list(ln["tokens"])
        hyp = [w["tok"] for w in wtok[ln["w_first"]:ln["w_last"] + 1]]
        n_scored += 1
        n_ref += len(ref)
        n_err += edit_distance(ref, hyp)
        if explicit:
            have = Counter(hyp)
            for tok, n in Counter(t for t in ref if t in explicit).items():
                occ += n
                hit += min(n, have.get(tok, 0))
    out = {"lines": len(lines), "lines_scored": n_scored,
           "coverage": round(n_scored / len(lines), 4) if lines else 0.0,
           "n_ref_tokens": n_ref, "n_errors": n_err,
           "wer": round(n_err / n_ref, 4) if n_ref else None}
    if explicit:
        out.update({"explicit_listed": len(explicit), "n_ref_occurrences": occ, "n_recalled": hit,
                    "recall": round(hit / occ, 4) if occ else None})
    return out


def numbers_only(report: dict) -> dict:
    """Refuse anything but numbers / None (a guard so no lyric text reaches an output file)."""
    for k, v in report.items():
        if not (v is None or (isinstance(v, (int, float)) and not isinstance(v, bool))):
            raise ValueError(f"report field {k!r} is not a number")
    return report


def run(track_dir: str | Path, explicit_list: str | Path | None = None, *, dice_gate: float | None = None) -> dict:
    """Reference from ``<track>/lyrics_ref.json`` (cache, no network), words from ``asr.json``."""
    from djai.lean.lyrics_ref import reference_lines
    from djai.lean.structure.alignment import align_lines

    d = Path(track_dir)
    ref = json.loads((d / "lyrics_ref.json").read_text(encoding="utf-8"))
    asr = next((d / n for n in ("asr_mvsep.json", "asr.json") if (d / n).exists()), None)
    if asr is None or not ref.get("found"):
        raise SystemExit("needs lyrics_ref.json (found) and asr.json in the track folder")
    words = json.loads(asr.read_text(encoding="utf-8")).get("words", [])
    lines, info = align_lines(reference_lines(ref), words, gate=dice_gate)
    tokens = Path(explicit_list).read_text(encoding="utf-8").split() if explicit_list else ()
    rep = compare(lines, words, tokens)
    if info.get("rejected"):
        rep["rejected_text_gate"] = 1
    if info.get("dice") is not None:
        rep["dice"] = info["dice"]
    return numbers_only(rep)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--track-dir", required=True)
    ap.add_argument("--explicit-list", help="text file of explicit tokens (whitespace separated)")
    ap.add_argument("--out", help="write the numbers here (JSON)")
    a = ap.parse_args(argv)
    rep = run(a.track_dir, a.explicit_list)
    text = json.dumps(rep, indent=1)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
