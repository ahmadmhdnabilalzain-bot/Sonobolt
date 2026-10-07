# Isolated Spleeter environment — inventory contract GREEN

This is a small inventory implementation, **not an installed environment**. Its four
stdlib functions were implemented after actual cloud RED and passed their unchanged
39-case cloud gate. The tests
use tiny synthetic report/wheel/runtime bytes; no fixture wheel is executable.
No package, model, environment, subprocess or network operation was performed by
this candidate. Production and the primary DJAI NumPy2.2.6 environment stay separate.

## Reuse standard setup

The current cloud bootstrap in `.devcontainer/devcontainer.json` creates the main
`.venv` and installs DJAI's base dependencies. It is unsuitable for Spleeter's
NumPy<2 closure. Reuse Python's `venv` and pip with a new prefix; do not modify that
bootstrap, primary environment, or model registry.

The direct requirements are fixed in `requirements.in`:

- Python **3.11**, Linux x86_64 for this first cloud experiment.
- NumPy **1.24.3**.
- SciPy **1.15.3**, explicitly required by the worker's fixed resampling route.
- TensorFlow **2.12.1**.
- Spleeter **2.4.2**.
- tensorflow-io-gcs-filesystem **0.32.0**.

`tensorflow` is the package required by Spleeter. Do not install both it and a
different `tensorflow-cpu` distribution to satisfy one requirement. CPU execution
must also be enforced and reported by the worker: invisible GPUs, CPU device,
two threads, no multiprocessing exporter, no MWF, and no model-provider transport.
No training or evaluation extras are requested. Actual transitive versions and
wheel hashes remain unresolved until the parent's report is reviewed.

### First bounded setup action, for the parent only

With the existing Python3.11 interpreter and an already created private report
directory, after the serial cloud slot is released:

```bash
python3.11 -m pip --isolated --disable-pip-version-check install \
  --dry-run --ignore-installed --only-binary=:all: --no-cache-dir \
  --index-url https://pypi.org/simple \
  --report .runtime/spleeter-setup/pip-resolution.json \
  -r development/spleeter-environment-candidate/requirements.in
```

This command is a proposal, **not an observed execution**. A dry run may still
download metadata or wheel bytes; the parent controls its bounded cloud execution.
It does not install into the primary environment. It must produce a complete
resolution for the actual Python/platform, rather than omit currently installed
packages. Do not invent hashes or silently permit source distributions when a
wheel cannot be resolved.

