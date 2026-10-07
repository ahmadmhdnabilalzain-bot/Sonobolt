# First frozen-source base/turbo readiness pair

Status: **implemented after actual connected RED; independent source review found
no scoped blocker; fixture repair pending fresh cloud GREEN**. No real inference, source/model transfer, package installation,
production edit or original comparison-driver edit is included in this repair.
The parent owns fresh guarded verification before an authentic paired run.

## Why a separate readiness pilot

The actual twelve-slot comparison failed before any comparison score was
accepted. Retained evidence is in `.runtime/cloud-reports/`:

- `arabic-real-comparison-first-results.json`: failed,169.958834104seconds.
- `arabic-real-case00-map-result.json`: CNN6 sound analysis **completed** with
  a3.276602994second grant and2.031202802seconds of worker time; its complete
  branch span was2.311077847seconds. Base lyrics received3.433887275seconds and
  its branch ended fatally after4.144140855seconds.
- `arabic-real-comparison-first-stderr.txt`: the traceback goes through
  `lyrics.transcribe` and `djai.lyrics_worker` to `WorkerResourceError`.
- `arabic-real-comparison-first-guard.json`: guard
  `0c55537de7164f7f8f5f68c0187a0f2e`, failed after170.526712015seconds;
  peak process-tree RSS962.11328125MiB and minimum available13807.765625MiB.

The empty last worker log does not locate the transcription worker's internal
startup/inference stage. It does not prove that decoding did or did not occur
internally. No retained accepted transcript or CER/WER comparison exists.
The outer600second or3GiB limits did not cause this failure: the first base
lyric worker exceeded its much shorter fair-share allowance.

With12 slots and11 unfinished slots, the existing policy reserves90seconds for
rendering and110seconds for remaining baselines. Even with zero initial work,
the first source gets at most400/12=33.33seconds, subsequently divided among the
seven ordinary branches. The recorded grants were further reduced by initial
work. Total elapsed minus recorded branch spans is163.500826378seconds; this
residual includes reference/package inventory, full authority audit, baseline,
profile setup and small persistence/cleanup overhead. There are no phase
timestamps to attribute all of that residual specifically to hashing.

This new pilot is separate from that retained failed experiment. It does not
replace its result or silently retry the complete benchmark.

## Fixed scope

Use only the first source of the unchanged six-family pre-prediction freeze:
row2/family1995, full16.02second original FLOAT recording. Two slots, exactly:

1. Source index0, base.
2. Source index0, turbo-int8.

The source is chosen deterministically before this pilot produces outputs.
No alternate source, best result selection, retry, truncate/crop or model
fallback is permitted. Validate and retain **all six original reference and
source authorities**, including the five not submitted to inference here.

The output must expose `experiment.purpose=execution_readiness_only`, the prior
attempt on this source, unchanged original reference freeze, unknown training
overlap, and no singing/population-accuracy claim. The original six-reference
scope remains truthful about when the references were frozen; pilot reuse is
additional explicit experiment metadata, not a claim of a new untouched sample.
If scoring succeeds, it remains a reused first-source readiness diagnostic.

There is one600second/3072MiB SharedJobBudget across all preflight, both slots,
scoring and publication. Existing rendering/baseline reserves, automatic branch
admission and model acceptance policies remain unchanged. Pass remaining slots
1 then0. This increases the appropriate two-slot allocation without enlarging
the outer cap or granting each model a new deadline. It does not guarantee both
models will finish. Failure/abstention and the unattempted second slot remain
recorded. No forced language, reference prompt, gate override or decoder hint.

## Smallest reuse seam

The current twelve-slot `driver_candidate.py` embeds `range(6)` and
`remaining_tracks=11-slot`. It stays byte-identical at SHA-256
`38f5dc60bee0aed03039b283116698d6abff113bb2267c04f424670f29aace53`.
Its49 tests, original reference helper/scorer,34-case profile adapter and
acquired metadata/source files remain unchanged.

