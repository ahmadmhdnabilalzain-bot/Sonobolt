# Lyrics and sections: what has been measured (DJAI-569)

**Every figure below that is not marked otherwise: voice by HDemucs, removed since (DJAI-628).**

"Measured on the development set" only: nothing here has been heard by the owner, and the held half is untouched.

## Sections on 16 development songs, 28 Dec 2026

The owner's songs, two labellings (A, B; private). Splitter: ours. Text from LRCLIB; all 16 matched. My own measures,
not the exam's: names = share of time with the labelled name; a border is "found" when one of ours lies within a bar
(or a beat) of a labelled one; "sure wrong" = sure parts whose commonest true name differs.

**Where the classifier learns from.** The name classifier and the border finder are fitted only on these 16 songs of
the owner and their two labellings, made for this project. No research data set is used for either (DJAI-240).

Every figure in the last columns leaves the scored song out of both fits (border finder and name classifier):

| | A against B | borders from the words (before) | left out, against A | left out, against B |
|---|---|---|---|---|
| names, share of time | 80 % | 45 to 48 % | 60 % | 60 % |
| borders found within a bar | 72 to 76 % | 62 to 63 % | 78 % | 76 % |
| within a beat | 67 to 71 % | 50 to 55 % | 72 % | 65 % |
| our borders that are right (bar) | | 44 to 45 % | 59 % | 55 % |
| "sure" parts wrong | | 52 to 55 % | 0 of 9 | 0 of 9 |
| 7 Arabic songs: names / found within a bar | | | 62 % / 82 % | 60 % / 82 % |
| 9 others: names / found within a bar | | | 59 % / 74 % | 60 % / 71 % |

Names by kind, against A (share of the time, share named right, mostly taken as):

| Kind | Time | Right | Mostly taken as |
|---|---|---|---|
| chorus | 33 % | 79 % | verse 14 %, outro 4 % |
| verse | 22 % | 67 % | chorus 29 % |
| intro | 14 % | 76 % | verse 16 %, chorus 6 % |
| outro | 8 % | 68 % | verse 16 %, chorus 10 % |
| instrumental | 7 % | 42 % | chorus 39 % |
| pre-chorus | 5 % | 0 % | chorus 71 %, verse 29 % |
| bridge | 3 % | 7 % | verse 87 % |
| post-chorus, breakdown, drop, build | 8 % | 0 % | chorus or verse |

Other classifiers tried on the same parts, each song left out (share of time right, both labellings; the shipped
one, softmax, 60.0 %): more features of the neighbours and of a part's shape, 57 to 60 %; a learned order of parts,
53 to 61 %; random or extra trees, 60 to 63 %. All within what 16 songs can tell apart, so none was adopted.

**Read with care.** The features and the threshold were chosen looking at these songs; an unseen set decides. With
16 songs, a few points are noise. The 80 % mark for borders within a bar lies above how often the two labellings
agree. "Sure" is now rare: about 1 part in 20.

## Why Arabic sections are named wrong, 28 Dec 2026

7 Arabic development songs, song left out: names right 61 % of the time; the best any naming could do on the same
borders is 91 %, so naming loses 29 points and borders 9. Largest single cause: couplets are sung again, so "the words
come back" no longer marks the chorus (every line of a verse part is sung again elsewhere in 45 % of them; other songs
11 %). Tried, song left out, none better for Arabic (54 to 61 %): how the words return, one winning chorus block, the
stereo width of the voice. **"Sure" on Arabic:** the 3 "sure" parts on these songs (all wordless intros) are right, so
the cap stays per part; a whole-song cap was built and taken out again.

## Names by how the words come back (switch, off), 28 Dec 2026

