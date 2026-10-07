# Source-bound technique promotion candidate

7 October 2026. This document records promotion of the reviewed, guarded staged technique executor into production module locations. It does not establish completed automatic technique selection, chorus protection, expert turntablism, musical quality, or the full R4/R7 product gates.

## Evidence and verification boundary

The coordinating task reported the actual remote staged gate: **49 passed, zero skipped, 4.41 seconds**, with `DJAI_STAGE_TECHNIQUES_REAL=1`. Guard receipt `guarded-a5e0fd00f7ed456aae6c9d7b4c5ee874` records 4.838 seconds elapsed, 162.895 MiB sampled peak process-tree RSS and approximately 13,372 MiB minimum available memory. The production source was unchanged during that staged execution. The preserved stage files and their historical RED/GREEN documents have not been edited by this promotion.

Fresh production runtime execution is **pending the coordinating task's remote gate**. Local checks performed here were only standard-library source comparison, AST syntax parsing, test-name preservation and SHA-256 calculation. No local test/render/model execution, dependency/model download, Git operation, paid API or audio transfer was performed.

## Changed files and compatibility

- `src/djai/scheduled_render.py`: staged executor promoted with its normal production control-module import. The public `render_scheduled_plan(plan, output_root)` signature is unchanged. V1 remains bass exchange and rejects effect controls; v2 executes source-bound cut/echo/scratch automation and its complete tails. Final raw/source/output/implementation publication identity rechecks are included.
- `src/djai/technique_controls.py`: new normal production module; its effects import resolves to `djai.effects`.
- `src/djai/candidate_proposals.py`: new normal production module; its controls import resolves to `djai.technique_controls`. It produces bounded technical alternatives; it does not automatically promote or artistically rank them.
- `tests/test_technique_automation.py`: adapted preserved tests import the normal production renderer and controls. All original staged test names are retained. The two integer, unit-speed scratch checks use direct expected source-sample selection and fader gains rather than invoking the resampler under test as their output oracle.
- `tests/test_candidate_proposals.py`: adapted preserved tests import the normal production proposal/control modules. All staged test names and source-evidence assertions are retained.
- `development/TECHNIQUE-PROMOTION.md`: this promotion and integration record.

`src/djai/effects.py` is already byte-for-byte identical to the verified staged effects file. It was retained unchanged, including every existing function. Existing `tests/test_effects.py`, `tests/test_scheduled_render.py`, finite-scratch tests, and true-peak publication tests were not modified. No job/controller/planner/CLI files were edited by this assignment.

The private renderer `_validate_plan` now returns five values: target, normalized tracks, normalized transitions, master fades, normalized effect controls. Repository search found no pre-promotion external callers of this private function. `_render_unscaled` adds an optional `sidecars=()` parameter; the executor retains the original positional call when there are no sidecars, preserving existing test seams. Effects function signatures and logic are unchanged.

For the three production modules, source comparison confirms that executable logic matches the preserved stage exactly after only these import substitutions: `.technique_controls_staged` to `.technique_controls`, and `.technique_effects_staged` to `.effects`. Production line endings are normalized to LF. Normal package imports must not depend on any `_staged` module loader.

## Required production request/job/controller seam

The job and controller owners must connect the following checks before deliberately routing a customer request into v2:

1. Use a shared explicit schema allowlist containing `scheduled-performance-plan-v1` and `scheduled-performance-plan-v2`; reject every unknown schema. V1 must not accept or silently discard v2 controls.
2. Compare canonical request, persisted planning, chosen plan and render identities. Hash the **entire** chosen plan with UTF-8 JSON, sorted keys, compact separators, `ensure_ascii=False`, and `allow_nan=False`. Every cut/effect/source/gain/tail/schema change participates. Legitimate candidate augmentation recomputes the chosen digest and preserves the baseline digest in selection provenance.
3. Validate baseline geometry and source binding before calling `technique_controls.validate_controls(plan, normalized_tracks, target)`. That pure control function expects validated track geometry; it is not a standalone source decoder or complete plan validator. Renderer `_validate_plan` supplies that combination, including actual source-header/hash checks.
4. Require the render's `transitions` to equal the normalized transition list. Require `effect_execution_policy == technique_controls.POLICY` for the promoted renderer. Normalize expected controls with the same shared validator and compare them, in order, to every render `effect_automation` entry after removing only its additional `prepared_return_sha256` field. Require each prepared return digest to be a valid SHA-256. Missing, extra, altered, duplicated or unexecuted controls must fail. V1 normalizes to no effect controls and must return an empty effect list.
5. The normalized execution record includes exact prepared/original source windows, derived scratch source-position knots, wet and dry gains, full output end, and return length. Controls identify an existing outgoing participant and its exact original SHA; they must not introduce a recording or remove a required upload.
6. Preserve exact final frames/rate/stereo, single whole-set attenuation, measured true-peak policy, every uploaded recording identity, saved request/planning equality, implementation inventory and completion-callback mutation checks. Controller source inventories must include the newly installed normal production modules.
7. Failed or unresolved mandatory instructions remain failures/unsupported outcomes in either schema. A candidate passing control validation must not bypass chorus, word/note coverage, source identity or selection-quality requirements.

