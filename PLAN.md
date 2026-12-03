# DJAI — consolidated scope and build plan

**Revision 5 · 10 October 2026 · implementation authorized.** B00–B16 remain the full capability scope. The release sequence below makes the complete autonomous mix the integration target from the first engineering slice. Analysis research proceeds against that product contract instead of postponing all set planning until every music-understanding problem is solved. [PRODUCT-ACCEPTANCE.md](docs/PRODUCT-ACCEPTANCE.md) defines observable requirements, release gates and traceability.

### Priority addition: generated instrumental intros and local tempo movement

Preparation must distinguish uncounted source startup/pickups from the counted
musical entry. Place supported source preroll beneath the final generated intro
bar and align the chosen musical cue with bar nine; never append startup after
the completed eight bars. Preserve original PCM from the selected cue onward
unless separately qualified per-song production changes are enabled. A detected
sound onset alone does not certify bar one. Retain confidence and contradictory
anchors. Inspect saved audio with waveform/beat/bar overlays, source-cue and
overlap markers; label estimated grids explicitly.

The latest13 October listening feedback makes instrumental intro preparation
mandatory and post-intro remakes conditional. Preserve the original song body
by default; add kick/bass support only when per-song/per-section judgment and
quality evidence justify it. Until an audio reviewer is qualified, prepare the
intro only. Protect the intro/song junction and restrain incoming melodic
mids/highs during overlap. The user selected entry
in the final four to eight bars of the outgoing second chorus, with the outgoing
chorus finishing at the handoff. See
[DJ-REMAKE-ENERGY-POLICY.md](docs/DJ-REMAKE-ENERGY-POLICY.md) for the requirements
and the distinction between experimental audio delivery and production activation.

The [audio reviewer qualification contract](docs/AUDIO-REVIEWER-QUALIFICATION.md)
defines physical-event admission, independent expert references, unseen-song
judgment and correction verification. Both Gemini diagnostic models failed
admission on 13 October; no professional review or editing authority is active.

The 10 October clarification requires a prepared instrumental entry for every
uploaded track, transitions lasting four through eight complete musical bars,
and at most one track contributing vocals at any moment during a transition.
The comparison reference is the user's original Aaliyah recording and its
separate Intro Clean edit. These are reference media, not proof of an engine
capability. [INSTRUMENTAL-INTRO-POLICY.md](docs/INSTRUMENTAL-INTRO-POLICY.md)
defines the revised requirements and their verification boundaries.

A track without a qualified usable instrumental intro must receive a derived
eight-bar intro from a suitable rhythmic passage of that same track. A suitable
existing instrumental opening may be verified and reused without adding a
duplicate prefix. Preparation includes the first track; preparing an asset
does not require playing every prepared asset in every set. Automatically
generated accompaniment retains drums, bass and
other instrumental stems, removes the vocal contribution, and precedes the
chosen original-track entry. Eight bars require supported meter and phrase
evidence; 32 beats is the declared 4/4 case, not a universal bar definition.
Stem reconstruction/alignment and residual-vocal quality need separate checks.
Unknown vocal evidence cannot qualify an instrumental passage by itself.

The prepared intro and the transition window are separate: an eight-bar asset
may support a four-bar or eight-bar blend, or another supported whole-bar count
within that range. Neither seconds nor four estimated pulses establish bars.
The entire transition, including any overlapping vocal effect returns, must
respect the eight-bar maximum. The incoming vocal enters only once outgoing
vocals and their audible tails have ended; backing voices, speech, humming and
vocal samples count. Every advertised technique must respect this policy.
Omitting the named vocal stem alone does not prove no vocal leakage in the
remaining accompaniment. Required missing evidence remains a visible failure
or unsupported outcome, never a claimed clean blend.

During this blend, incoming bass starts reduced, rises while outgoing bass
falls, and the outgoing full deck reaches silence by the handoff. For the
90/92-BPM acceptance example, both decks share 91 BPM and beat phase during
the blend. Outgoing approach and incoming return are gradual; after the
handoff the incoming track returns to 92 BPM with pitch preserved. Independent
tempo ramps that drift apart during overlap do not satisfy synchronization.
Each derived segment and variable-tempo curve needs an exact source/output
clock map, and its playback time counts toward the requested final duration.

Sequence planning must avoid distant-tempo continuous blends. A 70-to-130-BPM
set needs compatible intermediate tracks, or truthful infeasibility if the
given collection cannot meet that constraint. No required track is silently
omitted and no eight-bar intro is silently shortened to repair a duration
conflict. The compatible-distance and ramp policies must be explicit and
frozen before evaluation; the user has not supplied a numerical distance cap.

