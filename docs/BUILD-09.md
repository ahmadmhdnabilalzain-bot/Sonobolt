# Build 09 — periodic pitch on estimated bass stems

Current installed version is 0.7.0; musical-map schema remains 0.2.0. Development continues toward the full music-understanding and autonomous DJ goal.

## Optional low-bass profile

A separate pYIN profile searches **30–600 Hz** using **4,096-sample frames**. The general 65–1800 Hz profile is unchanged. This extends low periodic-pitch measurements; it does not establish bass instrument identity, bass-line role or polyphonic note transcription.

`bass-pitch` accepts an existing verified separation record. `analyze --bass-pitch` creates or reuses separation and attaches the derived pitch branch. Source, separation manifest and all stem identities/alignment are checked before processing; relevant identities are rechecked afterward. Returned durations and pitch-frame timelines must be finite, ordered and within the original duration before publication.

The attached result retains the **original recording hash** as its source identity and separately preserves the **estimated bass-stem hash**, worker result, separation checkpoint, configuration and implementation fingerprint. The original timeline remains unchanged because the aligned bass stem has origin zero. Leakage, distortion, overlapping pitches and octave ambiguity remain possible. The term bass identifies the separation model's output name, not a verified source label.

## Measured observations

A real derived-bass run produced **2,233 pitch frames in 17.734 seconds**, using **263.523 MiB** peak worker RSS: [result](../outputs/job-4bd907b593124f2f9dd6ea80ebd64170/bass-pitch.json). These are processing observations without an independent bass-pitch reference for that recording.

A controlled **41.2034 Hz** tone satisfied the tested **20-cent accuracy tolerance**. Twelve profile-focused tests passed in **3.50 seconds**. Fifteen source-wrapper tests passed in **1.73 seconds**, including original/derived identity, changed inputs, duration/timeline rejection, output preservation and timeouts. Review identified missing explicit finite-duration and returned-frame validation; those checks were added before the final wrapper test result.

## Verification boundary

The preceding recorded integrated suite passed **272 tests in 42.59 seconds**. A fresh full suite covering the current low-bass additions is pending; the previous count is not presented as their integrated verification. The initial voice-reference pilot is complete; its results and ongoing context experiment are recorded below. Arabic singing, general source identity, interpreted musical roles and professional autonomous DJ quality remain unverified or unfinished as documented in the plan.

## Bass report and runtime checks

The saved bass result was replayed into an [integrated report](../outputs/20260916-015551-553354-2a6057d048-b7e8cc8bf454/analysis.json). Static report JavaScript and compileall checks passed, and all 83 installed packages were compatible. This does not establish interactive browser behavior; the existing policy restriction remains in effect. The fresh full suite is still pending until the heavy inference slot is free.

## VocalSet positive-reference pilot and taxonomy correction

The [completed six-clip VocalSet evaluation](../benchmarks/vocalset-pilot/evaluation-fc0dd44fb0f44debb510905ad05eab19/results.json) uses CC-BY-4.0 recordings with unaccompanied singing established by publisher protocol. The six selected clips represent six singer identities. They do not supply independently annotated vocal boundaries, and the positive-only design cannot measure precision, false-positive rate or balanced accuracy.

All six Cnn6 worker jobs completed, but **0/6 clips had any vocal score at or above 0.5**, and **0/6 met the majority-vocal-only criterion**. These failures to recognize known singing must remain visible. Uncertain/low evidence is not proof of instrumental music. No lyric, language, singer-identity or instrument accuracy follows from this pilot.

The ontology review found that choir (`/m/0l14jd`) appeared in both the voice and instrument groups. The corrected policy includes vocal music (`/m/0y4f8`) in voice evidence and subtracts overlapping vocal classes from the instrument group. The active vocabulary is now **44 voice classes and 79 instrument classes**, with policy `development-2-disjoint-taxonomy`. Classification thresholds remain unchanged.

[Replay of the retained class scores](../.runtime/verification/vocalset-taxonomy-replay.json) under the corrected taxonomy left all six clips uncertain. This is a taxonomy consistency fix, **not a demonstrated recognition-quality improvement**. A two-second versus ten-second context experiment is still running; no context result or default promotion is claimed yet. PANNs training overlap remains unknown, and this small pilot does not establish population-level singing accuracy.
