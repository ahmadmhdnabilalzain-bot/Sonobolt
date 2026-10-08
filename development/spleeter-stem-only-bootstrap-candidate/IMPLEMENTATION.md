# Earned sealed-v3 bootstrap implementation

The parent observed 22 tests: 20 intended failures, 2 preservation controls,
0 errors/skips, 3.802 seconds. Guard `9238921150d1481caf59b6a2cd94c45a`
reported exit 1, 4.820525892 seconds and 59.31640625 MiB sampled tree peak.
The local retained XML was independently read as data. This implementation is
released for the same unchanged test gate; no actual GREEN or v3 inference is
claimed here.

## Narrow source change

Only this folder's new bootstrap copy changes. The exact original 17,709-byte
runner and all 10 original non-main function ASTs remain unchanged. The 22-case
test file retains SHA256
`f183f322e6448e585ad87e112e931ab7be8785f50e6dc887f21574dbe40685d5`.
The original RED source and design are archived as `frozen-before-bootstrap-repair.py`
and `frozen-before-bootstrap-repair-DESIGN.md`.

- Require exact `--run`, Linux, bytecode disabled and the fixed primary prefix.
- Capture one original monotonic start before authority reads or guard discovery.
  All work uses its unchanged 600-second deadline and 3072/256 MiB limits.
- Bind the actual earned 8bfb v3 manifest, seven fixed original receipt identities,
  entry source, project guard source, and complete primary `.py` membership and
  bytes before the process/resource observers can run. Private serialized original
  expectations remain separate from mutable module dictionaries.
- Discover the fixed project guard in the actual ancestor chain using bounded
  `/proc` observations. Preserve its PID, parent and birth ticks; reject reuse.
- Recheck the original bootstrap authority after guard discovery, before loading
  components. Every runner guard callback samples resources, then checks original
  guard/code/receipt/configuration authority before returning to the runner.
- The unchanged runner calls that callback after stdout flush and follows it with
  its full original selected-asset/source/derivative checks. Main adds only a pure
  original-deadline check and return 0 after the runner returns. It does not add a
  post-proof resource or writer observer.

No production path, v2 runtime, v3 installed prefix, helper packet, model, source
recording, original 27-case runner, or original tests changed. No route, policy,
model band, source geometry, output gain, or deadline is relaxed.

## Verification and limits

Local checks were only standard-library AST parsing, compile-without-execution,
source hashes and retained XML parsing. No project/target import, pytest, model,
cloud process, package install or Git operation was run locally.

The project guard samples resources around every 0.2 seconds. On failure it
attempts cleanup of currently observed PID/birth identities. Neither that guard
nor this entry establishes kernel/cgroup/Job Object containment or guarantees
retention of escaped descendants. The worker's existing owned-process supervision
is unchanged. Guard policy and this development source must be bound by the parent
before an actual launch; the entry proves the discovered original file identities,
not immutable loaded instructions. The primary `.py` inventory is project source,
not a claim to enumerate every dependency of the primary interpreter or the OS.

An actual diagnostic is accepted only if its final process exit and the outer
guard succeed; a prior stdout success line alone is insufficient. Authentic v3
inference, separation accuracy and musical usefulness remain separate gates.

## Parent commands

Under the existing serial 600-second / 3072 MiB sampled guard:

```text
.venv/bin/python -B -m pytest -q --import-mode=importlib development/spleeter-stem-only-bootstrap-candidate/test_bootstrap_candidate.py --junitxml=.runtime/cloud-reports/spleeter-stem-bootstrap-green.xml
```

Only after actual GREEN and source review, the fixed genuine command is:

```text
.venv/bin/python -B development/spleeter-stem-only-bootstrap-candidate/bootstrap_candidate.py --run
```
