"""Arabic exam songs, made (DJAI-571): spoken Arabic lines set on a made backing. The clips come from MASC (CC BY 4.0,
dialect told from words), the Omani set (MIT) for Gulf and DVoice Darija (CC BY 4.0) for Moroccan.

No openly licensed Arabic singing with word times was found, so each "song" is built: intro, verse, chorus, verse,
chorus, break, chorus, outro, one spoken clip to a line, the chorus the same lines each time. Line starts and ends are
exact by construction; the words inside a line have **no times** and are not judged on timing.

    collect: PYTHONPATH=src python -m tools.lyrics_exam.arabic collect --shards S.parquet ... --out clips/
    build:   PYTHONPATH=src python -m tools.lyrics_exam.arabic build --clips clips/ --secret secret.json --out DIR

Limits: speech, not singing: no held notes, no melisma, no autotune, so a pass says nothing about sung Arabic. A clip's
dialect is told from words in its transcript (``MARKERS``), not from who is speaking; "levantine" asks for Lebanese and
Syrian words and does not tell the two apart. The transcripts are the corpus's own, not checked. The backing is far
barer than a song.
"""
from __future__ import annotations

import argparse
import io
import json
import random
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from tools.dj_ear import planted

from .editions import RATE, REF_JITTER_S, REF_OFFSET_S
from .truth import token

MARKERS = {
    "egyptian": "ده دي دلوقتي عايز عاوز ازاي ايه مفيش اوي كده بتاع امبارح",
    "levantine": "هلق هلأ هيدا هيدي هيك منيح بدي بدك شوي كتير هون",
    "iraqi": "اكو ماكو شكو هواي هواية هسه هسة اريدن گال چان خوش شلونكم شديصير دا",
    "khaleeji": "ابغى ابغا وش الحين وايد ابيك تبغى مرررة ودي يبون ذحين",
    "maghrebi": "بزاف برشا ديال دابا علاش كيفاش هادشي واش راني توا هاكا ماشي شنو غادي",
}
PER_DIALECT = 3
VERSE_LINES, CHORUS_LINES = 6, 4
FORM = ("intro", "verse1", "chorus", "verse2", "chorus", "break", "chorus", "outro")
CLIP_S = (1.2, 4.2)


def dialect(text: str) -> str | None:
    """The one dialect whose words the line carries; None when none or several do."""
    words = {token(w) for w in text.split()}
    found = [name for name, marks in MARKERS.items() if words & {token(m) for m in marks.split()}]
    return found[0] if len(found) == 1 else None


def trim(x: np.ndarray, rate: int) -> np.ndarray | None:
    """From the first sound to the last, or None for a clip that is silent."""
    step = int(0.01 * rate)
    level = np.array([np.sqrt(np.mean(x[i:i + step] ** 2)) for i in range(0, max(len(x) - step, 1), step)])
    loud = np.flatnonzero(level > 0.05 * np.percentile(level, 95))
    if not len(loud) or level.max() <= 0:
        return None
    return x[loud[0] * step:(loud[-1] + 1) * step]


def collect(shards: list[Path], out: Path, per_dialect: int) -> dict:
    """Clean clips of one dialect each, saved as WAV with their text; ``per_dialect`` of each at most."""
    import pyarrow.parquet as pq

    out.mkdir(parents=True, exist_ok=True)
    index_path = out / "index.json"
    index = json.loads(index_path.read_text()) if index_path.exists() else []
    have = {n: sum(r["dialect"] == n for r in index) for n in MARKERS}
    seen = {r["text"] for r in index}
    for shard in shards:
        for batch in pq.ParquetFile(shard).iter_batches(batch_size=500):
            for row in batch.to_pylist():
                name = dialect(row["text"])
                if (name is None or have[name] >= per_dialect or row["type"] != "c" or row["text"] in seen
                        or not CLIP_S[0] <= row["duration"] <= CLIP_S[1] or len(row["text"].split()) < 3):
                    continue
                x, rate = sf.read(io.BytesIO(row["audio"]["bytes"]), dtype="float32")
                part = trim(x if x.ndim == 1 else x.mean(axis=1), rate)
                if part is None or len(part) < CLIP_S[0] * rate:
                    continue
                ident = f"{name}_{have[name]:03d}"
                sf.write(out / f"{ident}.wav", part, rate)
                index.append({"id": ident, "dialect": name, "text": row["text"], "video": row["video_id"]})
                have[name] += 1
                seen.add(row["text"])
    index_path.write_text(json.dumps(index, ensure_ascii=False))
    return have


