# Ordered chorus measurement: additive evaluator RED packet

This candidate extends the actual functional evaluator with two unimplemented APIs. Original evaluator imports/functions and production tests remain unchanged; exact originals are preserved here. No local imports, tests or inference have run. Parent owns actual RED and GREEN.

## API and measurement semantics

`evaluate_chorus_occurrences(reference, prediction, duration, *, occurrence_number=2, selected_end_seconds=None)` consumes the actual parser's interval/label sets and semantic segment representation. It reports maximal contiguous chorus runs, order-preserving positive-overlap matches, missing reference occurrences, unmatched predictions, known-region false claims and wholly unscorable predictions. Matching maximizes total temporal overlap without a fabricated confidence threshold. Positive overlap establishes correspondence only, not acceptable timing.

Adjacent chorus pieces form one occurrence regardless of claimed occurrence-number metadata. Unknown gaps and postchorus remain distinct. The selected observed prediction ordinal is compared with the selected observed reference ordinal. Statuses distinguish matched, wrong_occurrence, missing_prediction, unmatched_prediction, reference_absent and reference_unknown. Return reference/prediction intervals and raw signed/absolute endpoint errors. Explicit selected_end_seconds measures the proposed switch end; otherwise use the selected prediction end. No pass/compliant boolean or tolerance is invented.

`ordinal_is_qualified` separates observed numbering from absolute numbering: earlier unknown/uncovered reference or prediction regions prevent qualification. Known chorus counts remain reportable. Unannotated tails are unknown, not negative labels. Reference silence/start/end are unscorable for chorus classification, matching the original scorer.

`evaluate_function_reference(reference_text, report, *, occurrence_number=2, selected_end_seconds=None, step=.1)` validates the existing report through contracts.validate_report, parses the independent reference, reuses evaluate_functions unchanged, and returns its metrics alongside occurrence evaluation and report source SHA/duration. Each annotator remains a separate call. Labels are never inputs to inference.

## Frozen tests

Five annotation files are retained only in ignored `benchmarks/chorus-occurrence-reference-fixtures`, outside source publication. Candidate `fixtures/` copies are locally ignored pending allowlisted cleanup. Gold-dependent tests require `DJAI_CHORUS_REFERENCE_GOLD=1` and exact locally copied files; ordinary Git CI skips those five cases and runs all19 pure cases. Five annotation files are exact copies of SALAMI2.0 commit8e4f95d and checked against original SHA values in tests. They cover1182's second chorus,1078's two annotated absence regions/unknown tails, and1054's alternate chorus/postchorus extents. Their CC0 license is separate from recording rights; tests read no audio. Report fixtures are explicitly synthetic semantic predictions in the real validated0.2.0 shape, not actual model outputs.

Tests exercise the actual parser, original frame scorer, connected report identity, split dedup, missing middle/wrong ordinal despite high frame F1, extra known-region chorus, endpoint errors, missing predictions, unknown gaps, unknown tails versus false claims, alternate annotators, simultaneous labels, damaged report contracts and finite/integer/range instruction contracts. One existing-score control should pass before implementation. New behavior remains actual RED pending.

Parent guarded command (set `DJAI_CHORUS_REFERENCE_GOLD=1` and copy exactly the five ignored text fixtures first; no audio is needed):

```text
python -m pytest -q --import-mode=importlib development/chorus-occurrence-evaluation-candidate/test_chorus_occurrences.py
```

Package-qualified private loading preserves original relative imports; no bare harness import or global project patch. Implement only after the actual behavior failures are inspected.

## Limits

This is an additive measurement on frozen predictions and independent annotation geometry. It cannot qualify MP3 edition alignment, recording rights, training overlap, calibrated functional labels, Arabic accuracy or artistic judgment. Unknown ordinal qualification and an explicit timing policy remain necessary for customer instruction acceptance. No production change or model execution occurs in this packet.