`DJAI_LYRICS_NAMES=return`: the classifier also weighs how often a part's words are met again after other words and how
much of the song those returns span. Not used on Arabic singing. Own weights (`naming_weights_return.json`), fitted like
the others. Share of time named right, song left out: with borders also left out 60.0 -> 61.5 % (the 9 non-Arabic songs
59.5 -> 63.7 %, verse and chorus there 80 -> 88 %); with borders from a finder that had seen the song, 64.2 -> 63.4 %.
The signal was chosen looking at these 16 songs, and the two border sets disagree on the total: the unseen set decides.

## Warning: line times off against the voice, 28 Dec 2026

`structure/offset.py`; a warning, never a shift. Limits chosen on the owner's 16 songs with our splitter's voice (none
warns; 56 of 64 runs with the starts moved by 1 to 1.5 s do). Score only (DJAI-240), JamendoLyrics, lines known to be
right: false warnings 0 of 66 songs; with the starts moved by 1.2 s either way, warned 119 of 132.

## How long one reading takes, 28 Dec 2026 (worst case)

A song of 4 min 44 s, CPU only. The splitter is timed on 30 s of it and scaled, so whole-song splitting figures on two
cores are estimates (its 10 s of extra context per 120 s piece would add up to about 15 %).

| Step | 4 cores | 2 cores |
|---|---|---|
| Splitting inside the answer command (no `--voice`) | 30 min, measured (6 to 7 x the song) | about 57 to 65 min (12 x the song) |
| The reader on the split song, one published text | 4 min | 6 min 20 s, measured: transcription 4 min 30 s, both alignment models 1.5 min, matching 5 s |
| Each further published text tried (up to 3, and once more when the heard words find others) | | about 1.5 min each |

So on two cores a song that must be split first takes about an hour or more: a 40-minute wait is too short. In the
product the song arrives split and with its transcription, which leaves about 2 minutes on two cores. The splitter's
four-head recipe saves 16 % of its time and takes its peak from 7.5 to 2.1 GB (the 10 GB of a whole song), but its
drums and melody differ from the shipped recipe's (6 to 10 dB under the part), so it is not swapped in.

## Memory of the reader, 28 Dec 2026

Peak resident memory on an already split song, CPU: **6.5 GB before, 4.0 GB now** (songs of 284 and about 200 s: 6.46
and 6.71 GB to 4.03 and 4.07 GB); same time, identical records. Each alignment model is now freed, and the memory given
back, before the next is loaded. Splitting a song first (the examiner's command without `--voice`) peaks at 10 GB in the
splitter, which is not changed here.

## Wrong-song gate, chosen again on the owner's songs, 28 Dec 2026

Our splitter's voice parts; each of the 16 songs against its own published text and the other 15 (240 wrong pairs, both
models as the reader runs them). No labels needed.

| Lines confirmed by both models ("sure") | own text, lowest | wrong text, highest |
|---|---|---|
| share of the text's lines | 28 % | 11 % |
| number of lines | 11 | 6 |

The gate was 4 lines and 25 % (chosen on a research set): own 16 of 16, wrong 0 of 240. Now **4 lines and 20 %**, the
middle of the gap in share; the line floor is kept for short texts, on which there is no data. At 30 % one right song
is refused, at 40 % three. Not tried: another version of the same song's words, a cover's changed words, very short
songs.

## Line ends with the held word, 28 Dec 2026

`structure/sung.py`. The aligner ends a line at its last letter; the end is then followed on the voice part while it
stays within 12 dB of its loud level (a 20 ms dip ignored), up to the next line, at most 6 s.

**How the 12 dB and the 20 ms were chosen:** on the owner's 16 songs, our splitter's voice parts, from the voice signal
alone (there are no word-end labels there). Rule, fixed before looking: the largest mean fall in level across the line
ends (200 ms before against 200 ms after; 649 lines that are not "unsure"). Fall at the aligner's end 4.1 dB, at the
chosen setting 8.8 dB (tried: 6 to 30 dB under, dips of 0 to 160 ms; 9 to 15 dB lie within 0.5 dB of the best).

**Score only** (DJAI-240), JamendoLyrics with the exam songs left out, voice parts by another splitter; neither half
chose a setting (an earlier choice of 15 dB and 40 ms on the tune half was withdrawn for that reason):