Echo return tails must fit the global target before the next transition. Scratch and its dry duck must fit their participating overlap. The executor permits at most two dry decks and one nonoverlapping return from the participating outgoing recording; stream count and musical recording count are distinct. Candidate stem/pulse thresholds remain uncalibrated trial thresholds, and missing evidence does not become a favorable score.

The regular-pulse planner remains v1 until a deliberate selection policy emits v2. This promotion prepares execution and proposal capabilities; it does not claim that the customer path already chooses techniques autonomously.

## Remote verification command

In the existing guarded remote execution slot, enable the **production** opt-in variable (the preserved stage variable is unchanged):

```bash
DJAI_TECHNIQUES_REAL=1 .venv/bin/python -m pytest -q \
  tests/test_technique_automation.py tests/test_candidate_proposals.py \
  tests/test_scheduled_render.py tests/test_effects.py tests/test_true_peak_publication.py
```

Also include the existing finite-scratch tests and the coordinator's new v2 job/controller regression files in the affected production gate. The three explicit real cases exercise actual FFmpeg preparation and the EBU scanner for echo impulse/tail retention, complementary stereo cuts and source-bound dry-ducked scratch controls. Without the production opt-in variable, those three tests skip visibly; skips are not passes. The parent must inspect the new receipt and combined result before calling production verified.

## Exact identities at candidate handoff

| File | SHA-256 |
|---|---|
| `development/staged-techniques/scheduled_render.py` | `9eb39677bfb17b3e8c0c639b0cd58580d1342d734dad8f951b2edba863d42aa9` |
| `development/staged-techniques/technique_controls.py` | `79ded019d1206eb3091e4eb4efe3c3d6156531bbf61fe4a51b02a4e8dfeea0ac` |
| `development/staged-techniques/candidate_proposals.py` | `92bd5ca2a57a45bd07a55da2c8e0db0c9ded08d5db4c5d3d012e04467553a7b0` |
| `development/staged-techniques/effects.py` | `7dd9b37d07fff565d007a93419abc614ee5d97a4f7412a30eb65057879655623` |
| `development/staged-techniques/test_technique_automation.py` | `5b164a13976a911df8b1aaf4910858b4ac28a7b7092bdbdc307238ff790d7ee3` |
| `development/staged-techniques/test_candidate_proposals.py` | `6a26577baaddc046336f7723ab008267956cdc15caf6fbc972c3993292b23f89` |
| `src/djai/scheduled_render.py` | `723019c900fa111532b5bd82c80d57656ad86cb48d5484f3b1196d23d95e1c8d` |
| `src/djai/technique_controls.py` | `a065d88b13a57ce1d367f451798785ae42ebf40b168260248edd5d88da2470d1` |
| `src/djai/candidate_proposals.py` | `dd86e2ebe16cec9fdb8ea00855a49a7db7053b12ff118fe92b954a8bae56c333` |
| `src/djai/effects.py` | `7dd9b37d07fff565d007a93419abc614ee5d97a4f7412a30eb65057879655623` |
| `tests/test_technique_automation.py` | `ce7199b911801673118745b423bcb5c4f925327246e71c10d2a3aaaf49636c2b` |
| `tests/test_candidate_proposals.py` | `f12096d904d92ead84d6d3c5b7bf446b276908f85285ec90dbb79acb2ee926e6` |
| `tests/test_scheduled_render.py` (unchanged) | `ef8a37b0c281d8a6a77f9963b703f1263766dd5498cde064e26a4d781d5c3a4e` |
| `tests/test_effects.py` (unchanged) | `9248878afb0cd4437a1dde2ecc426b0154c49214dcfa7e82f899f10cb4930c04` |

