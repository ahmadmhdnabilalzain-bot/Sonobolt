# Earned one-literal package repair

Actual RED: 8 cases, 5 failures and 3 controls, no errors/skips, 0.504 seconds.
All five failures reached the real top-level package import defect. Guard
`24e316ffa2b64be3879efee872b7235e` returned exit 1 after 1.406668746 seconds,
with 63.8359375 MiB sampled tree peak. The retained XML was read independently
as data before repair.

The complete source delta is:

```diff
-    jobs=load('_stem_only_jobs',_HELPERS/'jobs.py')
+    jobs=load('djai._stem_only_jobs',_HELPERS/'jobs.py')
```

The genuine module receives the existing `djai` package context while its original
path, source bytes and every before/after helper pin remain the same. No default
module is replaced, no source rewritten during loading, and no import API patched
by the implementation. All 13 other top-level function ASTs are unchanged from
95be. The original 707 runner, 95be bootstrap, original 22 tests and all helper
packets remain unchanged outside this folder.

Repaired source: 24,953 bytes, SHA256
`7991911063b903865d2b3d584f4e39abfac39b387e9bf770896c7733cacd976b`.
Unchanged 8-case test: 5,867 bytes, SHA256
`dea4c64ea9bf3b43d086898502f7263d76402876b31e1598dffc4ce6cd4e785c`.
The exact 24,948-byte95be pre-repair source remains separately archived here.

Local verification was only exact byte-replacement comparison, AST, compile without
execution, hashes and retained XML parsing. The parent must run the unchanged
loader gate plus the original bootstrap regression; no local import, pytest,
model, process, cloud or Git operation was performed by this agent.

```text
.venv/bin/python -B -m pytest -q --import-mode=importlib development/spleeter-stem-loader-candidate/test_actual_loader.py development/spleeter-stem-only-bootstrap-candidate/test_bootstrap_candidate.py --junitxml=.runtime/cloud-reports/spleeter-stem-loader-green.xml
```

After actual GREEN and independent review only, use the new fixed source path:

```text
.venv/bin/python -B development/spleeter-stem-loader-candidate/bootstrap_candidate.py --run
```

The fixed original 600-second / 3072 MiB sampled guard, complete source, sealed v3
selection, notices, original gain and full final checks remain unchanged. This
repair is not an authentic inference or separation-quality result.
