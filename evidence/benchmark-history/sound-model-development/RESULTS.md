# Fixed-context Cnn6/Cnn14 development comparison

Frozen selection: selection.json. Full results and all fresh worker artifacts: evaluation-86e5de853d514655bf76a2bc3791782a/results.json. Historical Cnn6 raw outputs remain at their SHA-verified prediction_path entries.

All 14 fresh Cnn14 jobs succeeded with unchanged ten-second context and thresholds. No smoke result was reused. Cnn6 ten-second baseline outputs were reused after matching all source/model hashes and recomputing every stored 527-class interval with the current taxonomy and threshold function. Both models have identical label/ontology asset hashes. The full sound_tags.py hash differs from the historical experiment because optional model/context selection was added; exact baseline score/group/label parity was verified rather than claiming byte-identical source.

| Fixed diagnostic | Cnn6 | Cnn14 |
|---|---:|---:|
| Singing clips with any vocal score >=0.5 | 1/6 | 1/6 |
| Singing clips with majority vocal presence | 1/6 | 1/6 |
| Singing clips with majority vocal_only | 0/6 | 1/6 |
| Singing macro vocal-presence duration | 14.10% | 12.97% |
| Guitar clips with any false vocal presence | 0/8 | 0/8 |
| Guitar clips with majority instrumental_only | 8/8 | 8/8 |
| Guitar macro instrumental_only duration | 97.40% | 97.40% |
| Maximum sampled process-tree RSS | 322.93 MiB | 1223.98 MiB |
| Sum worker elapsed time | 46.736 seconds | 65.205 seconds |

Cnn14 female2-scales has vocal_only for 77.79% of its duration (maximum voice score 0.817279). The other five singing clips remain entirely uncertain. Cnn6's sole majority vocal-presence detection was female1-long_tones, whose content label remained uncertain. Larger architecture therefore changes which example is detected and improves one content label, but does not improve singing-presence clip count here. These results do not support promoting Cnn14 as a general solution.

Labels come from the recording protocol, not detailed human activity timings. Training overlap is unknown. Guitar recordings share one lead sheet, and the six singing recordings cover a narrow protocol. This is a development comparison motivated by earlier failures, not an unbiased held-out model selection test. Scores remain uncalibrated. No threshold or default was changed.
