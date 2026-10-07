# Artistic reference readiness: bounded independent review

7 October 2026. Read-only research alongside selector integration. No audio,
model, package or dataset archive was acquired; no experiment, account action,
external message or production edit occurred. This is not an exhaustive search.

## Decision

**No ready reference was established that combines licensed recording bytes,
matching transition stimuli, independent quality/clash judgments and an audited
holdout split.** The three strongest adjacent candidates remain useful for
narrower measurements. None can certify the selector's taste or competition
quality, and none should delay its separately verified technical integration.

Reviewed existing project authority first:

- `docs/PRODUCT-ACCEPTANCE.md`: A01–A03 require independent transition and set
  quality comparisons; DSP correctness is separate.
- `docs/DJ-REFERENCE-READINESS.md` and `docs/DJCUE-ANNOTATIONS.md`: existing cue,
  structure and survey inventory, including the acquired annotation-only corpus.
- `docs/DJ-CUE-EVALUATION-CONTRACT.md`: prevalence cues differ from playback,
  overlap and fader midpoint events.
- `docs/INDEPENDENT-MIX-REFERENCES.md`: prior bounded UnmixDB member/rights audit.

## Three scoped reference candidates

### 1. M-DJCUE: human cue proximity, not a rendered-quality target

The publisher supplies 134 EDM tracks' cue annotations, with three annotators
per track. IN/OUT denotes crossfade prevalence, with restricted annotation
coverage; unmarked points are not confirmed negatives. The repository is
GPL-3.0, while copyrighted audio is expressly excluded. Alternative masters
need the published affine timing transform and actual recording verification.
[Publisher README](https://github.com/MZehren/M-DJCUE),
[repository license](https://github.com/MZehren/M-DJCUE/blob/master/LICENSE).

The existing local inventory reports revision
`7fd692c793a4a4744ab61e409854302269b0974c`, 697,070 acquired bytes including
metadata/license, 134 JAMS, 402 annotator sets and 1,849 cues. That inventory is
already development material; no second acquisition is needed. This review did
not rehash the stored corpus. Its five reported annotation issues stay visible.
See `docs/DJCUE-ANNOTATIONS.md`.

**Measurable:** signed same-label cue distances per annotator after declaring a
comparable prevalence event and obtaining matched audio. No precision score
against all unmarked time, no vocal-clash label, no EQ/scratch preference.

**Independence proposal:** keep each recording, master/remix family and all three
annotators in one partition; report artist overlap separately. Freeze groups
before any cue-policy tuning. Neither the current beat/structure checkpoints'
track overlap nor composition-level independence has been established.

**Bounded next path:** use existing annotations offline; select at most three
recording candidates before scoring, spending zero audio bytes until one has
documented usable rights and a verified edition mapping. A title or mirror URL
does not complete that prerequisite.

### 2. Raveform: human metrical/functional structure, machine mix alignment

The current author documentation identifies 1,423 human-annotated tracks,
beat/downbeat CSVs, functional sections and eight-fold metadata. It separately
identifies mix-to-track alignments as spectral DTW output. Frequent tracks are
favored; ambiguous structures are excluded. IDs link to online recordings,
without establishing immutable audio bytes. Thus beat/boundary/label comparison
is possible after recording matching; machine alignment cannot become a human
clash or preference judgment. A drop label is not automatically a chorus.
[Author documentation](https://mir-aidj.github.io/raveform/).

**License:** the prior pinned audit in `docs/DJ-REFERENCE-READINESS.md` records
the dataset card as CC BY 4.0 at revision
`f0fbae800603608c7d7a4f860524888313f92395`; archive size 479,239,104 bytes and
SHA-256 `10c97fa9213fe4ca032195e73b6a9d068c0d5ca8a8f603615bb1bdbabffb34de`.
The linked dataset card was inaccessible through the browser tool in this
review, so these license/archive facts are retained prior-audit evidence, not a
new live verification. Underlying recording permission remains separate.

**Independence proposal:** honor published track folds, then audit repeated
recordings/remixes/artists and shared mixes across partitions. Check the exact
installed checkpoint, not merely the All-In-One model name: the published
Raveform work includes models trained on Raveform and/or Harmonix. No installed
checkpoint-to-track intersection was resolved here.
[Dataset paper](https://reference-global.com/article/10.5334/tismir.288?tab=article).

**Bounded next path:** re-establish the pinned license/card and a metadata-only
archive-member route first. Proposed cap: 2 MiB delivered metadata, no audio,
strict range responses if used, stop rather than accept a full archive response.
Select no more than eight track records across folds before audio admission.
This is a proposed cap, not a measured current subset download capability.

### 3. UnmixDB / Mixotic: independent control reconstruction, restrictive audio terms

UnmixDB provides generated three-track mixes, twelve processing variants and
known control timelines. It is suitable for offset/speed/fade reconstruction,
not independent human taste. The publisher lists the smallest excerpt archive
at approximately 85.1 MB. The original Mixotic source collection contains ten
human mixes and 723 reference tracks, but its publisher links CC BY-NC-ND 3.0
terms. [UnmixDB record](https://zenodo.org/records/1422385),
[original Mixotic publisher](https://www.cp.jku.at/datasets/fingerprinting/),
[linked license](https://creativecommons.org/licenses/by-nc-nd/3.0/).

The existing member audit records the set222 archive's own CC BY-NC-ND 3.0
notice and mixed source-specific terms; it does not clear commercial use or
redistributed adaptations. MIT generation code and a paper license do not
replace those audio terms. The audit also found labels without corresponding
audio members. See `docs/INDEPENDENT-MIX-REFERENCES.md`; original member identities
must be checked before calling an annotation recording-matched.

**Independence proposal:** group all twelve variants, all shared source tracks
and connected playlists together. Splitting by mix filename leaks the same
recordings and controls across partitions. Generator ground truth remains
synthetic even when original inputs are natural recordings. Current model
training overlap is unresolved.

**Bounded next path:** no original audio acquisition until source-specific use
rights are established. The prior audit proposes one three-source group and one
mix under an approximately 8 MB selected-member cap; exact bytes and rights
remain prerequisites. An alternative is a separately labeled synthetic-control
reference generated from already licensed sources under an independently
specified implementation. Neither route closes artistic acceptance.

## Why newly checked nearby sources do not close the gap

- **DJtransGAN:** the primary paper describes 7,064 real-transition sections
  from 284 mixes, plus separate MTG-Jamendo pairing corpora of 1,000 training and
  100 testing tracks. The real mixes need not match those source pairs. This is
  useful experimental design evidence, not a released matched source/mix/rating
  package. No reusable recording license, immutable stimuli or per-stimulus raw
  judgment release was established here. The author demo URL was inaccessible;
  no bypass or audio request was attempted.
  [Primary paper](https://arxiv.org/html/2110.06525v2).
- **Mosaikbox survey:** the current repository still exposes README and raw
  survey JSON without a listed LICENSE or frozen stimulus manifest. The earlier
  project audit's unresolved raw-data rights and exact-stimulus association
  therefore remain open. A paper's aggregate comparison cannot label unrelated
  DJAI renders. [Author survey repository](https://github.com/robaerd/mosaikbox-survey).
- **`djmix/transitions`:** the inspected card lists 64,748 rows with alignment
  paths/cue fields and says more information is needed; no license declaration
  appeared in the inspected card. Do not treat its dataset size or tabular
  availability as human quality judgments or a reuse grant.
  [Dataset card](https://huggingface.co/datasets/djmix/transitions).

## Reference admission and acceptance boundary

Before scoring any selected recording, freeze a small manifest containing exact
audio and annotation hashes, original/decoded timelines and decoder settings,
the reference-event definition, edition transform, annotation coverage/unknowns,
recording rights and attribution, source-family partition, checkpoint overlap
status, and metrics fixed before engine results. These are proposed evaluation
requirements, not existing completed artifacts.

Use the distinct measurements honestly:

| Evidence | Supported conclusion | Unsupported substitution |
|---|---|---|
| Human beat/downbeat/section annotations | Annotation-relative timing and label error | A good transition or reliable chorus across genres |
| Human cue suggestions | Per-annotator proximity within known semantics/coverage | Every unmarked cue is bad; midpoint equals prevalence |
| Generated mix controls | Control/timeline reconstruction accuracy | Human performance quality |
| Actual matched human transition judgments, if admitted later | Preference/clash observations for those stimuli and raters | Universal taste or twenty-track set quality |

No matching recordings or artistic scores were produced by this review. The
smallest useful next reference step is recording/rights admission for a frozen
existing annotation candidate. Independent human judgment acquisition, if later
needed, remains developer work with its own authorized route; the customer is
not required to listen, label, rate or coach this engine.
