# Musical map v0.2.0

Version 0.2.0 retains the base fields below and adds:

- `evidence`: checked adapter contract 1.0.0 records with capability, method, implementation version, source hash, timeline origin, duration, sample rate, uncertainty semantics, configuration and optional checkpoint hash.
- `processing`: configuration and implementation fingerprint, cache-hit state, elapsed time, sampled peak process RSS (excluding decoder children). On cache hits, original analysis duration is retained separately.
- `technical.loudness`: EBU R128 integrated LUFS, loudness range LU and oversampled true peak dBFS; null for unavailable values, with method, rounding and limitations.
- When explicitly selected, neural rhythm adds `downbeats_seconds`, `local_tempo`, checkpoint hash and uncalibrated model semantics. `analysis.rhythm_baseline` preserves the separate baseline output. No meter or groove labels are implied.

Runtime validation rejects invalid source identity, nonfinite numbers and unordered/out-of-range event timestamps. This is a shared-invariant validator, not a complete JSON Schema for every nested feature field.

The JSON report is UTF-8 with finite numbers only. Timestamps use seconds from the start of the decoded recording. Original files remain unchanged. Each analysis stores its source SHA-256 and engine/library versions.

| Object | Fields and meaning |
|---|---|
| `engine` | Engine name/version; separate from `schema_version` |
| `source` | Local name/path, SHA-256, decoded duration, native sample rate and channel count |
| `technical` | Native decoded sample peak and RMS dBFS, fraction with absolute value >=0.999, stereo uncentered correlation when applicable, silence intervals, min/max waveform envelope |
| `analysis.rhythm` | Estimated global BPM or null, beat hypotheses, arithmetic half/double alternatives, onset periodicity score and limits |
| `analysis.timbre` | Timestamped frame measurements; average chroma energy in C-first 12-tone equal-tempered bins |
| `analysis.structure` | Acoustic change candidates with relative strength; no functional labels |
| `capabilities` | Per-capability status and explanation, including explicit unsupported analyses |
| `warnings` | Source/processing conditions relevant to interpreting this report |
| `processing` | Elapsed analysis time, analysis sample rate, numerical-library versions, network-use policy and validation scope |

## Semantics

- A null tempo means no accepted pulse estimate. Never replace it with 120 BPM.
- `periodicity_score` is normalized autocorrelation evidence. It is not a calibrated probability.
- `boundary_candidates[].strength` is normalized within a recording, not a cross-recording confidence scale.
- Baseline beats are not asserted downbeats. Optional neural rhythm keeps downbeat candidates separately. Global tempo does not describe live drift or tempo changes.
- Source peak/RMS use native-rate channels. Timbre/rhythm use a mono 22.05 kHz copy; anti-phase stereo may lose information in that copy.
- The waveform envelope uses extrema across all channels and bounded bins; it is a visual overview, not a replacement recording.
- Silence uses 100 ms RMS windows below -60 dBFS for approximately 500 ms minimum. Technical level floor is -160 dBFS; timbre RMS floor is -120 dBFS.
- `network_used: false` describes the local analysis implementation; it is not a system-wide network traffic monitor.
- Twelve chroma bins do not support a conclusion about key, chords, tuning system or maqam.
- Selected optional branches can include derived stem records, lyric candidates and sound evidence. Genre and performance decisions are not source observations.

Future model adapters must add model/checkpoint/configuration provenance and explicitly state uncertainty semantics. Preserve alternatives and failure/abstention rather than silently substituting defaults. Changes to meanings or units require a schema version update.

## Implemented additive analysis branches (builds 03–04)

Schema version remains `0.2.0`; the current engine release is `0.7.0` and the build record is separate. Optional fields can be absent in older reports or when a branch is not selected. Missing analysis is not evidence of musical absence.

