"""Loaders for the annotation formats of public datasets, returning the same structures as the owner's CSV labels.

JAMS (.jams): beat, tempo, key_mode, segment namespaces. GiantSteps: `<id>.bpm` (one number) and `<id>.key` ("F# minor").
Ballroom / Harmonix beat files: lines of `time [beat_in_bar [bar]]` (beat_in_bar 1 = downbeat). SALAMI / Harmonix segment files:
lines of `time<TAB>label`, the last line usually `End`.

Loading a file says nothing about its licence: record each dataset's licence in the measurement note before scoring on it
(docs/analysis/LABELS.md). Every loader is pure parsing; no audio and no network.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .labels import Labels, LabelError, norm_id
from .metrics import parse_key

_END_LABELS = {"end", "silence_end"}


def _split_fields(line: str) -> list[str]:
    return [f for f in re.split(r"[\t ,;]+", line.strip()) if f != ""]


def _lines(path):
    for n, ln in enumerate(Path(path).read_text(encoding="utf-8-sig").splitlines(), 1):
        s = ln.strip()
        if s and not s.startswith("#"):
            yield n, s


def load_bpm_file(path) -> float:
    """GiantSteps-style `.bpm`: one number (first token of the first line)."""
    for n, s in _lines(path):
        try:
            v = float(_split_fields(s)[0])
        except ValueError:
            raise LabelError(f"{Path(path).name} line {n}: cannot read BPM {s!r}") from None
        if v <= 0:
            raise LabelError(f"{Path(path).name}: BPM must be positive")
        return v
    raise LabelError(f"{Path(path).name}: empty BPM file")


def load_key_file(path) -> str:
    """GiantSteps-style `.key`: 'F# minor', 'Eb major'. Returns the text, checked to be readable."""
    for n, s in _lines(path):
        try:
            parse_key(s)
        except ValueError as e:
            raise LabelError(f"{Path(path).name} line {n}: {e}") from None
        return s
    raise LabelError(f"{Path(path).name}: empty key file")


def load_beat_file(path) -> dict:
    """Ballroom / Harmonix beats: `time [beat_in_bar [bar]]` per line. Returns {'beat': [...], 'downbeat': [...]}.
    Without a second column every line is a beat and there are no downbeats."""
    beats, downs = [], []
    for n, s in _lines(path):
        f = _split_fields(s)
        try:
            t = float(f[0])
            pos = float(f[1]) if len(f) > 1 else None
        except ValueError:
            raise LabelError(f"{Path(path).name} line {n}: cannot read {s!r}") from None
        beats.append(t)
        if pos is not None and pos == 1:
            downs.append(t)
    return {"beat": sorted(beats), "downbeat": sorted(downs)}


def load_segment_file(path):
    """SALAMI / Harmonix segments: `time label` per line. Returns ([(start_s, label)], end_s or None).
    A final line labelled End gives the end time and is not a section. Labels are kept as written (SALAMI uses 'A', 'B',
    'a', 'Silence'; Harmonix uses 'intro', 'verse', 'chorus'), so only the boundary metrics are meaningful across datasets."""
    out, end = [], None
    for n, s in _lines(path):
        f = _split_fields(s)
        try:
            t = float(f[0])
        except ValueError:
            raise LabelError(f"{Path(path).name} line {n}: cannot read {s!r}") from None
        label = " ".join(f[1:]) if len(f) > 1 else ""
        if label.strip().lower() in _END_LABELS:
            end = t
        else:
            out.append((t, label))
    out.sort()
    return out, end


# --------------------------------------------------------------------------- JAMS

def _jams_obs(ann: dict) -> list[dict]:
    data = ann.get("data", [])
    if isinstance(data, dict):                                  # dense layout: {"time": [...], "value": [...], ...}
        keys = list(data)
        n = len(data[keys[0]]) if keys else 0
        return [{k: data[k][i] for k in keys} for i in range(n)]
    return [{k: v for k, v in d.items()} for d in data]


def _jams_key(value: str) -> str | None:
    """'C:major', 'Db:minor' -> 'C major'. Other modes (dorian ...) and 'N' are not readable as major/minor -> None."""
    s = str(value).strip()
    if ":" not in s:
        return None
    tonic, mode = s.split(":", 1)
    mode = mode.strip().lower()
    if mode not in ("major", "minor"):
        return None
    try:
        parse_key(f"{tonic} {mode}")
    except ValueError:
        return None
    return f"{tonic} {mode}"


def load_jams(path) -> dict:
    """Read the parts of a JAMS file the harness scores. Keys present only when found:
    bpm (first tempo annotation), key (first key_mode annotation that is major/minor), beat/downbeat (beat namespace,
    position 1 = downbeat, or time-only beats), sections [(start_s, label)] and end_s (first segment_* annotation,
    preferring segment_salami_upper / segment_open), duration_s (file_metadata)."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise LabelError(f"{Path(path).name}: not valid JSON ({e})") from None
    anns = doc.get("annotations", [])
    out: dict = {}
    dur = (doc.get("file_metadata") or {}).get("duration")
    if isinstance(dur, (int, float)) and dur > 0:
        out["duration_s"] = float(dur)
    for a in anns:
        ns, obs = a.get("namespace", ""), _jams_obs(a)
        if not obs:
            continue
        if ns.startswith("tempo") and "bpm" not in out:
            try:
                v = float(obs[0]["value"])
            except (KeyError, TypeError, ValueError):
                continue
            if v > 0:
                out["bpm"] = v
        elif ns.startswith("key") and "key" not in out:
            k = _jams_key(obs[0].get("value", ""))
            if k:
                out["key"] = k
        elif ns.startswith("beat") and "beat" not in out:
            beats, downs = [], []
            for o in obs:
                t = float(o["time"])
                beats.append(t)
                v = o.get("value")
                if isinstance(v, (int, float)) and v == 1:
                    downs.append(t)
            out["beat"], out["downbeat"] = sorted(beats), sorted(downs)
    segs = [a for a in anns if a.get("namespace", "").startswith("segment") and _jams_obs(a)]
    segs.sort(key=lambda a: 0 if a["namespace"] in ("segment_salami_upper", "segment_open") else 1)
    if segs:
        obs = sorted(_jams_obs(segs[0]), key=lambda o: float(o["time"]))
        out["sections"] = [(float(o["time"]), str(o.get("value", ""))) for o in obs]
        last = obs[-1]
        if last.get("duration") is not None:
            out["end_s"] = float(last["time"]) + float(last["duration"])
    return out