def add(out: Path, source: str, name: str, items, limit: int) -> int:
    """Clips of a set already labelled by country: ``items`` yields ``(samples, rate, text)``. Kept in an index of its own,
    so it can run beside ``collect``."""
    out.mkdir(parents=True, exist_ok=True)
    index, seen = [], set()
    for x, rate, text in items:
        if len(index) >= limit:
            break
        part = trim(x if x.ndim == 1 else x.mean(axis=1), rate)
        if (part is None or not CLIP_S[0] <= len(part) / rate <= CLIP_S[1] or len(text.split()) < 3 or text in seen):
            continue
        ident = f"{name}_{source}_{len(index):03d}"
        sf.write(out / f"{ident}.wav", part, rate)
        index.append({"id": ident, "dialect": name, "text": text, "source": source})
        seen.add(text)
        (out / f"index_{source}.json").write_text(json.dumps(index, ensure_ascii=False))      # kept if the source breaks off
    return len(index)


def omani(parquet: Path):
    """``saeed2day/omani_mult_speaker_1.5h`` (MIT): Gulf Arabic, several speakers."""
    import pyarrow.parquet as pq

    for batch in pq.ParquetFile(parquet).iter_batches(batch_size=200):
        for row in batch.to_pylist():
            x, rate = sf.read(io.BytesIO(row["audio"]["bytes"]), dtype="float32")
            yield x, rate, row["transcription"]


DVOICE = "https://huggingface.co/datasets/BrunoHays/DVOICEv2.0-Darija/resolve/main/"


def dvoice():
    """``BrunoHays/DVOICEv2.0-Darija`` (CC BY 4.0): Moroccan Arabic. Its augmented copies are passed over."""
    import csv
    import time
    import urllib.error
    import urllib.request

    def get(path: str) -> bytes:
        for attempt in range(6):                                     # many small files: the host asks to slow down
            try:
                with urllib.request.urlopen(DVOICE + path, timeout=60) as response:
                    return response.read()
            except urllib.error.HTTPError as error:
                if error.code != 429 or attempt == 5:
                    raise
                time.sleep(30 * (attempt + 1))
        raise AssertionError("unreachable")

    for row in csv.DictReader(io.StringIO(get("metadata.csv").decode("utf-8"))):
        plain = Path(row["file_name"]).stem.count("-") == 4          # a bare uuid; augmented names carry a prefix
        if plain and row["duration"] and CLIP_S[0] <= float(row["duration"]) <= CLIP_S[1] + 1 and len(row["words"].split()) >= 3:
            x, rate = sf.read(io.BytesIO(get(row["file_name"])), dtype="float32")
            yield x, rate, row["words"]


def _latin(text: str) -> str:
    table = dict(zip("ابتثجحخدذرزسشصضطظعغفقكلمنهويىةءئؤأإآ",
                     "a b t th j h kh d dh r z s sh s d t z a gh f q k l m n h w y a a ' y' w' a i a".split()))
    return " ".join("".join(table.get(c, "") for c in w) for w in text.split()).strip()