| Branch | Implemented content and limits |
|---|---|
| `analysis.sound_evidence` | Original-audio two-second intervals, raw vocal/instrument scores, tentative content labels, sound-class evidence and instrument candidates; uncalibrated and vocabulary-limited |
| `analysis.lyrics` | Matching-source worker result: original-script candidate text, window language hypotheses, segment/word timing, silence/unknown states, model provenance and resources; singing and code-switch accuracy unverified |
| `analysis.sources` | Matching-source separation record, aligned drums/bass/other/vocals float WAV paths and hashes, sample counts, reconstruction residual and worker resources; leakage is possible |
| `analysis.pitch` | Optional YIN frames with `time_seconds`, `frequency_hz`, `cents_from_a440`; monophonic assumption, 65–1000 Hz search, silence gate, no calibrated score |
| `analysis.harmony` | Two-second major/minor triad candidates with status, nullable label and three alternatives containing raw cosine similarity; no key, inversion, extended chord or maqam inference |
| `analysis.structure.repetition` | Up to 20 eight-second pairs with first/second start, duration and raw similarity; fixed-speed chroma evidence, without section function or chorus occurrence labels |

Derived workers must match the source hash and duration before attachment. Timestamps refer to the original decoded timeline; stem sample alignment is recorded separately. Separation provenance distinguishes default HDemucs from optional HTDemucs; matching stem names do not make model/preprocessing outputs interchangeable. Language tokens denote model vocabulary coverage, not guaranteed quality. Silence/low vocal evidence must not become fabricated lyrics. Empty or low instrument scores do not prove absence.

## Optional semantic structure branch (build 05)

`analysis.semantic_structure` attaches a complete matching-source `structure.json` result while retaining separate acoustic repetition/change evidence. Input limits are 2–1200 seconds within resource guards. Inference uses one window when the features fit the configured context, otherwise windows no longer than 150 seconds with 40% overlap. `maximum_window_seconds` records the requested context (30–180 seconds, default 180), and `inference_windows` records actual start/end feature frames. Overlap/add blends probability arrays on the original timeline without padding or time shifting; full feature/output arrays still scale with recording length. Model provenance distinguishes default fold 0 from the optional eight-fold ensemble. `pipeline_elapsed_seconds` includes orchestration, and `separation_resources` is null when existing stems are reused; worker resources describe the semantic stage. Fields include `segments`, `vocabulary`, `capability_status`, `abstention_reason`, `activation_fps`, `activations_path`, model/separation provenance, decision policy, implementation fingerprint and worker resources.

Each segment records `start_seconds`, `end_seconds`, nullable `candidate_label`, `raw_label`, three `{label, score}` alternatives, candidate/uncertain `status` and nullable `candidate_occurrence_number`. Consecutive equal accepted labels share an occurrence number. A mean top score of at least 0.5 and margin of at least 0.15 are development guards; they are not calibrated accuracy. The `start`/`end` vocabulary labels are not accepted functional candidates. All-zero quantized features produce unavailable capability with an abstention reason.

`activations.npz` preserves `functions` (class softmax scores over frames) and `boundaries` (section sigmoid activation over frames). These arrays are evidence, not independent annotations. The report includes an adapter record with checkpoint identity and uncalibrated-model semantics. Functional labels and occurrence numbers must not be treated as verified customer instruction anchors. Long-track mechanics are implemented; broad accuracy and equivalence to full-context inference remain unverified.

## Separate build 04 performance objects

`compare-passages` returns a provisional pairwise record: source identities and requested intervals; local median beat interval and relative median absolute deviation; mean low-band share and RMS; maximum available vocal score; harmonic candidates; proposed second-deck tempo multiplier; level difference and explicit limitations. It provides no combined artistic score. Empty harmonic overlap does not establish incompatibility.

`transition` writes `performance.json` with running/failed/complete status, explicit cue/duration/tempo/overlap configuration, prepared deck mappings, renderer parameters, output hash, implementation fingerprint and output loudness. Each deck records source-time cue/duration, tempo multiplier, canonical rate/frame count and any decoder/stretch tail padding or trimming. The renderer records overlap frames and second-deck start frame. Output duration equals the prepared deck frame totals minus overlap frames. Sample headroom is distinct from measured oversampled true peak.

`pulse-transition` augments this performance record with `candidate_plan`, detected-pulse residual/guard evidence, `candidate_search` and `passage_comparison`. The bounded search covers at most 12 anchors per track, ranking accepted plans by minimum detected-pulse residual and then minimum absolute log tempo multiplier. `candidate_search` retains accepted count, rejection reasons, selection semantics and up to three alternative plans. Successful rendering is labeled `rendered_unvalidated_candidate`. A timing guard is not an artistic-quality score, and candidate pulses are not verified phrase boundaries.

