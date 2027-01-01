# Producer part "material": what he knows about the song (1 January 2027)

Files: `src/djai/lean/producer/material.py`, `tunes.py` (the singer's tunes), `anchors.py` (what a remix keeps), `reading.py`
(beat line, bass line, peak, dips, choices, the one command), and `tests/test_lean_producer_{material,tunes,anchors,reading}.py`.
Implemented and measured; **nothing has been heard**.

## From a bare recording
`python -m djai.lean.producer.reading RECORDING OUT NO [--stems DIR] [--no-sections]` splits with our own splitter when no parts are
given, makes the booth's song folder, reads everything and writes `OUT/NO/material.txt`. The splitter path is only tested with a
stand-in: its weights were not on this machine. With `--stems` it is the booth's own `deck.make`, run here on six songs.

## Getting a song to read
`python tools/ops/final_run.py` has `Store().fetch`; `tools/ops/gate.inputs(work, number)` gives the recording and its parts. Then
`python -m djai.lean.booth.deck RECORDING STEMS_DIR OUT NUMBER` (8 to 15 minutes; `--no-sections` skips the words). The speech model
is fetched by `tools/ops/setup_env.sh` (it needs `HF_HUB_DISABLE_XET=1`). Store numbers 3, 7, 14, 19 and 27 are not in the releases.

## What the others can rely on
- `material.load(booth song folder) -> Material`: `rate`, `bpm`, `bars`, `parts`, `tunes`, `chords`, `key`, `cents`, `sections`, `words`,
  `take`, `facts()`, `text()`; also `song` (the booth's `DeckSong`), `folder`, `phrases`, `mode`, `maqam`.
- Bars of `chords`, `sections`, `words`, `phrases` and `Tune.where` are **song** bars from 1; `to` is not included.
- `tunes`: `hook`, `verse`, `riff` (only those found), each also as `<name>_raw`, so a score's `"tune"` may name either. A `Tune` is a dict that
  also takes attributes (`bars`, `notes`, `from`/`from_`, `where`, `sure`, `basis`, `part`). Steps and lengths may be fractions.
  **`riff` is the instrument's figure. When it is sure it is the `hook` too, and the sung hook is then `sung`.**
- `figure` (state, part, bars, `where`, notes, `rhythm`, `range`, `take` = the bars to lift from the recording), `loops`, `lyrics`, and
  `kept([(from, to), ...]) -> {"by", "lines", "bars", "lost"}`: the share of distinct lyric lines and of distinct sung bars a plan keeps.
- Without words the sections are eight-bar blocks named by their levels, all "unsure".
- `tunes["sung"]` is the singer's hook on every song that has one.
- `beat_line` (`slips`, `swing` per sixteenth between beats, `offsets`), `bass` (`steps` 16 or 12; per bar `cells` of note name, "-" held,
  "." rest, "?" no pitch; `sure`), `peak`, `dips`, `choice` (first and second thing to build on, with why), `best_loop`. `facts()` carries
  `peak` and `dips`. Each loop has `off_ms`, `nudge_ms` (what to add to place it on the grid) and `beat` (why not, when unsure).
- **Tune pitches are written against the song's own tuning** (`Material.cents`): the renderer adds the score's `cents` to them like to any
  new note, and no other offset.
- `take` calls `voice.take(song, part, a, b, bpm, stretch=, pitch=)` when `voice.py` is there (tried once against the voice branch at
  `362a037b`: lengths exact). Without it a stand-in resamples, which is good for timing only.
- `key` of a song in a maqam with half-way notes is its tonic, minor when a note stands a minor third over it.
- The heavy readings are kept in the folder's `producer.json` (no words in it).

## Decisions taken
- Voice pitch: pYIN at 20-cent states (its default 10 cents needs about 28 s a minute of audio), then each frame refined on the YIN difference function.
- Quantising is half-way to the sixteenth or triplet place ("lightly"). Ornaments under 90 ms go into the note beside them.
- Tuning is read on the instruments (`librosa.estimate_tuning` on a quarter-tone circle); the voice only where there are none. On two songs the
  voice alone gave -24 and +18 cents while the instruments stood near 0.
- A sung passage counts a return by how alike it is.
- The instrument figure is found by which pitches start in which sixteenth (what starts on every pitch at once is taken off: drum leftovers),
  its pitches read on the held sound, not the attack, and agreed over its passes; notes more than a fifth from the middle are brought back an octave.
  A bass figure is never "sure" and wins only where the melody has next to nothing.
- Loops and the lyric map tell lines apart by the voice's spectrum step by step (0.65; on song 99, 99 of 100 unrelated bar pairs lie under 0.6).
- The hook's note starts are the strokes (steep rises, 200 to 6000 Hz) its passes agree on, so the swing stays; pitches by the passes' majority
  after each stroke; a stroke under 0.3 of the strongest on the same pitch is a held note.
- A slip is called from the beat strokes of windows whose strokes agree (middle half within 12 ms). A take is moved only where two parts
  slip the same way: one part alone can be another instrument taking over.
- No new dependency.

## How it was measured
Five real songs from the store, by number, their folders made with `booth.deck.make(..., mend=False)` (the bar repair was skipped to save an hour).
The notes read from the separated voice were played as a plain sine and its pitch curve held against the singer's curve. Shares are of sung time
(frames where the tracker reads a pitch); silence of the notes counts as a miss.

**The reference is our own reading of the separated voice.** A tracker error or a leftover in the voice part is not counted. A second reader, plain
YIN on the same audio, agrees with pYIN on 93 to 98 % of those frames within 50 cents; against it the shares are 1 to 7 points lower.

Share of sung time within 50 / 25 cents:

| song | BPM | notes as cut | on the grid, as sung | on the grid, to the song's scale (given) | to semitones (not used) |
|---|---|---|---|---|---|
| 41 | 130 | 93 / 85 | 92 / 84 | 91 / 83 | 91 / 82 |
| 69 | 93 | 92 / 76 | 88 / 73 | 85 / 62 | 83 / 58 |
| 88 | 94 | 87 / 66 | 83 / 62 | 80 / 55 | 74 / 40 |
| 95 (quarter-tone mode) | 180 | 84 / 66 | 82 / 65 | 80 / 61 | 74 / 48 |
| 123 | 83 | 88 / 72 | 83 / 68 | 80 / 58 | 76 / 50 |

- **Notes found:** of the stretches of 150 ms and more where the singer holds one pitch (142 to 349 a song), 96 to 99 % have a note of the tune within
  50 cents for half their length or more (on the grid, to the scale). This is an easier test than the shares above: it leaves the slides out.
- **Timing:** half-quantising moves a note's start by 7 to 15 ms (median) and by 17 to 36 ms at the ninth tenth. Against the energy onsets of librosa the
  note starts are 40 to 88 ms away (median); on legato singing that detector is itself loose, so this cannot tell who is late.
- **The sung tunes as the producer gets them** (one clip, laid where the passage comes), within 50 cents of what is sung there (read before the
  tuning moved to the instruments; the riff column is gone with the old reader):

| song | hook at its own place / at its other returns | verse |
|---|---|---|
| 41 | 91 / 72 | 93 / 82 |
| 69 | 90 / 50 (2 bars only) | 89 / sung once |
| 88 | 76 / 55 | 84 / 49 |
| 95 | 82 / 63 | 75 / 47 |
| 123 | 76 / 52 | 80 / 53 |

## The instrument figure, loops and lyric map on real songs
Songs 66, 99 and 100 are originals of which the owner sent human remixes; the lead read what those remixers kept.

| song | figure | against what the lead read |
|---|---|---|
| 66 | sure, melody, 2 bars at 42, 44, 46, 48 | the same bars; G, B-flat, C, D as the remix plays, E-flat missed, places in sixteenths differ. Its returns under the last choruses are not matched |
| 99 | unsure (4 bars, 3 returns) | the line the lead named (bars 3 to 11) is sung: its 4-bar phrase at bar 3 is found again at bar 7 |
| 100 | unsure (every pass lies under singing) | not read by the lead |
| 123 | sure, melody, 4 bars at 31, 35, 63, 67, no voice over any | no human remix |
| 41 | sure, melody, 2 bars, 34 passes (31 under singing) | no human remix |

- Song 66: 96 sung bars, 89 told apart by sound (the lead counted 82 distinct). The remixer's sung picks (bars 27 to 29 and 75 to 78) are each sung
  once: ranking by returns cannot choose them. Whole phrases sung once are listed beside the ranked loops; which of them is worth taking is the
  planner's judgement, from the words.
- The limits "sure" rests on (4 passes, 60 % alike, 70 % agreement, 3 different notes, 2 passes without the singer) were set on one song with a
  known answer. Treat them as a first guess.

- **Time:** 26 to 54 s to read a song the first time (two at once, 2 threads each); after that it is read from `producer.json`.
- Not measured: whether the passage called the hook is the one a listener would hum; chords, sections, words and maqam name against a truth.

## The song read from zero (row 11) and the lead's lessons from song 66

| song | beat line | swing e / and / a (ms) | bass (steps, sure bars) | first / second to build on | best singer loop (bars) |
|---|---|---|---|---|---|
| 66 | kick slips at 79-85 and 113-127, melody at 71-75, 89-97, 103-107; no two agree | -2 / -28 / -9 | 12, 116 of 129 | riff / sung | 95 and 111, sure |
| 99 | no slip | +4 / 0 / +4 | 16, 146 of 155 | sung / riff (figure: 3 returns, under singing) | 6 and 10, sure |
| 100 | hats early 17 ms at 107-111 | +4 / -2 / +6 | 16, 131 of 133 | sung / riff (every pass under singing) | 46, 62, 118, unsure (no clean edges) |
| 41 | no slip | +18 / +11 / +17 | 16, 108 of 113 | riff / sung | 13 and 61, sure |
| 95 | no slip | -3 / -1 / +5 | 16, 92 of 241 | sung / riff (figure under singing) | 34, 52, 100, 184, unsure |
| 123 | no slip | -20 / -54 / -16 | 12, 99 of 101 | riff / sung | 71 and 74, unsure |

Songs 66 and 123 count in threes (bass at 12 steps): their off-beat numbers may be a triplet feel, not swung sixteenths. The text says so.

Held against what the lead measured by hand on song 66, without tuning to it:
- **Agrees:** 12 steps a bar for the bass, and the rest in the second half of bar 45 stays a rest; the figure at 41-56.
- **Differs:** the lead found hats and melody 19 ms early from about bar 74 with a steady kick. Here only the melody reads early (11 ms,
  bars 71-75), the hats do not, and the kick reads late in two places. No start is moved on this evidence.
- **Differs:** the lead found in-between strokes 11 to 20 ms late. Here the "and" comes 28 ms early and the "a" 9 ms early against the beat
  strokes, the same in verse, hook and last chorus: these strokes do not lie evenly. Which reading the new beat should follow is for ears.
- **Differs:** the lead's best singer loop is bars 112-113; this ranking takes bar 95 (sung again at 111).

All six have something to build on. 99, 100 and 95 have **no sure instrument figure**: they get the sung hook first and say why.

## What goes wrong
- The singer does not repeat himself exactly: at the other returns a clip fits much less well than at its own place.
- The figure is one line read out of several instruments: a chord stab gives its strongest pitch, and notes can be wrong even when the passage is right.
- A figure that changes its layers (under the last choruses of song 66) is not recognised as the same one.
- A shouted or spoken chorus has no pitch: `text()` marks such phrases, and no tune is read from them.
- A song with no clear sung return gets a weak sung hook of two bars (69): `sure` says so.
- The section names come from the booth and are often "unsure" or wrong (song 66 calls instrument bars "verse" and the reverse).
- Faint sound in the voice part may be another part's leftover: such loops are marked and ranked last.
- Rap on one note reads as a long held note.

## Missing
- Nobody has heard a read tune, figure or loop.
- The bass line, peak, dips, slips and swing are measured against no truth but the lead's few readings on song 66.
- Whether words "make sense alone" is not judged; loops say where they start and end at a breath and carry their words.
- No split of the voice into lead and backing (parts `lead`, `backing` appear only if a folder holds `lead.npy` / `backing.npy`).
- Doubled or answering voices are read as one line.