| Line ends, against the annotated word end | median error | within 0.3 s | within 0.5 s | more than 0.5 s early / late |
|---|---|---|---|---|
| 34 songs, 1220 lines: aligner's end | 0.17 s | 70 % | 83 % | 15 / 2 % |
| same: followed on the voice | 0.08 s | 87 % | 93 % | 4 / 3 % |
| 32 songs, 1320 lines: aligner's end | 0.16 s | 74 % | 88 % | 10 / 2 % |
| same: followed on the voice | 0.07 s | 88 % | 93 % | 4 / 3 % |

Lines are those placed within 0.5 s of the true start.

## The DJ's naming as a step of the reader, 28 Dec 2026

`DJAI_LYRICS_DJ_NAMES=on` (off by default) with `DJAI_DJ_MODEL`. Non-Arabic songs take his names, Arabic songs keep the
classifier's, borders stay the reader's. His "sure" is shown as "likely" unless the classifier gives the same name.
Run on the 16 development songs with his answers from the trial (the step writes the same sheet; 8 of 9 to the letter,
one differs by a point in two likeness figures), each song left out of the borders and the classifier; labellings A / B.
The 16 hold the 4 the brief was tried on: only unseen songs can judge this.

| 16 songs | names, share of time | the 9 non-Arabic | parts shown "sure" that were wrong |
|---|---|---|---|
| switch off | 60 / 60 % | 59 / 60 % | 0 of 18 (parts x labellings) |
| switch on | 71 / 67 % | 77 / 72 % | 6 of 74 |

The pair "his sure and the classifier's same name", before the step's other limits on "sure": wrong 12 of 122
part-labellings on non-Arabic songs, 19 of 90 on Arabic ones. The mark for wrong "sure" is 5 %.

**Cost of a song** (one call, measured with the command the step runs). A new sheet of 9.7 thousand characters: 6.2
thousand tokens in, 1.7 thousand out, $0.079 as the command line client bills it (it writes the input to a one-hour
cache) and $0.058 at plain list price ($4 a million in, $20 out). The mean sheet is 6.5 thousand characters: about
$0.05 to $0.07. The longest of the 16 is 11.6 thousand. 7 to 15 seconds.

**His wrong names on the 5 Arabic songs** (22 parts wrong against both labellings): the refrain that opens the song,
quiet and without drums, called a verse (10); a repeated block called pre-chorus or post-chorus where it is the chorus
(3); a sung ending labelled outro called verse, chorus or post-chorus (4); called chorus where the labellings say
pre-chorus or verse and differ from each other (3); a part with a wrong border or a build (2). The kind is the form of
the songs, not the language. Words proposed for the brief, **not tried**:

- "A song may open with its refrain, right after the intro, quiet and without drums: what returns later with the same
  words is the chorus wherever it stands, also first."
- "A block that returns with the same words and tune is the chorus. Call it pre_chorus or post_chorus only when another,
  different repeated block comes right after or before it each time."
- "Singing that runs on to the end after the last full chorus, falling in level or over changed music, is the outro."

## Parts named by the DJ agent, 28 Dec 2026 (the trial)

The DJ agent's pinned model, closed book, got one sheet a song (borders found with the song left out, bars, the first
words of each line, stanzas, which parts repeat in words and music, level, drums, voice) and a brief of rules in
words. The brief was tried on 4 songs, not changed, and the other 12 were scored once. 16 calls. Classifier: the same
borders, the song left out. Share of the time named right, against labellings A / B.

| Songs | DJ agent | Classifier |
|---|---|---|
| the 12 scored once | 71 / 63 % | 63 / 61 % |
| of these, 7 not Arabic | 77 / 75 % | 62 / 64 % |
| of these, 5 Arabic | 61 / 43 % | 65 / 57 % |
| the 4 the brief was tried on | 66 / 72 % | 53 / 57 % |

