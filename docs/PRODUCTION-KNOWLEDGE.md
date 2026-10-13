# Audio production, mixing and mastering decision manual

Reviewed: 14 October 2026. Scope: DJAI intro preparation and the proposed automatic DJ mix workflow.

## Authority and current qualification

This is an operational decision manual: it specifies what evidence an audio decision needs, what the engine should do with that evidence, and how the saved result should be checked. It is not a claim that the engine has the judgment of a professional producer, mastering engineer or competition DJ. Reading this file does not train model weights, activate a runtime rule or establish perceptual quality.

The current priority is a clean eight-bar instrumental intro, a musically timed handoff to the first vocal phrase, and preservation of the original song after that cue. Source-derived melody admission and a restrained final-bar transition cue are being developed within that boundary. Decisions about remaking the remaining song body require stronger song-specific evidence. Adding a kick throughout every song is not the standing policy: a drum-free passage can be intentional and essential to the song's identity.

There are three different kinds of authority in this manual:

1. **Project requirements:** the user requests repeated, relatively unobtrusive instrumental intros, source-derived rhythmic identity, vocals entering after the intro, and future 4–8-bar transitions finishing the outgoing second chorus without competing vocal phrases.
2. **Measurement definitions:** identified standards or manufacturer documentation define meters and processor behavior. They do not define universal artistic choices.
3. **Proposed engineering policies:** the evidence/action/verification rules below translate the product requirements into decisions. They require implementation and calibration before being called active or qualified.

All numerical project thresholds, gains, search limits and effect ceilings are engineering choices unless explicitly identified as a standard's definition. A heuristic score is not a probability. No threshold can turn absent evidence into verified absence of vocals, dissonance or audible artifacts.

## Decision record required for every edit

Each automatic edit should carry an auditable decision record with:

- Original file digest, canonical decode digest, sample rate, channels and source time origin.
- Exact affected source and output frame ranges, grid/downbeat evidence and any uncertainty or competing anchors.
- Context: arrangement role, active voice, low-frequency ownership, local dynamics and intended destination.
- Alternatives considered, selected action, bounded controls and reason for rejecting alternatives.
- Measurement method, implementation/configuration identity and applicable evidence coverage.
- Saved-WAV and encoded-delivery checks, with technical findings separate from musical judgments.
- Explicit unsupported or unqualified fields. A completed render is not an approved musical performance.

The Analyst calculates evidence, the Selector proposes an edit, the Critic checks applicable requirements, and the Renderer executes the accepted control schedule. These are responsibilities rather than proof that three LLM prompts improve judgment. Independent measurements and output inspection must constrain all of them. A critic that sees only a plan cannot detect all artifacts introduced by rendering.

## 1. Musical time, cue points and arrangement

### T1 — Count from a supported musical downbeat

**Context:** A file can begin with silence, a sweep, a vocal pickup or a partial measure. File time zero and the first transient are not automatically bar one.

**Evidence:** Use observed beats, downbeat hypotheses, supported meter and local inter-beat intervals. Record a pickup or contradictory first anchor rather than hiding it. Tempo without downbeat evidence is insufficient to label bars.

**Action:** Separate the source-entry decision from selection of a stable donor loop. Locate the supported opening or vocal bar under the requested policy; use a different later passage for the donor if needed. Refuse unsupported entry rather than silently skipping a large part of the song.

**Verification:** Show source and output frame mappings; inspect the grid around the pickup and the first several counted bars. Test irregular opening anchors and late donor passages independently.

**Exceptions:** Free-time openings, meter changes or insufficient downbeat evidence require an unsupported result or a qualified alternative. Eight bars is a musical count, not an assumed fixed number of seconds.

### T2 — Match local clocks without erasing the groove

**Context:** Equal average BPM does not guarantee aligned beats. Live drums can drift; swing and syncopation are intentional timing, not errors to quantize away.

**Evidence:** Inspect local beat trajectories, bar starts, onset placement and half/double-tempo alternatives across the actual proposed overlap. Measure accumulated phase error, not only the BPM label.

**Action:** Prefer nearby tempos and a bounded shared overlap tempo when the transformation is supported. Preserve the source kick pattern and relative microtiming. A future tempo ramp should be continuous, with pitch behavior declared and a gradual return to the incoming song's tempo.

**Verification:** Check beat correspondence at the beginning, middle and end of the overlap and the rendered audio for transient smearing. Inspect whether processing changes pitch or vocal formants.

