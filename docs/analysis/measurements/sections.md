# PR-6 sections: what is implemented, what is measured

Status 3 Dec 2026. **Implemented** (code and unit tests). **Not yet measured** on any real song.

## Implemented
- `analysis/sections.py` builds the record's `sections` and `sections_status` from the work-folder caches
  (`analysis.json` grid, `structure.json`, `waveform_v2.json`, `asr*.json`). No audio is read.
- Evidence order per stretch of bars: lyric repetition (`structure.json`, ASR-only in production; `reference`
  only if development reference lyrics were used) → energy (`phrases.novelty_boundaries`, `phrases.find_drops`,
  labels `build`, `drop`, `breakdown`, `intro`, `outro`) → `instrumental`.
- Drop rule (`phrases.find_drops`, study 8.6): low band (bass + kick) back within 3 dB of its loud level after
  ≥ 2 bars ≥ 9 dB under it, on a phrase line (one bar off is pulled onto it), with a snare roll or riser in the
  stretch; without either the stretch must be ≥ 4 bars. The countdown starts eight beats before the drop.
- rekordbox names are kept in `qa.rekordbox_label` (build = Up, breakdown = Down, drop = Chorus for mood high).
- Unchanged: `phrases.label_phrases`, `structure/*`, and their tests (nothing was removed; the old systems
  are no longer the output path of the record).

## Tests (automated acceptance)
`tests/test_analysis_sections.py`: a synthetic 128 BPM EDM arrangement generated in the test (intro, build, drop,
breakdown, build, drop, outro; truth known to the bar) and a pop arrangement without a build. Checks: build,
drop, breakdown found on the known bars; drop fires on the EDM build→drop and not on the pop chorus; every
boundary equals a bar's downbeat and the sections tile the track; a no-vocal track gets no chorus even when the
chroma fallback has one; lyric sections win over energy; lyric lines attach by overlap with ASR word ids;
short track with one chorus is `low_confidence`. `tests/test_lean_phrases.py` adds the bar-sequence cases of
study 8.6 (jump → drop bar, off-lattice jump pulled to the lattice, no bass jump → no drop).
Limit: these pass on signals the author built; a pass shows the rules do what they say, not how real tracks sound.

## Not measured (planned, free CPU, ASR-only mode)
- Section boundary F-measure (±0.5 s, ±3 s) and label agreement against `section_ref.json` (30 songs) and a
  public annotated structure set (set TBD).
- `drop` on real EDM: no labelled drops exist; synthetic signals only. Thresholds (9 dB, 3 dB, 4 dB riser,
  2 hits/beat) are first values, not tuned.
- The three-band waveform cannot separate kick from bass; hats can count as hits in a sparse mix.
- Baseline to beat: chorus label 19 of 28 ASR-only (DJAI-077).

## Added on coordinator input (3 Dec)
Per section: `energy` 1-8 and `energy_change_db` (relative to this track's bar levels, heuristic), `lead_in_bars` and
`lead_in_s` (four grid bars earlier, from the grid's bar times), `qa.bar_line` / `qa.bar_line_cost` (8-bar line 0,
4-bar line 0.25, else 1: a cross-check of the boundaries, not yet a prior in the segmentation; the lattice phase
comes from the data, so bar 0 is not assumed to be beat 1). `sections_status.track_end_s` = end of the last bar
within 40 dB of the loudest bar. `check_invariants` (every start on a grid bar inside the track, sections tile the
grid) runs at the end of the build and is tested. Cue-point building and Mix transition planning are not done here.

## PR-6b (second PR): ids, content bounds, fills, mood
Implemented, synthetic tests only (`tests/test_analysis_sections_cues.py`), nothing measured on real songs.
- `id` "s0", "s1", ... in time order, identical for identical input.
- `sections_status.content` = `content_bounds`: first/last 50 ms block within the AutoCue step (default -60 dB) of the
  loudest 3 s, from the waveform; accurate to about 0.5 dB near -48 dB, worse below -60 dB (8-bit columns). It is not yet
  written to `source.content_start_s/_end_s` (that file is PR-1's).
- `fill` on a section: `detect_fill` on the last bar before the section end (drum_fill: loud transients per beat >= max(2,
  2x the earlier rate); else riser; else silence). Waveform-only (no drum stem), beats are equal fractions of the bar.
  Never on the last section. A heuristic with no human labels.
- `phrases.phrase_mood` -> `sections_status.mood`, `mood_reason`, `vocal_share`. High mood reports verse/bridge as
  breakdown, pre-chorus as build, post-chorus as chorus (`qa.relabelled_from`). rekordbox's own mood choice is unknown.

## Reference-lyric evidence (branch claude/analysis-lyrics-evidence-20261203)
`structure.json` gains `evidence` (from `refevidence.section_evidence`: line kinds, repeat ids, times, blocks; hashes and times only)
when reference lyrics were aligned (development; LRCLIB is off in production, so nothing changes there). `sections` weighs it
against audio repetition for chorus/verse sections: vote = 0.4 x evidence chorus share + 0.6 x audio chorus share (analysis
`chorus.occurrences`, 0.5 when none, +-0.1 from `repeat_consistent`); a label flips only when the vote is >= 0.1 from 0.5.
Evidence alone cannot make a chorus against zero audio repetition, and strong audio keeps a chorus against a verse vote.
Weights are first values, not tuned; synthetic word times only; not measured on real songs. The reference-path structure
lock hashes were re-recorded once for the new key (the old hashes reproduce with the key removed).
