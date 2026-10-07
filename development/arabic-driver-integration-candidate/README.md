# Arabic diagnostic: connected evaluator candidate after actual RED

This packet owns only this new development directory. It does not alter the
production analysis, decoder, model selection or the existing22 Arabic helper
tests. After actual candidate GREEN and independent review, its exact evaluator
bytes were promoted to `development/optional-adapter-evaluation/evaluate.py`.
No local test, model import/inference, installation, download or media transfer
was performed. Production-import verification and real speech execution remain
separate gates.

## Preserved baseline

The initial `evaluate_candidate.py` was an exact byte copy of
`development/optional-adapter-evaluation/evaluate.py` from the published
`b996fc7296135b7c74cffacb7d992c6dbfb1c80a` workspace snapshot. That exact RED
subject is preserved as `frozen-original-evaluate.py`; it lacked the Arabic
recording choice. Only after the actual28 intended failures was
`evaluate_candidate.py` repaired. No new supervisor or forwarding worker is added.

`inventory.py` is the exact unchanged sibling inventory copy needed by that
subject. Original identities:

- Evaluator SHA256:
  `fed527483c7c83ea5c6394748d1f4cafce8ab5e3a1d14a21dd89be30de3304f6`.
- Inventory SHA256:
  `8079dc1305ce6d5477bf6d169dbe53d4b238d022234ccd6400dd374bc7208f2b`.

The already implemented reference/scoring helper remains a read-only dependency:
`development/arabic-diagnostic-candidate/arabic_candidate.py`, SHA256
`fbbd117a6b3ca861bcc011c8671e69a9483c41fa6350dda8e90d99fcbf0f7953`.
Its unchanged test module provides tiny invented reference fixtures; it is not
newly downloaded or genuine FLEURS audio. Its separate actual22-case RED was
21 failures and one constants control pass. All22 helper cases passed in the
actual combined52-case gate described below; that does not establish real ASR.

## Implemented candidate seam, after actual RED only

Keep the current `main()` route and add the explicit fixed recording choice
`--recording-profile fleurs-ar-eg-0`. Require its existing
`--profile notes-sound-lyrics` combination, so a diagnostic request cannot silently
activate extra branches or omit lyrics. Preserve current synthetic/PJS behavior.

The candidate may add a no-argument `load_arabic_reference()` loader for the fixed
`ROOT/development/arabic-diagnostic-candidate/arabic_candidate.py` implementation.
The loader exposes that existing module's `prepare_reference`, `verify_reference`
and `score_lyrics`. It accepts no arbitrary path/spec/profile from the CLI.
Include the actual loaded helper in the frozen code map before inference. The
test fixture replaces only this loader with the real three functions bound to
the helper's existing tiny trusted fixture spec; it does not replace validation
or scoring with a successful stub.

The protocol's `recording` value must be the exact original `prepare_reference`
result. Analysis receives only that protocol's original `source.path`; the full
frames and reference metadata do not become prompts, language overrides,
thresholds or adapter arguments. Continue using `EvaluationScope`,
`analyze_automatic`, one real `SharedJobBudget`, the real dependency closure and
the existing600-second/3072MiB allowance. No new supervisor, worker retry, budget
reset, runtime installation or acquisition is part of this seam.

Use the genuine saved completed lyrics artifact from the selected branch. Bind
the exact parsed buffer to its retained artifact identity before it can influence
metrics. Save the existing helper's result under
`results['arabic_read_speech_diagnostic']`. Accepted-text errors, abstention and
attempted-but-rejected decoding remain distinct. All music/word-timing scope
limitations and development/unknown-training-overlap fields remain explicit.

Keep original authorities through terminal publication. Source, both reference
files, helper/code, assets, saved protocol, automatic map/branch artifacts and
the saved dependency-closure receipt must retain their original identities.
Observers and terminal writer run before the final authority audit; verify the
terminal bytes against the intended completed document as well. An invalidated
publication must raise and leave a failed result, not a successful receipt with
stale hashes. Finish with the original deadline check after the last publication
and identity reads. The terminal check must not call an observer capable of
changing a previously verified authority.

## Meaningful pure test boundaries

The tests run `main()` from a private temporary clone. They retain genuine:

- `analyze_automatic`, its source and model identities, partial map, saved branch
  artifacts and automatic manifest;
- `SharedJobBudget` class, original admission logic and single deadline;
- `capture_dependency_closure` and `verify_dependency_closure`;
- actual disk writes, hashes, JSON parsing, original-reference verification and
  original-script `score_text_detailed` scoring.

Only expensive baseline/model/fusion boundaries, observed process ancestry and
resource values, clock observations, and fixed tiny reference selection are
replaced. Tiny model identity files are physically retained by the genuine
closure. The ancestry fixture exercises guard admission logic; it does not
claim an actual guarded process was spawned inside a unit test. Parent's real
outer guard provides bounded cloud test execution.

One test invokes the actual parser to prove the new option exists. Other tests
supply the same parsed namespace directly so a missing argparse choice cannot
masquerade as a successful deeper integrity rejection. Negative tests involving
late hooks explicitly require those hooks to have executed. Policy rejection
tests require genuine automatic analysis to have returned completed selected
branches first; branch admission failure cannot substitute for scoring policy
validation.

## Frozen gate scope

