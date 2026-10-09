# Exact-head qualification bootstrap

This separate source-only proposal leaves the original20 packet and live
qualifier26781/55aa1d84 unchanged. The original dispatch-only workflow and source
freeze are preserved as literal small snapshots here. Root alone installs the
new workflow at .github/workflows/qualify-integration.yml and owns all API writes.

## Bootstrap without merging first

The new workflow listens to codex/** pushes and offers optional workflow_dispatch
for later use. Its Verified integration job has no skip condition. The initial
push cannot qualify without a completed selected manual Verify run at the same
SHA: it fails closed and retains a discovery failure artifact.

Once the original Verify manual run has actually completed successfully with all
five required jobs, root can re-run the existing qualification PUSH run ID. The
workflow's original SHA/ref remain the same. No dispatch-only workflow needs to
be merged to main first; no self-job in-progress exception or relaxed original
verification membership is introduced. Actual API success and check status must
still be observed, and the actual selected7-job evidence must fully qualify.

Official sources checked9October2026:

- [Manual workflow requirements](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow): dispatch requires the workflow on the default branch.
- [Re-run REST API](https://docs.github.com/en/rest/actions/workflow-runs#re-run-a-workflow): re-runs an existing workflow run by ID; caller needs Actions write permission.
- [Re-run SHA/ref behavior](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs): original event SHA/ref and original actor privileges are reused.
- [Run-list API](https://docs.github.com/en/rest/actions/workflow-runs#list-workflow-runs-for-a-repository): supports event/head_sha filters and at most100 rows per page.

These documented mechanisms support the proposed route; no live bootstrap or
re-run has been performed by this packet.

## Admission and unchanged acceptance

The stdlib wrapper first binds Git HEAD and original committed working bytes for
itself, the installed qualification workflow, original qualifier and policy.
It requires original qualifier55aa1d84 and policy6937ba67 exactly, and retains
physical identities through terminal proof. The original stdlib GET client is
loaded only after that admission. It has no dispatch, re-run or merge API code.

One bounded100-row query uses event=workflow_dispatch/head_sha=exactSHA without
status filtering. Truncation, duplicate IDs, missing exact verification path or
repository and invalid timestamps reject. Selection uses latest original creation
time, with run ID as tie-breaker, then requires completed success. A newer failed
or running verification blocks older passing runs. Original run detail must
match the discovery row. The latest selection is repeated after qualification.

The wrapper invokes the unchanged qualifier as an explicit shell-free Python
argument list with the selected run ID and the same workflow SHA in both required
SHA arguments. Original5job/caps/flags/app/artifact/XML/native/public/stream/source
checks remain untouched. The original result must itself qualify, and retained
code/output identities must still match after the final discovery. The bootstrap
only delegates acceptance; it cannot create a substitute successful check.

Both failure and success produce qualification-bootstrap.json. Original outcome
merge-qualification.json is preserved when produced. The workflow uploads both
and has only contents/actions/checks read permissions. Root's rerun write is a
separate explicit action, absent from the wrapper and workflow.

## Finite controls, not live evidence

Nine declared pure cases cover missing/wrongSHA/path/event, newer failed/running
runs, truncation, explicitly mocked valid selection and changed self-script
bytes. Mocks never qualify liveCI. All are unexecuted. Root-only selection:

```text
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B scripts/run_guarded_check.py -- .venv/bin/python -B -m pytest -q --import-mode=importlib development/merge-qualification-bootstrap-candidate/test_discovery_controls.py --junitxml=.runtime/cloud-reports/merge-qualification-bootstrap-controls-tests.xml
```

No project imports, numerical/model/media work, Git/workflow mutation, API write,
status update or merge occurred during preparation.
