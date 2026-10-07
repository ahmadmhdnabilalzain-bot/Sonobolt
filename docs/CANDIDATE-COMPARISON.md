# Candidate evidence comparison

## Scope

`src/djai/candidate_comparison.py` provides a pure comparison of existing pulse plans and optional passage comparisons. It does not render audio, choose an artistic winner, revise plans or alter defaults. This advances one bounded part of B15; it does not satisfy B15's full rendered-audio evaluation/revision gate.

```python
from djai.candidate_comparison import compare_candidates
comparison = compare_candidates(
    [{"candidate_plan": plan, "passage_comparison": passage_or_none}, ...],
    minimize=("pulse_residual_seconds", "abs_log_tempo_change"),
)
```

`candidate_plan` is the actual `pulse_plan()` output. Every plan must additionally carry `evidence.source_sha256=[first_hash,second_hash]`, as today's selected plan does. All records must use the same ordered source pair. `passage_comparison` is the existing provisional `compare_passages()` result; its hashes and exact overlap regions must match that plan. Unsupported or malformed input is rejected.

## Dimensions and objective choices

The default comparison minimizes maximum detected pulse residual and absolute natural-log incoming tempo change. The residual is a **planned alignment of detected pulse hypotheses**, not measured timing in the rendered audio. Tempo cost treats reciprocal speed transformations symmetrically.

Explicit optional dimensions are `abs_level_difference_db`, `abs_low_band_ratio_difference`, and `both_have_vocal_evidence_score`. They come from existing passage fields. Minimizing any of these is a chosen operational objective, not a universal DJ rule: matching energy is not always desirable and simultaneous vocal evidence does not establish a clash. Harmonic label intersections are intentionally not converted to numeric compatibility.

A candidate dominates another only if all selected dimensions are known for both, it is no worse in all, and strictly better in at least one. No weighted score or hidden tolerance is used. Candidates with opposing advantages list one another in `tradeoff_with` and `incomparable_with`. Exact equal selected vectors list one another in `equivalent_dimensions_with`; neither dominates. Unknown selected dimensions also prevent pairwise dominance and appear in `missing_selected_dimensions`.

Top-level `pareto_candidate_ids` contains complete non-dominated candidates. `insufficient_evidence_candidate_ids` is separate, so missing evidence cannot appear as a zero-cost winning candidate. Every candidate retains all measured/unknown dimensions plus `dominates`, `dominated_by`, `incomparable_with`, `tradeoff_with` and `equivalent_dimensions_with`. No winner is selected.

## Identity, bounds and integration

Input is capped at 256 records and 2 MiB JSON, with existing tempo/80ms guard/pulse-count/source-duration constraints. Candidate SHA256 binds its complete supplied JSON evidence; comparison SHA256 binds canonical candidate IDs and explicit policy. The canonical candidate rows and comparison identity are independent of input ordering. `input_candidate_ids` separately preserves one ID per supplied record in original input order, allowing the caller to map frontier IDs back to render controls without recomputing identities. This validates metadata identities, not source-file contents or estimator correctness.

Recommended integration: bind source hashes to every generated plan; construct overlap-specific passage comparisons; call this module before rendering; expose the returned complete frontier, tradeoffs and unknowns as evidence. Preserve current default selection unless an explicit comparison/render-alternatives option is requested. Later rendered timing/audibility audits must remain a separate evidence channel; this module must not rename planned residuals as rendered accuracy.

Verification: 13 focused tests passed, including the actual `pulse_plan()` contract, dominated candidates/opposing advantages/equal vectors, unknown evidence, exact passage/source identities, finite bounds, duplicate rejection, deterministic order and unchanged inputs. No heavy inference or rendering ran.

## Integrated search

`python -m djai search-transitions FIRST_REPORT SECOND_REPORT --pulses 8` validates two saved maps, checks their file identities and writes a unique `search.json`. It evaluates at most 12 anchors per source, binds every plan to the source pair and compares the exact overlap passages. It runs no new analysis or rendering. A real saved Karissa/Vibe reference replay produced 80 supported plans and 12 Pareto alternatives; this is a search-execution check, not musical validation.

`pulse-transition` retains its existing first-plan operational ordering and now records dimension comparison evidence for the whole search. `render-transition-candidates FIRST_REPORT SECOND_REPORT --count 3 --pulses 8` is a separate bounded experiment: up to three Pareto plans, each at most 60 output seconds, with source identity checks and an independent WAV audit for each successful render. Failures remain separate and do not discard successful artifacts. No combined artistic winner is asserted. Its real rendering verification is pending the integrated audit checks.