| Kind, 12 songs (A / B) | DJ agent | Classifier |
|---|---|---|
| pre-chorus | 51 / 25 % | 0 / 0 % |
| bridge | 100 / 100 % | 11 / 11 % |
| chorus | 67 / 56 % | 79 / 76 % |
| verse | 98 / 67 % | 84 / 58 % |
| intro | 88 / 99 % | 70 / 78 % |
| outro | 51 / 51 % | 83 / 83 % |
| instrumental | 58 / 49 % | 64 / 57 % |

His "sure" parts were wrong 18 % of the time (30 of 164, both labellings), "likely" 44 %, "unsure" 63 %. His reasons
quoted words 55 times, none of them absent from the sheet. Limits: 12 songs, and that the model knows some of them
from its training cannot be ruled out.

## Arabic lines on 7 development songs, 28 Dec 2026

Our splitter's voice part, Omnilingual CTC places, jonatasgrosman wav2vec2 Arabic confirms (both Apache-2.0), text from
LRCLIB. There is no timed Arabic truth here, so this is only how often the two models agree, not how often a line is
right: 55 % of 363 lines "sure", 13 % "likely", 32 % "unsure" (the 9 other songs: 64 % "sure"). One song has 26 of 42
lines unsure. Removing vowel marks, or writing the alef forms as one, before placing does not change the shares
(sure 54 to 55 %). Dialects are not labelled on these songs.

## Moved parts, 28 Dec 2026 (voice by HDemucs, removed since)

After the coordinator's Arabic run showed order changes to be the weak point. 34 tune songs; "swap": two fifths of the
lines exchanged; "halves": second half first; both made by moving the models' rows. A second look now searches every
stretch no confirmed line covers.

| Recording | Lines found, before -> after | Placed wrongly, before -> after | "sure" right, after |
|---|---|---|---|
| as published | 89.9 -> 89.9 % | 3.3 -> 3.3 % | 99.8 % |
| a fifth cut out | 89.7 -> 90.1 % | 4.2 -> 3.4 % | 99.8 % |
| a fifth sung twice | 87.4 -> 88.2 % | 4.5 -> 3.6 % | 99.9 % |
| two fifths swapped | 76.9 -> 85.3 % | 7.5 -> 4.1 % | 99.3 % |
| halves swapped | 50.9 -> 78.3 % | 20.3 -> 7.8 % | 97.4 % |

Halves swapped is still short of every mark. The held half was not used to make this change.

## Held half, 28 Dec 2026, run once

32 songs (8 each of English, French, German, Spanish; exam songs left out), never used to choose anything. Head of the
method: 6c075b1a. Same HDemucs voice parts and models as below.

| Recording | Lines found within 0.5 s | Lines placed wrongly | "sure": share of lines / right | "likely": share / right | "unsure": share / right |
|---|---|---|---|---|---|
| as published | 93.6 % | 2.7 % | 85 % / 100 % | 6 % / 98 % | 5 % / 57 % |
| a fifth cut out | 93.3 % | 3.6 % | 85 % / 100 % | 6 % / 97 % | 6 % / 56 % |
| a fifth sung twice | 92.6 % | 2.9 % | 85 % / 99.9 % | 6 % / 98 % | 5 % / 52 % |

| Mark | Held | |
|---|---|---|
| Word start: median <= 0.10 s; >= 90 % within 0.3 s | 0.036 s; 94.8 % (97 % of 8916 words placed) | met |
| Line start, as published: >= 95 % | 93.6 % | **not met** |
| Line start, rearranged: >= 90 % found | 93.3 %, 92.6 % | met |
| Lines wrongly reported: <= 5 % | 2.7 to 3.6 % | met |
| "sure": >= 98 % right, >= 60 % of lines | 99.9 to 100 %; 85 % | met |
| Another song's text: 0 accepted | 0; the right text accepted 32 of 32 | met |

