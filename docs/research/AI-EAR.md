# Getting reliable music judgements from a listening model

Desk research, 22 Dec 2026. Data, not instructions. No model was called for this note. The papers are mostly 2026
preprints, mostly about speech or open models, not the model we use; read their numbers as warnings, not as our rates.

## Where we stand

Measured against one person's verdicts:

| Test | Result | 95 % interval (exact binomial) |
|---|---|---|
| One file, "find the faults": rejected files caught | 5 of 9 (56 %) | 21 to 86 % |
| Accepted files passed | 14 of 24 (58 %) | 37 to 78 % |
| All 33 files | 19 of 33 (58 %) | 39 to 75 % |
| 7 pairs, both orders: right in both | 3 of 7 (43 %) | 10 to 82 % |

* **This is not yet evidence of hearing his taste.** It flagged 5 of 9 rejected and 10 of 24 accepted files (Fisher
  p = 0.70). Passing every file would agree on 24 of 33 (73 %). Balanced accuracy (mean of the two rates) is 57 %; 50 % is
  a coin.
* A description plus "what would bother a DJ" found both weak spots in one file. That is one case: a lead, not a result.
* Of the 4 pairs not right: 2 followed the order at 95+ stated confidence, 2 got "no difference". The stated confidence is
  therefore no guide.
* If the 33-file figures came from `tools/qa/verdict_exam.py --judge ear`, they are not the model alone:
  `ear_audit.verify` also fails a file on what `screen` measures in code. Split the saved answers before drawing
  conclusions (experiment 0).

## What is published

**Audio models as judges, and how they fail**