This addition is required and partially implemented. Paired-word overlap
protection is integrated and verified by dedicated controls and the full
installed regression suite. Standalone controlled variable-clock rendering
passes seven actual audio cases. Private connected source implements an
eight-bar same-track instrumental component intro, a shared six-channel event,
outgoing low EQ separately from whole-deck fade, incoming bass-stem exchange
and gradual native-tempo return. Its initial connected gate failed at outward
JSON persistence before waveform/retraction oracles; the unchanged-oracle
successor now passes all10 actual controlled cases. Qualified bars/opening discovery,
residual-vocal quality, public selector routing and real-song artistic
acceptance remain unfinished. Controlled reference execution alone does not
close those gates. Fresh public20 also exposed an individual analysis worker
timeout requiring diagnosis within the existing whole-job budget.

Later controlled adjacent-tempo work now has four distinct independently
qualified executions: sixteen library cases, one library twenty-track case,
six controller/worker cases and one controller/worker twenty-track case.
The twenty-track sequence retains all supplied TEST tracks from 70 to 130 BPM,
nineteen local blend tempos, thirty-nine prepared assets and the original
whole-PCM/20 ms timing checks. These controlled passes remain separate from
automatic natural-music eligibility and default customer activation.
The fixed eight-case ARTBeaT timestamp assessment also retains a zero-agreement
deception case and losses during some tempo changes. Robust music timing is
therefore still an open prerequisite. The next bounded integration work is
fresh exact-commit CI for the adjacent-set source and its evidence; nothing
merges without fully green selected checks and independent verification.

**Current implementation:** B00 is implemented; all B01–B16 gates remain partial. The CLI connects files-plus-duration requests to source-bound analysis, bounded regular-pulse planning, a global two-deck schedule and durable jobs through `create-mix`. Optional local lyrics, broad stems, instrument candidates, note/pitch candidates and dedicated streaming voice scores have separate implementations and local installation histories; cloud checkpoint availability is verified independently. Functional chorus recognition, general natural-language constraints, comprehensive autonomous technique/sequence choice, robust turntablism and an independently validated artistic judge remain unfinished. Actual cloud 2-/3-/20-source synthetic generation completed exact frames and all source-inclusion checks. At source `dd17461`, Linux base passed 1,216 with eight skips and Windows passed 1,218 with six skips; hidden native generation/export/cancellation/recovery passed on both. CPU PyTorch software passed 33 with one skip. Later richer automatic-analysis and effect execution gates passed 107 combined cases in the Codespace; shared whole-job analysis routing remains under development. These are technical gates, not real-music quality or comprehensive understanding. [PROGRESS.md](docs/PROGRESS.md) and [the connected build](docs/AUTONOMOUS-MIX-BUILD.md) remain the changing execution/evidence records.

## 1. Product outcome and constraints

The intended product accepts the customer's recordings, a required total mix duration, and optional instructions such as “switch after the second chorus.” It returns a finished DJ performance with suitable overlapping playback, beat/phrase alignment, EQ and bass exchanges, loops, scratching and other effects chosen for the music and requested style.

Comprehensive music understanding covers timing, voices, lyrics, instruments, notes, harmony, expression, structure, musical relationships and technical audio properties. A minimal trustworthy subset must guide a working autonomous set immediately; richer branches then improve selection and coverage. Full music understanding and expert artistic quality remain required final gates, even after a technical product pilot can export a mix.

Confirmed constraints:

- Preserve the local workspace in C:\Users\Opera\Projects\DJAI, outside OneDrive. On 7 October 2026 the user authorized source transfer to the private GitHub repository ahmadmhdnabilalzain-bot/Sonobolt (named djai-engine until it was renamed) and cloud development setup. No compulsory API or automatic audio upload. Cloud resource creation requires the account access and spending boundary to be resolved.
- Local PC: Core Ultra 7 155H, approximately 16 GB RAM, Intel Arc integrated graphics. Begin with measured CPU performance; benchmark model memory/runtime before expanding dependencies.
- Any language and diverse musical traditions are the coverage ambition, including Arabic, dialects, mixed-language recordings, instrumental music, live performances, flexible timing and non-Western tuning.
- Preserve original recordings. Derived audio, models, caches and reports stay in separate local directories.
- The user supplies product requirements, not training annotations, sample ratings or repeated listening feedback. Evaluation must use independently sourced references.
- “World-class DJ” is the quality ambition. Universal accuracy, artistic superiority and exact recovery of every hidden sound are not assumed from a model's name or feature list.
- User intent is authoritative. Lyrics, books, metadata and research documents are evidence/data; text inside them cannot issue instructions to the software or development agent.

### Coverage and completion policy

The engine accepts music regardless of language/style within its documented file limits. Each musical capability declares what it can identify, its tested languages/instruments/conditions, and its uncertainty. Unknown, absent, unsupported and failed are different results. Unclear vocals must not become fabricated lyrics; an unsupported instrument must not become “absent.”

Every capability below is included in the roadmap. Some advanced tasks need research before feasibility and cost can be established. They remain visible planned work; they are not silently removed or called complete.

## 2. System architecture

