# Estimated vocal-stem energy development pilot

Frozen selection and metrics: selection.json. Results, all 14 fresh separation jobs, their four float stems, identity hashes, source-activity measurements and complete quarter-second distributions: evaluation-8145f3953f34427da1d1800a08e97ece/results.json.

All 14 jobs completed using the installed torchaudio HDemucs MUSDB-HQ checkpoint, two-second segments and 25% overlap. No model download, prior separation reuse, content classification or threshold fitting occurred.

The predeclared whole-clip metric is the duration/frame-weighted mean squared RMS of the estimated vocal stem, divided by the sum of the four estimated stems' whole-clip energies. It is not the average of individual window fractions and does not represent a contribution to original mixture energy: cancellation/cross terms and separator leakage prevent that interpretation.

| Group | Clips | Whole-clip vocal fraction range | Vocal RMS dBFS range |
|---|---:|---:|---:|
| VocalSet singing protocol | 6 | 0.99976244 to 0.99999304 | -39.29 to -19.15 |
| GuitarSet acoustic guitar protocol | 8 | 0.00000498 to 0.03164621 | -89.43 to -48.26 |

All 48 positive-negative pairs rank in the expected direction: threshold-free pairwise rank AUC is 1.0 on this frozen development sample. This only establishes ranking on these recordings. It does not validate a general vocal classifier, mixed-music behavior, or a safe threshold.

Quarter-second windows tell a less uniform story. The guitar 01 solo recording has a duration-weighted 95th-percentile vocal fraction of 0.82785 despite whole-clip fraction 0.03165; guitar 05 solo has 0.75953 at its 95th percentile despite whole-clip fraction 0.000962. These windows should not be relabeled as voice. Full RMS and fraction trajectories are retained so low-energy behavior and leakage remain visible. Female1 singing's 5th-percentile window fraction is only 0.38798 despite a whole-clip value above 0.99995.

Peak sampled process-tree RSS was 826.56 MiB; sum of worker elapsed times was 166.392 seconds. Every job used a 3072 MiB ceiling, 600-second deadline and 256 MiB available-RAM floor. Model/configuration/source identities and all four stem hashes/frames were checked. Independent analytic checks passed for unequal-duration energy aggregation and all-zero input.

Limits: recording-protocol labels rather than detailed human activity timings; six narrow singing examples and eight related guitar recordings sharing a lead sheet; exact training overlap unknown. The publisher reports MUSDB-HQ training. Estimated vocal stems are not independent ground-truth voice signals. This development study was motivated by earlier Cnn6/Cnn14 classifier failures. No default, classifier threshold or content label was added.
