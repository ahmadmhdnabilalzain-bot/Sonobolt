# Build 12 — rhythm diagnostics, fine pitch observations and instrument evaluation

## Verified implementation

The final integrated suite passed **546 tests in 92.16 seconds**, exit 0 (`.runtime/verification/build12-final-tests.txt`). This includes the later offline downbeat helper, replacement-provenance fix and text/uncertainty evaluators. Report JavaScript syntax and Python compilation passed at the earlier checkpoint; uv checked all 83 installed packages as compatible. Runtime remains 0.9.0 and schema 0.2.0 during continued development. Interactive browser behavior was not verified in this build.

### Pulse cycles

The musical map now preserves pulse intervals, nearest matched downbeat anchors, counts between adjacent matched anchors and half/reference/double rate alternatives. Unmatched anchors remain explicit. A dominant count is unknown when tied. These observations are arithmetic relative to estimated events; they do not establish meter or intended tempo changes. Forty-five focused cases cover bounds, ambiguous matches, chronology and deterministic validation.

The stored guitar example produced 24 intervals and 21 cycles, including 18 one-pulse cycles. This is evidence of questionable model output, not a one-beat time signature.

### Fine pitch distribution

Detailed original and estimated-bass pitch branches now include duration-weighted octave-folded frequency distributions with 10-cent default bins. Circular interpolation preserves positions between conventional notes; it does not snap frequencies to twelve note classes. Pitched, unpitched and unknown support are separate. Frame support is limited to one hop and clipped at adjacent midpoints and source boundaries. Uncalibrated periodicity scores are not confidence weights.

The distribution binds consumed frame times/frequencies and configuration through a digest and deterministic validation. Original trajectories retain register, which octave folding removes. No tuning system, key, scale, maqam or instrument identity is inferred. Seventeen focused tests passed.

A two-second synthetic tone at A440 plus 50 cents passed through the full pitch worker. Its dominant bin was 50 cents, containing 92.10% of pitched support; total pitched support was 1.995 seconds. Worker time was 7.141 seconds at 236.07 MiB peak sampled RSS. This checks one controlled frequency, not music accuracy. Compact evidence: `.runtime/verification/pitch-distribution-reviewed.json`. A regenerated real bass report is `outputs/20260916-030625-127996-2a6057d048-6d312b2e03f2/analysis.json`.

## Beat model frontend comparison

Sixteen fresh bounded workers compared native soundfile/SoXR preparation with existing FFmpeg 22,050 Hz preparation across eight GuitarSet excerpts. Both completed all clips. Native/current macro beat F1 was 0.664393/0.663975 and downbeat F1 0.487569/0.504547 at the frozen 70 ms tolerance. Both achieved 5/8 exact tempo and 7/8 allowing half/double interpretations. GuitarSet overlaps model training and these recordings share musical material.

Native preparation did not repair the questioned excerpt: both paths returned 25 beats and 22 downbeats. The installed minimal postprocessor snaps every downbeat peak to the nearest surviving beat without a distance limit; observed shifts reached one second. Details and identities are in [the parity review](BEAT-THIS-PARITY-REVIEW.md).

A separate offline candidate limited snapping to 70 ms without imposing meter. All 26 retained-logit replays matched the original baseline events exactly before comparison. Candidate downbeat macro F1 slightly worsened on GuitarSet: native 0.487569 to 0.484548 and FFmpeg 0.504547 to 0.501910. GTZAN feature-only F1 stayed 0.724620, with all final downbeat events unchanged. This is not an accuracy improvement and remains an offline diagnostic. Thirty-five focused tests passed; no inference/default change occurred. See [the constraint experiment](DOWNBEAT-CONSTRAINTS.md).

## Instrument evidence

The official OpenMIC archive was verified against publisher MD5 and a local SHA-256. The initial frozen diagnostic contains 35 tracks from 35 artists, with known labels for all 20 classes. Unknown labels are excluded rather than treated as negatives. Selection deliberately enriches class support; its precision is not population precision. AudioSet recording overlap is unknown.

