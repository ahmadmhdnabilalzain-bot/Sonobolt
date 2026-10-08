# Receipt-fixture portability epoch

## Actual trigger and narrow repair

Parent inspected GitHub Actions37729013142 at source d692:1,434 collected,
1,394 passed,5 skipped and35 setup errors. These35 admission cases depended on
absent historical b535 Codespace paths when `.runtime/cloud-reports` was not
present. This was a fixture lookup defect, not35 observed admission failures.
The other six forward cases, historical30 and product32 passed in that run.
These CI counts are parent-provided evidence, not a locally rerun suite.

`frozen-before-portability-test_stem_admission.py` retains exact9,747-byte
55934a585aefbee35838d6cb9424442a1146cff1bd35f1a1d540bfc8862a2a30.
Only the `payloads` fixture changed: prefer an existing per-role active copy at
`.runtime/cloud-reports`; otherwise read the fixed published copy under
`evidence/cloud/2026-10-07/post4fede`. The exact original byte/SHA assertion still
runs on the actual read buffer. An existing invalid active file does not fall
back. No receipt pin, historical producer path inside the JSON, data content,
admission rule, forward source, resource cap or original test assertion changed.
All nine original `test_*` function ASTs, including decorators, are identical.

## Causal clean-checkout tests

Four new tests invoke the actual decorated fixture's underlying function in an
isolated temporary checkout, copying the five authentic published metadata
files. They cover Git-only success, valid active precedence over a conflicting
archive, corrupt active rejection without fallback and corrupt archive rejection.
A read observer calls the original file reader and rejects any path outside the
temporary checkout, preventing a still-existing historical cloud job from
accidentally making the old fixture pass. Receipt pins/producer paths are never
patched. Corruption negatives require the intended file to have actually been
read. No audio, model asset or project/numerical execution is involved.

The explicit test-only environment selector `DJAI_STEM_PORTABILITY_ORIGINAL=1`
loads the preserved fixture for a causal comparison. Expected static result:
three failures and one corruption control pass. This prediction is not actual
RED evidence. Unset selects the repaired fixture; root owns both cloud gates.

```text
DJAI_STEM_PORTABILITY_ORIGINAL=1 .venv/bin/python -B -m pytest -q --import-mode=importlib development/structure-v3-forward-candidate/test_receipt_portability.py --junitxml=.runtime/cloud-reports/structure-v3-receipt-portability-red.xml

.venv/bin/python -B -m pytest -q --import-mode=importlib development/structure-v3-forward-candidate/test_stem_admission.py development/structure-v3-forward-candidate/test_final_input_order.py development/structure-v3-forward-candidate/test_receipt_portability.py --junitxml=.runtime/cloud-reports/structure-v3-receipt-portability-green.xml
```

Run through the existing sampled outer guard at600seconds/3072MiB/floor256.
For the first command, place the environment assignment before the guard, not
as a command executable. The second command expects45 cases (36+5+4). No local
pytest/imports/cloud/model job was run during preparation; local checks were
stdlib hashes, AST comparison and compile-without-execution only.

## Historical identity scope

`AUTHENTIC-RELEASE.json`, ACTUAL41, ACTUAL-V3-FORWARD, old RED/GREEN freezes and
all original source/test archives remain unchanged historical evidence. Their
55934 fixture pin correctly identifies the original successful and later
nonportable epoch. `PORTABILITY-RELEASE.json` identifies the new fixture-only
epoch and the five exact published files. It does not supersede or recreate
actual model execution, confer musical acceptance, or relocate producer paths.