"Rearranged" cuts or repeats the models' output, not the audio: kinder than a real edit. Nothing here has been heard.

## Word and line times of known text, 28 Dec 2026: the tune half

34 songs (English, French, German, Spanish), the exam's CC BY and BY-SA songs left out; same voice parts, models and
settings as below.

| Recording | Lines found within 0.5 s | Lines placed wrongly | "sure": share of lines / right | "likely": share / right | "unsure": share / right |
|---|---|---|---|---|---|
| as published | 89.9 % | 3.3 % | 83 % / 99.8 % | 5 % / 95 % | 6 % / 44 % |
| a fifth cut out | 89.7 % | 4.2 % | 82 % / 99.8 % | 5 % / 96 % | 8 % / 44 % |
| a fifth sung twice | 87.4 % | 4.5 % | 81 % / 99.9 % | 4 % / 94 % | 6 % / 36 % |

Against the pass mark, on tune: "sure" met; lines wrongly reported (<= 5 %) met; lines found **not** met
(89.9 % against 95 % as published; 87.4 to 89.7 % against 90 % rearranged). The marks are judged on held.

**Contamination, said plainly:** until 28 Dec, 00:30 UTC, all 79 songs were in use, among them 13 that belong to the
examiner's sealed set (the instruction not to use them was read late). The decoder settings and the wrong-song gate
were chosen on 14 songs of which 4 were exam songs. No held-half figure was ever produced with any of the 13.

## The first 14 songs, 27 Dec 2026

JamendoLyrics, tune half, the first 14 songs with a voice part (10 English, 4 French). Voice part: HDemucs
(torchaudio's weights, ONNX, scientific use only), not the product's separator. Tool: `tools/lyrics/align_bench.py`.
Models: Omnilingual CTC 300M int8 (places the lines) and the language's wav2vec2-large-xlsr-53
(`jonatasgrosman`, Apache-2.0; confirms). Cut and repeat are made by cutting the models' output, not the audio.

| Recording | Lines found within 0.5 s | Lines placed wrongly | "sure": share of lines / right | "likely": share / right | "unsure": share / right |
|---|---|---|---|---|---|
| as published | 80 % | 6 % | 69 % / 99.4 % | 6 % / 97 % | 10 % / 52 % |
| a fifth cut out | 80 % | 6 % | 66 % / 99.3 % | 6 % / 100 % | 12 % / 55 % |
| a fifth sung twice | 77 % | 7 % | 66 % / 99.5 % | 5 % / 94 % | 10 % / 54 % |

Against the pass mark: "sure" is met (>= 98 % right, >= 60 % of lines). Lines found (>= 95 % / >= 90 %) and lines
wrongly reported (<= 5 %) are **not** met. Two songs of the 14 account for much of it (0.21 and 0.55 found).

## Before, and other choices tried (same voice parts)

- The engine's method until now (faster-whisper large-v3-turbo, then text matching), 4 songs: 52 % of line starts
  within 0.5 s, median error 0.45 s.
- Each model alone, lines forced in order, 14 songs: Omnilingual 83 % of word starts within 0.3 s, median 0.04 s;
  wav2vec2 80 %, 0.05 s. Averaging their outputs: 81 %. No gain, so they stay apart and vote.
- On the full mix instead of the voice part: worse on all 4 songs tried.
- Decoder settings (jump cost 3, skip cost 2 a character, blank marked down by 4) were chosen on these 14 songs.

## Not measured

Arabic (either script), Hindi, Turkish: no word-timed singing to measure on. German and Spanish: songs not yet run.
The product's own separator. A real edit (a cut in the audio), another speed or key.

## Wrong-song gate, 14 songs

Each song against every other same-language song's text: the right text had 40 to 94 % of its lines "sure" (7 % on
the one song neither model reads), the best wrong one at most 15 % and 4 lines. Gate then: >= 4 sure lines and >= 25 % (now 20 %, see above).
Chosen on tune; 13 of 14 right texts pass, no wrong one.

