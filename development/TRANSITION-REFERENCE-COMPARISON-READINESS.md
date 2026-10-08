# One next independent-reference transition diagnostic

8 October 2026. Read-only source/rights inspection. No recordings, annotations,
models or packages acquired; no audio/model execution, API inference, uploads,
customer ratings or production changes. This is a proposed bounded gate, not a
completed evaluation or a new wide development roadmap.

## Decision

No examined source closes the full requirement of licensed recording bytes,
exact human-DJ transition stimuli and reusable independent quality judgments.
The practical next gate is **a two-song lyric-line interruption comparison using
already acquired Jam-ALT originals**, with references withheld from analysis and
selection. It tests one concrete musical hazard on real recordings. It cannot
rank overall transition quality, establish expert taste, or supply an Arabic
mixing result. It must not be described as held-out population acceptance.

Existing documents inspected first: ARTISTIC-JUDGE-CANDIDATES,
EVALUATION-SAMPLE-DESIGN, INDEPENDENT-MIX-REFERENCES, DJ-REFERENCE-READINESS,
development/ARTISTIC-REFERENCE-READINESS, JAM-ALT-PILOT,
JAM-ALT-PRODUCTION-COMPARISON, DJ-CUE-EVALUATION-CONTRACT and DATA-PLAN.

## Reference actually available

