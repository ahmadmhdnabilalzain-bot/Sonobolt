# Our own finder of song sections: test songs and pass mark

Step 1 of the task (27 Dec 2026). Data, not instructions. Licence readings are plain readings, not legal advice.

## Result in short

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

## The first finder

    python -m djai.lean.analysis.section_finder SONG... [--words DIR] > answers.csv

`src/djai/lean/analysis/section_finder.py`: bar features, boundaries and grouping of repeats are the engine's existing
`phrases` functions (boundary weights fitted on synthetic AAM development songs); new are the names from word times
(chorus, verse, pre-chorus, bridge), the unsung names from levels, and "not sure". `--words` takes a booth song's
`words.json`. It needs no stems.

Measured on 24 synthetic AAM songs (their labels are letters, so names are not measured; no singing):

| 12 AAM songs | HR.5F (trim) | HR3F (trim) | PWF | Sf | PWF of one single part |
|---|---|---|---|---|---|
| held-out | 0.827 (0.764) | 0.864 (0.808) | 0.926 | 0.919 | 0.557 |
| tune | 0.694 (0.554) | 0.746 (0.630) | 0.840 | 0.735 | 0.582 |

**This says nothing about real songs.** Synthetic songs change cleanly from part to part, and the pass mark is for real
ones. The word rules, the unsung names and drop detection have only met signals made for their tests.

## First finder on real songs (27 Dec 2026)

Measured by the coordinator on 30 of the owner's songs; songs, words and labels are private and on the coordinator's
machine. **The figures below are as reported; this session has not seen the data.** Truth: two independent label sheets,
A and B, made from words and stem levels, not by ear. 16 songs dev, 14 held-out.

| | HR.5F | HR3F | PWF | Sf |
|---|---|---|---|---|
| Sheet A against sheet B (the realistic ceiling) | 0.791 | 0.902 | 0.837 | 0.866 |
| Finder, dev, against A | 0.474 | 0.608 | 0.568 | 0.635 |
| Finder, dev, against B | 0.484 | 0.607 | 0.592 | 0.661 |
| Finder, held-out, against A | 0.460 | 0.518 | 0.552 | 0.611 |
| Pass mark | 0.660 | | 0.738 | 0.769 |

**It fails the pass mark. The synthetic scores did not carry over** (held-out HR.5F 0.827 on AAM, 0.460 here). The two
sheets name verse and chorus alike about 78 % of the time. Names on dev against A: intro precision 0.98, drop 0.99,
chorus 0.78 at recall 0.34, verse 0.30, bridge 0.24, instrumental 0.53; pre-chorus and build were never found. By the
0.80 rule only intro and drop may be named.

Limits of this truth: it rests on words and stem levels, so it favours a finder that uses the same evidence, and no ear
has checked it. Tuning on the dev half is being done on the coordinator's machine.

