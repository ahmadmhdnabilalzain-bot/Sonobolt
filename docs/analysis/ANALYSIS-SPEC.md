# Track analysis: spec and build plan (3 Dec 2026)

Status: **spec only.** Nothing in this document is built. It audits what `main` (49fd1f2, 3 Dec 2026)
already does against the owner's list of 3 Dec 2026, defines one output record per track, and splits
the work into pull requests that several sessions can build in parallel.
The coordinator records the owner's instruction in the ledger and checklist; this PR does not.

Words used strictly (AGENTS.md): **implemented** = code and unit tests exist; **measured** = a number
was produced on named songs; **automated acceptance** = the stated automated checks passed. Owner rule (3 Dec): nothing depends on the owner verifying, listening or labelling, so there is no "listened" status in this plan; every acceptance is an automated check with a stated limit (passing a check is not proof of how it sounds). Every figure says its method and limits. Heuristic scores are rankings, not probabilities.

## Decided 3 Dec (owner; relayed by the coordinator)

These answer section 4. Where they differ from a recommendation there, the decision wins; the "Consequence" column says what changes in the plan and what stays a risk. Decision 4 and 7 wait for research sessions.

| # | Decision | Consequence for this spec |
|---|---|---|
| 1 | High Precision and the BPM window are engine-internal, never customer settings. | Matches the recommendation. No UI or API parameter; `precision` and `window` stay engine arguments (PR-2, PR-3). |
| 2 | A clean version is offered on **all products**; the customer chooses clean or explicit **before generation**. | One choice on the order (`lyrics_mode: clean|explicit`), also for Mix, so Mix is no longer option-free for this one choice. The engine renders only the chosen version, so the edit runs before the mix/stems/intro render (PR-9, PR-10). |
| 3 | The clean method trims **exactly the word**, not a wider dip. | Edit span = the word's own start and end, no extra pad; only fades of a few ms to avoid clicks. ASR word-time error then decides whether a word leaks, so PR-9 measures leakage by re-transcription and reports it. |
| 4 | "Explicit" follows **UAE radio standards**; a research session is defining them. | The English list and its severity tags come from that definition, not from LDNOOBW alone. **Open until the research lands**: PR-8 cannot finalise the list before then. |
| 5 | **Arabic songs are always clean**, so there is no Arabic word list. | No Arabic matcher, list or review. A track whose detected language is Arabic is marked `lyrics.clean.available: true` with `basis: "language_assumed_clean"` and is not edited. Risk, stated once: the language is Whisper's vote, so code-switched songs (Arabic with English words) are still checked for the English words, and an Arabic song with English profanity is not caught if its language vote says Arabic. PR-8 reports how often that happens on the test songs. |
| 6 | Genre **is shown** to customers. | Overrides the recommendation to hide it. Genre accuracy today is 13 of 40 songs at best, so the display must show the family as a label with its heuristic `score_kind`, never as a fact or a probability, and PR-7 states held-out top-1/top-3 before launch. The owner knows the figure (section 1, row 5). |
| 7 | **No owner labels.** Measurement uses an industry study, public annotated datasets and label-free consistency checks; a research session is choosing them. | Replaces the owner-label steps in PR-2 to PR-9. Until the research names the sets and their licences, measurement steps below say "set TBD". Without any labelled ground truth, accuracy claims are limited to the public sets (which are other music) and to consistency checks (agreement between independent methods), which are not accuracy on customer music. |

## 0. Constraints that shape the design

| Constraint (from the owner and `docs/handover/`) | Consequence for analysis |
|---|---|
| Products: **Mix** (single mode, no customer options, each track ≤ 2 min), **Intros**, **Stems** (drums, bass, vocals, melody) | Analysis runs for every product. Anything the owner calls a "setting" must be engine-internal for Mix (section 4). |
| All outputs stream-only; delivery within 24 h | No download of analysis files; the record is served by the app's own API to the signed-in customer. 24 h leaves room for the slowest (CPU) path: analysis is minutes per song, not hours. |
| Customer audio stays in the UAE from launch; **no outside API may receive customer audio or lyrics** unless it runs on our own machines | Whisper, Beat This, Cnn14 and the stems all run locally (they do today). LRCLIB (reference lyrics) is the one outside call in the analysis path; it is already off when `DJAI_PRODUCTION=1` (`lyrics_ref.lookup_allowed`). Keep it off. No audio fingerprint service. |
| ≤ 2 min per Mix track | Key needs ≥ 60 s of material (`setplan.song_profile` extends short sections to 60 s), so it fits. A 2-min cut often holds one chorus, not two: repetition-based sections get **low confidence** and the record must say so rather than guess. |
| Compute: owner's PC or session workspace; GitHub-hosted runners for source CI; no Ubicloud | Measurements below are CPU on the PC unless a step says "paid GPU" (RunPod, owner approves each spend). |

## 1. Gap table: owner's list against `main`

Columns: *Exists* = file:function → output field. *Measured* = evidence on named songs, with the doc that
holds it. *Size*: S ≤ 1 day, M ≈ 2–4 days, L > 4 days of one session. "Songs 01–40" are the owner's test songs
(`docs/SETUP.md`: 01–30 in the private release, 31–40 only on his PC).