`pair_candidate.py` supplies the fixed two-slot plan and explicit experiment
metadata. Its optional contract argument is a trusted tiny-fixture seam, never
a CLI option. It records the original start before bootstrap code reads or
helper loading, snapshots the new wrapper/runner and original helper/core files,
then verifies those same identities after loading. The reviewed original
driver's SHA is mandatory. Source-file binding is not loaded-instruction
attestation; the enclosing launch must independently freeze development files
before executing this wrapper.

`execution_candidate.py` statically transplants only the original execution
function into a private fixed-plan runner. It reuses original bound publication,
the full reference provider, runtime inventory, source-bound backend adapter,
real SharedJobBudget/automatic analysis and closure APIs. There is no duplicate
package inventory, scoring implementation or model worker. It requires exactly
`((0, 'base'), (0, 'turbo-int8'))`, uses the original bootstrap start plus 600
seconds, and derives remaining tracks as 1 then 0. Code authority uses original
pre-import snapshots, never refreshed hashes after helper loading. Both new
sources remain bound through terminal callbacks. No runtime AST rewriting,
`range` replacement, policy-global monkeypatch or reference-bundle slicing.

The original unsafe delegation is preserved as data in
`frozen-original-pair_candidate.py` and
`frozen-original-execution_candidate.py`. That scaffold genuinely ran the old
twelve-slot orchestration; its observed RED failures were not stub exceptions.

The failed/success journal now includes `phases_seconds`, all measured from the
same original bootstrap start: code verification, all-six reference verification,
runtime inventory retention, initial authority audit, each slot's profile and
automatic-analysis boundaries, and prepublication audit. These observations
add neither callbacks nor time allowances. They can help localize the prior
unmeasured elapsed residual without asserting in advance that hashing caused it.

Final acceptance still requires original same-buffer artifact hashes, unchanged
six-reference authority, original profiles/model/runtime/code files, automatic
maps, original worker/journal artifacts and per-case receipts. Audit all retained
authorities after callbacks and terminal publication, then the pure original
deadline. A late failure must retract success with a failed two-slot journal.
The selected installed-package inventory remains explicitly nonexhaustive for
external OS/C++/loader dependencies and is not loaded-instruction attestation.

## Frozen connected test packet

`test_pair.py` statically expands to24 cases. It reuses the existing comparison
fixture unchanged: actual profile preparation/adapter, real automatic analysis,
one SharedJobBudget, genuine original reference verification/scoring and real
dependency closure. Only tiny registry/model bytes, baseline/classifier/ASR,
resource observations and fusion remain the previously explicit expensive
fixture boundaries. Fake hypotheses never copy the reference strings.

The tests demand fixed full-source base/turbo order, exactly two outcomes,
appropriate fair-share allowances, charged preflight time, one original cutoff,
truthful prior-attempt scope, no retry after failure/abstention, no hints, and
full authority for the unselected sixth reference. Late terminal changes to
the new wrapper/runner, package file, unselected source/reference, experiment
scope or deadline must be denied. Controls retain malformed-reference rejection,
the unchanged original driver hash and explicit CLI opt-in/no source override.

Actual delegated-scaffold RED was inspected in
`.runtime/cloud-reports/arabic-pair-readiness-red.xml`: **24 collected, 19 failed,
5 passed, zero errors/skips, 21.496 seconds**, guard
`37e85b0b1f8a4b5980b46d9665b8f25a`. These matched the intended two-slot,
fair-share, explicit-scope and new-code-authority omissions. The first repaired
gate used all original test bytes unchanged. Local checks are AST parsing and
compilation without execution plus byte hashes only; no tests, project imports
or models were executed locally.

### First GREEN attempt and fixture-only repair

