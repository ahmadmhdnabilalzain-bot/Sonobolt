"""Read `analysis_record/1` files (docs/analysis/ANALYSIS-SPEC.md section 2) into the few fields the scorers need.

A feature stub `{"status": "not_run"|"failed"}` or a missing field gives None, and the runner counts it as not available
rather than as wrong.
"""
from __future__ import annotations

import json
from pathlib import Path

from .labels import norm_id

AUDIO_EXT = {".wav", ".mp3", ".flac", ".m4a", ".ogg", ".aac", ".aif", ".aiff", ".opus"}


def _usable(block):
    return block if isinstance(block, dict) and "status" not in block else None


def find_tracks(folder) -> dict[str, str]:
    """{norm id: file name} for audio files in a folder. A file belongs to id X when its stem is X or starts with X followed by
    a non-alphanumeric separator ('01 - Name.mp3', '01_name.wav'). Only names are read: no audio is opened."""
    out: dict[str, str] = {}
    for f in sorted(Path(folder).iterdir()):
        if f.suffix.lower() not in AUDIO_EXT:
            continue
        stem = f.stem
        j = 0
        while j < len(stem) and stem[j].isalnum():
            j += 1
        out.setdefault(norm_id(stem[:j] if j < len(stem) else stem), f.name)
    return out


def load_record(records_dir, track_id: str):
    """<records>/<id>.json or <records>/<id>/analysis_record.json, matched by norm id. None if absent."""
    d = Path(records_dir)
    want = norm_id(track_id)
    for f in sorted(d.iterdir()):
        if f.is_file() and f.suffix == ".json" and norm_id(f.stem) == want:
            return json.loads(f.read_text(encoding="utf-8"))
        if f.is_dir() and norm_id(f.name) == want and (f / "analysis_record.json").exists():
            return json.loads((f / "analysis_record.json").read_text(encoding="utf-8"))
    return None


def predictions(rec: dict) -> dict:
    """The fields the harness scores, each None when the record has no usable value."""
    bpm_b = _usable(rec.get("bpm"))
    grid = _usable(rec.get("beat_grid"))
    key = _usable(rec.get("key"))
    genre = _usable(rec.get("genre"))
    lyr = _usable(rec.get("lyrics"))
    secs = rec.get("sections")
    src = rec.get("source") or {}
    sections = None
    if isinstance(secs, list) and secs:
        sections = [(float(s["start_s"]), str(s["label"]).lower(), s.get("label_source")) for s in secs
                    if "start_s" in s and "label" in s]
        sections.sort()
    spans = None
    if lyr is not None and isinstance(lyr.get("explicit_spans"), list):
        spans = [(float(s["start_s"]), float(s["end_s"])) for s in lyr["explicit_spans"]]
    words = None
    if lyr is not None and isinstance(lyr.get("words"), list):
        words = " ".join(str(w.get("text", "")) for w in lyr["words"])
    ranked = None
    if genre is not None:
        ranked = [str(r["family"]).lower() for r in genre.get("ranked") or [] if "family" in r]
        if genre.get("family") and (not ranked or ranked[0] != str(genre["family"]).lower()):
            ranked = [str(genre["family"]).lower()] + ranked
    section_keys = None
    if key is not None:
        sk = key.get("section_keys")
        if isinstance(sk, list) and sk:
            section_keys = [(float(x["start_s"]), float(x["end_s"]), x.get("camelot") or x.get("traditional")) for x in sk
                            if x.get("camelot") or x.get("traditional")] or None
        elif isinstance(key.get("changes"), list) and key["changes"] and isinstance(src, dict) and src.get("duration_s"):
            ch = sorted((float(c["at_s"]), c["camelot"]) for c in key["changes"] if "at_s" in c and c.get("camelot"))
            first = key.get("camelot") or key.get("traditional")
            if first:
                pts = [(0.0, first)] + ch
                ends = [t for t, _ in pts[1:]] + [float(src["duration_s"])]
                section_keys = [(t, e, k) for (t, k), e in zip(pts, ends)]
    return {
        "section_keys": section_keys,
        "bpm": bpm_b.get("value") if bpm_b else None,
        "mode": grid.get("mode") if grid else None,
        "beats": grid.get("beats") if grid else None,
        "downbeats": grid.get("downbeats") if grid else None,
        "key_camelot": key.get("camelot") if key else None,
        "key_traditional": key.get("traditional") if key else None,
        "genre_ranked": ranked or None,
        "sections": sections,
        "explicit_spans": spans,
        "lyrics_text": words,
        "duration_s": src.get("duration_s") if isinstance(src, dict) else None,
    }
