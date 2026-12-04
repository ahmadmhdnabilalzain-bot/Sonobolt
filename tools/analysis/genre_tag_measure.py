#!/usr/bin/env python3
"""Tags-only genre measurement on a commercial-safe FMA subset, and the owner-tag agreement report.

Three subcommands (the pure functions are unit-tested; the audio steps need ffmpeg, torch and the Cnn14 directory):

  select  FMA tracks.csv -> subset.csv. Keeps only tracks whose per-track licence is plain CC-BY or CC0 / public domain
          (no NC, ND or SA; anything not recognised is refused), in the four FMA genres that have a family here
          (Electronic, Hip-Hop, Pop, Rock), at most ``--per-class`` tracks per genre and 3 per artist, with an
          artist-disjoint train/val/test split (``genre_fit.measure.group_split``). Exits 2 if a class has no track.
  score   subset.csv + extracted mp3s -> scores.csv (+ cost.json). Cnn14 tags over the same 6 windows ``genre`` uses,
          then the tag evidence of ``genre.classify`` per family, reduced to the four FMA classes. No split column (nothing is
          trained here, so every track is test data; ``subset.csv`` keeps the artist-disjoint split for a later head). The CSV is the input of
          ``python -m djai.lean.genre_fit.measure``.
  agree   owner's tagged songs: how often the file's genre tag and the audio's tag-only call name the same family,
          with a Wilson interval. AGREEMENT, not accuracy: both sides are weak labels. Ids and tags are not printed.

Limits (also written into every report): the FMA label is a coarse genre of the uploader's choosing; "Electronic" covers
house, techno, edm, dnb and dubstep here; the call is a forced choice among four classes, so it shows nothing about
abstention or the families FMA small does not have (arabic, latin, afrobeats, amapiano, reggaeton, rnb, ballad); a 30 s
clip is not a whole song; the rhythm layer is not run (it needs stems and beats). Licence strings of FMA are read as
text, so the first run prints their counts for a human to check. Audio and scores never go to Git.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
sys.path.insert(0, str(HERE.parents[1]))

from djai.lean.genre_fit import measure, tag_prior  # noqa: E402

COARSE = ("Electronic", "Hip-Hop", "Pop", "Rock")
FAMILY_TO_COARSE = {"house": "Electronic", "techno": "Electronic", "edm": "Electronic", "dnb": "Electronic",
                    "dubstep": "Electronic", "hip_hop": "Hip-Hop", "trap": "Hip-Hop", "pop": "Pop", "rock": "Rock",
                    "metal": "Rock"}
MAX_PER_ARTIST = 3
TAG_RATE = 32000
_URL_OK = re.compile(r"^https?://(www\.)?creativecommons\.org/(licenses/by/\d\.\d|publicdomain/(zero/\d\.\d|mark/\d\.\d))/?$", re.I)
_TITLE_OK = re.compile(r"^(attribution( \d\.\d)?( (international|unported|generic))?|cc0( \d\.\d)?( universal)?|"
                       r"public domain( mark)?( \d\.\d)?)$", re.I)


def license_ok(text: str | None) -> bool:
    """True only for plain CC-BY, CC0 or public domain, as a licence URL or a licence title. Whatever else, including
    NonCommercial, NoDerivatives, ShareAlike, an empty or an unrecognised string, is False."""
    t = re.sub(r"\s+", " ", (text or "").strip())
    return bool(t) and bool(_URL_OK.match(t) or _TITLE_OK.match(t))


def read_tracks(path: Path) -> list[dict]:
    """FMA ``tracks.csv`` (three header rows: column group, field, and the index name) as dicts with the fields used here."""
    with Path(path).open(newline="", encoding="utf-8") as f:
        rows = csv.reader(f)
        groups, names = next(rows), next(rows)
        next(rows)
        group, keys = "", []
        for g, n in zip(groups, names):
            group = g or group
            keys.append(f"{group}.{n}")
        want = {"track.license": "license", "artist.id": "artist", "track.genre_top": "genre", "set.subset": "subset"}
        idx = {want[k]: keys.index(k) for k in want}
        return [{"id": int(r[0]), **{n: r[i] for n, i in idx.items()}} for r in rows if r and r[0].isdigit()]


def fma_path(track_id: int) -> str:
    """Path of a track inside ``fma_small.zip``."""
    name = f"{track_id:06d}"
    return f"fma_small/{name[:3]}/{name}.mp3"


def select_subset(tracks: list[dict], per_class: int, seed: int = 0) -> tuple[list[dict], dict]:
    """Licence-clean, artist-capped, class-capped tracks with an artist-disjoint split, and a report of what was dropped."""
    report = {"tracks_in_file": len(tracks), "licences": dict(Counter(t["license"] for t in tracks).most_common(15))}
    small = [t for t in tracks if t["subset"] == "small" and t["genre"] in COARSE]
    clean = [t for t in small if license_ok(t["license"])]
    report.update(small_in_four_genres=len(small), licence_clean=len(clean),
                  licence_clean_by_genre={g: sum(t["genre"] == g for t in clean) for g in COARSE})
    rng = np.random.default_rng(seed)
    chosen = []
    for genre in COARSE:
        pool = [t for t in clean if t["genre"] == genre]
        rng.shuffle(pool)
        per_artist: Counter = Counter()
        for t in pool:
            if len([c for c in chosen if c["genre"] == genre]) >= per_class:
                break
            if per_artist[t["artist"]] < MAX_PER_ARTIST:
                per_artist[t["artist"]] += 1
                chosen.append(t)
    rows = [{"id": str(t["id"]), "artist": t["artist"], "label": t["genre"], "license": t["license"]} for t in chosen]
    split_of = {i: s for s, ids in measure.group_split(rows, seed=seed).items() for i in ids}
    for r in rows:
        r["split"] = split_of[r["id"]]
        r["path"] = fma_path(int(r["id"]))
    report["selected_by_genre"] = {g: sum(r["label"] == g for r in rows) for g in COARSE}
    return rows, report


def family_tag_scores(tags: dict, table: dict) -> dict[str, float]:
    """The tag term of ``genre.classify`` per family (weight x best relative tag score), nothing else. Same arithmetic as
    that function's loop, so this measures what the tags contribute, not the rhythm or tempo."""
    from djai.lean import genre
    relative = genre._relative_tags(tags, table) if tags else {}
    w = table["weights"]["tags"]
    return {name: w * max(k * relative.get(label, 0.0) for label, k in fam["tags"].items())
            for name, fam in table["families"].items()}


