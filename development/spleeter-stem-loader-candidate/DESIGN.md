# Actual component-loader regression

The first authentic sealed-v3 bootstrap did not reach model execution. Guard
`a3030c12bc8244049da25edfa15cf2a0` reported failure. The retained traceback reaches
`load_components`, which loads the released jobs file under `_stem_only_jobs`.
Its actual `from .audio` import then raises `ImportError: attempted relative import
with no known parent package`. The unchanged 22-case bootstrap gate had replaced
the component boundary with genuine previously imported private modules, so it
did not exercise this real package-namespace entry.

This folder preserves exact 24,948-byte source SHA256
`95beaaadd351f8456f1cd2194bfd4cf11b4311ab01b996aea5a69995d2c4764b`
twice: current unfixed subject and `frozen-before-loader-repair.py`. Original
bootstrap source, original 22 tests, the 707 runner and all older helper sources
remain unchanged outside this folder. Failure metadata identities are retained in
`RED-FREEZE.json`; the original raw evidence remains under cloud reports until the
parent publishes it.

## Narrow prospective repair after actual RED

Use the package-qualified private name `djai._stem_only_jobs` for the same released
jobs source. This supplies the already installed project package context for its
existing audio/cache relative imports. Keep source paths, every before/after code
pin, helper identities, actual functions, default `djai.jobs` module and all other
entry/runner logic unchanged. No global import monkeypatch, source rewriting,
production change or model is required.

## Eight direct loader cases

- Preservation control allows exactly that one literal change inside the jobs
  assignment and requires every other module AST node unchanged.
- The real component loader must resolve the existing genuine audio/cache
  callables from the pinned private jobs source.
- Repeated private loads must leave the production jobs module untouched.
- The loaded module inventory must still match every released helper pin.
- Two damaged-source controls must reject before any component import.
- Two actual final-import observers first execute the genuine module loader,
  then alter an earlier private helper. Its original hash must reject the change
  after the observer was reached; early package import failure does not pass.

Static prediction: 8 cases, 5 intended failures and 3 preservation/hash controls.
No runtime selection, model, checkpoint, subprocess, expensive numeric work or
audio acquisition is invoked by this packet. Importing the real project audio
module imports its existing NumPy dependency; the parent runs the gate in the
already provisioned primary environment. No local target import or test was run.

```text
.venv/bin/python -B -m pytest -q --import-mode=importlib development/spleeter-stem-loader-candidate/test_actual_loader.py --junitxml=.runtime/cloud-reports/spleeter-stem-loader-red.xml
```

The original 22-case gate may run alongside this independent file, against its
unchanged prior source. After actual RED, the one-literal repair needs the new
loader GREEN and source review before another authentic launch. The previous
failure provides no separation, musical or resource-fit result.
