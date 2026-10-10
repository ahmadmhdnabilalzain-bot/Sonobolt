# DJAI product acceptance and requirement traceability

Revision 3, 10 October 2026. This is the observable product contract for the user's full request. [PLAN.md](../PLAN.md) defines the delivery sequence and B00–B16 domains; [CAPABILITIES.md](CAPABILITIES.md) defines analysis outputs. Planned names and thresholds are requirements, not claims that they are installed or have passed.

The customer supplies recordings and the total duration, may add instructions, and receives a finished local DJ mix. The engine chooses order, passages, transitions and controls. The target includes comprehensive music understanding and expert artistic choices. A usable technical pilot is an intermediate result; it does not complete the target.

## Customer request and defaults

The mandatory fields are local audio files and positive finite total duration. Optional instructions can specify protected phrases/choruses, track order, inclusion, style or technique where supported. The interface must not require per-track durations, cue points, BPM, key, stems, beat grids, genre labels, model choices or a paid API key. Internal analysis and candidate review run automatically.

The initial bounded release targets 2–20 usable recordings and output up to 1,200 seconds, matching current explicit renderer limits. Current input validation supports bounded recordings up to 20 minutes and 2 GB; these bounds must be exercised through the new public path before they become a product guarantee. Expansion remains planned and needs resource evidence. A 20-track example is a required end-to-end acceptance case, not established by having a list-length check.

Default interpretation includes every usable recording in a substantive passage, permits automatic order, and avoids gratuitous repetition. A stable policy sets minimum audible passage/content bounds and permissible loops before evaluation; token-length appearances do not count as useful inclusion. Invalid or duplicate inputs receive explicit handling. Exact duplicated content must not be silently presented as an independent song. Required content takes priority over inferred stylistic preferences.

Duration is the final playback timeline including overlaps, stretched excerpts, loops and retained effect tails. WAV/FLAC must contain exactly `round(requested_seconds × output_rate)` frames. Compressed export may be offered only after decoded delay/padding behavior and a format-specific playback tolerance have been tested and published. The engine cannot silently change duration, discard a required song or fill a shortfall with arbitrary silence.

## Requirement map

