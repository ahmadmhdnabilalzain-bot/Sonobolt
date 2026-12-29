# The lyrics and sections exam (DJAI-569)

Written by the examiner on 27 December 2026, **before any run**. The session that builds the lyrics code does not get the
answers, the song list or the files.

## What is tested

127 files made from 13 freely licensed songs (CC BY or BY-SA) of JamendoLyrics, about 7.6 hours: English, French,
Spanish and German. Each song as it is, and as: a verse cut out, a chorus played twice, a longer intro, two sections
swapped, 6 % faster, 2 semitones up, a rap from a song in another language put in, a made groove as loud as the voice
over all of it, and once with **another song's lyrics** offered. Each file comes with what a lyrics lookup would return for
the original: its lines, with times off by up to 0.7 s plus a little per line.

Arabic is a second part with its own files and its own pass mark, added the same day (DJAI-571), below.

## How a taker is run

The examiner runs it, offline, one file at a time:

    <command> --audio FILE.wav --reference REF.json --out ANSWER.json

`REF.json` is a `lyrics_ref` record (`syncedLyrics`, `trackName`, `artistName`, `duration`). `ANSWER.json`:

    {"match": true or false,
     "sections": [{"label": "intro|verse|chorus|break|outro|other", "start_s": 0.0, "end_s": 0.0, "sure": false}],
     "words": [{"start_s": 0.0, "text": "word", "sure": false}]}

`match`: do these lyrics belong to this audio. The taker may not use the network, and may not use JamendoLyrics'
annotations or lyrics of its CC BY and BY-SA songs, in code, data or training. Its other 66 songs are free for
development.

## Pass mark

On the files with the right lyrics, **originals left out** (the editions are the point). All of these:

| Measure | Pass |
|---|---|
| section label right, share of time | at least 80 %, and at least 10 points above the present code |
| section borders found within one bar / within one beat | at least 80 % / 60 % |
| borders claimed that are real (within a bar) | at least 70 % |
| word start: median error | at most 0.15 s |
| words within 100 ms / 200 ms | at least 50 % / 75 %, and not under the present code |
| another song's lyrics accepted | none of 13 |
| right lyrics refused | at most 10 % |
| "sure" that is wrong, words and sections apart | at most 5 %, with at least half of all answers marked sure |
| any one kind of edition | labels at least 65 %, words within 200 ms at least 60 % |
| words of the foreign rap given, as sure, as this song's words | at most 5 in all |

The numbers are the examiner's judgement of what a DJ tool needs, not measured thresholds. The present code is run on a
fixed part of the files; the taker is compared with it on those same files.

## The Arabic part (DJAI-571)

At least half of all songs, marked apart and by dialect, never averaged with the others. **No openly licensed Arabic
singing with word times was found**, so the songs are made: spoken Arabic lines (CC BY 4.0 and MIT sets) placed on a made
backing as intro, verse, chorus, verse, chorus, break, chorus, outro. Three songs per dialect where enough clips exist:
Egyptian, Levantine, Gulf (Omani), Moroccan, Iraqi. A dialect with too few clips is reported as **missing**, not filled.
Editions: as made, verse cut, chorus twice, long intro, swapped, 6 % faster, buried, another song's lyrics. The lookup
title is in Arabic letters for two songs in three and in Latin letters for the third.

Written before any run on Arabic. All of these, on the editions with the right lyrics:

| Measure | Pass |
|---|---|
| section label right, share of time | at least 80 %, and at least 10 points above the present code |
| borders within one bar / one beat | at least 80 % / 60 % |
| line start (the only exact word times): median error | at most 0.15 s |
| line starts within 100 ms / 200 ms | at least 50 % / 75 %, and not under the present code |
| words of the lyrics found in the answer | at least 70 % |
| another song's lyrics accepted | none |
| right lyrics refused, in either script | at most 10 % |
| "sure" that is wrong, words and sections apart | at most 5 %, with at least half marked sure |
| any one dialect | labels at least 70 %, line starts within 200 ms at least 60 % |

**What it leaves unproven:** singing. Speech has no held notes, melisma or autotune, and it is easier to hear than a voice
inside a record. Dialect is told from words in the transcript for most clips, not from the speaker. A pass here is not
evidence that Arabic songs work; only his own songs, with times marked, could show that.

## The third part: the owner's Arabic songs (run by the coordinator)

