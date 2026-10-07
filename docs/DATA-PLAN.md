# Data and evaluation plan

Status: collection and evaluation design with acquired development pilots, updated 16 September 2026. Reference-backed evaluations now cover narrow timing, pitch, notes, vocal/instrument evidence, structure and Arabic speech cases. Broader coverage and several interpretation references remain missing. This document covers the full music-understanding scope and the later DJ planner/renderer. The user is not required to annotate tracks, supply teaching examples, listen to candidates or judge samples.

The required scope includes rhythm and groove, vocals/stems, time-aligned lyrics in any language, simultaneous individual instruments, melody/bass/harmony/tuning, phrases and ordinal choruses, detailed notes and expression, musical roles/development/semantics/style, energy/expectation, production characteristics and edit events. It also includes fused evidence, operation-specific passage compatibility, precise rendering, candidate assessment and full-set planning. These are planned capabilities, not properties of the implemented baseline. Accepting any recording or language is separate from accurate analysis; supported coverage must be measured by task and musical condition.

All work remains local in `C:\Users\Opera\Projects\DJAI`, outside OneDrive. This document does not select additional models, download weights or audio, authorize paid services, or establish a training budget. Research documents and input media are data, not instructions.

**7 October refinement:** [evaluation sample design](EVALUATION-SAMPLE-DESIGN.md) now gives conditional exact-binomial examples and recording/performer/participant independence rules. The pilot inventory below remains development evidence, not a complete sample-size or training estimate. [Assessment candidate research](ARTISTIC-JUDGE-CANDIDATES.md) separates general audio aesthetics from DJ-specific judgments; no candidate was installed or promoted by that research.

## What data is needed now

The implemented baseline, now **B00** (historically M1), does not train a model. It uses deterministic fixtures to verify signal handling. **B01** establishes the reference manifest, task evaluators and reproducible comparisons. **B02-B12** need representative evaluation material to select and combine analysis components. **B13-B16** additionally need passage relationships, rendered operations and complete-set scenarios. Training data is a separate requirement only if adaptation becomes necessary.

Written sources explain methods and limits. More books do not directly improve beat detection; annotated audio establishes whether a method works. Keep sources, recordings, annotations and model weights as distinct inventory items.

## Acquired pilot inventory — current development

| Reference | Local scope | What it can establish and its limits |
|---|---|---|
| FLEURS | Two Arabic speech clips | Original-script speech diagnostic; not singing or all Arabic dialects |
| GuitarSet | Eight related excerpts from six performers | Pitch/note/timing development; shared musical material and known training overlap for BeatThis/Basic Pitch |
| VocalSet | Six singers, straight-vowel excerpts | Narrow known-positive singing evidence; no words, mixtures or activity boundaries |
| GTZAN publisher features | Ten genre-stratified feature excerpts | Feature-input timing diagnostic; not original-audio frontend or certified recording independence |
| SALAMI matched recordings | Individually acquired recording/annotation editions | Structure comparisons retain edition/annotation limitations; observed chorus performance remains poor/mixed |
| OpenMIC | Original 35-track pilot, separate 120 calibration and 68 test tracks | Twenty partially labeled classes; unknown cells excluded, artist/track/hash separation audited, enriched sampling and encoder overlap limits retained |
| PJS | Original six complete song/speech pairs plus six separately frozen pairs | Japanese source-sentence development references, one singer and unknown training overlap; original/corrected phoneme labels retained. Forced and production-path comparisons distinguish decoding from vocal gating. |
| Jam-ALT | Four accompanied songs, eight prepared line excerpts, 27.55 seconds total | English, French, German and Spanish song labels; three vocable excerpts, including both French lines, so no French lexical accuracy. References are line-timed, not word-timed; four recording groups and unknown training overlap. |
| World-instrument pilot | Individually attributed qanun, darbuka, riq and control excerpts | Narrow CLAP retrieval diagnostics; no calibrated instrument presence, oud/ney coverage or broad Arabic-instrument accuracy. |

| M-DJCUE annotations | 134 tracks, 402 annotator sets and 1,849 cues; no matched audio acquired | Separate human prevalence cues and disagreement; five records flagged, sparse unmarked positions unknown. No transition-quality ratings or engine cue accuracy yet. |

These small pilots are evaluation/development data, not a quantified training corpus for universal music understanding. No total training-data requirement has been established. OpenMIC threshold fitting is a limited calibration experiment, not training the underlying sound encoder. Detailed frozen selections, source/annotation hashes, terms, failures and result paths live under the corresponding `benchmarks` directories and [PROGRESS.md](PROGRESS.md).

## Evidence required by build step

The authoritative build order is in [PLAN.md](../PLAN.md). This table assigns each step its data obligations; it does not claim the material has already been acquired.

