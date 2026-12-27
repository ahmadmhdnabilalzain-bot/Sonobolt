"""Score a section finder against labelled songs: ``docs/research/SECTIONS-OWN.md``.

    python -m tools.analysis.sections_score --truth TRUTH_DIR --answers answers.csv [--half dev|heldout|all] [--out R.json]

``TRUTH_DIR`` holds ``sections.csv`` and, optionally, ``songs.csv``; it is private and stays outside the repository.

    sections.csv  track_id,start_s,label     one row where each section starts; a last row per song with label ``end``
    songs.csv     track_id,language,half     half = dev | heldout (default dev); language such as ar, en (default unknown)
    answers.csv   track_id,start_s,label     the finder's, the same shape; ``not_sure`` is allowed as a label, and
                                             ``not_sure:a`` for a part it cannot name but knows returns (same letter)

Labels are ``labels.SECTION_LABELS``. Times are seconds or m:ss. Lines starting with # are ignored.

Measures, per song and then the mean over songs, as ``mir_eval.segment`` defines them (checked against it in the tests):
HR.5F and HR3F (section boundaries within 0.5 s and 3 s; also with the first and last boundary dropped, "trim", which is
stricter), PWF (pairwise label agreement) and Sf (normalised conditional entropy), on 0.1 s frames. Precision and recall
per section kind are time shares pooled over the songs. ``not_sure`` is counted apart: it is never a wrong name, it
lowers recall, and for PWF and Sf each such stretch is a kind of its own, unless it carries a letter.

Limits: one labelling per song and no measure of how far two labellers disagree. PWF and Sf compare groupings, not
names: a chorus called "verse" everywhere scores as well as one called "chorus", so read the per-kind table. The published
figures the pass mark quotes come from other songs (Harmonix).

For ``--half heldout`` and ``all`` no song is listed by itself: the held-out half is not to be tuned on.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from . import metrics
from .labels import SECTION_LABELS, LabelError, _rows, norm_id, parse_time

FRAME_S = 0.1
NOT_SURE, END = "not_sure", "end"
PASS = {"hr05": 0.660, "pwf": 0.738, "sf": 0.769}     # All-In-One on Harmonix, arXiv 2307.16425 Table 1
NAMING_PRECISION = 0.80                               # a kind is named only at this precision; our choice
HALVES = ("dev", "heldout")

Song = list[tuple[float, float, str]]                 # (start_s, end_s, label), contiguous from 0


def load_sections(path: Path, *, answers: bool = False) -> dict[str, list[tuple[float, str]]]:
    """``{id: [(start_s, label)]}`` in time order; ``LabelError`` names the line."""
    allowed = {*SECTION_LABELS, END, *((NOT_SURE,) if answers else ())}
    out: dict[str, list] = defaultdict(list)
    for n, row in _rows(Path(path), ("track_id", "start_s", "label")):
        where = f"{Path(path).name} line {n}"
        label = (row["label"] or "").strip().lower().replace("-", "_").replace(" ", "_")
        if label.split(":", 1)[0] not in allowed or (":" in label and not (answers and label.startswith(f"{NOT_SURE}:"))):
            raise LabelError(f"{where}: label {row['label']!r}; one of {', '.join(sorted(allowed))}")
        out[norm_id(row["track_id"])].append((parse_time(row["start_s"], where), label))
    return {k: sorted(v) for k, v in out.items()}


def truth_songs(rows: dict[str, list[tuple[float, str]]]) -> dict[str, Song]:
    """Sections with ends. A song needs an ``end`` row last and starts at 0 (the first section is stretched back to it)."""
    songs = {}
    for key, found in rows.items():
        if len(found) < 2 or found[-1][1] != END or any(label == END for _, label in found[:-1]):
            raise LabelError(f"{key}: the song needs its sections and then one last row labelled {END}")
        starts = [t for t, _ in found]
        if len(set(starts)) != len(starts):
            raise LabelError(f"{key}: two rows at one time")
        songs[key] = [(0.0 if i == 0 else t, starts[i + 1], label) for i, (t, label) in enumerate(found[:-1])]
    return songs


def fit(found: list[tuple[float, str]], duration: float) -> Song:
    """An answer on the truth's own length: cut at its end; time the answer does not cover is ``not_sure``."""
    stop = next((t for t, label in found if label == END), duration)
    rows = [(min(t, duration), label) for t, label in found if label != END and t < min(duration, stop)]
    if not rows or rows[0][0] > 0:
        rows.insert(0, (0.0, NOT_SURE))
    ends = [t for t, _ in rows[1:]] + [min(stop, duration)]
    out = [(t, e, label) for (t, label), e in zip(rows, ends) if e > t]
    if out and out[-1][1] < duration - 1e-9:
        out.append((out[-1][1], duration, NOT_SURE))
    return out


