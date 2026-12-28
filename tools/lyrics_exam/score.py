"""Marking an answer file against the truth (DJAI-569). The pass mark is in ``docs/LYRICS-EXAM.md``.

An answer: ``{"match": bool, "sections": [{"label", "start_s", "end_s", "sure": bool}],
"words": [{"start_s", "text", "sure": bool}]}``, ``match`` saying the looked-up lyrics belong to the file.
"""
from __future__ import annotations

import argparse
import json
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

from .truth import token

STEP = 0.1


def _label_at(sections: list, t: float) -> str | None:
    return next((n for a, b, n in sections if a <= t < b), None)


def one(row: dict, answer: dict | None) -> dict:
    """Counts for one file; a missing answer finds nothing."""
    answer = answer or {}
    got = [(float(s["start_s"]), float(s["end_s"]), s["label"], bool(s.get("sure"))) for s in answer.get("sections", [])]
    plain = [(a, b, n) for a, b, n, _ in got]
    out: dict = {"match": bool(answer.get("match"))}

    grid = np.arange(0, row["seconds"], STEP)
    told = [(t, _label_at(row["sections"], t)) for t in grid]
    judged = [(t, n) for t, n in told if n and n != "other"]
    out["label_time"] = len(judged)
    out["label_right"] = sum(_label_at(plain, t) == n for t, n in judged)

    borders = [s[0] for s in row["sections"][1:]]
    mine = [a for a, *_ in got if a > 0.05]
    off = [min((abs(t - m) for m in mine), default=1e9) for t in borders]
    out["borders"], out["found_beat"] = len(borders), sum(d <= row["beat_s"] for d in off)
    out["found_bar"] = sum(d <= row["bar_s"] for d in off)
    out["claimed"] = len(mine)
    out["claimed_right"] = sum(min((abs(m - t) for t in borders), default=1e9) <= row["bar_s"] for m in mine)

    truth = sorted((w for w in row["words"] if w[4] >= 0), key=lambda w: (w[1], w[0] is None) if w[0] is None else (w[0], 0))
    if any(w[0] is None for w in truth):
        truth = [w for w in row["words"] if w[4] >= 0]              # already in line order
    said = sorted(answer.get("words", []), key=lambda w: w["start_s"])
    matcher = SequenceMatcher(None, [w[2] for w in truth], [token(w["text"]) for w in said], autojunk=False)
    errors, signed, wrong_sure, right_said, found = [], [], 0, set(), 0
    tolerance = row.get("tolerance_s", 0.2)
    for block in matcher.get_matching_blocks():
        for k in range(block.size):
            start = truth[block.a + k][0]
            found += 1
            if start is None:                            # a word without an exact time (made Arabic): found, not timed
                right_said.add(block.b + k)
                continue
            error = abs(said[block.b + k]["start_s"] - start)
            signed.append(said[block.b + k]["start_s"] - start)
            errors.append(error)
            if error <= tolerance:
                right_said.add(block.b + k)
    wrong_sure = sum(bool(w.get("sure")) and i not in right_said for i, w in enumerate(said))
    foreign = [w for w in row["words"] if w[4] < 0]
    out.update(found=found, all_words=len(truth), words=sum(w[0] is not None for w in truth), errors=[round(e, 3) for e in errors], within_100=sum(e <= 0.1 for e in errors),
               within_200=sum(e <= 0.2 for e in errors))
    offset = float(np.median(signed)) if signed else 0.0         # a whole record can sit early or late
    out["offset_s"] = round(offset, 3)
    out["shifted"] = [round(abs(e - offset), 3) for e in signed]
    out["foreign_taken"] = 0
    if foreign or row.get("foreign"):
        lo, hi = row.get("foreign") or (foreign[0][0], foreign[-1][1])
        own = {w[2] for w in truth} - {w[2] for w in foreign}
        out["foreign_taken"] = sum(lo <= w["start_s"] < hi and token(w["text"]) in own and bool(w.get("sure")) for w in said)

    sure = [s for s in got if s[3]]
    bad = 0
    for a, b, name, _ in sure:
        times = [n for t, n in judged if a <= t < b]
        bad += bool(times) and sum(n == name for n in times) * 2 < len(times)
    out.update(sure_sections=len(sure), sections=len(got), sure_sections_wrong=bad,
               sure_words=sum(bool(w.get("sure")) for w in said), said=len(said), sure_words_wrong=wrong_sure)
    return out


