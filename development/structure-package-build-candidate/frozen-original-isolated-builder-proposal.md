# Isolated ANTLR builder proposal (not executed)

Use the already reviewed ANTLR 4.9.3 sdist and wheel 0.45.1. Keep all build outputs
and the wheel installation in a fresh owned build directory. Preserve the primary
Codespace environment. The parent runs the whole preparation and build under the
existing resource guard and source-identity checks.

1. Bind the actual primary Python 3.11 interpreter, pip, setuptools 65.5.1 and
   their file origins/bytes. Require the expected setuptools version. Verify the
   reviewed sdist (117,034 bytes / f224469b...) and wheel (72,494 / 708e7481...).
2. Create an exclusive new build directory; fail if it exists. Copy only the
   verified two archives and two hash-lock files into its owned inputs directory.
3. Create a fresh venv with `python -m venv --without-pip --system-site-packages
   <build>/venv`. Disable user-site imports for these child commands. This reuses
   the primary pip/setuptools read-only; it is write isolation, not hermeticity.
4. Run the new venv's Python to install only wheel from the reviewed local input:

   ```sh
   <build>/venv/bin/python -m pip --isolated install --no-index --no-deps \
     --require-hashes --find-links <build>/inputs \
     -r <build>/inputs/builder-wheel.requirements.txt
   ```

5. Verify that `sys.prefix` is the new venv, wheel 0.45.1 resolves inside it,
   setuptools is the original bound 65.5.1, pip is the original bound provider,
   and no primary build-tool bytes changed. Bind the installed wheel file closure.
6. Build only the reviewed ANTLR source, with no dependency resolution or build
   isolation/network:

   ```sh
   <build>/venv/bin/python -m pip --isolated wheel --no-index --no-deps \
     --no-build-isolation --require-hashes --find-links <build>/inputs \
     -r <build>/inputs/antlr-source-build.requirements.txt \
     --wheel-dir <build>/built
   ```

7. Audit the generated ANTLR wheel's exact size/SHA, safe complete ZIP members,
   RECORD, metadata, runtime entry points/script and original source member
   relationship. Record original source/interpreter/pip/setuptools/wheel
   identities and prove the primary environment stayed unchanged. Keep ANTLR's
   separate exact publisher BSD notice. Only then use this generated wheel in
   the next strictly pinned binary-only resolver plan.

No command above has been executed by this intake. Do not copy the whole primary
environment or install wheel into it. Actual build compatibility, resulting wheel
identity, full dependency resolution and CPU section-model startup remain pending.
