# Earned connected verifier wiring

Status: **implementation frozen; unchanged 26-case cloud GREEN pending**.
Actual RED: 26 collected, 10 intended failures, 16 controls passing, zero
errors/skips, 101.066 seconds. Guard
`6d38a14e00ef446a848037e5cd55930c` returned pytest exit 1; outer elapsed
101.678655 seconds, peak 52.2578125 MiB. Evidence:
`.runtime/cloud-reports/spleeter-connected-verifier-red.xml` and matching guard
JSON. RED confirmed missing child context, per-stage schema reconstruction,
ignored parent contexts and unobserved verifier-source mutations.

## Changed files only

| File | Bytes | SHA-256 |
|---|---:|---|
| `jobs.py` | 29522 | `021dbc9e818da17233cb88a6ea4dc7b4d0f1e15a97be79fe0df8ded3aa2d9e44` |
| `runtime/isolated_backend.py` | 17245 | `25a1033f34fba1ade3ed14fd80987100467c425d50b965bbdf562f5b2c81e1be` |
| `runtime/isolated_entry.py` | 5950 | `aef51eb19ab657608836e4191741d51e701a42681f8887fccb4b85fcf8d82c90` |
| `runtime/isolated_worker.py` | 29434 | `8e12e3dad4c1d171cdf7b2c258d5af233470aed4fca3dc1faa2221e1c860ddf4` |

The RED supervisor scaffold is retained as `frozen-red-jobs.py`, exactly 29102
bytes/SHA `a8340188379b505e67dc0209e0e4f2e884e0bb589f9fa4cde014dd6152189ccc`.
All seven `frozen-original/` files remain identical to their original sources.
The d50 runtime, edbe external helper, 5829 dispatcher and earned 964154 verifier
are unchanged. The original 41 tests and the connected 26 tests are unchanged;
the latter remain 15888 bytes/SHA
`6feeab977ddb39af61fb7758ff15e081a75e5eabf803142aca59500d08a615a5`.

## Explicit handoff

The child entry creates one genuine verifier baseline using the original
contract and passes that same object through worker, backend and a derived
installed-only provider. The provider retains the exact four-stem name guard
and inherits the unconditional download refusal. Existing backend/worker
checkpoints now use original-byte repeats. Numerical CPU/interpreter/version,
readonly-array, full-source geometry, gain and FLOAT publication rules remain.

`isolated_backend.bind_verifier` verifies the concrete class originates from the
exact pinned verifier source, its constructor/repeat share that source namespace,
its original schema/external modules retain the exact d50/edbe bytes, and its
original selection buffer matches the caller. It captures method identities,
private authority buffers and original contract object, checking them before and
after each repeat. Class-name markers, arbitrary callbacks, foreign selections
and already rebased contexts are rejected. This is a trusted in-process handoff;
file hashes do not attest every loaded Python instruction.

The parent optional private handoff reuses that context at the two preflight
checks, `verify_authorities` and publication validation. Without a supplied
context it retains the original helper directory, original full audits and
original publication validator. The single existing `Popen`, caller start,
resource observations, cleanup, raw/decorated result identities and final pure
deadline remain. Contexts never enter request JSON or cross to the child.

To preserve d50 byte identity, the worker exposes a small adapted copy of
`validate_publication`. AST comparison confirmed its entire original executable
body remains identical after removing only `contract.` qualifications and
replacing the two bound verifier calls with their original names. Only the
signature/docstring and those declared adaptations differ. All source/geometry/
scanner/JSON/dependency/closure predicates and their order remain.

## Limits and next actual gate

This change deliberately removes **no full-byte checkpoint**. Apparent adjacent
audits still retain the read-observer protection exercised by the frozen test.
It earns connected context reuse without claiming 600-second PJS viability or
granting broader coalescing. No genuine v3 prefix/seal, model run, performance
measurement, default production promotion or musical accuracy claim follows.

Only AST parsing/compilation without execution, byte hashes and original/AST
comparisons ran locally. The parent owns the unchanged cloud GREEN command:

```text
.venv/bin/python scripts/run_guarded_check.py -- .venv/bin/python -B -m pytest -q development/spleeter-performance-integration-candidate/test_connected_verifier.py --junitxml=.runtime/cloud-reports/spleeter-connected-verifier-green.xml
```

Retain the original RED source/test identities separately. Independent source
review and actual GREEN precede any further integration/count optimization.
