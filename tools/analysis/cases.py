"""The one data contract of the scoreboard: a *case* (a song with what is known about it) and a *prediction*.

A case set is a folder outside git::

    <data>/cases/<dataset>/<id>.json      truth of one song (schema below)
    <data>/audio/...                      the audio it points to

Truth fields. Every label is optional: ``None`` or missing means "not known", and the metric is not counted.

======================  ==========================================================================================
id, dataset             unique inside the dataset; file-name safe
split                   "tune" (may be used to choose thresholds) or "heldout" (only for reporting)
audio                   path, absolute or relative to <data>
duration_s              seconds
bpm                     the one tempo of a constant-tempo song; None when the tempo changes
beats, downbeats        seconds, sorted
key                     "A minor", "F# major" (a single key; None when the song modulates or has no key)
sections                [[start_s, label], ...]
section_labels          "engine" when the labels use the record's vocabulary (intro, verse, chorus ...), else "other"
                        (then only boundaries are scored)
vocal_spans             [[start_s, end_s], ...] where somebody sings or talks as part of the song; [] = no voice at all
tags                    free strings ("beatless_intro", "three_four"), used to group results
======================  ==========================================================================================

A prediction (engine or comparison program) is a dict with the keys of ``PREDICTION_KEYS``; ``None`` = the program does
not give that value.
"""
from __future__ import annotations

import json
from pathlib import Path

PREDICTION_KEYS = ("bpm", "beats", "downbeats", "key", "sections", "vocal_spans")
SPLITS = ("tune", "heldout")
ID_OK = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.")


class CaseError(ValueError):
    pass


def validate(case: dict) -> dict:
    for k in ("id", "dataset", "audio", "split"):
        if not case.get(k):
            raise CaseError(f"case without {k!r}: {case.get('id')!r}")
    for k in ("id", "dataset"):
        if set(case[k]) - ID_OK or case[k].startswith("."):
            raise CaseError(f"{k} {case[k]!r} is not file-name safe")
    if case["split"] not in SPLITS:
        raise CaseError(f"{case['id']}: split must be one of {SPLITS}")
    for k in ("beats", "downbeats"):
        v = case.get(k)
        if v and any(b < a for a, b in zip(v, v[1:])):
            raise CaseError(f"{case['id']}: {k} not sorted")
    return case


def write_case(data_dir: str | Path, case: dict) -> Path:
    validate(case)
    out = Path(data_dir) / "cases" / case["dataset"] / f"{case['id']}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(case, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def load_cases(data_dir: str | Path, datasets=None, split: str | None = None) -> list[dict]:
    """All cases, sorted by (dataset, id). ``audio`` comes back absolute."""
    root = Path(data_dir)
    out = []
    for f in sorted((root / "cases").glob("*/*.json")):
        case = validate(json.loads(f.read_text(encoding="utf-8")))
        if datasets and case["dataset"] not in datasets:
            continue
        if split and case["split"] != split:
            continue
        audio = Path(case["audio"])
        case["audio"] = str(audio if audio.is_absolute() else root / audio)
        out.append(case)
    return out


def empty_prediction() -> dict:
    return {k: None for k in PREDICTION_KEYS}
