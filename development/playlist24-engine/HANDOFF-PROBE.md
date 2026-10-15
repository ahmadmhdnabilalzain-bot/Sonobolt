# Read-only handoff level probe: cases 15 and 20

## Purpose

Saved outputs from run 38802527073 include unresolved loudness advisories. Case 15's outro has a +14.2-LU momentary change but almost no short-term change; case 20 has a +5.9-LU momentary change that is also present at its retained four-plus-four drum-bed repeat. Neither an engineering-preservation pass nor a large rolling-meter difference alone establishes a smooth or unacceptable musical join.

This bounded diagnostic measures the actual saved WAV and MP3 alongside an exact, phase-matched dry-bed wrap and the original source at the same entry. It changes no input, gain, FX, tempo, cue, policy, master, export, or admission decision. Original failed advisory statuses remain recorded. There is no musical or professional acceptance output.

## Admitted inputs and interface

```text
probe_case(artifact_root, expected_sources, media_root, baseline_root, work_root, *, order)

python development/playlist24-engine/probe_handoff.py --artifact-root ADMITTED_ACQUISITION --expected-sources FIXED_ORIGINAL_PINS --media-root ADMITTED_MEDIA --baseline-root ADMITTED_COMPACT --work-root FRESH_CASE --order 15
```

Only orders 15 and 20 are allowed. Root owns artifact transport/admission, original-source pin authority, setup, and the workflow. This script has no downloader, provider caller or model use. No cloud/provider credentials may be injected.

The already admitted media root must contain exactly the expected case files, `15/{full.wav,full.mp3,RESULT.json}` and `20/{full.wav,full.mp3,RESULT.json}`. The compact root must retain `_temp/playlist24-rendered/{order}/render/{GRID.json,CUE.json,DONOR.json,export/RESULT.json}`. The script binds the two RESULT files by exact byte identity, binds saved exports to RESULT's byte/SHA records, and requires recorded cue/donor JSON to equal their separately retained reports. It does not trust historical absolute paths inside RESULT.

The root admission packet binds the media artifact to ID 12005022683, 529,664,336 bytes, SHA-256 `90c105ee538588362b6df347adb3e3f1f63bcfad07369bc6731fb955aa1d0d9e`, and its original run/head. This probe assumes that independent fixed admission already succeeded; source audio and provider URLs are never fetched here.

Use the existing supervised process-tree boundary: **600 seconds and 3,072 MiB per case**, including recovery, normalization, reconstruction, measurements and cleanup. The internal shared monotonic clock includes all these steps but cannot interrupt a hung library call by itself. Existing 3-GiB scratch headroom is required, without changing a floor. The fresh work root must be outside all admitted input roots.

## Exact source and saved-output reconstruction

1. Restore the seven recorded native stems and original using the existing `launch.restore_saved_stems`, independently bound to the original bytes/SHA. Reuse `normalize.normalize`; no model is run. The five actual renderer roles must exactly match recorded RESULT input file identities and complete native source geometry.
2. Recompute the same cue and donor from the retained grid using unchanged default producer helpers; require exact dictionary equality. Run the existing DRUMS+OTHER `pair_intro` and the same source-drum sweep. Require exact construction/effect reports.
3. Call the same `match_intro_levels(..., defer_output_headroom=True)` against the same source passage. This reproduces the historical chosen gain for verification; it is not a new level decision or an edited output. Require the complete level report and matched-bed PCM hash to equal the recording's `outro_join.bed_PCM_sha256`.
4. Reproduce the unchanged intro and outro assembly kernels at the recorded native frame positions. Require exact junction and outro-join records. Apply only the recorded whole-file uniform output gain in memory and require equality with every saved WAV PCM sample. This verifies the saved original body and complete source-vocal contribution as well as the remade parts. It is not a new master/export.
5. Decode the existing MP3 through the fixed local FFmpeg path and require its native stereo frame geometry to match the saved WAV. Lossy MP3 samples are never asserted equal to WAV samples.

