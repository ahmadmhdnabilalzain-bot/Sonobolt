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

**What was not read.** `material.not_read` is `{"words": why, "sung": why}` for what is unknown; `material.words_between(a, b)` answers a
question about the words and never with an empty list. `material.words` itself stays a list: whoever reads it (the agent's `words` tool, anything
that keeps a part to the holes in the singing) must look at `not_read` first, or an unread song looks like one where nobody sings.

## Old drums in a take

The separator leaves some of the song's drums in the parts, mostly in the instrument parts. `take_clean.judge(material, part, start, end,
filters, played, bpm)` is the one verdict: the take at the song's own tempo, through its track's `eq`/`tilt`, refused by what can be heard
(`checks.old_heard`), with flams counted against the new hits named in `played`. A take with under 8 drum hits is judged by its share
instead: under 7 hits the reading's phase test cannot be passed, and laying copies of a take end to end to get there faked significance.
`take_drums` is `judge` with only a high-pass. `clean_take` names a clean place whole bars away with the same notes (chroma 0.7), or None.
`voice_take` is the singer's order: as recorded, else high-passed (120/180 Hz), else another return, else left out. Readings are kept in the
song folder (`takes.json`), keyed by the part files, grid, tempo and the reader's source.

- **Stricter than a remix.** A take is read alone: nothing else hides anything. It can refuse a plain vocal take that in a remix only draws a remark.
- A stretched take reads clean by the waveform method with the drums still in it (17.6 % at 124 BPM, 0.0 % at 128): read at the song's tempo.
- A drum hit the separator took wholly out of the drum part cannot be found. On song 99 bar 20 a "55 %" of the old share reading was an artefact
  of a near-silent drum stem: the stems showed sung syllables only.

## The sung line an instrument may play

`material.tunes["sung"].sure` scores WHICH passage is the hook, not its notes. `tunes.sure_line(tune)` gives the line that may be played, or None
(then loop the singer). It holds only where 90 % of its notes come back (50 cents, within an eighth) in returns it was not made from, and it has
its beginning, highest note and end: first one telling's surely read notes (`whole`), else the pitch most returns sing at each place
(`majority`), else the notes every return keeps, held to the next (`skeleton`, 6+ notes).

- A note is surely read where a second, harmonic-sum reading hears the same pitch in 80 % of its frames, it lasts 0.12 s and is not over 6 dB
  under the loud notes. On made singing with known notes: about 80 % of notes kept, 97 % of them right. Made singing is not a singer.
- **Measured on the six songs:** open only on 41 (majority, 16 notes, 93 %). 95, 99, 100, 123 reach 82 to 90 %, 66 is sung once.
- No instrument of any of these recordings doubles the singer (best match about what shuffled lines reach), so that test says nothing.

## What "the hook" means

`material.hooks` shows both: by the words (the line sung most) and by the melody (the passage the tune reading picks). They differ on songs 41,
99 and 100, agree on 123 and 66; on 95 no line repeats. `material.hook_places("chop" | "instrument")` is the one list everything reads: what is
chopped or looped comes from the most sung line (the melody where none repeats), what an instrument plays from the melody (the lead's rule).

One case goes another way (`hooks["sound"]`): where a most sung line was read, a two-bar passage sung at least four times, and more often than
that line, whose own words were mostly not read, or which comes at least three times as often as the line. At least four of its returns must also be witnessed as sung (the lead's rule, against a leak
of another instrument into the voice stem): 60 % of the passage voiced, its level within 12 dB of the song's middle sung level. That is then what is chopped, and what an instrument plays where the melody is sung only once. Passages are compared by their
pitches a sixteenth, half of the sung sixteenths alike. Measured: 66 gives bars 83, 91, 99, 106, 113, 115, 117, 119 (the lead's ears named 83, 91
and 99). The count is loose (without words, 41, 95, 99, 100 and 123 each show a passage returning 10 to 14 times), which is why it needs a
read line to beat. With words: 100 passes (14 returns against 2, all 14 witnessed, words read in 13), 99 stays on its line (10 against 8).
A leak as loud as the singing and as clearly pitched would still pass.

## Where a recording can lead

`material.hook_places("record")` gives `(from, to, part)`: the places of the instruments' own figure, and every stretch of four bars or more
with no singing (no phrase, the voice stem 30 dB or more under the middle sung level) where the melody or music part is within 4 dB of its
own loudest four bars. The first and last four bars count only when nothing else is there. The style rules, the delivery and the checks
count a lead take from these places as the recorded hook; `material.text()` names them. It is a level reading: it cannot tell whether the
passage is catchy.

## Old hits taken out of a take (`hits_out`)

`hits_out.cures(score, material, lines)` gives `[{"what", "score"}]` for an `old_drums` line that is not ok: it renders, reads every take
with `checks.old_heard` against the finished mix (the check's own `"hits"`), and writes in each take the places to cut:
`"hits_out": [{"bar", "db", "hz"}]`. The renderer turns those third octaves down from 10 ms before a hit to 40 ms after, with soft edges,
as deep as brings the hit 9 dB under everything else and never more than 9 dB; a hit that stands over the rest (needs more than 9) is left.
`"hits_out": true` cuts the hits the take is named at when read alone. A cut lowers the old hit and the take's own sound of that moment
and band alike: it helps only where something else in the mix covers the hit. The depth is read without the effect of the buses.

## Decisions taken
- Voice pitch: pYIN at 20-cent states (its default 10 cents needs about 28 s a minute of audio), then each frame refined on the YIN difference function.
- Quantising is half-way to the sixteenth or triplet place ("lightly"). Ornaments under 90 ms go into the note beside them.
- Tuning is read on the instruments (`librosa.estimate_tuning` on a quarter-tone circle); the voice only where there are none. On two songs the
  voice alone gave -24 and +18 cents while the instruments stood near 0.
- A sung passage counts a return by how alike it is.
- The instrument figure is found by which pitches start in which sixteenth (what starts on every pitch at once is taken off: drum leftovers),
  its pitches read on the held sound, not the attack, and agreed over its passes; notes more than a fifth from the middle are brought back an octave.
  A bass figure is read only where the melody gives none, and is never "sure".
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

## The grid
`material.song_of(folder)` (and `Material.song`) give the booth's song with `beat0` moved onto the record's own kicks, read by
`booth.kicks.times`, the rule that reads a rendered kick too. Moved only with 16 hits or more, half of them within 12 ms, drift under 10 ms,
and a move of 1 to 40 ms; else it stays and `grid` says why. **Everything that counts bars must use it**, never `deck_song.load` or the
folder's `beat0`.

| song | kicks (or drum hits) | off by | spread / drift (ms) | moved |
|---|---|---|---|---|
| 44 | 88 | -1.7 | 0.4 / 0.6 | yes |
| 66 | 175 | +8.1 | 7.6 / 5.2 | yes (reads 0.0 after) |
| 99 | 236 | +2.1 | 10.3 / 2.5 | yes |
| 95 | 508 | -10.3 | 15.1 / -4.3 | no: spread |
| 100 | 183 drum hits | -22.7 | 30.0 / -12.3 | no: drift |
| 41 | 283 | +13.3 | 29.3 / +30.5 | no: drift (folder made with `mend=False`) |
| 123 | 54 | +10.6 | 46.5 / -3.1 | no: spread |

Over the seven songs held: 3 moved (the largest by 8.1 ms), 4 left alone (2 for spread, 2 for drift), no correction over 15 ms made. Song 100's
-22.7 ms was not made and is the one to look at by hand. `text()` says "grid not corrected" with the reason, and asks for a look over 15 ms.

The 66 timing riddle: the reading rule is not it (the ears builder's rendered kick reads -1.0 ms by it) and our kick is not it: the booth's
grid was 8 ms early. The singer on the corrected grid reads +6 ms median on the beats with half between -14 and +22 ms: phrasing, not an
offset to remove.

## Seven songs: what to build on

| song | instrument figure | first, second | why not sure |
|---|---|---|---|
| 41 | sure, melody, 34 passes | riff, sung | |
| 95 | sure, melody, bars without the singer | riff, sung | |
| 123 | sure, melody, 4 passes, no voice over any | riff, sung | |
| 44 | unsure, bass | recording (bars 61-65), sung | only the bass repeats one |
| 66 | unsure, melody, 3 passes (bars 1, 3, 49) | recording (bars 3-5), sung | comes back only 3 times |
| 99 | unsure, melody, 3 passes | sung, best loop | 3 returns, under singing |
| 100 | unsure, melody, every pass under singing | sung, best loop | under singing |

The order is fixed: sure figure; the record's own bars as audio with no notes read; the singer's line; a bar of the figure that is sure; the
best loop; the peak. Nothing is ever made up.

**Song 66 is not robust.** Its passes are 0.55 to 0.65 alike, at the 0.55 cut. On the uncorrected grid of one folder (the lead's beat line)
the figure was sure at bars 42 to 48; a shift of 8 ms changes which passes match (bars 1-3 and 49, or 42-48, or 43-47). The notes are the
same figure each time (G, B-flat, C, D). It is therefore reported unsure; the fallback takes the record's own bars.

## The song read from zero (row 11) and the lead's lessons from song 66
Readings besides the above (beat line and swing per sixteenth, bass line, peak, dips, best loop) on 66: 12 steps a bar for the bass and the
rest in the second half of bar 45 stays a rest, as the lead read; the "and" comes about 28 ms early against the beats, where the lead read
in-between strokes late; only the melody reads early at bars 71-75, not the hats; the best loop is bars 95 and 111, not 112-113. None of
this was tuned to the lead's readings. Songs 66, 123 and 44 count in threes (bass at 12 steps): their off-beat figures may be a triplet feel.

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
