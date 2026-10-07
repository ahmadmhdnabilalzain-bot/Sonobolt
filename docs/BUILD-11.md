# Build 11: loop observations, filter execution and instrument evaluation

Local implementation checkpoint: installed version 0.9.0; additive schema 0.2.0. This build does not complete the music-understanding or autonomous-performance gates.

## Loop boundary observations

`analyze --loop-regions` runs after optional note/lyric branches. `loop-regions AUDIO REPORT_JSON` measures against an existing report. Default candidate lengths are 2, 4, 8 and 16 estimated pulses; at most 64 chronological proposals are sampled across the recording. This is not a ranking of musical suitability or a time-signature claim.

Canonical 44,100 Hz stereo cut positions are start-inclusive and end-exclusive. Measurements keep sample jump, nearby derivative RMS, boundary level difference, spectral distance, neighborhood waveform recurrence and pulse-wrap interval mismatch separate. Silence, constant samples and concentrated spectra are flagged as low-information observations. Word/note crossings reference estimates, with unavailable timing remaining unknown. Source and relevant analysis-input identities bind each result to its evidence.

The decoder writes a bounded temporary WAV, then reads at most 4,410 stereo frames per boundary neighborhood. At the existing 20-minute input limit, canonical temporary PCM is approximately 423 MB. No source audio is overwritten, no fade is applied, and no loop is certified musically safe.

Initial real-audio CLI replay completed in 7.5 seconds on the 22.324-second GuitarSet excerpt, before subsequent review corrections. This establishes execution only. Final verification and reviewed replay are recorded below when complete.

## Filter sweep in an actual transition

The optional `transition --outgoing-filter highpass --filter-start-hz 80 --filter-end-hz 4000` applies a smooth logarithmic cutoff trajectory during the outgoing overlap. Low-pass mode is also available. It uses an explicit first-order matched-pole low-pass, or its complementary high-pass residual; it is not a resonant DJ mixer emulation.

The prepared deck prefix stays unchanged. The first up-to-50 ms of the overlap inserts the filter with a smooth dry/wet ramp. Frame length remains exact and the intermediate uses DOUBLE samples before the renderer's existing constant sample-peak attenuation. No true-peak limiter or automatic technique selection is added.

The primitive has 14 focused tests, including independent SciPy recurrence parity and theoretical sinusoidal response. Wrapper/renderer tests cover preserved prefix and source identity, exact duration, spectrum changes, failure cleanup and finite output. The combined filter/deck/transition identity selection passed 24 tests in 3.37 seconds.

A real explicit-cue smoke using the two licensed librosa example recordings produced `outputs/transition-624bd172406045dd9ef7efa4642089df/transition.wav`: 882,000 stereo frames, exactly 20 seconds, with a four-second overlap. Measured integrated loudness was −19.5 LUFS and true peak −4.4 dBFS (FFmpeg summary precision 0.1). Both original hashes and effect input/output hashes are retained in `performance.json`. Cues and tempo were explicit; this is not a beatmatching or musical-quality benchmark.

## Instrument-evaluation foundation

`instrument_evaluation.py` implements masked multi-label metrics: unknown instrument annotations are excluded rather than treated as negatives. Per-class average precision groups equal scores, threshold metrics have explicit support counts, and undefined values remain null with separate macro denominators. A partition audit detects supplied sample/recording-group overlap across train, validation and test; it cannot detect unidentified recording aliases or certify encoder-training independence.

The initial 21 focused tests passed in 0.18 seconds; an additional class-name input guard was included in integrated verification. No model was fitted or acquired. The separate readiness review identifies EfficientAT/OpenMIC as a possible next experiment, with unresolved checkpoint-license coverage and practical source acquisition. Existing PANN models can later be compared on supported categories without that encoder dependency.

## Integration corrections

- Nonfinite derived durations cannot bypass fusion's source-timeline comparison.
- The report displays the selected sound-classifier window duration rather than a hard-coded two seconds.
- Loop evidence must be recomputed if its rhythm, note or lyric inputs change.
- Partial lyric coverage cannot establish zero word crossings in untranscribed passages.

Fresh integrated verification passed **411 tests in 68.84 seconds**, exit 0, with output in `.runtime/verification/build11-tests.txt`. This preceded the metadata-only 0.9.0 update. The final loop module has 39 focused cases, including review corrections and bounded input projection.

A reviewed replay of the existing six-branch guitar map completed and passed report validation: `outputs/20260916-023600-280916-2a6057d048-40f797541262/analysis.json`. It retains 64 of 146 eligible proposals, estimated note crossings and unknown word coverage at every selected cut. No new lyric or note inference was run, and no musical loop accuracy is established. Static report JavaScript and compileall passed; current browser interaction remains unverified after the earlier browser policy block.
