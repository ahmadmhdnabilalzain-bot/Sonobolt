# Actual script integration RED

Ten new cases execute the unchanged public scripts/evaluate_structure_pilot.py through runpy with real argv, temporary source/manifest/reference/prediction/output files, actual file hashes, actual parser/evaluator and actual atomic JSON writer. Only argv is temporarily selected. Source fixture is explicitly identity-only synthetic bytes; no audio is decoded and no model/worker is launched.

Seven intended feature failures cover saved occurrence metrics alongside unchanged frame scores; alternate annotator endpoint errors; default guarded unknown handling; separately requested raw policy; selected ordinal; explicit switch end error; and ordinal qualification across unknown gold passages. Three existing integrity controls cover changed source, changed reference and preserved pre-existing output. They must pass before repair. These do not repeat pure API behavior tests; they establish that the actual command saves and exposes the new measured behavior.

Parent command, after exact9cf production evaluator is copied:

```text
python -m pytest -q --import-mode=importlib development/chorus-occurrence-evaluation-candidate/test_evaluation_script.py
```

No gold opt-in or ignored reference copy is required for this synthetic integration gate. Parent owns actual RED and minimal script repair. Agreed output fields: retain results[i].scores, add results[i].occurrence_evaluation, and retain top-level selected_occurrence_number/selected_end_seconds. CLI flags are --occurrence-number(default2) and --selected-end-seconds(optional). No compliance threshold or music/rights/edition claim is introduced. Original evaluator source/test25GREEN remain unchanged.