| Requirement | Observable acceptance | Capability domains | Integrated release |
|---|---|---|---|
| P01: files + duration only | Fresh public request without order/cues/metadata produces automatic plan, verified audio and a usable local result | C00/C01/C20/C24; B01/B02/B12/B16 | R0–R2, R6 |
| P02: complete collection | Two-, three- and twenty-track cases preserve all required input identities and minimum content; inclusion is measured in rendered output | C24; B16 | R1/R2 |
| P03: simultaneous DJ blending | Selected blends contain independently audible source contribution from both decks; beat/phrase fit and EQ/bass movement match controls | C02/C03/C21/C22; B03/B13/B14 | R1/R2/R4 |
| P04: quick and smooth transitions | Every transition occupies 4–8 complete supported musical bars, including overlapping effect returns; no forced gap, unintended click, drift, tail truncation or broken protected phrase. At most one track contributes vocals throughout the transition | C11/C19/C21–C23; B08/B11/B13–B15 | R3/R4/R7 |
| P05: effects and turntablism | Registry executes and chooses filters, bass swaps, loops, cuts/drop swaps, vocal teasing, stem-aware blends, echo/delay/reverb and rhythmic scratch gestures; suitability is checked | C22/C23; B14/B15 | R4/R7 |
| P06: second-chorus instruction | On independently labeled examples, resolved track/second chorus/end and actual handoff comply; no-chorus, ambiguous and infeasible cases give truthful status | C11/C19/C24; B08/B11/B16 | R3/R7 |
| P07: other optional instructions | Supported wording becomes versioned typed constraints; original text, resolved meaning and final compliance are retained; unsupported meaning is explicit | C16/C24; B10/B16 | R0/R3/R6 |
| P08: vocals/acapella/instrumentals | Time-aligned singing/speech/non-lexical/backing voice and accompaniment evidence; authentic vocal-only, instrumental, mixed, silence and uncertain regions differentiated on references | C04/C05; B04 | R3/R5 |
| P09: lyrics in any language | Original-script lines/word timing and separate language hypotheses; Arabic/RTL, singing, dialects and code-switching evaluated; non-lexical/unclear/unsupported output does not become invented text | C06/C07; B05 | R3/R5/R6 |
| P10: individual instruments | Simultaneous identities/activity, entrances/exits and family alternatives; oud/qanun/ney/darbuka/riqq included as required coverage work; extraction quality assessed separately | C05/C08; B04/B06 | R5 |
| P11: timing and groove | Beats, bars, meter/local tempo, half/double interpretations, accents/swing/layered rhythm and no-reliable-pulse regions; no forced four-beat constant grid | C02/C03; B03 | R1/R3/R5 |
| P12: melody/harmony/tuning | Local melody/bass/chord/tonal movement and ambiguity; supported non-Western/modal/maqam-related representation has its own evaluation | C09/C10; B07 | R5 |
| P13: structure/hooks | Phrase/section/recurrence/occurrence relationships, functional labels where verified, hooks/pickups/endings and no-chorus forms | C11; B08 | R3/R5 |
| P14: individual notes/expression | Supported polyphonic notes/onsets/durations/bends, articulation/vibrato/ornaments/microtiming with source/polyphony limits and independent errors | C12/C13; B09 | R5 |
| P15: musical roles/development/meaning | Time-linked lead/bass/accompaniment/texture roles, motifs/call-response/variation, lyrical themes/emphasis and tradition-specific conventions with alternatives | C14–C16; B10 | R5 |
| P16: energy/tension/production/events | Gain-independent interpretation separated from levels; build/release/arrivals, texture/stereo/tails and editable gaps/fills/breaks with measured boundaries | C17–C19; B11 | R3/R5 |
| P17: integrated understanding | All required branches bind the same source timeline, retain contradictions/unknown coverage and actually inform or explain performance choices | C20/C21; B12/B13 | R3/R5 |
| P18: autonomous expert choices | Bounded generation/render/assessment/revision selects techniques and set arc without customer sample selection; independent quality gates exceed declared weak baselines | C21–C24; B13–B16 | R4/R7 |
| P19: duration/export | Exact canonical sample count, playable stereo export, verified decoded metadata/hash and constraint accounting including tails/tempo/overlap | C01/C22/C24; B02/B14/B16 | R2/R6 |
| P20: local unattended operation | Job survives permitted restart/resume, cancels cleanly, honors CPU/RAM/disk budgets and fails truthfully; no required network/audio upload/API during a customer request | C00/C01/C24; B01/B02/B16 | R0/R2/R6 |
| P21: independent development | Reference acquisition/evaluation is developer work; customer is never required to rate samples, label tracks or coach the engine | C00/C23; B01/B15 | Every release |
| P22: prepared instrumental entry for every track | Every uploaded track has a source-bound instrumental entry. Verify and reuse a suitable existing intro, or select eight supported bars from the same track and derive aligned accompaniment without its vocal contribution. Enter original material on a supported phrase/beat boundary, retain original and derivative identities, and qualify residual vocals. An eight-bar prepared asset does not waive P04's 4–8-bar transition or vocal-exclusivity policy | C02/C04/C05/C11/C19/C22–C24; B03/B04/B08/B11/B14–B16 | R3/R4/R5 |
| P23: gradual local tempo progression | Nearby tracks share instantaneous tempo and beat phase during a blend, with gradual approach and incoming return to natural tempo afterward; 90/92 converge to 91 then return incoming to 92. Distant pairs cannot be continuously blended; compatible intermediate tracks permit a 70-to-130 set progression | C02/C03/C21–C24; B03/B13–B16 | R2/R4/R7 |

Every row is required full-scope work. A coverage limitation stays visible and prevents a corresponding broad claim. Simply returning `unknown` for all examples does not satisfy an understanding requirement. Acceptance must measure useful supported coverage as well as error and abstention.

## Technical acceptance gates

These gates are deterministic release criteria. They establish control correctness and product behavior, not artistry.