The actual combined gate collected52 cases: **28 failed,24 passed, zero errors
or skips,2.091seconds**, guard `2e9b016b350647f2958b19ff3c495487`.
Local JUnit `.runtime/cloud-reports/arabic-driver-integration-red.xml` and its
guard receipt were preserved by the parent. All22 helper cases and the two
legacy controls passed. Exactly the28 intended connected-route/publication
cases failed, with no collection errors. An earlier wrong-filename attempt
under guard `d502...` was a setup failure and is not this RED evidence.

The unchanged30 integration cases cover:

| Group | Cases | Evidence required |
|---|---:|---|
| Existing synthetic/PJS controls | 2 | Genuine orchestration and closure remain viable |
| Actual CLI choice | 1 | Explicit fixed Arabic choice is accepted |
| Connected accepted-text route | 1 | Full source, one budget, accepted text and scoped metrics |
| Frozen reference/helper ordering | 1 | Prepare before inference, retained protocol, post-publication verification |
| Abstention/rejected decoding | 2 | Empty accepted text, no fabricated metric |
| Incompatible adapter profile | 1 | Reject before model work, no automatic scope expansion |
| Preflight original-authority mutation | 3 | No analyzer call after source/reference damage |
| Post-analysis original-authority mutation | 3 | Retain original source and both reference identities |
| Scoring-observer mutation | 3 | Actual scoring hook reached, late changes invalidate completion |
| Forced language/prompt/changed gate | 3 | Actual completed artifact is ineligible for this diagnostic |
| Parsed-artifact substitution | 1 | Metrics cannot describe different bytes than the retained artifact |
| Terminal observer authority mutation | 8 | Source/references/artifact/map/protocol/closure/terminal payload remain bound |
| Terminal deadline overrun | 1 | Original600-second allowance still applies after publication |

Run only through the parent cloud guard, with the new test file unchanged:

```bash
python scripts/run_guarded_check.py -- \
  python -m pytest -q \
    development/arabic-diagnostic-candidate/test_arabic_contract.py \
    development/arabic-driver-integration-candidate/test_driver_integration.py \
    --junitxml=.runtime/cloud-reports/arabic-driver-integration-red.xml
```

Individual failures and both legacy controls were inspected before repair.
The candidate uses the existing three helper contracts, full original source,
one shared budget and actual retained selected-branch artifact. Bounded JSON
reads hash the parsed buffer; all initial code/model/source/reference and saved
protocol/closure/terminal identities survive the final observer audit. Terminal
write and reference verification precede the last callback-free original-byte
pass and original deadline check. Failure persistence preserves the primary
exception if the failure journal itself cannot be written.

All30 integration assertions remain unchanged after actual RED. Actual combined
**52-case GREEN:52 passed, zero failures/errors/skips,2.124seconds**; guard
`e21d79a8d6dc4966ba59f704373657e0`; inspected JUnit
`.runtime/cloud-reports/arabic-driver-integration-green.xml`. Independent
read-only review found no new scoped blocker. This is a pure boundary gate,
not model inference or real-media performance.

The exact verified evaluator implementation,20327bytes/SHA256
`2d692f6a2dc4a9395816feec2c4fe9646a52031420d7bdb7824e93f0ffc8d800`, was
copied to the existing evaluator path. Inventory remains unchanged. A new
`test_production_driver_integration.py` imports that production source through
the same private-clone fixture, mapping only production `evaluate.py` to the
fixture's evaluator filename. All30 named test-function ASTs and assertions are
unchanged. The original candidate30 and helper22 files remain byte-identical.
Run this explicit production-import gate under the existing cloud guard before
the real-media experiment:

```bash
python scripts/run_guarded_check.py -- \
  python -m pytest -q \
    development/arabic-diagnostic-candidate/test_arabic_contract.py \
    development/arabic-driver-integration-candidate/test_production_driver_integration.py \
    --junitxml=.runtime/cloud-reports/arabic-production-driver-green.xml
```

Only AST/static inspection and byte hashing were performed locally. No
production decoder, model selection, automatic-analysis code or gate changed.

## Exact existing source packet for later private cloud copy

These are the only three required original data files, currently beneath
`C:\\Users\\Opera\\Projects\\DJAI\\benchmarks\\fleurs-pilot\\`:

| File | Bytes | SHA256 |
|---|---:|---|
| `ar_eg-0.wav` |522298|`40d979a6239fc08951f387c671fb5fc46fffdc5df823ed1dbdb809bc75e26620`|
| `manifest.json` |2544|`6a66973feb814f35dab2af8dab718538386ff212c0080322b19d19b66d397e42`|
| `arabic-metadata.json` |7222|`cf77c5fd21d021aec9eb7eca288169661fa90b8a9a710813d43cca794de5f39a`|

Full source is130560frames at16000Hz, mono float32,8.16seconds. Preserve the
original same-row text, CC-BY-4.0 Google/FLEURS attribution and edition notes.
The signed cached URL in retained publisher metadata is provenance data; do not
refresh it or log its query string. Keep these files outside Git. Their local
bytes were rehashed after promotion; no copy, launch or acquisition was done by
this task. Parent owns the later exact private cloud transfer and serial guard.

After production-import verification, the parent still owns the exact private
source/reference copy and one genuine full8.16-second speech diagnostic.
These tiny fixtures do not establish sample
finiteness, real ASR performance, Arabic singing/music, aligned word timing,
independent held-out accuracy or DJ artistry.
