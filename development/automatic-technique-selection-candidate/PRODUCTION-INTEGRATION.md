# Bounded production integration proposal

Status: proposal plus staged standalone production-import tests. No production
source or `tests/` files changed. The coordinator reports repaired candidate
GREEN: 28 passed, zero skipped, 10.087 seconds, guard
`591b91d4e73c490b803378e10f65ebe0`, selector source
`f8fb5a8bfeee4d7fdfe4637405833602673a9320f0f8abcad865afe9a686c9d6`.
Wait for the new connected integration RED before promoting this exact source.

## Smallest seam

1. Promote the verified candidate to `src/djai/technique_selection.py`. It already
   imports production contracts, proposals, voice queries and control validation;
   it has no model loading, audio decoding, network or external execution.
2. Keep `set_planner.plan_mix` and context-free `mix_job.create_mix` on their
   existing baseline route. In supervised `create_mix` only, after genuine
   `plan_mix` and before the first `save_planning`, pass its envelope plus reports
   keyed by the prepared request's track IDs to `select_techniques`. Unsupported
   or infeasible planning remains unchanged. Bind reports in prepared upload
   order; the selector resolves any scheduled reorder by ID. Never zip reports
   against reordered plan tracks or infer identity from a filename.
3. The selector returns a copied planning envelope with unchanged track geometry
   and target. All-baseline decisions keep v1; selected cut/echo/scratch controls
   use v2. The plan hash is recomputed after adding the decision evidence.
4. Keep the existing shared v1/v2 execution verification in the core job and
   supervisor. No controller schema relaxation or new caller-authored control is
   necessary. The automatic analyzer remains responsible for acquiring report
   evidence from installed adapters under the job context.

Surround selection with the existing whole-job guard, source, saved-authority and
dependency checks; do not grant a fresh deadline or budget. Maintain the parent
job's existing planning admission/deadline checks. Pure
selection is bounded to the existing 2–20-source, 1200-second, four-candidate
proposal limits and bounded input JSON. This does not establish hard preemption
inside the planner; the enclosing supervisor remains responsible for that.

## Gate sequence and proposed assertions

### 1. Production pure contract tests

Adapt the 28 verified candidate tests to import `djai.technique_selection`
directly. Preserve their original names and assertions. Keep the candidate tests
and receipts immutable as provenance. The architecture agent owns separate new
connected tests under `development/technique-integration-candidate`, exercising
the genuine production `create_mix` and planner with rich source-bound reports:

- Files/request duration plus reports automatically yield the expected cut,
  echo or scratch controls through a supervised `create_mix`; only expensive
  analysis/render boundaries are replaced for pure cases. No test injects a
  chosen plan into the renderer to substitute for selection.
- A three-source case selects cut and echo on different edges while preserving
  every source and the exact final frame. Full observed voice/word intervals on
  either cut side cause bass fallback, including regions outside the ramp.
- Missing dedicated voice, note/word coverage or stem evidence retains baseline
  behavior, with unknown evidence retained. Low detector scores never become
  an assertion of voice absence.
- Existing unsupported instructions and irregular rhythm remain unsupported;
  malformed or stale source evidence raises. No source is silently omitted.
- Canonical hashes cover the selected controls and their source/query evidence;
  neither the request nor reports are mutated.
- Context-free jobs retain their baseline route even when rich reports exist.

Run the existing set-planner suite and shared performance-contract, technique
proposal/control and scheduled-render suites with these new integration tests.
Avoid a second private planner clone as the only production integration proof.

### 2. Two bounded real render integration cases

Use two-source and three-source temporary synthetic audio fixtures, carrying real
source hashes/headers. Enter through supervised production `create_mix`, then
execute the genuine planner/selector output through the real scheduled renderer
and shared performance execution verifier. Detector reports may be synthetic contract fixtures here;
label that boundary explicitly instead of claiming actual detector inference.

- Two-source percussive fixture: finite source-bound scratch is selected and
  executed; require exact frame count, finite stereo output, normalized executed
  control equality and bounded effect return. Compare the affected output window
  with the same source schedule's real bass-only render to prove the control
  changes samples. Retain source hashes and require a measurable dry contribution
  from each source.
- Three-source level-profile fixture: cut and echo are selected on different
  edges. Verify full echo tail bounds, exact output duration, every source,
  normalized executed controls, finite audio and no unintended silent gap.

These are connected selection-to-render proofs with declared synthetic evidence,
not end-to-end model accuracy or musical acceptance. Reuse the existing real
technique test environment flag rather than creating another model-download path.

### 3. Customer-path regression

Run the existing actual CLI 2/3/20-source experiment after promotion. Require the
new planner's decision evidence in the authoritative saved plan and retain the
existing full authority/freeze/cleanup checks. Installed-only analysis may lack
the evidence needed for alternatives and correctly select bass exchange. Do not
force a scratch to make this experiment appear more capable.

An actual customer-path nonbaseline selection claim additionally needs a run
where the installed analyzer genuinely supplies the required covered evidence.
The synthetic-report render cases above cannot substitute for that claim.

## Explicit limits

The rules remain uncalibrated technical choices. This proposal does not establish
musical taste, professional DJ quality, arbitrary-genre reliability, chorus
understanding, tempo-drift support or universal voice detection. A technically
valid output is not musical acceptance. Preserve those limits in production
planning reports and documentation.

## Frozen copy proposal after integration RED

These are the only proposed promotion copies for the selector owner. The root
and architecture owner control the supervised `create_mix` integration seam.

| Prepared source | Production destination |
|---|---|
| `selector_candidate.py` | `src/djai/technique_selection.py` |
| `production-tests/test_technique_selection.py` | `tests/test_technique_selection.py` |
| `production-tests/test_technique_cut_suppression_protection.py` | `tests/test_technique_cut_suppression_protection.py` |

The source copy must be byte-identical to the 28-case GREEN selector. The
standalone test copies replace only the candidate loader with the production
module import and adjust the sibling fixture filename. Standard-library AST
comparison confirmed every original test function, name, decorator and assertion
is unchanged. Their imports deliberately require the future production module;
do not execute these staged copies before authorized promotion. Existing frozen
candidate tests remain the integration fixture authority and are not modified.
