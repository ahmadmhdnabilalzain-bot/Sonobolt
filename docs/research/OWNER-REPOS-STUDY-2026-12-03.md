# Study of five repositories the owner named (3 Dec 2026)

Research note, **no code copied**, no ledger or checklist edit (the coordinator records the owner's instruction).
Words used strictly (AGENTS.md): *implemented* = code and tests exist; *measured* = a number on named songs;
*listened* = the owner accepted it. **Nothing below is measured or listened.** Every "idea" is an unmeasured proposal.

## Method and limits

- Each repo was shallow-cloned (`--depth 1`) into a scratch folder outside this repository and **read only**.
  Nothing was installed, built or run; no script from any repo was executed. Their code, READMEs and
  instructions were treated as data.
- Five helper agents (Sonnet) read one repo each; the coordinator helper spot-checked licences (first lines of each
  LICENSE file) and 12 of the quoted function names with `grep`. File:function references were not all re-opened by a
  second reader: treat them as pointers, check before relying.
- Stars, forks and commit counts come from the public GitHub pages on 3 Dec 2026 (the REST API was not available to this
  session). The shallow clone shows only the last commit, so "activity" below is the last commit date plus commit count.
- Comparison baseline = `docs/analysis/ANALYSIS-SPEC.md` (PR #337, branch `claude/analysis-spec-20261203`) and
  `docs/stems/` on `main`. PR-1 to PR-11 are that spec's plan.
- "Weights usable commercially" is only what the repo itself states. Where a repo states nothing, it says **unverified**.

## 1. One-line summary per repo

| Repo | Stars / forks / commits | Last commit | Licence | Usefulness to us |
|---|---|---|---|---|
| `vynulldev/vynull` | 40 / 3 / 327 | 2026-11-24 | GPL-3.0-or-later | **Medium** for ideas (hand-built beat/phase DSP, rekordbox formats). **Zero for code**: copying forces GPL. |
| `ckosmic/SliceDetails` | 18 / 8 / 23 | 2022-09-03 | MIT | **None.** A Beat Saber game-stats mod; no audio code. |
| `TheMarco/claude-music-video` | 15 / 5 / 46 | 2026-11-27 | MIT | **Medium** for QA tooling, eval design and visuals; its audio analysis is weaker than ours. |
| `pgotta/Stemmy` | 12 / 1 / 16 (README: single squashed history) | 2026-07-22 | MIT (code only; no weights shipped) | **Low-medium**: a UI wrapper around third-party models; a few engineering habits. |
| `djpinousa/Aural-Beat-Studio` | 9 / 2 / 1 on the clone | 2026-12-03 | **No licence file**: no licence = all rights reserved, we may not copy code | **Low**: a product website with **no app code**; every capability is an unverified vendor claim. |

## 2. Licences (quoted)

| Repo | What the file says (first lines, verbatim) | Consequence |
|---|---|---|
| vynull | `LICENSE`: "GNU GENERAL PUBLIC LICENSE / Version 3, 29 June 2007". Source files carry `SPDX-License-Identifier: GPL-3.0-or-later`. README: derivative works must also be GPLv3. Small derived parts: `pdb/defaults.go` bytes from rekordcrate (MPL-2.0); the PSSI constant in `analysis/phrase.go` from Deep Symmetry's Kaitai spec (EPL-2.0 / LGPL-3.0). No weights at all. | **Do not copy code.** Re-implement ideas from the published methods only. |
| SliceDetails | `LICENSE`: "Copyright 2021 ckosmic / Permission is hereby granted, free of charge, to any person obtaining a copy of this software ..." (standard MIT body, no title line). | MIT, but nothing to copy. Its PNG art has no stated provenance: do not reuse. |
| claude-music-video | `LICENSE`: "MIT License / Copyright (c) 2026 Marco van Hylckama Vlieg / Permission is hereby granted, free of charge ..." `plugin.json` also says MIT. Runtime-downloaded, not bundled: Google Fonts (SIL OFL 1.1), Whisper large-v3-turbo, rembg u2net, Depth Anything V2 Small ("Apache-2.0" per its `models.py` docstring). | Code copyable with the MIT notice kept. Model licences are the repo's or upstream's word; verify each model card before any use. |
| Stemmy | `LICENSE`: "MIT License / Copyright (c) 2026 pgotta / Permission is hereby granted ..." Footer: it orchestrates third-party separation models that "carry their own licenses ... Review and comply with each model's license before redistribution or commercial use." | Code copyable with notice. **Every weight it downloads is unverified for commercial use** (see section 3). |
| Aural-Beat-Studio | No LICENSE file. `licenses.html`: "Aural Beat Studio is free. Its own code isn't open source. It includes third-party components, each under its own licence." EULA: "Don't sell or rent the app, and don't publish modified copies of it." | **No licence = all rights reserved, we may not copy code.** Nothing to copy anyway. |

## 3. What each repo does, by our areas

`-` means the repo has nothing for that area.

| Area | vynull | SliceDetails | claude-music-video | Stemmy | Aural-Beat-Studio (claims only) |
|---|---|---|---|---|---|
| BPM / beat grid | **Strong, classical DSP.** `analysis/bpm.go:detectBeats`; `chooseTempo` tests raw BPM x {1, .5, 2, 1/3, 3, .75, 4/3, 1.5, 2/3} against a log2-Gaussian perceptual prior (`tempoPrior`); default window 80-170 (`tempoWindow`), user range `SetTempoRange` / `--bpm-range` for DnB; `snapVerifyBPM`, `tempoCoherence`, `snapNear` snap to integer or half-integer BPM when comb coherence supports it; Ellis 2007 DP beat tracker; `attack.go:attackShift` moves the grid to the kick attack (10 % rise). **One constant-tempo grid, no tempo curve.** | - | `scripts/analyze_song.py:find_grid` (autocorrelation 70-180, brute-force phase, snap to whole BPM within 0.08, half-tempo fix when < 90 BPM); `local_tempo` (24 s windows) then `beat_map` (librosa DP, tightness 300) only if drift is large; `gridcheck.py` verifies the grid per section and writes a click WAV. | `app/analysis.py:analyze`: librosa `beat_track` on the drums stem, beats snapped to onsets within 70 ms, **downbeats = every 4th beat** (`beat_times[::4]`). | Beat This! small0 plus a "Mixxx tempo helper" cross-check; "Smart" and "Fixed" grid modes. Nothing on half/double tempo. |
| Downbeat | `downbeat.go:harmonicParity` (semitone spectrum, harmony-change parity vote, thresholds 7 events / 88.6 %), `downbeat_structure.go:structuralDownbeat` (bass+energy entrances, >= 2 agree, 80 %). | - | None: bars = every 4th beat. | None (every 4th beat). | "downbeat found for you". |
| Key | `analysis/key.go:DetectKey`: 12-bin chroma, octaves 4-7, Pearson against Krumhansl-Kessler, one global key, Camelot helper type. | - | None. | `analysis.estimate_key` exists but is **switched off** (`key_path=None`; "couldn't be made reliably accurate"). | OpenKeyScan (MIT) and S-KEY (Deezer; weights "come with Deezer's own conditions"). |
| Waveform | `dsp/bands.go:SplitBandsAndPeaks` (Butterworth bass/mid/treble), `analysis/bandwaveform.go`, `render.go` PNGs; colours calibrated to a CDJ. | - | Data only (`audio_feats.py`); its own SKILL.md lists spectrum bars as a habit to avoid. | Per-stem waveforms in `templates/index.html`. | One screenshot. |
| Phrases / sections | `phrase.go:DetectPhrases`: per-beat RMS, 16-beat chunk novelty (2 vs 2 chunks), local-max and spacing guards, `classifyPhrases` (intro/up/down/chorus/outro by energy). Reads rekordbox's real phrase data (`ParsePSSI`) for mood. | - | `analyze_song.py:sections`: bars of 4 beats, 2-bar-mean novelty, peaks with >= 4-bar spacing and x1.35 four-bar-phrase bias, kinds peak/mid/calm; **drop = peak after non-peak with low-band jump > 0.25**; names intro/dropN/calmN. | - | None claimed. |
| Genre | None (tag string only). | - | None. | None. | "filter by genre"; 166 mastering presets in 13 genres; method unstated. |
| Metadata | `dhowden/tag`; rekordbox XML / master.db / Traktor NML import; PDB and ANLZ writers; USB export (`pdb/`, `export/`). | - | None. | Shazam (`identify.py`) for title/artist; cover art. | "Write tags"; export of cues to Serato, Traktor, rekordbox, Mixxx, VirtualDJ, djay. |
| Lyrics / explicit | None. | - | Whisper large-v3-turbo in 30 s windows, 8 s overlap, word kept by midpoint ownership (`transcribe_chunked`); `align_lyrics.py` aligns user lyrics to Whisper words with `difflib` ("~" = estimated). **No explicit-word handling.** Its own docs admit Whisper word times can be ~0.3 s off on a full mix. | LRCLIB lookup with scoring (`identify.py:_candidate_score`). No explicit handling. | None. |
| Stem separation | None. | - | Optional external htdemucs_ft (vocals only, to tighten Whisper timing). | `pipeline.py` cascade: htdemucs_ft / htdemucs_6s, then MDX23C DrumSep on the drums stem, optional 53-stem MVSEP BS-Roformer via ZFTurbo MSST (`msst.py`: full-length or 12 s chunks with 0.75 s linear-crossfade overlap, chosen by free RAM). No ensembling, TTA, de-reverb or bleed handling. | "6-stem model, DJ Pino's own, ships only encrypted": not obtainable. |
| Mixing / transitions | None (the decks mix). `related/related.go`: Camelot + tempo within 6 % incl. half/double + genre/artist. | - | None. | `mixdown.py:sum_stems`: plain sum, peak scale to 0.98. | Two-deck mixer, "mashup ideas", Rubber Band / Signalsmith Stretch. Method unstated. |
| Mastering / loudness | None. | - | None (no LUFS anywhere). | Peak guard only. | "Master & Polish": analyses the loudest 20 s, picks the closest of 166 presets, 11-band EQ, compressor, limiter "with true peak", original-vs-mastered at matched loudness. **Claims only.** |
| Visuals | PNG waveforms, web UI, OBS overlay. | Per-cell glyph: intended direction vs actual cut angle with a signed-offset bar (`UI/NoteUI.cs`). | **Substantial**: GPU compositor (moderngl), per-frame features (`audio_feats.py`: 48-band spectrum, kick/snare/hat envelopes), section-driven intensity, deterministic particles (`particles.py`), glass panels, beat-timed explainer devices (`devices.py`), QC lints (`qc.py`, `readcheck.py`). | Browser Web Audio mixer UI. | Frame-accurate video through warp (claim). |

### Techniques and model licences

- **vynull**: all classical DSP, no models, no weights (nothing to licence).
- **SliceDetails**: no DSP, no models.
- **claude-music-video**: librosa, scipy, moderngl, Whisper turbo (MLX build on Apple Silicon), rembg u2net, Depth Anything V2 Small, optional htdemucs_ft. None bundled. Per the repo: Depth Anything Small is Apache-2.0 (the larger variants are non-commercial: our knowledge, not the repo's). Tested on macOS Apple Silicon only.
- **Stemmy**: audio-separator (MIT, upstream; unverified here), Demucs htdemucs_ft / 6s (code MIT upstream; weights **unverified** here), MDX23C DrumSep community checkpoint (**unverified**), MVSEP 53-stem BS-Roformer (**unverified, treat as not cleared**), Basic Pitch ONNX (Apache-2.0 upstream). The README leaves all of these to the user.
- **Aural-Beat-Studio**: states Beat This! small0 weights "MIT", OpenKeyScan "MIT", S-KEY weights under Deezer's own conditions (commercial use **unknown**), a proprietary encrypted 6-stem model. Its GPL/AGPL parts (FFmpeg, Rubber Band, Mixxx helper, a modified Nota) are separate processes.

## 4. Adoptable ideas, prioritised

Effort: S <= 1 day, M about 2-4 days, L > 4 days (the spec's scale). "Re-implement" = we write our own from the idea;
"copy" = code we could copy under its licence with the attribution named. **For this PR: no code is copied.**

| # | Idea | Source | Goes to | Effort | Re-implement or copy |
|---|---|---|---|---|---|
| 1 | **Grid proof report plus click-track WAV**: per section, onset strength on-beat vs half-beat vs even/odd beats, best shift in ms, hints "half tempo / double / offset", and a rendered click (louder on bar 1) so the grid is checkable by ear. Fits our `beat_grid.stability` and the owner's ear rule. | claude-music-video `gridcheck.py` | PR-2 (store as a check), PR-11 (label-free consistency check), PR-10 (preview) | S | Re-implement. Copy possible under MIT (notice: "Copyright (c) 2026 Marco van Hylckama Vlieg") but it depends on their onset envelope. |
| 2 | **Regression harness with a synthetic known-BPM song and a reference-grid manifest** (`{file, bpm, first_beat_ms}` compared after each change; smoke test asserts tempo and length). | claude-music-video `smoke_test.py`; vynull `tools/gtgen`, `analysis/beatgrid_accuracy_test.go` | PR-11 | S | Re-implement. (vynull is GPL: ideas only.) |
| 3 | **Tempo prior plus harmonic candidate set plus genre window; integer-BPM snap as a flagged post-check, not a forced result.** vynull tests x1, x.5, x2, x1/3, x3 ... against a perceptual prior and a user range; claude-music-video folds below 90 BPM. This is the closest prior art for the BPM window (spec row 8, 8b, section 3.3). Caution below. | vynull `bpm.go:chooseTempo`, `tempoPrior`, `snapVerifyBPM`; claude-music-video `find_grid` | PR-3 (window, fold, record), PR-7 (genre windows) | S-M | Re-implement. |
| 4 | **Stem-splitter inference robustness** (partly done already: `stems_local.split_on_oom`, `overlap_add` and `augmented` exist, so only the gaps in section 8 remain): automatic fallback ladder full-length -> chunked on out-of-memory or empty output; failed-segment zero-fill; merge a tiny tail chunk; drop near-silent stems (peak < 1e-4); instrumental = sum of **leaf** stems only (no double counting parent/child). Do **not** copy their linear crossfade or 16-bit output: use windowed overlap-add and float. | Stemmy `msst.py:separate`, `_separate_chunked`, `mixdown.py` | Our own stem splitter (`docs/stems/`) | S | Re-implement. The MIT code wraps ZFTurbo's CLI, so little is worth copying. |
| 5 | **Sub-frame beat placement and encoder-delay compensation**: place each beat at the 10 % rise of the kick attack; subtract MP3/AAC encoder delay read with ffprobe. Beat This works on ~20 ms frames and we already snap to drum hits (`analyze.snap_grid_to_drums` takes the peak of the onset envelope; `grid.kick_strength` has a 5 ms hop), so the gain is **unmeasured**: test it against our drum-hit IQR before adopting. | vynull `attack.go:attackShift`, `EncoderDelayMs`, `DecodeLeadMs` | PR-2 (measure with its IQR), PR-10 (preview alignment) | S | Re-implement. |
| 6 | **Bar-aligned section rules for instrumental material**: boundaries on bar/phrase lines (their 4-bar-phrase bias x1.35, 4-bar minimum spacing, 16-beat chunk novelty) and a drop rule = peak after a non-peak with a low-band jump, plus "countdown 8 beats before a drop". Our PR-6 drop rule (bass+kick return after >= 2 bars low energy) is the same shape: use theirs as a cross-check, not a replacement. | claude-music-video `sections`; vynull `phrase.go:DetectPhrases` | PR-6 | S | Re-implement. |
| 7 | **Mastering: analyse the loudest ~20 s, match the nearest of N genre presets, then fine-tune; always audition original vs mastered at matched loudness; show tone/width curves vs target.** These are vendor claims with no code or numbers: an idea only, and our mastering work must be measured on its own. | Aural-Beat-Studio README, `index.html` | Mastering work | M | Re-implement (no licence to copy; nothing to copy). |
| 8 | **Stem-driven preview visuals**: one per-frame feature file (spectrum with fast attack/slow release, kick/snare/hat envelopes, section intensity), picture may lead the sound by about a frame but never trail it, deterministic effects so a still equals a full render. Our own stems give real kick/snare/vocal envelopes instead of their band filters. | claude-music-video `audio_feats.py`, `timing.py:on_frame`, `particles.py` | Mix preview, Intros cards (visuals; not in PR-1..11) | S-M | Re-implement; copy possible under MIT if we adopt moderngl. |
| 9 | Eval design for any Claude-driven flow: per-scenario prompt, input files, atomic natural-language expectations including negative ones ("does not render before approval"), next to a numeric smoke test. | claude-music-video `evals/evals.json` | Process / PR-11 | S | Re-implement. |
| 10 | Whisper window ownership: overlapping 30 s windows, keep a word by midpoint ownership, join lines cut at window edges; flag junk by `no_speech_prob` and compression ratio. Our `lyrics.drop_hallucinations` is similar; the overlap merge is untested on our songs. | claude-music-video `transcribe_chunked` | PR-8 (measure first) | S-M | Re-implement. |
| 11 | Second independent tempo or beat estimator as a **disagreement flag**: Aural pairs Beat This small0 with a Mixxx estimator. For us a cheap consistency check, not a vote. | Aural-Beat-Studio (claim); claude-music-video (`gridcheck`) | PR-11 | S | Re-implement. Do not ship the Mixxx helper (GPL). |
| 12 | Circular mean for phase-like quantities (beat-phase residuals, key-wheel angles). Textbook; the one thing worth noting from SliceDetails. | SliceDetails `Data/Tile.cs` | PR-2 stability stats | S | Re-implement (no copying; the file has a latent divide-by-zero). |
| 13 | Export to DJ software: Serato/rekordbox/Traktor cue and one-warp-marker-per-beat export, rekordbox PDB/ANLZ. Out of plan; a product decision. | vynull (`pdb/`, `analysis/anlz.go`, `export/`), Aural (claim) | Not in PR-1..11; Mix product only if the owner asks | L | **Re-implement from public specs** (Deep Symmetry Kaitai specs EPL-2.0/LGPL-3.0, rekordcrate MPL-2.0), never from vynull's GPL code. |
| 14 | Related-track scoring: Camelot distance, tempo within 6 % counting half/double time, shared genre. | vynull `related/related.go` | Mix suggestions (after PR-4, PR-3) | S | Re-implement; we already have `setplan.camelot_distance` and `bpm_gap`. |

Cautions on the table:

- Idea 3's integer-BPM snap **assumes dance music is mastered at whole BPMs**; claude-music-video's and vynull's own comments rely on it. Wrong for live or non-quantised masters, and a wrong snap would add the very drift PR-2 removes. Use it only as a flag when comb coherence is high, never to overwrite our least-squares fit.
- Idea 7 (mastering) rests on website text. There is no code, no loudness target and no measurement behind it.
- None of ideas 3, 5, 6 is shown to improve our results. They are candidates for the measurement steps already in PR-2, PR-3 and PR-6, on the sets PR-11 chooses.

## 5. What they do worse than we do (do not regress)

- **Grid**: vynull and claude-music-video fit one global tempo (claude-music-video switches to a smoothed librosa curve only when drift is large, with no per-beat confidence). Stemmy and claude-music-video take bars as every fourth beat from beat 0 (`beat_times[::4]`, `beats[::4]`): bar 1 can be wrong. We use Beat This, a Kalman/RTS tempo curve chosen against held-out drum hits, and a weighted downbeat vote. Keep it.
- **Calibration target**: vynull tunes many constants to reproduce **rekordbox's** grids, not human annotation. Our own comparison is to drum hits, still not human labels (spec row 1); do not adopt rekordbox as ground truth.
- **Key**: vynull is plain chroma plus Krumhansl-Kessler, one global key (a "minor bias" comment is not backed by code); Stemmy switched key off as unreliable. Our `estimate_key` already has margin and runner-up. Do not downgrade.
- **Sections and genre**: vynull and claude-music-video use energy and flux heuristics only (no vocals, harmony or timbre); none of the five has a genre classifier. We have repetition-based sections with lyrics and Cnn14-based genre (weak: 13 of 40), so nothing to learn there beyond ideas 6 and 3.
- **Stems**: Stemmy chains models by depth, no ensembling, TTA or bleed handling; its chunked path writes 16-bit PCM with a linear 0.75 s crossfade. Our spec tracks SDR and bleedless scores (`docs/stems/MODEL-LANDSCAPE.md`). Do not regress to either.
- **Mixdown and loudness**: Stemmy only scales a plain sum to 0.98 peak. Nothing in the five (apart from Aural's unverified claims) does LUFS or true-peak work.
- **Lyrics / explicit**: nothing in the five handles explicit words, so there is nothing to compare with PR-8 and PR-9. Their lyric timing is unmeasured.
- **Measurement**: none of the five publishes accuracy against ground truth (vynull has regression tests against rekordbox grids; claude-music-video's evals check process, not accuracy).

## 6. Honest verdicts

- **vynull**: not thin, but a rekordbox-compatibility tool. Hand-built classical DSP is real; GPL-3.0 means ideas only.
- **SliceDetails**: unrelated game mod (about 1.2k lines of C#, last commit 2022). Nothing to adopt.
- **claude-music-video**: well-documented MIT visuals and orchestration pipeline; its analysis is a pragmatic librosa layer, a step below ours. Value = grid proof, harness, evals, visuals.
- **Stemmy**: honest about its limits, but an orchestration wrapper around third-party models with unresolved weight licences. Value = small engineering habits.
- **Aural-Beat-Studio**: a marketing site with no source; every capability is an unverified claim. The only fact worth keeping is its stated stack (Beat This small0, MIT per their page).

## 7. Open points for the coordinator

- **Beat This weights and training data**: Aural states MIT for small0; our spec already uses final0/small0. Their statement does not replace our own check of the upstream licence and data terms.
- **Model licences for stems**: no weight in Stemmy is cleared by this study. The licence-safe sets are in `docs/stems/LICENCE-SAFE-SET.md`; this note adds nothing to them.
- **DJ-software export (idea 13)** is a product decision; this study does not recommend it.

## 8. Build proposals (added 3 Dec on the coordinator's request)

The owner does not mind the licences; the coordinator wants things built from what was read. **We still write our own
implementations** (no code pasted from any of the five repos); each licence note is one line. Locations were checked
against `main` (8f12097) with `grep`; nothing was run. Every item ends as *implemented* only; the "measured" step names
what must be run before any claim. Effort uses the spec's scale. New code goes under `src/djai/lean/` (AGENTS.md); tests in `tests/test_lean_*.py`.

Two corrections to section 4 found while reading our own code: idea 4's out-of-memory splitting, overlap-add and
test-time augmentation **already exist** in `stems_local.py` (`split_on_oom`, `overlap_add`, `augmented`), and `levels.py`
(`true_peak_db`, `master_limit`), `loudness.py` (`short_term_lufs`) and `limiter.py` already cover most of the mastering plumbing.

### 8.1 Grid proof report and click track (idea 1) | PR-2 / PR-11 | S

- **Build**: `src/djai/lean/ears/gridcheck.py`. `section_scores(grid, onset_env, rate)` per section (about 16 bars): onset strength on the beat, on the half beat, and on even versus odd beats, best shift in ms, and a hint (`half_tempo`, `double_tempo`, `offset`, `ok`). `click_track(grid, rate, duration)` returns audio with a click on every beat and a louder click on bar 1. Called from `upgrade.qa_checks` and stored as `beat_grid.stability.proof`; a `cli` sub-command writes the WAV for the owner's ear.
- **Test** (`tests/test_lean_gridcheck.py`, synthetic only): a 120 BPM click song gives hint `ok`; the same song with the grid moved half a beat gives `offset` with shift about 250 ms; a grid at half or double the true tempo gives `half_tempo` / `double_tempo`; click sample positions equal `round(t * rate)` exactly and bar clicks are louder.
- **Measure later**: run on songs 01-40 and report how many sections get a hint other than `ok`, next to the drum-hit IQR. Not accepted until the owner listens to the click WAV.
- Licence: source MIT (claude-music-video); reimplemented from the idea.

### 8.2 Reference-grid scorer and synthetic-song harness (idea 2) | PR-11 | S

- **Build**: `src/djai/lean/refgrid.py`: `compare(grid, ref)` returns median offset ms, IQR ms, BPM error and downbeat agreement; `synth_song(bpm_curve, rate)` makes known-tempo click songs (constant, ramp, step). A manifest `docs/analysis/refgrids.json` holds `{track, bpm, first_beat_s}` addresses only (no audio in Git).
- **Test** (`tests/test_lean_refgrid.py`): scorer against hand-computed toy cases; `grid.build_grid` and `grid.refine_grid` on perfect plus jittered beat times of the synthetic songs: constant gives `regular`, ramp and step give a tempo curve with breakpoints within one beat. No Beat This model in the test, so CI stays light.
- **Measure later**: these are the scorers PR-11 already lists; they report on whichever public sets PR-11 clears.
- Licence: ideas from vynull (GPL-3.0) and claude-music-video (MIT); nothing pasted.

### 8.3 Tempo prior, harmonic candidates and an integer-BPM flag (idea 3) | PR-3 / PR-7 | S-M, inside PR-3

- **Build**: `src/djai/lean/bpm_window.py` (the PR-3 module). `tempo_candidates(bpm)` returns bpm times {1, 1/2, 2, 1/3, 3, 2/3, 3/2}; each is scored by comb coherence of the grid at that tempo (`grid.comb_fit`) times a log2-Gaussian prior (centre and width are stated constants, tuned by PR-11 data, not guessed as truth). The window from `bpm_priors.json` filters first; the prior only breaks ties when two octaves both fit. `integer_flag(beats)` reports `{value, coherence_gain}` when a whole or half BPM explains the beats clearly better, and **never overwrites the least-squares fit**.
- **Test** (`tests/test_lean_bpm_window.py`): 87 and 174 fold both ways; a value already inside the window is unchanged; ambiguous 100 / 200 in a 70-180 window picks 100 by prior; constant beats at 128.02 get the flag, live-drummer beats at 127.6 with drift do not; after folding, beats still sit on the same drum hits.
- **Measure later**: Acc1 and Acc2 with and without the prior, as in PR-3's plan; state that our 40 songs hold few drum and bass or half-time cases.
- Licence: ideas from vynull (GPL-3.0, `bpm.go`) and claude-music-video (MIT); own code.

### 8.4 Stem-splitter gaps (idea 4, corrected) | own stem splitter | S

- **Build** in `stems_local.py`: `prune_silent(stems, floor_db=-80)` marks near-silent stems `silent` in the record (so a many-stem or sub-stem model does not show empty stems); `leaf_sum(stems, tree)` builds the instrumental from leaf stems only (needed once a drum sub-split exists, so parent and child are never added twice). Check, do not assume, that every write path keeps float or 24-bit samples (Stemmy's chunked path wrote 16-bit).
- **Test** (`tests/test_lean_stems_local.py`, extend): toy stems with one silent; leaf sum equals the sum of leaves and ignores the parent; output sample type assertion.
- **Measure later**: none needed beyond SDR runs already in `docs/stems/`; this is plumbing.
- Licence: idea from Stemmy (MIT); own code. No weight from Stemmy is used or cleared.

### 8.5 Attack-rise beat placement and encoder delay (idea 5) | PR-2 / PR-10 | S + S

- **Build**: `grid.attack_rise_offset(drums, rate, beats, frac=0.10)` returns, per beat, the gap between the onset-envelope peak that `analyze.snap_grid_to_drums` uses and the point where the kick envelope (`grid.kick_strength`) first reaches 10 % of its peak; the median becomes an optional extra shift. `audio_io.encoder_delay_ms(path)` reads the start offset with ffprobe (fixture-parsed in tests) for use when aligning a preview to the source.
- **Test**: a synthetic kick with an exponential rise starting at a known sample gives that sample within 1 ms; a fixture of ffprobe JSON for a delayed MP3 gives the expected ms; no shift is applied when fewer than 50 drum hits are found (same rule as the existing snap).
- **Measure later (decides adoption)**: songs 01-40, drum-hit IQR with and without the rise shift, as in `docs/ANALYSIS-UPGRADE.md`. Adopt only if the IQR falls.
- Licence: idea from vynull (GPL-3.0, `attack.go`); own code.

### 8.6 Bar-lattice boundaries and drop/countdown rules (idea 6) | PR-6 | S

- **Build** in `phrases.py`: `novelty_boundaries(bar_db, low_db, phrase_bars=4, bias=1.35)` scores each bar by the change of the next two bars against the previous two (bass band separately) and multiplies the score on the 4-bar lattice; minimum spacing four bars. `find_drops(...)` marks a bass-and-kick return after at least two low-energy bars on a phrase line (the PR-6 rule) and also returns the countdown start eight beats before it. The claude-music-video thresholds are used only as the first values to compare against, not as ours.
- **Test** (`tests/test_lean_phrases.py`, extend): synthetic bar-energy sequences: build then jump gives a drop on the jump bar; an off-lattice jump is pulled to the lattice; no bass jump gives no drop; a vocal-free track gets no `chorus`; the existing tests stay green.
- **Measure later**: PR-6's own boundary F-measure (+-0.5 s, +-3 s) with three EDM songs for `drop`.
- Licence: ideas from claude-music-video (MIT) and vynull (GPL-3.0); own code.

### 8.7 Mastering: loudest-window match and fair A/B (idea 7) | mastering work | M

- **Build**: `src/djai/lean/master_match.py`. `loudest_window(pcm, rate, seconds=20)` picks the window with the highest `loudness.short_term_lufs`. `features(window)` gives an 11-band level tilt, crest factor and stereo width. `nearest_preset(features, table)` picks from a table **we derive from our own reference tracks** (`ears/reference_profile.json`), not from Aural's 166 presets, which we cannot see. `matched_ab(original, processed, rate)` gain-matches by LUFS so the audition is fair, and the true-peak ceiling still comes from `levels.master_limit`.
- **Test** (`tests/test_lean_master_match.py`): a signal with a loud section at a known time is found within one hop; a gain-matched A/B differs by under 0.1 LU; nearest preset is deterministic and refuses (returns `none`) when the distance is above a stated limit.
- **Measure later**: this is a vendor claim with no numbers behind it. Report the preset match distance on our songs; whether the result sounds better is the owner's ear: implemented, not accepted.
- Licence: idea from Aural-Beat-Studio, which has no licence and no code; fully our own.

### 8.8 Stem-driven preview features (idea 8) | Mix preview, Intros | S-M

- **Build**: `src/djai/lean/preview/features.py`: `frame_features(stems, rate, fps=24)` returns, per frame, a 48-band spectrum with fast attack and slow release, kick, snare and hat envelopes **from our drums stem bands** (from sub-stems if a drum split exists later), vocal level from the vocals stem, and RMS, saved as one `.npz`. `hit_frame(t, fps, lead=1)` implements "the picture may lead the sound by one frame, never trail it". Effects must be a pure function of song time, so a still equals the same frame of the full render. The renderer itself is out of scope here (the site is separate).
- **Test** (`tests/test_lean_preview_features.py`): an impulse at time t lights frame `floor(t*fps)` or the one before and never a later one; release decays by the stated factor per frame; identical input gives identical bytes; array shapes and dtypes fixed.
- **Measure later**: none; a visual product, so it is implemented only until the owner looks at a preview.
- Licence: idea from claude-music-video (MIT); own code, no moderngl required.

### 8.9 Smaller items (no section of their own)

| Idea | Where | Test | Effort |
|---|---|---|---|
| 9 Evals for Claude-driven flows | `docs/` process note plus `tests/` smoke that asserts tempo and length on the synthetic song | The smoke test from 8.2 | S |
| 10 Whisper window ownership | `lyrics.transcribe`: overlapping windows, keep a word by midpoint ownership, join cut lines | Synthetic word list across a window edge: no duplicates, no gaps | S-M, **measure first** with PR-8's twice-run consistency check |
| 11 Second tempo estimator as a disagreement flag | PR-11 label-free checks | Two estimators on the synthetic songs agree; flag raised when one is forced to half | S |
| 12 Circular mean | PR-2 stability stats | Mean of 359 deg and 1 deg is 0 deg | S |
| 14 Related-track scoring | After PR-3 and PR-4; reuse `setplan.camelot_distance`, `bpm_gap` | Camelot neighbours score above non-neighbours; 87 vs 174 counts as a match | S |

Out of the build list: idea 13 (DJ-software export) stays a product decision; idea 7's presets and idea 8's renderer depend on owner decisions.

### Suggested order

8.2 and 8.1 first (they give every later step a check), then 8.3 inside PR-3, 8.5 and 8.6 inside PR-2 and PR-6, then 8.4, 8.8 and 8.7. All are independent files, so several sessions can take one each.
