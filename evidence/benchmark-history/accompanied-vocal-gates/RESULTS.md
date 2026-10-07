# Accompanied vocal gate results

All56jobs complete, no failures;14case common coverage across all4conditions. Final all-module/source/output checks passed; evidence bytes verified and malformed JSON count0. No ASR run, tuning or default promotion. Protocol SHA256 `1e4925b9f0cd4d98ceb3b47c931ac92490b50522f5c28b6cfc882ef275d49a7f`.

| Condition | Vocal positives >=0.2 | Vocal positives >=0.5 | Guitar >=0.2 / >=0.5 | Silence >=0.2 / >=0.5 |
|---|---:|---:|---:|---:|
| Cnn6/2s | 2/8 | 0/8 | 0/4 / 0/4 | 0/2 / 0/2 |
| Cnn6/10s | 4/8 | 0/8 | 0/4 / 0/4 | 0/2 / 0/2 |
| Cnn14/2s | 0/8 | 0/8 | 0/4 / 0/4 | 0/2 / 0/2 |
| Cnn14/10s | 1/8 | 0/8 | 0/4 / 0/4 | 0/2 / 0/2 |

Larger context helps Cnn6 on this small positive cohort but still rejects half the known vocal clips. Cnn14 does not solve the observed weakness. Negative gate outcomes are not production ASR false-transcription rates. Scores are uncalibrated; all4conditions and both preregistered thresholds retained.

## Per-case maximum score and padding

Each cell is max vocal score / total appended zero seconds across windows. Padding does not enter duration-fraction denominators. Full intervals,527scores and source/result hashes remain in saved worker outputs.

| Case | Cnn6/2s | Cnn6/10s | Cnn14/2s | Cnn14/10s |
|---|---:|---:|---:|---:|
| en-line-000 | 0.294002 / 0.4900 | 0.317867 / 8.4900 | 0.167036 / 0.4900 | 0.217224 / 8.4900 |
| en-line-001 | 0.164275 / 0.1900 | 0.098103 / 6.1900 | 0.091128 / 0.1900 | 0.052397 / 6.1900 |
| fr-line-000 | 0.126714 / 1.0800 | 0.119117 / 7.0800 | 0.025009 / 1.0800 | 0.020330 / 7.0800 |
| fr-line-001 | 0.087986 / 1.1000 | 0.082746 / 7.1000 | 0.029051 / 1.1000 | 0.020652 / 7.1000 |
| de-line-000 | 0.034789 / 0.2700 | 0.036554 / 4.2700 | 0.061373 / 0.2700 | 0.045182 / 4.2700 |
| de-line-001 | 0.195324 / 0.2200 | 0.205020 / 8.2200 | 0.107376 / 0.2200 | 0.079708 / 8.2200 |
| es-line-000 | 0.184992 / 1.5300 | 0.227815 / 5.5300 | 0.135266 / 1.5300 | 0.065569 / 5.5300 |
| es-line-001 | 0.284652 / 1.5700 | 0.202271 / 5.5700 | 0.142056 / 1.5700 | 0.068321 / 5.5700 |
| guitar-00_BN1-129-Eb_solo | 0.051312 / 1.6756 | 0.034951 / 7.6756 | 0.048189 / 1.6756 | 0.023218 / 7.6756 |
| guitar-01_BN1-129-Eb_solo | 0.052028 / 1.6756 | 0.039174 / 7.6756 | 0.048241 / 1.6756 | 0.028607 / 7.6756 |
| guitar-00_BN1-129-Eb_comp | 0.052308 / 1.6756 | 0.040579 / 7.6756 | 0.048233 / 1.6756 | 0.026454 / 7.6756 |
| guitar-01_BN1-129-Eb_comp | 0.037069 / 1.6756 | 0.032473 / 7.6756 | 0.047297 / 1.6756 | 0.026091 / 7.6756 |
| silence-5s | 0.000000 / 1.0000 | 0.000000 / 5.0000 | 0.000000 / 1.0000 | 0.000000 / 5.0000 |
| silence-20s | 0.000000 / 0.0000 | 0.000000 / 0.0000 | 0.000000 / 0.0000 | 0.000000 / 0.0000 |

## Resources

| Condition | Summed worker seconds | Maximum process-tree MiB |
|---|---:|---:|
| cnn14-10s | 74.655 | 1224.957 |
| cnn14-2s | 73.764 | 1459.879 |
| cnn6-10s | 59.670 | 322.293 |
| cnn6-2s | 57.955 | 270.988 |

All14 Cnn6/2second cases exactly match earlier stored full interval records, including class scores and vocal evidence, with same source/model identities. `historical-parity.json` preserves paths/hashes. Global provenance fingerprints may differ because previously unrelated source modules changed; numeric equality is checked separately. `resource-summary.json` and original results remain separate artifacts.

Four songs/eight reference-assisted short excerpts are dependent; three contain vocables. Six negatives are reused development controls. No whole-song vocal localization, word timing, broad language accuracy or independent model-selection claim. Training overlap unknown. Prior VocalSet Cnn14 weakness remains relevant. No threshold was fitted and no default changed.
