"""The licence gate of the from-scratch splitter's training data: nothing is mixed without a manifest row that says why it may.

One JSON object per line: path (relative to the manifest's folder), category (drums, percussion, bass, vocals, melody), source,
licence (an id in ALLOWED), url (where the licence words were read), author (attribution), group (song / session / singer id),
split (train or val). ``percussion`` (darbuka, riq, claps, shakers) is mixed into the drums target."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for p in (ROOT, ROOT / "src", ROOT / "tools" / "qa", ROOT / "tools" / "qa" / "stembench"):
    sys.path.insert(0, str(p))
import licence_safe as LS  # noqa: E402
from tools.stemtrain.own3 import data as D  # noqa: E402

ALLOWED = ("CC0-1.0", "CC-BY-3.0", "CC-BY-4.0", "OWN")          # no NC, ND, SA or unknown
CATEGORIES = ("drums", "percussion", "bass", "vocals", "melody")
TARGET_OF = {"drums": 0, "percussion": 0, "bass": 1, "vocals": 2, "melody": 3}
FIELDS = ("path", "category", "source", "licence", "url", "author", "group", "split")


def check_row(row: dict, heldout: set[str], where: str) -> None:
    missing = [k for k in FIELDS if not str(row.get(k, "")).strip()]
    if missing:
        raise SystemExit(f"{where}: missing {', '.join(missing)}")
    if row["licence"] not in ALLOWED:
        raise SystemExit(f"{where}: licence {row['licence']!r} is not allowed (only {', '.join(ALLOWED)})")
    if row["category"] not in CATEGORIES:
        raise SystemExit(f"{where}: unknown category {row['category']!r}")
    if row["split"] not in ("train", "val"):
        raise SystemExit(f"{where}: split must be train or val")
    LS.refuse_restricted(row["path"], row["source"], row["url"])
    for tid in heldout:
        if tid in row["path"] or tid == row["group"]:
            raise SystemExit(f"{where}: held-out test track {tid} may not be used for training or selection")


def load(path: Path, split: str = "train") -> list[dict]:
    path = Path(path)
    heldout = D.heldout_ids()
    rows, groups = [], {}
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        check_row(row, heldout, f"{path.name}:{n}")
        key = (row["source"], row["group"])
        if groups.setdefault(key, row["split"]) != row["split"]:
            raise SystemExit(f"{path.name}:{n}: group {row['group']} is in both train and val")
        if row["split"] == split:
            rows.append(row | {"file": str(path.parent / row["path"])})
    if not rows:
        raise SystemExit(f"{path}: no {split} rows")
    return rows


def attribution(rows: list[dict]) -> str:
    """The NOTICE text CC BY requires: one line per (source, author, licence, address)."""
    seen = sorted({(r["source"], r["author"], r["licence"], r["url"]) for r in rows})
    return "".join(f"- {s}: {a}, {lic}, {u}\n" for s, a, lic, u in seen)
