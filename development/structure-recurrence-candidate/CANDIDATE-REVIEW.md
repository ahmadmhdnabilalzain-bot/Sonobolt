# Source-bound recurrence candidate

## Actual CT2 RED and saved-identity repair awaiting GREEN

The new `test_ct2_lyric_recurrence.py` adds 13 saved-contract tests. Before the
repair, the unchanged candidate was run remotely. Its actual receipt is
`.runtime/cloud-reports/cloud-verification/ct2-recurrence-red.xml`, SHA-256
`a1c0c06d7b596853993ec42fe93c89b29f7ef8e6f3f7f62d19d682c21fdbbb6e`:
13 tests, 10 failures, 3 passes, no skips/errors, 0.246 seconds. Eight failures
rejected Turbo's missing top-level SHA; two failed assertions showed that
conflicting identity and unsafe asset keys were accepted. The receipt was read
directly before this repair. Parent authorized the bounded fix on that RED.

Both test files remain byte-identical to their frozen versions: original
15-case file `beabf562e82f710ceb3f09f368eccea218a0565cc7458863a57f4955f81373f8`,
new 13-case file `e02bec4c9108528cfefd90397a58c2d0d170e833231944ed68415f3d652cf007`.
The pre-repair candidate module identity is
`4320aaaa40e7b427f4b036dbf851e88394feab4023dcea195ed9c78710a6e48c`.

The test fixtures follow the actual `lyrics_worker.py` and `fusion.py` shapes:
accepted original-script segments with timing, word and language metadata;
per-window language hypotheses; the fused inner sound-score intervals and
checkpoint provenance; and the shared vocal-model gate. Arabic and English
text is synthetic. Per-window language remains an estimate, including a code
switch whose English segment retains an Arabic language estimate or unknown
language. These tests do not establish singing or code-switch accuracy.

The installed Turbo manifest was read without loading a model. It contains
`assets.model.bin.sha256` equal to
`7482f978f9493b93b3d0bf68a148a1a62ca02547e8ee981358ff8ef2de8a9418` and no
top-level checkpoint SHA. The physical `model.bin` was inspected with file
metadata only: 814,054,531 bytes. That stat is not a fresh digest check. The
small CTranslate2 manifest contains matching top-level and `model.bin` SHA
identities. The new fixtures retain representative actual asset names, byte
counts, checkpoint hashes and manifest structure; their language lists are
explicit fixture subsets. CI needs neither model directory nor asset bytes.

The new cases require asset-only Turbo identity admission, matching dual
identity for small Whisper, rejection of conflicting checkpoint identities,
missing or malformed checkpoint hashes and unsafe asset path keys. They also
require preservation of bilingual original script, unequal code-switched text,
unknown/skipped states, clipped interval observations with retained originals,
gaps and crossing segments, and exact duration-end coverage across the final
partial transcription window. An explicit I/O guard prevents the candidate
from opening model files to imply physical verification. No recording edition,
persisted worker-artifact identity or verified section role is manufactured.

The repair adds one saved-identity validator used both on admission and in
published provenance. A legacy top-level checkpoint hash remains supported.
A CT2 manifest supplies its `model.bin` hash; a second top-level hash, when
present, must agree. Every supplied asset entry must have a lowercase SHA-256
and a safe flat filename. Separators, drive/alternate-stream syntax, control
characters, empty names and dot paths are rejected. The full manifest remains
bound by the existing semantic hash. No filesystem path is resolved or opened,
no URL is fetched, and no supplied digest is promoted to physical verification.
Text comparison, coverage/unknown logic and musical-role gates are unchanged.

Run the frozen 13 new cases and original 15 regression cases remotely. Record
actual receipts and before/after source hashes before claiming GREEN.
Model execution, inference quality, whole-song chorus role/counts, automatic
instruction eligibility and production fusion remain separate gates.

## Actual RED and preserved identities

The initial candidate was copied byte-identically from the three preserved
`development/staged-structure` files. Those hashes match the recorded entries
in `evidence/TRANSFER-MANIFEST.json` (SHA-256
`43879ee0e3f5b5b2a94600fa6f7522031b5d6562d31156288390527e8f7d89e3`).

| Preserved file | SHA-256 |
| --- | --- |
| lyric_recurrence.py | `948ff364862906b79d6e5292e004f1d85a770b375718fc8f2d7767f86a580ca3` |
| test_lyric_recurrence.py | `beabf562e82f710ceb3f09f368eccea218a0565cc7458863a57f4955f81373f8` |
| README.md | `ed603fd5762a9cd93f2db659c6d120e27b160e448a5b850995d1eb50af64d0a4` |

The actual remote staged RED is already available in
`.runtime/cloud-verification/staged-red/staged-tests.xml` (SHA-256
`ed461da2e2f2d57b7d0d899808e6a6bfc8516862d1b1e79ae07ed6576d98e437`).
All 15 `development.staged-structure.test_lyric_recurrence.RecurrenceTests` cases
failed: the stub returned None, or omitted required validation. The associated
`.runtime/staged-ci-log.txt` (SHA-256
`c4375277840f0624dc732ff292725ebb2aa7cbdf8f16b34432ad025204dca753`)
records main `95bf6b9b6fc0f70d8a87250a16ae7e021a16c3f3`, the actual staged pytest
command, and Actions run `37629210017`. This is real assertion evidence, distinct
from the old prelaunch-memory rejection recorded in the immutable README.

Parent confirmed that observed RED authorizes the bounded candidate repair.
Only candidate `lyric_recurrence.py` is implemented. Copied tests and README,
preserved originals, production source, transfer manifest and workflows remain
unchanged. No local tests/imports/inference/downloads or Git/cloud operations
were performed by this agent. Remote GREEN and independent review remain pending.

