# Build 05 — semantic structure development

## Historical candidate decisions

## Preprocessing comparison decision

Also evaluate optional original HTDemucs preprocessing to isolate the effect of substituting HDemucs. Official checkpoint `https://dl.fbaipublicfiles.com/demucs/hybrid_transformer/955717e8-8726e21a.th`: 84,141,911 bytes; server MD5 `b57e3704651588e6702539cd7e8f87f6`; publisher SHA256 prefix `8726e21a`. Record full SHA after explicit acquisition. The upstream repository declares MIT; training includes MUSDB and 800 additional songs, so unseen-input status remains unknown.

The default package loader uses unrestricted pickle. Prefer static inspection and a narrow reviewed safe-global allowance with `weights_only=True`. Initial CPU inference remains under a separate 3 GiB worker. Short windows may still pad to the model's approximately 7.8-second training segment; RAM/runtime are unknown until measured. Do not use full-song `apply_model(split=True)`, which allocates full outputs. Preserve global normalization and record any overlap/window differences from upstream.

Single-fold SALAMI-1054 development comparison returned chorus F1 0.2841/0.4901 against two annotators, with ~39–41% candidate label coverage. The source derivative differs from the original SALAMI filename; endpoint differences are 0.09–0.11 seconds, which does not prove complete alignment. Results remain provisional and are preserved in `benchmarks/salami-pilot/fold0-evaluation.json`.

Next compare the publisher's eight Harmonix folds using the same recorded stems and decision policy. Combined weights are approximately 11.2 MB, seven additional small files. Sequential model execution should keep activation memory near the single-model peak, but CPU inference may approach eight times the single-fold duration. Use the existing 3 GiB/30-minute worker limits and measure actual performance. No automatic promotion or threshold tuning on this one example.

## Candidate decision before installation

