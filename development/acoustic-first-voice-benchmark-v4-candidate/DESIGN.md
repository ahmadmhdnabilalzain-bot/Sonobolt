# Frozen acoustic-first versus ASR-first experiment

## Purpose and fixed rule

This experiment compares two onset proposals on the same recordings. It is not a
production integration or a professional-audio approval gate. A supported
experimental acoustic decision is possible without recognized lyrics.

The acoustic rule preserves every original-source SVD threshold crossing using
the installed author smoothing and strict score >0.51. The earliest interval
must last at least ceil(0.15 * native sample rate) frames. Short earlier activity
causes a transient-voice uncertainty refusal; no later interval is tried. The
0-120 second decision scope is explicit, and full untruncated original-source
intervals remain available. Boundary truncation never establishes absence.

A paired original/stem ten-second window must cover that onset. The fixed
vocal-stem maximum of Singing, Rapping, Humming, Choir and Speech must be >=0.5.
This is an **uncalibrated engineering sigmoid midpoint**, not a publisher onset
accuracy guarantee or a threshold fitted from the revealed KPTN/Rxbyn outcomes.
Original-mix scores are retained separately; no tuned second cutoff is applied.
Duplicate matching views, mismatched bounds and invalid geometry are rejected.

The pure decision function receives already admitted observations. The runner
binds actual sources, native PCM, existing model assets and supervised origins;
declared JSON hashes alone do not authenticate inference.

## Frozen families and actual rights

The ten new metadata leads were artist-grouped before inference using a fixed
hash ordering. The LAW recordings stay together. Three originals subsequently
failed individual rights closure and remain in the ledger: Los Rombos, Wilson
Way and FLO. Their audio is excluded from all inference/editing.

| Split | Eligible recordings |
|---|---|
| Development | Cortez 1481500; Christmas 1173749; LAW 964535 and 964542 |
| Held-out | Lower Loveday 1559614; NANDOMALO 1348566; Freifliegen 34276 |
| Closed held-out reserve | Jonny M 1219578; previously acquired, never inferred |

There are seven new compatible sources. The German reserve can supply an eighth
fresh inference case only after root authorizes the exact published policy and
code. It must not be described as a newly acquired source. The planned cohort is
four development tracks from three artist families and four held-out tracks from
four independent artists. KPTN and Rxbyn are excluded from metric denominators.
The Jonny reserve is inference-held, but its earlier manual first-word timing
was present in coordinator history. It is therefore not completely label unseen
to the coordinator. No timing value is included here or supplied to inference.
The evaluator also reports a strict newly label-unseen held-out subset of the
other three held-out families, alongside the original four-family split.

The original family/policy freeze and rights-admission successor remain intact.
The never-executed v1 policy bytes are preserved. A pre-inference v2 successor
records persistence enforcement, short-event preservation and transport checks.

## Executable stages and provenance

The sequential runner uses the existing 3072 MiB / 600-second supervisor with
1536 MiB launch headroom. Nested existing model jobs receive 580 seconds so
parent supervision remains bounded. Models and APIs are never installed.

1. Original-source full-recording Veracity SVD through the published worker.
2. Existing HDEMUCS separation: two-second chunks, 25% overlap. Original native
   stereo 44.1 kHz frame count must match the saved canonical and stems.
3. Unprompted original-source Turbo INT8 word timing: four thirty-second windows
   up to 120 seconds, language=None, beam=3, temperature=0, no VAD, no retries.
4. PANNs Cnn6 on deterministic original/stem windows. Actual bounds and native PCM
   hashes are frozen before PANNs predictions. Arithmetic mono and the installed
   32 kHz resampler are unchanged; there is no normalization or padding.
   Runner v4 reads the original view from the supervised FFmpeg separation
   canonical FLOAT WAV, never by a second MP3 decoder. Its actual SHA, stereo
   44.1 kHz geometry and full frame count match the saved SVD/source clock.
   The decoded-input SHA and original-recording SHA are named separately.
