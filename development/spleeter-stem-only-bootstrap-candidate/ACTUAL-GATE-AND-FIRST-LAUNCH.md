# Actual bootstrap gate and first authentic launch

Source remains 24,948 bytes, SHA256
`95beaaadd351f8456f1cd2194bfd4cf11b4311ab01b996aea5a69995d2c4764b`.
The 22-case test remains 10,302 bytes, SHA256
`f183f322e6448e585ad87e112e931ab7be8785f50e6dc887f21574dbe40685d5`.
All ten original runner non-main function ASTs were preserved. Independent static
review found no scoped blocker in the earned bootstrap boundaries.

## Actual unchanged test gate

The parent executed the test packet and its retained XML was independently read:

- 22 passed, 0 failures/errors/skips; pytest elapsed 10.146 seconds.
- Guard `b0de89dd2f9f4c86bdf4680e4bc7e013`: complete, exit 0, source unchanged.
- Guard elapsed 11.051487953 seconds; sampled tree peak 57.8671875 MiB;
  minimum sampled available memory 14554.39453125 MiB.
- XML: 4,586 bytes, SHA256
  `0ea839f4fe80b65c416f30f386295d83ecadb795505259d8a97c87a7514398af`.
- Guard JSON: 15,110 bytes, SHA256
  `2f5617e270bd55008cb0743a11adc9016807e0bf7a05158d792b654b979c34ca`.

These cases used genuine previously imported private components through a replaced
component-loader boundary. They did not establish the actual loader's package
namespace or authentic model execution.

## First authentic fixed launch: failed at real component import

The genuine `--run` launch under guard
`a3030c12bc8244049da25edfa15cf2a0` failed with exit 1 after 0.603148921 seconds.
The retained traceback reaches `load_components`, then released `jobs.py` line 17:

```text
from .audio import ROOT, probe, _hidden
ImportError: attempted relative import with no known parent package
```

The loader named that package-dependent file `_stem_only_jobs`. The source bytes
were correct, but the top-level name did not provide the existing `djai` package
context. This was a genuine integration defect outside the earlier fixture's
loader boundary. The launch supplied no stem, separation-quality or resource-fit
result and does not establish authentic supervised v3 inference.

- Failed guard JSON: 14,857 bytes, SHA256
  `f02854c3b083cd01221c685855404f0e1d294f63adb6b4391f17f46887c7a895`.
- Stderr: 1,517 bytes, SHA256
  `4a665ee687dc53514744b18adb168588a97e6141386771292f7fbaaa9276fc34`.
- Original raw receipts: `.runtime/cloud-reports/spleeter-stem-bootstrap-first-*`.

The fix is deliberately separate in `development/spleeter-stem-loader-candidate`.
That folder starts from an exact source copy and adds tests of the real component
loader before permitting the single package-name correction. This original source,
test, RED and pre-GREEN freeze records remain unchanged as historical evidence.