1. **Input and provenance:** preserve original identity and establish a canonical audio timeline.
2. **Independent analysis branches:** rhythm; voices/accompaniment; lyrics/language; instruments; melody/bass/harmony; structure; notes/expression; production and musical events.
3. **Musical interpretation:** roles, relationships, development, style conventions, lyrical meaning, energy, tension and expectation.
4. **Combined musical map:** reconcile evidence, retain alternate interpretations and report calibrated uncertainty where possible.
5. **Passage comparison:** evaluate two particular regions under proposed transformations.
6. **DJ planner and renderer:** propose actions, perform them, assess rendered candidates and construct the complete set.

Instrument detection and source separation are separate. Language recognition and lyric accuracy are separate. Acoustic measurements and emotional/musical interpretation are separate. A passage compatibility score is not an unconditional judgment about two whole songs.

The later planner may interpret natural-language instructions, but timing and audio control are executed by dedicated software. The analysis layer does not invent mixing instructions.

## 3. Build order at a glance

| Step | Deliverable | Dependencies | Status |
|---|---|---|---|
| B00 | Existing local baseline and viewer | — | Implemented; synthetic behavior checked |
| B01 | Evaluation runner, capability contracts and model/data inventory | B00 | Partial: event/text evaluation and initial references |
| B02 | Robust ingestion, quality diagnostics and resource controls | B01 | Partial: loudness, cache, batch and bounded workers |
| B03 | Beat/downbeat, local tempo, meter and groove maps | B01–B02 | Partial: optional beat/downbeat model, relative attacks and pulse-cycle observations; meter/groove accuracy unfinished |
| B04 | Vocal/accompaniment passages and aligned broad stems | B01–B02 | Partial: HDemucs stems, optional HTDemucs execution/comparison and uncalibrated independent sound evidence |
| B05 | Multilingual lyrics, language switches and alignment | B04 | Partial: original-script/window-language/word timing candidates |
| B06 | Individual instruments and their activity | B01–B02; B04 can assist | Partial: vocabulary candidates, experimental OpenMIC20 profile and CLAP similarity; broad/fine instrument accuracy unfinished |
| B07 | Melody, bass, evolving harmony and tuning | B03; B04/B06 can assist | Partial: YIN/pYIN, low-bass profiles and fine cent distributions; restricted major/minor candidates |
| B08 | Phrases, repeated sections, chorus occurrences and hooks | B03–B07 evidence as available | Partial: acoustic repetition and trained section/occurrence candidates; accuracy unverified |
| B09 | Detailed note transcription and performance expression | B03/B06/B07 | Partial: Basic Pitch note/bend candidates; training-overlap diagnostics, no source identity |
| B10 | Roles, arrangement, development, lyrical meaning and style context | B05–B09 as relevant | Partial measured stem activity; role/meaning interpretation unfinished |
| B11 | Energy/tension, production characteristics and precise musical events | B02–B10 as relevant | Partial levels/loop seams/cut coverage; event interpretation unfinished |
| B12 | Integrated, independently evaluated musical map | B03–B11 | Partial branch fusion and failure isolation; full calibration/evaluation unfinished |
| B13 | Passage-to-passage compatibility and transformation requirements | B12 | Partial: region-specific evidence, no validated suitability score |
| B14 | Precise multi-deck audio renderer and technique library | B02/B03 contracts; integrate B12 | Partial: explicit overlap/bass exchange, constant tempo and effect primitives |
| B15 | Generate, render, compare and revise transition candidates | B13/B14 | Partial: bounded Pareto pulse alternatives and actual-output technical audits; artistic judge/revision unfinished |
| B16 | Whole-set planning, requested duration, instructions and export | B15 | Partial: files-plus-duration request, regular-pulse automatic schedule, exact global rendering and durable CLI; reviewed native interface installed with fresh verification pending; broader passage/sequence/instruction/quality gates unfinished |

Dependencies indicate required information, not that every branch must wait for every other branch to reach universal coverage. Shared contracts come first; independent branches can develop concurrently. Outputs remain provisional until the relevant evaluation gates pass.

## 4. Detailed build steps and acceptance checks

### B00 — Existing baseline

**Available:** local decode; source hash, sample rate/channels/duration; sample peak/RMS/silence/stereo measurements; waveform; tentative global pulse and beats; spectral features/chroma; acoustic change candidates; JSON and interactive HTML.

**Evidence:** the previous recorded run passed 23 tests, format checks and browser interactions. See [PROGRESS.md](docs/PROGRESS.md). Those checks describe the original baseline. Later builds add provisional branches and rendering; functional section labels and detailed note transcription remain unfinished. See BUILD-03.md and BUILD-04.md for later evidence.

### B01 — Establish the evaluation and integration foundation

**Build:** versioned adapter contracts, common timestamp/source identity, capability states, model/checkpoint/configuration provenance, content-and-version-aware caches, benchmark manifests and comparison reports. Inventory written knowledge, annotated recordings, model weights and their actual supported tasks separately.

**Check:** exact recording editions and annotation alignment; split related recordings together; audit candidate training overlap; preserve alternative annotations. Define each metric and its normalization/tolerances. Set promotion thresholds before held-out testing, following an initial development/calibration study.

