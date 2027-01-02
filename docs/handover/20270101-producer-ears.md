# Producer: the ears (1 January 2027)

Branch `claude/producer-ears-20270101`. Code `src/djai/lean/producer/hearing.py` and `taste.py`, tests
`tests/test_lean_producer_ears.py` and `tests/test_lean_producer_taste.py`.

**The result first: the listening model does not judge, neither a remix nor a single element. Do not build a listening gate
again.** It was examined five times on the real service and failed each time. It only DESCRIBES, before the build
(instruments, the hook, words, sections), and even there an answer is used only where it agrees with a measurement or with
the same question on another passage.

## What is left

| Call | Gives | Sends |
| --- | --- | --- |
| `hearing.meet(material, ears) -> str` | the original before the plan, each answer set beside what was measured (tempo, voice or not, which passage is the chorus); says "do not rely" when most checks fail | 3 cuts and one chorus/verse pair in both orders |
| `taste.know(material, ears) -> dict` | passage by passage: family and region (kept only when a second passage says the same), where an instrumental figure returns (two passages or none), what carries the tune (kept only where it agrees with whether singing is measured there) | one cut per 8 bars |
| `hearing.hear(...)` | nothing, `[]` | nothing |
| `hearing.compare(...)` | "not asked" | nothing |
| `taste.candidates(score, material)` | scores to try for a drop's lead, no listening: the song's own recorded hook, then each fitting recorded instrument under it (`instrument_fit`), then the score as written | nothing |
| `taste.gate(...)` | "not listened"; goes when the producer stops calling it | nothing |

**A listening comparison may only ever be reported with its known bad example, its count of which position was chosen, and a
repeat on other bars.** No answer is never a pass.

Nothing is sent unless `DJAI_LISTENER=qwen`, the audit switch and a cap in dollars are all there. Answers are kept by the
content of what was asked (`ears_heard/`), spending in `ears_spend.json`.

## Exam 1: questions about each remix (570 answers, US$1.59, run by the lead)

Released remixes (set1 to set6; 3a and 3b are two of one original) should pass, refused ones (refused1 to 3: demos of store
66; refused4: a full-length remix of it) should fail; halfway1 is the owner's "70 to 80 % match". Three repeats each, both
orders. Y / n / - = yes, no, undecided.

| id | same_song | remixed | same_family | belongs | not_generic | hits |
| --- | --- | --- | --- | --- | --- | --- |
| set1 | YYY | --- | YYY | -YY | YYY | --- |
| set2 | -YY | YYY | YYY | nnn | YYY | Y-- |
| set3a | YYY | YYY | YYY | nnn | YYY | YYY |
| set3b | YY- | YYY | YYY | n-- | YYY | YYY |
| set4 | nYY | --Y | YYY | nnn | --Y | YYY |
| set5 | -YY | YY- | YYY | n-- | --- | YYY |
| set6 | --- | -Yn | YYY | nn- | n-- | YYY |
| refused1 | --Y | YYY | YYY | nnn | Y-- | Y-- |
| refused2 | Y-Y | -YY | YYY | n-n | YY- | -n- |
| refused3 | YYY | YYY | YYY | n-n | YYY | -n- |
| refused4 | Yn- | YYY | YYY | n-n | --- | --Y |
| halfway1 | Y-- | YYY | YYY | nnn | --- | Y-- |

**NOT PASSED.** Released passed 0 of 7. Refused failed 4 of 4, for the same reason the released ones did. The original against
itself was refused 6 of 6; the wrong original was told apart 4 of 6 (one undecided, one taken for the same song).
`belongs` is the wrong question (a released club remix often gives the tune to a sound foreign to the original; inside store
66 it did separate); `same_family` says yes to everything; `not_generic` does not separate; the "weak" words for the refused
ones were one stock answer (muffled, echo, distorted, noisy), so the keyword match "near the owner's words 4 of 4" proves
nothing.

## Exam 2: each of ours directly against each released one (252 answers, US$0.94, run by the lead)

Both orders, equal loudness, 15 s of drop; rules fixed before the run. "More like a finished, released record?": each refused
one won **11 of 14** (79 %) against released remixes, halfway1 10 of 14; released against released, of 12: set1 9, set2 5,
set3a 6, set3b 5, set4 10, set5 5, set6 2. On the released controls the second clip won 29 of 42 (69 %). "Kick and bass
fuller, tighter?": refused 7, 6, 5, 10 of 14. "Lead fits with better taste?": 5, 5, 6, 7 of 14 (no released controls).

**NOT PASSED, and worse: the listener prefers what the owner refused.** In its words ours are "cleaner, wider stereo, polished"
and the released ones "muddy, narrow, harsh, lo-fi". Part of that may come from the released clips being cut from mp3 files:
possible, not tested. These twelve recordings have now been used twice; a third listening exam needs fresh cases.

## Exams 3 and 4: drum kits with bass, drums and bass alone (US$0.41 together, run by the lead)

New kits, the first (known bad) kits and three released beats.

* **Format A** (two 4-bar windows; which is better, why, which sounds cheap), 96 answers: **the second clip was chosen 86 of
  96 times. Void.**
* **Format B** (the question of the earlier drum test word for word, on bars 2 to 6), 48 answers, second chosen 23 of 48:
  the known bad kits won 5 of 18 against released (limit fixed before: 25 %), the new kits 4 of 18, new against bad 2 of 6.
  The clear picture of the earlier test (old kits 0 of 6, club kit 4 of 4) **did not repeat on other bars of the same kits.**

## Exam 5: builds on store 66 (92 answers, US$0.41, run by the lead)

Ten kinds of build, three released passages and the refused build, both orders: the second clip was chosen 73 times, no kind
beat the refused one in both orders. **Void.** That was the last exam.

## What it was right about, and what it was not

* Right: the family of music of store 66 (Arabic pop, 16 of 16 passages).
* Wrong or useless: quality by any method, of a whole mix or of drums alone; "would people sing this back" (yes to all 16 passages of store 66);
  a missing bass (it did not notice; the owner did at once); instrument names (loose).

## Money

Prices as `listen_api` has them. One request of a few seconds: US$0.0007; of two 15 s clips: about US$0.003. This session
spent US$0.26; the lead's five exams US$3.35. Token counts at the adapter's prices, not a bill.

## Measured and limits

* Tests use stand-ins only: they show the logic, not what the real listener hears.
* Mono, 16 kHz: width and the top octave are not judged.
* The gate, the exam command and the pair comparison as they were, with their tests, are at commit `c03eb263`.