## Sections

Not measured. The one end-to-end check used an exam song and is withdrawn. There is no annotated truth for part
names in this set; the proof set has to judge them.

## Why lines are missed (34 tune songs, 1355 lines, 135 missed)

Where they went: 66 placed somewhere else, 50 not placed, 19 placed 0.5 to 1.5 s off. A visible cause, first one that
applies: held or drawn-out singing 18, two lines sung at once 12, very short line 11, voice part nearly silent 4,
fast rap 3; **87 show no reason from the text or the level: the two models do not hear them**. Three songs hold 45 %
of all misses. Miss rates by tag: held 24 %, two at once 29 %, short 35 %, against 10 % overall.

## Where the work paused, 29 Dec 2026

The owner's order: only LIWA 1 now. 7 Arabic development songs, each left out of the fit; labellings A / B.

- **Folding repeats before counting returns** (back-to-back line blocks folded; neighbouring parts with the same words as
  one block): no gain. Names right 60.8 % now, 58.6 to 61.2 % with it. 21 of 44 verse parts still come back after other
  words.
- **The two labellings disagree on exactly those.** Of the verse labels on blocks that return, only 2 have both saying
  verse (the other says chorus 10, pre-chorus 7). Where A and B agree (68 % of the time) the present names are right
  **75.4 %**, against 61 % when each labelling is scored; 6 wrong parts, mostly one-offs.
- **No threshold shipped.** "Voice share under 0.5 is never chorus or verse" gave 81.0 %, read off a single part.
- **Published labels**, matched by hand by the coordinator on one song: 10 of 10 parts placed. The reader now takes such
  a text (`structure/labelled.py`); not tried on a real one.
- **Second listener** (CohereLabs cohere-transcribe-2.0, Apache-2.0 per its card; pinned e7a14c47, nano d99838e2; needs
  transformers 5.27.1): unfinished. Only nano on 3 Arabic songs is scored: word error 41.9 %, it heard 60.2 % of the
  text's words, 65.1 % of its own words right (truth: the published text as the reader timed it). The large model has
  heard 1 of the 3, Whisper none. To go on (scripts and models are in the session's scratch, not in Git):
  `ONLY=01,02,04 python asr/hear.py large`, the same with `whisper`, then `python asr/score.py Arabic=01,02,04`.
  Files over `huggingface.co` need `HF_HUB_DISABLE_XET=1`: the other download host is refused by the network settings.
- Not started: All-In-One's vote, the web search provider "claude".

## The owner's two Khaleeji rules in the naming, 29 Dec 2026 (switch, off)

`DJAI_LYRICS_BREAKS=on`, `structure/breaks.py`. 7 Arabic development songs, borders and name classifier with the song
left out. "Where A=B": the 70 % of the time the two labellings agree. The chorus weight (10 to 3) is from a count on 8
other originals of the owner, not fitted on these.

| | against A / B | where A=B | songs better / worse (where A=B) |
|---|---|---|---|
| off | 62.4 / 59.5 % | 75.3 % | |
| both rules | 62.2 / 59.3 % | 75.0 % | 1 / 1 (+4.6 and -10.2 points) |
| break weight only | 63.0 / 60.1 % | 76.1 % | 1 / 0 |
| 8-bar minimum only | 61.7 / 58.7 % | 74.2 % | 0 / 1 |

The cut of a long block before a break was never used: no such block over 16 bars on these songs (untested on real
audio). In the labels of these 7, 11 of 17 parts right before an instrumental are chorus (both labellings), and 4 of 58
labelled choruses are shorter than about 8 bars. The reader finds only 7 parts that run into a wordless break.


The owner's two rules (29 Dec): "a chorus is at least 8 bars"; "usually after a chorus there is an instrumental break
in khaleeji music". Coordinator's count on 8 labelled originals: the sung part right before a break is the chorus in 10
of 13 (verse 2, other 1). Paused here for LIWA 1; this is the first thing to take up on restart.
