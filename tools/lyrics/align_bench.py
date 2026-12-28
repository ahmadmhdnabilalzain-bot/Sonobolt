"""``structure.place`` measured on JamendoLyrics (docs/lyrics/PASS-MARK.md). Numbers only are printed.

    python tools/lyrics/align_bench.py SET_DIR VOICE_DIR --w2v DIR --cache DIR [--side tune|held] [--arrange cut]

``SET_DIR``: the downloaded dataset; ``VOICE_DIR``: ``<song>.flac`` voice parts; ``--w2v``: folders
``w2v-<language>``. ``--arrange`` cuts a fifth of the lines out, sings it twice, swaps two fifths or the two halves, by moving the
models' rows: the
words sung are then known exactly, but the seam is kinder than a real edit's.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from djai.lean.structure.acoustic import (FRAME_S, Emissions, Omnilingual, Wav2Vec2, silence_gate, spell)
from djai.lean.structure.place import Witness, place

ARRANGEMENTS = ("same", "cut", "repeat", "swap", "halves")
EXAM_LICENCES = ("BY", "BY-SA")     # those songs belong to the examiner's sealed set: never used here


def songs(root: Path, side: str) -> list[dict]:
    """The songs of one side of the split: within each language, by SHA-1 of the file name, even places tune. The
    exam's songs are left out after splitting, so no other song changes side."""
    rows = list(csv.DictReader(open(root / "JamendoLyrics.csv", encoding="utf-8")))
    out = []
    for language in sorted({r["Language"] for r in rows}):
        group = sorted((r for r in rows if r["Language"] == language),
                       key=lambda r: hashlib.sha1(r["Filepath"].encode()).hexdigest())
        out += group[0 if side == "tune" else 1::2]
    return [r for r in out if r["LicenseType"].replace("CC", "").strip() not in EXAM_LICENCES]


def truth(root: Path, stem: str) -> tuple[list[str], np.ndarray]:
    """Every line's words as one string, and each line's ``(start, end)``."""
    words = [w for w in (root / "lyrics" / f"{stem}.words.txt").read_text(encoding="utf-8").splitlines() if w.strip()]
    texts, times, line, start = [], [], [], None
    for n, row in enumerate(csv.DictReader(open(root / "annotations" / "words" / f"{stem}.csv", encoding="utf-8"))):
        start = float(row["word_start"]) if start is None else start
        line.append(words[n])
        if row["line_end"] not in ("", "nan"):
            texts.append(" ".join(line))
            times.append((start, float(row["word_end"])))
            line, start = [], None
    if line:
        texts.append(" ".join(line))
        times.append((start, float(row["word_end"])))
    return texts, np.array(times)


def arrange(kind: str, rows: int, times: np.ndarray, seed: int) -> tuple[np.ndarray, list[tuple[int, float]]]:
    """The rows kept, in order, and ``(line, start)`` of every line then sung."""
    lines = len(times)
    part = max(2, lines // 5)
    a = int(np.random.default_rng(seed).integers(1, lines - 2 * part))
    def row(k: int) -> int:
        return int(max(0, (times[k, 0] - 0.15) / FRAME_S))

    at = [row(a), row(a + part), row(a + 2 * part)]
    half = row(lines // 2)
    spans = {"same": [(0, rows)], "cut": [(0, at[0]), (at[1], rows)], "repeat": [(0, at[1]), (at[0], rows)],
             "swap": [(0, at[0]), (at[1], at[2]), (at[0], at[1]), (at[2], rows)],
             "halves": [(half, rows), (0, half)]}[kind]
    keep, sung, done = [], [], 0
    for x, y in spans:
        keep.append(np.arange(x, y))
        sung += [(k, t - x * FRAME_S + done * FRAME_S) for k, t in enumerate(times[:, 0]) if x <= t / FRAME_S < y]
        done += y - x
    return np.concatenate(keep), sung


def heard(model, wave, texts: list[str], path: Path) -> Emissions:
    """``model``'s gated output for the voice part, kept in ``path``."""
    if path.is_file():
        d = np.load(path, allow_pickle=False)
        em = Emissions(d["logp"], {str(c): int(i) for c, i in zip(d["chars"], d["cols"])})
    else:
        em = model.emissions(wave, {c for t in texts for c in spell(t, model.vocabulary)} | {" "})
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(path, logp=em.logp, chars=np.array(list(em.column)), cols=np.array(list(em.column.values())))
    return silence_gate(em, wave)


def score(got, texts: list[str], sung: list[tuple[int, float]]) -> dict:
    """Found: a sung line reported within 0.5 s. Wrong: a reported line with no such words within 1.5 s."""
    def same(a: int, b: int) -> bool:
        return texts[a].lower() == texts[b].lower()

    def near(x, tol: float) -> bool:
        return any(same(x.line, k) and abs(x.start_s - t) <= tol for k, t in sung)

    grades = {g: [near(x, 0.5) for x in got if x.certainty == g] for g in ("sure", "likely", "unsure")}
    return {"sung": len(sung),
            "found": float(np.mean([any(same(x.line, k) and abs(x.start_s - t) <= 0.5 for x in got)
                                    for k, t in sung])),
            "wrong": float(np.mean([not near(x, 1.5) for x in got])) if got else 0.0,
            **{g: (len(v), sum(v)) for g, v in grades.items()}}


def main(argv: list[str] | None = None) -> int:
    import librosa

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("set_dir", type=Path)
    ap.add_argument("voice_dir", type=Path)
    ap.add_argument("--w2v", type=Path, required=True)
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--side", choices=("tune", "held"), default="tune")
    ap.add_argument("--arrange", choices=ARRANGEMENTS, nargs="+", default=list(ARRANGEMENTS))
    a = ap.parse_args(argv)
    omni, other = Omnilingual(), {}
    results: dict[str, list[dict]] = {k: [] for k in a.arrange}
    for seed, row in enumerate(songs(a.set_dir, a.side)):
        stem = Path(row["Filepath"]).stem
        voice = a.voice_dir / f"{stem}.flac"
        if not voice.is_file():
            continue
        language = row["Language"].lower()
        if language not in other:
            other[language] = Wav2Vec2(a.w2v / f"w2v-{language}")
        texts, times = truth(a.set_dir, stem)
        wave = librosa.load(voice, sr=16000, mono=True)[0]
        models = (omni, other[language])
        ems = [heard(m, wave, texts, a.cache / f"{stem}.{n}.npz") for n, m in zip(("omni", "w2v"), models)]
        for kind in a.arrange:
            keep, sung = arrange(kind, len(ems[0].logp), times, seed)
            witnesses = [Witness(Emissions(e.logp[keep[keep < len(e.logp)]], e.column), m.vocabulary)
                         for e, m in zip(ems, models)]
            results[kind].append(score(place(texts, witnesses), texts, sung))
        print(f"{len(results[a.arrange[0]]):2d} {language[:2]} " + "  ".join(
            f"{k} {results[k][-1]['found']:.2f}" for k in a.arrange), flush=True)
    for kind, rows in results.items():
        if not rows:
            continue
        out = {"arrange": kind, "side": a.side, "songs": len(rows),
               "found": round(float(np.mean([r["found"] for r in rows])), 3),
               "wrong": round(float(np.mean([r["wrong"] for r in rows])), 3)}
        for g in ("sure", "likely", "unsure"):
            n, right = (sum(r[g][i] for r in rows) for i in (0, 1))
            out[g] = {"of_sung": round(n / sum(r["sung"] for r in rows), 3), "right": round(right / n, 4) if n else None}
        print(json.dumps(out))
    return 0 if any(results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
