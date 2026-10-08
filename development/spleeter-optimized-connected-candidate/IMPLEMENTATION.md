# Optimized connected pin/literal repair

Status: **implemented after actual RED; unchanged 29-case GREEN pending**.
Architecture must not treat the new backend as an accepted clone release until
the parent confirms actual GREEN. Existing production and runtime prefixes stay
unchanged. All old and adapted tests, metadata verifier and original copies stay
byte-identical.

## Actual earned failure

Parent inspected 29 RED cases: **23 failed / 6 passed**, zero errors or skips,
5.230 seconds. Guard `22fa79593cfb4002ae929834cf10c67b` exited 1 after
6.026271 seconds, 60.6796875 MiB sampled tree RSS. Ordinary public execution and
child handoff rejected the old verifier byte-count inventory as intended.
The source-only fixture did not fail collection or setup. Original26 function
assertions stayed unchanged; callback tests did not obtain credit from an early
pin refusal. Separate real byte-observer and original-route controls passed.

## Exactly two new-copy changes

1. `runtime/isolated_backend.py`: `_VERIFIER_PIN` now binds the actually reviewed
   and measured metadata source, exactly 15,507 bytes / SHA-256
   `0b365a3e800d87535e3296f31c01403ac9da4f6459b0f32ba3d9ca5b8ab7e3a3`.
2. `jobs.py`: supplied-context helper directory now points to this packet's
   `development/spleeter-optimized-connected-candidate/runtime`.

No other executable AST changes occur in these files. Entry, worker, original
runtime contract, external helper, dispatcher and metadata verifier are exact
copies of their previously released sources. The default no-context route,
one existing supervised launch, caller deadline/memory, cleanup, source/model/
runtime checks, independent child baseline, parent context, byte checkpoints,
provider restoration, gain and output-publication predicates stay unchanged.

All original26 test-function ASTs remain exact. The adapted file131921 and extra
observer controls8feff are unchanged from actual RED. No real model, supervisor
subprocess, clone, package installation or numerical import ran locally. Local
checks were hashes, AST comparison and compile without execution.

## Next parent gate and release boundary

Under the existing serial 600-second / 3072-MiB guard:

```text
.venv/bin/python -B -m pytest -q --import-mode=importlib development/spleeter-optimized-connected-candidate/test_connected_verifier.py development/spleeter-optimized-connected-candidate/test_observer_controls.py --junitxml=.runtime/cloud-reports/spleeter-optimized-connected-green.xml
```

`GREEN-FREEZE.json` records the new source identities but marks the backend
release as **pending actual GREEN**. Only then can the architecture-owned new
clone packet bind that exact backend row plus metadata0b365. The fresh runtime
seal, actual direct model cost and complete guarded PJS route remain separate
gates. This candidate does not prove full inference fit or separation quality.
