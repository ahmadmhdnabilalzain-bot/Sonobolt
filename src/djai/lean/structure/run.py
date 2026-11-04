"""``run_track`` (read a track's caches, build, write structure.json) and the command line."""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import numpy as np

from ..lyrics_ref import fetch_reference, load_section_reference
from .build import build_structure
from .features import load_or_compute_features
from .onsets import vocal_envelope

log = logging.getLogger("djai.lean.structure")     # not __name__: under python -m that is __main__

DESCRIPTION = "Song structure (verse 1, every chorus) from reference lyrics aligned to this file."


def _load_words(track_dir: Path, record: dict) -> list[dict]:
    prefer = ["asr_mvsep.json", "asr.json"] if record.get("stems", {}).get("provider") == "MVSEP" \
        else ["asr.json", "asr_mvsep.json"]
    for name in prefer:
        p = track_dir / name
        if p.exists():
            return json.loads(p.read_text()).get("words", [])
    return []


def _public(sec: dict | None) -> dict | None:
    if sec is None:
        return None
    keep = ("label", "index", "start_bar", "end_bar", "start_s", "first_word_s", "pickup", "confidence",
            "first_word_beat", "snap_rule", "onset_source", "last_word_end_s", "start_rule", "end_rule",
            "moved_from", "lead_in_text", "split_of", "ref_lines", "candidates", "qa")
    return {k: (round(sec[k], 3) if isinstance(sec.get(k), float) else sec.get(k)) for k in keep if k in sec}


def _json_default(x):
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.floating):
        return round(float(x), 4)
    if isinstance(x, np.ndarray):
        return x.tolist()
    raise TypeError(f"not JSON serializable: {type(x).__name__}")


def run_track(track_dir: str | Path, *, offline: bool = False, refresh: bool = False,
              write: bool = True, vocal_onsets: bool = True, phrase: bool = True,
              section_labels: bool = True, use_reference: bool = True) -> dict:
    """``use_reference=False``: ASR-only structure (no LRCLIB lines) - the normal case
    for client uploads; used to measure that path on songs that do have a reference."""
    track_dir = Path(track_dir)
    record = json.loads((track_dir / "analysis.json").read_text())
    words = _load_words(track_dir, record)
    ref = fetch_reference(track_dir, offline=offline, refresh=refresh) if use_reference else None
    env = None
    if vocal_onsets:
        vp = Path(record.get("stems", {}).get("paths", {}).get("vocals", ""))
        for cand in ([vp] if vp.is_absolute() else [track_dir.parent.parent / vp, track_dir / vp]):
            if cand.is_file():
                env = vocal_envelope(cand)
                break
    feats = load_or_compute_features(track_dir, record) if phrase else None
    sref = load_section_reference(track_dir, ref) if (section_labels and ref) else None
    st = build_structure(record, words, ref, vocal_env=env, features=feats, section_ref=sref)
    st["bars_version"] = int(record.get("version", 1))
    st["sections"] = [_public(s) for s in st["sections"]]
    st["choruses"] = [_public(s) for s in st["choruses"]]
    st["verse1"] = _public(st["verse1"])
    st["mix_chorus"] = _public(st["mix_chorus"])
    st = json.loads(json.dumps(st, default=_json_default))          # numpy scalars -> plain JSON types
    if write:
        (track_dir / "structure.json").write_text(json.dumps(st, indent=1, ensure_ascii=False))
    return st


def _summary(name: str, st: dict) -> str:
    ref = st["reference"]
    v = st["verse1"]
    mc = st["mix_chorus"]
    ch = " ".join(f"{c['start_bar']}-{c['end_bar']}" for c in st["choruses"])
    return (f"{name} {st['source']:<17} cov={ref['coverage'] if ref else '-':<5} "
            f"verse1={v['start_bar'] if v else '-':<4} choruses=[{ch}] "
            f"mix={str(mc['start_bar']) + '-' + str(mc['end_bar']) if mc else '-'} "
            f"viol={len(st['cue_violations'])} warn={len(st['warnings'])}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.structure", description=DESCRIPTION)
    ap.add_argument("tracks", nargs="*", help="track work dirs (tracks/NN)")
    ap.add_argument("--all", metavar="DIR", help="every sub-dir of DIR that has analysis.json")
    ap.add_argument("--offline", action="store_true", help="never query LRCLIB (cache only)")
    ap.add_argument("--refresh", action="store_true", help="re-query LRCLIB, ignore cache")
    ap.add_argument("--no-section-labels", action="store_true",
                    help="ignore cached published section labels (section_ref.json): automatic detection only")
    ap.add_argument("--import-sections", metavar="JSON",
                    help="write tracks/NN/section_ref.json from a structure_reference.json first")
    a = ap.parse_args(argv)
    dirs = [Path(t) for t in a.tracks]
    if a.all:
        dirs += sorted(p for p in Path(a.all).iterdir() if (p / "analysis.json").exists())
    if a.import_sections:
        from ..lyrics_ref import import_section_reference

        roots = {d.parent for d in dirs}
        for root in roots:
            print("section labels imported:", " ".join(import_section_reference(a.import_sections, root)))
    if not dirs:
        ap.error("no tracks given")
    rc = 0
    for d in dirs:
        try:
            st = run_track(d, offline=a.offline, refresh=a.refresh, section_labels=not a.no_section_labels)
            print(_summary(d.name, st))
        except Exception as e:     # one broken track must not stop a batch
            log.error("%s ERROR %r", d.name, e)
            rc = 1
    return rc