# --------------------------------------------------------------------------- folder scan

def load_dataset_labels(folder, into: Labels | None = None) -> Labels:
    """Scan a folder (recursively) for `<id>.jams`, `<id>.bpm`, `<id>.key`, `<id>.beats` (Ballroom/Harmonix beats) and
    `<id>.segments` (SALAMI/Harmonix segments) and fill a Labels object. For SALAMI's layout `<id>/textfile1_uppercase.txt`
    is read as segments too. Rename or symlink other layouts to these names. Ids are the file stem (or the SALAMI folder name).
    No genre or bar-1 labels come from datasets, so those metrics stay empty."""
    root = Path(folder)
    if not root.is_dir():
        raise LabelError(f"dataset folder not found: {root}")
    lab = into or Labels()

    def track(tid: str) -> dict:
        return lab.tracks.setdefault(norm_id(tid), {"id": tid, "bpm": None, "bar1_s": None, "key": None, "genre": None,
                                                    "notes": "dataset"})

    def put_beats(tid, b):
        if b["beat"]:
            lab.beats[norm_id(tid)] = {"beat": b["beat"], "downbeat": b["downbeat"]}

    for f in sorted(root.rglob("*")):
        if not f.is_file():
            continue
        ext, tid = f.suffix.lower(), f.stem
        if ext == ".jams":
            j = load_jams(f)
            if "bpm" in j:
                track(tid)["bpm"] = j["bpm"]
            if "key" in j:
                track(tid)["key"] = j["key"]
            if "beat" in j:
                put_beats(tid, j)
            if "sections" in j:
                lab.sections[norm_id(tid)] = j["sections"]
        elif ext == ".bpm":
            track(tid)["bpm"] = load_bpm_file(f)
        elif ext == ".key":
            track(tid)["key"] = load_key_file(f)
        elif ext == ".beats":
            put_beats(tid, load_beat_file(f))
        elif ext == ".segments":
            lab.sections[norm_id(tid)] = load_segment_file(f)[0]
        elif f.name == "textfile1_uppercase.txt":
            lab.sections[norm_id(f.parent.name)] = load_segment_file(f)[0]
    return lab