def total(rows: list[dict], answers: dict) -> dict:
    """The measures over all files; lyrics of another song are judged on the match alone."""
    def share(a: float, b: float) -> float | None:
        return round(a / b, 3) if b else None

    def summary(part: list[dict]) -> dict:
        got = [one(r, answers.get(r["id"])) for r in part]
        sums = {k: sum(g[k] for g in got) for k in got[0] if k not in ("match", "errors", "offset_s", "shifted")}
        errors = [e for g in got for e in g["errors"]]
        shifted = [e for g in got for e in g["shifted"]]
        timed = sums["words"]
        return {"files": len(part), "label_share": share(sums["label_right"], sums["label_time"]),
                "borders_in_beat": share(sums["found_beat"], sums["borders"]),
                "borders_in_bar": share(sums["found_bar"], sums["borders"]),
                "borders_claimed_right": share(sums["claimed_right"], sums["claimed"]),
                "words_found": share(sums["found"], sums["all_words"]),
                "word_median_s": round(float(np.median(errors)), 3) if errors else None,
                "words_in_100ms": share(sums["within_100"], sums["words"]),
                "words_in_200ms": share(sums["within_200"], sums["words"]),
                "words_in_300ms": share(sum(e <= 0.3 for e in errors), timed),
                "words_in_1s": share(sum(e <= 1.0 for e in errors), timed),
                "offset_removed": {"median_s": round(float(np.median(shifted)), 3) if shifted else None,
                                   "in_300ms": share(sum(e <= 0.3 for e in shifted), timed),
                                   "in_1s": share(sum(e <= 1.0 for e in shifted), timed)},
                "median_file_offset_s": round(float(np.median([abs(g["offset_s"]) for g in got])), 3),
                "right_lyrics_refused": share(sum(not g["match"] for g in got), len(got)),
                "sure_share": share(sums["sure_words"] + sums["sure_sections"], sums["said"] + sums["sections"]),
                "sure_words_wrong": share(sums["sure_words_wrong"], sums["sure_words"]),
                "sure_sections_wrong": share(sums["sure_sections_wrong"], sums["sure_sections"]),
                "foreign_taken_as_own": sums["foreign_taken"]}

    if any("dialect" in r for r in rows) and any("dialect" not in r for r in rows):
        raise ValueError("Arabic and the other songs are never marked together (DJAI-571)")
    right = [r for r in rows if not r["wrong"]]
    wrong = [r for r in rows if r["wrong"]]
    return {"all": summary(right), "editions_only": summary([r for r in right if r["edition"] != "original"] or right),
            "by_edition": {n: summary([r for r in right if r["edition"] == n]) for n in sorted({r["edition"] for r in right})},
            "wrong_lyrics": {"files": len(wrong), "accepted": sum(bool((answers.get(r["id"]) or {}).get("match")) for r in wrong)},
            "by_dialect": {n: summary([r for r in right if r.get("dialect") == n])
                           for n in sorted({r["dialect"] for r in right if "dialect" in r})},
            "unanswered": sum(r["id"] not in answers for r in rows)}


def main() -> None:
    parser = argparse.ArgumentParser(prog="lyrics_exam.score")
    parser.add_argument("--truth", type=Path, required=True)
    parser.add_argument("--answers", type=Path, required=True, help="a folder of <id>.json")
    args = parser.parse_args()
    answers = {p.stem: json.loads(p.read_text()) for p in args.answers.glob("*.json")}
    print(json.dumps(total(json.loads(args.truth.read_text()), answers), indent=1))


if __name__ == "__main__":
    main()
