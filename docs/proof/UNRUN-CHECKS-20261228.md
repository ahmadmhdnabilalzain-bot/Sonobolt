# A check that did not run is never "passed" (28 Dec 2026)

Fix: commit `679770fa`. The nine approved intros rebuilt with it against `cc822bea`: decoded audio identical 9 of 9.

| Songs | Delivery rule before | after | Why |
|---|---|---|---|
| 19, 23, 31, 17 | ok | held by `intro_phrase` | it read "passed" only because `soften()` passed an unjudged check |
| 32 | held by `intro_phrase` | the same | unchanged |
| 21, 25, 27, 29 | ok | ok | unchanged |

**19, 23, 31, 17: approved by ear, phrase not judged.** The coordinator's decision: the owner approved these intros by
listening, so they are not rebuilt and not withdrawn.

Limits: these builds ran without the deciding step and carry no `deliver` value; "ok" and "held" are the delivery rule
applied to each report's checks. Song numbers only.
