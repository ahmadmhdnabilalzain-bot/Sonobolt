# Build 08 — measured stem activity and rhythm feature pilot

Installed engine version is **0.7.0**, with additive musical-map schema **0.2.0**. The complete music-understanding and autonomous DJ goal remains unfinished.

## Measured source-activity foundation

`source-activity` measures an existing complete separation record; `analyze --source-activity` creates/reuses aligned separation and attaches the result to the report. Four unique drums/bass/other/vocals stems must have matching identity, origin zero, 44.1 kHz stereo samples and aligned frame counts within 1,200 seconds. Original source, manifest and stem hashes are checked before and after measurement.

Quarter-second windows preserve both channels, with an exact short final window. Measurements include linear RMS, sample peak, nullable RMS dBFS and normalized sums of separate stem energies. All-zero windows have null energy fractions. These are **measurements on estimated stems**, not original-mixture source contributions: cross terms and separation leakage prevent that interpretation. Stem names do not establish instruments, musical roles, vocal presence, entrances, tension or perceptual energy. This is only a measurement foundation for B10/B11.

The [real replay smoke record](../.runtime/verification/source-activity-smoke.json) produced **90 windows in 0.433 seconds**. Eleven focused module tests covered stereo cancellation, bounded reads, uneven tails, silence, identity changes, alignment and finite samples. Report controls passed static JavaScript checks; interactive browser verification remains unavailable under the existing policy restriction.

## Feature-only GTZAN rhythm pilot

[Completed results](../benchmarks/gtzan-features-pilot/evaluation-461fef16eb2a4449a5286f645be6fa32/results.json) cover ten deterministic genre-stratified feature items. BeatThis small0 achieved macro beat F1 **0.900019** and downbeat F1 **0.724620**. Tempo matched within 4% for **9/10**, and **10/10** when half/double alternatives were allowed. Event matching uses 70 ms tolerance, first-position downbeat references and no initial-beat trimming.

This evaluated supplied features only: **original audio, decoder, feature extraction and the baseline were not tested**. GTZAN is excluded from small0 training at dataset level; underlying song/artist overlap is unverified. The ten-item pilot is not whole-GTZAN accuracy, and genre/reference errors and recorded selection exclusions remain limitations. Timing-error summaries condition on matched events and must accompany F1. No default change or model promotion is made.

## Provenance and verification status

Three additional formal adapter records now preserve sound-evidence, detailed-pitch and polyphonic-note provenance alongside the new measured source-activity adapter. Source-activity evidence identifies its separation checkpoint and configuration while retaining measured semantics.

`Setup-Notes.ps1` passed through its existing-runtime path; clean installation remains unverified. Static JavaScript, module checks and prior integrated results are separate evidence. Initial integrated verification passed **261 tests in 41.76 seconds**. After the passage and rendering fixes below, **272 tests passed in 42.59 seconds**, exit 0: [test log](../.runtime/verification/build08-render-tests.txt). An earlier focused run passed 27 tests in 1.05 seconds but emitted a shared-system-TEMP cleanup PermissionError; the integrated `Test-DJAI.ps1` run used project-local TEMP and completed cleanly. No suite failures remain. Broad coverage, reliable second-chorus handling, interpreted roles/energy and autonomous artistic performance remain unfinished.


## Passage and renderer follow-through

Passage comparison now includes duration-weighted squared RMS of overlapping stem-activity windows. Exact silence and unavailable evidence remain different; cropped quarter-second windows assume uniform energy within those boundary windows. This is measured evidence, not a vocal-clash or artistic score.

The renderer now preserves unattenuated finite mixtures in a DOUBLE temporary WAV before applying attenuation, and checks finite samples both before and after float32 conversion for publication. A regression with finite +/-1e40 input verifies finite output, sample ceiling and exact length. DOUBLE doubles temporary intermediate disk usage.

Pulse execution now binds the analysis source hashes to deck preparation and checks prepared identities before rendering. Changed sources fail rather than attaching an old beat plan to new audio. A real two-recording render completed with both hashes retained: [performance](../outputs/transition-944eac1259f64ecfb9f02a661006e995/performance.json). Its12.2179365-second output remains an unvalidated musical candidate.

[Actual rendered-pulse evaluation](../benchmarks/rendered-pulse-pilot/evaluation-d08d5dddf8b9486d977b0bf14f923061/results.json) measured known stereo-separated pulse fixtures through Rubber Band and simultaneous EQ. Maximum overlap errors were0.113ms at equaltempo and6.145ms at incomingtempo1.2, within the frozen20ms operational tolerance. Both rendered exactly529200frames/12seconds. A deliberate40ms in-memory delay failed the gate. This validates those technical configurations only, not musicbeat detection or perceivedtransition quality.

The new automatic source-activity CLI path also completed on the22.324-second realguitar fixture in25.6seconds: [report](../outputs/20260916-014557-573357-2a6057d048-b86db718cba4/analysis.json). Source activity, sound classification and separation each retain their distinct provenance and uncertainty.
