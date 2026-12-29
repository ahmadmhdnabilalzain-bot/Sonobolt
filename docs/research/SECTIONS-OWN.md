# Our own finder of song sections: test songs and pass mark

Step 1 of the task (27 Dec 2026). Data, not instructions. Licence readings are plain readings, not legal advice.

## Result in short

**Since (27 Dec): the finder is measured on the owner's songs.** Held-out boundaries pass the mark, grouping does not, and
only `intro` is claimed: see "The finder" below. The survey here is of public sets.

**No real song with section labels was found that we may use freely in a paid product, for testing or training.** Every
real set is non-commercial, ships labels without audio, or ships audio of commercial songs under a tag that cannot license
it. So there is no score on real songs, and whether to test on a non-commercial set is the owner's decision.

## What exists, checked 27 Dec 2026

"Read" means the licence text or record was fetched from the source on that day.

| Set | Songs, hours | Labels | Audio | Use for us |
|---|---|---|---|---|
| RWC 2.0 (all five collections) | 328, 23.1 h (Popular alone: 100, 6.7 h) | CC BY-NC 4.0 (read: `rwc-music/rwc-annotations`); sections with pre-chorus | CC BY-NC 4.0, on Zenodo 18656623 (read) | Not commercial. The one real set with both. |
| SALAMI, Internet Archive part | 476 listed, 44.5 h (read: its index; not all annotated) | CC0 by our earlier reading; no licence file found today | live recordings on archive.org, terms per recording; host blocked here, not read | Unknown |
| SALAMI, other parts | 970 listed, 56.9 h | as above | not distributed | Labels only |
| Harmonix Set | 912 | MIT (read) | not distributed | Labels only. The paper's set. |
| SongFormBench (ASLP-lab) | 300 | dataset card says CC BY 4.0 (read) | 100 Chinese songs as MP3 and 200 rebuilt from Harmonix spectrograms | The songs are commercial releases: the tag cannot grant them. Do not use. |
| SongFormDB | 14,000 claimed | card says CC BY 4.0 | spectrograms of commercial songs | As above |
| FaiSonic MMD | 500, 32.9 h | no licence file (read) | not distributed | No |
| CoSoD | | CC BY 4.0 record | not distributed | Labels only |
| SheetSage-MSA | 9,010 (excerpts) | CC BY-NC-SA (from a web search, not read) | partial | No |
| AAM synthetic | 3,000 | CC BY 4.0 (our reading of 3 Dec) | CC BY 4.0, included | **Yes**, but synthetic, no singing |
| JamendoLyrics | 79 songs, 3 rows with BY or BY-SA in the English list, 13 across languages | no section labels, only lyric paragraphs | CC per song | Too small, labels would be ours |

Arabic: no section-labelled set found under any licence.

**For training (step 2):** only AAM (3,000 synthetic songs) is clearly allowed. A model trained on it has never heard a
singer, so its verse and chorus calls on real songs would be unproven.

## The published bar

Kim and Nam, "All-In-One Metrical and Functional Structure Analysis" (arXiv 2307.16425), Table 1, Harmonix Set, 8-fold
cross-validation (paper read; its code and weights not touched):

| Measure | All-In-One |
|---|---|
| Boundaries, hit rate F within 0.5 s (HR.5F) | 0.660 |
| Labels, pairwise F (PWF) | 0.738 |
| Labels, normalised entropy score (Sf) | 0.769 |

It gives no figure per section kind, and its classes have no pre-chorus and no drop.

## Pass mark, written before building

On real songs not used for building, tuning or training, scored with `mir_eval` defaults (also reported with the first
and last boundary dropped, as our scoreboard does, which is stricter):

1. HR.5F at least **0.660**, PWF at least **0.738**, Sf at least **0.769**.
2. A section kind is named only where its precision on held-out songs is at least **0.80**; else "not sure". This figure
   is our choice, not a published one.
3. Arabic songs are reported apart. Without labelled Arabic songs the report says "not measured".

**What this cannot show:** the figures are from other songs than ours would be. "At least as good" on the same songs
needs Harmonix audio, which we do not have.

## Today's score

**On real songs: none measured.** The last recorded figures (`docs/analysis/SCOREBOARD.md`, engine `2580e10`, not
re-run: the harness needs Demucs, which this machine does not have, and the section code has changed once since,
`28a25dcf`):

| Measure | All | Held-out | Songs |
|---|---|---|---|
| Boundaries F within 0.5 s (first boundary dropped) | 65.9 % | 62.1 % | 44 and 22, synthetic (AAM, hard set), no singing |
| Label accuracy by time | 17.2 % | 16.7 % | 32 and 16, synthetic hard set |

Neither is HR.5F, PWF or Sf on the paper's terms, so they cannot be set beside the table above.

## Decided (27 Dec 2026)

No RWC: DJAI-212 (nothing research-only, not even for scoring) stands. Real truth is made by us: the owner's prepared
songs, labelled by somebody other than the finder's author, checked twice, kept private, half held out.

The published figures above come from other songs. `not_sure` is an allowed answer and is shown to the DJ.

## Label format, for whoever labels

A private folder, outside the repository, with two files. Times are seconds (83.5) or m:ss.s (1:23.5).

`sections.csv`: one row where each section starts, then one row `end` with the song's length.

    track_id,start_s,label
    001,0,intro
    001,0:18.4,verse
    001,0:47.9,pre_chorus
    001,1:02.6,chorus
    001,3:12.0,end

`songs.csv`: `track_id,language,half`, the half `dev` or `heldout` (split before anyone looks at results).

