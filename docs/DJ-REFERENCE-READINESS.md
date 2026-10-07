# DJ reference readiness: B08 / B13 / B15

Checked 2026-09-16 using primary publisher pages, repository trees and small metadata files. No music/model download, inference, package installation or paid API. Findings concern annotation readiness, not DJAI accuracy.

## Decision

- **M-DJCUE:** smallest practical cue annotation candidate; all 134 JAMS total 616,826 bytes. Matching licensed audio remains unresolved. Cue agreement is not rendered-transition quality.
- **Raveform:** strongest listed human EDM structure reference, explicitly CC BY 4.0 dataset, but released as a 479,239,104-byte annotation/metadata archive. Exact audio and model split matching remain necessary.
- **Mosaikbox:** raw human transition ratings really are released, rather than only paper averages. Reproducible stimulus identity and an explicit raw-data reuse license remain unresolved. Do not convert its model-level findings into labels for arbitrary new DJAI renders.

## M-DJCUE

Primary [repository/readme](https://github.com/MZehren/M-DJCUE), pinned tree `7fd692c793a4a4744ab61e409854302269b0974c`. [Annotation directory](https://github.com/MZehren/M-DJCUE/tree/7fd692c793a4a4744ab61e409854302269b0974c/annotations) contains 134 individually downloadable `.jams` files, summed Git-tree sizes 616,826 bytes. Example first member is `A-Trak & Tommy Trash - Tuna Melt (Les Rythmes Digitales Remix).jams`, 4,423 bytes, Git blob `b9c28e711591a164bb4cd7f88799b11dc93e0a65`. Pinned raw paths permit a deterministic small annotation-only pilot without archive acquisition. Repository [LICENSE](https://github.com/MZehren/M-DJCUE/blob/7fd692c793a4a4744ab61e409854302269b0974c/LICENSE) is GPL-3.0; no separate permissive annotation grant was found. This license does not grant music rights.

Each track has three human annotators, with IN/OUT timestamps and optional OUT duration. IN coverage stops at the first core section; OUT excludes intros. Unmarked regions are not negative examples. Preserve annotator disagreement; the authors suggest a 0.5-second agreement tolerance. Mirror audio requires the published affine mapping `alternative_time = original_time * playbackSpeed - offset`. Vinyl versions and alternative masters cannot be assumed sample-identical. Audio is expressly not distributed. Training overlap with our existing models is unverified; freeze disjoint recording identities before training/use. This supports B13/B15 cue-location assessment only, not an audio blend/EQ quality score or universal chorus vocabulary.

## Raveform

Primary [project documentation](https://mir-aidj.github.io/raveform/), [dataset](https://huggingface.co/datasets/taejunkim/raveform), [dataset tree API](https://huggingface.co/api/datasets/taejunkim/raveform/tree/main). Dataset revision `f0fbae800603608c7d7a4f860524888313f92395`; its card explicitly declares **CC BY 4.0**. This is separate from MIT website/code licensing. Published `raveform.zip`: **479,239,104 bytes**, LFS SHA256 `10c97fa9213fe4ca032195e73b6a9d068c0d5ca8a8f603615bb1bdbabffb34de`. Pinned acquisition route: https://huggingface.co/datasets/taejunkim/raveform/resolve/f0fbae800603608c7d7a4f860524888313f92395/raveform.zip . No full archive downloaded, so exact internal member byte counts/CRC are not verified. A future bounded ZIP-directory inspection could establish selected-member sizes; partial HTTP delivery support has not been tested.

Human references: `structures/segments.json` and `structures/beats/<TRACK_KEY>.beat.csv`, 1,423 selected tracks. Beat grids begin with Rekordbox estimates and are checked/adjusted; functional sections are human annotated. Frequent tracks were prioritized and ambiguous structures excluded, creating coverage bias. The independent `alignments/*.align.jsonl` mix points derive from spectral DTW: they are machine estimates, not human transition-quality ratings. Most audio identities are YouTube IDs; dataset licensing does not establish the underlying recording rights or exact decoding/master identity.

The [published cross-dataset experiment](https://reference-global.com/article/10.5334/tismir.288?tab=figures-and-tables) explicitly evaluates All-In-One trained on Raveform, Harmonix and both. Thus the model family name alone cannot establish independence. Use released eight-fold identities and checkpoint-specific training provenance; do not evaluate a Raveform-trained checkpoint on its training fold. Our installed checkpoint's exact track-level intersection remains unverified. B08 evaluation also requires an explicit mapping of EDM functional labels to the engine vocabulary; a drop is not automatically a chorus. Useful for B08/B13 structure and beat references once audio/split identities are established, not for B15 perceived render quality.

## Mosaikbox: actual human ratings and unresolved stimulus recovery

[Paper record](https://repositum.tuwien.at/handle/20.500.12708/212628) declares CC BY 4.0 for the paper. The study uses 30 listeners, eight with DJ experience, rating seven transitions per model on an ordinal 1-5 scale plus binary song-pair compatibility categories. Four algorithm conditions share stimuli/participants; observations are not independent per rating. It is a comparison against a modified AMU baseline, not an independent gold-standard DJ ranking. [Published paper](https://zenodo.org/records/14877463/files/000093.pdf).

The paper links a separate [raw survey repository](https://github.com/robaerd/mosaikbox-survey), commit `1bf25183c20168d723da5a4ac82f7c42625dabc3`. Its [survey_document.json](https://raw.githubusercontent.com/robaerd/mosaikbox-survey/1bf25183c20168d723da5a4ac82f7c42625dabc3/survey_document.json) is **94,673 bytes** and contains 30 participant records. Transition ratings use model-specific fields and strings such as `transition_1=3`; compatibility is a separate binary field. The README says emails were removed. No LICENSE is present in this repository; the paper's license does not automatically license this raw file or the music. This is missing explicit reuse evidence, not a determination that reuse is prohibited.

The [frontend model map](https://github.com/robaerd/mosaikbox-frontend/blob/9ae3aae8119e0ef148aaab635a863f4c08ab5a5c/src/constants/survey-model-mapping.ts) provides reproducible session identifiers:

| Raw-rating model suffix | Published session ID |
|---|---|
| autoMashUpper | amu |
| mosaikboxBare | mosaikbox-bare |
| mosaikboxWithStemRemoval | mosaikbox-with-stem |
| mosaikboxWithStemRemovalAndContextual | mosaikbox-with-stem-and-contextual |

The pinned frontend [.env.production](https://github.com/robaerd/mosaikbox-frontend/blob/9ae3aae8119e0ef148aaab635a863f4c08ab5a5c/.env.production) sets `https://api.mosaikbox.com`; [mixService.ts](https://github.com/robaerd/mosaikbox-frontend/blob/9ae3aae8119e0ef148aaab635a863f4c08ab5a5c/src/services/mixService.ts) reads `/mix/{session}/schedule` and `/mix/{session}` for schedule and rendered audio. The [survey generator](https://github.com/robaerd/mosaikbox-frontend/blob/9ae3aae8119e0ef148aaab635a863f4c08ab5a5c/src/services/surveyCreationService.ts) builds song-pair questions from that schedule and rates transitions 1 through 7. This establishes routing and ordinal association, but not exact audio bytes or original survey timing boundaries. A metadata-only request to https://api.mosaikbox.com/mix/amu/schedule returned **526 Invalid SSL certificate**. No certificate bypass, repeat request or audio request was made.

Neither the rating repository nor the inspected frontend tree includes a frozen schedule/audio-hash manifest. The frontend is MIT, backend has no repository LICENSE detected; neither settles raw-rating/audio rights. Before these judgments can become a reusable B15 reference, obtain a licensed rating release and exact immutable stimulus/schedule identities, then retain participant/condition dependence and original context. The available raw data can reproduce published survey summaries once reuse terms are settled, but cannot currently label the quality of unrelated engine renders. Training overlap for any future learned quality model must be assessed at stimulus, song and participant groups; there is no current validated learned quality model from this exercise.

## Concrete remaining gap

None of these three sources currently supplies us with a verified, licensed, immutable audio-plus-human-transition-rating benchmark ready for local perceptual scoring. M-DJCUE and Raveform provide useful annotation targets under narrower definitions; Mosaikbox provides genuine judgments with unresolved stimulus and raw-data license evidence. Keep implementation timing/clipping/identity checks separate from all three, and do not rename machine alignment, cue agreement or structural label accuracy as perceived DJ quality.


## Subsequent annotation-only acquisition

The pinned M-DJCUE annotation inventory was subsequently acquired and validated within a 2 MiB cap: 697,070 total bytes including metadata/license, 134 JAMS files, 402 annotator sets and 1,849 cues. Five cue records have explicit issues, retained without correction. No audio was acquired and no engine cue or perceived-quality metric was run. See [annotation inventory](DJCUE-ANNOTATIONS.md) and [reference mapping contract](DJ-CUE-EVALUATION-CONTRACT.md). Earlier unacquired statements in this research note describe the initial inspection.
