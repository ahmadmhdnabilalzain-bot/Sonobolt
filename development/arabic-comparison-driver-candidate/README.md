# Paired six-source Arabic comparison: repaired candidate

Status: **actual RED and first repaired gate inspected; minimal journal correction implemented, awaiting repeated cloud GREEN**.
No real model, reference recording or existing production/default/evaluator file
was executed or changed. This folder is the only ownership scope. The prior
34-case explicit backend adapter remains frozen separately.

## Fixed experiment contract

Use the six complete recordings already acquired under
`.runtime/arabic-backend-comparison-reference/`, rows2/3/4/5/6/8 and sentence
families1995/1942/1740/1771/1976/1947. Keep the original pre-prediction
`development/arabic-backend-comparison-candidate/REFERENCE-FREEZE.json` outside
Git, unchanged at9685bytes/SHA-256
`0ed11046e44b19f27e8efc8c93bd4154578d90abeebdf56e2b6092001ad57106`.
Tracked source inventory remains6615bytes/SHA-256
`c8bb860d439dd3776972870dc4a49232b58f18c00d31393a0bbec6c6f9fbdbed`.
No new acquisition/copy is part of this packet.

Pre-register all12 slots: source0/base, source0/turbo-int8, then the same pair
for each remaining source in the frozen order. No retries, changing order after
scores, dropping difficult recordings, selecting best outputs or filling empty
text from the reference. Original full files are supplied to inference.

Only sound-candidate and lyrics branches are selected. Notes, stems, pitch,
sections and dedicated voice are outside this diagnostic. Existing vocal and
silence gates, automatic language, beam3, temperature0, transcription task,
word timestamps and acceptance policy remain unchanged. Reference text stays
in the parent verifier/scorer and is not passed to either decoder API.

There is **one600second deadline and one3072MiB SharedJobBudget across all12
slots**, active before reference/model/runtime preflight. Reuse that same object
in actual `analyze_automatic`; pass remaining unfinished slots11down to0. Keep
the existing admission floors, rendering reserve and minimum-startup semantics.
The fixed scope does not remove unused branch slots from the existing allowance
calculation. Therefore actual cases may defer or time out under this allocation;
the experiment must record that outcome rather than extend the budget or force
decoding. Short historical turbo timings do not prove12 completions here.

Every slot stays in the output. Ordinary worker failure, unavailable/deferred
analysis and abstention have explicit statuses and no fabricated CER. Fatal
source/integrity/resource/deadline failures abort comparison acceptance and
write a failed journal with all12 slots, marking unlaunched slots appropriately.
Successful technical publication may include explicitly unsuccessful per-case
outcomes; it never claims all decoder attempts succeeded merely because the
loop ended.

Per-case `status_scope` is explicitly `lyrics_branch_execution`, with separate
`profile_preflight_status` and original `branch_status` facts. A lyric worker
deferred directly by the shared time allocation, or unable to launch because
its sound dependency was deferred by that allocation, is recorded as
`not_attempted_deadline`. This says the lyric worker did not launch; it does
not erase profile preflight or claim that no sound/baseline work occurred.
Model-internal attempted/rejected/accepted windows remain in the diagnostic.

## Existing reference helper compatibility seam

The unchanged `development/arabic-diagnostic-candidate/arabic_candidate.py`
requires the original single-recording manifest, `/cached-assets/` URL and
development/reused scope. New official media uses `/assets/` and the six
families were frozen before their first project predictions. Fabricating old
URLs or relabeling these references as reused development data would be wrong.

`reference_candidate.py` implements the following compatibility contract:

- `prepare_references(root, *, spec=AUTHORITIES)` verifies the exact freeze,
  source inventory, acquisition receipt, retained publisher metadata and all
  six sources before returning fixed-order reference protocols and physical
  authorities. The optional spec is a trusted tiny-fixture seam, not user or
  CLI input. Same-row raw/normalized strings must agree with the pinned TSV;
  source URL must bind the exact edition/config/split/row. Verify originals,
  finite samples and complete RIFF FLOAT geometry; retain old family/text
  exclusions and all source/timing/byte limits.
- `verify_references(bundle)` repeats original-buffer checks and invokes the
  existing public `verify_reference` body for each per-source protocol.
- `score_reference(reference, artifact)` reuses the existing public
  `score_lyrics` body and original-script detailed scorer. There is no new text
  distance algorithm or normalization policy.

The compatibility layer loads a **private module instance** of the
unchanged reference helper. Bind its preparation hook to verified per-source
batch preparation and its scope hook to fixed project-heldout/unknown-training
metadata. Existing verify/scoring function bodies, decoder-policy checks,
immutable reads and geometry helpers remain unchanged. Do not mutate the
production module/global instance. The adaptation is implemented after actual
RED; the repaired behavior still needs its cloud gate.

Metadata-only inspection found that family1995's raw and publisher-normalized
strings differ under the existing diacritic-preserving scorer. Both original
strings remain exact and independently hashed. Same-row TSV/raw strings bind
their association; no normalization-equality assumption or reference rewrite
is made. The raw original remains the scoring reference for every family.

