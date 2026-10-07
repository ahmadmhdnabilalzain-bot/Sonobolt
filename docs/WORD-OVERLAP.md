# Simultaneous estimated word activity

`djai.word_overlap.compare_word_activity(first_report, second_report, *, first_start, first_end, second_start, second_end, second_tempo_multiplier=1.0)` compares explicit source regions without inference or audio processing.

The first region uses unchanged speed. A second-source time maps to `(time - second_start) / second_tempo_multiplier`; region lengths must match within 1 nanosecond after transformation. Tempo is bounded to 0.8–1.25. Source durations and regions are finite and within 1,200 seconds. Branch source hashes and durations must match their containing reports. This pure observation checks report identities; it does not rehash source audio.

Only words from a complete lyric branch, accepted transcription windows and estimated segments contribute activity. Each accepted segment with explicit valid word timing provides estimated timing coverage. Missing ASR, skipped windows, empty word timing and gaps outside those segments remain unknown. Even inside coverage, gaps between reported words do not establish verified silence. Rejected decoder candidates never count as accepted words.

Word intervals are clipped, transformed and unioned before intersection. Duplicate or overlapping words cannot double-count duration; touching half-open endpoints have zero overlap. Results include each source's reported activity, accepted word-timing coverage and unknown duration, plus simultaneous reported activity and joint coverage. There is no text output or artistic clash score.

Each interval summary retains the full duration and count while exposing at most 256 intervals, with explicit omitted counts. Inputs are bounded to 100,000 counted segments/words and 100,000 windows; projected hashing is limited to 32 MiB. Consumed timing/status/provenance inputs have separate SHA-256 bindings, and the transformation plus bindings receive a query SHA-256. The implementation fingerprint binds the module code. Unused lyric text is deliberately excluded.

Focused verification: **26 tests passed**, covering transformed timing, touching endpoints, duplicates, unknown/skipped coverage, malformed values, identity mismatch, input/output bounds and binding changes. No inference or audio jobs were run. This is a B13 observation foundation, not automatic transition selection or a judgement of whether simultaneous vocals sound good.

## Container and roundoff policy

Declared window bounds must contain segment bounds, and segment bounds must contain word spans. Structural checks also apply to skipped windows and empty segments with declared bounds: malformed evidence is rejected, not silently treated as silence or moved. Missing bounds on a segment with timed words are derived from those words; missing window bounds use the source timeline. A containment tolerance of **1 microsecond** accepts floating-point roundoff while preserving the original timestamps exactly. Larger overruns raise an unsupported-evidence error, including outputs that a production word filter may have retained outside its segment. Source-range validity remains strict.


## Candidate integration and stored-output checks

Pulse candidate search now attaches `word_activity_comparison` using the exact planned overlap and incoming tempo multiplier. Candidate records retain aggregate durations, source/input/query identities and counts; interval arrays are deliberately omitted and their omission counts are explicit to bound the complete search record. The selected single-candidate performance also retains this evidence. Ranking criteria remain pulse residual and tempo change; reported word intersection is not an artistic clash score.

Twenty-six candidate/comparison integration tests passed in 5.24 seconds, including one second of simultaneous estimated words after a 1.2x tempo transform and seven seconds of unknown coverage. The word-overlap module's later validation suite passed 26 tests independently.

A replay of the previously saved guitar/Karissa search preserved all 135 plans and 13 Pareto alternatives. All their lyric overlap coverage remains unknown. Evidence: `benchmarks/word-overlap/real-search-replay.json`, with both original report hashes and the prior search hash. A separate replay of two regions of one previously analyzed speech recording reported 2.4 seconds of simultaneous estimated word activity and 1.6 seconds of unknown coverage. Evidence: `benchmarks/word-overlap/saved-speech-replay.json`. These are integration replays, not independent word-timing or musical-clash accuracy measurements. No new audio rendering was needed for this metadata-only addition.
