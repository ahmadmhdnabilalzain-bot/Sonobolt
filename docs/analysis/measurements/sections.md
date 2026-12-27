# PR-6 sections: what is implemented, what is measured

Status 22 Dec 2026. **Implemented** (code and unit tests). **Measured** on synthetic songs only (below, "Phrase
engine"). **Not measured on any real song**, not listening accepted, not compared with rekordbox.

## Implemented
- `analysis/sections.py` builds the record's `sections` and `sections_status` from the work-folder caches
  (`analysis.json` grid, `structure.json`, `waveform_v2.json`, `asr*.json`). No audio is read.
- Evidence order per stretch of bars: lyric repetition (`structure.json`, ASR-only in production; `reference`
  only if development reference lyrics were used) → energy (`phrases.boundary_evidence`, `phrases.find_drops`,
  labels `build`, `drop`, `breakdown`, `intro`, `outro`) → `instrumental`.
- Drop rule (`phrases.find_drops`, study 8.6): low band (bass + kick) back within 3 dB of its loud level after
  ≥ 2 bars ≥ 9 dB under it, on a phrase line (one bar off is pulled onto it), with a snare roll or riser in the
  stretch; without either the stretch must be ≥ 4 bars. The countdown starts eight beats before the drop.
- rekordbox names are kept in `qa.rekordbox_label` (build = Up, breakdown = Down, drop = Chorus for mood high).
- Unchanged: `phrases.label_phrases`, `phrases.novelty_boundaries`, `structure/*`, and their tests (nothing was removed; the old systems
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

## Phrase engine and new boundaries (DJAI-491, 22 Dec 2026)

### What changed
- Record path (`analysis/sections.py`): boundaries now come from `phrases.boundary_evidence` + `segment_bars`
  (phrases of at most 16 bars, off the 4-bar lattice only where the change is clear) instead of
  `novelty_boundaries`; with the audio file (`audio_path`) the change evidence is read from the audio (harmony,
  timbre, levels, rhythm) and from `stems/{vocals,drums,bass,other}.wav` when they are in the work folder.
  New fields `start_beat`, `end_beat`, `uncertain`; `fill` also reports a change or stop of the drum pattern.
  Labels are unchanged in kind: no verse or chorus without lyric structure.
- New `phrases.audio_features` + `phrases.analyze_phrases(feat, lyrics_sections=, verse1_bar=, vocals_present=)`:
  Intro, Verse, Chorus, Bridge, Up, Down, Outro, mood, fills, repeat ids, reason, uncertain. Lyric evidence
  (`song_map` sections) wins over the music. **Nothing calls it yet.**

### How it was measured
- Data: AAM Artificial Audio Multitracks, songs 2001-2160 (F. Ostermann, I. Vatolkin, M. Ebeling, CC BY 4.0,
  doi 10.5281/zenodo.5794629), mono 16 kHz, kept outside the repo. Bars are the annotated ones, so **grid errors
  are not included**. Truth boundaries are the annotated segment starts.
- Boundary weights (logistic fit, non-negative) and the segmentation settings were fitted on songs 2001-2080;
  songs 2081-2160 were held out. F is the mean per song; P and R are pooled. 1-bar tolerance is one median bar.
- "Before" is the record path at commit 53fbe27d, from the waveform.

| Held-out, 80 songs | P / R / F at 0.5 s | F at 1 bar | predicted steps in multiples of 4 bars | boundaries per song |
|---|---|---|---|---|
| a line every 8 bars | .30 / .35 / .31 | .33 | 1.00 | 8.9 |
| before (record path) | .27 / .46 / .33 | .51 | .57 | 13.4 |
| record path, waveform only | .76 / .72 / .73 | .77 | .77 | 7.3 |
| record path, with audio | .83 / .76 / .79 | .82 | .77 | 7.1 |
| `analyze_phrases` | .89 / .79 / .84 | .84 | .84 | 6.8 |

The truth itself has 0.755 of its steps in multiples of 4 (AAM has many 6-bar parts), so 100 % is not the target.

Repeat grouping (AAM names parts only A to E; pairwise F over bar pairs of "same part", held out): 0.94 for
`repeat_id`; 0.52 for the old record labels used as groups; 0.48 for one group for the whole song. **AAM has no
verse or chorus names, so it says nothing about name accuracy.**

### Names, fills, talk scene: self-made synthetic songs
40 generated songs (seeds 100-139: pop, dance, instrumental; rules were set while looking at seeds 0-23). The same
author wrote the generator and the rules, so this shows the rules do what they say, not real-world accuracy.

| `analyze_phrases` | boundary P / R (exact bar) | bars with the right name | fill P / R (start within 1 beat) |
|---|---|---|---|
| with stems | .92 / .93 | .83 | .96 / .89 |
| mix only | .91 / .88 | .63 | .96 / .83 |
| mix + lyric sections (true ones, so an upper bound) | .94 / .98 | .86 | .96 / .96 |

Record path boundaries on the same songs, waveform only: P / R .47 / .88 before, .88 / .92 after. No sung chorus
was claimed on an instrumental. A talk scene over an extrapolated grid (20 songs) was never labelled Verse, and the
music start was on the right bar in all 20, with and without stems.

### Still weak
- A bridge made of the chorus's own chords and sounds is usually called Chorus; a quiet verse can be called Down.
- Without stems or lyrics the singing is unknown, so a sung chorus is mostly reported as Verse or `uncertain`.
- Scores are heuristic rankings, not probabilities. Stem change weights and the naming thresholds are hand-set.
- AAM's parts differ by instruments and have sharp edges; real songs with gradual changes will score lower.
- Fills have no open labels; only synthetic ones are tested.
- Real audio, real drops, Arabic rhythms and odd meters are unmeasured. Grids not in 4/4 get no pattern fills.
- About 0.2 s of CPU per 2-minute song for `analyze_phrases` (16 kHz input, one core), decoding not included.

## Short files (22 Dec 2026)
`sections.find_choruses` needs at least 23 bars (three windows of 8, less one). Below that it no longer raises: it
returns no occurrence, `evidence` null and a `reason`; `mix_points` passes that on and invents no stand-in, so
`analyze` finishes. Checked on synthetic 4, 16 and 22 bar cases and one GuitarSet excerpt run through the whole
engine. Not checked: the web flow with a short song. The renderer refuses a song without a chorus as an exit, so such
a song is now dropped at render (or plays last) where it used to be left out at analysis.

## Phrase boundaries through the whole engine (22 Dec 2026): no change made
Engine grid and waveform, not annotated bars (`tools.analysis.engine_run`, speech model `tiny`; boundaries within
0.5 s, mean per song).

| Set | tune F | held-out F |
|---|---|---|
| `synth_hard` (16 / 16) | 0.647 | 0.617 |
| AAM scoreboard songs (6 / 6) | 0.756 | 0.711 |
| AAM 2001-2160, annotated bars (80 / 80) | 0.804 | 0.793 |

The AAM baseline of 0.31 (SCOREBOARD.md) predates the phrase engine. On `synth_hard` the usual miss is the line
between verse and chorus, where only the chord loop and a melody change. The lowest AAM and odd-meter songs also
have low downbeat scores (a grid matter).

Tried and not kept (chosen on tune): refitting the weights; a cost on 12 and 16 bar phrases; new change curves.
The best candidate (4-bar high-band change and bar-by-bar chord loop change added, threshold and length cost
raised) gave tune 0.647 -> 0.694 (`synth_hard`) and 0.804 -> 0.815 (AAM), but held-out 0.617 -> 0.640
(`synth_hard`, 2 songs better, none worse) and 0.793 -> 0.786 (AAM annotated bars, 11 better, 15 worse).
No real recordings with section labels under a usable licence were available.
