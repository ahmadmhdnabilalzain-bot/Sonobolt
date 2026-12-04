# Genre head: how a later run would train it

Status 3 December 2026: **implemented and unit-tested on synthetic data; not measured on real songs.** No dataset was
downloaded, nothing was trained, no weights, embeddings or audio are in Git (DJAI-037). Code: `src/djai/lean/genre_fit/`.

## What exists

| Piece | Module | What it does |
|---|---|---|
| Measurement harness | `measure.py` | CSV/JSON of (id, artist, label, scores) to a JSON report: artist-grouped splits, per-track aggregation over windows, n, Wilson and artist-bootstrap intervals, hashed class list, top-1/top-3/macro-F1, per-class AUC, coverage vs accuracy, CPU-cost block. `assert_artist_disjoint` raises (CLI exit 2) when one artist is in two splits. |
| Tag prior | `tag_prior.py`, `analysis/metadata.read_genre_tag` | File genre tag to a family through the one alias table in `genre_match.py` (exact match, no substrings) plus ID3v1 codes. A weak prior with weight 0 by default and a cap of 0.10; never an override. |
| Certainty words | `calibrate.py` | Fits the "Fairly sure"/"Probably" margins on validation; ECE; risk-coverage curve; gate on a held-out split; JSON config. Default stays 0.30/0.15 until a fitted file loads. |
| Head | `head.py` | Standardised multinomial logistic regression (numpy + scipy L-BFGS) on the 2048-d embedding; trained on windows, split by artist; mean-log-prob aggregation per track; late fusion with the rule scores; JSON save/load with a class-order manifest and hash; path from `config["genre_head"]` or `DJAI_GENRE_HEAD`. |

The embedding is the per-window Cnn14 fc1 vector that `genre.tag_windows` already returns from the same forward pass as the tag scores
(Build M, `tagger.Cnn14Inference.embed`): no second pass. This package does not import `tagger`.

Families with no open labels (arabic, amapiano, reggaeton, afrobeats) are rejected as head classes, keep their rule score, and
are capped at "Probably" by `calibrate.word_for`.

## Wiring in `genre.py` (N2)

Everything is off unless configured, and then `genre.classify` is the rule layer exactly as before (one deliberate change: the cap below).

| Setting | Effect |
|---|---|
| `DJAI_GENRE_HEAD=<path>` | Loads the head JSON (label-order and hash checked; a wrong path or a head with classes the rule table lacks raises). `classify(..., embeddings=)` then fuses head and rules; `head_used` is True and the method says so. `detect_track` passes the window embeddings from the single tagger pass. |
| `DJAI_GENRE_THRESHOLDS=<path>` | Fitted "Fairly sure"/"Probably" margins. Ignored (default 0.30/0.15) if unfitted, made for another class list, or fitted for the other kind of score (`score_source` "rules" vs "fused"). |
| `DJAI_GENRE_TAG_WEIGHT=<0..0.10>` | Weight of the file's genre tag as a prior; `detect_track` reads the tag (ffprobe) only when this is above 0. Above 0.10 raises. |

The cap is always on: arabic, amapiano, reggaeton and afrobeats get at most "Probably" (`calibrate.word_for`), because no open labelled data
exists to measure a stronger word for them. The genre record block (`analysis/genre_record.py`) still calls `classify` without embeddings or a
tag, so it shows the rule layer only; adding `tag_hint` to the record needs a schema decision from the owner.

## How a later run would train it (on the owner's PC or the session workspace, DJAI-099)

1. **Check licences first (below), record each in `docs/analysis/LABELS.md`.** Write the label map `genre_map_<dataset>.json`
   (dataset tag to our family; unmapped tags skipped, never forced). Print its hash in every report.
2. **Windows.** Use the same window sampler for training and serving (6 windows of 10 s across 10-90 % of the song, as `genre.tag_scores`).
   Decode each track once. Keep the per-window embeddings in a scratch directory, not in Git.
3. **Split by artist.** `measure.group_split(rows, seed=...)` then `assert_artist_disjoint`. If a dataset ships artist-disjoint splits, use them
   and assert the property anyway.
4. **Fit.** `head.select_C` on train vs validation (log-loss), then `head.fit_head` on train. Open-label families only.
5. **Fuse.** Score validation tracks with the rule layer, `head.fit_fusion` for weight and temperature, store the result in `head.fusion`.
6. **Calibrate.** Margin of the fused score vs correctness on validation: `calibrate.fit_thresholds`; then `calibrate.gate` on the **test** split.
   If the gate fails, the hand-set 0.30/0.15 stay.
7. **Measure.** Score test tracks, write the CSV/JSON, run `python -m djai.lean.genre_fit.measure in.csv out.json`. Report n, intervals and the
   cost block. Rhythm-only and synthetic results stay labelled "weak test".
8. **Store.** `save_head` writes JSON to the **private draft release** and `docs/SETUP.md` records its address; the thresholds JSON is small and may
   be committed after the owner agrees. Heads are weights: never in Git.
9. Report "implemented", "measured on these sets" and "listening accepted" separately.

## Dataset licences to check before any download (not verified in this session)

All of this is from general knowledge and must be checked on each dataset's own page. Do not train on a dataset until its row is filled in.

| Dataset | What to check |
|---|---|
| **MTG-Jamendo** | Reported to be **non-commercial**: annotations and audio carry non-commercial terms (CC BY-NC-SA style) and each track has its own Creative Commons licence. Sonobolt is a paid service, so a head trained on it may be a commercial use of the data or of derived weights. Get a decision from the owner/counsel before use; until then, evaluation-only at most, and say so in the report. |
| **FMA** (small/medium/large) | Verify. Metadata is reported as CC BY 4.0 but **each track has its own licence**, and some are NC or ND. Check which licences allow training a model used commercially; filter tracks by licence field; confirm the published splits are artist-disjoint (re-check with `assert_artist_disjoint`). |
| Groove MIDI | CC BY 4.0 as recalled; drums only, rhythm tests only. |
| GTZAN | Unclear redistribution, known repeats and mislabels. Smoke test only, never a gate. |
| Owner's private songs | The only source for arabic, amapiano, reggaeton, afrobeats. Labels are the owner's ID3 tags: weak. Report agreement with a Wilson interval, never "accuracy". Not used to train the head (those families stay rule-based). |

## Limits

* Every number the synthetic tests produce says only that the code does what it is written to do.
* The fused score is a ranking number, not a probability; margins are score gaps. Calibration makes a word's measured accuracy known on one
  validation set; it does not make the margin a probability.
* The tag prior's usefulness is unmeasured; it ships at weight 0.
* All 15 ID3v1 numbers in `tag_prior.ID3V1` were checked on 3 Dec 2026 against the genre table shipped in the `mutagen` package
  (3 Dance, 7 Hip-Hop, 9 Metal, 13 Pop, 14 R&B, 15 Rap, 17 Rock, 18 Techno, 25 Euro-Techno, 31 Trance, 35 House, 59 Gangsta Rap,
  79 Hard Rock, 86 Latin, 127 Drum & Bass). That is one library's copy of the table, not the Winamp page itself.