| # | Owner item | Exists (implemented) | Measured | Gap | Size |
|---|---|---|---|---|---|
| 1 | **BPM and beat grid, dynamic or normal per track** | `grid.estimate_beats` (Beat This! `final0`, CPU) → `grid.build_grid` (constant-tempo comb fit, else cleaned detections) → `grid.refine_grid` (Kalman/RTS tempo curve; constant-vs-curve chosen by held-out drum hits) → `upgrade.upgrade_analysis`, promoted to `analysis.json`: `grid.beats`, `grid.bars`, `grid.bpm`, `grid.regular`, `grid.drift_s`, `grid.method` (`constant_fit`\|`detections`\|`tempo_curve`), `grid.tempo_bpm` (per beat), `grid.bar_confidence`, `grid_v2.refine`, `grid.downbeat_index` for 3/5/6-beat bars after a phase shift (`grid.rebar`). Customer sees only `bpm` (`web/views.public_tracks`). | `docs/ANALYSIS-UPGRADE.md`, songs 01–30, **agreement with drum hits, not accuracy** (no human beat labels): steady songs 2.5–8 ms IQR on 20 of 30; tempo curve cut median spread 7.6 → 5.1 ms, songs over 15 ms 5 → 2 (07: 26 → 6 ms, 10: 28 → 17, 21: 20 → 3). Downbeats: madmom agrees with < 80 % of our bar starts on 03, 17, 26–29. GPU-TEST: same 394 beats / 101 downbeats on CPU and GPU, song 06. | The static/dynamic choice exists but is **not a named output with a reason**; `method` mixes three things. No `tempo_map` as segments, no per-record `mode`. Downbeat accuracy unmeasured against hand labels. Beat 1 is the weakest area by the existing doc. | **M** |
| 1b | **Stable tempo when static** (owner, 3 Dec) | A constant-tempo fit exists: `grid.comb_fit`/`build_grid` use a regular grid `t0 + k·period` only when `drift_s` (residual std) < 25 ms, ≤ 10 % off-grid detections and no long off-grid run (`grid.py:146`); `Grid.regular`, `Grid.drift_s`. `refine_grid` compares constant vs curve on held-out drum hits. | Spread and drift figures on 01–30 in `docs/ANALYSIS-UPGRADE.md` (row 1); **no per-track stability check is stored or verified after locking**. | Define the stability check (section 3.3), store it, use it to choose static vs dynamic **and** to verify the locked static grid; fit BPM by least squares over all beats so a 0.01 BPM error cannot build up as drift. | **S–M** (inside PR-2) |
| 2 | **Key: Camelot and traditional** | `setplan.estimate_key` (chroma CQT, Krumhansl profiles on OTHER+BASS) via `setplan.song_profile` → `profile.json`: `key` ("C major"), `camelot`, `key_conf` (best-minus-second correlation margin, heuristic), `key_detail.runner_up`. `setplan.camelot_code/parse_camelot/camelot_distance`. Used by `mix/keyclash.key_rule`. Customer sees `camelot` and `key` (`web/views.public_tracks`). | `docs/PROGRESS.md`, "Song object" section: key 72 % on GuitarSet (solo guitar, a different kind of music), song-wide key 47 % in one fallback case. **Not measured on our songs 01–40** (no key labels). Published comparison quoted in `docs/ANALYSIS-UPGRADE.md`: Mixed In Key 86 % vs about 70 % for Serato/Rekordbox (2015, someone else's data). | Method is one profile on the played section. No accuracy on our own genres (Arabic, dembow, house). No flat/sharp naming rule (Bb vs A#), no key-change flag, no "ambiguous: relative major/minor" flag. S-KEY (MIT) is on the roadmap, not built. | **M** |
| 3 | **High-resolution waveform** | `waveform.compute_waveform` / `to_json` / `render_png`: 3 bands (<150 Hz, 150 Hz–2.5 kHz, >2.5 kHz), RMS and peak per column, overview 1,200 columns and detail 150 columns/s (6.7 ms), uint8 base64, ≈ 6 B/column (≈ 220 kB per 4-min song). Written by `upgrade_analysis` as `waveform_v2.json`. `tests/test_lean_waveform.py`. | Size only (docs). No automated check beyond tests. | The site prototypes draw waveforms (`site-v3/src/app/world/*`) but **no engine endpoint serves `waveform_v2.json` to the customer**. "High resolution" is undefined: 150/s is DJ-software detail; a zoom level finer than one beat needs a decision (section 4). | **S–M** |
| 4 | **Phrase info with lyrics breakdown (intro, verse, chorus, pre-chorus, drop…)** | Two parallel systems. (a) `phrases.label_phrases`: Intro/Verse/Chorus/Bridge/Up/Down/Outro spans + confidence + reason, hot cues (`phrases_from_record`, `phrase_cues`), 4-bar lattice (`phrase_lattice`). (b) `structure.run_track` → `structure.json`: sections `verse`/`chorus`/`pre-chorus`/`postchorus`/`inst`/outro-hook with start/end bar and seconds, `lines`, `ref_lines`, per-section `qa`, song `qa`; works from reference lyrics (LRCLIB) **or ASR only** (`asr_lines.pseudo_lines`, the normal case for client uploads). `ears/phrasestart.py` is a critic that *checks* section starts; it produces nothing. | `docs/PROGRESS.md` "Song object": chorus label 91 % with reference lyrics, **19 of 28 ASR-only** (DJAI-077); hook found 15 of 20; line starts F1 0.63 **in-sample**. `docs/ANALYSIS-UPGRADE.md`: sections phrase-aligned on 30 songs, no labelled section starts. | (1) Two label sets must become one `sections` list. (2) **No "drop", "build", "breakdown" for instrumental/EDM tracks**: `phrases` has Up/Down but no lyric-free chorus equivalent, and `structure` needs words. (3) Lyric lines per section exist internally but are not an output field. (4) In production there is no LRCLIB, so quality = the ASR-only 19/28 figure. (5) Short (≤ 2 min) tracks. | **L** |
| 5 | **Genre** | `genre.classify` / `detect_track`: rhythm-template match on drum stem (8 templates) + tempo + Whisper language + Cnn14 AudioSet tags (`tagger.py`, CC-BY-4.0 weights, local) → family from `genre_rules.json` (15 families: house, techno, edm, hip_hop, trap, rnb, pop, rock, metal, reggaeton, afrobeats, amapiano, arabic, latin, ballad) with a family score (hand-set weights, **not a probability**), BPM range and DJ rules per family. | `docs/PROGRESS.md` "Song object": **13 of 40 correct** (the low end of 13–21: 21 is in-sample; songs 31–40 read 3 of 10). AudioSet has no reggaeton, trap, amapiano or maqsoum class. | Accuracy is too low to ship as a customer-facing label. Families are coarse (no sub-genres, no "Khaleeji", "Shaabi", "Drum & Bass"). Cnn14 features depend on a research cache for the song object. Needs a bigger labelled set and a better model or a calibrated rule layer. | **L** |
| 6 | **Metadata (song name, artist)** | `lyrics_ref.ffprobe_tags` (ID3 title/artist/album via ffprobe), `lyrics_ref.track_meta` (falls back to the **dev** playlist manifest filename), `web/util` and `web/request_parse` clean filenames ("(Official Video)" etc.) into a title. Customer sees `title`. | None. | No `source` field (tags / filename / user), no artist when tags are empty, no single function used by the web path and the engine, no cleaning of "feat./Remastered" except inside `lyrics_ref.clean_title`. **No fingerprint source is possible without an outside service** (section 4). | **S** |
| 7 | **High Precision Analysis** (+90 % static / +250 % dynamic time, in the owner's wording) | The parts exist but run in two tiers: base = Beat This `final0` + drum snap (`analyze.snap_grid_to_drums`). Precision tier = `refine_grid` tempo curve, `downbeat.decide_phase` weighted vote (Beat This final0/small0 downbeats, kick, bass flux, chord change, 8-bar stem change), `grid.confirmed_phase_shifts` + `rebar`. | Time: `docs/GPU-TEST.md` (song 06, 3:54): Beat This 8.6 s CPU / 2.3 s GPU; analysis 243 s per song on the PC (≈ 187 s of it Whisper + beats), upgrade + structure + profile ≈ 31 s. **So precision passes add roughly 13 % to a song's analysis, not 90 %/250 %** (method: 31 s ÷ 243 s; rough, from a shared PC). The 90 %/250 % figures are DJ-software marketing, not ours. Quality gain: agreement figures in row 1 only. | The **second tracker `small0` is never run in production**: `upgrade._load_alt` only reads a cached `beats_small0.json` that no code writes. So "high precision" is not actually all on in the web path. No hand-labelled downbeats to prove it helps. madmom is research-licence: do not ship (noted in `ANALYSIS-UPGRADE.md`). | **M** |
| 8 | **BPM Range Setting** (window, e.g. 98–195, stops half/double-time errors) | Nothing in analysis. Beat This runs with `dbn=False`, no tempo prior. Half/double time is handled **later**, at mix planning (`mix.tempo_frames`, `setplan.bpm_gap`: "83 vs 166 has a gap of 0"). `genre_rules.json` holds a BPM range per family (e.g. house 118–132), unused by the grid. | None. | No window parameter, no octave folding at analysis time, no record of the alternate octave, so a customer-visible BPM can be half or double what a DJ expects (Drum & Bass at 87 instead of 174). Needs a labelled tempo set. | **M** |
| 8b | **Per-genre BPM window table** (owner, 3 Dec: DnB, dubstep, trap) | `genre_rules.json` has one BPM range per family but **no `dnb` or `dubstep` family** (15 families; trap 130–176 is present) and nothing reads the ranges at analysis time. | None. Genre itself is 13 of 40 (row 5). | Window table, genre-to-window rule, unknown-genre fallback, half/double correction and its record (section 3.3). Adds two families to PR-7. | **M** (inside PR-3, PR-7) |
| 9 | **Lyrics, clean / explicit** | `lyrics.transcribe`: faster-whisper `large-v3-turbo`, word timestamps, no VAD (VAD drops sung passages), language voted over the loudest 30 s windows, `drop_hallucinations`, `clean_asr_words`. Words cached as `asr.json` / `asr_mvsep.json`. Words are aligned to bars (`lyrics.bar_tokens`). | `docs/GPU-TEST.md`: 340 / 334 / 344 words for the same song on three devices (not investigated). `lyrics.py` states dialect Arabic and dense rap are weaker. The only error-rate numbers in the docs are on speech clips (FLEURS Arabic 21/45 base, 19/45 small) in the Codex-era part of `docs/PROGRESS.md` (line 716); none on sung lyrics of our songs. | **Nothing explicit/clean exists.** Missing: explicit-word lists (English + Arabic), a matcher that handles Arabic spelling variants, `explicit` flags on words, the clean edit, a way to prove the edit worked, and a decision on which products offer it. | **L** |

### 1.1 Findings that change the plan

1. **High Precision is mostly built but not switched on.** The one missing piece is running `small0` (and caching it) inside `analyze`/`upgrade`. That is a small, measurable change, not a new engine.
2. **Static vs dynamic already has a decision rule** (held-out drum-hit spread, `refine_grid`). It needs a name, a recorded reason and a tempo map, not a new algorithm.
3. **Genre is the weakest item** (13 of 40). Several other items lean on it (BPM window prior, section labels for EDM). The BPM window must not depend on genre alone; use it as a prior and fall back to a wide default.
4. **Sections on a ≤ 2-min track** are a repetition heuristic with one chorus in view. The record must carry `confidence_kind: "heuristic"` and a reason, never a bare label.
5. **Lyrics text from LRCLIB must never go into the customer record** (third-party content, an outside call). The record holds our own ASR words only.
6. The existing record is `analysis.json` plus `structure.json`, `profile.json`, `waveform_v2.json`, `asr*.json` in a work folder. There is no single record a customer API can serve.

## 2. Output schema: one JSON analysis record per track

File: `analysis_record.json` in the track's work folder, schema version `analysis_record/1`, assembled from the existing caches by a new assembler (PR-1). Units: seconds from the start of the **original file** (stems are lined up to it, `analyze.align_stems`), BPM in beats per minute, dB re full scale unless stated. Every `score`/`confidence` field is a **heuristic ranking, not a probability**; its `method` says how it was made. A feature that failed or was not run is `{"status": "failed"|"not_run", "reason": "..."}`, never silently absent.

```jsonc
{
  "schema": "analysis_record/1",
  "track_id": "01",
  "source": {"sha256": "...", "duration_s": 118.4, "sample_rate": 44100, "channels": 2},
  "engine": {"version": "git sha", "precision": "high", "models": {
      "beats": "beat_this final0+small0", "asr": "faster-whisper large-v3-turbo",
      "stems": "bs-roformer/mega53", "tagger": "cnn14"}},
  "processing": {"runs_on": "own-machine", "outside_calls": [], "elapsed_s": {"beats": 0, "asr": 0, "total": 0}},

  "metadata": {
    "title": "…", "artist": "…", "album": null,
    "source": "tags",                        // tags | filename | user | unknown   (no "fingerprint": see section 4)
    "cleaned_from": "raw string if the title was cleaned", "language": "ar"
  },

  "bpm": {
    "value": 128.0,                          // BPM of the reported octave, 3 decimals stored
    "alternate": {"value": 64.0, "relation": "half"},   // the other octave a DJ may expect, or null
    "window": {"min": 160, "max": 180, "chosen_by": "genre_table|default|request", "table": "bpm_windows/1",
               "genre_used": "dnb", "genre_gate": "score margin 0.2 >= 0.15; detected tempo fits window or its half/double"},
    "correction": {"factor": 2.0, "from_value": 87.0, "reason": "window 160-180 holds only the doubled value", "octave_ambiguous": false},
    "octave_reason": "fits window; no fold needed"
  },

  "beat_grid": {
    "mode": "static",                        // static | dynamic
    "mode_reason": "constant fit residual 3.1 ms < 25 ms; curve not better on held-out drum hits",
    "mode_evidence": {"fit_residual_ms": 3.1, "heldout_spread_const_ms": 5.2, "heldout_spread_curve_ms": 5.0},
    "stability": {                           // measured on the final grid, always present (section 3.3)
      "beat_interval_cv_pct": 0.4, "max_abs_residual_ms": 11.0, "drift_ms_per_min": 0.6,
      "end_to_end_drift_ms": 1.2, "drum_offset_range_ms": 6.0, "static_ok": true,
      "thresholds": {"max_abs_residual_ms": 20, "drift_ms_per_min": 3, "drum_offset_range_ms": 15}
    },
    "beats_per_bar": 4,
    "beats": [0.512, 0.981, "..."],          // every beat, seconds
    "downbeats": [0.512, 2.387, "..."],      // every bar start, seconds (3/5/6-beat bars after a rebar are legal)
    "downbeat_beat_index": [0, 4, "..."],    // index into beats[] of each downbeat
    "tempo_map": [                           // piecewise; static = one entry
      {"start_s": 0.512, "end_s": 118.0, "bpm": 128.0, "start_beat": 0}
    ],
    "bar_confidence": [0.9, "..."],          // per bar, 0..1 heuristic
    "phase_shifts": [{"at_s": 168.2, "beats_in_bar": 5, "evidence": "vote+beat_this"}],
    "high_precision": {"applied": true, "second_tracker": "small0", "drum_snap_ms": -3.2,
                       "downbeat_vote": {"cues": ["final0","small0","kick","bass","chord"], "margin": 0.31}}
  },

  "key": {
    "camelot": "8A", "traditional": "A minor", "tonic": "A", "mode": "minor",
    "enharmonic": "A minor",                 // flat/sharp spelling chosen by a fixed rule (section 4)
    "margin": 0.07,                          // best minus second correlation: heuristic, not a probability
    "runner_up": {"camelot": "8B", "traditional": "C major", "relation": "relative"},
    "ambiguous": true,                       // true when runner-up is relative/fifth neighbour within a set margin
    "changes": [],                           // [{at_s, camelot}] only when a change is detected (later PR)
    "method": "chroma_cqt 36 bins/oct x Krumhansl profile on OTHER+BASS stems, played section"
  },

  "waveform": {
    "file": "waveform.json",                 // served separately by the API (can be 200+ kB)
    "bands": ["low<150Hz", "mid150-2500Hz", "high>2500Hz"],
    "levels": [{"name": "overview", "columns": 1200}, {"name": "detail", "cols_per_s": 150}],
    "per_column": ["low_rms","low_peak","mid_rms","mid_peak","high_rms","high_peak"],
    "encoding": "uint8 base64, one scale per track", "bytes": 0
  },

  "sections": [                              // ONE list; replaces phrases + structure for output
    {"label": "intro|verse|pre_chorus|chorus|post_chorus|bridge|build|drop|breakdown|instrumental|outro",
     "start_s": 0.0, "end_s": 15.2, "start_bar": 0, "end_bar": 8, "bars": 8,
     "label_source": "lyrics_repetition|asr_repetition|energy|reference",   // how the label was decided
     "score": 0.62, "score_kind": "heuristic", "reason": "…",
     "lyric_lines": [{"start_s": 16.0, "end_s": 19.1, "text": "…", "word_ids": [12, 13, 14, 15]}],
     "qa": {"phrase_aligned": true, "repeat_consistent": true}}
  ],
  "sections_status": {"status": "ok|low_confidence", "flags": ["single_chorus_in_view"]},

  "genre": {
    "family": "house", "sub_genre": null,
    "ranked": [{"family": "house", "score": 0.71}, {"family": "edm", "score": 0.55}],
    "score_kind": "heuristic",               // hand-set weights, not a probability
    "evidence": {"rhythm": "four_on_floor", "tempo_bpm": 126, "language": "en", "tags_used": true},
    "bpm_range_family": [118, 132]
  },

  "lyrics": {
    "language": "ar", "language_probability": 0.97, "model": "faster-whisper large-v3-turbo",
    "words": [{"id": 0, "text": "…", "start_s": 16.02, "end_s": 16.31, "p": 0.93,
               "explicit": false, "lang": "ar"}],
    "explicit": true,                        // any word flagged
    "explicit_spans": [{"word_ids": [212], "start_s": 91.3, "end_s": 91.6, "term_id": "en:…",
                        "lang": "en", "list": "en-v1", "severity": "strong"}],
    "wordlists": {"en": "en-v1 sha256…", "ar": "ar-v1 sha256…"},
    "clean": {"available": true, "method": "vocal_dip", "edited_spans": 1,
              "residual_check": {"retranscribed": true, "explicit_words_left": 0}},
    "limits": ["ASR words are estimates; dialect Arabic and dense rap are weaker"]
  },

  "qa": {"status": "ok|degraded", "flags": [], "limits": ["..."]}
}
```

Rules for the record:

- **Stable ids, additive changes.** New fields are added under the same schema version; renamed or removed fields bump `analysis_record/N`. A JSON Schema file (`docs/analysis/analysis-record.schema.json`, PR-1) is the contract; tests validate every record against it.
- **No third-party lyrics, no paths.** The record contains none of the LRCLIB text, no filesystem paths, no stem file names (the web layer already treats engine messages as able to quote lyrics: `web/jobs.py`).
- **Stream-only.** The record is served by an authenticated API route to the customer who owns the job and is deleted with the job (DJAI-157). `waveform.json` is a separate response. Nothing is offered as a download.
- **Size.** Beats and downbeats of a 2-min track are ≈ 4 kB; waveform detail ≈ 110 kB; lyrics words ≈ 30 kB.

## 3. Build plan: independent pull requests

Layout: new code goes in a new package **`src/djai/lean/analysis/`** (AGENTS.md: new product work lives in `lean/`). PR-1 creates the package, the assembler and **one stub module per feature**; every later PR edits **only its own file(s)**, so sessions do not collide. A PR may read existing modules (`grid`, `upgrade`, `setplan`, `structure`, `genre`, `lyrics`) but may edit them only where its row says so, and **no two PRs own the same existing file**. Each PR adds its own measurement note `docs/analysis/measurements/<name>.md` (not a shared scoreboard, which would conflict). Tests are ordinary unit tests plus CI (`lean-tests.yml`); measurement steps are separate from the gate and say what they cost.

Branch names follow `claude/analysis-<name>-<date>`. Models for helper agents per DJAI-300: Sonnet for code and tests, Haiku for mechanical edits, Opus only for judging audio or a paid-run campaign.

| PR | Name | Owns (edit) | Reads only | Depends on | Size |
|---|---|---|---|---|---|
| **1** | Schema, assembler, metadata | `analysis/__init__.py`, `analysis/record.py` (assembler), `analysis/schema.py`, `docs/analysis/analysis-record.schema.json`, `analysis/metadata.py`, stub files `beat_grid.py bpm_window.py key.py waveform_record.py sections.py genre_record.py lyrics_record.py explicit.py clean_edit.py`, `tests/test_analysis_record.py`, `cli.py` (one new `analysis` subcommand only) | all existing caches | none | M |
| **2** | Beat grid: mode, reason, tempo map, High Precision | `analysis/beat_grid.py`; edits to `grid.py`, `upgrade.py`, `downbeat.py` (only this PR) | `analyze.py` | 1 | M |
| **3** | BPM window and octave folding | `analysis/bpm_window.py`, `analysis/bpm_priors.json` | `genre_rules.json`, grid record | 1 (2 for real data) | M |
| **4** | Key: Camelot + traditional, ambiguity flag | `analysis/key.py`; edits to `setplan.estimate_key` only | `setplan.py` rest | 1 | M |
| **5** | Waveform record and endpoint payload | `analysis/waveform_record.py`; edits to `waveform.py` (only this PR) | `upgrade.py` output | 1 | S |
| **6** | Sections: unify phrases + structure, add drop/build/breakdown, lyric lines | `analysis/sections.py`; edits to `phrases.py`, `structure/*` (only this PR) | `lyrics.py`, ASR cache | 1 | L |
| **7** | Genre: evaluation set, calibrated rule layer | `analysis/genre_record.py`; edits to `genre.py`, `genre_rules.json`, `tagger.py` (only this PR) | rhythm features | 1 | L |
| **8** | Lyrics record + explicit detection + word lists | `analysis/lyrics_record.py`, `analysis/explicit.py`, `analysis/wordlists/{en,ar}.txt`, `analysis/wordlists/SOURCES.md`; edits to `lyrics.py` (only this PR) | ASR cache | 1 | L |
| **9** | Clean edit on the vocal stem + residual check | `analysis/clean_edit.py`, tests with synthetic audio | PR-8 span schema, `audio_io.py`, `stems_local.py` | 1, 8 | M |
| **10** | Customer API and view: record, waveform, clean flag | `web/routes/analysis.py` (new), `web/views.py`, `web/app.py` (route registration only) | the record | 1 (real data after 2–9) | M |
| **11** | Evaluation harness and labelled sets | `tools/analysis/*` (loaders, scorers), `docs/analysis/LABELS.md` | all | none | M |

PR-11 can start now: it builds the scorers every other measurement step uses (beat/downbeat F-measure, tempo octave accuracy Acc1/Acc2, key weighted score, section boundary F1, genre top-1, word error rate, explicit-word recall/precision). Each feature PR then runs its own scorer and records the result in its own measurement note.

### 3.1 Per PR: what is built, tests, measurement

> **Update 3 Dec (decision 7):** every measurement and acceptance step is automated (owner rule of 3 Dec: nothing depends on the owner verifying, listening or labelling). Where a step below still names owner labels, owner-marked songs or an owner listening step (PR-2 downbeats, PR-4 key, PR-6 sections, PR-7 genre set), read it as: public annotated sets chosen by the research session, plus label-free consistency checks. Results are then "agreement" or "score on other music", not accuracy on customer music. Set TBD.

**PR-1: schema, assembler, metadata.** Builds the record of section 2 from the existing work-folder caches (`analysis.json`, `structure.json`, `profile.json`, `waveform_v2.json`, `asr*.json`) with a stub per feature that returns `{"status":"not_run"}` until its PR lands. `metadata.build(path, tags, filename)` returns title/artist/`source` (tags, else cleaned filename, else unknown; `user` when the order form supplied it); one cleaner shared by `web/util` and `lyrics_ref.clean_title` (those two files are *not* edited here: the new function is used by new code, and the old ones are switched in PR-10 and PR-6 respectively). Tests: JSON Schema validation of records built from synthetic caches; missing-cache degradation; no paths or third-party lyrics in output; metadata cases (ID3 present, empty, filename "Artist - Title (Official Video).mp3", Arabic filename). *Measurement:* run the assembler over songs 01–40 and report how many fields are `not_run` and how many records validate (CPU, minutes, free).

**PR-2: beat grid.** (a) Output `mode`, `mode_reason`, `mode_evidence` from numbers `refine_grid` already computes (held-out drum spread constant vs curve) and a piecewise `tempo_map` from `tempo_bpm` (merge beats whose local tempo is within 0.5 BPM). (b) **High Precision on by default for the final analysis**: run Beat This `small0` inside `upgrade` (cache `beats_small0.json`, which `_load_alt` already reads) and feed the existing downbeat vote. (c) The **stability check** of section 3.3 stored in `beat_grid.stability`; the static grid is rebuilt by least-squares fit over all beats and re-checked, and falls back to `dynamic` if it fails. (d) A `precision="fast"|"high"` argument so the cost of each tier is measurable; the web path uses `high`. Tests: synthetic constant track → `static`; synthetic ramp and step tempo → `dynamic`, map breakpoints within one beat; `fast` and `high` give the same schema; existing `test_lean_grid.py`, `test_lean_downbeat.py` stay green. *Measurement (free CPU):* songs 01–40, `fast` vs `high`: wall time per song (the owner's "+90 % / +250 %" comparison, measured on our code), grid-to-drum-hit IQR (as `docs/ANALYSIS-UPGRADE.md`), and downbeat F-measure on public beat/downbeat annotated sets (set TBD) and agreement between Beat This `final0`, `small0` and the drum/kick vote on songs 01–40. Report agreement and accuracy separately. *Paid GPU:* none needed (Beat This is 8.6 s CPU for 3:54).

**PR-3: BPM window.** Implements the table, selection rule, fallback and correction record of section 3.3 (table in `analysis/bpm_priors.json`, versioned `bpm_windows/1`). Pure function `fold_to_window(bpm, lo, hi) -> (bpm, factor, reason)` plus `window_for(genre_family, hint)`. Default window 70–180 BPM for a general track (stated, to be tuned by PR-11 data), a family window from `bpm_priors.json` when genre confidence is above a floor, always recording `alternate`. Folding by ×2 or ÷2 changes the *reported* BPM and decimates or interpolates `beats[]` consistently (`downbeats` unchanged); the unfolded grid is kept for the mixer, which already handles half/double joins (`mix.tempo_frames`). Tests: 87 ↔ 174 fold both ways; value already in window unchanged; a window that excludes both octaves is refused with a reason; beats stay on the same drum hits after folding. *Measurement (free CPU):* tempo octave accuracy (Acc1 exact within 4 %, Acc2 allowing ×2, ÷2, ×3, ÷3) with and without the window on songs 01–40 (no owner-expected BPM: the references are the public annotated tempo sets chosen by the research session, plus the label-free check that the folded tempo agrees with the independent tempo from the drum-onset autocorrelation) if PR-11 finds one with a clear licence. Limit: our 40 songs hold few drum & bass or half-time cases; say so in the note.

**PR-4: key.** Wraps `setplan.estimate_key`, outputs `traditional` with a fixed spelling rule, `margin`, `runner_up`, `ambiguous` (runner-up is the relative key or a fifth neighbour within a fixed margin). Optionally a second method (e.g. S-KEY, MIT) used as a vote if it beats Krumhansl on the labelled set; **not added unless measured better**. Tests: synthetic chords in all 24 keys round-trip to the right Camelot code and traditional name; relative major/minor flagged ambiguous; silent input → `not_run`. *Measurement (free CPU):* weighted key score (MIREX: exact 1.0, fifth 0.5, relative 0.3, parallel 0.2) and exact Camelot match on a public annotated key set (set TBD, licence checked) and, on songs 01–40, agreement between the two stem-based estimates (OTHER+BASS vs full mix) if PR-11 clears one. Report on our songs separately from the public set.

**PR-5: waveform.** Record wrapper: levels, bytes, `file` pointer; a `detail` level choice per the owner decision (150/s or finer, e.g. 300/s). Edits `waveform.py` only to add that level and keep size under a stated cap. Tests: round-trip decode within quantisation error; size cap; column timing = duration × rate. *Measurement:* size and compute time for songs 01–40 (free CPU, seconds each). Automated acceptance: decoded columns match a reference computation from the samples within one quantisation step, and the payload stays under the size cap.

**PR-6: sections.** One `sections` list. Order of evidence: lyric repetition (ASR words; reference lines only in dev), else energy/novelty labels for instrumental material (`phrases.label_phrases` up/down, new `build`/`drop`/`breakdown` rules: a drop = bass + kick return after a ≥ 2-bar low-energy build, on a phrase boundary; stated heuristic), else `instrumental`. Every section carries `label_source`, `score`, `reason`; `lyric_lines` from the pseudo-lines already built in `structure/asr_lines.py`. Short tracks set `single_chorus_in_view`. Tests: existing `test_lean_structure*.py` and `test_lean_phrases.py` stay green; new synthetic builds/drops; a song with no vocals gets no chorus label. *Measurement (free CPU):* section boundary F-measure (±0.5 s and ±3 s) and label agreement vs published labels already cached for 30 songs (`section_ref.json`, DJAI-077) **and** on a public annotated structure set (set TBD) for boundaries, with `drop` checked on synthetic build/drop signals only (no labelled EDM drops, stated limit); ASR-only mode, because that is what production runs. Baseline to beat: chorus label 19 of 28 ASR-only.

**PR-7: genre.** Add `dnb` and `dubstep` families (rhythm templates for breakbeat 170ish and half-time 140) to `genre_rules.json`, and give each family the window of section 3.3. Use a public genre-labelled set (set TBD, licence checked) for tuning and a separate public set for the held-out test, then tune `genre_rules.json` weights on the tuning set and test on the held-out set untouched; songs 01–40 are used only for a label-free check (does the family agree with the tempo and rhythm template?). Report top-1 and top-3, per family, with the confusion table. Add sub-genre only for families that have ≥ 5 labelled songs. Tests: existing `test_lean_genre.py`; rule-table schema; deterministic ranking. *Measurement:* free CPU for rhythm + Cnn14 (CPU inference exists); baseline 13 of 40. A paid GPU is **not** needed for this. A larger audio-tagging model (not chosen) would be a separate decision with a licence check (`third_party/`). Do not show a genre to customers until held-out top-1 and top-3 are stated and the owner agrees the level.

**PR-8: lyrics record and explicit detection.** (a) Record words with ids, times, `p`, `lang`. (b) Matcher (English only; Arabic songs are always clean, decision 5): normalise and match **whole tokens** against the lists (no substring matching, so "Scunthorpe"-type errors do not occur), keep the matched `term_id` and a `severity`. Handle ASR splitting a word in two and word variants with a small edit distance only when the list entry is flagged "fuzzy". (c) Lists in `analysis/wordlists/`: see section 3.2; the English list follows the UAE radio standard (decision 4) once the research session defines it. Tests: matcher unit tests (English spelling variants, whole-word only, an Arabic song with an English word, language-vote edge cases); `SOURCES.md` licence check as a test (every list file has a source, licence and date). *Measurement:* explicit-word recall and precision of the matcher, and ASR word error rate on sung lyrics, **on public annotated lyric/transcription datasets and a label-free check** (set TBD from the research session; no owner labels, decision 7). Label-free check: run Whisper twice (two model sizes or two vocal-stem sources) and report how often a flagged word appears in one transcript and not the other (consistency, not accuracy). Free CPU; Whisper CPU is ≈ 178 s per 4-min song. Also report how often the language vote says Arabic while English listed words are present (decision 5 risk).

**PR-9: clean edit.** `clean_edit.render(vocal_stem, spans, method, pad_ms)` returns an edited vocal stem; `clean_mix(stems_without_vocal, clean_vocal)` re-sums with our own stems. Decided method (decision 3): **trim exactly the word**: the vocal stem is silenced between the word's own start and end, with fades of ≤ 5 ms to avoid clicks and **no extra pad**. The edit runs before rendering, on the version the customer chose (decision 2). `dip` stays out; `reverse` (the word played backwards over the same exact span) is used only as the single retry described below. Tests (synthetic): edited span level drops by the stated dB; audio outside span + fades is bit-identical; fades produce no click (max sample step); the sum with the other stems keeps length and alignment (reuse `analyze.align_stems`). *Measurement:* **residual check** = re-transcribe the cleaned vocal stem **and** the cleaned full mix with Whisper and count explicit words still recognised, on the 10 songs of PR-8. Pass bar to state first: 0 explicit words recognised in the cleaned vocal stem; in the cleaned mix report any left (stem bleed means a word can survive in drums/other, since stems are not perfect: scores 7.4–8.9 of 10, `HANDOVER.md`). Free CPU. Leakage is reported as the share of flagged words still recognised, per song. **Automated acceptance (no owner clips)**, all on the edited vocal stem and the edited mix, per song: (1) **recall**: re-transcribe and require that every listed word is gone (target 100 % on the vocal stem; mix reported separately); (2) **no collateral damage**: the words immediately before and after each cut (±3 words) are still transcribed, with the same text as in the unedited transcript (report the share kept; target ≥ 95 %); (3) **no clicks**: at every cut boundary the largest sample step is within the song's own 99.9th-percentile step, and spectral flux in the 10 ms around each boundary is within the song's own median + 4 MAD (provisional limits, tuned on synthetic and public audio); (4) **span lengths match the words**: each silenced span equals the word's `start_s`/`end_s` within 1 sample plus the fade, and the audio outside the spans and fades is bit-identical to the original. **Fallback and failure rule (coordinator, 3 Dec):** a song that fails (2) or (3) is retried **once** with the reversed word over the **same exact span** (the word's own start and end; no wider dip, no longer span), and the checks are run again. If that also fails, the track follows the existing failed-track rule: it is **not charged**, the customer is shown the reason, and the same track cannot be re-ordered. A track the customer ordered as clean is **never shipped as explicit**. These checks prove the listed words are gone and the cut is technically clean, not that it sounds good.

**PR-10: customer API and view.** Routes: `GET /api/jobs/{id}/tracks/{n}/analysis` (record), `.../waveform` (binary/compact JSON), per-track view fields (title, artist, bpm, grid mode, key Camelot + traditional, genre once allowed, section strip, explicit flag), same auth and `no_store` headers as the rest, stream-only, deleted with the job. Uses the PR-1 record; sections of the record that are `not_run` render as "not available". Tests: auth, other customer's job refused, no paths or lyrics from references in the payload, deletion removes the record. *Measurement:* API response size and latency on a 2-min track (free). Automated acceptance: an end-to-end test on a synthetic job fetches the record and waveform through the API, validates them against the schema and checks the page fields render without script errors (headless browser, free); `site-v3` is a separate static site and is not touched by this plan.

**PR-11: evaluation harness.** Loaders for **public annotated datasets and an industry study** (chosen by the research session; licence of each documented before use; nothing from customers; audio and datasets not in Git, addresses in `docs/SETUP.md`), **label-free consistency checks** (two independent methods agree: two beat trackers, tempo vs genre prior, key from two stems, ASR twice), scorers listed above, a runner that writes the measurement notes in one format (method, songs, metric, limits, "implemented/measured/automated acceptance" row). Documents the licence of any external set before it is used. Tests: scorers against hand-computed toy cases. No spend.

### 3.2 Explicit word lists (PR-8): sources and licences

| List | Source | Licence (to re-check at adoption: do not rely on this table) | Use |
|---|---|---|---|
| English seed | LDNOOBW "List of Dirty, Naughty, Obscene, and Otherwise Bad Words" (`en`) | CC-BY-4.0 as published in its repository; attribution file required | Seed only; reviewed and trimmed (it contains words that are not profanity for song lyrics) |
| ~~Arabic seed~~ | *Dropped: Arabic songs are always clean (decision 5).* | | |
| English, own curation | Our own list, defined from the UAE radio standard once the research session delivers it (decision 4) | Ours (committed as data) | The list that ships; versioned (`en-v1`), hash recorded in each record |
| Severity and context | Our own tags per term (`strong`/`mild`/`slur`), so a later "mild allowed" setting is possible | Ours | Only `strong` + `slur` cleaned by default; owner decides |

Why not a hosted moderation API: it would receive customer lyrics, which is not allowed. Why not an LLM to judge context: same rule unless it runs on our own machine; not needed for a token list. Limits to state in the note: lists are not exhaustive and change; ASR misspells or drops words, especially in singing; some words are explicit only in one dialect or as slurs in context; "clean" means "no listed word was found or remained", never "guaranteed clean".

### 3.3 Stable tempo for static grids, and per-genre BPM windows (owner, 3 Dec)

**Stability check.** Computed on the final grid for every track (fields in `beat_grid.stability`):

| Measure | Definition | Provisional limit for `static` |
|---|---|---|
| `beat_interval_cv_pct` | std ÷ mean of the detected inter-beat intervals, % (outliers beyond 3 MAD removed and counted) | ≤ 1.0 |
| `max_abs_residual_ms` | largest \|detected beat − fitted grid beat\| over matched beats | ≤ 20 |
| `drift_ms_per_min` | slope of the residuals against time (least squares), ms per minute | ≤ 3 |
| `end_to_end_drift_ms` | locked grid minus detected beats at the last matched beat, after the best constant offset | ≤ 10 |
| `drum_offset_range_ms` | max − min of the median grid-to-drum-hit offset over 8-bar windows | ≤ 15 |

Use: (1) **choose the mode**: all limits met and the constant fit is not worse than the curve on held-out drum hits ⇒ `static`, else `dynamic` with `mode_reason` naming the measure that failed; (2) **verify** the static result after locking: one BPM, `t0 + k·period` for every beat, then recompute the table; a failure turns the track `dynamic`. The BPM is fitted by least squares over all beats and stored to 3 decimals, because the error accumulates linearly: a 0.01 BPM error at 128 BPM drifts 120 s × 0.01 ÷ 128 ≈ 9 ms by the end of a 2-min track (arithmetic, not measured). Limits are **provisional**: today's rule is residual std < 25 ms (`grid.py:146`). PR-2 tunes them on songs 01–40 against drum-hit spread and checks that synthetic tracks (a click track with added jitter, a ramp, a step change) and public tracks with known live-drummer or steady tempo are called `dynamic` and `static` correctly. Heuristic gate, not proof of correctness.

**BPM window table** (`bpm_windows/1`, all values BPM *of the reported octave*; the other octave is stored in `bpm.alternate`):

| Family | Reported window | Other octave recorded as | Source |
|---|---|---|---|
| dnb (new family) | 160–180 | 80–90 | convention: 170ish full-time; **to be checked on labelled tracks** |
| dubstep (new) | 135–150 | 67–75 half-time feel | convention: 140; same caveat |
| trap | 130–170 | 65–85 half-time view | repo today 130–176 (`genre_rules.json`); **which view is primary is owner decision 13** |
| techno / edm / house | 125–150 / 120–155 / 118–132 | ×2, ÷2 | `genre_rules.json` |
| hip_hop / rnb / ballad | 70–110 / 60–110 / 55–90 | ×2 | `genre_rules.json` |
| pop, rock, metal, reggaeton, afrobeats, amapiano, arabic, latin | as in `genre_rules.json` | ×2, ÷2 | `genre_rules.json` |
| unknown or low-confidence genre | **70–180** default | ×2, ÷2 | stated here; tuned by PR-11 data |

The numbers outside the dnb/dubstep/trap rows are the existing hand-set family ranges; none was validated on labelled tempo, and the three owner-named rows are DJ convention, not measurement. PR-3 reports octave accuracy per row.

**How genre picks the window.** Genre is right on 13 of 40 songs at best, so it is a *prior with a gate*, not an authority: use the family window only when (a) the genre margin (best minus second family score) ≥ 0.15 (provisional) and (b) the detected tempo or its half or double lies inside the window. Otherwise use the default 70–180 and add the family only as a hint to the tie-break below. A rhythm template that names half-time (`half_time_trap`: snare on beat 3) counts as evidence for the half-time view even when genre is unknown.

**Correction and record.** Candidates are the detected tempo, ×2 and ÷2. Exactly one inside the window ⇒ take it. More than one ⇒ prefer the candidate that matches the rhythm template (kick/snare spacing) and the family prior; if still tied keep the detected value and set `octave_ambiguous: true` (the customer-facing BPM then shows the detected value, and `alternate` the other). None inside ⇒ keep the detected value and flag `window_excluded`. Every change writes `bpm.correction {factor, from_value, reason}`. A factor of 2 inserts a beat at the midpoint of each beat interval (interpolated along the tempo map for dynamic grids); a factor of 0.5 keeps every second beat. **Bar boundaries never move**: `downbeats` are unchanged, `beats_per_bar` is multiplied by the factor (4 → 8 or 2), and the unfolded grid stays in the record for the mixer, which already blends half/double pairs (`mix.tempo_frames`).

## 4. Owner decisions

Answered on 3 Dec: see "Decided 3 Dec" above (items 1–3, 6, 7, 8-style choices below superseded where it says so). Still open: 8 (fingerprinting: not decided, recommendation stands), 9, 12, 13, 14, and the UAE radio definition (decision 4).

Plain words; each has a recommendation.

1. **High Precision and BPM Range: customer-visible or not?** They read like DJ-software switches. Mix has no options. *Recommend:* engine-internal for all products. High Precision is always on (its cost is small: about 13 % more analysis time by our own numbers, not 90 % or 250 %). The BPM window is chosen from the genre when the engine is sure, else a wide default (70–180), and the other octave is always recorded. If you ever want a customer to set a window, it belongs on Intros and Stems pages first, not Mix. **DECIDED: yes, engine-internal.**
2. **Clean version: which products?** Needs the engine PRs 8–9 first. *Recommend:* **Stems** (a clean vocal stem is the simplest case: only that stem is edited) and **Intros** first. **Mix** would need one yes/no box on the order, which breaks "Mix has no options". Your call: no clean Mix, or one box. **DECIDED: all products; customer picks clean or explicit before generation.**
3. **Clean method.** *Recommend* the vocal-stem dip (hides the word, keeps the song flowing, uses only our own stems). Mute and reverse are not in the first version. Acceptance is the automated checks of PR-9, not listening. **DECIDED: trim exactly the word.**
4. **What counts as explicit?** One list for strong words and slurs, or also milder words? *Recommend:* strong + slurs only for the first version; mild words listed but not cleaned. **DECIDED: UAE radio standards; research pending.**
5. **Arabic word list.** (Was: who reviews it.) **DECIDED: Arabic songs always clean; no Arabic list.**
6. **Say "clean" or "cleaned"?** We can only promise "no listed word remained", measured by transcribing the result again with the same ASR. *Recommend* the wording "edited to remove listed explicit words", not "guaranteed clean".
7. **Reference lyrics from LRCLIB.** It sends title and artist (no audio, no lyrics) to a third-party service. *Recommend:* off in production (it already is), kept for development only. This costs quality: 19 of 28 chorus labels right from ASR alone vs 91 % with reference lyrics.
8. **Fingerprinting for song names.** Name lookup by audio fingerprint needs an outside service that receives audio-derived data. *Recommend:* no. Title and artist come from the file's tags, else the file name, else what the customer typed. The record says which.
9. **Waveform "high resolution".** Today's detail level is 150 columns per second (6.7 ms), three colour bands. *Recommend:* keep that and add one finer level (300 per second) only if the app shows it zoomed in; costs about 220 kB more per 4 minutes. Do you want it?
10. **Genre label to customers.** Today's genre is right on 13 of 40 songs at best. *Recommend:* do **not** show genre to customers until PR-7 reaches a level you accept (say, top-1 ≥ 70 % and top-3 ≥ 90 % on songs the engine has not been tuned on); use it inside the engine only. **DECIDED: genre is shown to customers (see Decided 3 Dec, 6).**
11. **Labels from you.** *Superseded: no owner labels and no owner verification (decision 7; owner rule of 3 Dec).* Without labels every number stays "agreement" or a score on other music, not accuracy on customer music.
12. **Paid GPU.** Nothing in this plan needs one. Whisper on a RunPod A5000 would cost about US$0.01 per audio hour (method: 8.6 s for a 3:54 song from `docs/GPU-TEST.md`, at the ≈ US$0.27/hour implied by the stems run's US$0.10 per audio hour; ignores pod start-up and model download). CPU on your PC is enough for the 10-song steps (≈ 30 min). Say yes only if you want it faster.
13. **Trap and dubstep: which tempo do customers see?** Trap at 140 (fast view, 130–170) or 70 (half-time view)? Dubstep at 140 or 70? *Recommend:* the faster view, matching DJ software and the mixer's frame, with the half-time value always shown as the alternate.
14. **Static strictness.** A track that is almost steady (a drummer a little loose) is called `dynamic` and keeps its small tempo changes; a stricter limit forces more tracks to be static, and some then drift off the drums. *Recommend:* the limits in 3.3, tuned on your songs, with your ear deciding on the 5 borderline tracks.

## 5. Order of work and risks

Start together: **PR-1** and **PR-11**. As soon as PR-1 merges: PRs 2, 4, 5, 8 in parallel (no shared files), then 3 (needs 2's real grid), 6 and 7 (the two L items; start the genre labelling now), 9 (needs 8), and 10 last.

| Risk | What we do |
|---|---|
| No labelled ground truth (decision 7) | Numbers are reported as agreement between independent methods or as scores on public sets of other music, never as accuracy on customer music. |
| ASR drops or misspells explicit words, so the clean edit misses them | Residual check by re-transcription; wording in decision 6; no Arabic list (decision 5). |
| Stems leak the vocal into other stems | The clean-mix residual check measures it; if words survive, clean Mix is not offered (decision 2). |
| Genre stays below the bar | The BPM window falls back to the wide default; sections do not depend on genre. |
| 2-min tracks hold one chorus | `single_chorus_in_view` flag; labels carry `label_source` and `score_kind: "heuristic"`. |
| Licences of model weights or lists | `SOURCES.md` per list and `third_party/` notices per model; madmom is not shipped; Whisper, Beat This, Cnn14 already run locally. |

What this spec does **not** establish: that any analysis feature is accurate on customer music, that any of it is acceptable to listen to, or that the explicit lists are complete. Those are limited to what the automated measurement steps above can show.
