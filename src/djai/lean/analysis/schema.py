"""``analysis_record/1``: the schema of one track's analysis record, and a small validator.

The schema is a plain dict (JSON Schema draft 2020-12 vocabulary) so the engine needs no extra package at run
time. ``docs/analysis/analysis-record.schema.json`` is the same dict written out for people and other tools;
a test keeps the two equal (regenerate with ``python -m djai.lean.analysis.schema``).

Every feature block is either a full block or ``{"status": "not_run"|"failed", "reason": "..."}``, never
silently absent (docs/analysis/ANALYSIS-SPEC.md, section 2). Every ``score``/``confidence`` field is a
heuristic ranking, not a probability. New fields are additive within the same version.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SCHEMA_ID = "analysis_record/1"
STATUSES = ("not_run", "failed")

_NUM = {"type": "number"}
_NUM_OR_NULL = {"type": ["number", "null"]}
_STR = {"type": "string"}
_STR_OR_NULL = {"type": ["string", "null"]}
_NUMS = {"type": "array", "items": _NUM}


def _obj(required: list[str], properties: dict) -> dict:
    return {"type": "object", "required": required, "properties": properties}


def _own_status(properties: dict, required: list[str]) -> dict:
    """A full block that states its own status (``ok`` or ``uncertain``) and a plain reason."""
    return _block(_obj(["status", "reason", *required], {
        "status": {"enum": ["ok", "uncertain"]}, "reason": {"type": "string", "minLength": 1}, **properties}))


def _items(required: list[str], properties: dict) -> dict:
    return {"type": "array", "items": _obj(required, properties)}


def _block(full: dict) -> dict:
    """A feature block: the full shape, or the not-run / failed marker."""
    return {"oneOf": [{"$ref": "#/$defs/status_block"}, full]}


SCHEMA: dict = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": SCHEMA_ID,
    "title": "Track analysis record",
    "type": "object",
    "required": ["schema", "track_id", "source", "engine", "processing", "metadata", "bpm", "beat_grid", "key",
                 "waveform", "sections", "sections_status", "genre", "lyrics", "qa"],
    "$defs": {
        "status_block": {
            "type": "object", "required": ["status", "reason"],
            "properties": {"status": {"enum": list(STATUSES)}, "reason": {"type": "string", "minLength": 1}},
        },
    },
    "properties": {
        "schema": {"const": SCHEMA_ID},
        "track_id": {"type": "string", "minLength": 1},
        "source": _obj(["sha256", "duration_s", "sample_rate", "channels"], {
            "sha256": _STR_OR_NULL, "duration_s": _NUM_OR_NULL,
            "sample_rate": {"type": ["integer", "null"]}, "channels": {"type": ["integer", "null"]}}),
        "engine": _obj(["version", "precision", "models"], {
            "version": _STR_OR_NULL, "precision": {"enum": ["fast", "high", "unknown"]},
            "models": {"type": "object", "additionalProperties": {"type": "string"}}}),
        "processing": _obj(["runs_on", "outside_calls", "elapsed_s"], {
            "runs_on": _STR, "outside_calls": {"type": "array", "items": _STR},
            "elapsed_s": {"type": "object", "additionalProperties": _NUM}}),
        "metadata": _obj(["title", "artist", "album", "source", "cleaned_from", "language"], {
            "title": _STR_OR_NULL, "artist": _STR_OR_NULL, "album": _STR_OR_NULL,
            "source": {"enum": ["tags", "filename", "user", "unknown"]},
            "cleaned_from": _STR_OR_NULL, "language": _STR_OR_NULL}),
        "bpm": _block(_obj(["value"], {
            "value": _NUM,
            "alternate": {"type": ["object", "null"]},
            "window": _obj(["min", "max", "chosen_by", "folded"], {
                "min": _NUM, "max": _NUM, "chosen_by": {"enum": ["genre_prior", "default", "request"]},
                "folded": {"type": "boolean"}}),
            "octave_reason": _STR,
            # --- tempo evidence and flags (BUILD-LIST items 9-14, package B): all optional, additive ---
            "checks": {"type": "object"}, "integer_snap": {"type": ["object", "null"]},
            "tempo_map_bounded": {"type": "object"}, "headline": {"type": "object"},
            "second_estimate": {"type": "object"}, "tempo_support": {"type": "object"},
            "xcheck_tempo": {"type": "object"}
            # --- end package B block ---
        })),
        "beat_grid": _block(_obj(
            ["mode", "mode_reason", "beats_per_bar", "beats", "downbeats", "downbeat_beat_index", "tempo_map"], {
                "mode": {"enum": ["static", "dynamic"]}, "mode_reason": _STR,
                "mode_evidence": {"type": "object"}, "beats_per_bar": {"type": "integer", "minimum": 1},
                "beats": _NUMS, "downbeats": _NUMS,
                "downbeat_beat_index": {"type": "array", "items": {"type": "integer", "minimum": 0}},
                "tempo_map": {"type": "array", "items": _obj(["start_s", "end_s", "bpm", "start_beat"], {
                    "start_s": _NUM, "end_s": _NUM, "bpm": _NUM, "start_beat": {"type": "integer"}})},
                "bar_confidence": _NUMS, "phase_shifts": {"type": "array"}, "high_precision": {"type": "object"},
                # optional timing blocks (BUILD-LIST package A); each is absent when its stage did not run
                "stability": {"type": "object"},   # may carry an optional ``beat_support`` object
                "timing": {"type": "object"}, "hot_start": {"type": "object"}, "half_beat": {"type": "object"},
                "grid_qa": {"type": "object"}, "downbeat_evidence": {"type": "object"},
                "start_prior": {"type": "object"},
                # --- package B3: cross-check by an independent tracker (BUILD-LIST item 14), optional ---
                "crosscheck": {"type": "object"}})),
        # optional: the playback-lead contract of the delivered file (analysis/timeline.py)
        "timeline": _block(_obj(["playback_lead_ms", "codec", "gapless_info"], {
            "analysis_decoder": _STR, "codec": _STR, "sample_rate": {"type": ["integer", "null"]},
            "start_time_ms": _NUM_OR_NULL, "frame_ms": _NUM_OR_NULL, "gapless_info": {"type": ["boolean", "null"]},
            "playback_lead_ms": _NUM, "assumption": _STR_OR_NULL, "warnings": {"type": "array", "items": _STR}})),
        # optional: upload silence audit at a -70 dBFS RMS convention (analysis/audit.py)
        "audit": _block(_obj(["silence"], {"silence": _obj(["lead_s", "tail_s", "gaps", "rms_floor_dbfs"], {
            "lead_s": _NUM, "tail_s": _NUM, "longest_gap_s": _NUM, "gaps": {"type": "array"},
            "digital_zero_share": _NUM, "rms_floor_dbfs": _NUM, "frame_s": _NUM, "duration_s": _NUM,
            "valid_share": _NUM, "kind": _STR})})),
        # optional: flags on the source file, read before decoding (analysis/preflight.py); flags, not gates
        "preflight": _block(_obj(["channels", "truncated"], {
            "channels": {"type": "integer"}, "mono_source": {"type": "boolean"}, "dual_mono": {"type": "boolean"},
            "anti_phase": {"type": "boolean"}, "silent_channel": {"type": "boolean"},
            "edge_silence": {"type": "boolean"}, "abrupt_end": {"type": "boolean"}, "truncated": {"type": "boolean"},
            "short_decode": {"type": "boolean"}, "lead_s": _NUM, "tail_s": _NUM, "sample_rate": {"type": "integer"},
            "decoded_s": _NUM, "container_s": _NUM_OR_NULL, "rms_floor_dbfs": _NUM,
            "ffmpeg_error_count": {"type": "integer"}, "kind": _STR})),
        "key": _block(_obj(["camelot", "traditional", "margin", "ambiguous", "method"], {
            "camelot": {"type": "string", "pattern": "^(1[0-2]|[1-9])[AB]$"}, "traditional": _STR,
            "tonic": _STR, "mode": {"enum": ["major", "minor"]}, "enharmonic": _STR, "margin": _NUM,
            "runner_up": {"type": ["object", "null"]}, "ambiguous": {"type": "boolean"},
            "changes": {"type": "array"}, "method": _STR,
            "section_keys": {"type": "array", "items": _obj(["start", "end", "camelot", "traditional", "margin"], {
                "start": _NUM, "end": _NUM, "camelot": {"type": "string", "pattern": "^(1[0-2]|[1-9])[AB]$"},
                "traditional": _STR, "margin": _NUM, "ambiguous": {"type": "boolean"}})},
            "section_keys_basis": {"enum": ["sections", "fixed_30s"]}, "section_keys_note": _STR,
            "second_method": _block(_obj(["camelot", "traditional", "margin", "method"], {
                "camelot": {"type": "string", "pattern": "^(1[0-2]|[1-9])[AB]$"}, "traditional": _STR,
                "tonic": _STR, "mode": {"enum": ["major", "minor"]}, "margin": _NUM, "correlation": _NUM,
                "runner_up": {"type": ["object", "null"]}, "tuning_cents": _NUM, "tuning_strength": _NUM,
                "bass_weight": _NUM, "method": _STR, "note": _STR})),
            "tuning_cents": _NUM,
            "key_segments": {"type": "array", "items": _obj(["start_bar", "end_bar", "camelot", "traditional"], {
                "start_bar": {"type": "integer"}, "end_bar": {"type": "integer"},
                "camelot": {"type": "string", "pattern": "^(1[0-2]|[1-9])[AB]$"}, "traditional": _STR})},
            "key_segments_note": _STR,
            "method_agreement": _obj(["agrees", "relation"], {
                "agrees": {"type": "boolean"}, "relation": _STR, "voted": {"type": "boolean"}})})),
        "waveform": _block(_obj(["file", "bands", "levels", "per_column", "encoding", "bytes"], {
            "file": _STR, "bands": {"type": "array", "items": _STR}, "levels": {"type": "array"},
            "per_column": {"type": "array", "items": _STR}, "encoding": _STR,
            "bytes": {"type": "integer", "minimum": 0}})),
        # Optional, additive (not in "required"): older records stay valid.
        "spectrum": _block(_obj(["file", "bands", "fps", "frames", "db_min", "db_max", "encoding", "bytes"], {
            "file": _STR, "bands": {"type": "integer", "minimum": 1}, "fps": _NUM,
            "frames": {"type": "integer", "minimum": 0}, "db_min": _NUM, "db_max": _NUM, "encoding": _STR,
            "bytes": {"type": "integer", "minimum": 0}})),
        "source_quality": _block(_obj(["obw99_hz", "cutoff_hz", "lossy_likely", "hum", "mains_hz"], {
            "obw99_hz": _NUM_OR_NULL, "cutoff_hz": _NUM_OR_NULL, "lossy_likely": {"type": ["boolean", "null"]},
            "wall_db": _NUM_OR_NULL, "bandwidth_verdict": {"enum": ["full_band", "upsampled", "fake_lossless",
                                                                    "lossy_source", None]},
            "bandwidth_status": _STR, "hum": {"type": ["boolean", "null"]}, "mains_hz": _NUM_OR_NULL,
            "hum_harmonics_hz": _NUMS, "hum_level_dbfs": _NUM_OR_NULL, "hum_status": _STR,
            "clipped": {"type": ["boolean", "null"]}, "clip_scaled": {"type": ["boolean", "null"]},
            "clip_share": _NUM_OR_NULL, "peak_dbfs": _NUM_OR_NULL, "clip_status": _STR,
            "score_kind": {"const": "heuristic"}})),
        "sections": {"type": "array", "items": _obj(
            ["label", "start_s", "end_s", "start_bar", "end_bar", "bars", "label_source", "score", "score_kind",
             "reason"], {
                "label": {"enum": ["intro", "verse", "pre_chorus", "chorus", "post_chorus", "bridge", "build",
                                   "drop", "breakdown", "instrumental", "outro"]},
                "start_s": _NUM, "end_s": _NUM, "start_bar": {"type": "integer"}, "end_bar": {"type": "integer"},
                "bars": {"type": "integer"},
                "label_source": {"enum": ["lyrics_repetition", "asr_repetition", "energy", "reference"]},
                "score": _NUM, "score_kind": {"const": "heuristic"}, "reason": _STR,
                "lyric_lines": {"type": "array"}, "qa": {"type": "object"}})},
        "sections_status": _obj(["status"], {
            "status": {"enum": ["ok", "low_confidence", *STATUSES]}, "reason": _STR,
            "flags": {"type": "array", "items": _STR}}),
        "genre": _block(_obj(["family", "ranked", "score_kind"], {
            "family": _STR, "sub_genre": _STR_OR_NULL,
            "ranked": {"type": "array", "items": _obj(["family", "score"], {"family": _STR, "score": _NUM})},
            "score_kind": {"const": "heuristic"}, "evidence": {"type": "object"},
            "bpm_range_family": {"type": "array", "items": _NUM}})),
        "lyrics": _block(_obj(["language", "model", "words", "explicit", "clean", "limits"], {
            "language": _STR_OR_NULL, "language_probability": _NUM_OR_NULL, "model": _STR,
            "words": {"type": "array", "items": _obj(["id", "text", "start_s", "end_s"], {
                "id": {"type": "integer"}, "text": _STR, "start_s": _NUM, "end_s": _NUM, "p": _NUM_OR_NULL,
                "explicit": {"type": "boolean"}, "lang": _STR_OR_NULL})},
            "explicit": {"oneOf": [{"type": "boolean"}, {"$ref": "#/$defs/status_block"}]},
            "explicit_spans": {"type": "array"},
            "explicit_reason": {"enum": ["arabic_song_clean_by_policy"]}, "wordlists": {"type": "object"},
            "clean": {"type": "object"}, "limits": {"type": "array", "items": _STR}})),
        # --- optional, additive (ledger DJAI-491): records written before these exist stay valid ---
        "vocals": _own_status({
            "source": {"enum": ["vocal_stem", "mix"]}, "quality": {"enum": ["normal", "lower"]},
            "spans": _items(["start_s", "end_s", "level"], {
                "start_s": _NUM, "end_s": _NUM, "start_bar": {"type": ["integer", "null"]},
                "end_bar": {"type": ["integer", "null"]}, "level": {"enum": ["soft", "normal", "loud"]},
                "level_db": _NUM, "score": _NUM}),
            "bar_share": _NUMS, "share": _NUM, "score_kind": {"const": "heuristic"}, "method": _STR},
            ["source", "quality", "spans", "bar_share", "share", "method"]),
        "cues": _own_status({
            "hot": _items(["slot", "name", "time_s", "bar", "beat", "reason"], {
                "slot": {"type": "string", "pattern": "^[A-H]$"}, "name": _STR, "time_s": _NUM,
                "bar": {"type": "integer"}, "beat": _NUM, "reason": _STR}),
            "memory": _items(["name", "time_s", "bar", "beat", "reason"], {
                "name": _STR, "time_s": _NUM, "bar": {"type": "integer"}, "beat": _NUM, "reason": _STR}),
            "loops": _items(["name", "start_s", "end_s", "start_bar", "bars", "reason"], {
                "name": _STR, "start_s": _NUM, "end_s": _NUM, "start_bar": {"type": "integer"},
                "bars": {"enum": [4, 8, 16]}, "reason": _STR}),
            "mix_in": {"type": ["object", "null"]}, "mix_out": {"type": ["object", "null"]},
            "fade_in": {"type": ["object", "null"]}, "fade_out": {"type": ["object", "null"]}, "method": _STR},
            ["hot", "memory", "loops", "mix_in", "mix_out", "fade_in", "fade_out", "method"]),
        "autogain": _own_status({
            "integrated_lufs": _NUM_OR_NULL, "sample_peak_dbfs": _NUM_OR_NULL, "true_peak_dbtp": _NUM_OR_NULL,
            "target_lufs": _NUM, "gain_db": _NUM_OR_NULL, "ceiling_dbtp": _NUM,
            "peak_limited": {"type": "boolean"}, "method": _STR},
            ["integrated_lufs", "gain_db", "method"]),
        "block_status": {"type": "object", "additionalProperties": _obj(["status", "reason"], {
            "status": {"enum": ["ok", "uncertain", *STATUSES]}, "reason": {"type": "string", "minLength": 1}})},
        "qa": _obj(["status", "flags", "limits"], {
            "status": {"enum": ["ok", "degraded"]}, "flags": {"type": "array", "items": _STR},
            "limits": {"type": "array", "items": _STR}}),
    },
}

# What must never be in a record handed to a customer (spec section 2, "No third-party lyrics, no paths").
_PATH_LIKE = re.compile(r"^(?:/|[A-Za-z]:[\\/]|\\\\|~/)")
_AUDIO_NAME = re.compile(r"\.(?:mp3|wav|flac|m4a|ogg|aac|aiff?)\b", re.I)


def _type_ok(value, name: str) -> bool:
    if name == "null":
        return value is None
    if name == "boolean":
        return isinstance(value, bool)
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if name == "string":
        return isinstance(value, str)
    if name == "array":
        return isinstance(value, list)
    if name == "object":
        return isinstance(value, dict)
    raise ValueError(f"unknown type {name!r}")


def _resolve(ref: str, root: dict) -> dict:
    node = root
    for part in ref.removeprefix("#/").split("/"):
        node = node[part]
    return node


def _check(value, schema: dict, root: dict, path: str, errors: list[str]) -> None:
    if "$ref" in schema:
        schema = _resolve(schema["$ref"], root)
    if "oneOf" in schema:
        hits, trials = [], []
        for sub in schema["oneOf"]:
            trial: list[str] = []
            _check(value, sub, root, path, trial)
            trials.append(trial)
            if not trial:
                hits.append(sub)
        if len(hits) != 1:
            errors.append(f"{path}: matches {len(hits)} of {len(schema['oneOf'])} alternatives (need exactly 1)")
            if not hits:      # say why: the marker's problems if it looks like a marker, else the full shape's
                errors.extend(trials[0] if isinstance(value, dict) and "status" in value else trials[-1])
        return
    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: must be {schema['const']!r}")
        return
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} not one of {schema['enum']}")
        return
    if "type" in schema:
        names = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_ok(value, n) for n in names):
            errors.append(f"{path}: expected {'|'.join(names)}, got {type(value).__name__}")
            return
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            errors.append(f"{path}: shorter than {schema['minLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{path}: {value!r} does not match {schema['pattern']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool) and "minimum" in schema:
        if value < schema["minimum"]:
            errors.append(f"{path}: {value} below {schema['minimum']}")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing {key!r}")
        props = schema.get("properties", {})
        for key, sub in props.items():
            if key in value:
                _check(value[key], sub, root, f"{path}.{key}", errors)
        extra = schema.get("additionalProperties")
        if isinstance(extra, dict):
            for key, item in value.items():
                if key not in props:
                    _check(item, extra, root, f"{path}.{key}", errors)
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        for i, item in enumerate(value):
            _check(item, schema["items"], root, f"{path}[{i}]", errors)


def validate(record: dict) -> list[str]:
    """Problems of ``record`` against ``SCHEMA`` (empty list = valid). Never raises on bad data."""
    errors: list[str] = []
    _check(record, SCHEMA, SCHEMA, "$", errors)
    return errors


def leaks(record) -> list[str]:
    """Strings that look like a filesystem path or an audio file name (not allowed in a record)."""
    found: list[str] = []

    def walk(node, path):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, f"{path}.{k}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}]")
        elif isinstance(node, str) and (_PATH_LIKE.match(node) or _AUDIO_NAME.search(node)):
            found.append(f"{path}: {node[:40]!r}")

    walk(record, "$")
    return found


def status_block(status: str, reason: str) -> dict:
    """The marker for a feature that did not run (``not_run``) or broke (``failed``)."""
    if status not in STATUSES:
        raise ValueError(status)
    return {"status": status, "reason": reason}


def is_status_block(block) -> bool:
    return isinstance(block, dict) and block.get("status") in STATUSES and "reason" in block


# every block of a record, in the order they are reported
BLOCKS = ("bpm", "beat_grid", "key", "waveform", "sections", "vocals", "cues", "autogain", "genre", "lyrics",
          "timeline", "audit", "preflight", "spectrum", "source_quality")
_OPTIONAL_WHEN_ABSENT = ("timeline", "audit", "preflight", "spectrum", "source_quality")


def _one_status(name: str, block) -> tuple[str, str]:
    if is_status_block(block):
        return block["status"], block["reason"]
    if block is None:
        return "not_run", "the record was written without this block"
    if block.get("status") in ("ok", "uncertain"):
        return block["status"], str(block.get("reason") or "no reason given")
    if name == "key" and block.get("ambiguous"):
        return "uncertain", "two keys score almost the same"
    said = block.get({"beat_grid": "mode_reason", "bpm": "octave_reason"}.get(name, ""))
    return "ok", said if isinstance(said, str) and said else "produced; see the block for its evidence and limits"


def block_statuses(record: dict) -> dict[str, dict]:
    """``{block: {"status": "ok"|"uncertain"|"failed"|"not_run", "reason": str}}`` for every block, derived from
    the blocks themselves, so it works on records written before ``block_status`` existed."""
    out = {}
    for name in BLOCKS:
        if name == "sections":
            st = record.get("sections_status") or {}
            state = {"ok": "ok", "low_confidence": "uncertain"}.get(st.get("status"), st.get("status") or "not_run")
            reason = st.get("reason") or ", ".join(st.get("flags") or []) or (
                "phrases found from " + str(st.get("path") or "the analysis"))
        elif name in _OPTIONAL_WHEN_ABSENT and name not in record:
            continue
        else:
            state, reason = _one_status(name, record.get(name))
        out[name] = {"status": state, "reason": reason}
    return out


def block_problems(name: str, block) -> list[str]:
    """Problems of one block alone (schema, path-like strings, numbers JSON cannot hold)."""
    errors: list[str] = []
    _check(block, SCHEMA["properties"][name], SCHEMA, f"$.{name}", errors)
    errors += [f"leak {x}" for x in leaks(block)]
    try:
        json.dumps(block, allow_nan=False)
    except (TypeError, ValueError):
        errors.append(f"$.{name}: holds a value JSON cannot store")
    return errors


def schema_json() -> str:
    return json.dumps(SCHEMA, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    """``python -m djai.lean.analysis.schema [PATH]``: write the schema file (default: the docs copy)."""
    args = sys.argv[1:] if argv is None else argv
    target = Path(args[0]) if args else Path("docs/analysis/analysis-record.schema.json")
    target.write_text(schema_json(), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
