"""The structure record from an analysis, words and optional reference (pure, no files)."""
from __future__ import annotations

import numpy as np

from ..lyrics_ref import reference_lines
from .alignment import align_lines
from .asr_lines import pseudo_lines
from .bars import PICKUP_BEATS
from .checks import (check_cues, level_check_sections, opening_prechorus_is_verse, pick_cues, split_breakdowns,
                     structure_qa, vocal_gap_verses)
from .onsets import onset_refiner
from .phrase import phrase_snap
from .refevidence import section_evidence
from .reference import splice_unreferenced
from .sections import sections_from_analysis, sections_from_lines

VERSION = 1               # schema version (unchanged: DJAI-063 only adds fields: qa, start_rule, ...)
METHOD = "lyrics+phrase_lattice"   # DJAI-063: phrase-consistent starts; "lyrics" without audio features


def _reference_summary(ref: dict, info: dict) -> dict:
    return {"provider": ref.get("provider", "lrclib"), "id": ref.get("id"),
            "track": ref.get("trackName"), "artist": ref.get("artistName"),
            "duration": ref.get("duration"), "synced": bool(ref.get("synced", ref.get("syncedLyrics"))),
            "matched_lines": info["matched_lines"], "lines": info["lines"],
            "coverage": round(info["coverage"], 3), "offset_s": info["offset_s"]}


def _tag_reference_lines(sections: list[dict], snap_lines: list[dict]) -> None:
    """Reference line span of every lyric section."""
    tl = [ln for ln in snap_lines if ln.get("onset") is not None]
    for sec in sections:
        ls = sec.get("lines")
        if ls and 0 <= ls[0] <= ls[1] < len(tl):
            ends = [tl[ls[0]].get("ref_index"), tl[ls[1]].get("ref_index")]
            if None not in ends:          # a line that came from the words alone has no place in the reference
                sec["ref_lines"] = [int(ends[0]), int(ends[1])]


def _cue_warnings(verse1: dict | None, choruses: list[dict], mix: dict | None) -> list[str]:
    warnings = []
    if verse1 is None:
        warnings.append("no verse found")
    if not choruses:
        warnings.append("no chorus found")
    elif mix is None:
        warnings.append("no chorus after verse 1")
    if mix is not None and mix["end_bar"] - mix["start_bar"] < 8:
        warnings.append(f"mix chorus only {mix['end_bar'] - mix['start_bar']} bars")
    return warnings