The low-level duration allocator returns `passage_frames`, `start_frames`, `overlap_frames`, `target_frames`, `actual_frames` and scope. Inputs are integer frame bounds for already selected passages. It preserves supplied minimum lengths and prevents three-way overlap; it does not identify protected musical content by itself. `render-set-plan` consumes a manifest with positive `duration_seconds` and `overlap_seconds`, plus 2–20 ordered `tracks`. Each item supplies `path`, optional `start_seconds` (default 0), `available_seconds` and `minimum_seconds`. Source availability rounds down to frames; minima round up; requested total/overlap round to the nearest 44.1 kHz frame. Targets are capped at 1,200 seconds.

The new set folder holds `mix.wav` and `status.json`. Status records source hashes, preparation mappings, allocation, completed-track count and per-pass rendering parameters/gains, followed by final frame count, measured duration and output hash on success. Intermediate audio is temporary. Failed jobs record the error and remove a published final WAV. Order and minimum durations are explicit constraints, not inferred phrase protection. Cumulative prefix gain records repeated pairwise attenuation; the incoming tracks do not all share that same lifetime attenuation.

## Remaining roadmap extension map

The build-step authority is revision 2 of PLAN.md. The table retains the complete target scope. Some subsets now exist as described above; the full branches and their evaluation gates remain unfinished. Proposed names are not promises that every nested field exists.

| Future branch | Intended content | Step |
|---|---|---|
| technical quality / processing | Robust decode, channels, true peak/loudness, diagnostics, chunk timing and resource provenance | B02 |
| rhythm / groove | Downbeats, bars, local tempo, meter, accents, swing and alternate pulses | B03 |
| vocals / content type / sources | Voice and accompaniment intervals, passage distribution, aligned derived stems | B04 |
| languages / lyrics | Original-script text, language switches, alignment granularity, per-task support and uncertainty | B05 |
| instruments | Simultaneous identities, taxonomy/family fallback and activity | B06 |
| melody / bass / harmony / tuning | Pitch contours, temporal relationships and supported tonal representations | B07 |
| structure / motifs / hooks | Hierarchy, recurrence, section function and occurrence numbers, pickups | B08 |
| notes / expression | Pitch/onset/offset/voice hypotheses, articulation, accents, vibrato, bends and ornamentation | B09 |
| roles / development / semantics / style | Arrangement roles, motif development, lyrical themes and evidence-linked cultural interpretations | B10 |
| energy / expectation / production / events | Measurements versus perceptions, production traits, tails, fills, gaps and editable-region candidates | B11 |
| evidence / coverage | Cross-branch consistency, calibrated uncertainty where possible, unsupported conditions and evaluation provenance | B12 |

Pairwise comparisons (B13), performance-control plans/renders (B14), candidate evaluation records (B15), and set/export manifests (B16) are separate objects referencing source identities. Prototype performance records do not yet have a stable independent schema version; that remains required before a stable external interface. They must not be inserted into the source observations as though a planner's choice were an acoustic fact. Track original, resampled, stem, warped and rendered timelines with explicit mappings.

## Separate pitch experiment and timing utility (build 06)

`pitch-track` produces worker `pitch.json` with complete job status, capability status, source/canonical hashes, canonical frame count, duration, method/configuration, implementation fingerprint and resources. pYIN frames contain `time_seconds`, nullable `frequency_hz`, `pitched_candidate` and uncalibrated `periodicity_score`; `windows` records core/context boundaries. YIN retains its frequency/cents candidate rows and declared sparse emitted-hop configuration. These standalone results are not automatically attached to `analysis.pitch`.

Reference evaluation separates monophonic, polyphonic, no-annotated-note and unknown states. The `pitched_fraction_outside_annotated_notes` field is a note-absence diagnostic, not a verified false-positive rate. Common-range and native-range scores are retained separately with matching tolerances and annotation issues.

`analysis.attacks` now holds acoustic attack candidates, spectral-flux/prominence values, hop resolution and threshold provenance. `analysis.timing` holds attack phase within the selected estimated beat intervals, signed/median subdivision residuals, a restricted two-attack observation, outside-reference count and `beat_reference`. Selecting BeatThis recomputes this branch using its beat sequence. These observations must not be presented as inferred meter or intended groove. Quiet-frame, finite-value and minimum-separation checks do not calibrate musical accuracy.