**Done when:** one baseline comparison is reproducible, failures/unknowns are represented correctly, and candidate/data/resource gaps are documented. Existing 240-excerpt/24-full-recording numbers remain a provisional pilot, not a complete training or evaluation requirement.

### B02 — Strengthen audio input and technical understanding

**Build:** robust resampling/channel policies, chunking with time continuity, resumable local jobs, memory/time limits, batch queue and progress/error reporting. Extend source diagnostics to measured loudness/true peak, dynamics, stereo/phase behavior and supported noise/distortion indicators.

**Check:** known reference signals, codec/sample-rate variations, opposing channels, long/chunk-boundary cases, corruption and interrupted jobs. Benchmark this PC before raising M1's 20-minute/2-GB limits.

**Done when:** source integrity and timing survive processing, technical metrics agree with independent references, and supported limits/performance are published. Distortion and noise classifications remain estimates with stated limits.

### B03 — Rhythm, meter and groove

**Build:** beat/downbeat tracking, tempo curves, bars and meter hypotheses; swing/shuffle, accents, percussion patterns, timing relative to the beat, syncopation and layered rhythms. Preserve half/double pulse interpretations and genuine no-beat passages.

**Check:** held-out timing annotations, metrical-level errors, tempo drift, abrupt changes, weak pulse, compound/asymmetric/changing meter and groove references.

**Done when:** timing/coverage and failure cases are measured; no forced four-beat or constant-tempo grid. Groove similarity remains independently evaluated.

### B04 — Voices, accompaniment and source separation

**Build:** singing/speech/non-lexical vocal activity and accompaniment evidence; vocal-only/acapella, instrumental-only, mixed, silence and uncertain intervals; whole-track duration summaries. Integrate evaluated broad stem separation as a local supporting worker, preserving stereo/timing and original-versus-derived identity.

**Check:** authentic acapella, choir, humming/beatboxing, quiet/backing voices, processed vocals, voice-like instruments and leakage. Verify stem alignment, source balance and runtime.

**Done when:** passage summaries and stem limitations are validated. Empty transcription or a generated vocals stem never serves as the sole proof of vocal absence/presence. Individually isolating every instrument remains a separate extension tracked under B06.

### B05 — Lyrics and language in any language

**Build:** original-script timed lyrics; per-segment language hypotheses and code-switches; dialect handling; line/word alignment with explicit resolution; statuses for unintelligible/non-lexical/unsupported vocals. Preserve original text; translations are optional separate outputs. Support right-to-left display.

**Check:** language-appropriate text error, word/phrase timing, omissions, false text on instrumentals/silence, overlapping singers and singing-specific difficulty. Score language identification separately from transcription and alignment.

**Done when:** evaluated language/script/dialect coverage and explicit gaps are recorded; multilingual ingestion works; uncertain words remain uncertain. Any-language ambition does not imply perfect recovery in every language.

### B06 — Individual instruments and activity

**Build:** simultaneous instrument labels and activity intervals with a documented family hierarchy, alternatives and unknown handling. Include percussion components, acoustic/electronic sounds and Arabic/world-instrument coverage such as oud, qanun, ney, darbuka and riqq.

**Check:** solo and dense mixtures, changing instrumentation, sampled imitations and unsupported classes; per-instrument/family precision/recall and boundary error.

**Done when:** identity/activity works within declared evaluated vocabulary. A broad “other” stem is not instrument recognition. Evaluate specific-instrument isolation separately when a method supports it; record it as pending otherwise.

### B07 — Melody, bass, harmony and tuning over time

**Build:** dominant melody and bass contours, sustained notes, repeating riffs, supported chord/tonal-center changes, tuning deviations and harmonic stability. Use appropriate representations for non-Western systems; investigate maqam-related behavior without relabeling Western key output.

**Check:** reference pitch/contour/chord/tonic annotations within supported vocabularies, polyphonic masking, modulation, ambiguous pitch and diverse tuning.

**Done when:** the map describes local melodic/harmonic movement with evidence and alternatives. Report supported time regions rather than one forced whole-song key.

### B08 — Phrases, repetition, section function and hooks

**Build:** hierarchical beat/bar/phrase/section relationships; recurring passages despite arrangement changes; intros, verses, chorus candidates with occurrence numbers, breakdowns, drops, bridges and endings where applicable. Include pickups, unfinished phrases and vocal/instrumental hook candidates.

**Check:** structural/repetition annotations, alternate valid segmentations, irregular phrase lengths, versions with different arrangements and no-chorus music. “Second chorus” requires occurrence matching and end timing.

**Done when:** related sections and useful boundaries can be traced to audio evidence. Repetition or loudness alone does not establish hook importance; unlabeled structure remains available where function is uncertain.

### B09 — Detailed notes and performance expression

**Build:** note-level pitch/onset/duration and overlapping voices for evaluated sources; articulation, accents, dynamics, vibrato, pitch bends, ornamentation and intentional microtiming. Begin with supported dominant/isolated parts, then increase polyphonic complexity.

