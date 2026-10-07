# Dedicated vocal detector: fixed development diagnostic

## Purpose and current status

The fixed diagnostic completed on **all 22 existing clips**, with a matched comparison against the saved PANN results on the original 14. The detector passed six of eight mixed-song positives and all six solo-vocal and two Arabic speech cases, but also passed two of four guitar controls. These results expose a false-pass tradeoff and do not justify replacing the default gate. The Veracity worker and application defaults remain unchanged.

Driver: [evaluate_veracity_vocals.py](../scripts/evaluate_veracity_vocals.py). Output root: `benchmarks/veracity-vocals/`. Parent methods: [adapter plan](VERACITY-SVD-ADAPTER-PLAN.md), [vocal detector options](VOCAL-DETECTOR-OPTIONS.md).

## Fixed source inventory

All files are already local. Sources appear in the existing manifests' order, without selection from this detector's scores.

| Stratum | Cases | Reference basis and limits |
|---|---:|---|
| Mixed songs | 8 | First two prepared reference-assisted lines from each of four Jam-ALT songs; 1.51–5.73 seconds. Human voice somewhere in the clip is supported, but exact voice intervals and singing-versus-speech distinctions are not annotated. Two French lines and the first German line contain vocables and remain positive. |
| Solo vocals | 6 | All acquired VocalSet files: distinct singer IDs female1–3 and male1–3, alternating straight long tones and scales on vowel `a`; 8.62–18.27 seconds. The recording protocol supports unaccompanied singing, without detailed activity timestamps or lyrics. |
| Arabic speech | 2 | Both existing FLEURS `ar_eg` recordings, retaining their original script, transcript, source revision and recording-family IDs. The expectation concerns human speech presence; these are not singing references or Arabic singing coverage. |
| Guitar controls | 4 | The exact two GuitarSet solo and two accompaniment files used by the PANN comparison, each 22.3244 seconds. The negative expectation relies on the dataset performance protocol, without an independent audit for background vocal sounds. Two performers and one musical example limit independence. |
| Silence controls | 2 | Existing constructed zero signals, 5 and 20 seconds. |

The first resource-probe source, `en-line-000`, is included again and already inspected. The motivating PANN observations and these small source cohorts have been used in development. **No held-out, population, language-wide or training-overlap claim is made.** Results stay separated by the five strata; the driver does not pool cross-language accuracy.

Primary local reference manifests are [VocalSet](../benchmarks/vocalset-pilot/manifest.json), [FLEURS](../benchmarks/fleurs-pilot/manifest.json) and the [PANN parent protocol](../benchmarks/accompanied-vocal-gates/protocol.json). The new freeze preserves source bytes, annotations, attribution and terms already recorded there. VocalSet and FLEURS are recorded as CC BY 4.0; the mixed-song parents retain the individual song terms.

VocalSet has one historical provenance gap: its manifest-declared acquisition-script hash differs from the current script. The driver records both hashes and marks historical acquisition-code verification false. Audio, publisher metadata, selection, licenses and retained ZIP ranges still undergo their recorded hash checks. This experiment does not reconstruct or claim to verify the old acquisition script.

## Fixed detector policies

Veracity uses the existing local `model_log_0mean` checkpoint and worker: 22,050 Hz mono audio; FFT 1,024, hop 315; 115 spectral frames of context with 57 zero-spectrum border frames; sigmoid output; the author's 56-frame upper median with 28 replicated values on the left, 27 on the right, rank 29. A clip passes when **any smoothed frame is strictly greater than 0.51**. Neither the threshold nor smoothing is tuned here. The threshold came from the author's data and has no established calibration on these clips.

The four saved PANN conditions are `cnn6-2s`, `cnn6-10s`, `cnn14-2s` and `cnn14-10s`. Their fixed comparison decision is **any interval vocal score greater than or equal to 0.2**. The driver verifies their saved source/model/window binding and recomputes this decision from the actual interval scores. It does not rerun the 56 parent jobs. Added VocalSet/FLEURS cases have no matched PANN result in this protocol.

These are different operating policies, including preprocessing and temporal context. **PANN short-circuits pre-padding RMS below −70 dBFS to zero scores; Veracity still runs its network on silence.** No outer silence gate is added to conceal that difference. PANN audio padding also differs from Veracity's spectrum padding. The numeric scores are not calibrated probabilities on a common scale. Song excerpts prepared at 16 kHz remain bandwidth-limited after resampling to 22.05 kHz.

## Measured evidence and denominators

Each complete worker result retains raw logits, sigmoid scores, smoothed scores, source-time frame centers, synthetic-context counts, source/canonical hashes, exact configuration and model/implementation identities. The driver independently checks the sigmoid and upper-median arithmetic, every center and context count, and the 54-tensor / 1,853,833-scalar inventory. It reports:

- Raw and smoothed maximum scores and the strict author decision.
- Passing score frames, total score frames and their unweighted fraction.
- Frames with/without synthetic context and centers at or after the source endpoint.
- Per-case worker paths, process resources, elapsed time, errors and final evidence-integrity results.

The passing-frame fraction includes every emitted score, including any terminal center and scores using synthetic context. It is **not exact vocal duration or frame accuracy**. References do not supply usable interval truth for those claims. No word-timing, lyric-transcription, speech-language or singing-style accuracy is computed.

All 22 rows exist before the first worker. Failed, unattempted and unverifiable cases retain explicit unavailable coverage. Each stratum reports expected/scored IDs and counts, passing/nonpassing IDs and missing IDs. Positive passes describe this clip-level coverage; control passes are false passes on these controls. Arabic speech results are separately descriptive human-voice detections, not singing accuracy. Pairwise and all-five-policy common-success comparisons use the original 14 verified IDs only; failures never become zero scores or negative decisions.

