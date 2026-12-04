# Analysis labels and evaluation harness (PR-11)

Part of `docs/analysis/ANALYSIS-SPEC.md`. **Implemented** (code and unit tests on toy cases); **not measured** on any real
song yet; nothing here is **listened**. The harness scores the `analysis_record/1` files against labels you fill in by hand.
It runs on CPU in seconds, costs nothing, opens no audio and writes one measurement note.

## Where ground truth comes from

The owner will not hand-label songs. Ground truth therefore comes from **public annotated datasets** (chosen and licence-checked
by a separate research step) plus **label-free consistency checks**. The owner CSV format below stays as a generic format for
anyone who does label a few songs; every part of it is optional.

## Public dataset annotations (`tools/analysis/datasets.py`)

`--dataset-labels DIR` scans a folder recursively and reads, by file name (`<id>` = the song's id, i.e. the start of its audio file name):

| File | Format | Gives |
|---|---|---|
| `<id>.jams` | JAMS: `tempo`, `key_mode`, `beat`, `segment_*` namespaces (sparse or dense data) | BPM, key (major/minor only; modes such as dorian are skipped, not guessed), beats and downbeats (beat position 1), sections |
| `<id>.bpm`, `<id>.key` | GiantSteps: a number; `F# minor` | BPM, key |
| `<id>.beats` | Ballroom / Harmonix: `time [beat_in_bar [bar]]`, position 1 = downbeat | beats, downbeats |
| `<id>.segments` or SALAMI `<id>/textfile1_uppercase.txt` | `time<TAB>label`, last line `End` (SALAMI, Harmonix) | sections |

Other layouts: copy or symlink to these names. Dataset labels are merged with the owner CSVs if both are given. Dataset section
labels are the dataset's own vocabulary (SALAMI `A`, `B`; Harmonix `verse`), so only the boundary metrics are comparable with our
labels; label agreement and per-label recall are meaningful only for matching vocabularies. No dataset gives genre or bar 1 here.
**Loading a file says nothing about its licence**: put each dataset's name, source, licence and date in the measurement note
before scoring on it, keep audio out of Git, and report public-set and own-song results separately.

## Label-free consistency checks (`tools/analysis/consistency.py`)

Run on every record; none needs a human label, and a pass means *self-consistent*, never *right*.

| Check | Input | Output | Limits |
|---|---|---|---|
| Grid vs drum onsets | `--onsets DIR`: `<id>.wav` (16-bit drum stem) or `<id>.txt`/`.json` onset times | share of beats within 50 ms of an onset, the same for a grid shifted half a beat (control), median offset, IQR | The onsets come from a simple detector, so a bad detector and a bad grid can agree; read the gap to the control. |
| Key stable across sections | `key.section_keys` (`start_s, end_s, camelot`) or `key.changes` in the record | time share equal to the track key, mean MIREX score against it, number of distinct keys | The key stage must write per-section keys; a stable key can be wrong, and a real modulation looks unstable. |
| Tempo of the two halves | the record's static `beats` | BPM of each half, % difference, octave relation at 1 % | Dynamic grids are skipped; agreement does not say the BPM is the one a DJ expects. |
| Re-encoded copy | `--records-reencoded DIR`: records of the same songs analysed after re-encoding (e.g. `ffmpeg -i in.wav -c:a libmp3lame -b:a 128k copy.mp3`, made and analysed outside the harness with the same settings) | BPM equal within 1 %, beat and downbeat F, same key, same top genre, section boundary F, explicit spans matched | Shows robustness to the codec, not correctness. |

## What you label (optional)

Copy the four blank files from `tools/analysis/templates/` into a private folder and fill in what you can. An empty cell
means "not labelled": that song is simply left out of that metric. **Labels, recordings and records stay in the private
draft release; never commit them** (AGENTS.md, DJAI-037). Record where they live in `docs/SETUP.md`.

| File | One row per | Columns | What it feeds |
|---|---|---|---|
| `tracks.csv` | song | `track_id, bpm, bar1_s, key, genre, notes` | BPM accuracy and half/double errors; bar 1; key; genre |
| `sections.csv` | section start | `track_id, start_s, label` | section boundaries, label agreement, drop/chorus recall |
| `explicit.csv` | explicit word heard | `track_id, start_s, end_s, word` | explicit-word recall and precision |
| `beats.csv` (optional) | beat | `track_id, time_s, kind` | beat and downbeat F-measure |
| `lyrics/<track_id>.txt` (optional) | song | plain text | ASR word error rate |

Rules: UTF-8 CSV with a header row; lines starting with `#` are comments. Keep `track_id` as text (`01`, `02`): `01` and `1`
are treated as the same song, and the id is also the start of the audio file name (`01 - Name.mp3`, `01_name.wav`).
Times are seconds (`83.5`) or `m:ss` (`1:23.5`). `key` is `A minor`, `Am`, `F#m`, `Bb major` or a Camelot code (`8A`);
a bare note means major. `genre` is one family from `genre_rules.json` (house, techno, edm, hip_hop, trap, rnb, pop, rock,
metal, reggaeton, afrobeats, amapiano, arabic, latin, ballad). Section labels: intro, verse, pre_chorus, chorus,
post_chorus, bridge, build, drop, breakdown, instrumental, outro; the first row of a song is its first section, and each
section runs until the next row. Mistakes in a file stop the run with the file name and line number.

Marking every beat (`beats.csv`) is slow; do it for two or three songs only. Without it there is no beat F-measure, but
BPM, bar 1 and the grid checks below still run.

## Run it

```
python -m tools.analysis.run_eval --tracks <songs folder> --labels <labels folder> \
    --records <records folder> --out <note.md> [--json <results.json>] [--title "..."] [--date YYYY-MM-DD] \
    [--dataset-labels <annotations folder>] [--onsets <drum onsets folder>] [--records-reencoded <records folder>]
```

`--labels` and `--dataset-labels` are both optional: with neither, only the label-free checks and the static-grid stability run.

`--records` holds one `analysis_record/1` per song (`01.json` or `01/analysis_record.json`). A feature the record marks
`not_run` or `failed`, or a song with no record, is counted as *not available*, not as wrong. Run it from the repository root.

## Metrics, and what each one does not tell you

| Metric | Definition | Limits |
|---|---|---|
| BPM Acc1 / Acc2 | Acc1: estimate within 4 % of the owner's BPM (also reported at 1 %). Acc2: also accepts x2, /2, x3, /3. Octave relation per song: exact, double, half, triple, third, other. | 4 % is wide (about 5 BPM at 128). The reference is one number; a song with a tempo change has no single right answer. |
| Bar 1 | A predicted downbeat within ±70 ms of your bar 1. Reports `hit`, `beat_not_downbeat` (beat found, bar phase wrong) or `off`, and the signed error. | One point per song; says nothing about phase later in the track. |
| Beat / downbeat F-measure | mir_eval's definition: ±70 ms, one-to-one matching, beats before 5 s ignored. | Needs a fully marked song. A grid shifted by exactly one beat scores low only if the beats are sparser than the window. |
| Static-grid stability and drift | **No labels.** For records with `mode: static`: residual of a straight-line fit to the beats (rms, max), inter-beat-interval IQR, grid BPM against the reported BPM, and how far the last beat lands from a grid built from the reported BPM (cumulative drift). | Measures how regular the grid is, not whether it sits on the music. Dynamic grids are skipped. |
| Key | MIREX weighted score: exact 1.0, estimate a perfect fifth above 0.5, relative 0.3, parallel 0.2, else 0 (as mir_eval). Also exact Camelot match and the wheel relation (neighbour = ±1 number, a fifth either way; relative; diagonal). | Weights are a convention, not how a DJ hears a clash. A fifth *below* scores 0 under MIREX but shows as `neighbour` on the wheel. Labels can be wrong on ambiguous keys. |
| Sections | Boundary hit rate at ±0.5 s and ±3 s (mir_eval.segment.detection style, first boundary dropped, pooled over songs); time-weighted label agreement on a 0.1 s grid; start-time recall/precision per label (e.g. `drop`, `chorus`) at ±3 s. | Starts only. Listeners disagree by seconds. Predicted labels are **heuristics** (`label_source`, `score_kind: heuristic`); the score is a ranking, not a probability. |
| Genre | Top-1 and top-3 of the record's ranked families against your family; per-family counts; confusion table. | Predicted scores are hand-set weights, not probabilities. One label per song. Few songs per family make per-family numbers noisy. |
| Explicit words | Your spans against `lyrics.explicit_spans`, matched one-to-one on time overlap padded by 0.2 s; recall and precision pooled over songs. | Matches time, not spelling. Recall is capped by what the ASR wrote. Lists are not exhaustive; "clean" never means "guaranteed clean". |
| Word error rate | Levenshtein over tokens (lower-cased, punctuation and combining marks removed), pooled over songs, ASR words against your hand-corrected lyrics. | No dialect or spelling-variant normalisation: Arabic spelling differences count as errors. Hand-corrected lyrics are private. |

## The note

One markdown file: method, which songs, one section per metric with a per-song table and its limits, and a status table
with three separate rows: **Implemented**, **Measured** (on which songs, which metrics), **Listened** (always "no": a score is not
the owner's ear). With few songs one miss moves a percentage a lot, so read the counts.

## External label sets

Not used yet. Before any public set (tempo, key, beat, genre, lyrics) is scored, record in the measurement note its name,
source URL, licence text and date, and whether audio or labels may be stored or redistributed; no audio from it goes into
Git. If the licence is unclear, do not use it. Report results on our songs and on an external set separately.