## Integrated optional notes and worker status (build 07)

`analysis.pitch_tracking` can now contain the attached detailed pYIN worker result. `analysis.polyphonic_notes` contains matching-source note events, configuration/model identity, canonical identity, inference windows, activation-frame count, interval adjustments and resources. `note_events` include time intervals, pitch/frequency, amplitude and bend candidates. `activations.npz` retains note/onset/contour arrays with explicit frame indices/timestamps and a recorded artifact hash. Upstream timing correction is retained rather than replaced with an assumed constant timestamp mapping.

`processing.optional_branches` records each requested branch's status, elapsed time and any error. `processing.status` is partial when a requested branch fails; CLI returns 2 while preserving valid branches. Attachment checks source identity/duration before publication. A changed final playback source also marks the report partial and suppresses playback rather than presenting different audio against stored measurements. Reused lyric sound evidence is identified by `vocal_stage_reused` and retains original worker resources.

Timing pilot records retain source/prediction hashes, per-method event scores, protocol tolerances, training overlap and macro summaries. Undefined baseline downbeat F1 denotes an unsupported output, not zero accuracy. Template-grid matches and matched-only timing errors are not equivalent to independently annotated beat feel.

## Measured source activity (build 08)

`analysis.source_activity` contains complete job status, measured capability status, source identity/duration, separation model/configuration/manifest identity, implementation fingerprint and measurement configuration. `windows` contain `start_seconds`, `end_seconds`, `frames` and a `stems` mapping for drums/bass/other/vocals. Each stem row has linear `rms`, `sample_peak`, nullable `rms_dbfs` and nullable `sum_stem_energy_fraction`. Quarter-second windows use 11,025 samples; the final window preserves its actual length. Stereo energy uses both channels without downmixing.

Fractions describe separately measured stem energies, not contributions to original mixture power. All-zero windows have null fractions; exact-zero RMS has null dBFS. Formal source-activity adapter evidence is measured with checkpoint/configuration provenance. Additional sound/pitch/note adapters retain their own uncertainty semantics; adding provenance does not calibrate their predictions.

## Estimated bass-stem pitch (build 09)

The optional bass-pitch result carries original `source_sha256` and `duration_seconds`, with separate `derived_pitch` worker evidence, `stem_path`, `separation_path`, `separation_model_sha256`, configuration and implementation fingerprint. The configuration retains `stem_sha256`, the low-bass profile, separation-manifest hash and underlying pitch implementation/configuration. Frames stay on the original aligned timeline and are validated before publication. Capability status remains estimated.

The low-bass profile uses 30–600 Hz and 4,096-sample frames; it does not change the general pYIN range. Output source identity refers to the recording, while the nested worker source identity refers to its derived stem. Those identities must not be conflated. Model stem names do not establish musical roles or instrument presence.

## Sound taxonomy correction (build 09)

Sound evidence now records policy `development-2-disjoint-taxonomy`, with 44 voice classes and 79 instrument classes. Choir is excluded from the instrument set because it also belongs to voice evidence; vocal music is included in the voice group. Thresholds remain development guards and are unchanged. Retained raw class scores permit taxonomy-only replay, which is distinct from model inference. Uncertain or low vocal scores do not establish instrumental content, including on the known-positive VocalSet cases.


## Periodic pitch modulation and sound-model selection (build 10)

The schema remains 0.2.0. Detailed pitch results include additive `modulation`; bass-pitch results retain that observation alongside `derived_pitch` with the original aligned timeline. A modulation object contains `status`, `events`, `eligible_windows`, `configuration`, `score_kind`, `method` and `limitations`. Status is estimated when any window was eligible, otherwise unavailable. An empty event list is not a performer-expression absence label.

Each event includes `start_seconds`, `end_seconds`, `rate_hz`, `sinusoidal_peak_to_peak_cents`, `band_spectral_energy_fraction` and `rate_resolution_hz`. End time is the final included pitch sample, not a fabricated full-window endpoint. Windows overlap; events are observations rather than distinct ornament identities. Scores are uncalibrated heuristics. Configuration records time/rate/extent, continuity and jump guards, including numeric tolerances.

