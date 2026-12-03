"""Loaders for the owner's hand-filled label files (CSV, UTF-8, one folder per label set).

Files (all optional; an empty cell means "not labelled", and that song is left out of that metric):
  tracks.csv    track_id,bpm,bar1_s,key,genre,notes
  sections.csv  track_id,start_s,label
  explicit.csv  track_id,start_s,end_s,word
  beats.csv     track_id,time_s,kind            kind = beat | downbeat (every beat of the songs you chose to mark)
  lyrics/<track_id>.txt                         hand-corrected lyrics, for the word error rate (private, never in Git)
Lines starting with # and blank lines are ignored. Times are seconds (83.5) or m:ss(.s) (1:23.5).
"""
from __future__ import annotations

import csv
from pathlib import Path

SECTION_LABELS = ("intro", "verse", "pre_chorus", "chorus", "post_chorus", "bridge", "build", "drop", "breakdown",
                  "instrumental", "outro")


class LabelError(ValueError):
    pass


def norm_id(track_id: str) -> str:
    """Key used to match ids across labels, records and file names: '01' and '1' are the same song."""
    s = str(track_id).strip()
    return str(int(s)) if s.isdigit() else s.casefold()


def parse_time(text: str, where: str = "") -> float:
    s = str(text).strip()
    try:
        if ":" in s:
            minutes, _, seconds = s.partition(":")
            return int(minutes) * 60 + float(seconds)
        return float(s)
    except ValueError:
        raise LabelError(f"{where}: cannot read time {text!r} (use 83.5 or 1:23.5)") from None


def _rows(path: Path, required: tuple[str, ...]):
    """Yield (line_no, dict) for a CSV, skipping comments; fail clearly on a missing column."""
    with path.open(encoding="utf-8-sig", newline="") as fh:
        lines = [(n, ln) for n, ln in enumerate(fh, 1) if ln.strip() and not ln.lstrip().startswith("#")]
    if not lines:
        return
    header = next(csv.reader([lines[0][1]]))
    header = [h.strip().lower() for h in header]
    missing = [c for c in required if c not in header]
    if missing:
        raise LabelError(f"{path.name}: missing column(s) {', '.join(missing)}; header is {','.join(header)}")
    for n, ln in lines[1:]:
        cells = next(csv.reader([ln]))
        row = {h: (cells[i].strip() if i < len(cells) else "") for i, h in enumerate(header)}
        if not row.get("track_id"):
            continue
        yield n, row


class Labels:
    """Everything the owner marked. Ids are kept as written; look up with norm_id()."""

    def __init__(self):
        self.tracks: dict[str, dict] = {}       # norm id -> {id, bpm, bar1_s, key, genre, notes}
        self.sections: dict[str, list] = {}     # norm id -> [(start_s, label)]
        self.explicit: dict[str, list] = {}     # norm id -> [(start_s, end_s, word)]
        self.beats: dict[str, dict] = {}        # norm id -> {"beat": [...], "downbeat": [...]}
        self.lyrics: dict[str, str] = {}        # norm id -> text
        self.warnings: list[str] = []

    def ids(self) -> list[str]:
        seen = set(self.tracks) | set(self.sections) | set(self.explicit) | set(self.beats) | set(self.lyrics)
        return sorted(seen, key=lambda k: (not k.isdigit(), int(k) if k.isdigit() else 0, k))


def load_labels(folder) -> Labels:
    d = Path(folder)
    if not d.is_dir():
        raise LabelError(f"label folder not found: {d}")
    lab = Labels()
    p = d / "tracks.csv"
    if p.exists():
        for n, row in _rows(p, ("track_id",)):
            where = f"tracks.csv line {n}"
            rec = {"id": row["track_id"], "bpm": None, "bar1_s": None, "key": None, "genre": None,
                   "notes": row.get("notes", "")}
            if row.get("bpm"):
                try:
                    rec["bpm"] = float(row["bpm"])
                except ValueError:
                    raise LabelError(f"{where}: cannot read bpm {row['bpm']!r}") from None
                if rec["bpm"] <= 0:
                    raise LabelError(f"{where}: bpm must be positive")
            if row.get("bar1_s"):
                rec["bar1_s"] = parse_time(row["bar1_s"], where)
            if row.get("key"):
                from .metrics import parse_key
                try:
                    parse_key(row["key"])
                except ValueError as e:
                    raise LabelError(f"{where}: {e}") from None
                rec["key"] = row["key"]
            if row.get("genre"):
                rec["genre"] = row["genre"].strip().lower()
            key = norm_id(row["track_id"])
            if key in lab.tracks:
                raise LabelError(f"{where}: track {row['track_id']} appears twice")
            lab.tracks[key] = rec
    p = d / "sections.csv"
    if p.exists():
        for n, row in _rows(p, ("track_id", "start_s", "label")):
            where = f"sections.csv line {n}"
            if not row["label"]:
                raise LabelError(f"{where}: empty label")
            name = row["label"].strip().lower().replace("-", "_").replace(" ", "_")
            if name not in SECTION_LABELS:
                lab.warnings.append(f"{where}: label {name!r} is not in the section vocabulary {SECTION_LABELS}")
            lab.sections.setdefault(norm_id(row["track_id"]), []).append((parse_time(row["start_s"], where), name))
        for k in lab.sections:
            lab.sections[k].sort()
    p = d / "explicit.csv"
    if p.exists():
        for n, row in _rows(p, ("track_id", "start_s", "end_s")):
            where = f"explicit.csv line {n}"
            s, e = parse_time(row["start_s"], where), parse_time(row["end_s"], where)
            if e < s:
                raise LabelError(f"{where}: end before start")
            lab.explicit.setdefault(norm_id(row["track_id"]), []).append((s, e, row.get("word", "")))
        for k in lab.explicit:
            lab.explicit[k].sort()
    p = d / "beats.csv"
    if p.exists():
        for n, row in _rows(p, ("track_id", "time_s")):
            kind = (row.get("kind") or "beat").lower()
            if kind not in ("beat", "downbeat"):
                raise LabelError(f"beats.csv line {n}: kind must be beat or downbeat")
            entry = lab.beats.setdefault(norm_id(row["track_id"]), {"beat": [], "downbeat": []})
            t = parse_time(row["time_s"], f"beats.csv line {n}")
            entry[kind].append(t)
            if kind == "downbeat":
                entry["beat"].append(t)             # a downbeat is also a beat
        for v in lab.beats.values():
            v["beat"] = sorted(set(v["beat"]))
            v["downbeat"].sort()
    ld = d / "lyrics"
    if ld.is_dir():
        for f in sorted(ld.glob("*.txt")):
            lab.lyrics[norm_id(f.stem)] = f.read_text(encoding="utf-8")
    return lab
