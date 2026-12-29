# Is an entry reached at a join and in the set order? (DJAI-538), 27 December 2026

**`set_mind` passes (opened 5 of 6). `dj_mind` fails (3 of 6).** Mark fixed and committed before the first request: opened in
at least 5 of 6 applying cases. `tools/qa/canary_reach.py` runs `dj_mind.consult` and `set_mind.think` (stopped after its
first question) with the pinned model in place of theirs. 6 invented entries a stage, an applying case and a near-miss each.
48 requests, none repeated, all pinned.

| Stage | Catalogue lines | Opened, applying | Opened, near-miss | Named in the real-pool arm | Input / output tokens | USD |
|---|---|---|---|---|---|---|
| Join (`dj_mind`) | 231 | **3 of 6** | 0 of 6 | 0 | 273,010 / 6,413 | 2.31 |
| Set order (`set_mind`) | 55 | **5 of 6** | 0 of 6 | 0 | 112,861 / 3,910 | 0.98 |

**Join.** Every answer named exactly 12 ids, the limit. The three misses (kickless exit, short outgoing song, thin stems
under a chorus) were listed among 231 lines and left out. The limit of 12 out of 231, not the list itself, is where reach
is lost; which of the two to change is a design choice, not made here.

## Findings: following the advice cannot be tested the way the intro step was

- **Join:** words only name entries. Their text goes into the question the ears compare by; without audio the rulebook's
  choice plays. So with no audio **the knowledge cannot change a join at all**.
- **Set order:** the first request proposes an order having seen only each entry's "when" line; the full text arrives in the
  two later requests, which only choose among orders already built. A rule that needs a particular order can be followed
  only if that order is among them. A follow test would take 3 requests a case, 72 for two arms of 12, over the 40 allowed.

Not changed: neither step, nor the test to make them pass.