## Implemented bounded observation

`correlate_recurrence(report)` consumes an already saved report and returns a
separate observation object. It imports only the standard library and does not
run models, fetch lyrics, obtain new acoustic pairs, parse instructions or render.

- Validate finite non-boolean timelines/scores, nonoverlap, source/model/code
  identities, known processing states and supplied branch duration/status.
  The fused inner PANN shape may omit outer worker status/duration; supplied
  fields are validated, and missing identity is not filled by assumption.
- Enforce 1200 source seconds, 20 pairs, 4800 rows, 8192 text characters and a
  16 MiB finite valid-Unicode semantic JSON budget. These are operational limits,
  not measured musical accuracy or memory guarantees.
- Retain fully contained accepted ASR segments, original text/language/times
  and indexed window/segment references. Preserve crossing segments separately
  and mark ambiguous coverage; do not clip or redistribute their words. Missing,
  skipped or uncertain processing coverage cannot be erased by nearby text.
- Compare exact ordered Unicode tokens after NFC and case folding. Unicode
  marks remain inside tokens, so Arabic diacritics are retained. No translation,
  transliteration, phonetics, semantic interpretation or language accuracy is
  claimed. Four tokens and two distinct tokens per passage are an uncalibrated
  lexical guard; short vocables and unspaced scripts can abstain.
- Retain overlapping voice-score observations and interval references. Both
  acoustic passages need full supplied interval coverage; every overlapping
  interval must reach the disclosed 0.2 score threshold for `score_support`.
  Means summarize supplied scores, not voiced duration or calibrated confidence.
  Low scores do not establish voice absence; gaps remain unknown.
- `corroborated_repetition_candidate` requires supplied acoustic similarity at
  least 0.95, exact repeated text and score support. Other combinations remain
  `acoustic_recurrence_observation`. No new search or section expansion occurs.
- Every pair retains `section_role='unknown'` and
  `verified_occurrence_number=None`; the aggregate always retains
  `instruction_eligible=False`. Lyrics that sound like commands remain data.
- Bind the full original report, individual supplied branch objects, upstream
  known model/implementation identities, policy and result with deterministic
  finite semantic hashes. The caller's report is not mutated. These hashes do
  not verify historical persisted file bytes or a missing historical gate file.
- Record shared/different/unknown ASR voice-gate model dependence. The actual
  supplied contract does not expose the exact gate-artifact byte identity, so
  `exact_gate_artifact_bound=False` stays explicit even when models agree.

## Primary research and limits

Fresh primary-source review on 2026-10-07 supports recurrence as an observation
feature rather than proof of musical function. This exact comparator is an
engineering policy, not a reproduction of the papers' trained models.

1. Watanabe et al., COLING 2016, relate lyric repetition features to discourse
   segment boundaries in a corpus/model study. This motivates retaining text
   recurrence; it does not establish a role or an Arabic singing benchmark.
   [Modeling Discourse Segments in Lyrics Using Repeated Patterns](https://aclanthology.org/C16-1184/).
2. Lu, Wang and Zhang, ACM 2004, use acoustic self-similarity to discover
   repeating patterns, then apply further structure heuristics. The candidate
   reuses the existing production chroma pairs; it does not implement that
   paper's Constant-Q method or claim its evaluation results.
   [Repeating Pattern Discovery and Structure Analysis from Acoustic Music Data](https://www.microsoft.com/en-us/research/publication/repeating-pattern-discovery-and-structure-analysis-from-acoustic-music-data/).
3. Watanabe and Goto, ISMIR 2020, section 2 explicitly shows exactly repeated
   lyric lines outside chorus sections. Their supervised model uses more than
   literal repetition. Reported language evaluation covers English/Japanese;
   it does not certify Arabic or every language. Audio-generated training labels
   and manually labeled test lyrics must not be conflated with independent
   original-script singing/role truth for this project.
   [A Chorus-Section Detection Method for Lyrics Text](https://program.ismir2020.net/static/final_papers/88.pdf).

The ACL 2016/2018 and ISMIR 2020 paper licenses concern those papers. The ACM
publisher page separately limits redistribution. None supplies blanket recording,
lyric or model-data rights. No paper/code/corpus/media was downloaded or copied
into the candidate; synthetic test text remains the existing project fixture.
The original README retains the earlier dataset/Arabic reference gap analysis.

## Actual production compatibility and next gates

- `repetition.repeated_passages` supplies up to 20 local eight-second chroma
  pairs. These are not full section boundaries; fixed-speed/transposition and
  variation limits remain inherited.
- Actual lyrics worker states and fused sound-evidence shape were inspected.
  The initial candidate accepted only top-level lyric-model SHA contracts.
  The CT2 repair now admits the supplied `assets.model.bin.sha256` identity
  without inventing a top-level hash; actual frozen-test GREEN is still pending.
  Physical checkpoint integrity stays with the upstream worker and installer.
- The current functional semantic model already publishes provisional labels
  and candidate occurrence numbers under score/margin gates. This module does
  not use those to manufacture verified chorus labels or counts.
- Run the unchanged 15-case candidate file remotely, preserving source/test
  before/after hashes and receipts. A pure pass proves only these bounded
  orchestration/validation behaviors. It does not prove music accuracy.
- Before production fusion, add real saved-map replay with lawful recording
  edition, source clock, model/configuration and persisted worker/journal identity
  closure. Separately test model-shape compatibility and mixed unknown/candidate
  coverage. No actual model is asserted installed by this review.
- Verified second-chorus instructions still require independently evaluated
  functional labels, whole-song occurrence correctness and endpoint/cut policy.
  The planner's existing unsupported gate remains in force.