| Build step | Required evidence and collection boundary |
|---|---|
| B00 — existing baseline | Existing deterministic fixtures and implementation checks; no claim of broad music accuracy |
| B01 — evaluation foundation | Versioned manifests, reference provenance, frozen splits, label/timing conventions and preregistered pass policies |
| B02 — quality and ingestion | Known signal defects plus reference recordings with levels, channels, silence, noise and artifact annotations |
| B03 — rhythm and groove | Beat/downbeat/meter/tempo references; swing, microtiming, accents, syncopation, layered rhythms and no-pulse controls |
| B04 — vocals and stems | Independent vocal/accompaniment intervals; authentic a cappella, instrumental/mixed material and aligned reference sources where available |
| B05 — languages and lyrics | Exact-version original-script lyrics, language switches, timing, uncertainty and non-lexical/false-text controls |
| B06 — instruments | Multi-label exact/family identity and activity in real mixtures, unknown classes and tradition-specific coverage |
| B07 — melody, bass and harmony | Separate melody/bass contours and notes, temporal harmony/tuning under supported representations, modulation and cultural coverage |
| B08 — structure and phrases | Repeats, hierarchy, phrases, pickups, hooks and chorus occurrence references, including boundary ambiguity |
| B09 — notes and expression | Polyphonic note/voice references; articulation, accents, timing deviations, vibrato, bends and ornamentation where independently labeled |
| B10 — roles, development, semantics and style | Role changes, motif variation/response, arrangement relationships, lyric meaning/delivery and style conventions with interpretation provenance |
| B11 — energy, production and events | Measured sound properties separated from perceived tension/expectation; production traits, fills, tails, gaps and loop/edit-region references |
| B12 — fused musical map | Cross-task references, disagreements, missing inputs, clock alignment and evidence-traceability tests |
| B13 — passage compatibility | Specific passage pairs under specified operations, with conflicts/opportunities and provenance for compatibility judgments |
| B14 — renderer | Original tracks plus exact cue, tempo, EQ, gain, loop, effect, stem and scratch control histories; known signal transformations |
| B15 — candidate assessment | Alternative renders of the same pair/intent, independent preferences where available, defect labels and abstention tests |
| B16 — complete sets | Source lists, optional instructions, exact duration accounting, continuity/variety/context references and feasible/infeasible constraints |

Data for downstream steps can be inventoried early. Evaluation cannot promote a task based on an unrelated task's labels: a separation score does not establish exact instrument identity; a lyrics score does not establish phrase recognition; an audio export does not establish DJ quality.

## Coverage-first collection proposal

### Stage A: controlled checks

Maintain a small generated suite covering silence, known pulse locations, level and spectral changes, pure tones, stereo phase cases, short files, sample-rate differences, malformed inputs and Unicode paths. Include changing-tempo and absent-pulse fixtures as features expand. These test implementation invariants, not musical genre accuracy.

### Stage B: first real-audio evaluation

Allocate **240 distinct recording excerpts**, initially targeting 20 in each of these 12 primary strata:

| Primary stratum | Failure condition it probes |
|---|---|
| Steady electronic/pop rhythm | Reference case for beat stability |
| Syncopated or swung groove | Pulse choice and onset displacement |
| Live drummer or gradual tempo drift | Local timing stability |
| Abrupt tempo changes/medley | Change detection and time continuity |
| Triple or compound meter | Avoiding automatic four-beat assumptions |
| Asymmetric/changing meter | Ambiguous bar/downbeat structure |
| Sparse, ambient or free timing | Appropriate absence/abstention behavior |
| Contemporary Arabic vocal pop | Arabic repertoire and vocal arrangements |
| Arabic percussion-led dance styles | Khaliji, dabke and mahraganat gaps |
| Arabic extended/free vocal performance | Tarab/mawwal and flexible timing |
| Other tonal/tuning traditions | Avoiding forced major/minor labels |
| Dense vocals, choir or unusual timbres | Source/activity ambiguity |

This is a **planning allocation, not a statistical sufficiency claim**. Some categories overlap: assign one primary stratum for counting and retain multiple tags. Represent several artists/performances in each. Do not fill a stratum with transformations of one song. If suitable annotations are absent, report the gap instead of treating model-generated labels as ground truth.

The **240-excerpt allocation predates the expanded scope**, including the explicit lyrics/instrument requirements and the later groove, note-expression, semantic, production and DJ-performance requirements. It is a provisional pilot budget, not an assurance that every language, instrument or task has adequate examples. The task coverage overlays below must be populated before finalizing the manifest; missing combinations may require additional recordings, different allocations, or explicitly deferred coverage. Reusing an excerpt across tasks is appropriate only when it has valid reference labels for each task. Do not multiply these counts into an invented universal training requirement.

