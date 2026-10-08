# Supplemental caller-clock and absolute-deadline RED

The existing 16-file `b6c06594...` implementation epoch and all original 24
tests remain unchanged. The parent observed actual 24 GREEN in guard
`ba3422d2c12341dba4da401ab9f761d1`: 24 passes, zero errors/failures/skips,
41.997 seconds JUnit; 43.011394711 seconds and 193.76171875 MiB in the sampled
outer guard. That gate does not exercise these newly identified boundaries.

Two additional cases install a caller clock on the real `ExecutionContext`
and retain the genuine connected fixture. The clock only changes a file at
the explicit boundary outside resource/dependency guard calls, after both
actual renders and predictions exist. It verifies original render/prediction
identities and actual plan identity before changing anything. The terminal
case appends one byte to the first rendered output; the pre-reference case
appends one byte to the saved baseline prediction. The former must not return
completed scores; the latter must fail before opening reference content.

The unchanged-clock control reaches both same boundary callbacks and verifies
the original output/prediction identities after a completed diagnostic. No
analysis, planner, selector, renderer publication, validator or byte reader
is replaced by these supplemental tests. The inherited numerical boundaries
remain explicit synthetic fixtures. Stack names are used only to avoid
triggering the clock mutation at an earlier resource/dependency observer;
the mutation remains applicable when the explicit boundary clock is moved
before the pure file check.

The absolute-deadline case constructs a genuine accepted `ExecutionContext`
with start `1514.177478542` and deadline `2114.1774785420002`. The latter is
exactly `start + 600` in binary floating point, while subtracting those
values produces `600.0000000000002`. A new driver subtraction must not reject
that context. The fifth case changes a fixture context to exceed its original
absolute 600-second allowance and requires rejection before any work.

Expected supplemental outcome before repair: three feature failures and two
controls. Combined with the actual unchanged 24 GREEN, the expected combined
29-case result is three failures and 26 passes. These are predictions, not
observed results. No implementation repair is authorized until the parent
observes this separate causal RED. No local imports or tests were run.

The current driver and GREEN freeze are preserved byte-for-byte as
`frozen-before-clock-admission-*`. This packet does not claim genuine music,
audibility, taste, expert-DJ acceptance or an authentic corpus execution.

```sh
PYTHONPATH=src .venv/bin/python -B -m pytest --import-mode=importlib -q development/jam-alt-transition-diagnostic-candidate/test_interval_observations.py development/jam-alt-transition-diagnostic-candidate/test_connected_pair.py development/jam-alt-transition-diagnostic-candidate/test_clock_admission.py --junitxml=.runtime/cloud-reports/jam-alt-transition-clock-admission-red.xml
```