Scope is always read_speech, project-heldout before first comparison, unknown
model-training overlap, no timing reference and no Arabic-music acceptance.
Preserve diacritics, Arabic letter forms, repetitions and raw publisher text.
Source sentence references still lack a new independent performed-word audit.

## Driver and publication authority

`driver_candidate.py` now has a fixed CLI requiring explicit `--run` and an
actual project `scripts/run_guarded_check.py` ancestor. It sets offline and
telemetry opt-out environment settings, observes the existing resource limits,
and delegates worker execution and cleanup to genuine automatic analysis and
its existing worker supervisor. It introduces no second worker-launch path,
model retry, package/model acquisition or production/default route change.

The repair implements these obligations, subject to the pending actual gate:

1. Freeze runner, publication helper, explicit-profile adapter, reference helper,
   original verifier/scorer and project implementation bytes **before loading
   reference/backend helpers**. Reject changes during loading before inference.
   The outer guard only hashes `src/djai/*.py`, so its unchanged-source flag
   does not cover development code on its own.
2. Capture one immutable runtime inventory before execution and recheck its
   package file hashes before accepted publication. Its provider must bind the
   actual installed packages used by this route, including faster-whisper and
   CTranslate2, without importing model runtimes or acquiring packages. The
   frozen route fixtures replace that machine-specific inventory with one owned
   tiny package file; they verify binding/rechecking behavior, not a real
   machine's complete native dependency closure. Actual package-inventory
   coverage requires its own bounded review before a real launch.
3. Save the entire fixed12-slot plan before any predictions. Create exactly one
   shared budget from the original start and keep it during all preflight,
   model verification, workers, scoring and publication.
4. For each slot, prepare the genuine source-bound backend profile and use
   `adapters_for_profile(profile)`, narrowing only branch discovery to sound
   and lyrics. No reference string or language hint enters its profile/kwargs.
5. Capture genuine automatic dependency closure after each return. Retain every
   original source/reference, planned profile, model asset, automatic manifest,
   analysis map, original worker/journal, published artifact, closure, per-case
   receipt and comparison protocol. Retain first identities rather than reading
   altered files later to mint replacement hashes. Failed/unavailable cases
   still retain their original selected profile/model authority.
6. Run observation/verification callbacks, then a callback-free original-byte
   audit of all retained authorities. Bind parsed artifact buffers to their
   original hashes and intended terminal bytes to the actual writer output.
   Re-audit earlier authorities **after terminal-writer callbacks**, then make
   the pure final deadline check. A late failure must retract the success claim
   via a failed journal without masking the original exception.

### Installed runtime inventory scope

The real inventory starts from fixed NumPy, SciPy, librosa, soundfile, psutil,
soxr, Torch, OpenAI Whisper, tiktoken, faster-whisper, CTranslate2 and packaging
distribution roots. It follows default active `Requires-Dist` dependencies
without enabling extras; records installed versions, exact distribution file
lists and hashes; and binds the resolved interpreter. Faster-whisper1.2.1 and
CTranslate2 4.8.2 are required. Generated `.pyc`/`.pyo` and `__pycache__` files are
excluded explicitly. Installed dependency version constraints must hold.

This includes native libraries packaged in those distributions, but **is not
an exhaustive OS loader, external C++ runtime, libc, driver or kernel closure**.
It is a file inventory, not loaded-instruction attestation. No broad native
runtime closure or new model-quality claim follows from the fixture GREEN.
The actual machine's inventory size, package compatibility, resource use and
inference remain separate launch checks. No package runtime is imported by the
inventory to load a model; package metadata and files are read as data.

`runtime.json` is independently byte-bound in `protocol.json`; the protocol also
contains package versions, original references, code identities and all12
planned slots. The final passes recheck original package-file identities and
distribution membership, implementation membership, all case closures and
references after callbacks and terminal writing. A pure deadline observation
comes last. Driver initialization and preflight consume the same600second
budget; the existing outer guard additionally covers process startup.

`publication.py` contains exact unchanged AST bodies of `save`, `_physical`,
`_stamp`, `_identity`, `_read_bound_json` and `_save_bound` from the verified
existing evaluator at SHA-256
`2d692f6a2dc4a9395816feec2c4fe9646a52031420d7bdb7824e93f0ffc8d800`.
Only imports/docstring differ. Source parsing confirmed function AST equality;
no evaluator code or earlier test was edited.

## Frozen test packet and actual RED

Publication formatting note: the first helper's trailing blank line was removed
after the integrated 931-case gate because `git diff --cached --check` rejected
the extra EOF line. The initial `762b6b...` bytes remain preserved as source
evidence. All executable AST nodes are unchanged; this formatting revision does
not alter helper behavior. Subsequent launch manifests must bind the current
helper bytes rather than its initial formatting identity.