Explicit Cnn14 selection retains model/checkpoint and implementation provenance with the same AudioSet label identities and existing 44-voice/79-instrument disjoint grouping. A classifier choice does not change those classes or make a raw score calibrated. Checkpoint CC BY 4.0 terms and pinned architecture MIT terms remain separately recorded.


Modulation parameters describe the estimated pitch trajectory. The controlled build 10 worker recovered a 5 Hz input rate but underestimated its known 80-cent extent by approximately 10–11 cents; event values must not be presented as error-free source-expression measurements. Direct vocal workers also check original source identity before and after processing.


Build 10 was verified with 321 passing tests in 44.68 seconds, exit 0 (`.runtime/verification/build10-tests.txt`). The subsequent metadata-only release update installed engine 0.8.0 and verified CLI version output. The musical-map schema remains 0.2.0; these verification results do not establish complete musical interpretation or autonomous DJ quality.

## Loop-region observations (additive)

`analysis.loop_regions` contains source SHA-256, duration, canonical44100Hz frame count, method/configuration/fingerprint, eligible proposal count and at most64 candidates. Each candidate preserves exact `start_frame` inclusive and `end_frame` exclusive, derived seconds, pulse indexes/count, separate `seam`, `boundary`, `pulse_wrap`, `low_information` and `crossings` objects. These are measurements over estimated cuts, not an artistic score.

`crossings.notes` and `.words` carry per-boundary `start_status`/`end_status`, nullable counts and bounded event indexes. Unknown timing coverage cannot assert zero. The digest binds consumed beat data, note intervals, wordtext/timing/coverage and branch provenance; unused note bends/activations/worker-resource arrays are excluded. Changing consumed inputs invalidates prior loop evidence and requires recomputation. Persisted validation checks exact samples, source duration, bounded controls, metric consistency and digest equality to the current report inputs.

A separate transition performance record may now contain `configuration.outgoing_filter` and `effects`: exact effect span/insertionframes, source/output hashes, cutoff/filter policies, DOUBLE output subtype and implementation fingerprint. The output deck preserves duration. This explicit filter control is not an automatic musical decision.

## Build 12 additive observations

`analysis.pulse_cycles` binds selected beat/downbeat timestamps, duration and consumed provenance. It records interval statistics, nearest matched/unmatched downbeat anchors, pulse counts between consecutive matched anchors and half/reference/double pulse-rate alternatives. Ties do not establish a dominant count. These are measurements relative to estimates, not time signatures. Deterministic recomputation validates saved evidence.

Detailed `analysis.pitch_tracking` and `analysis.bass_pitch` may contain `pitch_distribution`, with the bass branch also preserving it inside `derived_pitch`. Policy `pitch-distribution-1` retains 1200-cent circular bins relative to 440 Hz, duration support, nullable pitched fractions, explicit unknown support and a digest of consumed frame/configuration inputs. Ten-cent default bins use linear circular interpolation. Frames have at most one-hop support, clipped at adjacent midpoints and source boundaries. Periodicity scores do not weight confidence. The distribution does not assert a tuning system, scale or maqam, and inherits trajectory errors. Validator recomputation rejects stale evidence.

## Build 13 diagnostic artifacts

Lyric windows retain accepted `segments` separately from bounded `decoder_segments` and `rejected_segments`. Each diagnostic segment records original length, truncation, raw finite scores/timing, invalid metadata fields and rejection reasons. Caps are 128 diagnostic segments per window and 8192 text characters per diagnostic segment; total counts and omission flags remain explicit. Invalid numeric metadata is null, never JSON NaN. Diagnostic candidates must not be displayed or consumed as accepted transcription.

Small-INT8 attempted windows additionally retain `internal_skip_events`: a bounded event list, total count and truncation flag captured from the upstream decoder's exact no-speech-skip log message. Each event has the outer window bounds, actual no-speech score/threshold and invalid-number flag. Zero events means no matching event was captured for that invocation; it does not prove intelligible vocals or correct text.