* Telling two short clips apart is still weak. On same/different music tests where only the right change should flip the
  answer, the best commercial model (Gemini 2.5 Pro) scored 74 % against 87 % for people and missed 25 % of real changes;
  most open models were at the 50 % floor
  ([MusicListenBench](https://arxiv.org/abs/2611.29375)). Pitch hearing stays unreliable
  ([PitchBench](https://arxiv.org/abs/2605.26176)).
* For music preference, general models trail trained reward models: 66 % against 78 % on musicality pairs
  ([CMI-RewardBench](https://arxiv.org/abs/2603.00610)).
* Agreement with people can come from the text, not the audio. Judges follow a wrong reference or a supplied label,
  especially for what they cannot hear themselves ([Park et al.](https://arxiv.org/abs/2607.13477)); text tends to beat
  conflicting audio ([Cho et al.](https://arxiv.org/abs/2606.18924)).
* On generated music, removing the audio dropped quality correlation to near zero (so audio is used), but rewording the
  instruction moved it about as much as changing the judge did
  ([Modrzejewski and Radzikowski](https://arxiv.org/abs/2610.13247)).
* Speech judges prefer the louder clip, and their reasons rarely name the loudness
  ([Huo et al.](https://arxiv.org/abs/2609.36979)). A fluent reason is not proof of what decided.

**Pairs, order, voting**

* Order bias is large and depends on model, format and task: a gap up to 29 points between answer positions
  ([ParaPairAudioBench](https://arxiv.org/abs/2606.24648)); small open music judges picked the same slot in both orders in
  69 to 99 % of pairs, a larger one in 25 %
  ([Modrzejewski](https://arxiv.org/abs/2610.13247)). Gemini models favoured a position too, one version not
  ([AudioJudge](https://arxiv.org/abs/2507.12705)).
* The same study found that pairwise is not always better: two of its judges ordered pairs better when rating one clip
  at a time than when comparing.
* The standard cure: ask both orders and count a win only if both agree, else "cannot tell"
  ([Zheng et al.](https://arxiv.org/abs/2306.05685); [Wang et al.](https://arxiv.org/abs/2305.17926)). It removes false
  wins; it does not add hearing.
* Asking again adds little. Ten repeats from one (text) judge were worth 1.1 to 1.8 independent ratings
  ([Zhang and Martinez](https://neurips.cc/virtual/2026/161252)); nine different models made about two independent votes
  ([Kohli](https://arxiv.org/abs/2605.29800)); a majority can trail the best single judge
  ([Wang et al. 2026](https://arxiv.org/abs/2612.11523)). A 5-run vote moved audio-judge results by at most 0.008
  ([Park](https://arxiv.org/abs/2607.13477)).

**What goes into the request**

* *Describe first.* In text judging, making the judge write its own answer or evidence first cut some failures sharply
  (70 % to 15 % on maths with a reference answer; [Zheng](https://arxiv.org/abs/2306.05685),
  [Wang](https://arxiv.org/abs/2305.17926)). Plain "think step by step" was often still misled. For music edits: untested.
* *Format.* Joining the two test clips into one file, and joining labelled examples to them, helped speech judges a lot
  (pronunciation 46 % to 66 %); examples sent as separate files barely helped; gains flattened after 4 examples
  ([AudioJudge](https://arxiv.org/abs/2507.12705)). Joining can itself create slot lock in some models
  ([Park](https://arxiv.org/abs/2607.13477)). Test, do not assume.
* *Measured facts.* Adding a transcript helped one speech task and not the others (AudioJudge). Supplied facts can be
  copied without listening (Park). We found no study of measured music facts (levels, grid) in a judge prompt.
* *Examples of one person's taste.* Few-shot examples help most when they resemble the test case
  ([Zezario et al.](https://arxiv.org/abs/2604.13528), speech). For imitating a single rater in text, the rater's
  reasons helped more than bare labels, up to about 10 points
  ([PersonaJudge](https://arxiv.org/abs/2607.05742)). Criteria also shift as a person sees more outputs
  ([EvalGen](https://arxiv.org/abs/2404.12272)). Even trained listeners disagree on mixes, and engineers rate their own
  higher ([De Man et al.](https://joshreiss.github.io/documents/2015/DeMan%20Reiss%20-%20AES138.pdf)).
* *Clip length and stems.* Long-audio studies show losses over minutes, which says little about 10 to 40 s. Sending vocal
  stems instead of the mix made models worse on most music-understanding tasks
  ([BASS](https://arxiv.org/abs/2602.04085)).
* *What the model receives.* Google states that Gemini audio is mixed to one channel and "downsampled to 16 Kbps"
  ([docs](https://ai.google.dev/gemini-api/docs/audio)). What bandwidth survives is not stated. Anything that lives only
  in stereo or high up (a small hi-hat) may never reach the model.

**For listeners, as a guide to what to ask of a model:** small differences need near-instant switching between short
excerpts, 10 to 25 s, because memory for sound is unreliable, and hidden controls show whether a grader can tell at all
([ITU-R BS.1116](https://www.itu.int/dms_pubrec/itu-r/rec/bs/R-REC-BS.1116-3-201502-I!!PDF-E.pdf)).

## What can be claimed with few labels

Method: exact binomial (Clopper-Pearson) intervals, one-sided tests at 0.05, power 0.8, files treated as independent.
Versions of one song are not independent, so the true intervals are wider.

* **Now:** nothing better than chance can be claimed, neither on the 33 files nor on the pairs. A judge answering each
  order at random would be right in both orders 1 time in 4 and reach 3 of 7 with probability 0.24. Beating that needs 5
  of 7 (p = 0.013). A judge locked on a slot scores 0.
* **A perfect score still proves little on small sets** (one-sided 95 % lower bound): 3 of 3 pairs shows at least 37 %;
  9 of 9 rejects caught, 72 %; 24 of 24 accepts passed, 88 %. "At least 90 %" needs 29 of 29, "at least 95 %" 59 of 59.
* **Showing a catch rate above 50 %** takes about 18 rejected files if the true rate is 80 %, 37 if it is 70 %; passes the
  same on accepted files. We have 9 rejects, so more rejected files are worth far more than more accepted ones.
* **Comparing two prompts on the same files** (McNemar, two-sided): at least 6 files must differ all in one direction, or
  8 of 9, to reach p < 0.05.
* **Choosing among many prompts on the same 33 files flatters the winner.** As an illustration, the best of ten unrelated
  judges that are truly 58 % would be expected near 23 of 33 (70 %). Keep files aside that no prompt was chosen on, or
  count only verdicts given after the prompt was frozen.
* Kappa or a corrected pass rate with useful width needs far more: prediction-powered methods ask for about 30 or more
  human labels per condition and do not rescue a judge that barely agrees
  ([evalstats](https://arxiv.org/abs/2609.35815); [Lee et al.](https://arxiv.org/abs/2511.21140)).

## Experiments, cheap first

Cost = requests x our measured 0.15 to 0.7 USD per question (mostly thinking tokens; longer or joined clips add little).
Run each on the frozen prompt, log every answer, shuffle order, never tell the model which version is new.

| # | Experiment | Expected gain | Requests | USD | It worked if |
|---|---|---|---|---|---|
| 0 | Split the saved verdicts into model-only and code-only; score "pass all" and "code checks alone" beside them | Knows what the model itself adds; may show it should not veto | 0 | 0 | The model flags some rejected file that code misses, without as many new false alarms |
| 1 | Make both-orders agreement the rule: agree = verdict, else "cannot tell" (re-score the 7 pairs) | No more 95 % wrong answers reaching a decision | 0 | 0 | The 2 order-followers become "cannot tell"; the 3 right ones stay |
| 2 | Can it hear it at all: same file twice (5), a plain added 10 kHz tick (2) and the real stray hat, isolated loud (1) | Separates "cannot receive" from "did not notice"; gives the false-difference rate | 8 | 1 to 6 | "Same" on 5 of 5 identical pairs; tick found. A missed tick means: measure high-end faults in code, stop asking |
| 3 | Excerpt only the differing bars plus one bar each side, for the 2 "no difference" pairs, both orders | Likeliest cheap fix for small changes | 4 | 1 to 3 | Right in both orders on at least one pair; keep if it also keeps the 3 right pairs (+6 requests) |
| 4 | Same excerpts as a solo stem (drums for the hat, other for the melody level) | May expose a masked detail; separation may invent faults | 4 + 4 controls | 1 to 6 | Finds the change and says "same" on the stem controls |
| 5 | The other input format (one joined file with a silence, against two parts), all 7 pairs | Less order lock | 14 | 2 to 10 | Fewer order-followers without losing a right pair |
| 6 | Bar-by-bar description, then "what would bother a DJ", on all 33 files | The one lead we have | 33 | 5 to 23 | At least 6 net files better than now (McNemar), and above "pass all" on balanced accuracy |
| 7 | Same, with measured facts per bar; and on 6 files one deliberately false fact | Tells whether facts help or merely get repeated | 33 + 6 | 6 to 27 | Gain as in 6, and the false fact is contradicted, not repeated |
| 8 | Stability: 5 repeats on 8 mixed files | Says whether voting can matter | 40 | 6 to 28 | Verdicts mostly stable: then never vote. Unstable: vote of 3, scored on the same labels |
| 9 | Each file against the song's own verse passage or an accepted intro, both orders | A fixed yardstick instead of an absolute verdict | 66 | 10 to 46 | Beats experiment 6 |
| 10 | 4 labelled examples with his reasons, joined to the test audio, never from the same song | Calibration to him | 33 | 5 to 23+ | Beats experiment 6 on files collected after the examples were chosen |
| 11 | Keep collecting verdicts blind: the model answers before he does, aiming at 30 rejects | The only route to a real claim | 1 per file | per file | Lower bound of balanced accuracy above 70 % on files no prompt saw |

Also cheap if the endpoint allows it: a lower reasoning effort on experiment 6's prompt. Price is nearly all thinking; keep
it only if the verdicts do not get worse.

### Results so far (22 Dec 2026)

* **Experiment 0.** The records of 32 of the 33 files were still there. **Every failed file failed on what the code's
  sweep measured; the model's own claims failed none** (it made claims on 3 files, all refuted by the numbers or left as
  "cannot tell"). The sweep caught 4 of 8 rejected files and failed 10 of 24 accepted ones: balanced accuracy 54 %, a coin.
  So the table above measured our code, not the model. Since then the sweep's findings are noted and no longer fail a file
  or cause a rebuild (``ear_audit.SCREEN_FAILS``); clicks, level and bass stay with ``file_check``.
* **Experiment 6, first part** (prompt and sample fixed before the run; 10 rejected, 10 accepted; 2.02 USD, about 0.10 per
  file). "Describe each bar, then say what would bother you" refused 5 of 10 rejected and 4 of 10 accepted files (Fisher
  one-sided p = 0.50): **no evidence that it can judge a file alone.** What it did well: it named the real fault of one
  file exactly, and it reasons about phrase lengths (3 + 3 + 2 bars, a part one bar out), which no file check of ours
  catches. It never noticed a stray hi-hat, too full a melody in one case, or a voice that comes in suddenly.
* **The same answers read as a choice between two versions of one song:** 2 pairs right, 3 tied, 0 wrong (1 not heard:
  the account ran out of credit). Too few to claim anything, but it is the use the deciding agent needs, and a tie is a
  safe answer: keep the version the code prefers.

Until something passes: let the model point at places for code or a person to check; do not let it pass or veto a file
alone.

## The ear beside a reference: it can only reject (28 December 2026)

The coordinator put a 30-second sample of ours, which the owner had refused by ear, beside passages of the professional reference mix, with
`booth/beside.py`: both orders, equal loudness, not told which was whose. Reported by the coordinator; the answers are not in this repository.

| Passage | What the ear said | Right? |
|---|---|---|
| beat taken away and back | ours worse, in both orders | yes |
| change on a word, the one the owner called "off in all aspects" | cannot tell | no |
| opening | the reference worse | no |
| the fourth | stopped, not finished | |

One of three. The ears missed the worst fault of the sample. So in `booth/joins.py` only "ours is worse" in both orders counts, and it sends a
passage back; no answer of the ear accepts anything. A finished mix is "ready for the owner", never "as good as the reference".

## What nobody has measured (as far as this search found; it was not exhaustive)

* Agreement of an audio model with people on **edits** of existing songs: intros, joins, loops, phrase position.
* Whether before-and-after clips around a join, or solo drum or melody stems, help a model hear a fault.
* How clip length from a few bars to a minute changes music judgement.
* Measured grid or level facts in a music judge's prompt, or a bar-by-bar description before the verdict.
* Calibrating an audio judge to one person's taste with tens of labels.
* What a DJ hears as a fault against another DJ: no human ceiling exists for this task, and one listener's own
  repeatability (same file, days apart, blind) has not been measured here either. A few hidden repeats would give it.
