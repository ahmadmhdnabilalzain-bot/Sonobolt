# Connected verifier integration RED packet

Status: **frozen connected unfixed candidate; actual parent cloud RED pending**.
This is a fixture-wiring gate. There is no authentic v3 environment or seal yet.
Production, original runtime packets and the original 41 verifier tests remain
unchanged. The longer design records motivation; this file is the run contract.

## Candidate and intended defects

`runtime/` contains byte-identical copies of the original d50/edbe contract and
the actual released worker/backend/entry/main, plus the unchanged earned 964154
verifier. The entry does not create or propagate the new verifier yet. Its real
pipeline still performs the old full schema reconstruction at each checkpoint.

`jobs.py` contains the actual production supervisor, followed by a deliberately
unfixed wrapper accepting `_verifier` but forwarding to the original route
without using it. This avoids missing-argument errors masking the intended
integration failure. `frozen-original/` retains the untouched original sources.
The wrapper retains one genuine existing supervisor; no fake launcher lifecycle
or empty file validator replaces it.

The proposed private handoff is an in-memory `FrozenSelectionVerifier` created by
the trusted coordinator. It must remain outside JSON/request/receipt fields. The
child constructs an independent genuine baseline and passes that same object to
its worker/backend/provider. Parent default behavior stays unchanged.

## Test boundary and expected causal RED

`test_connected_verifier.py` reuses the genuine original tiny installation,
backend and supervisor fixture builders. It adds declared tiny external assets,
copies implementation files privately and exercises the real entry, worker,
backend, full WAV/JSON checks and parent publication/cleanup code. The numerical
module loader and the process/resource boundary are explicitly simulated. In the
parent tests, the fake `Popen` invokes the real copied child entry/worker/backend
with those numerical fakes; it does not merely manufacture output JSON.

`sys.setprofile` observes real schema calls, verifier construction, repeat calls
and original file reads. It does not replace the audits. Callback/file-read
observers call the original function before deliberately modifying a private
fixture. No model, NumPy, SciPy, TensorFlow or real subprocess is required.

Static case count: **26**, pending actual collection. Expected unfixed behavior:
**10 failures / 16 controls passing**, subject to actual execution:

- Four child context/repeat/provider assertions fail because the copied pipeline
  does not use the earned verifier.
- Child numerical and parent terminal callbacks that change the unused verifier
  source can escape the original route (two failures).
- One real parent/child orchestration assertion exposes repeated reconstruction
  and missing independent child context.
- Three private context rejection cases expose the ignored parent handoff.
- Existing model/runtime/external byte/tree corruption, real waveform outputs,
  adjacent-read observer protection, default one-process supervision and
  context-free request serialization are controls expected to remain valid.

The adjacent-read test preserves a concrete protection: a module-file observer
can add an unknown model member after a previous full audit. Any future check
coalescing must retain a final original-byte/tree check after that observer and
before model execution. This gate does not authorize broader checkpoint removal
across numerical, provider, writer, scanner or terminal callbacks.

## Parent-owned guarded command

Request the serialized slot; do not run locally:

```text
.venv/bin/python scripts/run_guarded_check.py -- .venv/bin/python -B -m pytest -q development/spleeter-performance-integration-candidate/test_connected_verifier.py --junitxml=.runtime/cloud-reports/spleeter-connected-verifier-red.xml
```

Copy the new folder's source/tests/frozen originals and this README, preserving
paths. Tests import existing original fixture files from the repository; those
must be the same published originals, not a locally rewritten fixture. Bind this
development packet's source hashes outside the production-only guard source
inventory before launching. Inspect the actual XML and distinguish setup errors
from the intended behavioral failures before any implementation is authorized.

Local checks are limited to AST parsing/compilation without importing or
executing these files, plus source hashes and exact-copy comparisons. No test,
model, package, environment, cloud or Git operation is included in this release.
