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

## Open for the owner

May we **test** on RWC (CC BY-NC 4.0, about 4 GB for Popular), as a measuring stick that stays outside the product and is
listed as such (DJAI-579)? It is the only real set found with audio and section labels, including pre-chorus. Training on
it is not proposed. Without it, the pass mark cannot be checked on any real song.
