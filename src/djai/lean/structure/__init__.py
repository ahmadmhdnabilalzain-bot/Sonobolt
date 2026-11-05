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

Layout: ``tokens``, ``bars``, ``onsets`` (leaves); ``alignment`` (reference lines to Whisper words); ``chorus``
and ``labels`` (repetition rules); ``repeats`` and ``asr_lines`` (no reference); ``reference``; ``sections``;
``phrase``; ``checks``; ``features``; ``build`` (pure); ``run`` (``run_track``, command line).
"""
# ruff: noqa: F401
from __future__ import annotations

from .tokens import (MATCH_SIM, fold, _SPLIT, tokenize, TokenSim, clean_words)
from .bars import (PICKUP_BEATS, _beat, bar_position, snap_start, _bar_of_end, _phrase_end)
from .onsets import (ONSET_LEAD_S, ONSET_LONG_S, ONSET_SHORT_ADD_S, ONSET_WINDOW_S, vocal_envelope,
    onset_refiner, calibrated_onset)
from .alignment import (_align, _line_results, _local_offset, _time_only_offset, _monotonic, _fill_unmatched,
    align_lines)
from .chorus import (LEAD_RULE, LEAD_MAX_TOKENS, LEAD_MAX_LINES, SUFFIX_MIN_CLASSES, HOOK_PART,
    FRAGMENT_GAP_BARS, FRAGMENT_MIN_BARS, VERSE_REPEAT_PART, VERSE_REPEAT_POST, VERSE_RULE_POST_LINES,
    TAIL_MAX_LINES, TAIL_VOCAB, TITLE_STOP, line_classes, _occurrences, _spread, best_pattern, chorus_lines,
    title_tokens, _has_title, title_hook, _chorus_tails, _repeat_label, _sung_again, _full_chorus,
    _join_chorus_fragments)
from .labels import (INST_GAP_BARS, _blocks, _label_blocks)
from .repeats import (REPEAT_MIN_SCORE, REPEAT_MIN_LAG_S, REPEAT_MAX_ALIGN, REPEAT_BREAK, FAMILY_MIN_TOKENS,
    FAMILY_ADJ_S, _sw_best, repeat_alignments, _piece_score, _extend, _trim_ends, _split_alignment,
    repeat_family)
from .asr_lines import (VOCABLES, VOCABLE_RUN_MIN, VOCABLE_GAP_S, LINE_PAUSE_S, LINE_STRONG_PAUSE_S,
    LINE_MAX_TOKENS, REPEAT_VOTE, REPEAT_LINK, SEG_PAUSE_W, SEG_CAP_W, SEG_STOP_W, SEG_COMMA_W, SEG_LINE_COST,
    SEG_SHORT_W, SEG_MIN_TOKENS, SEG_LONG_W, SEG_OPT_TOKENS, HEAD_LINE_SIM, pseudo_lines_pause, asr_tokens,
    line_starts_dp, pseudo_lines, _trim_prechorus, _extend_chorus_heads)
from .reference import (REF_KIND_LABEL, SPLICE_MIN_WORDS, SPLICE_WEAK_MATCH, splice_unreferenced,
    _merge_timed)
from .sections import (SPREAD_ASR, FAMILY_CHORUS, sections_from_lines, sections_from_analysis)
from .phrase import (LEADIN_MAX_BARS, LEADIN_MAX_TOKENS, LATTICE_WEIGHT, STRENGTH_WEIGHT, LEADIN_COST,
    REPEAT_WEIGHT, CHORUS_LEN_COST, PHASE_WINDOW, CLARITY_FULL, EARLY_COSTS, EARLY_MIN_PEAK, MAX_PICKUP_BEATS,
    MAX_PICKUP_STRONG, STRONG_PEAK, CHORUS_TAIL_PICKUP, MAX_LATE_BEATS, CHORUS_SPILL_BEATS, SPLIT_REST_BARS,
    phase_clarity, peak_strength, lattice_clarity, _late_cost, _pickup_cost, _word_relation, start_candidates,
    _diag_sim, _choose_joint, repeat_consistency, _chorus_end, chorus_end, phrase_snap)
from .checks import (VOCAL_VERSE_MIN_BARS, QUIET_DB, SILENT_DB, LYRIC_LABELS, BREAKDOWN_DRUMS_DB,
    BREAKDOWN_MIN_BARS, pick_cues, check_cues, level_check_sections, split_breakdowns, vocal_gap_verses,
    structure_qa)
from .features import (FEATURES_FILE, load_or_compute_features)
from .build import (VERSION, METHOD, build_structure)
from .run import (_load_words, _public, _json_default, run_track, _summary, main)
