# Fixed offline ANTLR builder (not executed)

The runner is [build_antlr.py](build_antlr.py). The parent launches the exact
reviewed script with primary `.venv/bin/python -B .../build_antlr.py --run` inside
the original project guard, retaining the whole 600-second and 3072-MiB limits.
No local build or import has been performed by this review.

The earlier system-site-packages proposal is preserved as
[frozen-original-isolated-builder-proposal.md](frozen-original-isolated-builder-proposal.md).
That proposal would inherit the base interpreter's global packages, not reliably
the primary venv's packages, so it is superseded.

The runner binds all declared pip and setuptools distribution files, their
versions, original interpreter bytes, guard ancestry/code, its own source and
exactly four frozen inputs: wheel 0.45.1, ANTLR 4.9.3 source, and their hash locks.
It requires primary setuptools 65.5.1 and absence of wheel in the primary site.
It creates an exclusive UUID builder directory, copies only bounded hash-checked
inputs and preserves a complete original-provider inventory plus its hash.

The new venv uses `--without-pip` without system site packages. Child commands
receive only the explicit primary site-packages PYTHONPATH, disabled user site
and disabled bytecode writes. Temporary and build output paths belong to the
new builder. This reuses pip/setuptools read-only; it isolates writes and is
not a hermetic environment. The runner installs only reviewed wheel into the
new venv with no index, dependencies or cache and the exact hash lock. It then
checks new sys.prefix, wheel 0.45.1 inside that prefix, setuptools 65.5.1 and
exact primary setuptools/pip module paths.

The ANTLR build uses the new Python and inherited pip with `--isolated`,
`--no-cache-dir`, `--no-index`, `--no-deps`, `--no-build-isolation`,
`--require-hashes`, the frozen local source hash lock and owned inputs/output.
The original whole deadline covers discovery, preparation, commands and audits;
child processes run in owned process groups and are killed on timeout/failure.

The original provider distributions/interpreter/code/inputs are fully hashed
again after the build. Installed builder wheel bytes and prefix membership
must stay unchanged. Exactly one expected ANTLR wheel is recorded by size/SHA.
Receipts and logs remain in the owned builder directory, and the small receipt
is also emitted to guard-owned stdout. A failed outer guard invalidates any
earlier success receipt. No primary packages are installed or replaced.

The output wheel still needs a separate safe ZIP/RECORD/member/metadata and source
relationship audit before runtime installation or use in the modern binary-only
resolver. Preserve exact wheel and ANTLR notices. Actual build compatibility,
resolved dependencies and CPU model startup remain pending.