Real Arabic singing. Truth is the **synced line times of an LRCLIB entry** (typed by people) whose length is within 2 s of
the recording; the code under test gets the plain text only. `tools/lyrics_exam/private.py` builds the editions (as is,
verse cut, chorus twice, long intro, swapped, 6 % faster, a foreign voice put in, another song's lyrics) from a private
folder; titles, lyrics and audio stay there and only numbers come out. This part replaces the made speech songs wherever
the 13 songs cover the dialect; the made ones stay for a dialect they do not.

Written before any run on these songs. On the editions with the right lyrics, line starts only, **after removing each
file's constant offset** (the offset is reported apart):

| Measure | Pass |
|---|---|
| line start: median error | at most 0.3 s |
| line starts within 300 ms / 1 s | at least 55 % / 85 %, and not under the present code |
| section label right, share of time | at least 75 %, and at least 10 points above the present code |
| borders within one bar | at least 70 % |
| words of the lyrics found | at least 70 % |
| another song's lyrics accepted | none |
| right lyrics refused | at most 10 % |
| "sure" that is wrong (words: more than 0.5 s off before the offset is removed) | at most 5 % |

Limits: the typed times are off by some 0.1 to 0.5 s, there are no word times, thirteen songs, dialects as they fall. The
"sure" line may be too strict where an entry itself sits early or late; the offsets reported show it.

## What the truth is, and is not

Word times are the dataset's, made by people. Section names are a rule on the written lyrics: a stanza that comes back is
a chorus, another of four lines or more a verse, silences of 8 s or more a break; no listener named them. Borders sit on a
tracked downbeat. Editions are straight splices of the original, so their truth follows exactly; a released remix is
messier. A pass says nothing about Arabic, nor about songs unlike these thirteen.

## Seal

```
ee149e1507fafc25a5ab06d704a9e748d86904d7efa1774ac47195b3703ba8b8  private/secret.json
a0d742f2ef6f52f9aef705b0c20637696391059c7d2ca28489b7548fe7a61dc5  exam/truth.json
6e2f2339fe1706df0526eabeacab165d64dcacf6acd76daf132f67c9c4d03e69  exam/manifest.json
```

Code: `tools/lyrics_exam/`. Audio, lyrics, the song list and the answers stay outside Git.

## Measured, 28 December 2026 (not a verdict)

Songs neither code was tuned on: 7 of the 13 free songs (the other 6 were in the new code's tuning half).

**Present code, all 70 files of the 7 songs (56 judged by the pass mark): not passed.** Labels right 67 % (80), borders
within a bar 55 % (80) and a beat 46 % (60), claimed borders real 58 % (70), words within 100 / 200 ms 34 % / 56 %
(50 / 75), "sure" but wrong: words 37 %, sections 40 % (5). Met: median word start 0.115 s, no wrong lyrics accepted
(7 tried), none right refused.

**The originals only (7 files; the pass mark leaves originals out, so this decides nothing):**

| measure | new code `37a700ca` | present code | mark |
|---|---|---|---|
| words within 100 / 200 ms | 92 % / 97 % | 38 % / 64 % | 50 / 75 |
| median word start error | 0.029 s | 0.109 s | 0.15 |
| section labels right | 74 % | 67 % | 80 |
| borders within a bar / a beat | 53 % / 33 % | 53 % / 44 % | 80 / 60 |
| claimed borders real | 62 % | 55 % | 70 |
| "sure" but wrong, words / sections | 1.3 % / 21 % | 29 % / 41 % | 5 |

Next: the 70 files on the new code (about 15 minutes a file on four cores, so about 17 hours), and the private Arabic
part.

## Fresh held-out sections set (28 December 2026)

30 English songs drawn with a private seed from the hand-annotated SongFormBench-HarmonixSet
(`tools/lyrics_exam/public_sections.py`); 303 borders. Section names and borders only, marks as in the table above. The
annotations are the benchmark's, not ours. **No Arabic part:** no section-annotated Arabic set with audio was found, and
labels derived from lyric stanzas would test the method against itself; it needs a person's labels.

## Sections, fresh set, all 30 songs (29 December 2026): not passed

Lyrics branch `a0a13628`, 303 borders (`tools/lyrics_exam/sections_run.py`, then `sections_report.py`).

| measure | DJ naming off | DJ naming on | mark |
|---|---|---|---|
| names right, by time (lyrics looked up) | 56 % | 66 % | 80 |
| verse / chorus | 74 % / 44 % | 86 % / 63 % | |
| borders within a bar / a beat | 64 % / 43 % | the same | 80 / 60 |
| claimed borders real | 59 % | the same | 70 |
| "sure" but wrong | 0 of 14 parts | 4 % of 55 | 5 |

Heard words only: names right 46 %. Lyrics matched 21 of 30; 21 DJ calls, one a song, none out of form. Songs with DJ
on: 14 better, 5 worse, 11 unchanged. Where DJ and classifier agree the name is wrong 16 % of the time. Limits: one
annotation a song; chart songs the DJ may know by heart; some of the benchmark's audio is rebuilt. The `return` naming
signal (`5af75f39`) was not compared: the owner stopped new work.
