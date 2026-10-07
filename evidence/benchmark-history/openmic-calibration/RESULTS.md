# OpenMIC threshold calibration experiment

Completed 120/120 calibration and 68/68 held-out jobs without failures. No defaults changed.

Source/recording/artist disjointness was checked across calibration,test and the 35-recording original pilot. The model remains Cnn6 with frozen 20-class mapping and 10-second aggregation. Unknown reference cells were excluded.

## Held-out result

The recall gain has a false-positive cost: over known class-recording cells, the fixed 0.5 baseline produced 11 TP / 0 FP / 82 TN / 53 FN, while the fitted map produced 47 TP / 21 FP / 61 TN / 17 FN. These sums describe observed decisions; cells are not independent samples, and the enriched cohort does not establish population precision.

| Metric | Fixed 0.5 | Frozen learned map |
|---|---:|---:|
| Macro balanced accuracy, 18 defined classes | 0.586574 | 0.775364 |

Of 18 classes with both reference outcomes, 13 improved, 2 were unchanged and 3 worsened. Banjo, cello and ukulele worsened. Piano and synthesizer have zero known test negatives: specificity and balanced accuracy remain undefined; they are excluded from this macro. Small denominators prevent interpreting this as broad instrument accuracy.

| Class | Test positives | Test negatives | Baseline BA | Learned BA | Frozen threshold |
|---|---:|---:|---:|---:|---:|
| accordion | 2 | 6 | 0.5000 | 1.0000 | 0.02594906 |
| banjo | 4 | 4 | 0.6250 | 0.5000 | 0.03097118 |
| bass | 1 | 7 | 0.5000 | 0.7857 | 0.01783598 |
| cello | 5 | 2 | 0.6000 | 0.5000 | 0.01060654 |
| clarinet | 1 | 6 | 0.5000 | 0.7500 | 0.00872531 |
| cymbals | 5 | 1 | 0.5000 | 0.9000 | 0.00466502 |
| drums | 2 | 3 | 0.7500 | 0.8333 | 0.00387661 |
| flute | 4 | 6 | 0.5000 | 0.5000 | 0.01554319 |
| guitar | 3 | 3 | 1.0000 | 1.0000 | 0.06726856 |
| mallet_percussion | 3 | 2 | 0.5000 | 0.6667 | 0.13274081 |
| mandolin | 2 | 5 | 0.5000 | 0.7500 | 0.08284001 |
| organ | 1 | 3 | 0.5000 | 1.0000 | 0.20862700 |
| piano | 6 | 0 | undefined | undefined | 0.19135265 |
| saxophone | 3 | 3 | 0.5000 | 1.0000 | 0.05532184 |
| synthesizer | 4 | 0 | undefined | undefined | 0.05196760 |
| trombone | 3 | 6 | 0.5000 | 0.6667 | 0.00744454 |
| trumpet | 4 | 8 | 0.5000 | 0.6875 | 0.04582030 |
| ukulele | 2 | 6 | 0.7500 | 0.6667 | 0.03724330 |
| violin | 6 | 8 | 0.6667 | 0.7500 | 0.15998128 |
| voice | 3 | 3 | 0.6667 | 1.0000 | 0.10345437 |

## Freeze and resources

All 20 classes met calibration support of at least 5 positives and 5 negatives. Calibration maximized balanced accuracy with higher-threshold tie selection. The learned JSON was saved before the first held-out job; both file timestamp ordering and the recorded SHA were verified.

Learned-map SHA256: `f51c0a07b9841019ee0927c0dc4f3aab26f49d69435fdff9a5d6d2b4605d4c3e`.

Calibration worker elapsed sum: 511.659 seconds; held-out sum: 283.416 seconds; total 795.075 seconds. Maximum sampled process-tree RSS: 295.15 MiB. Every job used 3072 MiB / 600 seconds / 256 MiB available-floor limits. Final verification matched all frozen cohort/protocol/map/script identities and all 188 raw prediction hashes.

## Interpretation limits

This is threshold selection on uncalibrated scores, not probability calibration. Licensed cohorts were enriched for annotation support; they do not estimate population prevalence. Label uncertainty, taxonomy mismatch and unknown encoder training overlap persist. Some test classes have only one known positive or negative. The original pilot was excluded by source andartist; no test predictions were used to fit the map. Improved macrobalanced accuracy does not establish perceptual quality or justify a default switch.

Raw results and artifacts: `evaluation-bc010e132be84c818c475fd22aa086b0/results.json`; frozen thresholds: `evaluation-bc010e132be84c818c475fd22aa086b0/learned-thresholds.json`; run log: `.runtime/verification/openmic-calibration-run.txt`.
