# Automatic technique selection: test-first candidate

Status: **staged implementation after actual RED; no production integration.**
The coordinator reports the unchanged 24-case cloud RED completed in 6.291
seconds: 18 intended unmet-feature failures, 6 compatibility/rejection controls
passed, zero skips and errors. Only after that result was `selector_candidate.py`
added. A subsequent guarded combined run collected 28 cases: the original 24
passed and exactly four new cut-suppression regressions failed. The reported
receipt is `.runtime/cloud-reports/automatic-technique-cut-red.xml`, guard
`13bd3a6eefb747b190b8833b2dd87b3d`. The minimal repair now queries and protects
both decks' complete overlap for a cut, including incoming suppression before
the ramp and outgoing suppression after it. The coordinator subsequently reports
repaired GREEN: 28 passed, zero skipped, 10.087 seconds, guard
`591b91d4e73c490b803378e10f65ebe0`. Verified selector SHA-256 is
`f8fb5a8bfeee4d7fdfe4637405833602673a9320f0f8abcad865afe9a686c9d6`.
Local verification remains AST/static only. Production promotion awaits the new
connected integration RED; the candidate and its tests remain immutable.

## Proposed seam

`select_techniques(planning, reports_by_track_id) -> planning_copy`

- `planning` is the genuine `djai.set_planner.plan_mix(request, reports)` result.
  Unplanned/infeasible/unsupported results are returned unchanged by value.
- Reports use the current source-bound `0.2.0` report shape, keyed by the
  scheduled track IDs. The selector does not decode files or load models.
- Use the current `candidate_proposals.propose_technique_candidates` and
  `technique_controls.validate_controls`. Selection can only consume those
  technically viable proposals. Do not invent new renderer controls.
- Keep every track, its source identity, source cue, tempo, placement and length;
  keep the target and master fades. Every uploaded source remains mandatory.
  A selected cut/effect upgrades the plan to v2. A baseline-only choice stays v1.
- No user-supplied preference, manual cue, reference ranking, or listening label
  enters these tests. They do not establish artistic quality.

## Bounded trial policy, not musical expertise

The initial policy may select at most one existing proposal per transition:

1. Estimated high low-band activity on both decks retains bass exchange. A trial
   threshold of mean low-band ratio >= .35 on both sides is explicit.
2. With complete required evidence, a >= 6 dB incoming level rise can select a
   pulse-aligned short cut to shorten simultaneous deck activity.
3. With complete required evidence, a >= 6 dB incoming level fall can select the
   existing finite echo return, provided its complete tail fits.
4. A finite scratch can be selected for a level-matched (within 3 dB), onset-rich
   (mean normalized onset >= .6), percussion-heavy source (estimated drum energy
   fraction >= .8), if no earlier condition applies and all protection checks
   pass. These uncalibrated thresholds are technical trial rules, not quality
   probabilities. Do not cycle effects, impose a diversity quota, or choose a
   scratch merely because a proposal exists.
5. Otherwise retain bass exchange. No rule is a promise of good musical taste.

### Protection and uncertainty

- Require usable estimated rhythm, known continuous note/word coverage on the
  actual modified source region, separated vocal fraction <= .1, and validated
  dedicated voice activity on both the affected source and the incoming region
  audible with the effect/cut. Unknown inputs cannot enable another technique.
- Query the genuine `dedicated_voice_activity` artifact with
  `voice_activity_query.query_voice_activity`; never manufacture a voice status
  from PANN scores, missing lyrics, silence, or a missing branch.
- Any positive raw **or** author-smoothed display bin (> .51) intersecting an
  affected region blocks the nonbaseline choice. Any unknown requested tail
  also blocks it. Low scores remain estimates and never establish voice absence.
- Preserve a timed word wholly inside an effect source window as well as words
  crossing its endpoints. Current proposal boundary checks alone do not cover
  this selection policy. Note/word ramp crossing protection remains in force.
- A cut changes deck gains across the whole overlap. Check both complete source
  overlap intervals, including content suppressed outside its short ramp. A clear
  ramp alone cannot admit a cut when the surrounding affected content is voiced
  or its evidence is unknown.
- Local evidence outside the actual affected region must not globally veto an
  otherwise eligible candidate. Convert using each track's actual source cue,
  tempo and output placement. Retain query/source hashes and queried intervals.
- Malformed or stale supplied evidence must raise rather than become unknown.

## Audit fields and identity

Store `technique_selection` inside `plan.planning_evidence`, and update the
planning envelope's canonical UTF-8 `plan_sha256` after every plan change.
Required selection fields:

```text
policy: bounded-evidence-technique-selection-v1
basis: uncalibrated_technical_heuristics
artistic_quality_status: not_evaluated
baseline_plan_sha256: original planning.plan_sha256
analysis_sha256_by_track_id: canonical hashes of the complete supplied maps
decisions: one per transition, in transition order
  transition_index, selected_kind, candidate_kinds, reason_codes
  voice_observations: outgoing/incoming observations with source/query identities
  excluded: [{kind, reason_codes}]
```

Each voice observation includes `status` (`unknown`, `estimated_low_scores`, or
`estimated_positive_scores`), `voice_absence_established: false`; known
observations also include the source SHA, source interval, and query SHA. The
audit must identify actual evaluated regions, including echo tail overlap with
the incoming deck. Reasons must distinguish missing evidence, observed positive
voice estimates, observed words, low-band preference, level changes, and the
percussive trial condition. Names can be extended without asserting certainty.

## Test route and later gates

`test_selection.py` runs the actual current planner. While the candidate module
does not exist, it returns that baseline result unchanged. New behavior then
fails on unmet selection/audit requirements instead of an import or collection
error. Once RED is recorded, the same tests load `selector_candidate.py` through
the declared seam; no production source is modified in this stage.

Future bounded cloud command:

```text
python -m pytest -q development/automatic-technique-selection-candidate/test_selection.py development/automatic-technique-selection-candidate/test_cut_suppression_protection.py
```

These are pure report/plan contract tests. Following candidate GREEN and review,
the agreed production seam is supervised `mix_job.create_mix` only, after the
existing baseline planner and before its first saved planning result. Preserve
public `set_planner.plan_mix` and context-free job compatibility. See
`PRODUCTION-INTEGRATION.md` for the bounded seam and staged production test copies.
Two-source and three-source real render checks must then verify selected controls
actually execute with all source identities and exact output frames. Existing
renderer tests or these pure tests alone cannot establish that integration.

The original 24-case test source remains unchanged after RED:
`7be025a2e160da4ed8b70e9ce619ff63db6a4b0c410fc9b6c413334f0a49e79c`.

The four cut-suppression regressions also remain unchanged after their RED:
`88659f6b926fb098781e94590be5a3fff68294ad5821bf29d0d200ef90042f65`.

The staged implementation additionally checks the incoming passage's known
word coverage and observed word intersections, plus its separated vocal
estimate. A blocked preferred technique returns to baseline; it does not select
another effect merely to create variety. The emitted audit keeps separate
overlap-level features and actual control-region evidence. All input maps are
bound to the hashes already recorded by the genuine baseline planner.
