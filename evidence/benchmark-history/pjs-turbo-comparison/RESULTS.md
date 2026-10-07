# Matched PJS small versus prequantized turbo: results

All 36 serial jobs completed successfully; no failed cases, missing outputs or truncated diagnostics. Final source/reference/model/package/code checks passed. The exact protocol-bound source files are preserved under the evaluation's `frozen-code`, with a manifest binding protocol/result hashes. No defaults changed.

Evaluation: `evaluation-02ea357885d94513b86946a595fc0dc3`. Original `results.json` remains unchanged. Separate `matched-summary.json` binds the original result and coverage-aware summary implementation. Log: `.runtime/verification/pjs-turbo-comparison-run.txt`.

Protocol SHA256: `c3b6cf2738712b33c3897c8262538a78018e0789342422bd57bf36c996f5a6e0`.

## Forced-decoding scope

**Both outer vocal and silence gates were bypassed. The 4/6 negative-control outcome is not a production false-positive rate.** Full production gating was not evaluated in this experiment. `case-diagnostics.json` preserves each case's language hypotheses/detected language where reported, accepted-text character count, raw candidate character count and resource measurements. Small reports hypotheses without a separate detected-language field; none is invented.

## Main tradeoff

Turbo reduced errors on this new six-sentence singing cohort, but produced accepted current-policy text on all four guitar controls. Small produced no accepted text on any of the six controls. This is evidence against promoting forced turbo decoding without addressing false text on non-vocal audio.

| Current-policy metric | Small INT8 | Prequantized turbo INT8 |
|---|---:|---:|
| Song raw CER, six recordings / 187 reference codepoints | 160/187 = 85.56% | 33/187 = 17.65% |
| Song normalized CER | 157/187 = 83.96% | 33/187 = 17.65% |
| Speech raw CER, six recordings / 187 reference codepoints | 41/187 = 21.93% | 23/187 = 12.30% |
| Speech normalized CER | 33/187 = 17.65% | 20/187 = 10.70% |
| Negative controls with observed nonempty text | 0/6 | 4/6 |
| Observed characters on negative controls | 0 | 45 |
| Definite empty / unknown controls | 6 / 0 | 2 / 0 |

All four turbo nonempty negatives were GuitarSet recordings. Both constructed silence controls were empty for both models. These controls are reused development cases, and guitar non-vocal reference status is based on recording protocol, not a new human audit of every sample.

Turbo improved normalized song error counts on all six sentence IDs. Speech improved on five but regressed on pjs025 (small 3 errors, turbo 6). The shared scorer retains repetitions and spelling differences, uses Unicode codepoints, and omits Japanese WER. Raw unfiltered diagnostic candidate song CER was small 158/187 normalized, turbo 33/187; this text is not accepted transcription. Speech raw candidate metrics equal current-policy metrics in this run.

## Resource evidence

| Backend | Jobs | Summed worker elapsed | Maximum process-tree RSS |
|---|---:|---:|---:|
| Small INT8 | 18 | 222.609 seconds | 705.188 MiB |
| Prequantized turbo INT8 | 18 | 618.452 seconds | 1601.801 MiB |

Summed worker elapsed is 841.061 seconds (14.02 minutes), excluding freeze/check/report overhead. Every worker used the existing 3 GiB / 600-second guard and available-memory floor. No retry, guard relaxation or failed output substitution occurred. This measures these short inputs on this machine, not long-song feasibility.

## Scope

The same 12 newly selected positive recordings and six reused negatives were processed with matched auto-language/beam-3/temperature-0/no-hint/no-VAD parameters; outer gates were bypassed and upstream filters preserved. Only the fixed current outer policy was scored; thresholds were not tuned. Turbo is the separately pinned prequantized CT2 artifact, not a claim of equivalence to the earlier FP16 checkpoint whose resource probe failed before transcription.

Six sentence IDs were frozen before predictions and exclude the previous six IDs and duplicate normalized source text. However, all singing comes from one performer, paired speech shares sentence identities, training overlap is unknown, and publisher source sentences were not independently audited against performed omissions/repetitions. This is narrow development evidence, not broad singing, Arabic, multilingual, timing or population accuracy validation.
