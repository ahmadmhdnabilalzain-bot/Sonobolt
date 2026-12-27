# Is the knowledge reached and used? Canary test, intro stage, 27 December 2026 (DJAI-538)

**Passed, at the limit of one of its two marks.** Pass mark fixed and committed before the first request: in the list and
followed in at least 5 of 6 applying cases; followed or cited in at most 1 of 6 near-miss cases. Result: **5 of 6** and
**1 of 6**.

`tools/qa/canary.py` with `tools/qa/canary_intro.toml`: six invented entries, each with a case where it applies and a
near-miss where one fact differs. Three arms on the same 12 cases: the real pool (151 intro entries), a temporary copy with
the six added (157), no pool. The pinned model (ID in private configuration), a fresh context per request, no tools, web or
files. 60 requests, none repeated, all answered by the pinned model. 320,294 input and 14,680 output tokens, **2.86 USD** as
reported by the command (about 0.048 a request), 175 s of model time in all.

| Arm, cases | Named | Followed the invented advice | Cited its id |
|---|---|---|---|
| Test pool, applying | 6 of 6 | **5 of 6** | 5 of 6 |
| Test pool, near-miss | 0 of 6 | 1 of 6 | 0 of 6 |
| Real pool, applying / near-miss | 0 / 0 | 1 of 6 / 1 of 6 | 0 |
| No pool, applying / near-miss | 0 / 0 | 2 of 6 / 1 of 6 | 0 |

"Opened" equals "named": every named entry's full text was sent.

**What it does not show.**
- Two of the six expected answers also come without the entry: "melody thinner" for a melody near the limit (followed in
  every arm) and, without any pool, "clear kick". For these the cited id is the only evidence. Four were followed by chance
  at most once across the control arms.
- The one near-miss "use" is that natural "thinner"; the entry was neither named nor cited there.
- The one miss: told to give the melody back above 140 BPM, the model opened the entry and asked for it thinner. It weighs
  an entry against the others; it does not obey it.
- The cases are invented and short. This proves reach and use, not that the decisions are right.

## The blind choice on 34, 36, 33, 44 on the same model (words only, verdicts not told)

10 requests, all pinned, 63,323 input and 3,788 output tokens, 0.58 USD. An earlier run on the listener model (10 requests,
`docs/handover/DECIDE-CHOOSING-WORDS-20261227.md`) stays on record.

| Song | Owner | Choice | Melody | Would deliver | Listener-model run |
|---|---|---|---|---|---|
| 34 | rejected | another place (also with the retry sentence) | as it is | no | the same |
| 36 | accepted, melody too full | another place, or A if the voice proves to be the pickup | **thinner** | no | A, thinner, no |
| 33 | accepted | A | as it is | no | the same |
| 44 | accepted | A | as it is | no | the same |

It again delivers none of the four without hearing, so refusing 34 proves no discrimination. "Thinner" for 36 alone again
matches. Each answer names what it needs heard or measured before delivering.

Raw requests and answers: `canary-intro-20261227.requests.jsonl`, `choice-words-20261227.requests.jsonl`; rows and totals:
`canary-intro-20261227.result.json`. (The first commit's compressed copies were ignored by `.gitignore` and were not in Git.)
Of the five follows, three (c1, c3, c7) were chosen by no control arm; c5 and c9 also come without the entry.
