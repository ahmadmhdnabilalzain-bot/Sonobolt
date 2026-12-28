"""The third part (Arabic on real singing): run by whoever holds the songs, on their own machine.

A folder holds, per song, ``NAME.mp3`` (or wav, m4a, flac), ``NAME.lrc`` (synced lyrics, line times typed by people) and
``NAME.json``: ``{"duration": seconds the entry gives, "title": ..., "artist": ..., "plain": "text with blank lines
between stanzas" (optional), "dialect": ... (optional)}``.

    PYTHONPATH=src python -m tools.lyrics_exam.private build --songs FOLDER --seed N --out DIR [--foreign rap.wav]
    PYTHONPATH=src python -m tools.lyrics_exam.private run   --exam DIR --command "python -m X" --answers DIR/answers
    PYTHONPATH=src python -m tools.lyrics_exam.score --truth DIR/truth.json --answers DIR/answers

Truth is the synced line times of an entry whose length is within ``LENGTH_S`` of the recording's; any other song is
left out and counted. The code under test gets the **plain** text only. Titles, lyrics and audio stay in ``DIR``; what is
printed and scored carries numbers only (``S01`` ...).

Limits: the people's line times are off by some 0.1 to 0.5 s and nothing has words times, so only line starts are judged,
and a whole entry can sit early or late (reported apart). Section names are the written-lyrics rule of ``truth``. Few
songs, dialects as they fall. The foreign voice is whatever file ``--foreign`` names.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import shlex
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

from . import editions as E
from . import truth as T

AUDIO = (".wav", ".mp3", ".m4a", ".flac", ".ogg")
LENGTH_S, TOLERANCE_S = 2.0, 0.5            # an entry of another length is another edition; "sure" is wrong past this
EDITIONS = ("original", "verse_cut", "chorus_twice", "long_intro", "swapped", "faster", "foreign_voice", "wrong_lyrics")


def synced(text: str) -> list[tuple[float, str]]:
    """``[(seconds, line)]`` of an LRC text, empty timed lines kept (they end a stanza)."""
    out = []
    for row in text.splitlines():
        stamps = re.findall(r"\[(\d+):(\d+(?:\.\d+)?)\]", row)
        line = re.sub(r"\[[^\]]*\]|<[^>]*>", "", row).strip()
        out += [(int(m) * 60 + float(s), line) for m, s in stamps]
    return sorted(out, key=lambda r: r[0])


def blocks(rows: list[tuple[float, str]], plain: str | None) -> list[list[tuple[float, float, str]]]:
    """Stanzas of ``(start, end, line)``: those of the plain text when its lines agree with the timed ones, else split at
    empty timed lines and at pauses over twice the usual gap."""
    sung = [(i, t, line) for i, (t, line) in enumerate(rows) if line]
    gaps = np.diff([t for _, t, _ in sung])
    usual = float(np.median(gaps)) if len(gaps) else 4.0
    ends = [min(rows[i + 1][0] if i + 1 < len(rows) else t + usual, t + 1.5 * usual) for i, t, _ in sung]
    lines = [(t, end, line) for (_, t, line), end in zip(sung, ends)]
    written = [[x for x in b.splitlines() if x.strip()] for b in (plain or "").replace("\r", "").split("\n\n")]
    written = [b for b in written if b]
    if len(written) > 1 and sum(map(len, written)) == len(lines):
        at, out = 0, []
        for b in written:
            out.append(lines[at:at + len(b)])
            at += len(b)
        return out
    out = [[lines[0]]]
    for before, now, (i, _, _) in zip(lines, lines[1:], sung[1:]):
        if not rows[i - 1][1] or now[0] - before[0] > 2 * usual:
            out.append([])
        out[-1].append(now)
    return out


def truth_of(parts: list, downbeats: np.ndarray, seconds: float) -> dict:
    """``truth.song`` with every word of a line at the line's start, so that edits keep lines whole; see ``untimed``."""
    stanzas = []
    for part in parts:
        words = tuple((start, end) for start, end, line in part for _ in line.split())
        stanzas.append(T.Stanza(tuple(tuple(line.split()) for _, _, line in part), words))
    return T.song(stanzas, downbeats, seconds)


def untimed(words: list) -> list:
    """Only the first word of a line has a time; the others get None."""
    out, before = [], None
    for w in words:
        key = (w[4], round(w[1], 4))
        out.append(w if key != before else [None, *w[1:]])
        before = key
    return out