At the frozen 0.5 threshold, Cnn6 produced **4 true positives, 0 false positives and 41 false negatives** across 83 known class cells. Macro recall was 0.0875. Macro average precision was 0.966667, but only 3–7 known cells per class supported that ranking statistic; it is not recognition accuracy. All 35 workers completed, totaling 144.419 seconds with maximum RSS 294.84 MiB. Full results are in `benchmarks/openmic-pilot/panns-evaluation-aaab2ac1aca4402ea28fb2087975a65a/results.json`.

### Separate calibration and test completed

New cohorts were frozen before predictions: 120 official-training calibration excerpts and 68 new official-test excerpts. Tracks, artists, samples and source hashes are disjoint across these cohorts and the original pilot. The calibration cohort has at least six known positives and six negatives per class. Test quotas could not all be filled under those restrictions; piano and synthesizer have no known negatives, so their specificity and balanced accuracy must remain undefined.

The threshold utility maximizes balanced accuracy on calibration labels only, processes tied scores together and requires at least five known examples of each sign. It saves the learned map before any new test prediction. Held-out evaluation cannot refit or substitute a default for an unavailable threshold. Eleven focused tests passed. All 120 calibration and 68 test jobs succeeded; all 20 classes met calibration support guards. The learned map was persisted and its timestamp/hash verified before the first test job. Every worker retained the 3 GiB memory ceiling, 600-second deadline and 256 MiB available-RAM floor.

On the new test cohort, baseline versus fitted decisions yielded 11 versus 47 true positives, 0 versus 21 false positives, 82 versus 61 true negatives and 53 versus 17 false negatives. Macro balanced accuracy rose from 0.586574 to 0.775364 across 18 defined classes. Thirteen classes improved, two were unchanged and three worsened: banjo, cello and ukulele. Piano/synthesizer lacked negatives and remain excluded from balanced accuracy. Total worker time was 795.075 seconds, maximum sampled RSS 295.15 MiB. All 188 prediction hashes and frozen identities were verified. See [the full report](../benchmarks/openmic-calibration/RESULTS.md).

The separate exact sampling intervals emphasize limited support: voice sensitivity and specificity each observed 3/3, but each marginal 95% interval spans approximately 0.2924–1 under binomial assumptions. Selection, dependence, annotation errors and training overlap are additional limitations. The thresholds improve this cohort's recall while increasing false detections; no production default changed.

## Further integration and reference preparation

Rerunning a derived branch now replaces stale displayed/formal provenance. Ten focused fusion tests passed, and a real stored pitch/note report was reattached twice with identical results and full validation. A separate uncertainty module adds conditional exact binomial intervals for fixed-rule per-class sensitivity/specificity; 15 tests passed. These do not address selection bias, label errors, training overlap or simultaneous class coverage. [SciPy method documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats._result_classes.BinomTestResult.proportion_ci.html) identifies the exact interval API used.

Detailed text scoring separates raw codepoint CER from explicit normalization and omits WER unless whitespace segmentation is deliberately selected. Ten text tests including the prior scorer passed. This is evaluation infrastructure, not improved transcription.

Six paired Japanese PJS singing/speech recordings and independently mapped original-script source sentences are available. Source sentences are not fresh human verification of performed omissions/repetitions. One original phoneme file exceeded its recording duration and is excluded as valid timing; corrected labels fit structurally, without proving word alignment. A serial base/small comparison has been released to run after the 546-test verification, using automatic language, unchanged vocal gates and no reference prompt. [Reference audit](MULTILINGUAL-SINGING-READINESS.md) records sizes, identities, terms and limitations.

## Remaining scope

Broad Arabic instrument coverage, accurate singing transcription, reliable chorus occurrences, musical roles, calibrated cross-branch interpretation and autonomous artistic transition/set planning remain unfinished. Passing technical tests and narrow pilots do not satisfy those gates. Continue implementation and independent evaluation under PLAN.md.
