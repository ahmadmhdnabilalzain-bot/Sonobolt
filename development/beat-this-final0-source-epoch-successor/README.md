# Reviewed final0 source epoch successor

This bounded repair associates the already reviewed additive final0 profile with
the existing exact pYIN and discovery source admissions. It changes no analysis
implementation, test body, source membership, guard predicate, CI protection or
qualification status. Fresh cloud verification is required.

## Observed failure

Run38798214249 at `ae6edc8255a512b550618ffb61ec9548d90f250b`
failed the exact pYIN production connection step on Ubuntu and Windows. Both
platforms completed the base suite with1984cases, zero failures/errors and12
skips. Each pYIN suite then produced28setup errors before its controls ran:

- `tests/conftest.py:106`: exactly one complete source/test epoch must match.
- `tests/test_pyin_implementation_closure.py:84`: exactly one complete source
  and test epoch is required; no mixed-file union.

The workflow correctly selected `DJAI_PYIN_CANONICAL=1`. This was a genuine
source-admission refusal. No inference about numerical pYIN failure follows
from controls that never reached their bodies. `EPOCH-DELTA.json` records exact
artifact ZIP and JUnit identities for both platforms.

## Exact cause and reviewed scope

The complete actual canonical tree still contains124production modules and135
permanent tests. Compared with reviewed pre-profile head
`87143178820b71a05fc9389a0b9ac65fa009a873`, exactly two production bodies changed:

- `src/djai/models.py`: explicit separate final0 setup/read/inference profile;
  actual SHA `8822dd1c298c470a52dbb185c9ebf64b7a31b22892c8a487912b83aee1ab306f`.
- `src/djai/intro_rhythm_worker.py`: explicit final0 routing and before/after
  checkpoint/profile provenance; actual SHA
  `84b17308f8c1eab78b472942ab32678d93c4bcdf2dcb18f243b3a3cd847d90f6`.

All122other production bodies and all135permanent test bodies are byte-identical.
The complete source tree at the failed head and this repair's parent
`97cd0ebc573ed691cbebc9116a5c254208b8024f` is identical. The retained current
pYIN association and discovery template still described the pre-profile two
bodies. Every other one of their259rows already matched. The six canonical
pYIN subjects retain identical complete ASTs, including recurrence, frontend,
tracking, worker, automatic analysis and controller code.

## Minimal connected changes

1. `CURRENT-SOURCE-ASSOCIATION.json` retains its schema, both epoch labels,
   memberships, historical private origin, entire baseline epoch, permanent test
   epochs, setup identities and every original held file. Only the two reviewed
   integrated production identities advance. The literal predecessor association,
   predecessor discovery template and delta are added as held metadata, so the
   unchanged pYIN fixtures capture and reprove them through finality.
2. `CANONICAL-EPOCH-TEMPLATE.json` advances those same two rows. All259rows,
   original discovery subject identity, membership and counts remain exact.
3. `prepare_epoch.py` changes only its literal `TEMPLATE_SHA256` association to
   that reviewed new template. Every function AST is unchanged. The original
   seven-row discovery control freeze, historical qualification metadata,
   native guards, template checks, whole-tree snapshots and finality proofs are
   retained. This avoids fixing pYIN only to encounter the same stale association
   at the immediately following discovery step.

Both predecessor JSON bodies remain literal under `predecessor/`; neither is
rewritten into a claim about newer execution. `SOURCE-ORIGIN.json` and private
mode remain unchanged. No per-file union of old and new epochs is admitted.
The refreshed integrated epoch must match every current production and test
identity together, while a historical combination continues to refuse.

## Validation and limits

Preparation performed only stdlib JSON/XML/Git/source inspection: both fixed
small metadata archives passed exact size/SHA/CRC validation; whole259-row
before/current comparisons and unchanged pYIN/discovery AST checks passed.
No local target import/test, audio decoding, DSP, learned model acquisition or
inference occurred. The new source association does not inherit an earlier
qualification or turn an unreached test into a pass.

The same guarded base,28pYIN and discovery controls need fresh Linux and Windows
execution after independent source review. Independent source-epoch controls
should also reject changed model bytes, changed worker bytes and historical
mixed epochs. The broader121/134 manual qualifier/current-publication metadata
is a separate remaining scope; it and branch protection are unchanged here.
This repair gives no merge clearance, Verified integration result, professional
audio judgment or musical acceptance.