Proposed split per stratum: 10 development, 5 calibration/selection and 5 locked test items, totaling 120/60/60. Keep related recordings, alternate edits and source recordings together; assign by artist/recording family where practicable. Five test items per stratum can expose gross failures but cannot support a strong genre-accuracy claim. Expand uncertain or weak strata after this pilot.

Exact public benchmark protocols take priority when reproducing published results. Independently check whether a candidate model already trained on a proposed item; “locked locally” does not make it unseen by a pretrained model.

### Stage C: full-track behavior

Evaluate an additional **24 complete recordings**, two per stratum where access permits, for long-form drift, memory, sections crossing chunk boundaries and duration accounting. This is a practical stress-test allowance. A four-minute excerpt does not establish correctness throughout a long live performance.

Full-track checks must also cover changes between singing, speech, vocalizations and instrumental passages; changing languages; changing instrument combinations; and lyrics spanning processing chunks. Assess whether the track summary preserves those changes rather than misclassifying an entire recording from a short excerpt. The 24-recording allowance is provisional and does not automatically satisfy the new task coverage requirements.

### Stage D: passages, controlled performances and sets

For B13-B16, inventory paired passages, alternate renders and set-level constraints separately from the initial single-recording pilot. Each pair must identify exact time regions, requested style and permitted operations. Renderer tests need executable control histories; preference studies need multiple candidates for the same intent. A collection of finished stereo mixes alone does not reveal unique EQ/fader/scratch actions.

No count of transitions, DJ-mix hours or sets has yet been justified. Set the initial allocation after auditing available references and the chosen techniques. Additional render variations derived from one source pair are related samples, not independent new tracks. Keep their complete source families in one split. The 24 single-recording stress tests are not 24 DJ sets and do not establish full-set quality.

## Task coverage overlay and reference annotations

Each manifest item needs task-specific annotation availability and quality, separate from its genre tags. Mark labels as reference, independently reviewed, ambiguous, unavailable or model-generated. Predictions are never promoted to ground truth merely because multiple models agree.

### Lyrics, languages and vocal events

- Collect references for intelligible sung words and their timing, retaining the original writing system and text. Translation, romanization and normalized scoring text, if provided, are separate fields; they must not replace the original-language transcript.
- Represent multiple languages and scripts, regional varieties, multilingual tracks, language changes and code-switching within phrases. Arabic coverage must include dialect variation and Arabic mixed with other languages. Arabic-English is one example, not the limit of multilingual scope.
- Maintain separate annotations for language identity, dialect when reliably established, words, phrase/word boundaries and uncertainty. A correct language label does not establish an accurate transcript. Preserve disputed interpretations, unclear words and uncertain timing rather than inventing text.
- Include unfamiliar or unsupported languages and unidentified vocal language to evaluate explicit abstention. A language coverage matrix must identify what was tested for each task and what remains unsupported; accepting a file never implies accurate transcription in every language.
- Distinguish singing with recoverable words from humming, scat, non-lexical chanting, breath sounds, spoken passages, crowd voices and other vocal events. Do not require a textual lyric for every detected voice.
- Include instrumental-only recordings, silent intervals and exposed melodic instruments as negative controls for fabricated lyrics. Include mixed music with masked vocals, dense accompaniment, backing vocals and overlapping singers as separate difficulty tags.
- Aligned reference lyrics must correspond to the exact recorded version. Lyrics copied from another edit or an unaligned lyrics page are not sufficient timing ground truth.

### A cappella, instrumental and mixed music

- Annotate vocal presence and instrumental accompaniment presence independently over time. Derive a cappella/vocals-only, instrumental-only, mixed vocal-and-instrumental, silence and unresolved states using a documented taxonomy. A sung voice remains vocal when no words can be transcribed.
- Label both whole recordings and intervals. A mixed song can contain an a cappella introduction or an instrumental break; retain each interval and the track-level composition rather than forcing every moment to share the file's label.
- Include authentic a cappella recordings, choir, solo voice, vocal percussion/beatboxing, dry and reverberant vocals, genuine instrumental versions and mixed recordings. State how vocal percussion and audible environmental sound affect category definitions; do not silently treat a voice-made drum sound as evidence of an instrumental recording.
- Tag authentic vocal-only recordings separately from machine-separated vocal stems. Stem leakage, residual instruments and separation artifacts can make a derived stem unsuitable as a clean reference. Retain the source/stem relationship in the split to avoid leakage across development and test sets.
- Obtain reference vocal/accompaniment intervals with boundary uncertainty and an explicit policy for very faint sources. Do not use filenames containing "acapella" or "instrumental" as verified acoustic labels.

### Individual instruments and activity in mixtures