def coarse_scores(family_scores: dict[str, float]) -> dict[str, float]:
    return {c: max(v for f, v in family_scores.items() if FAMILY_TO_COARSE.get(f) == c) for c in COARSE}


def decode(path: Path) -> np.ndarray:
    """Mono float32 at the tagger's rate with one ffmpeg call."""
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(TAG_RATE), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, dtype=np.float32)


def agreement_report(rows: list[dict]) -> dict:
    """``rows``: dicts with ``tag`` (the file's genre text or None) and ``audio_family``. Counts, rate, Wilson interval."""
    mapped = [(tag_prior.normalise_genre_tag(r.get("tag")), r["audio_family"]) for r in rows]
    present = sum(bool((r.get("tag") or "").strip()) for r in rows)
    pairs = [(m["family"], a) for m, a in mapped if m]
    agree = sum(t == a for t, a in pairs)
    lo, hi = measure.wilson(agree, len(pairs))
    by_family = {}
    for fam in sorted({t for t, _ in pairs}):
        n = sum(t == fam for t, _ in pairs)
        k = sum(t == a for t, a in pairs if t == fam)
        by_family[fam] = {"n": n, **({"agreement": round(k / n, 4)} if n >= measure.MIN_CLASS_TRACKS
                                     else {"note": f"n too small (< {measure.MIN_CLASS_TRACKS})"})}
    return {"kind": "agreement, not accuracy", "files": len(rows), "with_tag": present, "tag_mapped_to_a_family": len(pairs),
            "agree": agree, "agreement": round(agree / len(pairs), 4) if pairs else None,
            "wilson_95": [round(lo, 4), round(hi, 4)], "by_tag_family": by_family,
            "limits": ["Both the file tag and the audio call are weak labels: agreement is not accuracy.",
                       "The audio call is the tag-only (Cnn14) family ranking, without rhythm or tempo.",
                       "Files with a missing or unrecognised tag are left out of the rate, not counted as disagreement."]}


