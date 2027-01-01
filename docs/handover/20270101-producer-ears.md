# Producer: the ears (1 January 2027)

Branch `claude/producer-ears-20270101`. Code `src/djai/lean/producer/hearing.py` and `taste.py`, tests
`tests/test_lean_producer_ears.py` and `tests/test_lean_producer_taste.py`.

**The result first: the listening model cannot judge a remix. Do not build a listening gate again.** It was examined twice on
the real service, by two methods, and failed both. It stays only for what it can be checked on.

## What is left

| Call | Gives | Sends |
| --- | --- | --- |
| `hearing.meet(material, ears) -> str` | the original before the plan, each answer set beside what was measured (tempo, voice or not, which passage is the chorus) | 3 cuts and one chorus/verse pair in both orders |
| `taste.know(material, ears) -> dict` | the original passage by passage: family, region, what carries the tune, where an instrumental figure returns | one cut per 8 bars |
| `hearing.compare(a, b, question, ears, element=...)` | which of two versions of **one element** (a drum kit, a voice loop), or no answer | both orders, equal loudness |
| `hearing.hear(...)` | nothing, `[]` | nothing |
| `hearing.compare(...)` without `element` | "not asked" | nothing |
| `taste.candidates(score, material)` | the scores to try for a drop's lead, no listening: the song's own recorded hook, then each fitting recorded instrument under it (`instrument_fit`), then the score as written | nothing |
| `taste.gate(...)` | "not listened"; goes when the producer stops calling it | nothing |

**The rule for every listening set of single elements:** it holds a known bad example, one the owner refused. If that one is
not clearly last, the set is void and says so. No answer is never a pass.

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

## What it was right about, and what it was not

* Right: the family of music of store 66 (Arabic pop, 16 of 16 passages); an old drum kit heard against released drums,
  drums and bass alone (0 of 6 won, the faults named: thin, boxy, snare too loud); the lead's report, few answers.
* Wrong or useless: whole-mix quality by any method; "would people sing this back" (yes to all 16 passages of store 66);
  a missing bass (it did not notice; the owner did at once); instrument names (loose).

## Money

Prices as `listen_api` has them. One request of a few seconds: US$0.0007; of two 15 s clips: about US$0.003. This session
spent US$0.26; the lead's two exams US$2.53. Token counts at the adapter's prices, not a bill.

## Measured and limits

* Tests use stand-ins only: they show the logic, not what the real listener hears.
* Mono, 16 kHz: width and the top octave are not judged.
* The gate and the exam command as they were, with their tests, are at commit `c03eb263`.
