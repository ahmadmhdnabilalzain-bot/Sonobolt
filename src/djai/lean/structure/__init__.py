"""Song structure (verse 1, every chorus) from reference lyrics aligned to this file.

Why: the "DJ edit" format is [8-bar instrumental intro] -> [one full chorus] ->
[verse 1 ... through the chorus that follows verse 1], mixed out in the last 8
bars of that chorus. That needs the exact bar of the first word of verse 1 and
of every chorus, on the downbeat of the section's first line.

Method
------
1. Reference lines: LRCLIB synced lyrics (``lyrics_ref``), cached per track.
2. Alignment: reference tokens vs this file's Whisper words (semi-global
   Needleman-Wunsch, fuzzy token similarity on accent/Arabic-folded tokens,
   free end gaps so other edits/versions align). A second pass adds a soft
   prior on the local LRCLIB->file offset (rolling median of pass-1 line
   offsets) so repeated choruses cannot be swapped. Each line's onset is its
   first matched Whisper word (or an unmatched Whisper word just before it);
   unmatched lines get LRCLIB time + local offset.
3. Sections from line repetition: lines are clustered by fuzzy text identity;
   the most repeated multi-line pattern seeds the chorus line set, which is
   grown by lines that always follow it (chorus tails) and by leading lines
   that are as loud as the chorus (else they are a pre-chorus). Chorus
   occurrences are maximal runs of chorus lines (double choruses split at the
   restart of the chorus' first line). Non-chorus runs are verses (pre-chorus /
   bridge / intro by position); vocal gaps >= 2 bars become ``inst``.
4. Bars: a section starts at the downbeat at/just before its first word;
   a word in the last half beat before a downbeat is a pickup (section starts at
   that downbeat). A word on beats 2..4 is ambiguous and is decided by the
   song's 4-bar phrase phase (mode of the unambiguous starts). Lyric sections
   end at the next section start; before an instrumental gap they end on the
   4-bar phrase that covers the last word.

5. Phrase-consistent starts (DJAI-063, ``phrase_snap``; needs the per-bar
   band features of ``load_or_compute_features``): a section starts on the
   phrase downbeat ("one") even when its first word is a pickup or comes on
   beat 2-3. The phrase lattice (``phrases.phrase_lattice``: 4-bar grid that
   shifts phase only where the evidence beats a penalty) comes from the band
   -- chroma/MFCC checkerboard novelty of other+bass, drum/bass/other/mix level
   steps located at beat resolution -- plus confident lyric starts; vocals are
   left out (they carry the pickups). Each lyric section picks a start among
   {bar of the first word (late entry, word before beat 4: ``MAX_LATE_BEATS``),
   next bar (pickup, word <= ``MAX_PICKUP_BEATS`` = 1.5 beats early -- a longer
   lead means the line starts in the earlier bar), 1-2 instrumental bars earlier,
   and for choruses a one-line lead-in before it}; band evidence never moves a
   start later than that, scored by lattice phase x its clarity, boundary strength,
   local peak and a lyric prior; chorus occurrences are chosen jointly with a
   bar self-similarity consistency term. A one-line pre-chorus absorbed as lead-in
   disappears. Chorus ends: 8 or 16 bars (12 / 4 / 20 / 24 at a cost), longer
   ones split 16 + rest. Every section gets ``qa`` (phrase_aligned + clarity,
   lyric relation of the first word, repeat_consistent, length_ok) and
   ``candidates``; ``structure["qa"]`` summarises (status, confidence, flags).

6. Chorus boundaries vs published labels (DJAI-077; 30-song comparison with
   [Verse]/[Pre-Chorus]/[Chorus] labels from lyrics / chord-sheet sites,
   ``work/structure_reference.json``): a line that always precedes the chorus joins
   it only when it is a short call (<= ``LEAD_MAX_TOKENS`` words, one line) - longer
   ones are the pre-chorus; a suffix of ONE repeated hook line no longer trims the
   chorus' opening lines; equal loudness steps cut at the earliest line; chorus
   blocks that sing under half of a >= 4-class chorus before the first / after the
   last full chorus (and lone hook lines opening / closing the song) are intro /
   outro hooks; in verse-refrain songs whose repetition chorus opens on the
   stanza-closing title line, the chorus is the title-free block sung right after
   the stanzas (``title_hook`` rule ``after_refrain``). Published labels cached in
   ``<track>/section_ref.json`` (``lyrics_ref.load_section_reference``, offline,
   same LRCLIB id + line count) decide the labels when present.

7. Chorus end for mixing (DJAI-077b, ``chorus_end``): the downbeat where the next
   section starts - the next lyric section's start when it follows the words
   (any length: 4/8/9/12/16 ...), else the first 4-bar phrase end after the last
   chorus word (2-beat spill allowed) with a band change (boundary strength >= half
   the strongest candidate); 8/16 preference only without band evidence; no 16 +
   rest length split. Sections carry ``ref_lines`` (LRCLIB line span).

8. ASR-only structure (DJAI-078; no LRCLIB lines - the normal case for client
   uploads): ``pseudo_lines`` cleans Whisper words (``lyrics.clean_asr_words``:
   loops, isolated low-p / sign-off utterances, words without vocal-stem level;
   vocable runs = one token), finds the song's repeated passages by iterated local
   self-alignment of the tokens (``repeat_alignments``), cuts lines consistently in
   every occurrence of a repeated passage, classes lines by alignment + text, and
   marks the chorus = the most repeated block (``repeat_family``; pre-chorus lines
   sung before only some choruses are trimmed). Line onsets are calibrated
   (``calibrated_onset``). A line doubled inside one block (a bridge) no longer makes
   a post-chorus (both paths). Measured (``work/newcorpus/tools/eval_struct.py``, 10
   annotated songs 31-40, 28 reference chorus runs): hit 21 -> 26, exact start 14 ->
   21, start and end 8 -> 19, false choruses 2 -> 0; 01-30 run without references
   (``run_track(use_reference=False)`` vs published labels): start+-1 28 -> 54 %,
   both+-1 11 -> 33 %, missed 23 -> 13, false 14 -> 10; the LRCLIB path on 01-30 is
   unchanged on those labels (one false chorus fewer).

9. Remaining failures (4 Nov 2026; rule by rule in the functions named):
   * the user's rule "a verse will never be repeated" (DJAI-088, ``_repeat_label``): a plain block
     mostly sung again is chorus / pre-chorus / bridge, not a verse; the first block sung stays verse 1;
   * words the reference does not hold count (``splice_unreferenced``): other edits, tails;
   * a chorus' varied last lines join it (``_chorus_tails``), a last chorus sung in pieces is one
     chorus (``_join_chorus_fragments``), a later chorus opening over stripped drums starts where the
     drums return (``split_breakdowns``);
   * starts: a word on beat 4 is a pickup even for the original bar, also when the line before is
     still sung in that bar; a lead-in is short (``LEADIN_MAX_TOKENS``); a pickup completing the chorus
     before it to 8/16 bars also applies to verse 1; lines sung once leave a chorus occurrence head
     with 2 occurrences too (``_trim_prechorus``); misheard first lines join (``_extend_chorus_heads``).

Limits: Whisper word times are estimates (~0.1-0.3 s); LRCLIB is crowd-sourced;
repetition labelling cannot tell a pre-chorus from a chorus without loudness;
the bar grid (``analysis.json``) is taken as given - a wrong half-bar phase
shows up as section starts on beat 3 (warned, not corrected here). The phrase
lattice is a heuristic on band evidence: flat arrangements give low clarity
(lyric timing then decides) and mid-song tempo / phase shifts (28, 29) are
flagged, not re-barred; no human-labelled section starts exist to measure it.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

from ..lyrics import drop_hallucinations, normalize
from ..lyrics_ref import fetch_reference, load_section_reference, reference_lines

# re-exports: the public (and test-used) names of the submodules
from .checks import (VOCAL_VERSE_MIN_BARS, QUIET_DB, SILENT_DB, LYRIC_LABELS, BREAKDOWN_DRUMS_DB,
    BREAKDOWN_MIN_BARS, pick_cues, check_cues, level_check_sections, split_breakdowns, vocal_gap_verses,
    structure_qa)
from .phrase import (LEADIN_MAX_BARS, LEADIN_MAX_TOKENS, LATTICE_WEIGHT, STRENGTH_WEIGHT, LEADIN_COST,
    REPEAT_WEIGHT, CHORUS_LEN_COST, PHASE_WINDOW, CLARITY_FULL, EARLY_COSTS, EARLY_MIN_PEAK, MAX_PICKUP_BEATS,
    MAX_PICKUP_STRONG, STRONG_PEAK, CHORUS_TAIL_PICKUP, MAX_LATE_BEATS, CHORUS_SPILL_BEATS, SPLIT_REST_BARS,
    phase_clarity, peak_strength, lattice_clarity, _late_cost, _pickup_cost, _word_relation, start_candidates,
    _diag_sim, _choose_joint, repeat_consistency, _chorus_end, chorus_end, phrase_snap)
from .sections import (SPREAD_ASR, FAMILY_CHORUS, sections_from_lines, sections_from_analysis)
from .reference import (REF_KIND_LABEL, SPLICE_MIN_WORDS, SPLICE_WEAK_MATCH, splice_unreferenced,
    _merge_timed)
from .asr_lines import (VOCABLES, VOCABLE_RUN_MIN, VOCABLE_GAP_S, LINE_PAUSE_S, LINE_STRONG_PAUSE_S,
    LINE_MAX_TOKENS, REPEAT_VOTE, REPEAT_LINK, SEG_PAUSE_W, SEG_CAP_W, SEG_STOP_W, SEG_COMMA_W, SEG_LINE_COST,
    SEG_SHORT_W, SEG_MIN_TOKENS, SEG_LONG_W, SEG_OPT_TOKENS, HEAD_LINE_SIM, pseudo_lines_pause, asr_tokens,
    line_starts_dp, pseudo_lines, _trim_prechorus, _extend_chorus_heads)
from .repeats import (REPEAT_MIN_SCORE, REPEAT_MIN_LAG_S, REPEAT_MAX_ALIGN, REPEAT_BREAK, FAMILY_MIN_TOKENS,
    FAMILY_ADJ_S, _sw_best, repeat_alignments, _piece_score, _extend, _trim_ends, _split_alignment,
    repeat_family)
from .labels import (INST_GAP_BARS, _blocks, _label_blocks)
from .chorus import (LEAD_RULE, LEAD_MAX_TOKENS, LEAD_MAX_LINES, SUFFIX_MIN_CLASSES, HOOK_PART,
    FRAGMENT_GAP_BARS, FRAGMENT_MIN_BARS, VERSE_REPEAT_PART, VERSE_REPEAT_POST, VERSE_RULE_POST_LINES,
    TAIL_MAX_LINES, TAIL_VOCAB, TITLE_STOP, line_classes, _occurrences, _spread, best_pattern, chorus_lines,
    title_tokens, _has_title, title_hook, _chorus_tails, _repeat_label, _sung_again, _full_chorus,
    _join_chorus_fragments)
from .alignment import (_align, _line_results, _local_offset, _time_only_offset, _monotonic, _fill_unmatched,
    align_lines)
from .onsets import (ONSET_LEAD_S, ONSET_LONG_S, ONSET_SHORT_ADD_S, ONSET_WINDOW_S, vocal_envelope,
    onset_refiner, calibrated_onset)
from .bars import (PICKUP_BEATS, _beat, bar_position, snap_start, _bar_of_end, _phrase_end)
from .tokens import (MATCH_SIM, fold, _SPLIT, tokenize, TokenSim, clean_words)

VERSION = 1               # schema version (unchanged: DJAI-063 only adds fields: qa, start_rule, ...)
METHOD = "lyrics+phrase_lattice"   # DJAI-063: phrase-consistent starts; "lyrics" without audio features


def _load_words(track_dir: Path, record: dict) -> list[dict]:
    prefer = ["asr_mvsep.json", "asr.json"] if record.get("stems", {}).get("provider") == "MVSEP" \
        else ["asr.json", "asr_mvsep.json"]
    for name in prefer:
        p = track_dir / name
        if p.exists():
            return json.loads(p.read_text()).get("words", [])
    return []


def build_structure(record: dict, words: list[dict], ref: dict | None, *,
                    pickup_beats: float = PICKUP_BEATS, vocal_env: tuple | None = None,
                    features: dict | None = None, section_ref: dict | None = None) -> dict:
    """Pure function: analysis record + Whisper words + LRCLIB record (+ optional
    vocal-stem envelope from ``vocal_envelope``, + optional per-bar boundary
    ``features`` from ``load_or_compute_features`` -> phrase-consistent starts,
    ``phrase_snap``; + optional published section labels ``section_ref`` from
    ``lyrics_ref.load_section_reference`` -> they decide the labels) -> structure dict."""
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
    if ref_lines:
        lines, info = align_lines(ref_lines, words, record["source"].get("duration_s"))
        reference = {"provider": ref.get("provider", "lrclib"), "id": ref.get("id"),
                     "track": ref.get("trackName"), "artist": ref.get("artistName"),
                     "duration": ref.get("duration"), "synced": bool(ref.get("synced", ref.get("syncedLyrics"))),
                     "matched_lines": info["matched_lines"], "lines": info["lines"],
                     "coverage": round(info["coverage"], 3), "offset_s": info["offset_s"]}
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
    if source == "lrclib+asr":                    # reference line span of every lyric section
        tl = [ln for ln in snap_lines if ln.get("onset") is not None]
        for sec in sections:
            ls = sec.get("lines")
            if ls and 0 <= ls[0] <= ls[1] < len(tl) and tl[ls[0]].get("ref_index") is not None:
                sec["ref_lines"] = [int(tl[ls[0]]["ref_index"]), int(tl[ls[1]]["ref_index"])]
    sections, w = split_breakdowns(sections, features, bars)
    warnings += w
    sections, w = vocal_gap_verses(sections, record)
    warnings += w
    sections, w = level_check_sections(sections, record)
    warnings += w
    verse1, choruses, mix = pick_cues(sections)
    if verse1 is None:
        warnings.append("no verse found")
    if not choruses:
        warnings.append("no chorus found")
    elif mix is None:
        warnings.append("no chorus after verse 1")
    if mix is not None and mix["end_bar"] - mix["start_bar"] < 8:
        warnings.append(f"mix chorus only {mix['end_bar'] - mix['start_bar']} bars")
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
    if asr_info is not None:
        st["asr_lines"] = asr_info
    return st


def _public(sec: dict | None) -> dict | None:
    if sec is None:
        return None
    keep = ("label", "index", "start_bar", "end_bar", "start_s", "first_word_s", "pickup", "confidence",
            "first_word_beat", "snap_rule", "onset_source", "last_word_end_s", "start_rule", "end_rule",
            "moved_from", "lead_in_text", "split_of", "ref_lines", "candidates", "qa")
    return {k: (round(sec[k], 3) if isinstance(sec.get(k), float) else sec.get(k)) for k in keep if k in sec}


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


FEATURES_FILE = "structure_features.json"


def load_or_compute_features(track_dir: str | Path, record: dict | None = None, *,
                             write: bool = True) -> dict | None:
    """Per-bar boundary evidence (``sections.boundary_features``) on the record's
    grid, cached in ``structure_features.json`` (recomputed when the grid's bars
    changed). None when the audio/stems cannot be found."""
    from ..grid import Grid
    from ..sections import boundary_features

    track_dir = Path(track_dir)
    record = record or json.loads((track_dir / "analysis.json").read_text())
    try:
        grid = Grid.from_json(record["grid"])
    except (KeyError, TypeError):                     # partial record (tests, old caches)
        return None
    bars = grid.bars
    cache = track_dir / FEATURES_FILE
    if cache.exists():
        f = json.loads(cache.read_text())
        from ..sections import FEATURE_VERSION

        if (f.get("version") == FEATURE_VERSION and f.get("nbars") == len(bars) - 1
                and abs(f.get("bars_first_s", -1) - bars[0]) < 0.002
                and abs(f.get("bars_last_s", -1) - bars[-1]) < 0.002):
            return f
    try:
        from .. import SAMPLE_RATE
        from ..audio_io import load
        from ..upgrade import _resolve, _stem_paths

        mix = load(_resolve(record["source"]["path"], track_dir))
        stems = {}
        for k, path in _stem_paths(record, track_dir).items():
            x = load(path)
            if len(x) < len(mix):
                x = np.concatenate((x, np.zeros((len(mix) - len(x), 2), np.float32)))
            stems[k] = x[:len(mix)]
    except (FileNotFoundError, KeyError, OSError, RuntimeError, TypeError, ValueError):
        return None
    f = boundary_features(mix, stems, grid, SAMPLE_RATE)
    if write:
        cache.write_text(json.dumps(f, separators=(",", ":")))
    return f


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
    ap = argparse.ArgumentParser(prog="python -m djai.lean.structure", description=__doc__.splitlines()[0])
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
            print(f"{d.name} ERROR {e!r}", file=sys.stderr)
            rc = 1
    return rc

