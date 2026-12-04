# Genre block (PR-7): what was built and what was measured (3 Dec 2026)

Rows use the AGENTS.md words. **Implemented** = code and unit tests exist. **Measured** = a number was produced on the
named data. **Automated acceptance** = the stated automated checks passed. Nothing here was listened to or labelled by the
owner. Every score is a heuristic ranking, not a probability.

| Item | Status |
|---|---|
| `dnb`, `dubstep` families and three templates (`breakbeat_dnb`, `breakbeat_dnb_half`, `half_time_dubstep`); `trap` already existed, window now 130-170 per the spec table | implemented, unit tests |
| Margin and plain-words `certainty` (`clear` / `likely` / `unsure`) on every genre block | implemented, unit tests |
| `analysis/genre_record.py`: the record block, `not_run` and `failed` paths, schema check | implemented, unit tests |
| Accuracy of the family call on **real full songs** | **not measured** (no open labelled full-song set; songs 01-40 are not in this workspace) |
| Accuracy of the rhythm-only call on human drummers (drums only) | measured, below; **weak** |
| Cnn14 tags | **not run** in this measurement (no torch and no checkpoint in the session workspace) |

## Method

`tools/analysis/genre_eval.py` (rhythm and tempo only, `tags=None`). Two sources, both weak tests:

* **Groove MIDI v1.0.0** (magenta, CC BY 4.0, MIDI-only zip, 1150 performances). The MIDI drum hits are rendered with a toy
  synth (sine kick, noise snare, noise hats) and fed through `genre.rhythm_features` and `genre.classify` with the file's
  click tempo as the bar grid. Styles with a matching family are kept: hiphop -> hip_hop or trap; rock, punk -> rock or metal;
  latin, afrocuban -> latin; afrobeat, highlife -> afrobeats; dance -> house, techno or edm; pop -> pop; soul -> rnb. Funk,
  jazz, neworleans, country, gospel, blues, reggae and middleeastern have no family and are skipped. Only 4/4 `beat` files
  of 8 s or more with 16 or more drum hits: **312 files**. The dataset's own split is used: train and validation (258) tuned
  the two thresholds below, **test (54) was held out and run once**.
* **Synthetic** (`synth_song`): 12 songs per family (12 families, 144 songs) built from the family's own template with
  timing jitter (8 ms), 6 % missed hits, 4 % ghost notes and level changes. Truth is by construction, so a high score
  here only shows the matcher can tell the templates apart. It says nothing about real songs. The planned
  `tools/analysis/synth_testset.py` branch was not up when this ran, so this generator is the synthetic set.

Run: `python tools/analysis/genre_eval.py --groove <folder with info.csv>`. Audio is rendered in memory and never written.

## Numbers (rhythm and tempo only, no tags)

| Set | n | Top-1 | Top-3 | Source |
|---|---|---|---|---|
| Groove, tuning split (train + validation) | 258 | 12 / 258 = 4.7 % | 83 / 258 = 32.2 % | `genre_eval.py --groove` |
| **Groove, held out (test split)** | **54** | **4 / 54 = 7.4 %** | **28 / 54 = 51.9 %** | same |
| Same rows, rule layer **before** this PR (PR-1 branch code) | 258 / 54 | 12 / 258, 4 / 54 | 84 / 258, 29 / 54 | old `classify` on the same features |
| Synthetic, 12 families x 12 songs | 144 | 115 / 144 = 79.9 % | 138 / 144 = 95.8 % | `genre_eval.py` |

Held-out per style (n, top-1, top-3): hiphop 7, 57 %, 86 %; soul 18, 0 %, 89 %; rock 19, 0 %, 26 %; pop 4, 0 %, 25 %;
latin 3, 0 %, 0 %; punk, afrobeat, highlife 1 each, 0 %. Main confusions held out: rock -> pop 10, soul -> pop 9, soul ->
hip_hop 7. Rock, pop and soul share one backbeat template, so rhythm alone cannot separate them; pop wins on its weight.
Synthetic per family: dnb, dubstep, trap, house, pop, reggaeton, arabic, afrobeats, amapiano 12 / 12; techno 7 / 12 (read as
house, same template and overlapping tempo); hip_hop 0 / 12 and rock 0 / 12 (read as pop, same template; top-3 100 % and 50 %).

**Reading.** The rule layer did **not** get more accurate on this data: top-1 and top-3 are about what they were before.
Rhythm on drums alone is not a genre classifier for backbeat music. The 70 % top-1 / 90 % top-3 level named in the spec's
owner question 10 is **not reached** by this measurement, and this measurement cannot say whether it is reached with tags on
full songs. What did change:

1. **dnb and dubstep exist and read back** from their own patterns, at 170 (and the half grid, 85) and 140, with a tempo gate:
   a half-time beat at 90 BPM now scores 0.3 lower as a dubstep pattern (before the tempo gate, the dubstep template matched 19 of 258 Groove tuning rows, all non-dubstep).
2. **The certainty is honest about the weakness.** Counting calls shown as `clear` or `likely` that were wrong, same code
   with the new rule off versus on: **88 -> 10 of 258 tuning rows, 17 -> 2 of 54 held out.** Of the 10 + 2 calls still not
   marked `unsure`, **0 were right**; on Groove, every `unsure` call was right only 16 of 300 times. So on this data the
   words are cautious, not predictive. Synthetic: `clear` 72 / 72 right, `likely` 30 / 33, `unsure` 13 / 39.

## What was tuned, and on what

Two numbers, chosen on the tuning split only, and the held-out split was only scored for the final run. Honest caveat: the sweep printed held-out counts next to the tuning counts, so the held-out split was seen, not blind: the off-tempo penalty of the four
tempo-defined templates (`half_time_trap`, `half_time_dubstep`, `breakbeat_dnb`, `breakbeat_dnb_half`) 0.1 -> 0.3, and the
rule that without tags only a rhythm match of 0.6 or better can leave `unsure` (`genre.STRONG_RHYTHM`). Margin cut-offs
0.30 (`clear`) and 0.15 (`likely`) are the spec's provisional gate, unchanged. `sparse.unclear_below` stays at 0.3: a sweep
showed raising it removes wrong calls but also moves the 40-song behaviour, which cannot be measured here. The two tuned
changes also touch songs the classifier saw before (`half_time_trap` penalty), unmeasured on songs 01-40.

## Limits (say these wherever the numbers are quoted)

* Drum-only, toy-synth renders of human performances; not mixes, no vocals, no bass, no tags. A DJ library is full mixes.
* Groove styles are instrument-level and coarse; the style -> family map is mine, and `rock` is 53 % of the kept rows, so
  top-1 is dominated by rock -> pop.
* Synthetic genre is a weak test: the truth and the matcher share the same template table.
* **No labelled dnb, dubstep or trap audio** was available (Zenodo and the Freesound loop sets were blocked by the session
  proxy; WaivOps trap loops not fetched). Their numbers are synthetic only.
* Cnn14 tags are the part of the classifier that can separate rock from pop or house from techno; they were not run, so the
  tag path is unmeasured here. `docs/PROGRESS.md` still stands for the earlier 13 of 40 on real songs (the low end of 13-21).
* Half-time dubstep gridded at 70 BPM (two dubstep bars per grid bar) has no template and reads as unclear or hip_hop.
* No sub-genres: no family has 5 labelled songs.

## Next, to reach a number worth showing

Run this on real full songs with tags: a labelled open set of mixes (none verified in `OPEN-TEST-DATA.md`) or the owner's
own songs with the owner's labels, which the owner declined. Until then the customer view should show the family only
with its `certainty.text`, and treat `unsure` as "not sure" in words.