# ------------------------------------------------------------------ the measures
def _f(p: float, r: float) -> float:
    return 0.0 if p + r <= 0 else 2 * p * r / (p + r)


def boundaries(song: Song) -> list[float]:
    return sorted({round(t, 5) for s, e, _ in song for t in (s, e)})


def hit_rate(truth: Song, answer: Song, window: float, trim: bool = False) -> float:
    ref, est = boundaries(truth), boundaries(answer)
    if trim:
        ref, est = ref[1:-1], est[1:-1]
    if not ref or not est:
        return 0.0
    hits = metrics.match_events(ref, est, window)
    return _f(hits / len(est), hits / len(ref))


def frames(song: Song) -> list[str]:
    """The label of each 0.1 s frame, as ``mir_eval`` samples it; each ``not_sure`` stretch gets a name of its own."""
    out, i = [], 0
    for n in range(int(math.floor(song[-1][1] / FRAME_S))):
        t = n * FRAME_S
        while i + 1 < len(song) and song[i + 1][0] <= t + 1e-6:
            i += 1
        out.append(f"{NOT_SURE}#{i}" if song[i][2] == NOT_SURE else song[i][2])      # "not_sure:a" keeps its letter
    return out


def pwf_sf(truth: Song, answer: Song) -> tuple[float, float]:
    ref, est = frames(truth), frames(answer)
    n = min(len(ref), len(est))
    if n < 2:
        return 0.0, 0.0
    ref, est = ref[:n], est[:n]
    joint, by_ref, by_est = Counter(zip(ref, est)), Counter(ref), Counter(est)

    def pairs(counts: Counter) -> float:
        return sum(c * (c - 1) / 2 for c in counts.values())

    both, in_ref, in_est = pairs(joint), pairs(by_ref), pairs(by_est)
    pwf = _f(both / in_est if in_est else 0.0, both / in_ref if in_ref else 0.0)

    def entropy_left(given: Counter, axis: int) -> float:       # H(other | given)
        return -sum(c / n * math.log2(c / given[key[axis]]) for key, c in joint.items())

    under = 1.0 - entropy_left(by_est, 1) / math.log2(len(by_ref)) if len(by_ref) > 1 else 0.0
    over = 1.0 - entropy_left(by_ref, 0) / math.log2(len(by_est)) if len(by_est) > 1 else 0.0
    return pwf, _f(over, under)


def kind_counts(truth: Song, answer: Song) -> dict:
    """Frames: per kind ``right``, ``said`` (answered with it) and ``true``; and ``unsure`` per true kind."""
    out: dict = defaultdict(Counter)
    for want, got in zip(frames(truth), frames(answer)):
        out["true"][want] += 1
        if got.startswith(NOT_SURE):
            out["unsure"][want] += 1
            continue
        out["said"][got] += 1
        out["right"][got] += got == want
    return out


def score_song(truth: Song, answer: Song) -> dict:
    pwf, sf = pwf_sf(truth, answer)
    return {"hr05": hit_rate(truth, answer, 0.5), "hr3": hit_rate(truth, answer, 3.0),
            "hr05_trim": hit_rate(truth, answer, 0.5, True), "hr3_trim": hit_rate(truth, answer, 3.0, True),
            "pwf": pwf, "sf": sf}