**Exceptions:** A genre-specific half-time interpretation needs evidence. Do not automatically force distant tempos into a long blend or treat a metronomically corrected file as more musical. Ableton distinguishes tempo interpretation, warp anchors and different time-stretch methods; it also describes setting the first supported downbeat explicitly. [Ableton Live 12 warping manual](https://www.ableton.com/en/live-manual/12/audio-clips-tempo-and-warping/).

### T3 — Repeat a coherent donor phrase

**Context:** An intro is a mixing surface. A new strong melody halfway through it can force a competing musical statement.

**Evidence:** Compare complete four-bar passages using local rhythm stability, drum/bass activity and accompaniment prominence. Examine whether a fill or harmonic change makes the loop boundary distinctive.

**Action:** Repeat the same source four-bar groove twice for the requested eight-bar intro. Keep donor melody restrained. Retain the song's actual rhythmic samples and hit positions; do not replace its groove with regularly spaced arbitrary kicks.

**Verification:** Check sample identity of the repeated base phrase, boundary behavior and bar count. Evaluate the final-bar effect separately from the underlying repeat.

**Exceptions:** The lowest OTHER-stem RMS is only a proxy for unobtrusive accompaniment; it can contain a loud short melodic event or vocal leakage. A metrically stable loop may still have an unsuitable harmonic or rhythmic boundary.

### T4 — Target the first vocal phrase without cutting its pickup

**Context:** The desired ninth bar begins the song's vocal section. Singing may start slightly before its counted downbeat.

**Evidence:** Combine separated-voice activity, onset refinement and the local grid. Lyrics/word boundaries provide a different kind of evidence where available. Mark a stem-amplitude onset as an estimate rather than a verified first word.

**Action:** Select the supported vocal-phrase bar and preserve a bounded pickup in the end of bar eight. Protect that pickup from accompaniment subtraction or effect tails. Future mixing must finish outgoing vocals, including audible delays or reverbs, before this pickup.

**Verification:** Check original source/output vocal timing and the exact protected tail. Test early soft singing, breaths, percussion leakage, late vocal entry and ambiguous bar assignment.

**Exceptions:** Instrumental songs have no first vocal bar. Return a clearly named instrumental/opening policy rather than hallucinating vocals. A requested clean intro can require skipping the original instrumental opening, but should never silently discard earlier actual singing.

### T5 — Complete the handoff on the same timeline

**Context:** A concatenated sweep, silence and song start can sound like separate objects. A numerically adjacent join can still make a sudden timbral jump.

**Evidence:** Track the exact final-bar range, retained source preroll and cue. Inspect component admission, sample discontinuities and local level changes around the rendered seam.

**Action:** Put the transition gesture inside the final intro bar and end it at the incoming cue. Admit the source accompaniment gradually before the cue. Append original body samples immediately, without inserted waiting frames.

**Verification:** Require zero inserted-gap frames and the declared mapping, plus independent measurements from saved audio. Check broad accompaniment gain reaches unity before a protected vocal pickup and the body remains unchanged.

**Exceptions:** An intentional original rest is not an inserted gap. Do not remove that rest merely to make an amplitude plot continuous. A short anti-click fade is not a substitute for a bar-scale musical transition.

### T6 — Protect arrangement and semantic identity

**Context:** Energy can come from anticipation, rhythm, vocal delivery or contrast. Constant percussion and maximum level can flatten a song.

**Evidence:** Examine the role of the passage: opening, verse, chorus candidate, break, drop, pickup or outro. Structural novelty and repetition alone do not establish these semantic labels. Compare actual drum/bass activity and vocal phrasing.

**Action:** Preserve the original body in the current intro workflow. For future remakes, propose only the smallest supported arrangement change. Keep instrumental support under one lead voice and avoid stacking unrelated lead melodies.

**Verification:** Check that hooks, lyrics, intentional pauses and rhythmic identity survive. A proposal must state the content it removes, repeats or transforms and why that is justified.

**Exceptions:** A separate requested remix may intentionally change identity; it needs a different contract. Current unsupported second-chorus identification must not be converted into an arbitrary timestamp called the second chorus.

## 2. Stems, spectrum and low-frequency ownership

### S1 — Treat separation as an estimate

**Context:** A broad stem is an inferred mixture component. DRUMS is not an isolated kick, and OTHER is not an isolated melody.

**Evidence:** Require matching frame counts, channel layouts, sample rates, zero time origins and immutable source/model/stem digests. Measure canonical-minus-sum-of-stems residual over the actual edit region. Inspect leakage and artifacts where the decision depends on a particular source.

**Action:** Reuse aligned source stems. If changing one component, prefer retaining canonical PCM and applying the declared difference rather than unnecessarily replacing everything with reconstructed stems.

**Verification:** Test frame alignment, unchanged regions and residual-aware reconstruction. A zero residual establishes numerical reconstruction, not separation purity.

**Exceptions:** A stem with almost no energy can still contain intelligible words. Removing the designated vocal stem does not prove instrumental voice absence. Stem gain normalization or unreported offsets invalidate sample-aligned edits.

### S2 — Soften accompaniment entry without ducking the singer

**Context:** A clean low-melody donor may be followed by much stronger accompaniment in the original song's preroll.

**Evidence:** Compare actual preroll accompaniment level and spectral activity with the donor. Locate the protected vocal pickup. Use the exact preroll frame range consumed by assembly, not a different nearby bar timestamp.

**Action:** Admit broad OTHER with a smooth gain envelope: `canonical - (1 - gain) * OTHER`. Finish at unity and restore exact canonical samples through the protected tail and body. Preserve the canonical reconstruction residual.

**Verification:** Check envelope continuity, endpoint unity, exact protected-tail identity, first-seven-bar identity and post-cue body identity. Inspect the saved junction for renewed melody attacks or unexpected masking.

**Exceptions:** Leakage in OTHER can affect perceived voice or percussion. If the decisive melody starts only after the cue, a pre-cue fade cannot solve that attack while preserving every post-cue sample. Report that conflict instead of claiming the fade fixes it.

### S3 — Allocate the low end during an overlap

**Context:** Two full bass lines or kick/bass systems can produce excessive energy, cancellation or an unclear groove.

**Evidence:** Observe low-band activity, bass pitch where supported, transient placement and the actual filtered sum. Broad low-band ratios do not identify individual bass notes or kick fundamentals.

**Action:** Establish an outgoing low-frequency owner and a gradual handoff to the incoming deck. Keep incoming lows restrained at entry and reduce outgoing lows as incoming lows rise. End the outgoing full-band contribution within the required 4–8 bars.

**Verification:** Measure peak/headroom and low-band envelope through the overlap. Test component complements with the actual filter implementation; evaluate whether the rhythm remains audible on small speakers and mono reproduction.

**Exceptions:** Complementary control gains do not guarantee constant summed energy for unrelated signals. Percussive or bass-free passages may not require the same handoff. A first-order residual split is not a certified phase-matched crossover.

### S4 — Avoid spectral competition by role

**Context:** Two simultaneous melodies, vocals or bright percussion layers can obscure one another even without digital clipping.

**Evidence:** Compare local spectra and time-varying band activity alongside source roles. Establish which sound is supposed to lead. Spectral centroid or OTHER RMS alone cannot judge pleasantness or intelligibility.

**Action:** First reduce unnecessary simultaneous material. Then apply restrained level or band automation to the supporting component. Prefer source-aware cuts over indiscriminate high/mid boosts. Admit melody later than rhythm when that fits the phrase.

**Verification:** Inspect changes in the affected bands, vocal intelligibility and the rendered overlap at matched playback level. Check whether a proposed repair merely makes the whole mix quieter.

**Exceptions:** A sparse source can need its midrange to remain recognizable. Do not impose universal crossover frequencies, arbitrary EQ curves or blanket removal of all upper frequencies. The current intro's `.08` OTHER gain is an engineering preset, not a production standard.

### S5 — Evaluate harmony locally and respect vocabulary limits

**Context:** Key compatibility is a useful selection aid, but a global key label cannot describe every chord or every musical system.

**Evidence:** Use the actual overlapping tonal material, competing key/chord hypotheses and pitch changes caused by processing. Percussion-only sections and minimal tonal overlap should be distinguished from simultaneous full melodies.

**Action:** Prefer supported compatible tonal material, or reduce the competing tonal component. Refuse an unsupported confident harmonic verdict. Do not assign a Western major/minor wheel label to microtonal material by rounding pitches.

**Verification:** Keep the local pitch evidence and uncertainty with the proposed transition. Check the final render after any time/pitch processing.

**Exceptions:** Distant key labels do not prove every transition is dissonant; neighboring labels do not guarantee pleasant overlap. DJAI's current triad-template harmony candidates are restricted heuristics, not certified key recognition or a universal musical veto.

## 3. Phase, stereo image and mono reproduction

### P1 — Preserve time and polarity relationships

**Context:** Duplicate layers, filters and parallel processing can cause cancellation or comb filtering. Beat alignment does not establish waveform phase alignment.

**Evidence:** Inspect latency, sample offsets, polarity, local cross-correlation and frequency-dependent behavior in channels/components that share material. A single global correlation number can hide a local problem.

**Action:** Compensate declared processing latency before summing related paths. Do not randomly flip polarity, delay a deck or force correlation positive to improve one meter.

**Verification:** Compare dry reconstruction, filtered sums and relevant local frequency response. Test known in-phase, antiphase and delayed fixtures and inspect actual saved audio.

**Exceptions:** Two unrelated songs need not have matching waveforms. A correlation maximum is not permission to move musical onsets. Intentional stereo effects can exhibit negative correlation without implying a universally invalid mix.

### P2 — Check a declared mono fold-down

**Context:** A stereo headphone result can lose important content on mono playback or small speakers.

**Evidence:** Define the fold-down explicitly, such as `(L + R) / 2`, then compare band energy, lead voice and rhythm with stereo. Report silence/insufficient energy when correlation is undefined.

**Action:** Avoid adding unnecessary stereo widening to functional intros. If a new effect causes severe cancellation of critical content, reduce or remove it; preserve source stereo identity where possible.

**Verification:** Check mono signal energy and key content before/after the edit at matched level. Avoid treating the fold-down's different gain convention as an artistic energy drop.

**Exceptions:** Do not silently convert every original song to mono or fix unrelated source mastering. Current saved-audio seam checks do not establish mono compatibility; a dedicated checker is still required.

## 4. Levels, dynamics and loudness

### L1 — Keep units and purposes separate

**Context:** Sample amplitude, perceived loudness and musical energy describe different things.

**Evidence:** Report sample peak in dBFS, reconstructed true peak in dBTP, loudness in LUFS and relative loudness differences in LU. For a normalized amplitude `a`, peak dBFS is `20 log10(abs(a))`; zero amplitude needs an explicit silence representation rather than a finite fabricated reading.

**Action:** Use peak measures for numerical headroom, loudness measures for appropriate level comparison, and arrangement/spectrum/rhythm evidence for musical energy. Preserve channel-layout and mono interpretation in measurements.

**Verification:** Compare meter output with known calibration fixtures and record algorithm/tool version. Label existing legacy fields such as `true_peak_dbfs` according to the underlying measured quantity rather than silently assuming sample peak.

**Exceptions:** Equal LUFS does not mean equal bass balance, punch or excitement. LUFS is not a microphone sound-pressure reading. ITU-R BS.1770-5 defines programme loudness and true-peak measurement; it does not certify professional musical taste. [ITU-R BS.1770-5, November 2023](https://www.itu.int/rec/R-REC-BS.1770-5-202311-I/).

### L2 — Measure at the timescale of the decision

**Context:** A whole-track summary can hide a sudden loud final-bar sweep or a quiet vocal entry.

**Evidence:** Keep a local timeline and distinguish EBU momentary loudness, a 400 ms window; short-term loudness, a 3 s window; and integrated loudness over the declared programme/segment. M and S are not gated like integrated measurement. [EBU Tech 3341, 2023](https://tech.ebu.ch/docs/tech/tech3341.pdf).

**Action:** Use local observations around repeat seams, melody admission, effects and the handoff. Use integrated loudness for the defined overall output rather than as a replacement for those observations. Include pre/post context, not only a single sample or whole-file average.

**Verification:** Label every value with its interval and method. Ensure short windows have enough input; do not compare an incomplete 3 s observation to a valid one as if they were equivalent.

**Exceptions:** RMS snapshots are useful but are not LUFS. A brief naturally percussive transient can be appropriate despite a momentary rise. DJAI now has a continuous FFmpeg M/S timeline function alongside its whole-source summary scanner. Source digest and increasing clocks are checked, and incomplete initial windows are marked unavailable. Finite quiet M/S values below the integrated absolute gate are retained; the scanner masks its approximately −120.7 LUFS floor rather than applying the integrated −70 LUFS gate to M/S. A real quiet-tone regression verifies this distinction. Connecting these observations to qualified musical acceptance remains separate work.

The saved-intro handoff checker compares momentary loudness before the cue with a post-cue 400 ms observation, and short-term loudness before the cue with a post-cue 3 s observation. The current 3 LU allowable difference is an engineering policy, not an EBU artistic rule. It now restricts the before observation to the 120 ms preceding the cue and each after observation to the 120 ms following its specified target time, accommodating approximately 100 ms scanner updates. Missing local coverage fails rather than substituting a distant audible frame after silence. Sparse-timeline regressions cover refusal for remote before and after observations. Successful checks establish only the specified level-step behavior.

### L3 — Stage gain before adding processing

**Context:** Several individually valid sources can clip when summed. A limiter should not conceal an unsuitable arrangement or excessively loud effect.

**Evidence:** Measure original and intermediate peaks, sum peaks and component contribution in the actual overlap. Include negative samples, stereo channels and processing overshoot.

**Action:** Reduce unnecessary simultaneous content or excessive effect gain first. Reserve output headroom according to the delivery contract. Do not normalize the immutable song body merely to fit an intro overlay; refuse unsupported overlap headroom or create a separately authorized mastering derivative.

**Verification:** Scan saved PCM for finite samples and actual peaks, then verify true peaks separately. Keep attenuation and its affected interval in the receipt. The source-summary and temporal scanners now validate actual complete-source duration under a separate 2,700-second meter bound. A real 1,208-second WAV with a hot burst at second 1,205 verifies that the prior 1,201-second scan cap no longer hides an ending peak. This regression does not by itself prove every decoder, channel layout or maximum-duration case.

**Exceptions:** Floating-point audio can represent values above full scale, but delivery or playback conversion can clip. The initial intro base `.8` peak allowance and `.08` effect ceiling are engineering controls before subsequent reference-level matching, not universal mastering specifications or final absolute ceilings. The new passage-matching policy applies one static gain to base and effect, measures their sum and checks saved output true peak. Its approximately −1.1 dBTP publication ceiling and 0.3 LU match tolerance are project choices. An unchanged source body already above that ceiling conflicts with this policy and requires refusal or a separately authorized delivery treatment; it cannot be silently attenuated while claiming sample identity.

### L4 — Choose a delivery target explicitly

**Context:** Broadcast, streaming playback and a downloadable DJ mix can have different requirements.

**Evidence:** Obtain the actual delivery specification, source dynamics and anticipated encoding. EBU R128 is a broadcast normalization recommendation with a −23 LUFS programme target; that target is not a compulsory DJ music master level. [EBU R128, November 2023](https://tech.ebu.ch/docs/r/r128.pdf).

**Action:** Separate measurement from normalization. Set no generic DJ loudness target by borrowing a broadcaster's number. If a target is requested, specify its integrated loudness, peak ceiling, codec and intended scope before processing.

**Verification:** Measure the completed delivery and report whether the declared specification was met. Preserve an unmodified lossless preparation result when a separate mastered derivative is created.

**Exceptions:** Matching every song to one integrated number can disrupt intentional contrast and still leave unequal local entry levels. A service's current normalization policy is destination-specific and must be verified when used.

### L5 — Preserve punch by observing transients and crest

**Context:** A kick can be low in level, lack an attack, be masked, or arrive at the wrong time. Increasing its gain is not a universal repair.

**Evidence:** Compare attack timing, transient envelope, spectrum and local peak/RMS relationship. Crest factor is a peak-to-RMS measure over a declared interval; peak-to-loudness ratio is a different measure and must not be mislabeled.

**Action:** Diagnose timing and masking before changing dynamics. Preserve the song's own attacks in the donor. Compare against the same source groove or an appropriate level-matched reference, not a generic louder kick sample.

**Verification:** Measure original and edited attack envelopes with the same window and inspect whether the rhythm remains recognizable. Check that high-pass/filter processing has not removed the kick's useful punch.

**Exceptions:** Sparse material can have a high crest factor without a dynamics defect. A low crest value can be intentional in an already mastered source. No single crest threshold establishes a good or bad song.

### L6 — Prefer automation for predictable structural changes

**Context:** A known final-bar melody entry or deck handoff is scheduled; compression reacts to signal level and may affect unrelated elements.

**Evidence:** Establish the problematic component, interval and required gain behavior. Distinguish a sudden scheduled entry from excessive within-component dynamic variation.

**Action:** Use smooth source-aware gain automation for the scheduled admission. Use compression only when evidence supports a dynamics problem that automation alone cannot suitably solve. Declare threshold, ratio, knee, detector, attack, release, makeup gain and latency.

**Verification:** Compare level-matched processed and bypassed results; measure gain reduction, transient behavior, recovery and sidechain effects. Check preserved lyrics and rhythm.

**Exceptions:** Very fast attack can dull transients or introduce distortion; release behavior can be programme-dependent. Lookahead adds latency that must be accounted for. A manufacturer's processor settings describe its behavior rather than universal music defaults. [FabFilter Pro-C time controls](https://www.fabfilter.com/help/pro-c/using/timecontrols).

For a proposed compressor, **threshold** is the detector level at which gain reduction begins, **ratio** controls the static response above that threshold, and **knee** controls how gradually that response starts. In an ideal hard-knee 4:1 example, a steady detector input 8 dB above threshold would leave 2 dB above threshold before makeup gain: 6 dB of reduction. That example excludes attack/release transitions, programme dependence and any processor-specific curve. The **sidechain** determines what the detector measures; it need not be the same signal being attenuated. A kick-triggered bass duck can change the groove if its recovery is unsuitable. **Makeup gain** is output gain, not proof of equal perceived loudness. Check the actual gain-reduction trace and level-matched output instead of deriving a tasteful preset from that simple static equation. [FabFilter Pro-C dynamics controls](https://www.fabfilter.com/help/pro-c/using/dynamicscontrols).

### L7 — Apply limiting only within a declared mastering boundary

**Context:** Limiting can control peaks but cannot fix competing vocals, wrong cues or an inappropriate bass line.

**Evidence:** Identify actual peak excursions and the destination ceiling. Examine how much gain reduction would be needed and whether the source already has compressed/limited dynamics.

**Action:** Prefer a valid arrangement and gain schedule before considering limiting. If authorized, render a separate mastering derivative with declared processing and latency. Preserve the untouched post-cue preparation artifact as its own result.

**Verification:** Measure the final file's true peak, loudness, transient effects and full timing after latency compensation. Compare level-matched alternatives and reject excessive audible damage rather than maximizing average level.

**Exceptions:** A sample-peak attenuation pass is not true-peak limiting. Codec conversion can create peaks above the original sample peaks; measure the decoded delivery too. [FabFilter Pro-L true-peak explanation](https://www.fabfilter.com/help/pro-l/using/truepeaklimiting).

## 5. Effects and musical transition gestures

### F1 — Select an effect for a musical function

**Context:** A sweep or roll can signal an imminent change. Repetition on every handoff can be distracting or stylistically wrong.

**Evidence:** Identify available source texture, current arrangement density, vocal pickup, rhythmic subdivision and effect headroom. Evaluate whether a plain smooth handoff already solves the problem.

**Action:** Prefer a restrained source-derived final-bar gesture under this project's intro contract. Keep a dry/disabled alternative. Do not call a differentiated drum texture an isolated snare, or a bandpassed drum lift a synthesized noise riser.

**Verification:** Require effect confinement, bounded peak, finite output, exact endpoint silence where required and no alteration of the original body. Inspect the saved render, including the effect's interaction with melody and voice.

**Exceptions:** A technical frequency-content gate can reject unsuitable source texture, but it is not an expert taste filter. Sparse acoustic, ballad, folk or free-time material can benefit from no roll or sweep. A default effect switch must remain distinguished from automatic genre-aware selection.

### F2 — Keep filters smooth and numerically explicit

**Context:** Abrupt filter insertion, changing resonance or unaccounted processing state can produce jumps and unexpected peaks.

**Evidence:** Record filter type, cutoff trajectory, order/slope, resonance, state handling, channel behavior and dry/wet schedule.

**Action:** Admit filtered material smoothly and keep control trajectories bounded. Use the smallest spectral change that serves the transition. Do not infer professional quality from a waveform becoming visually smoother.

**Verification:** Test steady tones, broadband signals, impulses, silence and actual source passages. Measure summed output, boundary differences and headroom. Low-pass, high-pass and band-pass filters affect different frequency regions; their controls must be named precisely. [Ableton Live audio effect reference](https://www.ableton.com/en/live-manual/12/live-audio-effect-reference/).

**Exceptions:** Filter phase/state can change waveform shape even with no obvious level change. Stereo and mono behavior require separate checks. A soft ramp alone does not guarantee that a resonant musical effect sounds appropriate.

### F3 — Account for tails and latency as audible material

**Context:** An outgoing voice can remain audible in delay or reverb after its dry signal is faded. A processor can shift the cue through latency.

**Evidence:** Track effect input, wet output, delay offsets, decay duration and processing latency. Define a bounded tail endpoint rather than assuming the dry vocal's end is the end of voice content.

**Action:** End, duck or omit voice-bearing tails before the incoming pickup under the no-competing-vocals requirement. Reserve time for musical decay inside the planned transition. Avoid chopping a tail merely at an arbitrary output-file boundary.

**Verification:** Check the rendered wet contribution and cue mapping. Test impulses and vocal-containing fixtures, and include any tail in overlap/content checks.

**Exceptions:** Echo/reverb can be deliberately used as a feature in a separately requested remix. Current feedforward echo execution does not establish automatic suitable tail selection or perceptual voice absence.

## 6. Export, source identity and acceptance

### Q1 — Verify the encoded file users actually receive

**Context:** A lossless WAV can be valid while an MP3 derivative has altered duration, padding, peaks or spectral content.

**Evidence:** Record encoder/version/options, output file digest, decoded dimensions, delivery true peak and cue positions. Compare samples only where the representation permits it; lossy codecs cannot preserve original PCM identity.

**Action:** Keep the lossless verified master. Encode once with an explicit delivery configuration, then decode and inspect that delivered file. Maintain cue annotations for the appropriate representation.

**Verification:** Check playable file structure, finite decoded audio, duration, channel layout, measured headroom and audible-event timing. Account for encoder delay/padding in the toolchain rather than claiming raw MP3 samples match WAV samples.

**Exceptions:** FFmpeg's `loudnorm` can use linear or dynamic modes, with documented conditions for falling back to dynamic behavior; `alimiter` and `acrossfade` are different processors. Never add a filter by name while assuming it is measurement-only or body-preserving. [FFmpeg filter documentation](https://ffmpeg.org/ffmpeg-filters.html).

Keep sample-rate conversion, integer quantization and encoding separate in the export record. Sample-rate conversion must preserve declared timing and avoid unsupported aliasing; a higher output rate does not recreate information missing from the source. If an authorized delivery requires reducing to integer PCM, select the final bit depth and any dither deliberately. Dither is a quantization treatment, not a transition effect or a way to improve stem separation; do not repeatedly apply it to intermediate renders. Do not add it to the body-preserving FLOAT32 artifact. MP3/AAC delivery has no corresponding fixed integer-PCM bit-depth target. [FabFilter dithering and noise-shaping explanation](https://www.fabfilter.com/help/pro-l/using/dithering).

### Q2 — Protect source identity and lyrics

**Context:** A short donor loop can contain an identifiable hook, unwanted vocal fragments or material that changes the song's emotional identity.

**Evidence:** Retain source provenance, lyric/activity coverage and the exact edited interval. Do not substitute a transcription for direct waveform evidence or assume no transcription means no voice.

**Action:** Keep recordings, stems and credentials out of Git. Preserve original files. Avoid word cuts, reordered lyrics, arbitrary added kicks and pitch changes unless requested and supported. Keep API audio transfers opt-in and destination-specific.

**Verification:** Rehash originals after processing and inspect changed intervals. Record intended and unintended content alterations. Verify licensing/source permissions independently of the engine's ability to decode the file.

**Exceptions:** Authorization for one track or provider does not automatically authorize all recordings or another provider. A source license and a processing API's terms are separate boundaries.

### Q3 — Distinguish failure, unsupported evidence and unqualified taste

**Context:** An engine can finish rendering despite an invalid publication, missing coverage or musically uncertain result.

**Evidence:** Separate structural errors, resource failures, absent analysis, contradictory evidence, measured artifacts and reviewer findings. Require exact output/source/configuration identities.

**Action:** Fail malformed or changed inputs and invalid outputs. Return unsupported when a required musical observation is absent. Retain `professional_qualified: false` while professional musical acceptance is open. Do not repeatedly change prompts or thresholds solely to get a green label.

**Verification:** Use independent saved-audio checks, fresh regression tests and exact-head required CI before merging. Preserve contrary outputs and reasons. A regression suite verifies exercised contracts; it does not establish unseen-song musical quality.

**Exceptions:** Naturally silent source content is not a failed join. A clean technical analysis does not certify a pleasant melody, an expressive fill or correct first-vocal semantics. External technical-analysis APIs are evidence providers with a limited scope, not automatic expert approval.

### Q4 — Calibrate an autonomous reviewer with withheld examples

**Context:** The target is judging before presenting output to the user, rather than relying on the user's corrections.

**Evidence:** Build rights-cleared examples and level-matched alternatives covering good edits, known faults and unchanged controls. Include correct/incorrect cue, vocal leakage, phase cancellation, unwanted melody attacks, bass crowding, clipping and stylistically unsuitable effects. Keep examples used for development separate from withheld evaluation.

**Action:** Evaluate each reviewer on the fault it claims to identify. Demand localization and reasons where appropriate. Use deterministic measurement gates for measurable faults and calibrated perceptual evidence for musical suitability. An uncertain critic should abstain or choose the least destructive supported action.

**Verification:** Track missed faults, false alarms, localization accuracy and transfer to unseen tracks/styles. Recheck after model/prompt/control changes. Require consecutive integrated evidence, not one favorable answer on one song.

**Exceptions:** A model can identify technical clipping yet fail taste decisions. Benchmark success on synthetic gaps does not prove professional judgment. RoEx access/reviewer qualification remains pending; API connection by itself does not close this acceptance gate.

## 7. Genre, language and musical-system constraints

### G1 — Adapt to the source instead of treating all tracks as four-on-the-floor

**Context:** House, hip hop, pop, live funk, rock, ballads and instrumental music differ in kick placement, dynamics, phrase structure and acceptable editing.

**Evidence:** Use the actual meter, local rhythm, source attacks, song roles and genre evidence with declared uncertainty. Distinguish a bass-heavy mastered track from a track with high rhythmic activity.

**Action:** Preserve syncopation, swing, half-time feel and live microtiming. Use the source groove for intros. Select conservative treatment for unusual or unsupported structures rather than inserting a generic quarter-note kick.

**Verification:** Test varied source patterns and unseen styles. Document which cases are supported by evidence, not merely accepted by a file loader.

**Exceptions:** The current intro grid supports declared meters 2–7 under its specific checks; it does not establish support for every mixed meter or free rhythm. A silent stem is not evidence for adding an instrument. Instrumentals require a distinct cue policy.

### G2 — Preserve Arabic and other non-Western pitch/rhythm identity

**Context:** Arabic repertoire is diverse, including contemporary equal-tempered production and music with maqam, ornamentation, flexible intonation or unmetered introductions. Language does not uniquely identify genre or tuning.

**Evidence:** Observe continuous pitch where supported, tuning uncertainty, actual rhythmic cycles and local source phrasing. Maqam involves characteristic notes and melodic development; it cannot be reduced to an arbitrary Western major/minor label. [MaqamWorld's author-maintained maqam reference](https://www.maqamworld.com/en/maqam.php).

**Action:** Preserve source pitch and ornamentation. Do not quantize microtonal notes to twelve equal-tempered bins or assert Camelot compatibility when the vocabulary does not apply. Avoid inventing counted bars through an unmetered taqsim or other free-time opening.

**Verification:** Use suitable pitch/rhythm evidence and independent references with repertoire-specific coverage. Include Arabic lyrics, breaths and ornaments in cue evaluation, with language/word-model limits explicit.

**Exceptions:** Some Arabic pop can use the same measured meter and tempo treatment as other pop; do not reject it because of language alone. Multilingual transcription capability is not verified accurate lyric timing for every singer, dialect or production style.

## 8. Current implementation map and activation boundary

### Current observed-anchor and handoff recovery

The El Haraka de run added an observed-anchor phase fallback to
`intro_preparation.py`. When the original adjacent-spacing test fails, the
fallback requires at least 80% observed phase support, 80% retained regular
spacing and five consecutive regular observed anchors. It only removes
conflicting observations; it does not fabricate missing musical positions.
The original grid branch and local donor/cue checks remain separate gates.
These are uncalibrated engineering admission policies, not meter certainty.

The renderer also reviews at most nine local saved-PCM candidates before the
complete output check. It first tries the existing full-bar, one-beat and
half-beat donor fades. If necessary, it tries one-beat, half-beat and
quarter-beat fades with a +1.5 or +3 dB lift confined to the final donor beat.
The lift rises smoothly over its first quarter beat; no hit is added, moved
or replaced. Accompaniment admission, source vocal timing and original body
samples are unchanged. Already passing full-bar audio remains sample-identical,
as verified against the accepted Mamma intro. All M/S and peak limits stay
active. The successful El Haraka render establishes this case's technical
behavior, not professional punch, effect taste or universal genre suitability.

The following map is based on inspected source, not on module names alone. Source implementation, fresh test verification and professional acceptance are separate states.

| Responsibility | Existing path | Operational evidence or boundary | Still required for the wider target |
|---|---|---|---|
| Supervised execution and publication | `src/djai/jobs.py`, `intro_worker.py`, `worker_publication.py` | Bound workers, identities, resource checks and publication checks | Fresh required integration evidence for each combined change |
| Installed-model rhythm analysis | `intro_rhythm_worker.py`, `models.py` | Estimated model beats/downbeats with source/model binding | Calibrated cue/grid performance across repertoire and ambiguous openings |
| Donor and source cue | `intro_selection.py` | Separate donor stability, estimated vocal/opening cue and bounded pickup policy | Semantic first-vocal confirmation, leak rejection and unseen-song qualification |
| Eight-bar source intro and handoff | `intro_audio.py`, `intro_preparation.py` | Repeated source groove, confined fill, sample mapping/body identity; broad accompaniment fade, source-drum lift, static passage-level matching, saved true-peak and M/S step gates with bounded near-cue coverage under current development | Perceptual effect suitability, broader dynamic-event review and cross-genre expert evaluation |
| Source loudness | `quality.py` | FFmpeg EBU R128 summary plus continuous 100 ms observations of 400 ms M / 3 s S; digest/clock/complete-duration checks under a 2,700 s meter bound; real gain-step, quiet-value and late-peak regressions | Independent compliance fixtures, decoder/channel-layout coverage and calibrated local acceptance thresholds |
| Activity, timbre and attacks | `features.py`, `source_activity.py`, `passage_activity.py` | RMS/spectral/activity/onset observations with heuristic limits | Calibrated masking, rhythm/voice presence and energy interpretation |
| Local restricted harmony | `harmony.py`, `source_pitch.py`, pitch modules | Triad-template alternatives and source-bound pitch estimates | Reliable local key/chord/tuning/maqam interpretation and compatibility policy |
| Bass exchange | `render.py`, `set_render.py` | Explicit two-band automation and sample-peak attenuation | Calibrated phase/mono behavior, 4–8-bar phrase execution and local loudness review |
| Technique controls and effects | `technique_selection.py`, `deck_filter.py`, `effects.py` | Explicit filter/echo/source-motion execution and limited selection heuristics | Qualified effect-selection policy and critic-driven rendered retry loop |
| Render inspection | `render_audit.py`; independent intro development audit | Saved-PCM dimensions, finite samples, peaks and seam observations; independent intro body/repeat mapping checks | True-peak delivery audit, temporal dynamics, mono/phase and calibrated perceptual gates |
| Lyrics and voice protection | `lyrics.py`, `voice_activity_query.py`, `word_overlap.py`, `word_execution.py` | Source-bound paths for estimated word/activity coverage | Guaranteed protection for all incoming/outgoing voice and effects, including quiet pickups |
| Whole-set planning | `set_planner.py`, `mix_job.py`, `mix_execution.py` | Existing technical orchestration with declared limitations; current planner refuses unavailable verified chorus occurrence identity | Integrated three-song proof: exact second-chorus exit, prepared incoming intro and complete 4–8-bar switch |
| External technical reviewer | `development/roex-reviewer-20261013/` | Development client and bounded pilot work; no qualified musical authority | Approved access, live provider evidence, scoped controls and withheld evaluation |

### How a written rule becomes an active rule

1. Give it a stable identifier such as `T4` or `L3`, its required inputs and its applicability conditions.
2. Map it to the precise runtime decision and declare the module/configuration implementing it.
3. Test valid, invalid, uncertain and non-applicable cases. Verify refusal paths alongside successful output.
4. Run it on saved real audio with source/output digests and independent evidence. Store the selected and rejected alternatives.
5. Calibrate only the claims the rule makes, then evaluate withheld examples and relevant genres/languages.
6. Activate the supported scope with explicit limitations. Missing evidence stays missing; do not fill it with a confident prompt answer.

This manual has not yet been compiled into a runtime rule registry. There is no claim that every rule above executes automatically. A sufficient professional knowledge system also needs coverage, lawful references, validated application, transferable performance and a working feedback loop. More documentation alone does not satisfy those conditions.

## Primary references and lawful use

The consulted references are linked at the applicable claims above. The manual uses original project decision rules and short paraphrases, not copied books, proprietary course materials or paywalled record-pool content. Public availability does not grant unrestricted copying or audio redistribution. Preserve the source's terms and citations if adding reference material to an executable corpus.

- [ITU-R BS.1770-5, Algorithms to measure audio programme loudness and true-peak audio level](https://www.itu.int/rec/R-REC-BS.1770-5-202311-I/) — official page lists the November 2023 edition as in force at this review.
- [EBU Tech 3341, Loudness metering: EBU Mode, November 2023](https://tech.ebu.ch/docs/tech/tech3341.pdf) — meter timescales and measurement interpretation.
- [EBU R128, November 2023](https://tech.ebu.ch/docs/r/r128.pdf) — broadcast programme normalization context; not a universal DJ loudness instruction.
- [FFmpeg filter documentation](https://ffmpeg.org/ffmpeg-filters.html) — documented filter behavior; installed version/options must still be recorded.
- [FabFilter Pro-C time controls](https://www.fabfilter.com/help/pro-c/using/timecontrols) — compressor timing behavior; linked documentation currently identifies Pro-C 3.
- [FabFilter Pro-C dynamics controls](https://www.fabfilter.com/help/pro-c/using/dynamicscontrols) — threshold, ratio, knee and detection-path definitions.
- [FabFilter Pro-L true-peak limiting](https://www.fabfilter.com/help/pro-l/using/truepeaklimiting) — distinction between sample peaks, reconstructed peaks and codec overshoot.
- [FabFilter dithering and noise shaping](https://www.fabfilter.com/help/pro-l/using/dithering) — final integer-quantization treatment and export boundaries.
- [Ableton Live 12 audio clips, tempo and warping](https://www.ableton.com/en/live-manual/12/audio-clips-tempo-and-warping/) — musical time/anchor and transformation concepts.
- [Ableton Live audio effect reference](https://www.ableton.com/en/live-manual/12/live-audio-effect-reference/) — filter and audio-effect terminology.
- [MaqamWorld maqam reference](https://www.maqamworld.com/en/maqam.php) — primary author-maintained repertoire reference for the pitch-system boundary.

**Unclosed acceptance boundary:** technical intro preparation is implemented experimentally; autonomous professional musical judgment, universal first-vocal semantics, every-genre suitability and the complete requested three-song mix remain to be established by fresh integrated and perceptual evidence.
