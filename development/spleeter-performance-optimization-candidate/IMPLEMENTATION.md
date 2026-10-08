# Descriptor reader implementation release

Status: **implemented after actual RED; unchanged 33-case GREEN pending**.
No model, original/runtime-prefix edit, integration promotion or authentic
performance measurement has been performed with this new implementation.

## Actual earned failure

Parent inspected the actual XML: 33 collected, **8 failures / 25 controls**, zero
errors or skips, 2.834 seconds. Guard
`c8ca37475dfd49e699edfbf2172c7259` exited 1 after 3.8171655 seconds with
49.441 MiB sampled tree RSS. Local retained evidence:
`.runtime/cloud-reports/spleeter-descriptor-verifier-red.xml` and its guard.

Every expected failure reproduced: 23 original file-reader calls / 46 original
whole-path calls on one tiny repeat; no descriptor-relative no-follow reads;
no retained directory handles; transient leaf and ancestor aliases opened;
directory-open, file-open and descriptor-read injected errors did not run.
The unfixed 964154 source and all 33 test bytes remain unchanged in their frozen
locations. The README and RED-FREEZE describe that historical pre-repair packet.

## Small source change

The constructor's entire AST remains identical to the genuine-baseline 964154
implementation. Original d50/edbe helper pins, the concrete class, public methods,
three private slots and canonical immutable buffers remain the same. The repeat
retains the same original physical snapshots, complete model/runtime membership
checks and final caller/private/code authority checks.

Only its per-row `_hash_original` loop is replaced by a private descriptor reader:

- Open physical directories from `/` relative to original verified ancestors.
  `O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC` plus original device/inode checks bind
  those handles. Keep at most 16 in a per-audit LRU; no descriptors or file bytes
  survive the audit. Eviction closes only owned handles.
- Open each leaf relative to its immediate parent's descriptor with no-follow,
  close-on-exec and nonblocking flags. `fstat` and relative no-follow `stat` check
  the original regular-file device/inode/size/mtime/ctime before and after reads.
  Opened ancestors retain original device/inode identities.
- Hash all bytes with the original SHA-256 and exact size. Each read requests at
  most 1 MiB; an extra bounded byte detects growth past the original size. Empty
  members still get a genuine EOF read and empty-file SHA validation.
- Close every owned handle after the audit, including failure paths. Preserve a
  primary read/open failure if cleanup also reports a problem, attaching cleanup
  diagnostics. A close error never becomes a successful audit. Linux descriptor
  semantics are required; unsupported primitives have no fallback route.

There is no checkpoint removal, callback coalescing, global patch, new context
per stage, file-content cache, substitute timestamp proof or numerical import.
The class continues to expose only the existing three slots. Descriptor state
is local to one repeat, so trusted parent/independent child context ownership
does not change.

## Compatibility and proof limits

The original 41 and connected 26 tests remain byte-identical and continue to
describe their original released source. Some intentionally observe original
`contract._file` calls. They cannot establish this new reader's byte proof just
by passing unchanged against the old modules. New 33-case observers instead
record real stream/descriptor opens and actual returned bytes. Later connected
copies must explicitly adapt that observation and the exact source pins while
preserving public outcomes, genuine audits, callback reach and cleanup checks.
Do not add fake original `_file` calls to satisfy old instrumentation.

The source-file contract does not attest loaded Python instructions or arbitrary
in-memory syscall replacement. An anchored handle prevents following a replaced
ancestor pathname. It is not a claim that every externally restored transient
path event is detectable. Original external-inventory/OS-scope limits remain.

Local checks: AST parsing, compile without execution, unchanged constructor AST,
unchanged frozen test/original identities. No tests or project imports locally.
`GREEN-FREEZE.json` lists the final source/document identities for parent copying.

## Required next measured checkpoint

Parent first runs the unchanged 33 cases under the existing serial guard:

```text
.venv/bin/python -B -m pytest development/spleeter-performance-optimization-candidate/test_descriptor_verifier.py -q --junitxml=.runtime/cloud-reports/spleeter-descriptor-verifier-green.xml
```

Only after actual GREEN and independent review should a new source-pinned,
unprofiled, no-model probe measure the genuine original discovery/baseline plus
one optimized repeat against the authentic unchanged full v2 selection. Keep
the whole 600-second / 3072-MiB limits and separate phase times. Do not infer
real speed, complete-path fit, stem quality or model readiness from tiny tests.
The original d83b unprofiled tool and its measured receipt remain untouched.