def make_song(clips: list[dict], folder: Path, bpm: int, rng: random.Random) -> tuple[np.ndarray, dict]:
    """``(audio, truth)`` of one made song from ``VERSE_LINES * 2 + CHORUS_LINES`` clips."""
    bar = 240.0 / bpm
    lines = {"verse1": clips[:VERSE_LINES], "verse2": clips[VERSE_LINES:2 * VERSE_LINES],
             "chorus": clips[2 * VERSE_LINES:]}
    loaded = {}
    for c in clips:
        x, rate = sf.read(folder / f"{c['id']}.wav", dtype="float32")
        x = resample_poly(x, RATE // 100, rate // 100)
        loaded[c["id"]] = (x / max(float(np.sqrt(np.mean(x ** 2))), 1e-6) * 0.12).astype(np.float32)
    bars = {"intro": rng.choice((4, 8)), "break": 4, "outro": 4}
    plan, at = [], 0
    for part in FORM:
        n = bars.get(part) or 2 * len(lines[part])
        plan.append((part, at, n))
        at += n
    total = int((at * bar + 1.0) * RATE)
    spec = planted.Spec("bed", rng.randrange(1 << 30), None, None, bpm, 8)
    layers = planted.render(spec, [np.zeros(1000, np.float32)] * planted.BODY_BARS)["layers"]
    loop = int(8 * bar * RATE)
    first = int(planted.LEAD_S * RATE)
    stem = {k: np.tile(layers[k][first:first + loop], total // loop + 2)[:total] for k in ("drums", "bass", "chords")}
    audio = np.zeros(total, np.float32)
    voice = np.zeros(total, np.float32)
    sections, words, line = [], [], 0
    for part, start, n in plan:
        a, b = int(start * bar * RATE), min(int((start + n) * bar * RATE), total)
        chorus = part == "chorus"
        audio[a:b] += 0.5 * stem["drums"][a:b] + (0.45 if chorus else 0.3) * stem["bass"][a:b]
        audio[a:b] += (0.9 if chorus else 0.35) * stem["chords"][a:b]
        label = "verse" if part.startswith("verse") else part
        sections.append([start * bar, (start + n) * bar, label])
        for k, clip in enumerate(lines.get(part, [])):
            t = (start + 2 * k) * bar + rng.choice((0.0, 0.25, 0.5)) * bar / 2
            x = loaded[clip["id"]]
            i = int(round(t * RATE))
            voice[i:i + len(x)] += x[:len(voice) - i]
            end = t + len(x) / RATE
            for w, raw in enumerate(clip["text"].split()):
                words.append([round(t, 3) if w == 0 else None, round(end, 3), token(raw), raw, line])
            line += 1
    sections[-1][1] = total / RATE
    mixed = audio + voice
    mixed *= min(1.0, 0.95 / float(np.abs(mixed).max()))
    return mixed, {"sections": sections, "words": words}


def reference(truth: dict, seconds: float, title: str, rng: random.Random) -> dict:
    """What a lookup would return: the lines with shifted times, the title in Arabic or Latin letters."""
    lines: dict[int, list] = {}
    for start, _end, _tok, raw, line in truth["words"]:
        lines.setdefault(line, [start, []])[1].append(raw)
    offset, rows = rng.uniform(-REF_OFFSET_S, REF_OFFSET_S), []
    for start, words in lines.values():
        t = max(0.0, start + offset + rng.gauss(0.0, REF_JITTER_S))
        rows.append(f"[{int(t // 60):02d}:{t % 60:05.2f}] {' '.join(words)}")
    return {"found": True, "provider": "lrclib", "synced": True, "syncedLyrics": "\n".join(rows), "trackName": title,
            "artistName": "exam", "duration": round(seconds, 2)}


EDITIONS = ("original", "verse_cut", "chorus_twice", "long_intro", "swapped", "faster", "buried", "wrong_lyrics")


def pieces(name: str, sections: list) -> list[tuple[float, float]]:
    """The stretches of the made song for an edition."""
    by = {n: [s for s in sections if s[2] == n] for n in ("intro", "verse", "chorus")}
    end = sections[-1][1]
    if name == "verse_cut":
        a, b, _ = by["verse"][1]
        return [(0.0, a), (b, end)]
    if name == "chorus_twice":
        a, b, _ = by["chorus"][0]
        return [(0.0, b), (a, end)]
    if name == "long_intro":
        a, b, _ = by["intro"][0]
        return [(a, b), (a, end)]
    if name == "swapped":
        (a, b, _), (_, c, _) = by["verse"][0], by["chorus"][0]
        return [(0.0, a), (b, c), (a, b), (c, end)]
    return [(0.0, end)]


def build(folder: Path, secret: dict, out: Path) -> list[dict]:
    from .editions import buried, ffmpeg_load, splice
    from .truth import edit, faster

    rng = random.Random(secret["seed"])
    index = [r for p in sorted(folder.glob("index*.json")) for r in json.loads(p.read_text())]
    need = 2 * VERSE_LINES + CHORUS_LINES
    songs = {}
    for name in MARKERS:
        clips = [r for r in index if r["dialect"] == name]
        rng.shuffle(clips)
        for k in range(min(PER_DIALECT, len(clips) // need)):
            part, bpm = clips[k * need:(k + 1) * need], rng.randrange(88, 116)
            audio, truth = make_song(part, folder, bpm, rng)
            title = " ".join(part[2 * VERSE_LINES]["text"].split()[:2])
            songs[f"{name}{k + 1}"] = {"dialect": name, "bpm": bpm, "audio": np.repeat(audio[:, None], 2, axis=1),
                                       "truth": truth, "title": title if k != 1 else _latin(title)}
    (out / "files").mkdir(parents=True, exist_ok=True)
    (out / "refs").mkdir(exist_ok=True)
    trials = [(s, e) for s in songs for e in EDITIONS]
    rng.shuffle(trials)
    rows, manifest = [], []
    for n, (key, name) in enumerate(trials, 1):
        s, ident = songs[key], f"A{n:03d}"
        bar = 240.0 / s["bpm"]
        cut = pieces(name, s["truth"]["sections"])
        audio = splice([(s["audio"], a, b) for a, b in cut])
        answer = edit(_timed(s["truth"]), cut)
        answer["words"] = [[None if w[0] < 0 else w[0], *w[1:]] for w in _marked(s["truth"], cut)]
        ref, wrong, ratio = s, False, 1.0
        path = out / "files" / f"{ident}.wav"
        if name == "faster":
            temp = out / "files" / f"{ident}.src.wav"
            sf.write(temp, s["audio"], RATE, subtype="PCM_16")
            audio, ratio = ffmpeg_load(temp, "atempo=1.06"), 1.06
            temp.unlink()
            answer = {"sections": faster(_timed(s["truth"]), ratio)["sections"],
                      "words": [[None if w[0] is None else w[0] / ratio, w[1] / ratio, *w[2:]] for w in s["truth"]["words"]]}
        elif name == "buried":
            audio = buried(audio, np.arange(0, len(audio) / RATE, bar), rng.randrange(1 << 30))
        elif name == "wrong_lyrics":
            ref, wrong = songs[rng.choice([k for k in songs if k != key])], True
        sf.write(path, np.clip(audio, -1, 1), RATE, subtype="PCM_16")
        record = reference(ref["truth"], ref["truth"]["sections"][-1][1], ref["title"], rng)
        (out / "refs" / f"{ident}.json").write_text(json.dumps(record, ensure_ascii=False))
        manifest.append({"id": ident, "audio": f"files/{ident}.wav", "reference": f"refs/{ident}.json"})
        rows.append({"id": ident, "song": key, "edition": name, "language": "Arabic", "dialect": s["dialect"],
                     "wrong": wrong, "bar_s": bar / ratio, "beat_s": bar / 4 / ratio, "seconds": len(audio) / RATE,
                     **answer})
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    (out / "truth.json").write_text(json.dumps(rows, ensure_ascii=False))
    return rows


def _timed(truth: dict) -> dict:
    """The truth with an untimed word placed at its line's end, so that splicing keeps it with its line."""
    return {"sections": truth["sections"], "words": [[w[1] - 0.01 if w[0] is None else w[0], *w[1:]] for w in truth["words"]]}


def _marked(truth: dict, cut: list) -> list:
    """The words of the spliced file, -1 as the start of a word that has no exact time."""
    rows = []
    at = 0.0
    lines: dict[int, list] = {}
    for w in truth["words"]:
        lines.setdefault(w[4], []).append(w)
    for a, b in cut:
        for words in lines.values():
            first = words[0]
            if a <= (first[0] + first[1]) / 2 < b:
                rows += [[at + w[0] - a if w[0] is not None else -1.0, at + w[1] - a, *w[2:]] for w in words]
        at += b - a
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(prog="lyrics_exam.arabic")
    parser.add_argument("step", choices=("collect", "omani", "dvoice", "build"))
    parser.add_argument("--shards", type=Path, nargs="*")
    parser.add_argument("--clips", type=Path)
    parser.add_argument("--secret", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        parser.error("--out must be outside the repository (DJAI-037)")
    if args.step == "collect":
        print(collect(args.shards, args.out, PER_DIALECT * (2 * VERSE_LINES + CHORUS_LINES) + 8))
    elif args.step in ("omani", "dvoice"):
        items = omani(args.shards[0]) if args.step == "omani" else dvoice()
        name = "khaleeji" if args.step == "omani" else "maghrebi"
        print(name, add(args.out, args.step, name, items, PER_DIALECT * (2 * VERSE_LINES + CHORUS_LINES) + 8))
    else:
        rows = build(args.clips, json.loads(args.secret.read_text()), args.out)
        print(f"{len(rows)} files, {len({r['song'] for r in rows})} songs")


if __name__ == "__main__":
    main()
