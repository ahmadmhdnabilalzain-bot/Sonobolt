# R6 GUI lifecycle candidate

This candidate copies four preserved files from `development/staged-r6/`. The
controller and GUI implementations were initially byte-identical to that preserved
stage. Following actual remote RED, only this candidate's implementation and
legacy test receipts have been amended. Production, the preserved stage, Git
configuration, and workflow definitions were not changed.

## Initial copy provenance (SHA-256)

| Copied file | Preserved initial SHA-256 |
| --- | --- |
| mix_controller.py | 6529994bdae66973ff4adc912ae0f68076d85d702ac8d3e6be160057f0138796 |
| mix_gui.py | bc45d8ce4c3a0226fad3e58d8890b775027aafd0c13a10772cf9e928d6d890f6 |
| test_mix_controller.py | 6a17b59ac1f3e19593696178a2ad4f3a937ce23eafb0105decafc877aa9638c0 |
| test_mix_gui.py | 81128ecbbfb124237cfb946e925f45a203ec24d6a37be79b8ff79dab281ceba7 |

The preserved stage's 58 passing checks are historical parent-provided evidence;
they are not a result from this candidate. This candidate adds 14 expected cases:

- One root PID replacement during child enumeration: retains the genuine
  remembered child, excludes the replacement's child from ownership and cleanup.
- Five mutations after the actual terminal controller write: source, customer
  request, core result, output WAV, and durable controller status. Each must
  retract complete, clear output fields, retain verified cleanup, and save a
  final failed manifest equal to the returned snapshot.
- One invocation of actual `MixWindow.close` and `tick`, using a fake root and
  real presenter: cleanup fails once, its retry remains visible and accessible,
  retry succeeds, and closing then completes without changing the failed outcome.
- Seven invalid cleanup receipts: absent field, null, integer zero, integer one,
  string, list, and object. None may enable output controls or pass the output
  verification gate. Only literal Boolean true is completion evidence.

The initial RED retained the original fake receipt behavior. The fix adds literal
Boolean true to four old fake terminal receipt locations (cancelled, parametrized
noncomplete result, unresolved-instruction status description, and completed poll).
The 14 new regression cases are unchanged.

Initial RED test freeze identities: `test_mix_controller.py`
`450576e2d7b19b92d28ed8a736c98dcb505b9e78da7a1c098837d37ba452a5d2`;
`test_mix_gui.py`
`491778028fdfdedaf7b77f1cca226c01b50963f3cb29d5e92745f8d7aeda95ff`.

Post-fix candidate freeze identities:

| File | SHA-256 |
| --- | --- |
| mix_controller.py | f82f8e9e6bb4ddcc12bb659537e34e6971e53f4ac466ee9dd52e47a7ef833998 |
| mix_gui.py | d084e8f1e84ea1ef9e397148cb63aeb3a4fe30516453b158e623487059e5c3d8 |
| test_mix_controller.py | 450576e2d7b19b92d28ed8a736c98dcb505b9e78da7a1c098837d37ba452a5d2 |
| test_mix_gui.py | daa4dece62afd9314f3ec00c93db99a4e739a2f1f85eb8a9f82365924d6cea72 |

## Actual RED and implemented candidate fixes

Parent reports the hash-verified Codespace RED receipt
`.runtime/cloud-verification/gui-lifecycle-red.xml`: 72 cases, 58 passed,
14 expected new cases failed, zero errors, 2.46 seconds. This establishes the
observed regressions against the unchanged initial candidate, not fixed success.

Parent reports the first fixed remote gate: 72 cases, 71 passed, one failed,
zero errors, 2.34 seconds. The remaining close/retry case passed its visible-window
and busy-state assertions, then failed its actionable-text assertion: "retries"
does not contain the literal substring "retry". The candidate text now says
"Use Cancel to retry cleanup." No test assertions were changed. The final remote
gate passed all 72 cases in 2.29 seconds with zero errors, preserved in
`.runtime/cloud-verification/gui-lifecycle-green-final.xml`. The exact candidate
implementations have subsequently been copied into production by the parent;
fresh production/native execution remains required.

- Discovery buffers children and rechecks the original root birth/running state
  before adopting new identities. Previously remembered genuine children survive
  a failed discovery pass.
- Completion retains exact request/core/stdout/output file hashes. Its actual
  terminal writer receives a detached expected receipt; the UI snapshot remains
  nonterminal until source, implementation archives, runtimes, bound artifacts,
  and the terminal controller JSON are checked. Mismatch retracts success in the
  durable controller record and clears output fields. Process/memory callbacks
  occur before the last identity pass; a final cancellation/deadline-only check
  prevents that pass from overrunning the time budget without noticing.
- Closing requests cancellation while keeping the window visible until verified
  cleanup, so Cancel remains accessible if the first cleanup attempt fails.
- Terminal unknown/non-Boolean cleanup states keep the presenter busy and outputs
  disabled; output verification accepts only literal Boolean true.

## Verification and limits

All four Python files passed standard-library `ast.parse` syntax checks. No
project modules were imported by that check. No tests, Tk window, decoders,
workers, inference, or audio generation were launched locally. Candidate GREEN
was executed remotely as recorded above; these substituted boundaries do not
establish native customer-flow completion.

The controller tests retain existing small NumPy/soundfile identity fixtures,
fake Popen/psutil, and real JSON/hash publication boundaries. They do not run
decoders or child jobs. The window test invokes the actual window methods without
constructing widgets or creating a Tk interpreter; it proves close/retry control
flow when executed, not visual usability. These cases do not prove whole-tree
process containment, native visible GUI behavior, or musical quality.

A durable complete candidate necessarily exists briefly while its post-write
audit runs; the GUI does not receive complete until that audit finishes. A failed
audit retracts the controller receipt and disables publication/export actions.
Child-owned artifacts and manifests remain forensic records; controller failure
does not rewrite them or claim every child-owned file has been deleted. Sampled
PID/birth ownership remains limited to observed descendants, not kernel-enforced
whole-tree containment. Byte/hash checks are bounded observations, not atomic
snapshots against arbitrary independent concurrent mutation forever afterward.
