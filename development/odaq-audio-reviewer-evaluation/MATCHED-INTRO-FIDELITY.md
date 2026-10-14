# Matched intro fidelity: useful diagnostics and qualification limits

## Current evidence

The frozen ODAQ pilot does not qualify Audiobox as a sole audio-quality approval
gate. On 45 held-out processed conditions from seven source families, its raw
Pearson correlation with 26 expert listeners is 0.198 and Spearman correlation is
0.163. It reverses 29 of 90 within-trial human orderings. Music alone has 25
conditions from five independent recordings: Pearson 0.314, Spearman 0.317,
38 correct and 12 reversed orders out of 50. Independent arithmetic and pair
membership recomputation passed. Calibration-only isotonic fitting has held-out
mean absolute error 21.03 on the 0–100 expert scale. There is no approved cutoff.

These are actual results of the commercially eligible subset, not the official
full ODAQ rankings. Per-method music has one held-out family, so population
confidence intervals for individual methods are unsupported. The full report
retains all failures and descriptive family/listener bootstrap intervals.

## A concrete matched comparison on the existing Aaliyah render

The saved selection identifies a four-bar donor at native frames 3,509,037 to
3,856,104 (44,100 Hz), 347,067 frames or about 7.870 seconds. The eight-bar intro
uses two repetitions. The first repetition is short enough for the unchanged
Audiobox scorer's ten-second maximum. It avoids the intentional final-bar lift
and vocal pickup near the end of the second repetition.

Prepare separate immutable excerpts on the existing cloud machine:

1. The canonical full mix at the selected donor frames: a contextual score only,
   because it contains vocals that the instrumental intentionally removes.
2. The sum of that exact donor's saved drums, bass and other stems. This is the
   closest available same-content baseline, with all original stem hashes bound.
3. That donor sum under the renderer's documented constant intro and output
   gains. The applied gains must come from the actual construction record and
   actual saved-PCM audit, not from a fitted loudness target invented for scoring.
4. The actual saved intro's first 347,067 frames, retaining the native start/fade
   treatment. Compare with item 3, recording sample differences and raw PQ.
5. A separate matched interior window, excluding explicitly measured edge fades,
   if edge treatment makes the whole-phrase comparison content-mismatched.

Every window needs source file hashes, native frame bounds, native PCM digest,
channel/rate geometry, exact preprocessing, output hash and supervised scorer
receipt. Scores should be raw four-axis values and signed deltas. Do not rescale
or normalize in response to an unfavorable prediction. A positive delta does not
approve the intro; a negative delta does not automatically reject an intentional
effect or frequency treatment.

For this particular render, the saved accompaniment mid gain is 1.0 and the
existing spectral comparison is essentially unchanged after aligning gain. The
stronger check is therefore the already available PCM comparison proving whether
rendering added unintended changes. Audiobox is an additional observation, not
the authority overriding that check.

## What that comparison cannot establish

- The separated instrumental is not a clean studio master. Comparing it against
  its own render only tests additional rendering damage; both can share the same
  separation artifacts and residual vocals.
- The canonical vocal mix and instrumental have different musical content. Their
  raw score difference cannot quantify successful vocal removal.
- The current scorer converts stereo to mono at 16 kHz. It cannot certify stereo
  imaging, phase behavior, or fidelity above 8 kHz. These require native stereo
  PCM and frequency/phase analysis alongside any listening model.
- ODAQ labels overall technical fidelity, not DJ taste, phrase selection, tempo,
  first-word placement, musical pickup handling, or smooth cue transitions.
- A per-song delta has no validated professional-pass boundary. The weak held-out
  ODAQ result prevents promoting the current model to an autonomous expert veto.

## Acceptance remains separated by task

The existing grid, native-frame cue, vocal-corroboration, source kick-pattern,
sample identity, loudness handoff and true-peak gates remain engineering checks.
Professional sound-quality approval needs a stronger independently validated
reviewer or a blinded expert listening benchmark of actual intro edits. A finite
benchmark can establish measured performance and abstention behavior; it cannot
prove every track on the planet will work.

## Primary references and attribution

- Fraunhofer IIS, [ODAQ repository](https://github.com/Fraunhofer-IIS/ODAQ),
  [official dataset](https://zenodo.org/records/10405774), and
  [paper](https://arxiv.org/html/2401.00197v1). Dataset metadata is CC BY 4.0;
  individual audio notices remain controlling. The pilot excludes all 104
  noncommercial conditions.
- Meta, [Audiobox Aesthetics](https://github.com/facebookresearch/audiobox-aesthetics).
  The pilot retains the pinned source/model revision, MIT source notice and
  CC BY 4.0 model notice from the existing installation.

This document proposes the next diagnostic comparison. It does not claim that
new audio comparisons have already run or that the intro is professionally
qualified.
