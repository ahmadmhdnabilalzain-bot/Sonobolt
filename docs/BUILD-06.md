# Build 06 — pitch-reference and relative-timing development

Work is ongoing. Engine release remains 0.5.0 and the musical-map schema remains 0.2.0. Complete music understanding and autonomous DJ performance remain unfinished.

## Implemented pitch experiment

`pitch-track` runs a local bounded worker with `--method pyin` (command default) or `--method yin`. This does not replace the existing analyzer's optional YIN branch. pYIN operates on a 32 kHz mono copy with 2,048-sample frames, 320-sample hops, eight-second cores and half-second context. It searches 65–1800 Hz and preserves explicit null-frequency frames. Pitched means periodic sound, not human voice. Overlapping musical sources are outside the monophonic method's assumptions.

The YIN comparison uses eight-second chunks and the existing 65–1000 Hz implementation; its emitted hop is 64 ms at 32 kHz. Source hashes are checked around processing, canonical audio identity is recorded, and the parent worker preserves time/RSS/available-memory limits. Results retain method/configuration, timeline, implementation fingerprint and resource measurements.

## GuitarSet reference acquisition

The [completed acquisition manifest](../benchmarks/guitarset-pilot/manifest.json) records eight 22.324-second recordings sharing a lead-sheet group. This is a narrow development comparison, not eight independent musical styles or a held-out generalization benchmark. Attribution: Qingyang Xi, Rachel M. Bittner, Johan Pauwels, Xuzhou Ye and Juan P. Bello, *GuitarSet: A Dataset for Guitar Transcription*, ISMIR 2018, [dataset release](https://zenodo.org/records/3371780), CC-BY-4.0.

The full annotation ZIP was acquired and checked against its publisher MD5, with local SHA-256 retained. Audio was acquired as selected ZIP members through exact HTTP 206 ranges. Decompression verifies each ZIP member CRC, and local range/member SHA-256 values are recorded. **The full audio archive was not acquired and its publisher MD5 was not verified.** This distinction is retained in the manifest.

JAMS references are preserved unchanged. Six string-derived contour and note annotations determine monophonic/polyphonic reference states. These are annotation-derived estimates, not universal ground truth. Performer and lead-sheet grouping remain explicit to prevent treating related performances as independent split families.

## Evaluation definitions and review corrections

`scripts/evaluate_guitarset_pitch.py` compares YIN and pYIN over the common 65–1000 Hz range, with additional native-range results. A 20 ms reference grid uses nearby contour points within 4 ms. Prediction tolerances are 34 ms for sparse YIN and 6 ms for pYIN. Results report detection coverage, 50-cent accuracy with missed predictions included in the denominator, median absolute error on detected frames, octave-error fraction and separate polyphonic prediction coverage.

Frames outside annotated notes are labeled `no_annotated_note`; `pitched_fraction_outside_annotated_notes` is a diagnostic and **not automatically a false-positive rate**. Malformed voiced-zero-Hz reference points are retained as issues and cause unknown states, including outside note intervals. Active notes lacking nearby matching contour are unknown. No interpolation across gaps is performed. Per-item hash/parse failures are now recorded within the failure handler so one failed item does not silently leave the entire run without a recorded reason.

The [completed pilot results](../benchmarks/guitarset-pilot/evaluation-0017067b068c45a6bd298350671d0d4f/results.json) compare eight recordings over the common range. Mean per-recording 50-cent monophonic accuracy was **0.70864 for YIN** and **0.75233 for pYIN**. pYIN improved six recordings and worsened two. Summed worker time was **37.953 seconds for YIN** versus **201.624 seconds for pYIN**. These are macro development results from one lead-sheet group, not independent broad coverage. The additional runtime and mixed per-recording outcomes remain visible; no analyzer default promotion is made.

## Relative attack timing module

`timing.py` implements positive spectral-flux attack candidates and observations relative to explicitly supplied beat events. It records beat-relative phases, residuals against two/three/four equal subdivisions, and a limited offbeat-phase observation. These are acoustic timing measurements, not identified drum hits, note onsets, intended swing, meter or style. Denser grids fit more events by chance and are not ranked as better groove.

The module is now integrated as `analysis.attacks` and `analysis.timing`. Baseline timing uses the baseline estimated beat sequence; selecting BeatThis recomputes the observations against its selected beat sequence. Review fixes include finite timeline checks, a ceiling-rounded 50 ms minimum attack separation, exactly-two-attack eligibility and a quiet-frame gate. These checks improve implementation semantics without establishing groove accuracy.

## Current verification boundary

Focused checks passed: **10 pitch tests, 7 pitch-evaluation tests and 4 timing tests**. No new full build 06 suite result or real-reference pitch result is claimed. The preceding build 05 integrated result was **177 tests in 48.00 seconds**, exit 0; 83 installed packages were compatible and compileall passed. The subsequent version-only update to 0.5.0 was editable-installed and CLI-verified. Those prior checks do not validate newer build 06 changes.

## Completed integrated verification and next experiment

Fresh integrated verification passed **206 tests in 58.54 seconds**, exit 0, after pitch-pilot and timing integration changes. Engine version remains 0.5.0 at this checkpoint; a planned metadata-only version update is separate from these results.

A Basic Pitch ONNX adapter is being developed next. It has not yet completed inference or validation. GuitarSet is known to overlap its training data, so any future GuitarSet results for that adapter must be labeled training-overlap diagnostics rather than held-out generalization evidence. No completed Basic Pitch capability is claimed here.
