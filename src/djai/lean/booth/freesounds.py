"""Free sounds for the DJ (DJAI-632): the sound library as a text list he can search, and the picks he takes put on a
deck through ``bank``, the door any sound file has.

    python -m djai.lean.booth.freesounds index LIB                      # once: weed and measure, writes LIB/freesounds.json
    python -m djai.lean.booth.freesounds list LIB [--kind clap] [--max-s 1] [--bright|--dark] [--limit 20]
    python -m djai.lean.booth.freesounds put LIB SONGS_DIR NAME ID ...  # a bank folder of those sounds, in that order

``LIB`` is what ``djai.lean.sounds build`` wrote (its ``manifest.json`` carries the licence of every file). Only sounds
under a licence in ``FREE`` from a source in ``CHECKED`` are listed (docs/SOUND-SOURCES-20261228.md).

Measures, each from the file: length; brightness (spectral centroid, Hz); level (loudest 400 ms, dBFS, after peak
normalising); attack (start to envelope peak); pitch, only where one note is held, else left empty. Weeding: flat-topped
(clipped) files, hits that never die away, and near-copies (round robins and velocity layers) of one kept sound. The
limits are set by hand and nobody has listened.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import soundfile as sf

FREE = ("CC0", "PUBLIC DOMAIN")
CHECKED = frozenset({"vcsl", "djai-synth", "karoryfer-swirly-drums", "karoryfer-gogodze-phu-vol-ii",
                     "karoryfer-big-rusty-drums"})
NAME = "freesounds.json"
CLIP_RUN = 4                       # this many samples in a row on the peak: a flat top
HELD = ("riser", "sweep", "downlifter", "reverse", "roll_fill", "vocal_fx", "vinyl_scratch")   # may end loud
TAIL_DB = -30.0                    # a hit whose last tenth is within this of its loudest moment never dies away
SAME_SPECTRUM, SAME_SHAPE, SAME_LENGTH = 0.995, 0.97, 0.15       # near-copy: all three
PITCHED_SHARE, PITCH_SPREAD = 0.7, 0.5        # a note: voiced on this share of the frames, within this many semitones
TONAL = ("kick", "tom", "perc_conga", "perc_bongo", "perc_other", "vocal_fx")      # the others are noise or glide: no note
NOTES = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")


def clipped(x: np.ndarray) -> bool:
    peak = np.abs(x).max(axis=1)
    top = peak >= 0.9999 * peak.max() if peak.max() > 0 else np.zeros(len(peak), bool)
    run = np.convolve(top.astype(int), np.ones(CLIP_RUN, int), mode="valid") if len(top) >= CLIP_RUN else np.zeros(1)
    return bool((run >= CLIP_RUN).any())


def _frames_db(mono: np.ndarray, rate: int) -> np.ndarray:
    n = max(int(0.02 * rate), 1)
    cut = mono[: len(mono) // n * n].reshape(-1, n) if len(mono) >= n else mono[None, :]
    return 10 * np.log10(np.mean(cut ** 2, axis=1) + 1e-12)


def never_dies(mono: np.ndarray, rate: int) -> bool:
    db = _frames_db(mono, rate)
    return len(mono) > rate and float(db[-max(len(db) // 10, 1):].mean()) > db.max() + TAIL_DB


def fingerprint(mono: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    """``(spectrum in 32 bands, level over 16 slices)``, both of unit length."""
    spec = np.abs(np.fft.rfft(mono[: 2 * rate], 1 << 17)) ** 2
    freqs = np.fft.rfftfreq(1 << 17, 1 / rate)
    edges = np.geomspace(30.0, rate / 2, 33)
    bands = np.log10(np.array([spec[(freqs >= a) & (freqs < b)].sum() for a, b in zip(edges, edges[1:])]) + 1e-9)
    bands -= bands.mean()
    shape = np.array([np.sqrt(np.mean(part ** 2)) if len(part) else 0.0 for part in np.array_split(mono, 16)])
    unit = lambda v: v / (np.linalg.norm(v) + 1e-12)
    return unit(bands), unit(shape)


def same(a: dict, b: dict) -> bool:
    return (abs(a["length"] - b["length"]) <= SAME_LENGTH * max(a["length"], b["length"])
            and float(a["print"][0] @ b["print"][0]) >= SAME_SPECTRUM
            and float(a["print"][1] @ b["print"][1]) >= SAME_SHAPE)


def pitch_of(mono: np.ndarray, rate: int) -> str | None:
    """The note held, or None where no single note can be read."""
    import librosa      # deferred: slow to import

    x = mono[: 3 * rate]
    if len(x) < rate // 8:
        return None
    hz, voiced, _ = librosa.pyin(x.astype(np.float32), fmin=40.0, fmax=2000.0, sr=rate, frame_length=4096)
    got = hz[voiced & np.isfinite(hz)]
    if len(got) < 3 or voiced.mean() < PITCHED_SHARE:
        return None
    midi = 69 + 12 * np.log2(got / 440.0)
    if np.subtract(*np.percentile(midi, [75, 25])) > PITCH_SPREAD:
        return None
    note = int(round(float(np.median(midi))))
    return f"{NOTES[note % 12]}{note // 12 - 1}"


def free(entry: dict) -> bool:
    return entry["source"] in CHECKED and entry["license"].upper().startswith(FREE)


def build(lib: str | Path, *, pitch: bool = True) -> dict:
    """Weeds and measures ``LIB``, writes ``LIB/freesounds.json``: ``{"sounds": [...], "dropped": {why: n}}``."""
    lib = Path(lib)
    entries = json.loads((lib / "manifest.json").read_text(encoding="utf-8"))["entries"]
    kept, dropped = [], {"licence or source not checked": 0, "clipped": 0, "never dies away": 0, "silent": 0,
                         "near-copy": 0}
    for e in sorted(entries, key=lambda e: (e["category"], e["path"])):
        if not free(e):
            dropped["licence or source not checked"] += 1
            continue
        x, rate = sf.read(str(lib / e["path"]), dtype="float32", always_2d=True)
        mono = x.mean(axis=1)
        if not len(mono) or np.abs(mono).max() <= 0:
            dropped["silent"] += 1
            continue
        if clipped(x):
            dropped["clipped"] += 1
            continue
        if e["category"] not in HELD and never_dies(mono, rate):
            dropped["never dies away"] += 1
            continue
        row = {"kind": e["category"], "length": len(mono) / rate, "print": fingerprint(mono, rate)}
        if any(k["kind"] == row["kind"] and same(k, row) for k in kept):
            dropped["near-copy"] += 1
            continue
        kept.append({**row, "path": e["path"], "source": e["source"], "licence": e["license"],
                     "hz": round(e["centroid_hz"]), "db": round(e["loudness_db"]), "attack_ms": round(1000 * e["attack_s"]),
                     "note": pitch_of(mono, rate) if pitch and row["kind"] in TONAL else None,
                     "what": e["name"].split("__", 1)[-1], "tags": e.get("tags") or []})
    seen: dict[str, int] = {}
    sounds = []
    for row in kept:
        seen[row["kind"]] = seen.get(row["kind"], 0) + 1
        row.pop("print")
        sounds.append({"id": f"{row['kind']}-{seen[row['kind']]}", **row, "length": round(row["length"], 2)})
    shelf = {"sounds": sounds, "dropped": dropped}
    (lib / NAME).write_text(json.dumps(shelf, ensure_ascii=False), encoding="utf-8")
    return shelf


def read(lib: str | Path) -> list[dict]:
    return json.loads((Path(lib) / NAME).read_text(encoding="utf-8"))["sounds"]


def search(sounds: list[dict], *, kind: str | None = None, words: str = "", max_s: float | None = None,
           order: str | None = None) -> list[dict]:
    """``words``: all must appear in the name, tags or kind. ``order``: "bright" or "dark" first."""
    want = words.lower().split()
    out = [s for s in sounds if (kind is None or s["kind"] == kind) and (max_s is None or s["length"] <= max_s)
           and all(w in f"{s['what']} {' '.join(s['tags'])} {s['kind']}".lower() for w in want)]
    return sorted(out, key=lambda s: -s["hz"] if order == "bright" else s["hz"]) if order else out


def line(s: dict) -> str:
    return (f"{s['id']} | {s['what'][:40]} | {s['length']:g} s | brightness {s['hz']} Hz | {s['db']} dB | attack "
            f"{s['attack_ms']} ms" + (f" | note {s['note']}" if s["note"] else "") + f" | {s['licence']}")


def text(sounds: list[dict], limit: int = 20, **query) -> str:
    """With no query: what is on the shelf, by kind. With one: the sounds, spread evenly where there are more than
    ``limit``."""
    if not any(query.values()):
        counts: dict[str, int] = {}
        for s in sounds:
            counts[s["kind"]] = counts.get(s["kind"], 0) + 1
        return (f"SOUND SHELF: {len(sounds)} free sounds. Kinds (number): "
                + ", ".join(f"{k} {n}" for k, n in sorted(counts.items()))
                + ". Ask for a kind, words from a name, a longest length, bright or dark; then take sounds by their id.")
    found = search(sounds, **query)
    shown = found if len(found) <= limit else [found[int(i)] for i in np.linspace(0, len(found) - 1, limit)]
    head = f"{len(found)} sounds" + (f", {len(shown)} of them spread across" if len(shown) < len(found) else "")
    return "\n".join([head, *(line(s) for s in shown)])


def put(lib: str | Path, songs_dir: str | Path, no: str, ids: list[str], *, bpm: float = 120.0, part: str = "voice") -> Path:
    """A bank folder of the sounds with these ids, sound 1 on bar 1, the next on the next free bar line."""
    from . import bank      # deferred: the bank pulls the engine's deck code

    by_id = {s["id"]: s for s in read(lib)}
    unknown = [i for i in ids if i not in by_id]
    if unknown:
        raise ValueError(f"no such sound on the shelf: {', '.join(unknown)}")
    loaded = bank.from_files([Path(lib) / by_id[i]["path"] for i in ids])
    return bank.bank(songs_dir, no, [(i, audio) for i, (_, audio) in zip(ids, loaded)], bpm=bpm, part=part)


def main(argv=None) -> None:
    import argparse
    import sys

    ap = argparse.ArgumentParser(prog="djai.lean.booth.freesounds")
    sub = ap.add_subparsers(dest="do", required=True)
    for name in ("index", "list", "put"):
        sub.add_parser(name).add_argument("lib")
    listing, putting = sub.choices["list"], sub.choices["put"]
    listing.add_argument("--kind")
    listing.add_argument("--words", default="")
    listing.add_argument("--max-s", type=float)
    listing.add_argument("--bright", dest="order", action="store_const", const="bright")
    listing.add_argument("--dark", dest="order", action="store_const", const="dark")
    listing.add_argument("--limit", type=int, default=20)
    putting.add_argument("songs")
    putting.add_argument("name")
    putting.add_argument("ids", nargs="+")
    a = ap.parse_args(argv)
    try:
        if a.do == "index":
            got = build(a.lib)
            out = f"{len(got['sounds'])} on the shelf; dropped: {got['dropped']}"
        elif a.do == "put":
            out = f"bank written: {put(a.lib, a.songs, a.name, a.ids)}"
        else:
            out = text(read(a.lib), a.limit, kind=a.kind, words=a.words, max_s=a.max_s, order=a.order)
    except ValueError as exc:
        ap.error(str(exc))
    sys.stdout.write(out + "\n")


if __name__ == "__main__":
    main()
