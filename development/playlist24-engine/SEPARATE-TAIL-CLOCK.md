# Explicit separate local clocks for intro and outro

This is a development-only source proposal based on60ef0f5. It does not change
canonical modules, either trained model, thresholds, local meter/cue rules,
donor geometry, ending selection, reference construction, mastering or defaults.
It has not rendered audio or executed target tests in this preparation.

## Why two complete reports

The retained Demixed case12 local intro cue and donor reached the real renderer,
but its ending has unsuitable half/one-and-a-half interval evidence. Separately
retained historical final0 events have a potentially supported ending. That
does not authorize replacing or editing the Demixed intro, or claiming that a
single model produced a better whole-song grid. This proposal keeps two complete
source-bound hypotheses with separate origins. No events are composited,
projected, synthesized, corrected or selected per song inside the algorithm.
Neither hypothesis becomes verified musical phase by being source-bound.

## Generic renderer interface and default behavior

`R.render_saved` keeps its current signature. The existing `job['rhythm']`
continues to provide the original intro grid, vocal cue and donor. An additional
explicit field is optional:

```json
{
  "outro_rhythm": {
    "path": "<local JSON path>",
    "sha256": "<exact file SHA256>",
    "grid_policy": "local_observed"
  }
}
```

No `outro_rhythm` field means the original grid is reused for both regions and
no OUTRO-GRID, result field or second-clock provenance is added. The original
single-clock result structure and algorithms remain unchanged. An explicitly
provided null, empty row, unsupported policy or invalid report refuses; it is
never treated as permission to fall back.

The new report has status complete, exact normalized source SHA, integer
`source_frames` and `sample_rate_hz`, `analysis.rhythm` containing all original
beat/downbeat times and method, `native_grid` containing the full original local
grid, and `candidate_analysis` containing explicit provenance and false
musical/professional/composited-event claims. The unchanged local grid builder
must reproduce `native_grid` exactly. Source/native clock must match the current
decoded source, and the two grids must choose the same allowed meter.

The original grid remains the only input to intro cue/donor selection and all
intro construction. The separate grid is used only for tail measurement,
endpoint/ending selection, outro assembly and its reference check. All existing
3% geometry, earliest-event policies, ending decay and full source/vocal EOF
conditions remain unchanged. The same bed/levels and original full vocal tail
are used; this is not a crop or gain repair. `OUTRO-GRID.json` and result
`outro_clock` bind the ending report, full grid, original intro report and honest
source provenance. Both external report files are rechecked before return.

## Retained adapter authority extension

`render_retained` keeps its current call signature. Explicit per-case authority
may add exactly:

```json
{
  "outro_clock": {
    "reference_report": "<case-directory>/REFERENCE-CUE.json",
    "grid_policy": "local_observed",
    "reference_grid_identity": {"bytes": 1, "sha256": "<original GRID SHA>"},
    "source_identity": {"bytes": 1, "sha256": "<current normalized source>"},
    "native_frames": 1,
    "sample_rate_hz": 44100,
    "provenance": {
      "schema": "retained_final0_reference_grid_origin_v1",
      "original_run_id": 1,
      "original_head_sha": "<original source head>",
      "original_run_attempt": 1,
      "original_run_conclusion": "failure",
      "original_artifact_id": 1,
      "original_artifact_bytes": 1,
      "original_artifact_sha256": "<original artifact SHA>",
      "original_grid_member": "<original actual GRID member>",
      "original_grid_identity": {"bytes": 1, "sha256": "<original GRID SHA>"},
      "carrier_diagnostic_run_id": 1,
      "carrier_reference_report_member": "<case-directory>/REFERENCE-CUE.json",
      "original_cue_status": "cue_estimator_refused",
      "original_cue_reason": "earlier_sustained_voice_precedes_supported_local_cue",
      "musical_phase_verified": false
    }
  }
}
```

Numbers/strings above are schema illustrations, not an actual authority. Root
and the independent actual reviewer must supply genuine historical origin
facts, including failed original run/cue status where applicable. A successful
carrier diagnostic does not turn its historical reference into a successful
original cue or run. The origin fields do not authorize an intro cue from this
historical report.

The additional reference report is the14th authority-pinned artifact file.
Its bytes must equal the original CUE-COMPARISON reference report identity; its
original grid identity must equal that same comparison's independently retained
grid-file identity. The source file/native clock joins the already verified
seven-role inputs. Carrier run/member, original cue outcome and false phase
claim must match the committed authority and retained reference. The separately
reviewed root authority establishes the full original run/artifact provenance;
the adapter does not contact GitHub to manufacture or refresh those facts.

The wrapper writes OUTRO-RHYTHM from the **entire** unchanged retained grid,
using native frames divided by44100 for round-trip event seconds. The current
grid builder must recover that original local grid exactly. It never uses the
historical reference cue, and a refusal from either intro or outro region ends
the attempt. There is no alternative-model inference or per-order route.

## Versioned renderer compatibility, without dropping old provenance

The original diagnostic POSTERIOR records the original renderer identity
37880/db3fe925. That remains mandatory diagnostic provenance. The new renderer
has a separate editing identity; it is never substituted into the old report.

`SEPARATE-TAIL-COMPATIBILITY.json` version1 binds both exact byte identities,
the original Git blob SHA1, and the exact literal original module at
`literal-predecessors/runner-before-separate-tail.py.txt`. At runtime, the literal
must hash exactly to the original POSTERIOR's renderer identity. Every other
recorded module L/N/D/B must still equal the original diagnostic identity.

Both modules are parsed, and their complete top-level ASTs must be identical
after excluding **only** the `render_saved` definition. All imports, constants,
grid/cue/donor helpers, earlier-voice behavior, failure projection and other
functions remain exact. Empty `type_params=[]` fields introduced by Python3.12
are omitted solely to make the AST digest comparable with cloud Python3.11;
nonempty type parameters refuse. No other AST normalization is applied.

This proves a narrowly declared source relationship, not the correctness of the
new `render_saved` function. Its body is independently reviewed and requires
new cloud controls and actual guarded execution. The literal/new identities and
compatibility record are recorded separately in the binding sidecar and checked
again after rendering. The SOURCE reused-file map changes only the current
renderer entry. No wildcard/current-hash waiver is introduced.

When a real R exception occurs, the wrapper retains only R's existing
`failure_details`: closed owned reason code and one trusted repository-relative
source location. It copies no exception arguments, message, locals, arbitrary
paths or new free-form text. This makes the next refusal observable without
turning it into another policy attempt.

## Required independent controls and actual boundary

Required controls cover absent-field equivalence; separate intro/donor versus
tail grid propagation through the actual assembly/reference seams; source,
native clock, meter, full-grid/policy and before/after report identity negatives;
14th reference/origin/carrier joins; old/current renderer/literal/preserved AST
tampering; all L/N/D/B original hashes; unchanged one-master/body/peak behavior;
and sanitized trusted R failure location. Existing controls remain required.

An actual source-bound one-case render under the original600-second/3072-MiB
guard is still required. Root owns the authority, workflow/source manifest,
actual audio and independent review. No model, provider request, threshold
change, source/vocal crop, fake observed anchor, default activation, musical
acceptance, full30 claim or merge clearance follows from this source packet.
