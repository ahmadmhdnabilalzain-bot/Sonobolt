"""Assemble ``analysis_record.json`` (schema ``analysis_record/1``) for one track from its work-folder caches.

Reads ``analysis.json``, ``structure.json``, ``profile.json``, ``waveform_v2.json`` and ``asr*.json`` when they
exist (a missing or unreadable cache is a flag, never a crash), asks each feature module for its block, and
checks the result against the schema. A feature module that raises becomes ``{"status": "failed"}``; the
exception text is not copied (it can quote a path). Nothing here is called by the order flow yet.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Callable
from pathlib import Path

from djai import __version__

from . import (audit, beat_grid, bpm_window, clean_edit, explicit, genre_record, key, lyrics_record, metadata,
               preflight, schema, sections, source_quality, spectrum, timeline, waveform_record)
from .schema import SCHEMA_ID, status_block

RECORD_NAME = "analysis_record.json"
CACHES = {"analysis": "analysis.json", "structure": "structure.json", "profile": "profile.json",
          "waveform": "waveform_v2.json", "music": "music.json"}
RUNS_ON = "own-machine"


@dataclass
class TrackContext:
    """What a feature module may read. ``caches`` maps a name to its parsed JSON, or None when missing."""
    track_dir: Path
    track_id: str
    caches: dict = field(default_factory=dict)
    asr: dict | None = None
    flags: list = field(default_factory=list)
    audio_path: Path | None = None            # private input for tag reading; never copied to the record
    filename: str | None = None
    # (start_s, end_s) -> (stems_or_mix, rate): audio for one span, for features that need it (key.section_keys).
    audio_loader: Callable | None = None


def _load_json(path: Path, flags: list, name: str):
    if not path.is_file():
        flags.append(f"{name}_cache_missing")
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        flags.append(f"{name}_cache_unreadable")
        return None
    if not isinstance(data, dict):
        flags.append(f"{name}_cache_unreadable")
        return None
    return data


def load_context(track_dir: str | Path, track_id: str | None = None, audio_path: str | Path | None = None,
                 filename: str | None = None) -> TrackContext:
    track_dir = Path(track_dir)
    flags: list[str] = []
    caches = {name: _load_json(track_dir / fn, flags, name) for name, fn in CACHES.items()}
    asr = None
    for cand in ("asr.json", "asr_mvsep.json"):          # the one the analysis used; asr.json first
        if (track_dir / cand).is_file():
            asr = _load_json(track_dir / cand, flags, "asr")
            if asr is not None:
                break
    else:
        flags.append("asr_cache_missing")
    return TrackContext(track_dir=track_dir, track_id=track_id or track_dir.name, caches=caches, asr=asr,
                        flags=flags, audio_path=Path(audio_path) if audio_path else None, filename=filename)


def _source(ctx: TrackContext) -> dict:
    src = (ctx.caches.get("analysis") or {}).get("source") or {}
    sha, dur, rate = src.get("sha256"), src.get("duration_s"), src.get("sample_rate")
    return {"sha256": sha if isinstance(sha, str) else None,
            "duration_s": float(dur) if isinstance(dur, (int, float)) else None,
            "sample_rate": int(rate) if isinstance(rate, (int, float)) else None,
            "channels": None}


def _engine(ctx: TrackContext) -> dict:
    models = {}
    asr_model = ((ctx.caches.get("analysis") or {}).get("lyrics") or {}).get("model")
    if isinstance(asr_model, str):
        models["asr"] = asr_model
    return {"version": os.environ.get("DJAI_GIT_SHA") or __version__, "precision": "unknown", "models": models}


def _processing(ctx: TrackContext) -> dict:
    ref = (ctx.caches.get("structure") or {}).get("reference")
    # structure.json holds a reference-lyrics block only when LRCLIB was queried (development; off in production)
    return {"runs_on": RUNS_ON, "outside_calls": ["lrclib"] if isinstance(ref, dict) and ref else [],
            "elapsed_s": {}}


def _guard(fn, *args):
    try:
        return fn(*args), None
    except Exception as exc:                                # a feature must not take the record down
        return None, status_block("failed", f"{type(exc).__name__} in feature module")


def assemble(track_dir: str | Path, *, track_id: str | None = None, audio_path: str | Path | None = None,
             filename: str | None = None, user_meta: dict | None = None, check: bool = True) -> dict:
    """The analysis record of one track. With ``check`` (default) a record that fails the schema or holds a
    path-like string raises ``ValueError``: that is a bug in a feature module, not bad input."""
    ctx = load_context(track_dir, track_id, audio_path, filename)
    language = ((ctx.caches.get("analysis") or {}).get("lyrics") or {}).get("language")
    flags = list(ctx.flags)

    meta, bad = _guard(metadata.build, ctx.audio_path, None, ctx.filename, user_meta,
                       language if isinstance(language, str) else None)
    if bad:
        meta = {"title": None, "artist": None, "album": None, "source": "unknown", "cleaned_from": None,
                "language": None}
        flags.append("metadata_failed")

    blocks = {}
    for name, mod in (("bpm", bpm_window), ("beat_grid", beat_grid), ("key", key),
                      ("waveform", waveform_record), ("genre", genre_record)):
        got, bad = _guard(mod.build, ctx)
        blocks[name] = bad or got
    tl, bad = _guard(timeline.build, ctx)                 # optional block: the delivered file's playback lead
    if bad or tl is not None:
        blocks["timeline"] = bad or tl
    au, bad = _guard(audit.build, ctx)                    # optional block: upload silence audit
    blocks["audit"] = bad or au
    for name, mod in (("spectrum", spectrum), ("source_quality", source_quality)):
        got, bad = _guard(mod.build, ctx)                 # optional blocks: present only once analyze has stored them
        if bad or not schema.is_status_block(got) or got["status"] != "not_run":
            blocks[name] = bad or got
    pf, bad = _guard(preflight.build, ctx)                # optional block: flags on the source file
    blocks["preflight"] = bad or pf
    sec, bad = _guard(sections.build, ctx)
    if bad or not isinstance(sec, dict) or "sections" not in sec or "sections_status" not in sec:
        sec = {"sections": [], "sections_status": bad or status_block("failed", "sections module returned no blocks")}
    lyr, bad = _guard(lyrics_record.build, ctx)
    lyr = bad or lyr
    if not schema.is_status_block(lyr):
        for mod in (explicit, clean_edit):
            nxt, bad = _guard(mod.apply, ctx, lyr)
            if bad:
                lyr = bad
                break
            lyr = nxt

    content = (sec.get("sections_status") or {}).get("content")          # first/last sound, from the waveform
    src_block = _source(ctx)
    if isinstance(content, dict):
        src_block["content_start_s"] = content["content_start_s"]
        src_block["content_end_s"] = content["content_end_s"]

    status_of = {**blocks, "lyrics": lyr, "sections": sec["sections_status"]}
    marked = {n: b["status"] for n, b in sorted(status_of.items()) if schema.is_status_block(b)}
    limits = ["Scores and confidences are heuristic rankings, not probabilities.",
              "A block marked not_run or failed was not produced for this track."]
    record = {
        "schema": SCHEMA_ID, "track_id": ctx.track_id, "source": src_block, "engine": _engine(ctx),
        "processing": _processing(ctx), "metadata": meta, **blocks, **sec, "lyrics": lyr,
        "qa": {"status": "degraded" if flags or "failed" in marked.values() else "ok",
               "flags": flags + [f"{n}_{state}" for n, state in marked.items()], "limits": limits},
    }
    if check:
        problems = schema.validate(record) + [f"leak {x}" for x in schema.leaks(record)]
        if problems:
            raise ValueError("analysis record invalid: " + "; ".join(problems[:5]))
    return record


def write(track_dir: str | Path, **kwargs) -> Path:
    """Assemble and write ``analysis_record.json`` into the track's work folder."""
    track_dir = Path(track_dir)
    out = track_dir / RECORD_NAME
    out.write_text(json.dumps(assemble(track_dir, **kwargs), indent=1, ensure_ascii=False), encoding="utf-8")
    return out
