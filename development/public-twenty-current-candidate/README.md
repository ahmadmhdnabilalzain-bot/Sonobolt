# One current public-CLI twenty-source verification

**Prepared source only; not admitted for execution yet.** Root must finish the two intended production changes, bind the fresh current 113-source tree, complete independent review and explicitly admit the serial cloud run. No recording has been read, copied, regenerated or tested while preparing this packet.

## Fixed case

- Exactly the twenty existing owned recordings under `benchmarks/autonomous-mix/evaluation-f6019b9121944f5c9b3b780a6cd495d1/sources` in the original `synthetic-01.wav` through `synthetic-20.wav` order.
- Original expected SHA-256 values come from the exact `ORIGINAL-PROTOCOL.json` copy: 37,015 bytes, SHA-256 `465f4fc194d1768858db06b9158ef477cde1fae13c223fad212c8e3f2b178721`.
- Each original recording is 224,000 frames, 16 kHz, stereo FLOAT (14 seconds). The diagnostic verifies the fixed hashes and actual header geometry when root later runs it in the cloud. Those local files have not been opened during preparation.
- Exactly **one** `20-source` case, requesting **120.456 seconds / 5,312,110 frames**. The original 2-source and 3-source cases are excluded from this run. Original order preserves the known carrier association `220 + 32 * source_index` Hz.
- Missing, aliased, differently hashed or differently shaped recordings fail admission. There is no regeneration, replacement source search, model acquisition or network path.

## Small source adaptation

`frozen-original-verify_autonomous_mix.py.txt` preserves current `scripts/verify_autonomous_mix.py` exactly: 28,572 bytes, SHA-256 `7359bf5078aab815a89871d4a8b76d68bee6d30536b183eb16afcd400e308ac9`.

Only `main` changes in `verify_public_twenty.py`:

1. Replace synthetic media generation with admission of the fixed existing originals through their pinned historical protocol, exact ordered case, source SHA-256 and header checks.
2. Require the newly observed source-hash map to equal that original authority before publishing the new execution protocol.
3. Select the single original twenty-source case and record the historical source-protocol association.
4. Retain that historical protocol's original byte identity alongside case artifacts, so the unchanged final artifact checks also recheck it after cleanup and publication.

All **eight non-main function ASTs** are unchanged, including `worker`, `automatic_execution_evidence`, process observation/cleanup, finite bounded receipt reads and artifact verification. Main's `verify_frozen` and `verify_deadline` nested function ASTs are also unchanged. The public CLI command, controller/launch/shared-context checks, source/report/dependency closure, exact output geometry, real carrier measurements, headroom checks, observed PID/birth cleanup, worker and experiment deadlines, and terminal publication checks remain the original implementation. No assertion was weakened and no policy or resource limit was raised.

`ORIGINAL-PROTOCOL.json` also contains historical code hashes. They are preserved as provenance and **do not admit the current implementation**. A fresh current source freeze is intentionally absent from this preparation epoch. The original `inventory()` will capture/archive the actual current driver and production files at execution, in addition to root's required prelaunch source admission and postflight checks.

## Root-owned execution recipe, after admission

1. Freeze and verify the final current production source tree and this packet; confirm the twenty original recordings are still present in the expected cloud workspace. Do not copy user audio or create a replacement environment.
2. Run this **one** command in the existing serial slot under the unchanged sampled outer guard:

```text
.venv/bin/python -B scripts/run_guarded_check.py --minimum-launch-mib 256 -- .venv/bin/python -B development/public-twenty-current-candidate/verify_public_twenty.py
```

3. Retain the exact outer guard, new protocol, experiment result, worker results/log and real public-controller receipts. Recheck the admitted source inventory and packet after the run. A failure or unsupported result is preserved; it is not replaced by another source set or a relaxed check.

The existing diagnostic still independently requires 1,536 MiB launch headroom. Its 600-second / 3,072 MiB / 256 MiB-floor policy, public-controller limits and cleanup logic are unchanged. The outer guard charges the entire launched diagnostic, including its source admission work. Monitoring is sampled process-tree/PID-birth observation, not kernel containment.

This gate establishes the exercised current public-CLI technical execution and actual contribution of known synthetic sources if it passes. It is not an aggregate 2/3/20 result, expert DJ acceptance, authentic music-quality evaluation, beat accuracy, or full optional-model qualification. No run or success is claimed by this preparation packet.