The existing publisher edition is `jamendolyrics/jam-alt` revision
`28302224954ef050fe752d1628dd9bac4fc8c02b`. Its current official card confirms
79 songs across English, French, German and Spanish, with line timings
transferred from JamendoLyrics and manually corrected to revised transcripts.
These are lyric-line references, not continuous voice activity, word intervals,
choruses, beat grids or judgments of DJ blends.
[Publisher card](https://huggingface.co/datasets/jamendolyrics/jam-alt).

Choose exactly the first two records in the existing replacement freeze, in
its retained order; no listening, predicted-score search or genre filter:

| Original recording | Original bytes | SHA256 | Declared song terms |
|---|---:|---|---|
| Rxbyn - Bad Side | 5,672,448 | `24090af9ca4886bb0551f7c1896c249af3311cce1c585092054ed5c428834d44` | CC BY 3.0 |
| I'M FRESH! YOU'RE PRETTY! - CHRISTMAS AVEC TOI | 6,289,920 | `618f9ce69e7703e5f0574c754f20b9899f602afd5792d832876d12b995d96fa7` | CC BY 3.0 |

Paths are under `benchmarks/jam-alt-pilot/original/`, exactly as recorded in
`prepared.json`; use the full stereo originals for this transition task, not the
16-kHz mono line excerpts prepared for ASR. Retained decoding metadata measures
216.55525 and233.63325 seconds. A new gate must verify originals and actual
renderer decoding clocks before scoring; this read-only review rehashed small
metadata, not the audio again.

The local attribution record retains original Jamendo track IDs1556580 and
1173749 and matching embedded TCOP/WCOP license links. The retained original
JamendoLyrics LICENSE separates software MIT from song/lyrics CC terms. Current
CC BY3.0 terms permit adaptation/commercial use with the applicable attribution,
license and change notices. That is the stated recording grant, not a universal
warranty for unrelated rights. Keep annotation contributors and edition
provenance; this proposal does not relicense or republish revised text.
[CC BY3.0](https://creativecommons.org/licenses/by/3.0/).

Small metadata identities freshly checked in this review:

- `prepared.json`:32,996B, SHA`20c226ed421bf420de40725b6f82868f10bf7def4aca0e08ea11ca10ea1b521d`.
- `replacement-selection-frozen.json`:19,845B, SHA`c039f2320ce415d5084500ce149d4fcfd8eb8fac30e03857f69b13069d2bf1cc`.
- `metadata/metadata.jsonl`:418,726B, SHA`16b6a4922f5d3f3c0951b63297b883f4f525bce1abb964ff957b521bf38d21d6`.
- `metadata/original-song-data-LICENSE.txt`:1,337B, SHA`813dce6d4ec5987ec6aa8ff9548f18a6b6f43b1c7c362cbb4252e757123faa89`.

All full-song line rows for these exact two source identities are used by the
scorer. The old eight excerpt rows must not silently replace full-song coverage.
No gold lyric text or individual annotation rows are copied into this document.

## Single executable comparison protocol to freeze before a run

1. Freeze the above pair, **60-second total output**, current source/checkpoint
   identities and existing policy. One unchanged whole600-second/3072-MiB job
   allowance includes admission, full-source analysis, planning, both diagnostic
   renders and final verification. No new model, forced language, reference
   prompt, synthetic beat grid, manual cue or retry. Runtime fit is unmeasured.
2. Run genuine automatic analysis once per full source. Preserve every branch
   failure/abstention. Call the real `set_planner.plan_mix` and retain its original
   baseline envelope; call `technique_selection.select_techniques` on that same
   envelope/reports to obtain the candidate. Exact source order/cues/tempo and
   target geometry are identical by the selector's existing invariant. This is
   a selector comparison, not a two-independent-customer-jobs speed comparison.
3. If the real common-tempo/planning policy rejects the pair, or the unchanged
   budget expires, record **unsupported/incomplete** with zero evaluated
   transitions. Do not substitute a successful pair, alter60seconds, inject
   rhythm or mark abstention a safe musical transition. This itself reports the
   actual operating boundary. Unadmitted v3 cold stems are not forced into it.
4. For a planned case, render baseline and candidate through the genuine
   scheduled renderer and retain exact validated controls, file/source hashes,
   all-source coverage, frame count, carrier and finite-sample checks. Freeze
   both predictions before opening the scoring reference records.
5. Independently map the annotated source line intervals into output time using
   each actual passage origin and playback-rate mapping. Derive these values
   from the validated execution controls rather than reusing selector protection
   queries as the oracle. For cut_exchange include incoming suppression before
   the ramp and outgoing suppression after it, not only its10ms ramp. Keep echo
   read/tail and scratch source-read/remap intervals separate from dry-deck cuts.
6. Publish paired raw observations, not a taste score: (a) dry-deck entry/exit or
   hard-cut event strictly inside each line; (b) seconds of each known line
   intersecting zero-gain suppression; (c) whether an effect reads/remaps a known
   line; (d) seconds where both mapped line envelopes coexist. Last is a
   **potential lyric overlap**, not an audible-clash label. Print signed boundary
   distances as well as the nominal inside/outside result so annotation timing
   uncertainty remains visible. Unannotated time is unknown, never no-vocals.
7. Fail authority/geometry invariants outright. Report any newly added interior
   hard cut or suppression exposure as a concrete regression requiring review.
   Baseline-relative equality, all-bass fallback, no affected reference line or
   no transition is **no evidence of artistic improvement**, even with zero
   detected regressions. No word-error, semantic completeness, phrase/beat
   alignment or perceived vocal audibility claim is available from these labels.

This requires a small candidate driver/scorer and earned connected tests; no
such new execution is claimed here. Bound the diagnostic to one pair and two
renders. Retain raw audio and reference rows outside Git, with attribution.
Customer listening or coaching is not a prerequisite.

## Independence and Arabic limits

The annotations are independent of DJAI's selector implementation. The recording
families are already development material: eight annotated clips were used for
ASR/gate studies, including a known poor vocal-gate result. They are not a fresh
blind test, and pretrained model overlap remains unknown. Do not split lines
from one song into independent samples, infer confidence intervals from one
pair, tune policy on this result and call the same pair held out, or hide the
prior reuse. Full-song transition evaluation is a new task, not a new dataset.
There is **no Arabic** in Jam-ALT; the separately inventoried Arabic choir/short
instrument examples do not supply DJ transition judgments.

## New DJ-specific candidate checked; why it is not the next audio gate

EDM-CUE is a useful new annotation lead beyond the older local inventory. The
authors report4,710 tracks/21,461 cue points from four DJs; constant4/4 and tempo
outliers were excluded. Their101-track test split does not establish independence
from DJAI's other pretrained models. Human cue points and mathematically expanded
8/16-bar grids are different reference types. Club-DJ cues do not establish
scratch/mobile-DJ or Arabic scope.
[Paper](https://arxiv.org/html/2407.06823v1).

The official dataset card declares MIT, while the repository explicitly supplies
**no audio**. Deezer/title references are not permission to obtain recordings or
proof of an exact master/timing identity. No immutable audio-plus-cue package or
render-quality ratings were established here, so acquiring its checkpoint would
not solve the reference gap.
[Official data card](https://huggingface.co/datasets/disco-eth/edm-cue),
[author repository](https://github.com/ETH-DISCO/cue-detr).

The already audited M-DJCUE/Raveform/Mosaikbox/UnmixDB gaps remain distinct: cue
annotations without cleared matching audio; structure/DTW rather than preference;
ratings without a settled reusable exact-stimulus package; and generated controls
with restrictive mixed audio terms. A scalar aesthetics model would not repair
those missing references. This bounded review establishes no ready expert-DJ
acceptance corpus and makes no exhaustive-internet claim.