| Gate | Check and pass condition |
|---|---|
| T01 request autonomy | Public path accepts files + duration without manual passage metadata; 2-, 3- and 20-input requests reach playable verified export on feasible supported fixtures |
| T02 exact timeline | Lossless output sample count equals rounded target exactly; source/tempo/loop/overlap/tail accounting reconciles with the schedule; every event is finite and within source/output bounds |
| T03 source integrity | Every input hash remains unchanged before/after; derived identity/provenance is separate; changed-input jobs reject/replan rather than publish stale success |
| T04 renderer isolation | Independently tagged/frequency-isolated deck fixtures prove both source contributions and programmed EQ/low-band exchange; automation is identical across block sizes within declared DSP tolerance |
| T05 timing execution | Synthetic known-marker controls retain the existing 20 ms pulse-placement operational guard; real estimated-beat accuracy is scored separately against annotations |
| T06 global gain | Unaffected early source audio does not become progressively attenuated solely because later tracks are added; one set-level gain policy is recorded; no nonfinite output or clipped decoded samples |
| T07 headroom/export | Proposed initial release gate: measured final true peak ≤ −1 dBTP under a fixed independent measurement configuration, with an implementation tolerance fixed before testing; a sample-peak-only check cannot satisfy this gate |
| T08 edits/effects | Known trajectories verify each advertised technique, loop seams, anti-aliasing/control continuity and full tail accounting; failure in a preview remains visible and triggers bounded alternative selection |
| T09 content protection | On known protected intervals, no scheduled cut/removal violates protection; overlap/handoff semantics are recorded and verified; no forced truncation or silent omission repairs infeasibility |
| T10 failure contract | Invalid file, missing model, insufficient memory, timeout, impossible duration and unresolved mandatory instruction produce actionable non-complete outcomes; no partial plan/audio is labeled complete |
| T11 recovery | Cancel/restart at every persistent stage preserves valid work, releases owned processes/files and verifies inputs before resume; final publish is atomic and source outputs remain separate |
| T12 offline/privacy | After explicit model setup, a complete request runs with network disabled and no API key; no request path sends audio or calls paid inference; local storage location verified outside OneDrive |
| T13 local scale | Fresh complete 20-track request under frozen PC/runtime/budgets records elapsed time, process-tree peak RSS and disk use; no guard weakening, unrelated app termination or hidden truncation |
| T14 usable interface | File input, total duration, optional instruction, Generate/progress/cancel and local audio save/download work; a fresh user can generate without opening JSON or choosing a detector |
| T15 generated intro execution | Independently known meter/bar/phrase and aligned-stem fixtures yield exactly eight bars of the correct incoming accompaniment; vocal contribution is excluded, source/derivative lineage and reconstruction checks hold, seam and original-entry phase are measured, incoming bass begins reduced and outgoing full-deck gain reaches zero |
| T16 variable clock execution | Genuine pitch-preserving render follows admitted tempo curves, maintains shared tempo/phase across overlap, gradually returns incoming to native tempo and reconciles source consumption plus derived-intro playback to exact final frames; word/note/protected intervals are checked through the actual variable clock |
| T17 transition length and vocal exclusivity | A connected multi-track request prepares instrumental entries for every input; independent bar landmarks verify every actual transition spans 4–8 whole bars. Final-audio evidence establishes at most one track's vocal contribution throughout each transition, including backing/nonlexical voices and wet tails. Silence, absent word estimates or excluding a named stem alone cannot pass the positive gate |

DSP tolerance values must come from documented numerical behavior/independent references and be frozen before gate execution. The new global renderer measures raw and published oversampled peak with FFmpeg EBU R128, chooses one gain against a −1.15 dBFS measurement target and requires final reported peak ≤−1.1 dBFS. Its 0.1 dB summary precision and finite oversampling are explicit. One analytic intersample-overshoot waveform passed real scanner verification; complete-set/export coverage and a fresh combined gate after this addition remain pending. Earlier explicit renderers still have their separately declared sample-peak policies. A cut, scratch or drop swap may occur inside the declared transition window; technique selection cannot waive the user's mandatory 4–8-bar window or vocal-exclusivity rule. [INSTRUMENTAL-INTRO-POLICY.md](INSTRUMENTAL-INTRO-POLICY.md) defines the distinction between prepared intros and transition length.

## Music understanding and instruction gates

M01 evaluates each C02–C19 branch separately with the appropriate timing, confusion, text, note or perceptual metric. Include false positives, missed events, supported coverage, unknowns and complete-file failures. Do not combine Arabic speech, Japanese singing, French vocables and guitar controls into one all-language accuracy number. Original-script CER/WER and language identification are separate; frame-level activity claims need interval truth, not only clip labels.

M02 evaluates automatic passage/sequence decisions against independent known constraints and rendered overlaps. Include drift, conflicting leads/vocals, bass crowding, inappropriate stretching, protected phrase endings and candidate failure recovery. The planner's estimated beat residual is separate from measured rendering placement and annotation-relative rhythm accuracy.

M03 evaluates instruction compliance on recording-matched section annotations with occurrence/end truth, alternate valid segmentations and adversarial no-second-chorus cases. Count unresolved instructions and abstention as incomplete constrained requests, not successful compliance. Include contradictions such as all-track inclusion + protected choruses + a duration too short to contain them. The system must explain the actual conflict and feasible alternatives while preserving requested intent.

M04 evaluates the Arabic/tradition coverage explicitly: Arabic singing and speech, tested dialects/scripts, code-switching, listed instruments, varied rhythmic forms, non-Western tuning and live/performance editions. Token vocabulary and two Arabic speech examples do not meet this gate. Other language/style coverage must have the same explicit ledger. Arbitrary supported audio can be ingested without inventing unsupported musical labels.

M05 evaluates error propagation in the complete product: corrupted/missing/contradictory branch evidence must cause conservative operation choice, an explained incomplete request or safe fallback whose delivered quality is measured. A detector score is not a calibrated probability, and low voice evidence is not proven instrumental audio. No inference of performer intention, listener emotion or audience familiarity is factual without external evidence.