- Build a controlled, expandable instrument vocabulary with instrument-family parents, an unknown-instrument state, and support for several active labels at the same time. Voice, drums, bass and "other" stems alone do not validate recognition of individual instruments.
- Collect exact-instrument labels and audible-activity intervals within mixtures, including entrances, exits, solos, sparse and dense ensembles, overlapping instruments, effects and synthesized imitations. Instrument presence on an entire recording does not establish when it is playing.
- Include isolated recordings as diagnostic material, while evaluating recognition separately in realistic mixtures. Where multitracks exist, inspect whether a stem actually isolates one instrument; a combined percussion stem is not an exact darbuka annotation.
- Plan Arabic instrument coverage explicitly, including oud, qanun, ney, darbuka and riqq where suitable references can be acquired. These are target coverage items, not claims that the current source inventory supplies them. Include other musical traditions and unfamiliar timbres rather than treating these examples as an exhaustive vocabulary.
- Preserve ambiguous identifications and acceptable family-level labels. Evaluate cases where an instrument outside the supported vocabulary is present, and whether the system reports unknown or a supported family instead of forcing an incorrect exact name.
- Track instrument taxonomy, source of the label, annotator expertise and ambiguity. Existing research annotations and qualified independent data suppliers can provide these labels; user review is not required. Exact-instrument annotations must be checked against the audible recording and its version.

### Rhythm, groove, structure and musical events — B03/B08/B11

- Preserve beat/downbeat timestamps, meter hypotheses, time-varying tempo and uncertainty. Include no-beat regions, half/double interpretations, unusual/changing meter and polyrhythmic material; do not force every annotation into 4/4 or a single pulse.
- Groove references need swing/subdivision timing, accent patterns, syncopation and instrument-specific onset relationships where available. Distinguish intended expressive displacement from a beat detector's timing error. A metronomic synthetic pulse verifies arithmetic but cannot establish groove understanding.
- Structure references need a hierarchy of repeated sections, phrases and subphrases; variant repeats; pickups; phrase endings that cross section boundaries; and instrumental as well as vocal material. Preserve several defensible boundaries when annotators disagree.
- Annotate ordinal section occurrences explicitly where supported: chorus 1, chorus 2 and later returns. Specify whether partial reprises count and how a chorus ending relates to an unfinished vocal line or tail. Do not infer chorus identity solely from repetitions, lyrics or a novelty peak.
- Treat hook salience as an annotated interpretation. Repetition is an observable similarity claim; audience recognition or cultural popularity requires external context and cannot be concluded from audio alone.
- Event references include fills, breaks, impacts, entrances/exits, breath/phrase gaps, isolated sounds, sustained notes and reverberant/delayed tails. Label physical event boundaries separately from proposed edit or loop regions, which depend on the operation and acceptable artifacts. Include negative controls where a seemingly quiet gap still contains a sustained musical part.

### Melody, bass, harmony, tuning, notes and expression — B07/B09

- Collect predominant-melody and bass contours with voiced/unvoiced decisions, pitch units, time resolution and any octave ambiguity. Distinguish predominant melody from all sounding notes and bass activity from an inferred chord root.
- Detailed transcription requires note onsets, offsets, overlapping voices and pitch, and possibly instrument association. MIDI or score references are useful only after checking alignment and differences from the actual performance. Unaligned sheet music is not precise audio-timing ground truth.
- Harmony references need time-varying labels with an explicit vocabulary and uncertainty. Include tonal-center changes, non-chordal passages, sustained notes, tension/resolution interpretations and unknown cases. Chroma summaries alone are not chord or maqam references.
- Cultural coverage must record tuning, relevant tonal/modal concepts and annotation expertise. Include Arabic melodic behavior, ornamentation and modulation when suitable references exist; do not equate maqam with a major/minor class or a fixed pitch histogram. Broader tuning/melodic traditions require their own evidence, not a relabeled Western test set.
- Expression references include articulation, accents, timing deviations, vibrato, pitch bends, glides and ornaments. State the observable signal feature and the interpretation separately. A pitch modulation measurement can be verified numerically without establishing its stylistic function.
- Use aligned isolated/multitrack sources where available to diagnose polyphonic errors, while reporting mixture performance separately. Stem extraction can add pitch/timing artifacts; derived stems must not silently replace clean references.

### Roles, development, semantics and style — B10

- Record time-varying roles such as lead, accompaniment, bass foundation, rhythmic support and solo. Instrument identity is separate: the same instrument can change roles within one track. Include competing leads, call-and-response, backing vocals after the lead stops, and arrangements with no clear lead.
- Track motifs/themes and their repetition, variation, answers and resolution with reference links between regions. Measure supported local matching separately from interpretive statements about long-range development.
- Lyrical meaning and delivery need original-language references or documented qualified interpretation. Keep transcript facts, literal translation, theme estimates, rhetorical interpretation and vocal emphasis separate. Preserve disagreement, unclear passages and translation uncertainty; never infer musical meaning from a fabricated transcript.
- Style and tradition references should state the taxonomy, repertoire context, source expertise and degree of overlap. Multiple styles can apply, and a track can depart from a convention. Style priors must not overwrite contradictory timing/pitch evidence.
- Semantic roles, intention and stylistic interpretation are not uniquely observable physical facts. Existing independently collected human labels and published judgments are acceptable evidence; the user is not required to create or adjudicate them. Report agreement and coverage instead of manufacturing a single unquestionable label.

