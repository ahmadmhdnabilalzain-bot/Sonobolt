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
| 4 | **Stem-splitter inference robustness**: automatic fallback ladder full-length -> chunked on out-of-memory or empty output; failed-segment zero-fill; merge a tiny tail chunk; drop near-silent stems (peak < 1e-4); instrumental = sum of **leaf** stems only (no double counting parent/child). Do **not** copy their linear crossfade or 16-bit output: use windowed overlap-add and float. | Stemmy `msst.py:separate`, `_separate_chunked`, `mixdown.py` | Our own stem splitter (`docs/stems/`) | S | Re-implement. The MIT code wraps ZFTurbo's CLI, so little is worth copying. |
| 5 | **Sub-frame beat placement and encoder-delay compensation**: place each beat at the 10 % rise of the kick attack; subtract MP3/AAC encoder delay read with ffprobe. Beat This works on ~20 ms frames and we already snap to drum hits (`analyze.snap_grid_to_drums`), so the gain is **unmeasured**: test it against our drum-hit IQR before adopting. | vynull `attack.go:attackShift`, `EncoderDelayMs`, `DecodeLeadMs` | PR-2 (measure with its IQR), PR-10 (preview alignment) | S | Re-implement. |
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