def build(folder: Path, seed: int, out: Path, downbeats_of, foreign: Path | None) -> tuple[list[dict], list[str]]:
    """``(truth rows, ids left out and why)``."""
    rng = random.Random(seed)
    paths = sorted(p for p in folder.iterdir() if p.suffix.lower() in AUDIO)
    rng.shuffle(paths)
    songs, left = {}, []
    for n, path in enumerate(paths, 1):
        key = f"S{n:02d}"
        try:
            meta = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
            rows = synced(path.with_suffix(".lrc").read_text(encoding="utf-8"))
            audio = E.ffmpeg_load(path)
            seconds = len(audio) / E.RATE
            if abs(float(meta["duration"]) - seconds) > LENGTH_S:
                left.append(f"{key}: the entry is for another length")
                continue
            down = np.asarray(downbeats_of(path), float)
            parts = blocks(rows, meta.get("plain"))
            truth = truth_of(parts, down, seconds)
        except (OSError, KeyError, ValueError, IndexError, subprocess.CalledProcessError) as exc:
            left.append(f"{key}: not read ({type(exc).__name__})")
            continue
        songs[key] = {"path": path, "audio": audio, "down": down, "seconds": seconds, "truth": truth, "meta": meta,
                      "plain": "\n\n".join("\n".join(line for *_, line in part) for part in parts)}
    (out / "files").mkdir(parents=True, exist_ok=True)
    (out / "refs").mkdir(exist_ok=True)
    donor = E.ffmpeg_load(foreign) if foreign else None
    trials = [(k, e) for k in songs for e in EDITIONS]
    rng.shuffle(trials)
    rows_out, manifest = [], []
    for key, name in trials:
        s, ref, wrong, extra = songs[key], songs[key], False, None
        truth, ratio = s["truth"], 1.0
        pieces = E.pieces_for(name, truth, s["down"], s["seconds"], rng)
        if pieces is None:
            continue
        audio, answer = E.splice([(s["audio"], a, b) for a, b in pieces]), T.edit(truth, pieces)
        if name == "faster":
            audio, answer, ratio = E.ffmpeg_load(s["path"], f"atempo={E.FASTER}"), T.faster(truth, E.FASTER), E.FASTER
        elif name == "foreign_voice":
            if donor is None:
                continue
            spots = [x[1] for x in truth["sections"] if x[2] == "chorus"] or [truth["sections"][len(truth["sections"]) // 2][1]]
            at, length = rng.choice(spots), min(len(donor) / E.RATE, 20.0)
            audio = E.splice([(s["audio"], 0.0, at), (donor, 0.0, length), (s["audio"], at, s["seconds"])])
            first, second = T.edit(truth, [(0.0, at)]), T.edit(truth, [(at, s["seconds"])])
            move = [[a + at + length, b + at + length, *rest] for a, b, *rest in second["words"]]
            answer = {"sections": [*first["sections"], [at, at + length, "other"],
                                   *[[a + at + length, b + at + length, n] for a, b, n in second["sections"]]],
                      "words": [*first["words"], *move]}
            extra = [at, at + length]
        elif name == "wrong_lyrics":
            others = [k for k in songs if k != key]
            if not others:
                continue
            ref, wrong = songs[rng.choice(others)], True
        ident = f"P{len(rows_out) + 1:03d}"
        sf.write(out / "files" / f"{ident}.wav", np.clip(audio, -1, 1), E.RATE, subtype="PCM_16")
        record = {"found": True, "provider": "lrclib", "synced": False, "plainLyrics": ref["plain"],
                  "trackName": ref["meta"].get("title", ""), "artistName": ref["meta"].get("artist", ""),
                  "duration": float(ref["meta"]["duration"])}
        (out / "refs" / f"{ident}.json").write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
        manifest.append({"id": ident, "audio": f"files/{ident}.wav", "reference": f"refs/{ident}.json"})
        bar = float(np.median(np.diff(s["down"]))) / ratio
        rows_out.append({"id": ident, "song": key, "edition": name, "dialect": s["meta"].get("dialect", "arabic"),
                         "wrong": wrong, "bar_s": bar, "beat_s": bar / 4, "seconds": len(audio) / E.RATE,
                         "tolerance_s": TOLERANCE_S, "sections": answer["sections"], "words": untimed(answer["words"]),
                         **({"foreign": extra} if extra else {})})
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    (out / "truth.json").write_text(json.dumps(rows_out, ensure_ascii=False), encoding="utf-8")
    return rows_out, left


def run(exam: Path, command: str, answers: Path) -> None:
    """The taker, one file at a time; answered files are passed over."""
    answers.mkdir(parents=True, exist_ok=True)
    for row in json.loads((exam / "manifest.json").read_text()):
        target = answers / f"{row['id']}.json"
        if target.exists():
            continue
        done = subprocess.run([*shlex.split(command), "--audio", str(exam / row["audio"]), "--reference",
                               str(exam / row["reference"]), "--out", str(target)], capture_output=True)
        print(row["id"], "ok" if done.returncode == 0 and target.exists() else f"failed ({done.returncode})", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(prog="lyrics_exam.private")
    parser.add_argument("step", choices=("build", "run"))
    for name in ("songs", "out", "exam", "answers", "foreign"):
        parser.add_argument(f"--{name}", type=Path)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--command")
    args = parser.parse_args()
    if args.step == "run":
        return run(args.exam, args.command, args.answers)
    if args.out.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        parser.error("--out must be outside the repository (DJAI-037)")
    from beat_this.inference import File2Beats

    model = File2Beats(checkpoint_path="final0", device="cpu", dbn=False)
    rows, left = build(args.songs, args.seed, args.out, lambda p: model(str(p))[1], args.foreign)
    print(f"{len(rows)} files, {len({r['song'] for r in rows})} songs, left out: {left or 'none'}")


if __name__ == "__main__":
    main()