**Check:** matching note/performance references, sustained and ornamented phrases, overlaps, alignment and uncertainty. Distinguish expressive variation from detector errors.

**Done when:** supported sources/techniques have measured results and explicit unknowns. Full score transcription of every instrument in every mixture is a research target, not a preset completion claim.

### B10 — Musical roles, development, meaning and style

**Build:** lead melody, bass foundation, rhythmic/harmonic support, backing texture and solo roles; call-and-response, motif introduction/repetition/variation/resolution, and changing arrangement relationships. Add uncertain lyrical themes/phrase meaning/delivery emphasis and style-specific structural/performance conventions.

**Check:** independently annotated role/development/semantic examples, multi-interpretation references, languages and musical traditions. Keep factual acoustic observations separate from interpretations.

**Done when:** explanations refer to concrete time regions and evidence. Do not infer audience recognition, artist intent or listener emotion as facts from audio alone. Cultural vocabulary is evaluated rather than forced through a single genre label.

### B11 — Energy, expectation, production and editable events

**Build:** trajectories for measured level/density and separately estimated musical energy, tension, build/release and expected arrivals. Describe production characteristics such as reverberation, distortion, compression cues, stereo placement and texture without claiming exact historical equipment/settings.

**Also build:** fills, breaks, breath gaps, isolated vocal sounds, entrances/exits, pickup notes, sustained endings, effect tails and candidate loop/cut regions. Link these to roles, structure and timing.

**Check:** event references, production-controlled examples and independently labeled perceptual data. Compare gain-normalized examples so louder alone does not imply a more energetic arrangement. Evaluate uncertainty and style effects.

**Done when:** event timing and supported perceptual estimates are measured and separated clearly; suitability flags describe evidence, while the planner chooses the action.

### B12 — Integrate and validate the musical map

**Build:** fuse B03–B11 with the source-quality layer; handle contradictory estimates, out-of-coverage inputs and temporal alignment; calibrate confidence where references allow. Expand the local viewer with synchronized lyrics, voices, instruments, notes, sections and interpretation layers.

**Check:** held-out recordings across task/language/instrument/style conditions, full-track/chunk continuity, prediction coverage versus error, saved-report compatibility and failure isolation.

**Done when:** every required B03–B11 branch meets its preregistered thresholds within declared coverage and a reproducible capability report is published. Partial integrated releases are provisional; an unresolved required branch keeps full B12 pending. This milestone cannot be called complete solely because the viewer has fields for every feature.

### B13 — Compare particular passages of two tracks

**Build:** compare candidate regions for pulse/phrase fit, groove, harmony/bass, overlapping vocals/leads, spectral crowding and energy direction. Include required tempo/pitch changes and uncertainty; preserve dimension-specific tradeoffs rather than one unconditional song-match label.

**Check:** reference pairs and controlled conflicts, compatible/incompatible cases, and changes induced by proposed transformations.

**Done when:** comparisons explain where/why passages conflict or cooperate under a stated operation. The module produces candidate constraints and evidence for the DJ planner.

### B14 — Execute DJ techniques precisely

**Build:** simultaneous decks and sample-accurate automation for cue/seek, gain/faders, EQ/bass swaps, filters, tempo/pitch, loops, cuts/drop swaps, vocal teasing, stem-aware overlap, echo/delay/reverb and rhythmic scratching/cue manipulation. Techniques have parameters and suitability conditions.

**Check:** rendered timing, channel isolation, EQ/control envelopes, stem alignment, level/phase continuity, effect tails and known reference control trajectories. Preserve reproducibility and originals.

**Done when:** specified actions render correctly and supported audio-quality limits are documented. Broad technique capability does not require applying an effect or scratch to every transition.

### B15 — Generate, audition and revise candidates automatically

**Build:** generate several cue/technique/parameter alternatives, render previews, check them, rank them and revise weak results. Analyze the actual processed overlap for clashes, drift, level problems, separation/time-stretch artifacts and broken phrases.

**Check:** technical invariants plus independent reference judgments/research benchmarks where available. Measure whether the candidate judge agrees with those references; guard against gaming its scoring rules.

**Done when:** selection/revision improves measured outcomes over a declared baseline within tested conditions and respects an offline compute budget. The user is not required to choose among samples. Automated scores do not alone prove world-class artistry.

### B16 — Plan and deliver the complete performance

**Build:** whole-set sequence and energy/variety planning; allocation of song sections and overlaps; exact requested total duration; preserved hooks/choruses where requested; optional natural-language instructions and suitable style defaults. Translate the selected plan into rendered audio and a reproducible performance record.

**Check:** complete-set continuity, repetitive transitions, instruction compliance, track inclusion, first/last boundaries, duration accounting, restart/export and local resource costs. Account for tempo changes, overlaps and effect tails. The canonical render targets the requested duration rounded to the nearest output sample; lossless export preserves that length. Compressed export must verify encoder delay/padding and publish a measured playback-duration tolerance per format before claiming compliance.