def summary(scores: list[dict], counts: list[dict]) -> dict:
    """The means over songs and the per-kind table over their frames."""
    out: dict = {"songs": len(scores)}
    for name in scores[0] if scores else ():
        out[name] = round(sum(s[name] for s in scores) / len(scores), 3)
    total: dict = defaultdict(Counter)
    for one in counts:
        for key, value in one.items():
            total[key].update(value)
    kinds = {}
    for kind in SECTION_LABELS:
        true, said, right = total["true"][kind], total["said"][kind], total["right"][kind]
        if not true and not said:
            continue
        kinds[kind] = {"seconds": round(true * FRAME_S, 1), "precision": round(right / said, 3) if said else None,
                       "recall": round(right / true, 3) if true else None,
                       "not_sure": round(total["unsure"][kind] / true, 3) if true else None,
                       "may_name": bool(said) and right / said >= NAMING_PRECISION}
    frames_true = sum(total["true"].values())
    out["kinds"] = kinds
    out["not_sure_share"] = round(sum(total["unsure"].values()) / frames_true, 3) if frames_true else None
    out["pass"] = {name: out[name] >= mark for name, mark in PASS.items()} if scores else {}
    return out


def evaluate(truth_dir: Path, answers: Path, half: str = "dev") -> dict:
    """``{"all": summary, "by_language": {...}, "songs": {...} (dev only), "missing": [...]}`` for one half."""
    truth = truth_songs(load_sections(Path(truth_dir) / "sections.csv"))
    meta: dict[str, dict] = {}
    listed = Path(truth_dir) / "songs.csv"
    if listed.is_file():
        for n, row in _rows(listed, ("track_id", "language", "half")):
            part = (row["half"] or "dev").strip().lower()
            if part not in HALVES:
                raise LabelError(f"songs.csv line {n}: half {row['half']!r}")
            meta[norm_id(row["track_id"])] = {"language": (row["language"] or "").strip().lower() or "unknown", "half": part}
    found = load_sections(answers, answers=True)
    chosen = {k: v for k, v in truth.items() if half == "all" or meta.get(k, {}).get("half", "dev") == half}
    scores, counts = {}, {}
    for key, song in chosen.items():
        reply = fit(found.get(key, []), song[-1][1])              # a song with no answer is all "not sure", not skipped
        scores[key], counts[key] = score_song(song, reply), kind_counts(song, reply)
    languages = sorted({meta.get(k, {}).get("language", "unknown") for k in chosen})
    out = {"half": half, "all": summary(list(scores.values()), list(counts.values())),
           "by_language": {lang: summary([scores[k] for k in chosen if meta.get(k, {}).get("language", "unknown") == lang],
                                         [counts[k] for k in chosen if meta.get(k, {}).get("language", "unknown") == lang])
                           for lang in languages},
           "missing": len([k for k in chosen if k not in found])}
    if half == "dev":
        out["songs"] = {k: {n: round(v, 3) for n, v in s.items()} for k, s in scores.items()}
    return out


def format_result(result: dict) -> str:
    lines = []
    for name, s in [("all", result["all"]), *((f"language {k}", v) for k, v in result["by_language"].items())]:
        if not s["songs"]:
            lines.append(f"{name}: no song")
            continue
        passed = ", ".join(f"{m} {'PASS' if ok else 'fail'}" for m, ok in s["pass"].items())
        lines.append(f"{name} ({result['half']}, {s['songs']} songs): HR.5F {s['hr05']} (trim {s['hr05_trim']}), HR3F {s['hr3']} "
                     f"(trim {s['hr3_trim']}), PWF {s['pwf']}, Sf {s['sf']}; not sure {s['not_sure_share']}; {passed}")
        for kind, k in s["kinds"].items():
            lines.append(f"  {kind:13} {k['seconds']:8.1f} s  precision {k['precision']}  recall {k['recall']}  "
                         f"not sure {k['not_sure']}  {'name it' if k['may_name'] else 'say not sure'}")
    if result["missing"]:
        lines.append(f"{result['missing']} song(s) without an answer, counted as not sure")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--truth", type=Path, required=True, help="folder with sections.csv and songs.csv (private)")
    ap.add_argument("--answers", type=Path, required=True)
    ap.add_argument("--half", choices=(*HALVES, "all"), default="dev")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    result = evaluate(args.truth, args.answers, args.half)
    print(format_result(result))
    if args.out:
        args.out.write_text(json.dumps(result, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