Actual `.runtime/cloud-reports/arabic-pair-readiness-green.xml` records
**24 tests, 23 passes, one failure, zero errors/skips, 6.622 seconds**.
The failure is the `failed` variant of
`test_unhelpful_first_outcome_is_retained_without_retry_or_extra_sources`:
the inherited expensive-worker fixture deliberately raises on the first
transcription, before it creates `state.first`; the inherited analysis observer
then accesses `state.first['automatic']` after the genuine analysis returns.
The resulting `AttributeError` prevents this case from reaching its intended
failure-retention assertions. It is an observer-fixture initialization defect,
not evidence of successful or unsuccessful paired model execution.

Preserved the exact tested 8317-byte file as
`frozen-before-fixture-test_pair.py`, then added only `state.first={}` to the
new candidate's `case` fixture immediately after calling the inherited fixture.
The original fixture and original 49 tests remain untouched. AST comparison
proves the entire test module is identical after removing that one assignment;
every test body, assertion and parameterization decorator is unchanged. The
candidate source files also remain at their first repaired hashes. A fresh
actual 24-case GREEN is still required.

Root's bounded cloud command, inside the existing serialized guard:

```text
.venv/bin/python -m pytest -q development/arabic-pair-readiness-candidate/test_pair.py --junitxml=.runtime/cloud-reports/arabic-pair-readiness-green.xml
```

The original comparison test/helper files must remain available for fixture
imports. No authentic recordings or checkpoints are required for this gate.

## Frozen repair packet

Only this candidate directory was changed. The original driver and original 49
tests remain unchanged. The new 24 tests retain identical test-function AST;
only their shared fixture initialization changed as documented above.
Exact source/test identities:

| File | Bytes | SHA-256 |
|---|---:|---|
| `pair_candidate.py` | 7534 | `4a62718d822ca4d9f71f6cbe70bf4737783231acecfbcb96d3b8e6ab111ba5aa` |
| `execution_candidate.py` | 12719 | `3dfe7198da5301476e4dfbfca0252f65dbb930c8041e7336b50e4b7f75a56b14` |
| `test_pair.py` | 8336 | `c32843271741b99f9c68764691ad92ec6643ea31073c59e07b752d4be9018ffa` |
| `frozen-before-fixture-test_pair.py` | 8317 | `5a54a2199a7b76e665622a3913f10d8213811c8d41921d0bf63f1b391de7c191` |
| `frozen-original-pair_candidate.py` | 2571 | `5cd1607bb6e5164d374bd5904f2f22117770458a9a17466435ff0a45f8813cc3` |
| `frozen-original-execution_candidate.py` | 827 | `0997fa90aa0b4c15dcee51a5c1ee9a88fe6115b3e02d2571bc32dd9c950077a0` |

Original unchanged authorities under `development/arabic-comparison-driver-candidate/`:

- `driver_candidate.py`: 18863 bytes, SHA-256 `38f5dc60bee0aed03039b283116698d6abff113bb2267c04f424670f29aace53`.
- `test_comparison_driver.py`: 16989 bytes, SHA-256 `69c485fc64e9e1d3a827c20bf6075d74e2810d3244b5177b5006f875eca20265`.
- `test_reference_batch.py`: 12780 bytes, SHA-256 `4641685732f32a304f5351985b4d572ebd3eb6338883ca59fd197075eb83f282`.

After fresh GREEN and independent review, the only authentic CLI is:

```text
.venv/bin/python -B development/arabic-pair-readiness-candidate/pair_candidate.py --run
```

It requires the actual project `run_guarded_check.py` ancestor, checks that
ancestor's original process identity and code bytes, and enforces the existing
3072 MiB process-tree boundary / 256 MiB available-memory floor. Launch requires
1536 MiB available headroom. The outer guard must retain its 600-second whole-run
cap, including CLI startup; the internal shared deadline starts before code and
helper preflight. There is no source, backend, timeout, memory, prompt, gate or
policy override. Reference and model assets must already be installed and
verified; this program never acquires them. No actual paired outcome is claimed
by this implementation or the synthetic connected tests.