def build_structure(record: dict, words: list[dict], ref: dict | None, *,
                    pickup_beats: float = PICKUP_BEATS, vocal_env: tuple | None = None,
                    features: dict | None = None, section_ref: dict | None = None,
                    level_check: bool = True) -> dict:
    """Pure function: analysis record + Whisper words + LRCLIB record (+ optional
    vocal-stem envelope from ``vocal_envelope``, + optional per-bar boundary
    ``features`` from ``load_or_compute_features`` -> phrase-consistent starts,
    ``phrase_snap``; + optional published section labels ``section_ref`` from
    ``lyrics_ref.load_section_reference`` -> they decide the labels) -> structure dict.
    ``level_check=False``: loudness never relabels or moves a section (``level_check_sections`` is skipped except
    its loudness-free pre-chorus rule; the
    levels still help the chorus rules). ``song_map`` uses it: a quiet, drumless verse 1 stays verse 1 (DJAI-481)."""
    refine = onset_refiner(*vocal_env) if vocal_env is not None else None
    bars = np.asarray(record["grid"]["bars"], float)
    bpb = int(record["grid"]["beats_per_bar"])
    mix_db = record.get("bars", {}).get("mix_db")
    warnings: list[str] = []
    reference = None
    hook_info: dict = {"applied": False}
    sec_ref_info: dict = {"applied": False, "reason": "no published section labels"}
    sections: list[dict] = []
    source = "fallback_analysis"
    lines: list[dict] = []
    asr_info: dict | None = None
    ref_lines = reference_lines(ref) if ref else []
    evidence = None
    if ref_lines:
        lines, info = align_lines(ref_lines, words, record["source"].get("duration_s"))
        evidence = section_evidence([ln for ln in lines if ln.get("ref_index") is not None])
        reference = _reference_summary(ref, info)
        dur = record["source"].get("duration_s")
        if ref.get("duration") and dur and abs(ref["duration"] - dur) > 5:
            warnings.append(f"reference duration {ref['duration']:.0f}s vs file {dur:.0f}s (other edit?)")
        if info["coverage"] >= 0.2 or (reference["synced"] and info["matched_lines"] >= 3):
            use_ref = section_ref is not None and len(lines) == section_ref.get("n_lines", len(lines))
            if not use_ref:
                lines = splice_unreferenced(lines, words, vocal_env, float(np.median(np.diff(bars))))
            sections, w = sections_from_lines(lines, bars, bpb, mix_db=mix_db, pickup_beats=pickup_beats,
                                              refine=refine, title=ref.get("trackName"), hook_info=hook_info,
                                              ref_sections=section_ref["sections"] if use_ref else None)
            warnings += w
            source = "lrclib+asr"
            if section_ref is not None:
                sec_ref_info = {"applied": bool(use_ref), "source": section_ref.get("source"),
                                "source_type": section_ref.get("source_type"),
                                **({} if use_ref else {"reason": "line count differs from the LRCLIB lines"})}
            snap_lines = lines
            if info["coverage"] < 0.4:
                warnings.append(f"low reference coverage {info['coverage']:.2f}: many lines timed by LRCLIB offset")
        else:
            warnings.append(f"reference coverage {info['coverage']:.2f} too low; ignoring reference")
    if not sections and words:
        asr_info: dict = {}
        lines = pseudo_lines(words, env=vocal_env, info=asr_info)
        sections, w = sections_from_lines(lines, bars, bpb, mix_db=mix_db, pickup_beats=pickup_beats,
                                              refine=refine)
        if any(s["label"] == "chorus" for s in sections):
            source = "asr_only"
            warnings += w
            snap_lines = lines
        else:
            sections = []
    phrase_qa = {"applied": False, "reason": "no audio features" if features is None else "no lyric sections"}
    if not sections:
        sections, w = sections_from_analysis(record)
        source = "fallback_analysis"
        warnings += w
    elif features is not None:
        sections, phrase_qa, w = phrase_snap(sections, snap_lines, bars, bpb, features)
        warnings += w
    if source == "lrclib+asr":
        _tag_reference_lines(sections, snap_lines)
    sections, w = split_breakdowns(sections, features, bars)
    warnings += w
    sections, w = vocal_gap_verses(sections, record)
    warnings += w
    if level_check:
        sections, w = level_check_sections(sections, record)
    else:
        sections, w = opening_prechorus_is_verse(sections)
    warnings += w
    verse1, choruses, mix = pick_cues(sections)
    warnings += _cue_warnings(verse1, choruses, mix)
    old = record.get("chorus", {}).get("occurrences", [])
    st = {"version": VERSION, "method": METHOD if phrase_qa.get("applied") else "lyrics",
          "source": source, "reference": reference, "sections": sections,
          "verse1": verse1, "choruses": choruses, "mix_chorus": mix, "warnings": warnings,
          "analysis_compare": {"first_vocal_bar": record.get("first_vocal_bar"),
                               "chorus_occurrences": [[o["start_bar"], o["end_bar"]] for o in old]}}
    st["cue_violations"] = check_cues(st, words, bars, bpb, pickup_beats) if words else []
    st["qa"] = structure_qa(st, phrase_qa)
    st["qa"]["title_hook"] = hook_info
    st["section_reference"] = sec_ref_info
    if evidence is not None and evidence["lines"]:       # hashes and times only, never lyric text
        st["evidence"] = {k: evidence[k] for k in ("method", "n_lines", "chorus_found", "lines", "blocks")}
    if asr_info is not None:
        st["asr_lines"] = asr_info
    return st