These are source identities, not independent acoustic-quality measurements. Later changes require fresh identities and corresponding verification.

## Subsequent production gate and shared-contract RED preparation

The coordinating task subsequently reported the actual production gate: **107 passed in 13.61 seconds, no skips**, comprising 38 automatic-analysis, 49 technique and 20 scheduled-render cases. Guard receipt `guarded-39fe80a69414434bb72cb073f79dd4e7` records 14.1171 seconds elapsed, 165.441 MiB sampled peak process-tree RSS and 13,364.61 MiB minimum available memory; production source remained unchanged during execution. This supersedes the pending-runtime statement above for that exact exercised production snapshot. It does not establish automatic technique selection or job/controller acceptance of v2.

The next contract regression file is `tests/test_mix_performance_contract.py`, SHA-256 `b902ad4e2273724891c1ba267e5d670682d4510481e4aba003ab475b1c6b6659` at RED handoff. Its 25 prepared cases exercise four valid v2 techniques, baseline v1 compatibility, 16 effect/execution mutations, one cut-control mutation, and three v1 controls that must not be silently ignored. Actual request/source preflight and renderer `_validate_plan` establish valid source-bound fixture geometry; expensive analyzer/planner/render boundaries are substituted. Returned WAV geometry and saved job records are real fixture artifacts, not musical-quality evidence.

Negative v2 cases use a private in-memory clone of the current job with only its legacy schema comparison widened. They assert that rendering was actually reached, so the old early v1-only rejection cannot masquerade as control enforcement. Production job/controller files are untouched by the test author. The future shared supported-schema guard makes that private substitution unnecessary; the tests then use it directly.

At this RED handoff, `src/djai/performance_contract.py` has **not been implemented**, and no local tests were run. Parent remote RED evidence is required before the shared helper implementation. Planned API: `SUPPORTED_SCHEMAS` (v1/v2 tuple) and `verify_performance_execution(plan, rendered)`. The helper will validate actual v2 normalized geometry and source-bound executed controls. V1 will reject effects/cut fields while retaining the existing baseline fake renderer compatibility; it will not demand new manifest fields that legacy baseline results never emitted.

### Shared helper candidate after actual RED

The coordinating task ran the prepared RED: **25 collected, 24 failed and one passed in 9.96 seconds**. The baseline v1 compatibility case passed; legitimate v2 requests exposed the old schema rejection and the private schema-only negative cases exposed missing control enforcement. The supplied receipt location is `.runtime/cloud-verification/performance-contract-red.xml`; it is an execution receipt, not a musical evaluation.

After that RED, `src/djai/performance_contract.py` was implemented with SHA-256 `3e4fd2329cbb936162543bc41ccedb0d8fc75820024e9dd25ad459ae2a57f21f`. The 25-case regression file remained byte-identical to its RED identity above. No local runtime tests were run; syntax was parsed with the standard library. Fresh combined remote execution and job/controller wiring remain the coordinator's integration gate.

The API is `SUPPORTED_SCHEMAS`, a tuple of the renderer's existing v1 and controls v2 constants, and `verify_performance_execution(plan, rendered)`, which returns `None` on agreement or raises `ValueError` on a control-contract violation. It deliberately does not decide artistic suitability or replace existing request/plan/output digest, path-ownership, media, lifecycle or shared-deadline checks.

- **V1:** rejects explicit effect automation, non-bass techniques and extra cut fields through the shared control vocabulary. Legacy results may omit the new execution manifest. If those optional fields are supplied, contradictions are rejected. This path does not add audio-header I/O to legacy fixture boundaries.
- **V2:** repeats the actual renderer `_validate_plan` normalization and source checks; requires exact normalized transitions and current effect policy; requires the full ordered normalized control list with only one permitted additional field per entry, a valid lowercase `prepared_return_sha256`. Finite canonical JSON comparison distinguishes Boolean controls from numeric controls.

The architecture owner has been notified to use the shared allowlist and invoke this helper before core completion and in controller child-result verification. That owner alone edits the job/controller/CLI; this assignment did not modify them.