Current source/SOURCE identities, all normalized inputs, compact metadata, independent original pins, and media identities are read back after measurements. A mismatch refuses the probe. The admitted files remain unchanged. Only the private diagnostic scratch directory contains temporary PCM measurements.

## Comparisons

The dry reference consists of **two exact complete matched bed cycles**, each under the historical recorded uniform gain. A leading zero clock context of fewer than 100 ms aligns its wrap with the saved outro's 100-ms EBU observation phase. That padding is outside the two unchanged cycles and is reported explicitly. The dry reference has no source vocals or transition effect. Its periodic wrap is a source-derived comparator, not a clean ground-truth DJ mix.

Continuous EBU M/S scans are measured once each for saved WAV, saved MP3, the two-cycle dry reference, and the original source under the recorded gain. The returned contexts use the same legacy observation timing: latest available observation in the 120-ms pre-cue allowance; earliest observation 400 ms or 3 seconds after the cue within a 120-ms allowance. Momentary and short-term differences remain descriptive, with no changed threshold or artistic pass. Full scans are reduced to nearby numerical observations instead of publishing complete meter logs.

Whole-span measurements include stereo RMS, sample peak and integrated EBU loudness for the actual preceding transition bar and first generated outro bar in WAV and MP3; the corresponding dry reference spans; the original source preceding bar and its actual remaining first-entry span; the generated intro's final bar and first original-body observed bar; and separate source-vocal/effect/original-dry-music contexts. The first body bar uses its actual observed source width, while the first generated outro bar uses the recorded donor offset. When source EOF ends inside a requested entry span, the shorter actual span is named and its frame count is reported, without padding it into a fictional bar.

Silent or unsupported component-span loudness is explicitly unavailable while its RMS/peak remain measured. Whole-bar integrated scans reset the EBU meter for that span; continuous M/S contexts preserve continuous history. A difference between these measurements is not silently reclassified as success. EBU windows, rounded logs, perceptual energy, and actual accent timing are different facts.

## Evidence and cleanup

Exclusive JSON outputs are written as their phases complete:

- `RECONSTRUCTION.json`: recorded bed identity and full saved-WAV reconstruction/native-clock proofs.
- `CONTINUOUS-CONTEXTS.json`: compact numerical M/S comparisons.
- `WHOLE-BAR-CONTEXTS.json`: span RMS/peak/integrated measurements.
- `HANDOFF-PROBE-RESULT.json`: complete report or a closed failure phase/type, never arbitrary exception contents, paths, URLs, tokens or worker locals.

Workflow artifacts must select these files explicitly. Do not upload the work directory: it retains recovered originals/stems and private manifests. The existing batch cleanup removes only its enumerated replayable decoded buffers. Normal scratch measurement WAVs live in a `TemporaryDirectory` and are removed on normal or caught-failure exit.

For a killed guard, the workflow can call `cleanup_probe_scratch(case)` after `batch_render.cleanup_owned_intermediates(case)`. This helper accepts only direct generated `handoff-measurements-[A-Za-z0-9_]+` directories and its explicit 17 fixed WAV filenames. It prevalidates all files and nonsymlink boundaries before unlinking; unexpected files or links refuse cleanup. It uses no recursive deletion and leaves input artifacts, metadata, and evidence untouched.

A successful status is `handoff_measurements_complete`, not audio acceptance. Existing advisory status/deltas remain in the result. Failure does not erase evidence saved in earlier completed phases. Shared deadline and cleanup failures retain closed refusal records.

## Verification state

Prepared with strict UTF-8, AST, whitespace and byte/hash checks only. No local target imports/tests, audio decoding, reconstruction, FFmpeg scans, installation, media acquisition or cloud job was executed. Independent functional/admission controls, exact packet review, and an actual bounded Ubicloud run are still required. The actual data will determine whether the conspicuous level changes are ordinary source transients, a bed-level mismatch, a blend-phase deficit, or another unresolved production problem.