- `test_comparison_driver.py`:32 static cases. Private source copies, actual
  explicit-profile helper, actual LocalAdapters lyric execution, genuine
  SharedJobBudget, analyze_automatic, original verifier/scorer, linked raw-worker
  publication checks and genuine dependency closure. Tiny checkpoint registry,
  baseline/classifier/ASR, machine observations and fusion are the expensive
  external boundaries. Fake ASR returns an invented constant hypothesis rather
  than copying reference text.
- `test_reference_batch.py`:17 static cases. Invented source/reference data in
  the new official rows/TSV/inventory shapes. Semantic negatives deliberately
  rebind trusted fixture hashes so wrong-row text, URL, edition, family/scope,
  WAV frames or nonfinite samples cannot pass merely on a digest rejection.
  No acquired gold reference is included in these tracked tests.

Actual cloud result: **49 collected, 46 failed, three compatibility controls
passed, zero errors/skips, 20.925seconds**. Guard identity:
`d2f6e1fad35b4d22b03e24798d14fea8`. Root inspected the saved
`.runtime/cloud-reports/arabic-comparison-driver-red.xml` and paired
`arabic-comparison-driver-red-guard.json` before authorizing repair. Locally the
XML was parsed with stdlib to confirm49/46/0/0; no tests or project/model code
ran locally. AST parse/compile without execution is the local code check.

The original scaffold bytes are preserved at:

- `frozen-original-driver_candidate.py`:5939bytes, SHA-256
  `cef5cdaf33411b0a449289d9975b65691708feaedbfbc521faf78cb71415ce79`.
- `frozen-original-reference_candidate.py`:2262bytes, SHA-256
  `08697a579b8fdd4b7af420bda66c1c98deedfde9eefd5ebd98411045ea40b6a3`.

The49 test cases remain byte-identical:

- `test_comparison_driver.py`:16989bytes, SHA-256
  `69c485fc64e9e1d3a827c20bf6075d74e2810d3244b5177b5006f875eca20265`.
- `test_reference_batch.py`:12780bytes, SHA-256
  `4641685732f32a304f5351985b4d572ebd3eb6338883ca59fd197075eb83f282`.

Parent command inside the existing guard, with no real assets required:

```text
.venv/bin/python -m pytest -q development/arabic-comparison-driver-candidate/test_comparison_driver.py development/arabic-comparison-driver-candidate/test_reference_batch.py --junitxml=.runtime/cloud-reports/arabic-comparison-driver-green.xml
```

Root owns actual GREEN, review, source/model availability and the serial model
execution slot. No assertions, acquired references, original helpers, existing
evaluator, production source or current adapter candidate were changed here.

### First repaired gate and causal correction

The actual first repaired gate collected49: **48 passed, one failed, zero
errors/skips, 32.425seconds**, guard `c24aca1e6599456d8d678210da8689b1`.
The unchanged failing assertion required an explicit deadline non-attempt in
the whole-comparison expiry journal. Root retained the actual journal at
`.runtime/cloud-reports/arabic-comparison-expiry-failure.json`.

That journal shows an authentic `BudgetExceeded` at exactly600seconds in the
last turbo slot. All12 slots had already been visited; six earlier lyric slots
had `dependency_unavailable` because their sound branch was `deferred_budget`.
The first repair renamed only still-pending slots on terminal failure, so there
were no pending slots to classify. This was a journal-classification defect,
not evidence that a new deadline had been granted or all workers launched.

The minimal correction retains every original branch status and records that
specific evidenced lyric non-launch under the original shared time allocation.
It labels the status scope and completed profile preflight separately. It also
uses typed `BudgetExceeded` and the actual whole/render-reserve cutoff instead
of searching exception messages for the substring `time`. Resource/provenance
errors before a time cutoff do not become deadline claims through wording.
No scheduling, allowance, model, gate, retry or test assertion changed.

The exact source tested in the first repaired gate is preserved as
`frozen-first-repair-driver_candidate.py`,18199bytes, SHA-256
`1c9e02afdba91278796bb26b6781d2eca5ec6df44e86d3f472ce0b86244f7e51`.
The reference compatibility source remains unchanged at16702bytes/SHA-256
`76ef4b7774b5f286771dba34a7042c56263e424f3ef249ef605ae9307767491d`.

Independent source-only review found no blocker in the intended original-file
publication contract. Driver/publication import happens before the in-function
file snapshot, so the snapshot remains a file identity claim, not a loaded
instruction attestation. A real launch requiring development-code execution
identity should additionally freeze the driver/helper hashes before launch in
the enclosing command; the existing outer guard alone hashes production
`src/djai/*.py`, not every development file.

After those prerequisites, the fixed real invocation is:

```text
.venv/bin/python scripts/run_guarded_check.py -- .venv/bin/python -B development/arabic-comparison-driver-candidate/driver_candidate.py --run
```

It writes an owned unique `benchmarks/arabic-backend-comparison/comparison-*`
folder. There are no CLI options for source substitution, model order, language,
reference prompts, thresholds, memory or deadline changes. The command is a
reviewable future invocation, not evidence that real paired inference occurred.