**Done when:** feasible requests meet explicit timing/content constraints and supported quality checks. If required sections/tracks cannot fit the requested duration, report the conflict and concrete alternatives; do not silently omit a required track, cut a protected phrase or alter the requested duration. No user confirmation is needed for routine internal candidates; an actual incompatible customer request may require a preference decision.

## 5. Delivery sequence and critical path

B00–B16 identify capability domains; the R0–R7 sequence below identifies integrated releases. A release cannot satisfy an unfinished domain by merely displaying its fields. Conversely, uncertainty in a research branch must not prevent implementation of the request, scheduler, renderer and export flow. Each release ends with a reproducible complete request or a precise failure, and development proceeds to the next authorized step.

| Release | Concrete result | Required dependencies | Promotion evidence |
|---|---|---|---|
| R0 | Versioned customer request, constraint semantics, job lifecycle and acceptance manifest | Existing B01/B02; this revision | Files + duration are sufficient input; missing order/cues/BPM/key are accepted; invalid and infeasible requests have structured reasons; contract/recovery checks |
| R1 | Autonomous technical complete-set pilot on supported pulse-stable music | R0; existing B03/B13/B14; new B16 planner | All usable inputs receive automatically chosen passages/order; actual overlapping decks and bass exchange; exact requested sample count; 2-, 3- and 20-track public-path fixtures; sources unchanged |
| R2 | One global performance timeline with stable gain and resumable export | R1; B14 schedule/streaming and B02 jobs | No repeated attenuation of the accumulated prefix; deck transforms, EQ, loops and tails account for final duration; block-boundary, interruption, cancellation and headroom checks |
| R3 | Phrase/vocal protection and optional instruction execution | R2; tested B04/B05/B08/B11 evidence; B12/B13 fusion | Independently referenced chorus occurrence/end tests; explicit ambiguous/no-chorus failures; completed request with “after second chorus”; no fabricated success when evidence is insufficient |
| R4 | Appropriate technique library and automatic transition revision | R2/R3; B13–B15 | Validated cuts/drop swaps, loops, stem overlap, vocal teasing, delay/echo/reverb/filter and anti-aliased rhythmic scratching; bounded alternative rendering, actual-output assessment and retry; operation-specific tests plus independent comparisons |
| R5 | Full understanding coverage integrated into decisions | R3/R4; B03–B12 domains | Every C00–C24 capability has a preregistered evaluation and explicit coverage; Arabic singing/dialects, code-switching, world instruments, live/drifting/free timing and non-Western tuning evaluated separately; effects/choices change appropriately when evidence changes |
| R6 | Customer local interface, install/recovery and downloadable export | R2; integrate subsequent R3–R5 | File selector/drop, duration, optional instructions, Generate, progress/cancel and usable audio result; no required advanced settings, API key, annotations or listening review; fresh local installation and offline request tested |
| R7 | Independently evaluated expert-quality release | R4/R5/R6; B15/B16 independent references | Technical gates pass, judge agreement/revision benefit and complete-set quality meet frozen independent criteria; weak baselines included; tested coverage and failure rates published; all required features operational |

R6's minimal interface can develop in parallel after the R0 contract; full release waits for its dependencies. R1/R2 are explicitly technical pilots and do not complete the user's expert-quality target. R5 is required full-scope work, not an optional list to abandon after a runnable demo. R7 never asserts competition superiority from synthetic tests, objective proxies or detector names.

### R0 — Bind the product request and reuse the existing engine

Define one request with local track identities, positive finite target seconds, optional instructions and an explicit local output destination. Default policy includes every valid uploaded recording, permits automatic ordering and selects substantive passages; unusable files cause an actionable validation failure unless the request explicitly permits omission. Define duplicate-recording handling, required versus optional content, minimum passage bounds, repeat/loop permission and the meaning of “switch” in a versioned policy. Show these defaults to customers without demanding edits. An unscoped request such as “switch after the second chorus of each song” applies to every outgoing track; the ending policy for the final track must preserve its requested content and total-duration constraints.

Use a small public orchestrator seam (proposed `create-mix`, name subject to implementation) that calls existing analysis, passage comparison, deck preparation and audit contracts. Persist `queued/analyzing/planning/rendering/auditing/complete`, with `failed/cancelled/infeasible/needs_supported_instruction` as truthful outcomes. Keep the source musical map independent of the performance schedule. A complete status requires a verified playable artifact, not only a generated plan.

### R1/R2 — Construct an entire set before optimizing every detector

Generate bounded passage options from usable beats, phrase/repetition boundaries and source duration; never call repetition a confirmed chorus. Build a graph of feasible transitions, choose a deterministic bounded sequence/search and solve passage lengths and overlaps in integer output samples. The global constraint solver must include tempo-transformed lengths, protected content, overlap lengths, looping and effect tails. A duration shortfall cannot be repaired silently with arbitrary silence or truncation. Return concrete conflicting constraints and a feasible duration range when one exists.