## Provenance and execution protocol

The saved 56-case PANN results have SHA-256 `30f855b0ce827d906644b445928608022af5c5d4d228878d0eb587679559822b`; their protocol has SHA-256 `1e4925b9f0cd4d98ceb3b47c931ac92490b50522f5c28b6cfc882ef275d49a7f`. These identities are hard-bound. The successful resource probe and its evidence are also preserved as a parent.

Before execution, `--freeze` verifies all source/reference and parent artifacts; records every `src/djai/*.py` file and the exact driver; verifies every required model asset through the installed model verifiers; and records model manifests, Python executable/version, all installed package versions, and FFmpeg/ffprobe executable hashes. It archives the complete source inventory and the six immediate parent JSON files before any new inference. Parent archived source snapshots are verified too. Current models' existing verified asset files remain in place instead of copying weights. This covers the global source inventory used by `cache.fingerprint`, avoiding the earlier Jam-ALT limited-module freeze gap.

The freeze is rechecked before each worker and after the last. Each new worker is serial, limited to **600 seconds and 3 GiB**, using the existing 256 MiB available-memory floor, with no package installation or data acquisition. The worker validates source identity before/after and bounds input to 30 seconds. Job metadata read/hash errors are retained without masking an original worker failure or stopping independent cases. Final verification independently rehashes named outputs/canonical WAVs and captured evidence. Missing integrity is explicitly unavailable and excluded from final scored coverage; it cannot produce `final_freeze_verified: true`.

After review and release of the shared heavy slot, the ordered commands were `--freeze`, inspection of the saved protocol, `--check`, then `--run`. Results went in a new `evaluation-<id>/results.json` directory. The comparison remains diagnostic; no default gate promotion follows automatically.

## Completed results

[Frozen protocol](../benchmarks/veracity-vocals/protocol.json): SHA-256 `0a27d14d429c670d92401559193c6c14d8657e9fd426192629455f0a1d4a2b9e`. It binds 94 code files and 485 parent/source/reference artifacts. [Results](../benchmarks/veracity-vocals/evaluation-004ace9ea7d741d88376a959f9679f96/results.json): SHA-256 `3d6577ca1c7568e48843f645360d7c730da1db64322b226bddda68eab7258d98`. All 22 jobs completed; no case is missing or excluded. Final source/runtime/model freeze verification passed, with 154 output/evidence hash comparisons and no integrity issues.

| Separate stratum | Completed / expected | Author-smoothed strict >0.51 passes |
|---|---:|---:|
| Mixed songs | 8 / 8 | 6 / 8 |
| Solo vocals | 6 / 6 | 6 / 6 |
| Arabic speech | 2 / 2 | 2 / 2 |
| Guitar controls | 4 / 4 | 2 / 4 false passes |
| Silence controls | 2 / 2 | 0 / 2 false passes |

On the exact 14 common sources, the fixed PANN ≥0.2 operating policies detected 2/8, 4/8, 0/8 and 1/8 mixed positives for Cnn6 2s, Cnn6 10s, Cnn14 2s and Cnn14 10s respectively. Each had 0/6 control passes. Veracity detected 6/8 mixed positives with 2/6 control passes. These are matched counts on small reused groups, not calibrated model rankings.

The metadata-only [diagnostic report](../benchmarks/veracity-vocals/evaluation-004ace9ea7d741d88376a959f9679f96/report.json), SHA-256 `2fdc6ff5248691451876717dc1d90e331967543bc90f9b2448db60c0cc49d38d`, retains every case's raw/smoothed maximum, passing-frame counts/fractions, direct spectral padding context, median-neighborhood padding context, first/last passing center and resources. Raw threshold counts are supplementary observations; they do not replace the frozen smoothed decision.

| Diagnostic case | Raw max | Smoothed max | Raw frames >0.51 | Smoothed frames >0.51 |
|---|---:|---:|---:|---:|
| Missed `fr-line-000` | 0.897359 | 0.275893 | 25/205 (12.20%) | 0/205 |
| Missed `fr-line-001` | 0.750788 | 0.289227 | 21/204 (10.29%) | 0/204 |
| False-pass `guitar-01_BN1-129-Eb_solo` | 0.988966 | 0.987050 | 256/1563 (16.38%) | 266/1563 (17.02%) |
| False-pass `guitar-00_BN1-129-Eb_comp` | 0.912696 | 0.582722 | 32/1563 (2.05%) | 25/1563 (1.60%) |

Both French clips have 19 raw passing frames whose direct spectral context contains no border padding; those sparse responses do not survive the fixed median policy. All 266 and 25 smoothed passing frames of the two guitar controls have **no synthetic spectral context**, including the neighboring raw scores used by the median. Their first/last passing centers are approximately 7.843–13.586 seconds and 12.314–12.657 seconds respectively; those endpoints do not imply continuous passes throughout the span. Border padding therefore does not explain these guitar false passes. This is an observation about score context, not frame-level detection accuracy or an inference about the musical reason for the confusion.

The six solo-vocal clips have smoothed maxima between 0.984633 and 0.991484; the two Arabic speech maxima are 0.984904 and 0.985748. Both silence maxima are approximately 0.017811, with the network actually executed. Their full frame fractions remain descriptive in the report. The 1.51-second first song clip has no frame with fully real 115-frame context, so its passing decision does not establish context-independent short-clip accuracy.

Total parent-measured worker elapsed time was **121.515 seconds**; maximum process-tree peak RSS was **244.613 MiB**, within the unchanged guards. These short-source resource results do not yet establish full-recording resource use. The next resource-only check can examine streaming evaluation on a full existing recording without promoting this detector into the production gate.
