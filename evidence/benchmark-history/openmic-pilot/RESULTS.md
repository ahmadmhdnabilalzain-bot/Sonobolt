# Frozen OpenMIC PANN instrument diagnostic

All **35 of 35** local Cnn6 jobs completed. The fixed **0.5** cutoff found **4 of 45** annotated positive instrument cells, with **0 of 38** known negative cells classified positive. Unknown annotations were excluded, not treated as negatives.

This is an enriched case-control selection: 35 recordings and 35 artists, selected for known positive/negative class support. It does not estimate population precision or prevalence. Each class has only 3–7 known cells, making its ranking metric coarse and uncertain. AudioSet training-recording overlap is unresolved.

## Frozen method

Cnn6, ten-second windows; maximum over explicitly mapped labels within a window, then duration-weighted whole-clip mean. Mapping, aggregation and 0.5 cutoff were frozen before predictions. No threshold fitting or default promotion occurred. All 527 raw class scores remain in the referenced worker outputs.

## Results

Macro average precision is **0.96667** across all 20 classes. This is a ranking statistic, not 96.7% recognition accuracy. Macro recall at the fixed cutoff is **0.0875**, and macro F1 is **0.12**. Macro precision is 1.0 only over the **four classes with any positive prediction**; it is undefined for the other 16 and must not be presented as perfect general precision.

| Class | Known positive / negative | AP | TP / FP / FN |
|---|---:|---:|---:|
| accordion | 2 / 1 | 1.0000 | 0 / 0 / 2 |
| banjo | 2 / 1 | 1.0000 | 0 / 0 / 2 |
| bass | 2 / 2 | 1.0000 | 0 / 0 / 2 |
| cello | 3 / 3 | 1.0000 | 0 / 0 / 3 |
| clarinet | 2 / 3 | 1.0000 | 0 / 0 / 2 |
| cymbals | 3 / 1 | 1.0000 | 0 / 0 / 3 |
| drums | 2 / 1 | 1.0000 | 0 / 0 / 2 |
| flute | 2 / 1 | 0.8333 | 0 / 0 / 2 |
| guitar | 2 / 2 | 1.0000 | 0 / 0 / 2 |
| mallet_percussion | 2 / 3 | 1.0000 | 1 / 0 / 1 |
| mandolin | 4 / 3 | 1.0000 | 1 / 0 / 3 |
| organ | 2 / 1 | 1.0000 | 0 / 0 / 2 |
| piano | 2 / 3 | 1.0000 | 1 / 0 / 1 |
| saxophone | 2 / 1 | 0.8333 | 1 / 0 / 1 |
| synthesizer | 3 / 1 | 1.0000 | 0 / 0 / 3 |
| trombone | 2 / 2 | 0.8333 | 0 / 0 / 2 |
| trumpet | 2 / 1 | 0.8333 | 0 / 0 / 2 |
| ukulele | 2 / 5 | 1.0000 | 0 / 0 / 2 |
| violin | 2 / 2 | 1.0000 | 0 / 0 / 2 |
| voice | 2 / 1 | 1.0000 | 0 / 0 / 2 |

Maximum sampled worker RSS: **294.84 MiB**. Sum of worker elapsed times: **144.419 seconds**. Each job retained the 3 GiB memory ceiling, 600-second timeout and 256 MiB available-memory floor.

## Traceability and next experiment

Full measurements: `panns-evaluation-aaab2ac1aca4402ea28fb2087975a65a/results.json`. Frozen references: `selection.json`; mapping and policy: `panns-protocol.json`. Original source licenses, track groups, publisher checksums and local SHA-256 are retained.

The result motivates a separate calibration experiment; lowering the cutoff on these same evaluated cases would not independently validate improvement. New calibration and test cohorts are being selected from separate publisher partitions with additional recording/artist separation, excluding this pilot. The current engine defaults remain unchanged.