After reviewing that exact report and this candidate's GREEN, use standard pip
to acquire the exact hash-locked wheels. The report itself is not a pip lockfile;
the inventory helper proposes a requirements file containing every resolved
package, exact version and SHA256. Use `pip download --require-hashes
--only-binary=:all: --no-deps` with that lock and a fresh wheel directory. The
wheelhouse must then match the reviewed URLs, filenames and hashes exactly.
[pip installation report](https://pip.pypa.io/en/stable/reference/installation-report/),
[pip hash checking](https://pip.pypa.io/en/stable/topics/secure-installs/).

Create the isolated prefix at its final absolute location with
`python3.11 -B -m venv --copies --without-pip NEW_PREFIX`, without system site
packages. Run the existing installer with `python3.11 -m pip --python
NEW_PREFIX/bin/python install --no-index --find-links REVIEWED_WHEEL_DIRECTORY
--require-hashes --only-binary=:all: --no-compile -r REVIEWED_HASH_LOCK`.
Using the outside pip avoids adding unreviewed bootstrap packages to the runtime.
Run `pip check` against that same target and retain its actual result. These are
future setup instructions, not commands executed here.

`--copies` does not make a venv self-contained. It still depends on the base
installation. Before manifest publication, inspect every actual link: Linux venv
can include a `lib64` compatibility alias, while the runtime contract currently
requires an unlinked physical inventory. Do not silently skip or follow it. The
parent must review any narrow conversion/removal based on the actual sysconfig
paths before continuing. Do not move an installed venv to another location.
[Python3.11 venv](https://docs.python.org/3.11/library/venv.html).

## Four bounded stdlib contracts

1. `review_report(report)` accepts only pip report schema1 for Linux x86_64
   CPython3.11. Validate all five fixed core pins; one unique normalized name per
   resolved package; indexed non-yanked wheels from `files.pythonhosted.org`;
   safe filenames matching metadata; exact SHA256. Reject direct/VCS/source
   entries and GPU-specific distributions. Return the complete hash requirements
   plus original canonical report digest and wheel provenance. This function is
   not a dependency resolver; actual pip resolution and `pip check` are still
   required. A report's self-described platform is checked against the actual
   setup/worker handshake before real execution.
2. `verify_wheels(root, reviewed)` hashes an exact flat unlinked wheel inventory.
   Reject missing, changed or extra members. Return original URLs/name/version/
   SHA256 plus actual byte counts. Do not extract or execute wheel contents.
3. `inventory_runtime(root, reviewed=..., wheel_receipt=...,
   external_assets=...)` creates an in-memory manifest only. Inspect every
   regular prefix file except the eventual `runtime-manifest.json`; require
   isolated `pyvenv.cfg`, copied `bin/python`, `isolated_worker.py`, `4stems.json`,
   and installed `.dist-info/METADATA` versions matching the full reviewed
   package list. Preserve and hash all installed notice/license files. Include
   the original verified wheel provenance and reviewed external file identities.
4. `verify_runtime(root, manifest)` rechecks original expectations without
   replacing them with new hashes. Check exact prefix inventory, saved manifest
   if present, all retained notices, interpreter/code/config files and declared
   external dependencies. Leave the filesystem unchanged.

## Worker and external-dependency seam

Architecture owns the separate worker and runtime selector. The agreed filenames
are `bin/python`, `isolated_worker.py`, `4stems.json`. The worker/configuration are
installed before inventory. The actual publisher2.4.2 configuration was inspected
by the architecture agent in a separately authorized bounded action: **800 bytes**,
SHA256 `4d8d79ae8eb14524c4b05b348ce07971149286d702c00a83257ed40cfd55a663`.
The real setup must preserve that exact configuration; the pure tests use clearly
synthetic configuration bytes and cannot establish publisher-code execution.

The existing runtime v1 schema binds all prefix files. This proposal adds:

- `wheel_provenance`: the verified complete wheel receipt, retaining origin/hash.
- `external_assets`: absolute original file byte/hash identities with roles,
  including base interpreter, stdlib and native libraries discovered during the
  reviewed deployment inventory and actual runtime handshake.
- `external_scope`: `explicit-reviewed-files; operating-system-dependencies-not-exhaustive`.

The required three roles are a completeness check on declared categories, not
proof that every possible dynamic dependency was discovered. Independently
enumerate the base standard library used by the venv (excluding foreign site
packages), extension/shared libraries and actual loaded mappings during the
bounded real worker run. Record any intentionally excluded OS dependency scope.
Do not derive whole-process immutability from `inventory_complete: true` alone.

The current runtime selector does **not** validate `external_assets` yet. It needs
a separate unchanged-tests-plus-new-RED extension before real execution can claim
this enlarged dependency scope. Architecture is coordinating that work. The
actual worker handshake must match Python/package versions, loaded implementation
files, the frozen configuration and enforced CPU policy. Disable bytecode writes
with `-B`/`PYTHONDONTWRITEBYTECODE=1`; keep temp/cache/output outside runtime/model
roots; then recheck the frozen manifest after the real run.

## Frozen RED scope

`test_environment_contract.py` specifies **39 cases**: one fixed-requirements
compatibility control; valid report-to-lock behavior; fourteen rejected report
variants; valid wheel inventory and four missing/stale/extra/link failures;
complete runtime inventory and eleven invalid environment variants; unchanged
saved manifest and five late prefix/external/saved-receipt changes.

Actual stub RED: **38 environment failures and one compatibility pass** within
the combined worker/environment gate of 65 cases, 64 failures, one pass,
zero errors/skips, 1.130 seconds. Guard
`3fd37bd2389d4bdaad6975129095b721`; inspected JUnit
`.runtime/cloud-reports/spleeter-worker-environment-red.xml`.

Implemented environment source SHA256:
`fb59a9a74948e0c355e257293d6d43bd29427a8613c72d55a6cbe02cde6d71f8`.
Frozen test SHA256:
`979c07f88b4a6ab6e3a4f37681208b30535765faada65b05ac6ddc85f7b8ec9e`.
Independent read-only review found no new concrete blocker within the four
inventory contracts. No package resolution or authentic loaded-runtime behavior
was established by that review.

Actual unchanged environment GREEN: **all 39 passed**, no errors/skips. This is
the environment subset of the inspected 130-case combined run, **104 passed and
26 new runtime-external dependency regressions failed**, no errors/skips,
4.133 seconds; guard `2194cd8dc8b7470b87b82ea232c5502c`; JUnit
`.runtime/cloud-reports/spleeter-worker-environment-first.xml`. The combined run
was not wholly GREEN. Those external dependency regressions are separately owned
by architecture; this environment result does not close them.

A scoped repeat, only if later changes justify it, is:

```bash
python scripts/run_guarded_check.py -- \
  python -m pytest -q \
  development/spleeter-environment-candidate/test_environment_contract.py \
  --junitxml=.runtime/cloud-reports/spleeter-environment-green.xml
```

This GREEN proves only these inventory contracts. Actual software acquisition,
isolated environment creation, offline provider behavior, native dependency
inventory and full-recording PJS separation remain separate gates.