Standalone instrument-profile artifacts retain model/profile/source identities and mapped per-window scores, cutoffs and decisions. Partial windows return unknown decisions. Standalone audio–text similarity artifacts retain the exact ten-second excerpt identity, model manifest, normalized embeddings, fixed prompt order, raw cosine values and ranks. Neither artifact asserts calibrated probabilities or expands the integrated schema's verified musical capabilities.

## Build 14 candidate and deck evidence

Search records now include `cut_boundaries.first` and `.second`. Each binds source identity, consumed-analysis digest, query digest and implementation fingerprint. Its named `cuts` use original-source seconds and have separate note/word status, nullable count, bounded event indices and omitted count. Unknown coverage is distinct from zero observed intersections. Incoming source exit uses source duration before tempo transformation. These fields do not assert phrase boundaries, verified absence or an automatic cut decision.

Candidate comparison retains aligned `input_candidate_ids` plus canonically ordered dimension records and a comparison digest. Complete non-dominated IDs and IDs with insufficient selected evidence are separate. Search and rendered-alternative artifacts retain the actual selected identities; no artistic quality score is implied by Pareto membership.

Prepared decks add `decode_recovery`, with attempt count, initial/retry raw frames and errors, native zero-padding count, fixed guard and method. A successful retry still publishes the original target length. Normal accepted decodes record one attempt and no padding. Failure messages preserve counts when the duration guard rejects publication.

Technical WAV audits bind the output hash and consumed performance declarations. `status=complete` means inspection finished; `contract_status=consistent|errors` and `measurement_validity` determine whether declared dimensions and observed source stability hold. Peak/full-scale counts and boundary differences are measurements, not calibrated artifact labels, true-peak measurements or musical validation.


## Planned-overlap word activity

Pulse search records add `word_activity_comparison`. Incoming word and accepted-segment timing is transformed by the exact planned constant tempo; outgoing timing uses the actual overlap region. Union durations prevent duplicate words from double counting. The record separates reported activity, accepted word-timing coverage, and unknown coverage. Zero reported activity does not establish silence. Candidate summaries omit interval arrays explicitly while retaining complete aggregate counts/durations and consumed-input/transform identities. See [WORD-OVERLAP.md](WORD-OVERLAP.md). Existing music-map schema and rendering waveforms are unchanged.

## Standalone dedicated voice activity

The experimental `voice-activity` command writes `voice-activity.json` with `evidence_kind=dedicated_voice_activity`. It binds source SHA-256, probed source duration, canonical path/hash/sample count/rate/channels/duration, exact model manifest, configuration, timings and implementation fingerprint. The parent controller adds result path and measured worker resources. Explicit `analyze --voice-activity` attaches the validated artifact under `analysis.dedicated_voice_activity`, retaining a compact `whole_source_query` and formal adapter evidence. The engine API also accepts `voice_activity=True`; the default is false. This optional branch preserves map schema 0.2.0 and does not appear merely because a detector is installed.

`raw_logits`, `raw_scores`, `author_smoothed_scores` and `frame_centers_seconds` each contain `frame_count=1+floor(canonical.frames/315)` values, bounded to 84,001. Canonical rate is 22,050 Hz; center k is k/70 seconds. The last center may equal the end of the source. `raw_max`, `smoothed_max` and `author_threshold_pass_frames` summarize emitted scores, including the terminal center. Passing-frame count is not vocal duration or detection accuracy.

Configuration records 16 output frames per chunk, 115 spectrum frames of model context, 57 spectrum border frames, the 56-frame upper median with 28 left/27 right replicated score values, strict diagnostic threshold >0.51 and `silence_shortcut=false`. Internal chunk edges use the real recording context. This policy differs from the general sound classifier and does not change the production lyric gate. No score declares a recording instrumental or establishes absence of human voice. See [streaming contract](VOICE-ACTIVITY-STREAMING.md) and [integration limits](VOICE-ACTIVITY-INTEGRATION.md).

Attachment validates the complete source identity, exact header duration, canonical duration tolerance, frame clock, logit/sigmoid/smoothing arithmetic and declared summaries. Replacing the branch replaces its dedicated capability and formal evidence; it does not replace PANN sound evidence or lyrics. An optional worker failure leaves the base map available with a partial processing status. The engine caches its base analysis separately and retries an explicitly requested optional stage even on a base cache hit.
