"""The exam's files: editions of free songs whose answers are known, and the record a lyrics lookup would return.

    PYTHONPATH=src python -m tools.lyrics_exam.editions --data JAMENDO --secret secret.json --out DIR

``secret.json`` (``{"seed": n, "songs": [dataset file stems]}``) stays with the examiner: which songs are in the exam and
which verse was cut, what was swapped and which rap was put in all follow from it. ``DIR`` is outside Git: ``files/``
and ``refs/`` and ``manifest.json`` go to the code under test; ``truth.json`` never does. Cuts are on downbeats of
``beat_this``.

Limits: the splices are straight cuts with a 10 ms fade, cleaner or rougher than a released remix; "half buried" is a
made groove as loud as the song, not another record; the foreign rap is a stanza of another song, at its own tempo.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

from tools.dj_ear import planted

from . import truth as T

RATE = 44100
FADE = int(0.010 * RATE)
EDITIONS = ("original", "verse_cut", "chorus_twice", "long_intro", "swapped", "faster", "higher", "foreign_rap",
            "buried", "wrong_lyrics")
FASTER, SEMITONES = 1.06, 2
REF_OFFSET_S, REF_JITTER_S = 0.7, 0.15


def ffmpeg_load(path: Path, filters: str | None = None) -> np.ndarray:
    command = ["ffmpeg", "-v", "error", "-i", str(path), *(["-af", filters] if filters else []),
               "-f", "f32le", "-ac", "2", "-ar", str(RATE), "-"]
    raw = subprocess.run(command, check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def splice(audio: list[tuple[np.ndarray, float, float]]) -> np.ndarray:
    """Stretches ``(source, from_s, to_s)`` one after another, each with a 10 ms fade at both ends of a cut."""
    out = []
    for x, a, b in audio:
        part = x[int(round(a * RATE)):int(round(b * RATE))].copy()
        ramp = np.linspace(0, 1, min(FADE, len(part) // 2), dtype=np.float32)[:, None]
        if len(ramp):
            if a > 0:
                part[:len(ramp)] *= ramp
            if int(round(b * RATE)) < len(x):
                part[-len(ramp):] *= ramp[::-1]
        out.append(part)
    return np.concatenate(out)


def lrc(truth: dict, rng: random.Random) -> str:
    """The original's lines with their start times as a lyrics lookup returns them: all off by one amount (up to
    ``REF_OFFSET_S``) and each a little more (``REF_JITTER_S``), so the times cannot just be copied."""
    lines: dict[int, list] = {}
    for start, _end, _tok, raw, line in truth["words"]:
        lines.setdefault(line, [start, []])[1].append(raw)
    offset, rows = rng.uniform(-REF_OFFSET_S, REF_OFFSET_S), []
    for start, words in lines.values():
        t = max(0.0, start + offset + rng.gauss(0.0, REF_JITTER_S))
        rows.append(f"[{int(t // 60):02d}:{t % 60:05.2f}] {' '.join(words)}")
    return "\n".join(rows)


def pieces_for(name: str, truth: dict, downbeats: np.ndarray, seconds: float, rng: random.Random):
    """The stretches of the original that make edition ``name``, or None when the song cannot give it."""
    sections = truth["sections"]
    sung = [i for i, s in enumerate(sections) if s[2] in ("verse", "chorus", "other")]
    whole = [(0.0, seconds)]
    if name == "verse_cut":
        choice = [i for i in sung[1:] if sections[i][2] == "verse"]
        if not choice:
            return None
        a, b, _ = sections[rng.choice(choice)]
        return [(0.0, a), (b, seconds)]
    if name == "chorus_twice":
        choice = [i for i in sung if sections[i][2] == "chorus"]
        if not choice:
            return None
        a, b, _ = sections[rng.choice(choice)]
        return [(0.0, b), (a, seconds)]
    if name == "long_intro":
        first = truth["words"][0][0]
        bars = downbeats[downbeats <= first - 0.3]
        if len(bars) < 2:
            return None
        a, b = float(bars[0]), float(bars[min(len(bars) - 1, 4)])
        return [(a, b), (a, b), *whole]
    if name == "swapped":
        pairs = [(i, j) for i, j in zip(sung, sung[1:]) if j == i + 1 and sections[i][2] != sections[j][2]]
        if not pairs:
            return None
        i, j = rng.choice(pairs)
        (a, b, _), (_, c, _) = sections[i], sections[j]
        return [(0.0, a), (b, c), (a, b), (c, seconds)]
    return whole


def build(data: Path, secret: dict, out: Path, downbeats_of) -> list[dict]:
    """Every edition of every song of ``secret``; returns the truth rows and writes the files."""
    rng = random.Random(secret["seed"])
    info = {r["Filepath"].rsplit(".", 1)[0]: r for r in csv.DictReader((data / "JamendoLyrics.csv").open())}
    songs = {}
    for stem in secret["songs"]:
        with (data / "annotations" / "words" / f"{stem}.csv").open() as handle:
            times = [(float(r["word_start"]), float(r["word_end"])) for r in csv.DictReader(handle)]
        path = data / "mp3" / info[stem]["Filepath"]
        audio = ffmpeg_load(path)
        down = np.asarray(downbeats_of(path), float)
        seconds = len(audio) / RATE
        parts = T.stanzas((data / "lyrics" / f"{stem}.txt").read_text(encoding="utf-8", errors="replace"), times)
        songs[stem] = {"path": path, "audio": audio, "down": down, "seconds": seconds, "parts": parts,
                       "truth": T.song(parts, down, seconds), "info": info[stem]}
    (out / "files").mkdir(parents=True, exist_ok=True)
    (out / "refs").mkdir(exist_ok=True)
    trials = [(stem, name) for stem in songs for name in EDITIONS]
    rng.shuffle(trials)
    rows, manifest = [], []
    for stem, name in trials:
        s = songs[stem]
        truth, seconds, ref_of, wrong = s["truth"], s["seconds"], s, False
        pieces = pieces_for(name, truth, s["down"], seconds, rng)
        if pieces is None:
            continue
        audio = splice([(s["audio"], a, b) for a, b in pieces])
        answer = T.edit(truth, pieces)
        ratio = 1.0
        if name == "faster":
            audio, answer, ratio = ffmpeg_load(s["path"], f"atempo={FASTER}"), T.faster(truth, FASTER), FASTER
        elif name == "higher":
            audio = ffmpeg_load(s["path"], f"rubberband=pitch={2 ** (SEMITONES / 12):.6f}")
        elif name == "buried":
            audio = buried(audio, s["down"], rng.randrange(1 << 30))
        elif name == "foreign_rap":
            audio, answer = with_rap(s, songs, stem, rng)
            if audio is None:
                continue
        elif name == "wrong_lyrics":
            others = [k for k in songs if k != stem]
            ref_of, wrong = songs[rng.choice(others)], True
        ident = f"F{len(rows) + 1:03d}"
        sf.write(out / "files" / f"{ident}.wav", np.clip(audio, -1, 1), RATE, subtype="PCM_16")
        reference = {"found": True, "provider": "lrclib", "synced": True, "syncedLyrics": lrc(ref_of["truth"], rng),
                     "trackName": ref_of["info"]["Title"], "artistName": ref_of["info"]["Artist"],
                     "duration": round(ref_of["seconds"], 2)}
        (out / "refs" / f"{ident}.json").write_text(json.dumps(reference, ensure_ascii=False))
        manifest.append({"id": ident, "audio": f"files/{ident}.wav", "reference": f"refs/{ident}.json"})
        bars = np.diff(s["down"])
        rows.append({"id": ident, "song": stem, "edition": name, "language": s["info"]["Language"], "wrong": wrong,
                     "bar_s": float(np.median(bars)) / ratio, "beat_s": float(np.median(bars)) / 4 / ratio,
                     "seconds": len(audio) / RATE, **answer})
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    (out / "truth.json").write_text(json.dumps(rows, ensure_ascii=False))
    return rows


def buried(audio: np.ndarray, downbeats: np.ndarray, seed: int) -> np.ndarray:
    """A made groove at the song's tempo, as loud as the song, over all of it."""
    bpm = int(round(240 / float(np.median(np.diff(downbeats)))))
    spec = planted.Spec("bed", seed, None, None, bpm, 8)
    part = planted.render(spec, [np.zeros(1000, np.float32)] * planted.BODY_BARS)["layers"]
    groove = part["drums"] + part["bass"] + part["chords"]
    groove = np.tile(groove[:int(8 * 240 / bpm * RATE)], len(audio) // int(8 * 240 / bpm * RATE) + 2)
    first = int(round(float(downbeats[0]) * RATE))
    bed = np.concatenate((np.zeros(first, np.float32), groove))[:len(audio)]
    rms = lambda x: float(np.sqrt(np.mean(np.square(x, dtype=np.float64))))
    mixed = audio + (bed * rms(audio) / max(rms(bed), 1e-9))[:, None]
    return mixed * min(1.0, 0.98 / float(np.abs(mixed).max()))


def with_rap(s: dict, songs: dict, stem: str, rng: random.Random):
    """A stanza of a song in another language after one of this song's choruses (else its first sung section)."""
    donors = [k for k, v in songs.items() if k != stem and v["info"]["Language"] != s["info"]["Language"]]
    rap = [k for k in donors if songs[k]["info"]["Genre"] == "Hip-Hop"]
    if not donors:
        return None, None
    d = songs[rng.choice(rap or donors)]
    stanza = max((x for x in d["truth"]["sections"] if x[2] in ("verse", "chorus", "other")),
                 key=lambda x: sum(x[0] <= w[0] < x[1] for w in d["truth"]["words"]) / (x[1] - x[0]))
    a, b = stanza[0], min(stanza[1], stanza[0] + 30.0)
    spots = [x[1] for x in s["truth"]["sections"] if x[2] == "chorus"] or [x[1] for x in s["truth"]["sections"][1:2]]
    at = rng.choice(spots)
    audio = splice([(s["audio"], 0.0, at), (d["audio"], a, b), (s["audio"], at, s["seconds"])])
    first, second = T.edit(s["truth"], [(0.0, at)]), T.edit(s["truth"], [(at, s["seconds"])])
    move = lambda rows, by: [[r[0] + by, r[1] + by, *r[2:]] for r in rows]
    words = [[at + w[0] - a, at + w[1] - a, w[2], w[3], -1] for w in d["truth"]["words"] if a <= (w[0] + w[1]) / 2 < b]
    return audio, {"sections": [*first["sections"], [at, at + b - a, "other"], *move(second["sections"], at + b - a)],
                   "words": [*first["words"], *words, *move(second["words"], at + b - a)]}


def main() -> None:
    parser = argparse.ArgumentParser(prog="lyrics_exam.editions")
    for name in ("data", "secret", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        parser.error("--out must be outside the repository (DJAI-037)")
    from beat_this.inference import File2Beats

    model = File2Beats(checkpoint_path="final0", device="cpu", dbn=False)
    rows = build(args.data, json.loads(args.secret.read_text()), args.out, lambda p: model(str(p))[1])
    print(f"{len(rows)} files, {len({r['song'] for r in rows})} songs")


if __name__ == "__main__":
    main()
