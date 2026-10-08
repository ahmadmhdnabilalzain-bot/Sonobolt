# Twenty-track sound admission: frozen RED packet

This packet tests one conservative scheduling policy in the genuine automatic
analyzer. It has not been executed. Production source and limits are unchanged.

The current shared deadline is 600 seconds with 90 seconds reserved for rendering
and 10 seconds for each later baseline. With 19 sources remaining, the first
optional window is `(600 - 90 - 19*10)/20 = 16` seconds. Dedicated voice cannot
fit its existing five-second minimum in its `16/9` weighted grant. Sound then
receives `16/8 = 2` seconds, which the current one-second sound minimum admits.

The proposed sound minimum is **10 seconds as a conservative admission policy**.
Authentic sound totals of approximately 6.5–7.3 seconds are total execution
observations, not isolated startup measurements or a guarantee for other audio.
This packet does not establish that an admitted worker will finish in 10 seconds.
An admitted fatal worker must still stop the enclosing analysis.

## Ten cases and expected outcome

Expected, before any run: **five feature failures and five controls**.

- One declaration case requires the sound branch to declare the ten-second floor.
- Three first-of-twenty cases retain the original budget and grants of 2, 1.75,
  and 1.375 seconds, requiring deferral before worker execution.
- One last-resource-cost case charges the observer's one second and requires
  deferral at 1.875 seconds without resetting the track window.
- One fully unfunded control retains unknown coverage and performs no discovery.
- Two fitting controls admit sound with the genuine 31.25- and 63.75-second
  two-track/final-track grants and retain partial, uncalibrated output semantics.
- Two admitted fatal controls run the actual `LocalAdapters.execute` dispatch
  and actual `jobs.run_worker`, substituting only the existing probe, Popen,
  process and learned-output fixture boundaries. Deadline and tree-memory faults
  must propagate the actual typed `WorkerResourceError`, clean the remembered
  owned identities, leave unrelated identities untouched, and publish no map.

The fatal controls do not synthesize a thrown fatal exception. The genuine jobs
supervisor derives it from its observed clock/process tree after its one owned
Popen call. No real process, decoder, model, audio or transition executes.

## Source epoch and next gate

`originals/automatic_analysis.py` and `originals/jobs.py` are byte-exact copies of
the current source. `SOURCE-ORIGIN.json` binds all 113 core Python files and three
existing pure fixture modules. Each case checks those original external bytes
before importing its subject. The full core inventory makes dependency drift
explicit, rather than accepting a changed source epoch silently.

This first epoch precedes the separately owned local-pulse planner integration.
If that integration changes a pinned file, preserve this packet and record a new
source-origin/freeze epoch before the actual RED run. Do not silently regenerate
expectations or use a stale packet against changed core bytes.

Parent-only, original enclosing guard; no extra model/API environment is needed:

```text
python scripts/run_guarded_check.py -- python -m pytest -q .runtime/staged-twenty-admission/test_twenty_admission.py --junitxml=.runtime/verification/twenty-admission-red.xml
```

Local checks are limited to Python AST/compile inspection and byte identities.
No tests/imported project code have run locally. The parent must inspect actual
RED results before authorizing a production policy change. Passing controls or a
future GREEN would establish this admission/software contract, not 20-song cold
runtime fit, musical analysis accuracy, a rendered mix or DJ artistry.