Numeric music thresholds, acceptable abstention/coverage and strata must be fixed in a release evaluation manifest before held-out predictions. Initial development results may inform those thresholds, but the same examples cannot then be called untouched validation. A release cannot be marked complete while these values or required evaluation strata remain unspecified.

## Artistic quality and automatic revision gates

A01 compares automatic transitions against a declared fade-only baseline, a fixed bass-swap baseline and available expert/reference transitions under matched source passages and loudness. Measure continuity, rhythm/phrase handling, clash/artifact incidence, appropriateness and preference where independent judgments exist. Distinguish quick clean cuts, long blends and turntablist routines; one pooled score cannot establish all techniques.

A02 checks whether the automatic assessor agrees with independent judgments and whether its revision improves outputs on recording-family-held-out cases. Save every candidate, actual render checks, selected policy and failure. A candidate should not win because missing evidence is counted as zero conflict. Include ablations so claims of improved understanding are tied to actual behavior.

A03 evaluates whole sets: track/section variety, repeated technique monotony, continuity, set arc, protected content, duration and musical suitability. Two good transitions do not establish a good twenty-track performance. Independent reference/judgment sourcing belongs to development; the user does not need to listen and provide instructions.

“Best DJ in the world” is the quality ambition. Competition superiority cannot be verified by a unit test or one objective score. R7 requires a documented independent comparison protocol, adequate group/genre/technique coverage, uncertainty and known failures; broad superiority claims remain unearned unless the comparison directly supports them. Suitable reference rights/access and judgments are real dependencies to resolve, while implementation proceeds.

## Current evidence and precise gaps

| Existing evidence | What it supports | What remains open |
|---|---|---|
| `render-set-plan`, integer allocator, real 45-second output | Caller-defined contiguous passages can produce exact 44.1 kHz length | Automatic sections/order, variable transforms/overlaps, global gain, protected content, product request/UI |
| Explicit two-deck renderer and three real candidate renders | Overlap/bass control execution and technical artifact checks on these sources | Independent artistic quality, full technique registry and a validated winner/revision |
| 901-test streaming integrated snapshot | Technical behavior covered at that source snapshot | Later edits need verification; count is not all-feature musical acceptance |
| Dedicated detector: 6/8 accompanied clips, 6/6 solo voices, 2/2 Arabic speech; 2/4 guitar false passes | Bounded development confusion and faithful local execution | Interval/general vocal classification, Arabic singing, safe lyric-gate promotion |
| Full 216.55525-second voice run, 27.015 seconds/234.160 MiB | Complete bounded source processing and resource feasibility on one recording | Full-song frame truth and performance across conditions |
| Turbo local lyrics, Japanese paired tests, eight Jam-ALT clips | Optional local backend and measured narrow outcomes | Multilingual singing/code-switch/dialect accuracy and failed vocal-gate omissions |
| OpenMIC20 held-out profile and world-instrument similarity pilots | Vocabulary-specific recall/false-positive tradeoff and similarities | Broad/fine identity/activity and required Arabic instrument coverage |
| Trained section candidates with poor/mixed chorus comparisons | Structure candidate infrastructure | Reliable second-chorus identification, occurrence matching/end and musical instruction fulfillment |
| Cue corpus without matching music and source-bound word/note helpers | Annotation semantics and bounded cut/overlap observations | Expert cue accuracy, complete phrase protection and artistic choice |

Evidence details are in [PROGRESS.md](PROGRESS.md), [VERACITY-VOCAL-COMPARISON.md](VERACITY-VOCAL-COMPARISON.md), [VERACITY-STREAMING-PROBE.md](VERACITY-STREAMING-PROBE.md), [JAM-ALT-PRODUCTION-COMPARISON.md](JAM-ALT-PRODUCTION-COMPARISON.md), [INSTRUMENT-PROFILE.md](INSTRUMENT-PROFILE.md) and [CANDIDATE-COMPARISON.md](CANDIDATE-COMPARISON.md). These artifacts are development evidence, not hidden completed gates.

## Completion record

Each release manifest must list requirements exercised, immutable request/source/model/code identities, plan/schedule, actual output, resource budgets/results, all failures/unknowns, independent reference provenance and passed/pending acceptance gates. One coordinator verifies integrated results after shared changes. Freeze the complete source inventory during experiments because cache identity includes every source module.

The full request is complete only when P01–P23 are implemented within explicitly evaluated coverage, T/M/A gates pass for the declared release, and the local customer flow delivers the verified performance without mandatory coaching. Missing research features, a blocked judgment dependency or an unvalidated chorus system remain unfinished work. Stop conditions follow the standing preference: user pause/cancel, actual completion, a genuine exhausted blocker or platform execution limit; passing a pilot is a checkpoint for continuing.
