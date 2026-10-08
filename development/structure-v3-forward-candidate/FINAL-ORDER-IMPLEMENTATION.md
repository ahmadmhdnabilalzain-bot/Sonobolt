# Final input-audit ordering repair

The original metadata admission gate passed all 36 cases, but independent review
found a separate ordering defect in the actual nested forward audit. This document
supersedes the ordering description in the preserved initial IMPLEMENTATION.md;
that document and its source freeze remain historical evidence.

## Observed gates

- Original admission GREEN: 36 passed, no failures/errors/skips, 31.361 seconds.
  Guard `04bb92997f154d7c852c432466727eb1` completed with zero exit and unchanged
  source inventory, 32.147856832 seconds and 252.2265625 MiB sampled peak RSS.
  The locally parsed XML is 7,175 bytes,
  SHA-256 `239fd7d539a23c776848660b91c80d7929707c997248833002594f7848b20041`;
  its guard receipt is 15,095 bytes,
  SHA-256 `1218443dd44cc967c359e4c1750c3471d1dcad3340a9360fad0912a668333eb5`.
- Parent-observed separate final-order RED: four expected `DID NOT RAISE`
  failures and one genuine unchanged control, 1.16 seconds. Guard
  `cd7ad1e107784beeb7496312e617e48c` failed with exit one, 2.209819253 seconds
  and approximately 52.7695 MiB sampled peak RSS. The parent verified exact
  db2 forward, ea788 admission, 78ef new tests and 55934 original tests afterward.
  These failures were reached late mutations of source, canonical audio, receipt
  and helper bytes after the genuine selected-runtime verification.

## Minimal change

`forward_candidate.py` is now 23,558 bytes,
SHA-256 `7574b9b1bdbb3bade363c1c48a60a9d9d015c95602dac06cfd405e6ef42b788e`.
The db2 source remains byte-exact in
`frozen-before-final-order-forward_candidate.py`.

The sole byte-level change moves the existing `verify_selected(selected)` call
from after the nonselected proof to the start of `audit_stem_input`. The genuine
selected file/tree verifier now runs before the final immutable expectation
comparisons and source/derivative/receipt/helper byte checks. A reached verifier
observer that changes one of those original authorities is therefore followed by
its original byte proof. The captured whole-task deadline still follows that
proof; no new observer or resource callback is appended.

The complete original primary-runtime/model audit remains in place. All four d37
non-main function ASTs remain identical. Removing only this single moved call
from the old and repaired syntax trees produces identical complete module ASTs.
The admission helper and all 41 test cases are unchanged. The new five cases
compile the exact nested function AST to supply its enclosing locals; they use
the genuine earned selection context, descriptor reads and full-byte amounts.
They do not duplicate the audit logic, invoke a model, or claim audio geometry.

## Verification and limits

Local verification was limited to byte/hash comparison, AST parsing and compilation
without target execution. No project imports, local tests, numerical work, cloud
launch, model work or Git operation was performed. Parent owns the combined gate:

```text
.venv/bin/python -B -m pytest -q --import-mode=importlib development/structure-v3-forward-candidate/test_stem_admission.py development/structure-v3-forward-candidate/test_final_input_order.py --junitxml=.runtime/cloud-reports/structure-v3-forward-41-green.xml
```

Actual combined GREEN and independent source review remain pending at this freeze.
The authentic v3-input forward has not run. Passing these checks cannot establish
chorus labels, separation quality, recording alignment or musical quality. The
11,025 Hz separation band and frontend compatibility remain explicit limitations.
Finite sequential filesystem checks do not provide an atomic filesystem snapshot
or protection from every concurrent change after the last observation. Source
hashes do not attest loaded instructions. The existing outer guard samples process
resources and observed PID/birth identities; it is not kernel containment.