Evaluate the original All-In-One Harmonix fold 0 model through pinned all-in-one-infer 3.1.0. The checkpoint is 1,400,571 bytes; publisher SHA-256 `0db596dfb0995f41d62f6267d76a9d54c046f1649bd35e1dbeca0c5f9a7b8acd`. Code and publisher model card declare MIT. Source: [original research implementation](https://github.com/mir-aidj/all-in-one), [publisher checkpoint](https://huggingface.co/taejunkim/allinone/blob/main/harmonix-fold0-0vra4ys2.pth), [compatibility package](https://github.com/openmirlab/all-in-one-infer).

Dry-run dependency resolution preserves installed Torch 2.8 CPU and adds 16 packages, including pure-Python madmom-infer 0.2.0 and demucs-infer 4.2.2. The main wheel is 67,910 bytes; plotting/image dependencies dominate additional package storage. No new separation weights are needed: reuse existing local HDemucs stems. The original preprocessing used HTDemucs; this substitution is a distribution change and must remain visible.

Initial resource allowance: one CPU worker, two threads, 3 GiB process-tree limit, 256 MiB available-RAM floor, 30-minute deadline. Actual CPU time/RSS are unknown until measured. First test uses existing short synthetic stems, then a complete CC-BY recording. Spectrograms and attention activations may dominate memory despite the small checkpoint. Do not use the eight-fold ensemble or compiled attention extension in this initial comparison.

Functional section outputs are model candidates, not verified chorus labels. Fixed label vocabulary and Harmonix training do not establish Arabic, arbitrary styles or every song form. Training overlap for development examples is unknown; no held-out promotion claim is made.

## Implemented branch and current limits

The single-fold checkpoint is installed with publisher SHA-256 verification through `all-in-one-infer` 3.1.0. Engine version remains 0.4.0 and musical-map schema remains 0.2.0. `Setup-Structure.ps1` explicitly installs the branch; subsequent inference is local. `structure` runs separation followed by a bounded semantic worker, or reuses a supplied, matching-source separation record. `analyze --semantic-structure` attaches the result to the matching musical map.

Current supported input is **2–1200 seconds**, subject to memory/time guards. Inputs fitting the configured context use one inference window; longer inputs use windows no longer than 150 seconds, with 40% overlap and weighted probability blending. The `structure --window-seconds` option accepts 30–180 seconds (default 180). Smaller windows are an explicit memory experiment that changes context and predictions; full feature/output arrays still scale with track length. The worker preserves full function/boundary activations in `activations.npz`, plus segment candidates, three score alternatives, occurrence candidates, vocabulary, model/separation provenance and resource measurements in `structure.json`.

The segment mean's highest class must score at least 0.5 and exceed the runner-up by at least 0.15 to become a candidate label; otherwise the segment is uncertain. `start`/`end` classes do not become functional candidate labels. Consecutive identical accepted labels share an occurrence number. These thresholds are development guards, not calibrated probabilities or validated accuracy. All-zero quantized stem features abstain explicitly. Matching source hashes, stem hashes and sample alignment are checked; mismatched evidence is rejected.

## Measured development observations

- The full 132.989-second Karissa Hobbs recording completed semantic inference in **12.391 seconds**, with **1,620.148 MiB** peak process-tree RSS (about 1.582 GiB). This measures the semantic worker stage, not the full separation-plus-analysis pipeline. [Structure result](../outputs/job-4746a9fe852a404d82c2f5fcab9d7c3d/structure.json).
- A generated 16-second pulse fixture completed the semantic stage in **5.265 seconds**, using **399.77 MiB** peak RSS, with uncertain functional labels. This is a negative development smoke input, not a singing/genre benchmark.
- The combined report was produced with matching-source semantic evidence: [analysis](../outputs/20260916-001924-242189-27b3667c39-577cd3f5bd9e/analysis.json). The real recording's verse/chorus names and occurrence counts are model candidates without independent structural ground truth.

No new final integrated-suite count is available for build 05 yet. Build 04's 118-test result predates this branch. Runtime/source checks and these specific smoke results do not establish accurate second-chorus instructions, universal style/language coverage or professional DJ quality. Complete autonomous performance remains unfinished.

## Updated long-track and reference evaluation status

All eight Harmonix folds are installed as an optional ensemble, totaling **11,204,568 bytes**. Fold 0 remains the default; no promotion follows from the current development comparisons. A **266-second synthetic repetition fixture** completed windowed semantic processing in **22.422 seconds**, with **2,168.098 MiB** peak process-tree RSS. This verifies the exercised windowing mechanics, not correct musical section labels or maximum-length performance.

SALAMI 1054 now has separate scores against two independent annotators. The model and input-edition limitations remain explicit: original SALAMI referenced a former `_vbr.mp3` derivative, while current archive metadata exposes another `.mp3` derivative of the same named SHN original. Similar endpoints do not prove full temporal equivalence; training overlap is unknown.

| Model / annotator | Candidate label coverage | Functional accuracy | Chorus precision | Chorus recall | Chorus F1 |
|---|---:|---:|---:|---:|---:|
| Fold 0 / 1 | 39.36% | 19.90% | 24.76% | 33.33% | 0.2841 |
| Fold 0 / 2 | 40.61% | 27.28% | 48.30% | 49.75% | 0.4901 |
| Ensemble / 1 | 62.40% | 26.30% | 28.65% | 66.67% | 0.4008 |
| Ensemble / 2 | 62.52% | 27.41% | 28.23% | 50.25% | 0.3615 |

[Fold 0 evaluation](../benchmarks/salami-pilot/fold0-evaluation.json), [ensemble evaluation](../benchmarks/salami-pilot/ensemble-evaluation.json). Scores use a 0.1-second development grid; unknown reference passages are excluded, unknown predictions count as uncovered and incorrect, and simultaneous reference labels are retained. The ensemble improves chorus F1 for one annotator and worsens it for the other. These poor/mixed results do not support reliable second-chorus instruction handling.

Recordings and references for SALAMI 1078 and 1182 have also been acquired, but are not all scored. SALAMI 1078 separation succeeded; semantic inference failed the **256 MiB available-system-memory floor**, with approximately **1,340.8 MiB** worker peak RSS. This is a recorded resource failure, not an empty successful prediction. The configurable context window enables an explicit follow-up memory experiment without lowering that floor.

A restricted HTDemucs loader is installed and has four focused loader tests. At that checkpoint its inference worker was still in development; the later synthetic smoke result is recorded below, while real-music inference quality remains unvalidated. The current HDemucs preprocessing substitution remains visible; no original-preprocessing quality claim follows from loader success.

The last broad suite reached **144 passing tests**, but further tests/changes have since been added and a fresh integrated result is pending. Earlier 118-test and 144-test results are historical evidence, not verification of every current change. Complete autonomous DJ performance and broad musical accuracy remain unfinished.

## Follow-up memory and separation observations

SALAMI 1078 completed semantic inference with an explicit **60-second context** in **24.33 seconds**, using **1,194.46 MiB** peak process-tree RSS. Functional accuracy was approximately **0.177 / 0.180** against its two references. Neither references nor predictions contained chorus, so chorus F1 is **undefined**, not a perfect score or successful chorus-identification result. This smaller-context run resolves the specific resource execution failure while leaving prediction quality poor.

Optional HTDemucs now has a successful **2-second synthetic-input smoke run** using its full approximately 7.8-second model context: **13.25 seconds**, **1,621.57 MiB** peak RSS, four aligned stems of exactly **88,200 frames** each. Nine focused worker tests and four loader tests have passed. This establishes the exercised load/alignment/worker behavior; real-music separation quality is not yet validated. The real SALAMI 1054 separation was still running at that checkpoint; its completed comparison is recorded below.

The CLI now provides `install-htdemucs` and `separate ... --model htdemucs`; the existing HDemucs default is unchanged. Model choice and preprocessing differences remain provenance, not a claim that one model is more accurate. These focused tests do not replace a fresh integrated suite after all current changes.

## Completed HTDemucs preprocessing comparison

SALAMI 1054 HTDemucs separation completed in **180.75 seconds**, using **1,767.691 MiB** peak process-tree RSS. [Separation result](../outputs/job-f3bbdb50fb3f439caf5c58c89f845b1e/separation.json), [subsequent semantic result](../outputs/job-7fe1a38f61154e8f914bcbcd1679ebac/structure.json). Successful real-file execution does not establish separation quality.

The comparison now explicitly separates **raw top-class labels** from **guarded candidate labels**. The evaluation script's `--labels raw` option is a diagnostic comparison; it does not change production candidate guards or convert raw labels into confident facts.

| Fold-0 preprocessing / label policy | Chorus F1, annotator 1 | Chorus F1, annotator 2 | Candidate-label coverage, annotators 1 / 2 |
|---|---:|---:|---:|
| HDemucs / raw | 0.4028 | 0.3612 | 99.00% / 100.00% |
| HTDemucs / raw | 0.4012 | 0.3599 | 100.00% / 100.00% |
| HTDemucs / guarded | 0.0000 | 0.0000 | 13.50% / 14.83% |

[HDemucs raw](../benchmarks/salami-pilot/1054-fold0-raw-evaluation.json), [HTDemucs raw](../benchmarks/salami-pilot/1054-htdemucs-fold0-raw-evaluation.json), [HTDemucs guarded](../benchmarks/salami-pilot/1054-htdemucs-fold0-guarded-evaluation.json). HTDemucs raw chorus results are nearly unchanged. Its guarded policy accepts no chorus labels despite chorus reference intervals, giving zero recall/F1; precision is undefined because no chorus is predicted. Abstention is retained rather than hidden, but it cannot satisfy chorus detection.

**No quality upgrade is demonstrated; HDemucs and fold 0 remain defaults.** One recording, alternate annotations, unknown training overlap and unresolved derivative alignment remain limits. The implementation fingerprint now includes context and separation implementation, and dependency package provenance was expanded. A fresh full suite is running; its result is pending. The full music-understanding and autonomous DJ goal remains unfinished.
