# Build 13 — instrument profiles and vocal diagnostics

## Scope and status

This build extends B01/B05/B06 with measured, source-bound experiments. Runtime remains 0.9.0 and the integrated music-map schema remains 0.2.0. The complete B00–B16 plan remains unfinished. No experimental threshold or model becomes the production default based on these pilots.

## Instrument profile

`instrument-profile` applies a frozen 20-class OpenMIC profile to saved ten-second Cnn6 evidence without inference. The profile binds the model, vocabulary, mapping, calibration protocol and evaluation artifacts. Partial final windows retain scores but return unknown decisions. Applying excerpt thresholds across a full song is unvalidated extrapolation.

On 68 new test clips after 120 separate calibration clips, known annotation cells changed from 11 TP / 0 FP / 82 TN / 53 FN to 47 TP / 21 FP / 61 TN / 17 FN. Macro balanced accuracy across 18 defined classes increased from 0.586574 to 0.775364; banjo, cello and ukulele regressed. Piano and synthesizer lacked known test negatives. Unknown annotations were excluded. Enriched selection and unknown encoder training overlap limit generalization.

All 1360 stored test decisions and scores replay identically through the exported profile. Fifteen focused tests passed, and the CLI produced a separate source-bound artifact. Exact binomial intervals are stored separately; even 3/3 sensitivity has a two-sided 95% lower bound near 0.2924. See [profile details](INSTRUMENT-PROFILE.md).

## Japanese singing and speech

Six frozen PJS song/speech pairs were evaluated with base and small-INT8 Whisper, automatic language, unchanged vocal gates and no reference prompt. All 36 workers completed: twelve vocal analyses and twenty-four transcriptions. All windows ranked Japanese highest; none were skipped by the external low-vocal gate.

| Input / backend | Cases with accepted text | Mean raw character error rate | Mean normalized character error rate |
|---|---:|---:|---:|
| Singing / base | 4/6 | 0.594805 | 0.583139 |
| Singing / small INT8 | 0/6 | 1.000000 | 1.000000 |
| Speech / base | 6/6 | 0.253299 | 0.209245 |
| Speech / small INT8 | 6/6 | 0.142615 | 0.120735 |

The six paired groups share one singer. Source sentences are independent original-script references, not fresh verification of every sung omission or repetition. Character scoring records raw Unicode codepoints separately from explicit normalization; Japanese word error rate is not inferred from whitespace.

Results: `benchmarks/pjs-pilot/lyrics-evaluation-7a7fa8535d2b45d5b73278512e24bbb8/results.json`. Final frozen identities passed verification.

The separate six-song rejection audit completed in 84.672 worker-seconds, maximum sampled RSS 706.527 MiB. All eleven returned decoder segments were rejected by the outer `no_speech_prob > 0.6` filter; there were zero captured upstream internal no-speech skips and no other rejection reasons. Log probabilities met the existing -1 boundary. Diagnostic normalized CER ranged from 0 to 5.076923, with severe insertions/repetition in pjs030. Thus accepting every rejected segment is not a validated correction. Accepted CER remains 1.0, and production parameters remain unchanged. Rejected candidates are separate diagnostic text. Results: `benchmarks/pjs-pilot/rejection-evaluation-42626d1dacc749c88ed28c41e0a67519/results.json`; see [rejection audit](PJS-REJECTION-AUDIT.md).

A separately frozen confidence-override diagnostic completed six negative controls in 93.706 worker-seconds, maximum RSS 640.156 MiB. It deliberately bypassed outer vocal/silence gates while retaining upstream decoder filtering. The current segment policy accepted no text; the override accepted nonempty text on four controls: guitar solo (822 characters), guitar comping (161), five-second silence (77) and twenty-second silence (142). These are forced-decoding policy outcomes, not full production false-positive rates. Five saved singing cases improved against their source sentences, but one worsened to normalized CER 5.076923. Within-segment repetition was present despite zero adjacent-identical-segment counts. The override was not promoted. [Complete policy results](../benchmarks/lyrics-policy-diagnostic/RESULTS.md) retain per-case metrics and reference limitations.

## Audio–text similarity

The pinned LAION CLAP assets total 617,900,277 bytes. The new offline worker compares an exact ten-second 48 kHz excerpt with up to 32 text prompts, retaining normalized embeddings, raw cosine values and exact-tie ranks. Scores are not instrument-presence probabilities. CPU loading is restricted and model/source identities are checked.

The frozen six-case pilot completed in 91.703 worker-seconds, with maximum sampled process-tree RSS of 906.922 MiB. Qanun ranked sixth under its primary spelling, behind ney; darbuka ranked second behind doumbek; riq ranked second behind drums. Both guitar controls and generated silence ranked their matching prompt first. Silence still scored 0.395320 against the tambourine prompt. Oud and ney have no positive reference cases. These observations establish execution feasibility, not reliable fine-instrument recognition.

See [the full fixed-prompt experiment](WORLD-INSTRUMENT-SIMILARITY.md), [local setup](CLAP-LOCAL-SETUP.md) and their frozen artifact paths.

## Verification boundary

Fresh integrated verification passed 658 tests in 90.86 seconds, exit 0 (`.runtime/verification/build13-final-tests.txt`). This includes the review correction that rejects individual out-of-source passage candidates without aborting viable options, scoped lyric skip capture, isolated policy-diagnostic preparation and actual 48 kHz decoding. Six complete CLAP workers verified exact checkpoint loading and independently checked embedding/cosine/rank consistency. Dependency compatibility passed for 91 packages. These checks do not establish artistic DJ quality.

## Transition alternatives and output inspection

Saved-map search now binds every candidate to both source identities and exact overlap passage evidence. It compares detected-pulse residual and tempo change without an artistic score. The Karissa/Vibe reference search at eight pulses produced 80 supported plans and 12 Pareto alternatives.

The separate bounded rendering command attempts at most three plans of at most 60 output seconds each. Each successful WAV receives an independent bounded streaming audit of its hash, dimensions, frame accounting, finite samples, sample peaks and overlap boundaries. Level/seam measurements are not calibrated artifact labels or true-peak measurements. Controlled timeout and render failures preserve subsequent attempts.

The first real batch produced two technically consistent renders (538811 and 547958 stereo frames at 44100 Hz, sample peaks 0.570038 and 0.603831) and one explicit deck-duration failure beyond the existing 50 ms tolerance. The aggregate remains partial while that failure is investigated; neither successful output is asserted as musically validated. Results: `outputs/transition-alternatives-bcd7abec7c484f4398bbde920f517455/alternatives.json`. See [candidate comparison](CANDIDATE-COMPARISON.md) and [output audit](RENDER-AUDIT.md).