5. Compare the acoustic rule with the published ASR-first phrase selector using
   actual original-source words/scores and its existing 150 ms and 0.5 defaults.

The ASR comparison envelope is only a legacy-selector benchmark projection.
Acoustic evidence has a distinct first_vocal_acoustic kind. No lyrics or word
scores are manufactured to make an acoustic observation fit the lexical producer.
Neither projection is published as a newly admitted production vocal report.

Each stage binds output hashes in its actual stdout, which is hashed by the
supervisor. Later stages validate those receipt/stdout/artifact chains before
reading cached evidence. Original source and frozen code/model hashes are
rechecked. These checks detect drift; they do not claim cryptographic authenticity.

Inference requires ROOT-PUBLICATION-AUTHORIZATION.json binding the exact protocol,
admission/policy-v2/runner-v4/source-v4 freezes, published commit and explicit allowed family IDs.
The packet deliberately contains no authorization file or model predictions.
The exact v2 and v3 runtime freezes and all bound source files remain preserved. V3
changes the physical original-view transport and reporting, not the fixed rule,
thresholds, cohort or models. Sustained activity crossing the 120-second boundary
with less than 150 ms in scope is reported as insufficient coverage, not as a
short complete vocal event. It is still refused without a later search.
Unexpected supervisor/receipt transport failure retains stdout/stderr and a
failure traceback, stops further launches, and records every remaining planned
family as unattempted pending independent cleanup/binding verification.
The first published v3 run completed SVD, separation and ASR for one case, then
refused its legitimate FFmpeg WAVEX FLOAT canonical before classifier loading.
Its unchanged failed ledger records eight dispositions, comprising zero completed
predictions and seven unattempted cases. V4 admits WAV or WAVEX containers only
with the same FLOAT, hash and exact native geometry gates. A fresh runtime root
reruns all eight cases; it adopts no cached stage. A physical FFmpeg WAVEX control
and a non-WAVE container refusal cover this correction. No label was opened and
no threshold or onset policy changed in response to the container failure.

## Reviewer-only evaluation

Human labels are read only after all eight blind predictions/failures finish.
The evaluator requires a separately prepared label map with scope
reviewer_only_independent_manual_first_lexical_word and eight records containing
recording_family_id, exact source_sha256, manually_annotated=true,
first_lexical_word_seconds and annotation_clock_description. Optional annotation
uncertainty stays explicit. No label is passed into model inference or cue choice.

Manual first-word timing is not first-phonation ground truth. Earlier acoustic
proposals may be nonlexical vocalizations or false detections and remain ambiguous.
Every later proposal, refusal, stage failure and rights rejection is reported.
Unconditional coverage and descriptive error bands accompany conditional onset
error. Paired artist bootstrap uses only common supported cases and explicitly
reports its selection limit. No professional threshold or tuning is performed.

Native MP3 probe and initial packet encoder-delay evidence remain source-bound.
Predictions use decoded native frame zero. Annotation/player clock differences
remain uncertain; no offset or downbeat is fitted from human timing.

## Current status and limits

No new recording has been inferred and the German reserve remains inference closed.
Pre-publication controls cover the fixed midpoint, native 1199/1200-frame
persistence boundary at 8 kHz, earlier-transient refusal, no later search,
duplicate views, native geometry, missing views and invalid scores.
Physical canonical controls also refuse changed original bytes, wrong source
binding, wrong decoded WAV hash, changed final-frame PCM, wrong rate, channels,
full frame count or subtype. These are synthetic WAV tests without model calls.

The small artist/language cohort, rights exclusions, unaudited checkpoint training
overlap, SVD smoothing, clip-level classifier and manual-word reference limit
generalization. This can measure finite experimental behavior, not certify
professional judgement or every track on the planet.

PANNs publisher [inference example](https://github.com/qiuqiangkong/audioset_tagging_cnn/blob/master/pytorch/inference.py)
provides clip scores and ranks, not a validated first-voice threshold. Source SVD
uses the existing project-bound [Veracity model](https://github.com/CPJKU/Veracity).
