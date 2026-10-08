# Twenty-track sound admission: frozen RED packet

This packet tests one conservative scheduling policy in the genuine automatic
analyzer. The original RED ran in the cloud: five intended failures and five
passing controls, zero errors/skips, JUnit 0.471 seconds. The original six-file
packet is preserved byte-exact under `frozen-red-epoch/`, and the four literal
receipts are retained under `actual-red/`. Production source and limits remain
unchanged. The staged repair awaits actual GREEN.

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

Actual original RED: **five feature failures and five passing controls**.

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

`originals/jobs.py` remains a byte-exact copy of current production. The staged
`originals/automatic_analysis.py` differs from its preserved original by exactly
one keyword: `minimum_startup_seconds=10.` on the sound branch. The existing
startup admission machinery is unchanged. `SOURCE-ORIGIN.json` binds all 113
unchanged core Python files and three
existing pure fixture modules. Each case checks those original external bytes
before importing its subject. The full core inventory makes dependency drift
explicit, rather than accepting a changed source epoch silently.

The actual RED and pending GREEN both precede the separately owned local-pulse
planner production integration. No source epoch was silently regenerated.
`RED-FREEZE.json` describes the historical original packet; `GREEN-FREEZE.json`
describes the staged repair. All original test bytes and bodies are unchanged.

Parent-only, original enclosing guard; no extra model/API environment is needed:

```text
PYTHONPATH=/workspaces/djai-engine/src .venv/bin/python -B scripts/run_guarded_check.py -- .venv/bin/python -B -m pytest -q .runtime/staged-twenty-admission/test_twenty_admission.py --junitxml=.runtime/verification/twenty-admission-green.xml
```

Local checks are limited to Python AST/compile inspection and byte identities.
No tests/imported project code have run locally. The actual RED authorized only
this staged minimum repair; production integration awaits GREEN. Passing controls or a
future GREEN would establish this admission/software contract, not 20-song cold
runtime fit, musical analysis accuracy, a rendered mix or DJ artistry.