| Label | Meaning |
|---|---|
| `intro` / `outro` | before the first verse or chorus / after the last |
| `verse` | sung, the tune returns with other words |
| `pre_chorus` | the lines that lead up to every chorus |
| `chorus` | returns with the same words and music |
| `post_chorus` | the tag or hook straight after a chorus |
| `bridge` | sung, unlike the rest, usually once |
| `build` | rising tension into a drop or chorus: risers, rolls, drums thinning |
| `drop` | the full-band peak of a dance track, little or no singing |
| `breakdown` | a quiet stretch with most of the drums and bass out |
| `instrumental` | a solo or instrumental passage that is none of the above |

Put each start on the first beat of its bar, also when the words begin a beat or two before it. Do not use the finder's
answers while labelling.

## Scoring

    python -m tools.analysis.sections_score --truth TRUTH_DIR --answers answers.csv                  # dev half, per song
    python -m tools.analysis.sections_score --truth TRUTH_DIR --answers answers.csv --half heldout   # totals only

It prints HR.5F and HR3F (also with the two ends dropped), PWF, Sf, the pass or fail of each mark, precision and recall
per kind with the "not sure" share apart, and Arabic (each language) on its own. `answers.csv` has the columns of
`sections.csv`; `not_sure` is allowed there. A song with no answer counts as "not sure" throughout. The measures were
compared with `mir_eval` 0.8.2 on random cases (`tests/test_sections_score.py`, skipped where it is not installed).

An unnamed part that returns may be written `not_sure:a` (same letter, same part): PWF and Sf then see the grouping,
and it still counts as "not sure".

## The finder

    python -m djai.lean.analysis.section_finder SONG... [--words DIR] [--booth DIR] [--cache DIR] > answers.csv

`--booth` points at prepared booth songs: their known grid and their stems are used. Without it the beats are tracked from
the file and only the mix is heard. Fitting and checking:

    python -m tools.analysis.sections_fit --truth A B --songs WAVS --booth DECK --words WORDS --cache DIR

### Measured on 16 real development songs, two labellings (A, B), 27 Dec 2026

Each song is scored with weights, settings and naming thresholds chosen without it. The two labellers agree with each
other at HR.5F 0.79, PWF 0.84, Sf 0.87.

| Finder | HR.5F A / B | HR3F A / B | PWF A / B | Sf A / B |
|---|---|---|---|---|
| first finder, words, mix, tracked grid | 0.474 / 0.484 | 0.608 / 0.607 | 0.568 / 0.592 | 0.635 / 0.661 |
| first finder, known grid | 0.544 / 0.506 | 0.616 / 0.619 | 0.573 / 0.577 | 0.649 / 0.655 |
| first finder, known grid and stems | 0.552 / 0.532 | 0.625 / 0.642 | 0.588 / 0.604 | 0.667 / 0.690 |
| now, mix, tracked grid | 0.537 / 0.535 | 0.694 / 0.696 | 0.585 / 0.598 | 0.637 / 0.655 |
| now, known grid, mix | 0.595 / 0.570 | 0.706 / 0.692 | 0.596 / 0.591 | 0.658 / 0.658 |
| now, known grid and stems | 0.633 / 0.606 | 0.752 / 0.722 | 0.641 / 0.608 | 0.702 / 0.675 |
| pass mark | 0.660 | | 0.738 | 0.769 |

**On development songs the pass mark is not reached.** Only intro and outro reached the naming precision (A 0.99 and 0.82, B 0.85 and 0.87,
recall about 0.5); no verse, chorus or other kind did. The likeliest kind, which the finder does not claim, was right for
chorus at precision 0.66 / 0.63 (recall 0.79 / 0.73) and verse 0.47 / 0.52. PWF and Sf above count parts that are
`not_sure` with the same letter as one group.

Limits of these figures:

- The choice of witnesses, of the context bars and of the penalties was made by looking at leave-one-song-out results
  on these same 16 songs, so the figures are somewhat hopeful. The held-out half is the test.
- Every labelled boundary lies on the booth grid: the labellers saw it. The known-grid rows gain from that.
- The labels were made with the stems in hand, which flatters the stem rows.
- 7 of the songs are Arabic, 8 English, 1 Spanish; all from one library.
- On the synthetic test song of the unit tests the new finder misses boundaries between verse, pre-chorus and chorus
  that the first one found: its weights come from real songs.

With only `intro` claimed, the last dev row (grid and stems) reads PWF 0.633 / 0.611 and Sf 0.691 / 0.673; HR.5F and
HR3F are the same.

### Held-out half, 27 Dec 2026 (14 songs, both labellings A / B)

Scored by somebody other than the finder's author. The half has now been looked at twice, so **the next claim needs
fresh songs**: a figure from these 14 after any further change is not held-out.

| Measure | A | B | Mark | Result |
|---|---|---|---|---|
| HR.5F | 0.675 | 0.667 | 0.660 | pass |
| HR3F | 0.730 | 0.717 | none | |
| PWF | 0.620 | 0.617 | 0.738 | fail |
| Sf | 0.686 | 0.689 | 0.769 | fail |

| By language | HR.5F |
|---|---|
| Arabic | 0.62 |
| English (A / B) | 0.71 / 0.70 |

| Named kind, precision (A / B) | Held-out | Now |
|---|---|---|
| intro | 0.93 / 0.90 | claimed |
| outro | 0.67 / 0.70 | `not_sure` |
| drop | 0.50 | `not_sure` |

After this result only `intro` is claimed; the kind the finder leans to for any other part is a guess, printed apart
(`guess_not_claimed`). Boundaries are unchanged by that. PWF and Sf above were measured before it; parts now share a
letter by their guess alone, so those two were not measured again on the held-out half.