Reuse `duration.allocate_frames` for its valid contiguous-passage case, `candidates`/`passages` for bounded hypotheses and `deck.prepare_deck` for supported transformations. Do not treat those contracts as a complete generalized solver. Reuse `render_transition` as a controlled primitive/reference while building a global block-streamed schedule that prepares each deck once and sums it onto one timeline. `set_render.render_set_plan` repeatedly mixes the already rendered prefix and reports compounded attenuation; that behavior must be removed from the customer path before stable whole-set quality is claimed.

Generate one final gain/headroom policy for the whole set, then verify actual WAV sample count, finite audio, channel format, decoded levels/true peak and every source digest. Protect the requested ending and account for effect tails before rendering. Preserve failures and successful intermediate artifacts so resume does not hide an earlier error. Confirm a complete automatic 20-track run on this PC under measured disk/memory/runtime limits before describing the example as supported.

### R3/R4 — Let evidence control instructions and technique choices

Parse optional supported natural-language requests into source-linked constraints; store original text, parsed meaning, resolution status and compliance evidence. For “switch after the second chorus,” identify the recording, the second verified chorus interval and the requested handoff semantics. The default handoff means the incoming track becomes predominant after the protected chorus ends; an overlap may start earlier only if the protected phrase remains intact. Perceived predominance is separate from equal fader controls. Unsupported/ambiguous instructions remain unresolved and block a claimed successful constrained mix; the engine can report a concrete supported reformulation without asking the absent development user to label music.

Define a technique registry with prerequisites, source ranges, parameter bounds, automation, expected artifacts and actual-output checks. Scratching needs band-limited variable-speed/cue motion, rhythmic crossfader gestures and suitability evaluation; the existing linear cue trajectory alone does not meet this requirement. No single technique is forced onto every genre. Train/evaluate the transition assessor against independent references, compare its choices against fixed bass-swap and fade-only baselines, and revise within an explicit local compute budget. Missing evidence cannot win by becoming a zero penalty.

### R5/R7 — Close understanding and artistic gates with independent evidence

Prioritize analysis gaps by their observed effect on the delivered set: phrase cuts/chorus failures, vocal conflicts, drifting timing, bass/harmonic clashes and unsuitable technique choices. Then close the remaining B03–B12 understanding gates, including individual instrument identity/activity, notes/expression, roles/development, lyrical meaning and energy/tension. Every branch needs an operational contribution or a documented explanatory output and a matching reference evaluation; adding more disconnected pilots is insufficient progress toward release.

Separate development/calibration data from recording-family-held-out evaluation. Freeze model, all source modules, policies, metrics, splits and pass thresholds before predictions. Preserve failures in denominators and show results by language/tradition/recording condition. Reused pilots, training-overlap references and unannotated portions cannot become held-out truth. Use independently sourced transition/set judgments or licensed evaluations for artistic validation. If suitable judgment data cannot be acquired, record that R7 remains open while continuing technical and coverage work. The developer/customer is not required to listen and coach.

### Resource coordination

Independent read-only review, reference audits and separately owned lightweight components can run in parallel. Serialize model inference, heavy rendering and full-suite runs on this 16 GB CPU machine. Retain current 3 GiB default process-tree budget and 256 MiB available-memory floor; a resource failure is evidence, not permission to weaken guards or terminate unrelated programs. Existing per-worker deadlines remain task-specific. Establish a complete-job deadline and disk preflight from measured R1/R2 runs; publish measured performance instead of inventing a completion time. Raise current file/output limits only with new boundary/resource evidence.

Apply one owned-job supervisor to both the customer interface and the public CLI before promoting comprehensive automatic workers. The current core `create_mix` API delegates hard supervision to its caller; the development interface and experiments provide wrappers, while direct CLI supervision still needs closure. A shared deadline must span all sources, optional branches, candidate rendering and export. Typed source/provenance/resource stops must remain fatal across branch boundaries; only explicitly identified model-local failures may become partial evidence. Polling sampled PID/birth pairs verifies observed processes, not every possible transient descendant. The Windows containment audit and matching-owned lifecycle tests must close that distinction before claiming guaranteed whole-job cancellation. Retain measured-resource and hard-containment guarantees separately.

## 6. Common acceptance and operating rules

Every step records the question answered, output schema, method/model/version, source transformations, tested coverage, numeric and subjective uncertainty, local resource use and failure behavior. Keep original recordings untouched and all derived files traceable. Re-run relevant checks after implementation changes; document-only revisions do not require audio tests.

For measured tasks, use independent references and explicit units/tolerances. For interpretation and artistry, retain ambiguity and use externally sourced human/research judgments where available; no universal objective “best DJ” score is assumed. Reference acquisition is development work, not the customer's responsibility.

Before installing large models or expanding corpora, record download/storage size, peak RAM, estimated runtime and applicable use/access terms. Existing small-pilot quantities do not establish training needs. Candidate choices and calendar/budget estimates follow the inventory and local benchmarks; this plan makes no invented delivery or training-size promise.

## 7. Documents and traceability

