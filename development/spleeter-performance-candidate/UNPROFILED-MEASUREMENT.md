# Fixed unprofiled lifecycle probe

Status: source-only, parent-owned guarded execution pending. Original profiled
probe `measure_verifier_lifecycle.py` remains byte-identical at SHA
`18edf66895cea474fb60df18d66fcca0e2082c7c4056f2772cd8726bf428d513`.

The new `measure_verifier_lifecycle_unprofiled.py` retains the same fixed v2
runtime/model roots, original a149 probe and six authority pins, exact earned
964154 verifier, genuine guard ancestry check and whole 600-second allowance.
It performs exactly three phases: original discovery, genuine verifier baseline,
one full original-byte repeat. It neither imports numerical/model libraries nor
changes an environment, writes files or launches another process.

The timing wrapper only records `time.monotonic()` around each genuine call.
It does not enable cProfile or any other tracing/profiling hook, and rejects
active Python profile/trace hooks at its boundaries. The reused original a149
module imports its standard-library profiling modules but its main is never
invoked and no profiler is enabled. There are no function counts, self times or
cumulative-time claims in the new report.

The three wall times exclude the small fixed-authority reads immediately around
them; the whole elapsed measurement and external guard include those reads and
all setup/publication work. Linux `RUSAGE_SELF` reports process peak RSS through
report preparation, explicitly separate from the outer guard's final whole-run
process-tree RSS/elapsed measurements. Require exit zero and successful guard.

The original selection buffer is retained through all phases and publication.
After stdout/flush, the same small code/receipt pins, selection buffer, original
guard identity, numerical-import absence and deadline are rechecked. There is
no hidden fourth full-asset pass; full selected-byte verification ends with the
measured repeat. This remains a measurement-only receipt, not model publication.

The fixed parent command, within the existing 600-second / 3072-MiB guard:

```text
.venv/bin/python -B development/spleeter-performance-candidate/measure_verifier_lifecycle_unprofiled.py --run
```

Bind the new development script's exact bytes before launch. Reuse all previous
original authorities unchanged. Filesystem cache and system load remain possible
timing effects. These numbers may guide the next bounded integration decision;
they do not establish model speed, full PJS completion or musical accuracy.

Local verification is restricted to AST/compile-without-execution and small
source byte hashes. No probe, model, imports of project code or tests ran locally.
