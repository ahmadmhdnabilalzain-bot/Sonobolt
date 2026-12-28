"""Songs that are like one another, and songs of a mood (SONOBOLT-VS-PRO: suggestions by sound and mood). All on this
machine: nothing is sent anywhere.

With the local Cnn14 tagger installed (``genre.tagger_available``): likeness is the cosine of its song vectors
(``timbre``), and a mood is how strongly it hears that AudioSet class of music in the song. Without it: likeness is read
from how the song's spectrum sits and moves (32 bands), and a mood is known only where someone noted it as a label.
Each answer says which of the two it came from.

    python -m djai.lean.booth.likeness SONGS --like 12
    python -m djai.lean.booth.likeness SONGS --mood sad

Limits: the tagger was trained to name sounds, not to compare songs or judge feeling, and on Arabic song it is not
measured. The fallback hears instruments and production more than tune or feeling. Neither is a judgement of taste.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .. import genre, timbre
from . import duplicates, notes
from .song import load

MOODS = {"happy": "Happy music", "sad": "Sad music", "tender": "Tender music", "exciting": "Exciting music",
         "angry": "Angry music", "scary": "Scary music", "funny": "Funny music"}
KEPT = "likeness.json"
FALLBACK, TAGGER = "measured spectrum", "local tagger"


def _measured(folder: Path) -> list[float]:
    x = duplicates.fingerprint(folder)
    loud = x[x.mean(axis=1) > np.percentile(x.mean(axis=1), 30)]        # the full passages say what it sounds like
    shape = loud.mean(axis=0) - loud.mean()
    moves = np.abs(np.diff(x, axis=0)).mean(axis=0)
    return [round(float(v), 4) for v in np.concatenate([shape / 10.0, loud.std(axis=0) / 10.0, moves / 5.0])]


def _tagged(folder: Path) -> dict:
    song = load(folder)
    scores, embeddings = genre.tag_windows(song.read("mix", 0, len(song.audio["mix"])), song.rate)
    heard = np.mean(scores, axis=0)
    at = {row["display_name"]: int(row["index"]) for row in genre._TAGGER.labels}
    return {"vector": timbre.mean_embedding(embeddings),
            "moods": {mood: round(float(heard[at[label]]), 4) for mood, label in MOODS.items() if label in at}}


def read(folder: str | Path) -> dict:
    """``{method, vector, moods}`` of a song, kept in the folder until its audio or the way of reading changes."""
    folder = Path(folder)
    method = TAGGER if genre.tagger_available() else FALLBACK
    stamp = [method, (folder / "mix.npy").stat().st_mtime_ns]
    try:
        kept = json.loads((folder / KEPT).read_text(encoding="utf-8"))
        if kept["stamp"] == stamp:
            return kept
    except (OSError, ValueError, KeyError):
        pass
    out = {"stamp": stamp, "method": method,
           **(_tagged(folder) if method == TAGGER else {"vector": _measured(folder), "moods": {}})}
    (folder / KEPT).write_text(json.dumps(out), encoding="utf-8")
    return out


def _folders(songs_dir: str | Path) -> list[Path]:
    return sorted(p.parent for p in Path(songs_dir).glob("*/song.json") if (p.parent / "mix.npy").is_file()
                  and not (p.parent / "made.json").is_file() and (p.parent / "instrumental.npy").is_file())


def like(songs_dir: str | Path, no: str, most: int = 5) -> str:
    """The songs most like song ``no``, the closest first, in words."""
    found = {f.name: read(f) for f in _folders(songs_dir)}
    if no not in found:
        raise ValueError(f"no song {no}")
    mine = found[no]
    vectors = {k: np.asarray(v["vector"], float) for k, v in found.items()}
    if mine["method"] == FALLBACK:                  # each number against how it lies over all the songs
        all_ = np.stack(list(vectors.values()))
        vectors = {k: (v - all_.mean(axis=0)) / (all_.std(axis=0) + 1e-6) for k, v in vectors.items()}
    ranked = sorted(((timbre.cosine(vectors[no], v) or 0.0, k) for k, v in vectors.items() if k != no), reverse=True)
    return (f"LIKE SONG {no} by {mine['method']} (closest first, 1 is the same): "
            + (", ".join(f"{k} ({score:.2f})" for score, k in ranked[:most]) or "no other song"))


def mood(songs_dir: str | Path, word: str, most: int = 8) -> str:
    """The songs of a mood: those someone labelled with the word, then those the tagger hears it in."""
    word = str(word).strip().casefold()
    folders = _folders(songs_dir)
    labelled = [f.name for f in folders if word in [str(x).casefold() for x in notes.read(f).get("labels") or []]]
    out = [f"labelled \"{word}\": {', '.join(labelled) or 'none'}"]
    if word in MOODS and genre.tagger_available():
        heard = sorted(((read(f)["moods"].get(word, 0.0), f.name) for f in folders), reverse=True)
        out.append("heard by the local tagger, strongest first: "
                   + ", ".join(f"{no} ({score:.2f})" for score, no in heard[:most]))
    else:
        why = f"the tagger knows {', '.join(MOODS)}" if word not in MOODS else "the local tagger is not installed here"
        out.append(f"not measured: {why}")
    return f"MOOD \"{word}\": " + "; ".join(out)


def main(argv=None) -> None:
    import argparse
    import sys

    ap = argparse.ArgumentParser(prog="djai.lean.booth.likeness")
    ap.add_argument("songs")
    one = ap.add_mutually_exclusive_group(required=True)
    one.add_argument("--like")
    one.add_argument("--mood")
    a = ap.parse_args(argv)
    sys.stdout.write((like(a.songs, a.like) if a.like else mood(a.songs, a.mood)) + "\n")


if __name__ == "__main__":
    main()
