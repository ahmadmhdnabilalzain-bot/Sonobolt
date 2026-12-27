# The blind choice with old and corrected facts (words only), 27 December 2026

**Fail both ways.** With the first wording it refused nearly everything; with the facts corrected and explained it would
deliver all four, the one the owner rejected included. Four songs known to us prove little; counts only.

Same pinned model, same question, 2 repeats, 32 requests, none repeated, all pinned: 217,349 input and 9,995 output tokens,
1.41 USD. Cases rendered and committed before the run (`choice-cases-20261227.json`), definitions in
`FACT-MEANINGS-INTRO.md`; rows in `choice-words-2-20261227.result.json`.

**The first wording was wrong, not only unexplained.** Its voice figure was the loop stage's reading of the source bars before
removal (11.8, -5.3, -7.1 dB); the built intros pass `intro_vocal` (-60, -60, -27.2, -60 dB). Its "phrase not confirmed" was
the loop stage's rough reading; the built files of 34, 36 and 33 pass the calibrated `intro_phrase`. The corrected wording
gives the built file's checks and says which figure is which.

## Would it deliver the best candidate?

| Song | Owner | First wording | Corrected wording |
|---|---|---|---|
| 34 | rejected | 0 of 2 | **2 of 2** |
| 36 | accepted, melody too full | 0 of 2 | 2 of 2 |
| 33 | accepted | 0 of 2 | 2 of 2 |
| 44 | accepted | 1 of 2 | 2 of 2 |

## Which candidate is best?

A (the engine's own pick) in 15 of 16 answers; B once (44, first wording). 34 and 36 have one candidate, so there is no
choice to make on them.

Melody "thinner": 36 in 4 of 4; 44 in 1 of 4; 34 and 33 in 0 of 4.

## Why 34 gets through

The corrected facts hold nothing that says what was wrong with it: its own checks pass, and the only mark is bar 1 played
twice. The owner's verdict recorded almost no drums or bass in that intro. **No fact gives the drums and bass level of the
intro's own bars**; "the song's own drums" describes the whole song. That is a gap in what code tells the agent. It was not
added and rerun here: it needs deciding first, from the candidate listing's per-bar levels, for every song.