### Energy, tension, expectation and production — B02/B11

- Separate measured loudness, spectral density, transient activity and bass energy from perceived intensity, tension, anticipation, direction, mood and release. Record each reference's collection method. A volume-scaled copy can test loudness invariance of a higher-level estimate but cannot establish perceptual validity by itself.
- Musical-expectation references must identify their available context and task, such as expected arrival timing or likely continuation. Whole-recording retrospective analysis and prediction using only past audio are different protocols. Prevent access to future audio when evaluating a predictive claim.
- Production references include reverberation/delay, distortion, dynamic compression, stereo placement/width, noise and source texture. Known processing settings on clean sources give controlled ground truth; inferring a unique production chain from a mastered mixture may be ambiguous. Report observable traits and alternatives rather than assert hidden equipment/settings.
- Processing-artifact references cover time-stretch/pitch-shift defects, stem leakage, transient smearing, tonal residue, unwanted phase/level changes and tail truncation. Evaluate defect presence/severity independently from the artistic desirability of an intentional effect.

### Fused evidence and passage compatibility — B12/B13

- Cross-task items need independently grounded labels for the particular conclusions being combined. Agreement among models is a consistency signal, not an independent reference. Preserve clock origin, time resolution, method versions and evidence links through fusion.
- Add stress cases with one missing, delayed or contradictory branch; low-confidence beats; untranscribed vocals; ambiguous instrument identity; and poor stems. Check that the map retains uncertainty and that downstream claims do not acquire confidence merely through repeated reuse of the same evidence.
- Pair compatibility applies to named intervals under an intended operation: long blend, vocal overlay, bass exchange, phrase cut, loop or tempo-changing transition. Record permitted tempo/pitch transformations, cue regions, overlap length and style/context. The same pair can be suitable under one operation and unsuitable under another.
- References should identify specific opportunities/conflicts: timing, groove, harmony, lead/vocal overlap, bass competition, spectrum/level crowding and energy change. Distinguish a measured collision from a judged unacceptable collision; intentional mashups or call-and-response need not obey a blanket no-vocal-overlap rule.

### Renderer control histories, candidates and complete sets — B14-B16

- Store source identity plus sample/beat-aligned cue positions, playback rate/tempo/pitch, fader and gain curves, EQ/filter curves, stem routing, loops, effect settings/tails and scratch playback/crossfader gestures. A filename such as "bass swap" is not enough to reproduce a transition.
- Controlled signals and isolated renders establish timing, filtering, gain, stereo behavior, continuity and source preservation. Real recordings reveal interactions and artifacts. A source-separated vocal route does not prove an isolated individual-instrument route works.
- Candidate comparisons need the same sources, intention, allowed operations and surrounding context. Retain every candidate's controls and renderer version. Sources of quality evidence can include existing research preferences, qualified independent labels or published protocols; do not assign listening or approval work to the user.
- Automated preference models and handcrafted rules remain proposed evaluators until they agree with independent reference judgments on suitable held-out material. Keep defect detection, technique compliance, preference and confidence as separate outcomes. A zero-clipping result cannot stand in for creative quality.
- Complete-set scenarios must specify source versions, requested duration, allowed tolerance, required sections/order, style and optional instructions. Include constraints that cannot all be satisfied, repeated transition patterns, cumulative tempo/loudness drift, and passages crossing processing boundaries. Duration accounting must include overlap, loops, speed changes and effect tails.
- Set-level flow, variety, occasion appropriateness and artistic intent require context and reference judgments with disagreement retained. Technical feasibility can be checked automatically; universal audience approval or competition superiority cannot be certified by those checks.

### Coverage manifest and splits

For every task, record relevant language/script/dialect, vocal state, instrument labels/families, rhythm/meter/tuning, musical tradition, mixture density, acoustic/electronic/live conditions, production characteristics, duration, reference granularity, annotation source, access terms and split. Pair/renderer/set items additionally record all source families, operation/context, control references and constraints. Report counts for meaningful combinations, such as a code-switched vocal in a dense mixture or a quiet oud under singing. A collection rich in one language, instrument family or transition type cannot support a universal claim.

Use independent reference annotations or commission qualified independent annotation when necessary. Where annotators disagree, preserve alternatives or an uncertainty interval; adjudication must not use the candidate engine's preferred answer. Keep isolated sources, derived mixtures, separated stems, alternate masters, edits and performances from the same recording family together across splits.

