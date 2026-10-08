# Observed-word fixture compatibility

Status: **source-only repair; runtime verification pending**.

The initial full production suite collected 1,599 cases: 1,565 passed, 32 failed and two skipped, with zero errors. All 29 newly installed observed-word regressions passed in that run. The literal failed run is independently preserved under `evidence/cloud/2026-10-08/post4466c31/observed-word-production-full-initial/`. Its failed guard does not provide a terminal unchanged-source assertion; root separately reported the 240-row before/after match. No result is rewritten here.

Before editing, the exact four executed fixture files were copied to `originals/`. Only their fixture constructors changed:

- `test_mix_job.setup_job` adds the genuine `observe_word_plan` result to the final fixture plan before its digest.
- `test_mix_automatic_job.automatic_boundary` recomputes that result after replacing geometry and planning evidence. This also repairs inherited compact-report and connected-controller fixture paths without editing those tests.
- `test_mix_performance_contract.setup_job` binds genuine observations after valid v1/v2 controls are constructed, before deliberate `mutate_plan` damage and before the plan digest.
- `test_mix_job_integrity.JobIdentityTests.setUp` supplies a schema-valid report with explicitly unavailable rhythm and absent lyric/note evidence, complete 1.5-second schedule geometry, and the actual word module imported before private dependency patching. Only source-header discovery is replaced for its existing opaque input files: it admits only the fixture source paths and declares their existing two-second extent. Hashes, real control/word validation, complete observations, source identity, publication and retraction checks remain active. The temporary probe patch is restored through unittest cleanup.

No `test_*` body, assertion, decorator or parameter changed. `FIXTURE-AST-PROOF.json` compares all 47 test-function/method ASTs exactly to the original files. The real `verify_observed_word_execution` is never replaced. No production source, compact fixture, controller fixture, policy, model option, budget or cap changed.

`FULL-SUITE-COMPATIBILITY-PINS.json` retains the exact 240-path membership of the initial full epoch, refreshing only the four fixture rows. Its 114 production rows are unchanged. `SELECTED-COMPATIBILITY-PINS.json` retains the exact 133-path membership of the earlier selected epoch; only its three present fixture rows change (the performance fixture is in the full 240 but not the selected 133). Historical manifests remain byte-exact and are not new current-admission authorities.

Verification performed locally: standard-library reads, byte archives, hash/membership comparisons, AST equality and in-memory compile checks. No project imports, tests, numerics, media, models, cloud jobs or Git actions occurred. Root owns the next real full-suite execution using the fresh manifest and the existing `DJAI_TECHNIQUES_REAL=1` environment.
