# Merge qualifier control fixture successor

The initial20 source packet remains untouched. Its first pure run was reported
by root as14pass/1fail: the failed-run negative raised KeyError(head_sha) while
reading an original gh CLI JSON fixture, before the intended rejection. The
literal raw run records are pending retrieval; this preparation does not claim
to have independently qualified them.

Only test_actual_failed_244_run_cannot_be_reclassified_as_verified changes.
It reads the original headSha/databaseId fields, verifies the actual terminal
failure, then builds an explicitly labeled REST-like MOCK projection. Controlled
path/repository/attempt fields are not represented as original REST evidence.
The failed conclusion must reject before jobs/artifact access. No successful
live run or qualification is fabricated.

The other14cases and every other top-level function AST remain exact. The live
qualifier and all three original negative fixture buffers are byte-exact copies.
No execution, project import, workflow/API/Git mutation or numerical work occurred.

Root-only future pure control selection under the original guard:

```text
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B scripts/run_guarded_check.py -- .venv/bin/python -B -m pytest -q --import-mode=importlib development/merge-qualification-controls-successor/test_qualifier_controls.py --junitxml=.runtime/cloud-reports/merge-qualification-controls-successor-tests.xml
```

This source correction has not executed. Successful controls alone cannot
qualify a real CI run; live exact-SHA selected artifacts remain required.