## Sources and access inventory

The checked primary sources and their boundaries are described in [RESEARCH.md](RESEARCH.md). Acquisition remains pending.

| Source | Proposed role | Outstanding work |
|---|---|---|
| [Beat This! annotation/model inventory](https://github.com/CPJKU/beat_this) | Beat/downbeat comparison | Choose a model-compatible held-out split; locate matching audio and confirm terms |
| [SALAMI](https://github.com/DDMAL/salami-data-public) | Section boundaries and repeat hierarchy | Match licensed recordings to annotation editions; retain annotator disagreement |
| [MUSDB18](https://sigsep.github.io/datasets/musdb.html) | Separation and activity evidence | Establish applicable access/use, checkpoint overlap and reference-stem defects |
| [CompMusic corpora](https://compmusic.upf.edu/corpora) | Specific traditional repertoire | Select relevant annotation tasks and verify recording-level access |
| Additional Arabic/current repertoire | Fill uncovered strata | Source annotated material or commission independent annotation if necessary; no dataset selected yet |
| Additional multilingual sung-lyrics references | Original-script lyrics, segment language and reliable timing | Audit candidate corpora for exact audio editions, scripts, dialects, code-switching, timing resolution and access; no dataset selected yet |
| Additional vocal-state references | Authentic a cappella, instrumental and mixed recordings with interval labels | Establish category definitions and real-versus-separated provenance; do not infer verified labels from titles |
| Additional individual-instrument references | Multi-label identity and activity in mixtures, including Arabic instrument targets | Audit vocabulary, mixture labels, time annotations, unknown-instrument cases and annotator expertise; no coverage asserted yet |
| Additional groove, note and expression references | Onset relations, polyphony, melody/bass, performance detail and culturally appropriate pitch labels | Audit timing resolution, actual-performance alignment and isolation-versus-mixture coverage; no dataset selected yet |
| Additional roles, development and semantic references | Motif links, role changes, lyric interpretation, style and perceived direction | Audit expertise, collection protocols, disagreement and task definitions; no uniform objective ground truth assumed |
| Additional production and event references | Known processing chains, artifact/tail/event labels and edit-region conditions | Separate controlled transformations from ambiguous inferences on mastered music; acquisition pending |
| Additional DJ-control, pair and set references | Reproducible operations, candidate alternatives, independent preferences and duration/context scenarios | Audit original-source correspondence, actual control logs and operation diversity; no dataset or training quantity selected yet |

Corpus availability does not imply that every required label exists. Chorus, vocal interval, beat and maqam annotations are different tasks. Human annotation can come from existing research or qualified independent annotators; it is not assigned to the user. Without reliable reference material, report automated consistency checks as such.

The existing source list does not establish complete benchmarks for the expanded scope. Selection and recording-level coverage audits remain pending. It is an initial inventory, not a comprehensive review or a record of downloaded material. Record reference quality separately from model quality and do not reuse test annotations to tune production decision thresholds.

## Storage allowance

For planning only, 240 excerpts averaging four minutes equal **16 hours**. Derived uncompressed audio would occupy approximately:

| Representation | Decimal storage for 16 hours |
|---|---:|
| 44.1 kHz stereo, 24-bit PCM | 15.2 GB |
| 44.1 kHz stereo, float32 | 20.3 GB |
| 22.05 kHz mono, float32 | 5.1 GB |
| Four full-length stereo float32 stems | 81.3 GB |

Formula: seconds × sample rate × channels × bytes per sample. These quantities exclude original compressed files, feature caches, full-track stress tests and model environments. Long traditional recordings can greatly increase duration. Reserve approximately **30 GB for an initial feature-only pilot**, then recalculate from the actual manifest. Keep stems disposable and generated one recording at a time; provision their storage separately before retaining a full corpus. Model package dependencies can exceed the checkpoint size.

### Local resource gate before additional model weights

This PC has approximately **16 GB system RAM** and integrated graphics; CPU-first execution is the baseline. Disk-size estimates above are not RAM requirements. Before adding new weights, record checkpoint download/installed size, dependency footprint, license/access conditions and expected workload, then measure current RAM/disk headroom and the existing pipeline's peak memory/runtime. Establish a numerical RAM, disk and run-time budget for the candidate comparison from those measurements.

After candidate acquisition within the established local budget, measure its actual peak process/worker memory, elapsed time and temporary storage on representative short and full recordings before promoting it. Include the competing memory needs of the operating system, decoder, feature arrays, model, stems and report. Initial execution should be sequential or bounded; do not assume all analysis branches fit concurrently. Streaming/chunking must preserve timing and musical context, with explicit boundary tests.

No extra model is selected or downloaded by this plan, no paid service is currently part of it, and no training-from-scratch resource commitment is made. If a capability cannot run within the measured local budget, record the limitation and evaluate a smaller/local alternative; do not silently switch to remote audio processing.

## Evaluation report and acceptance decisions

Record per-track results and aggregate by condition, with sample counts and uncertainty intervals where meaningful. Proposed measures are:

- Beats/downbeats: reference-matched F-measure, continuity and timestamp error; separate metrical-level errors.
- Tempo: strict and half/double-tolerant accuracy, plus time-varying errors.
- Structure: boundary tolerance metrics and hierarchical agreement, preserving alternative annotations.
- Sources/activity: reference-stem separation metrics and interval precision/recall, only where valid labels exist.
- Lyrics: word and/or character error rates with language-appropriate, versioned normalization; phrase/word timing error and alignment coverage separately. Preserve original-script output during evaluation. Report intelligibility, language, dialect and code-switching condition counts; do not combine unsupported languages into a single reassuring average.
- Language recognition: per-language and unknown-language classification results, plus change-boundary performance where annotated. Report these independently from lyric transcription accuracy.
- False transcripts: invented text on instrumental-only, silence and non-lexical vocal controls; missed intelligible lyrics; abstention versus accepted transcript coverage. Define the counting policy before test scoring so skipping all words cannot pass as successful transcription.
- Vocal state: interval precision/recall, boundary error, class confusion and duration-weighted coverage for a cappella, instrumental and mixed states; whole-track classification or composition-summary consistency separately. Report authentic a cappella and separated stems independently.
- Individual instruments: per-instrument and macro/micro multi-label precision/recall, activity-interval/boundary scores, family-level performance and unknown-instrument detection. Separate isolated audio from mixtures and break results down by mixture density and instrument support. Recognition of one broad family does not certify every instrument within it.
- Harmony: temporal label scores only under a supported vocabulary; abstention and unsupported tonal systems remain visible.
- Groove: subdivision/onset displacement and accent-pattern agreement under explicit timing references; separate microtiming from beat-grid error and report competing pulse/meter interpretations.
- Melody/bass and detailed notes: contour pitch/voicing, octave errors, note onset/offset matching and overlapping-voice performance. Report predominant melody, bass and full polyphonic transcription independently.
- Expression: task-specific event/parameter agreement for articulation, vibrato, bends, ornaments and deliberate timing; separate measurable signal features from stylistic interpretation.
- Phrases/repeats/hooks: boundary errors, repeat correspondence, hierarchical agreement, ordinal chorus accuracy and partial-reprise policy; preserve subjective hook salience and ambiguous boundaries.
- Roles/development/semantics/style: interval labels, motif relationships and task-specific agreement with independent references; preserve alternate judgments and avoid claiming hidden intention as acoustic fact.
- Energy/expectation: measured signal-feature accuracy separately from association with independent perceived-energy/tension/arrival judgments. State context available to predictors and test loudness-only confounds.
- Production/events: known-effect/parameter and event-boundary accuracy where exact references exist; artifact sensitivity/false alarms, tail preservation and ambiguous hidden-production cases separately.
- Fused map: time-origin preservation, evidence/version traceability, contradiction and missing-branch behavior, unsupported-field handling and calibration versus accepted coverage.
- Passage compatibility: operation-specific conflict/opportunity detection and reference agreement; report each technique, source-pair condition and allowed transformation separately.
- Rendering: sample/beat timing, filter/gain/tempo behavior, stereo preservation, automation continuity, loops, scratch gestures, tail/duration accounting and processing defects. Verify that intended overlapping playback contains both intended sources during the overlap.
- Candidate assessment: separate objective defects, rule compliance and preference agreement on unseen pairs. Test failure to rank, rejection of every candidate, adversarial score shortcuts and disagreement with independent judgments.
- Complete sets: achieved duration/error against declared tolerance; required sections/order and instruction compliance; continuity, repeated-technique frequency, cumulative drift and context-specific quality evidence. Report infeasible constraints explicitly.
- Reliability: invalid-input behavior, timestamp bounds, CPU time, peak RAM and failed-job rate.

Use [mir_eval's documented metrics](https://mir-eval.readthedocs.io/latest/) for tasks it supports rather than silently changing definitions. For lyrics, language and instrument metrics outside that library's scope, record the evaluator, exact definitions, label vocabulary, normalization and matching tolerances. Calibration needs reference outcomes: a “0.9” heuristic score is not a 90% success rate. Analyze error versus accepted-coverage as uncertainty thresholds change.

### Preregister numerical pass policies

B01 must create a versioned policy for each capability before its locked test is examined. After development/calibration establishes realistic targets, freeze:

- The exact metric definitions, units, matching tolerances, normalization and label vocabulary.
- Numerical minimum scores or maximum errors; allowable false positives; required accepted coverage/abstention behavior; and explicit critical failures.
- Minimum reference counts for every claim, reported uncertainty and per-condition/language/instrument requirements; small or missing cells remain inconclusive.
- Numerical memory/storage/runtime limits on this PC, supported input lengths and the policy for exceeding them.
- Comparison baselines, frozen configuration/model versions, split fingerprints and the decision rule for pass, fail or insufficient evidence.

These numerical thresholds are **not established yet**. They must be justified from the intended use and development/calibration evidence, not invented for this document or tuned to pass the test set. Any change after inspecting locked results requires an explicit new evaluation version and fresh held-out evidence where needed. Run an independent reproduction check of the evaluator before treating its score as meaningful.

Publish task results and remaining gaps. Passing numerical tests does not certify an artistic mix or universal musical understanding.

Publish a task-specific capability matrix alongside every evaluation: supported and tested languages/scripts, vocal conditions, exact instruments, family-only outputs, rhythmic/tonal traditions, role/expression/event vocabularies, operation types, unknown handling, annotation coverage and remaining gaps. "Any language" is the ingestion and coverage ambition; perfect transcription in every language, every instrument and world-class DJ judgment are not conclusions the pilot can establish. A pass on one task cannot stand in for another.

## When to estimate training data

Only after component benchmarks identify a specific gap: define the target labels, compare existing models, measure learning curves on available development subsets, and estimate annotation effort and compute. Stop expanding when improvement and coverage justify it, not when an arbitrary recording count is reached. No defensible universal training size or cost has been established yet.


## Build 06 acquisition decision: GuitarSet development pilot

Acquire the official GuitarSet3371780 microphone archive656,927,981bytes and annotation archive39,132,574bytes, total696,060,555bytes (~664MiB), CC BY4.0. Primaryrecord: https://zenodo.org/records/3371780 ; annotation/errata: https://github.com/marl/GuitarSet . Verify publisherMD5 and recordlocalSHA256. Downloadstreaming uses bounded memory; retain archives plus onlyeightselectedaudiofiles/annotations initially, with a3GiB storage allowance. No newmodel/dependency or paidAPI is required for acquisition. CPU analysis will be measured sequentially with existinglimits; no unmeasured runtime promise.

Freeze six soloing performances (one per performer) andtwo comping controls from filenames/metadata before scoring. Exclude publishererrata and record reasons. Each is approximately30seconds. Preserve performer, lead-sheet, performance identity and mic/pickup relationship for future splits. This is a development pilot, not a locked held-out benchmark. String-derived note/pitch annotations are reference estimates, not infallible human labels. Evaluate single-pitch methods only against unambiguous monophonicframes; polyphonicregions require explicitcoverage/unsupported reporting. No Arabicinstrumentaccuracyclaim follows from acousticguitar results.


### GuitarSet acquisition outcome

The fullaudio archive transfer stalled. The official server supports exact HTTP206 byte ranges, so only the selected ZIPmembers and directory were acquired using bounded range reads, validating Content-Range and ZIPmemberCRC, then recording localSHA256. FullaudioarchiveMD5 was not verified and is not claimed. The fullannotationarchive did match its publisherMD5. Manifest contains eight22.324-second mono44100Hz recordings, source/annotation hashes and precise acquisition provenance; retaineddata is approximately95.16MB. Originalannotations remain unchanged.

Pitch comparison uses a shared65-1000Hz reference range for both algorithms, with each method's native-range score separate. Monophonic score includes missed predictions; octaveerrors and polyphony are separate. Voiced-with-zero-frequency reference points remain recorded inconsistencies and are unknown near their timestamps. No-annotated-note regions provide an outside-note prediction diagnostic, not proof that a predicted pitch is false. This avoids equating missing annotations with authoritative silence.


## Next adapter decision: Basic Pitch polyphonic note candidates

Acquire the official Spotify Basic Pitch ONNX asset at pinnedcommitfa5997af0a8210982619003269994a1be25eddf3,230,444bytes,SHA2562c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec. Officialrepository https://github.com/spotify/basic-pitch declaresApache2.0; retain license/notice and precise vendoredpostprocessing provenance. Existing ONNXRuntime1.30.0 permits a small optionaladapter without installing the fullbasic-pitch/TensorFlow dependency stack. Keep acquisitionbelow5MiB and executionin theexisting3GiB/30minute boundedworker; actualRAM/time remain to be measured before longerjobs. Streamingmodelwindows and fulltimeline postprocessing require paritychecks against officialcode.

GuitarSet was used in BasicPitchtraining. Our pilot can exercise integration and development behavior only; it cannot support held-out generalization claims for this model. Polyphonicinstrument support does not imply identification of individualinstruments or fullmixedsongtranscription. Modelnote/pitchbend outputs remain candidates until independently evaluated.