# ---------------------------------------------------------------- CLI

def cmd_select(a) -> int:
    rows, report = select_subset(read_tracks(a.tracks), a.per_class, a.seed)
    print(json.dumps(report, indent=1, ensure_ascii=False))
    if any(report["selected_by_genre"][g] == 0 for g in COARSE):
        print("REFUSED: a class has no licence-clean track", file=sys.stderr)
        return 2
    with Path(a.out).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["id", "artist", "label", "split", "license", "path"])
        w.writeheader()
        w.writerows({k: r[k] for k in w.fieldnames} for r in rows)
    Path(a.paths_out).write_text("\n".join(r["path"] for r in rows) + "\n", encoding="utf-8")
    return 0


def _tags_of(audio: np.ndarray):
    from djai.lean import genre
    scores, _ = genre.tag_windows(audio, TAG_RATE)
    return genre._named(np.mean(scores, axis=0))


def cmd_score(a) -> int:
    from djai.lean import genre
    table, cost, out = genre.rules(), measure.CostTracker(), []
    with Path(a.subset).open(newline="", encoding="utf-8") as f:
        subset = list(csv.DictReader(f))
    for r in subset:
        with cost.stage("decode"):
            audio = decode(Path(a.audio_root) / r["path"])
        cost.count_decode()
        with cost.stage("cnn14_6_windows"):
            tags = _tags_of(audio)
        cost.count_track()
        out.append({"id": r["id"], "artist": r["artist"], "label": r["label"],      # no split column: nothing is trained, so every track is test data
                    **{f"score_{c}": round(v, 6) for c, v in coarse_scores(family_tag_scores(tags, table)).items()}})
    with Path(a.out).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(out[0]))
        w.writeheader()
        w.writerows(out)
    Path(a.cost_out).write_text(json.dumps(cost.block(), indent=1), encoding="utf-8")
    return 0


def cmd_agree(a) -> int:
    from djai.lean import genre
    from djai.lean.analysis import metadata
    table, rows = genre.rules(), []
    for p in sorted(Path(a.audio_dir).iterdir()):
        if p.suffix.lower() in (".mp3", ".flac", ".wav", ".m4a", ".ogg"):
            fam = family_tag_scores(_tags_of(decode(p)), table)
            rows.append({"tag": metadata.read_genre_tag(p), "audio_family": max(sorted(fam), key=fam.get)})
    Path(a.out).write_text(json.dumps(agreement_report(rows), indent=1), encoding="utf-8")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("select")
    s.add_argument("tracks", help="FMA tracks.csv")
    s.add_argument("out", help="subset.csv")
    s.add_argument("paths_out", help="text file of the zip paths to extract")
    s.add_argument("--per-class", type=int, default=100)
    s.add_argument("--seed", type=int, default=0)
    s.set_defaults(fn=cmd_select)
    c = sub.add_parser("score")
    c.add_argument("subset")
    c.add_argument("audio_root", help="folder holding fma_small/ (extracted mp3s)")
    c.add_argument("out", help="scores.csv")
    c.add_argument("cost_out", help="cost.json")
    c.set_defaults(fn=cmd_score)
    g = sub.add_parser("agree")
    g.add_argument("audio_dir", help="folder of the owner's tagged songs (private; never committed)")
    g.add_argument("out", help="agreement.json")
    g.set_defaults(fn=cmd_agree)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