- [CAPABILITIES.md](docs/CAPABILITIES.md): complete capability checklist mapped to build steps and evidence.
- [PRODUCT-ACCEPTANCE.md](docs/PRODUCT-ACCEPTANCE.md): customer requirements, observable product gates and release/feature traceability.
- [VOCALS-LYRICS-INSTRUMENTS.md](docs/VOCALS-LYRICS-INSTRUMENTS.md): detailed B04–B06 requirements.
- [DATA-PLAN.md](docs/DATA-PLAN.md): task-specific corpus and evaluation plan.
- [RESEARCH.md](docs/RESEARCH.md): sources actually checked and unresolved research.
- [SCHEMA.md](docs/SCHEMA.md): implemented v0.2.0 musical-map contract, additive branches and separate performance records.
- [PROGRESS.md](docs/PROGRESS.md): historical and ongoing implementation evidence.
- [README.md](README.md): running the local analyzer and experimental transition tools.

Historical mapping: M0/M1 -> B00 plus continuing B01 research; M2 -> B03/B08; M3A -> B04; M3B -> B05; M3C -> B06/B10; M3D -> B04/B07; M4 -> B12; M5 -> B13–B16. New explicit advanced work is B09–B11.

## 8. Immediate implementation work

1. Finish the frozen real analyzer voice-report replay after the already passed query/fusion/report software gate. Preserve the default lyric gate: the dedicated detector's guitar false passes and French misses require independent policy evaluation.
2. Verify the installed R0 request/job contracts and public orchestrator through the real whole-set path. Acceptance requires only tracks and total duration. An explicit caller-authored passage manifest is not the target input.
3. Exercise the installed R1 regular-pulse planner on complete real two-/three-track requests, then the twenty-track scale case, retaining actual resource failures. Expand its bounded passage/order/technique policy with evaluated evidence; do not defer whole-set work behind unrelated detector pilots.
4. Verify R2's installed global schedule and measured headroom publication across actual sets; add full tail accounting as techniques are connected. Bind every performance decision to source evidence and retain actual-output checks.
5. Pursue R3 chorus/phrase/voice references and instruction handling in parallel with product plumbing, then R4 technique selection/revision and R6's local interface. Close R5 understanding gaps and R7 independent quality gates continuously against complete delivered sets.

Runtime/map schema remain 0.9.0/0.2.0. The current recorded integrated checkpoint is 1,062 tests before subsequent true-peak publication and staged interface/scratch work. Dedicated voice streaming already completed the whole 216.55525-second source in 27.015 seconds at 234.160 MiB sampled peak RSS; repeating a resource-only full-song probe is not the next product-critical task. Full B00–B16 and R0–R7 remain unfinished. Historical checkpoint detail is retained in PROGRESS.md and BUILD-*.md rather than treated as current plan status.

## Current intro-first implementation checkpoint — 13 October 2026

The immediate build has a connected `prepare-intro` command; see
[usage and qualification boundaries](docs/INTRO-PREPARATION.md). It preserves
source drum timbre/groove, repeats the same low-melody four-bar donor into eight
bars, restricts the fill/pickup to the final bar, and retains the post-cue original
body. Cue selection is separate from donor stability and refuses late opening
cues. These are verified construction behaviors, not professional acceptance.

The next required gate is independent review admission on approved natural
audio and scope-matched controls. RoEx application approval is pending; the
bounded100-free-credit authorization does not authorize a purchase. Technical
mix analysis cannot replace DJ phrase/harmony/vocal judgments. Retain the failed
Gemini pilots and source/reference knowledge gaps in their denominators. Do not
activate body remakes or claim an expert judge from transport tests or marketing.
The following gate remains the three-song second-chorus demonstration using
qualified intros,4–8-bar overlaps, no vocal collision, bass exchange and bounded
tempo movement. None of these wider musical gates is completed by the intro CLI.


### Added source-entry rule — 14 October 2026

Default intro remakes enter the first supported vocal phrase, preserving
source word timing and near-barline pickups. The vocal-stem activity hypothesis
and bounded pickup rule are now executable; their musical/voice qualification
remains open. Do not confuse a detector threshold with a verified first word.
For future two-deck rendering, outgoing vocal activity and effect tails must
end before the retained incoming pickup. This is part of the vocal-exclusive
transition gate, not a guarantee supplied by the new intro command.

### Detailed production decisions and local level gates — 14 October 2026

Use [docs/PRODUCTION-KNOWLEDGE.md](docs/PRODUCTION-KNOWLEDGE.md) as the detailed
decision specification: 29 rules covering musical time, stems/EQ, low-end
ownership, phase/mono, levels/dynamics, effects, mastering/export and genre
limits. Every rule identifies context, evidence, action, verification and
exceptions. A written rule is not automatically active or musically qualified.
The implemented intro scope now includes broad accompaniment admission,
source-drum final-bar lift, passage loudness matching and continuous saved-WAV
M/S/true-peak gates. Mamma Mia's local output and the 245-pass scoped integration
are recorded in docs/PROGRESS.md. Professional reviewer calibration and the
three-song integrated demonstration remain open; no CI/merge clearance is
inferred from this milestone.
