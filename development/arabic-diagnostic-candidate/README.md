# One full Arabic read-speech diagnostic — implemented after actual RED

Scope: add a bounded source/reference/scoring seam to the existing
`development/optional-adapter-evaluation/evaluate.py`. That driver and production
remain unchanged. The three reference/scoring contracts were implemented only
after actual RED; their fresh cloud GREEN is pending. No media acquisition,
local model import or inference occurred.

## Fixed recording and reference

Reuse the exact existing full FLEURS `ar_eg/test` row0/item1993 dataset-viewer WAV,
522298bytes, SHA256
`40d979a6239fc08951f387c671fb5fc46fffdc5df823ed1dbdb809bc75e26620`:
mono IEEE float32/16000Hz,130560frames, **8.16seconds**, source interval
`[0,130560]`. No crop, conversion or replacement source is proposed. Selection
was by smallest full recording among the two owned Arabic cases, before a new
prediction, not by historical score. This is cached-viewer byte identity, not a
claim of byte equality to the originally packaged WAV.

Source: `benchmarks/fleurs-pilot/ar_eg-0.wav`. Its original same-row references
are `manifest.json` (2544bytes/SHA6a66973f...) and `arabic-metadata.json`
(7222bytes/SHAcf77c5fd...) in the same directory. The candidate constants retain
their complete hashes, raw-text and normalized-text hashes, item, family,
publisher filename and exact edition
`70bb2e84b976b7e960aa89f1c648e09c59f894dd`. Retain original Google/contributor/FLEURS
attribution, CC-BY-4.0 and source/edition notices with the authorized private cloud
copy. Do not fetch or refresh the expired signed cached-media URL.

The preceding [reference readiness review](../optional-adapter-evaluation/ARABIC-REFERENCE-READINESS.md)
records the publisher rights, edition-route caveat and exact reference matching.
Header and source SHA have been inspected; this is not a fresh finite-sample or
decoding result. The later actual driver must report those observations separately.

## Preregistered scoring

Use existing `djai.text_evaluation.score_text_detailed`; do not create Arabic
equivalence rules or tune normalization after seeing predictions. Report:

- Raw Unicode-codepoint CER against the original raw publisher sentence.
- Normalized CER using NFC, casefold, punctuation to spaces, collapsed whitespace,
  then removing spaces for CER. Keep diacritics, letter forms and repetitions.
- Secondary whitespace-token WER under that same normalization, explicitly named.
- Accepted segment text joined in window/segment order with one ASCII space,
  retaining each segment's text verbatim. Preserve raw publisher text and its
  separately supplied normalized text; preserve decoder diagnostics separately.
- No score when the worker fails or produces no accepted text. Report gate
  abstention and attempted-but-rejected decoding distinctly. Rejected text does
  not enter accepted-text scores or acquire reference words as predictions.

`ar_eg` is metadata, not a decoder language instruction. No forced `ar`, reference
prompt, source-text hint, gate override, threshold change or new retry is allowed.
The test fixtures deliberately assert that loss of a vowel mark or substitution
of an Arabic letter remains an error.

## Minimal future driver integration

Only after actual RED and implemented-helper GREEN, add the explicit
`--recording-profile fleurs-ar-eg-0` choice to the existing evaluator. Continue
using its `--profile notes-sound-lyrics`, real enclosing `run_guarded_check.py`,
single600s/3072MiB budget, launch/floor checks, unchanged EvaluationScope and
`analyze_automatic` call. References belong in the frozen protocol/scoring stage;
they must not be forwarded to adapters. No second supervisor or independent
unmanaged worker is proposed.

`prepare_reference` must verify full original byte/hash/header geometry and the
two same-row provenance buffers before inference. Freeze this helper and
`text_evaluation.py` with the existing code inventory. `verify_reference` must
repeat those original expectations after all scoring/output observers. Bind all
source/reference/code/asset/protocol/worker-result/dependency-closure receipts
through the final publication. Preserve existing original failure classes and
deadline/resource allowance; do not reset a budget after failure.

The existing evaluator verifies its selected actual branch completion and source
closure. Preserve that behavior while separately recording which voice/sound/
lyric branches were actually attempted, completed, excluded or abstained.
The profile does not activate every optional voice branch; excluded coverage
remains explicit. A completed lyric adapter can still abstain from decoding.
No data from this corpus is used to select an effect, fit a threshold or promote
an automatic-analysis default.

The eventual genuine connected driver route requires its own positive supervised
test before the real experiment. The pure tests in this packet verify only the
reference and scoring contracts; they do not establish CLI integration.

## Independence and interpretation

One source/text family, already used and scored in project development; model
training overlap **unknown**. The publisher's source `test` label does not create
a new held-out test for this project. The publisher sentence is independent of
the current ASR prediction but is not newly audited performed-word truth.

This recording is read speech. It has no independent word/line/voice timing
reference and cannot establish Arabic singing, dialect-wide coverage, chorus
understanding, safe word cuts, accompaniment handling, DJ quality, or word-timing
accuracy. A measured CER is a diagnostic result, not a release threshold.

## Actual RED and next pure gate

The tests use tiny invented float-WAV/text fixtures, not acquired FLEURS audio.
Default profile constants are separately pinned. Actual RED: **22 cases,
21 failures, one fixed-source control pass, no errors/skips,0.215seconds**;
guard `ece19f8fcc0e41cd9ac834497839bcec`; inspected JUnit
`.runtime/cloud-reports/arabic-diagnostic-red.xml`.

Implementation SHA256:
`fbbd117a6b3ca861bcc011c8671e69a9483c41fa6350dda8e90d99fcbf0f7953`.
All22 tests remain byte-identical, SHA256
`6ee270fdcd6806953f97be4cbe8856f280603e1ff995c087e40b53791953c671`.
The implementation binds the actual parsed reference buffers, full float-WAV
header geometry, same-row/edition/text/attribution identities and their final
recheck. Scoring uses the existing detailed scorer, keeps rejected candidates
separate and refuses prompted/forced-language/changed-gate results. It does not
run adapters or create a new execution budget. Only static AST/hash inspection
was performed locally.

Parent cloud GREEN command:

```bash
python scripts/run_guarded_check.py -- \
  python -m pytest -q development/arabic-diagnostic-candidate/test_arabic_contract.py \
  --junitxml=.runtime/cloud-reports/arabic-diagnostic-green.xml
```

Actual evaluator routing still awaits its separate connected-driver RED and
implementation. The parent owns the later authorized exact-source private cloud
copy and one full-recording supervised diagnostic. This helper release is not
an authentic Arabic speech inference result or music-accuracy claim.
