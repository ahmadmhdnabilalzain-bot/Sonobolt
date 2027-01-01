# Producer part "material": what he knows about the song (1 January 2027)

Files: `src/djai/lean/producer/material.py`, `src/djai/lean/producer/tunes.py`, `tests/test_lean_producer_material.py`,
`tests/test_lean_producer_tunes.py`. Implemented and measured; **nothing has been heard**.

## What the others can rely on
- `material.load(booth song folder) -> Material`: `rate`, `bpm`, `bars`, `parts`, `tunes`, `chords`, `key`, `cents`, `sections`, `words`,
  `take`, `facts()`, `text()`; also `song` (the booth's `DeckSong`), `folder`, `phrases`, `mode`, `maqam`.
- Bars of `chords`, `sections`, `words`, `phrases` and `Tune.where` are **song** bars from 1; `to` is not included.
- `tunes`: `hook`, `verse`, `riff` (only those found), each also as `<name>_raw`, so a score's `"tune"` may name either. A `Tune` is a dict that
  also takes attributes (`bars`, `notes`, `from`/`from_`, `where`, `sure`, `basis`, `part`). Steps and lengths may be fractions.
- **Tune pitches are written against the song's own tuning** (`Material.cents`): the renderer adds the score's `cents` to them like to any
  new note, and no other offset.
- `take` calls `voice.take(song, part, a, b, bpm, stretch=, pitch=)` when `voice.py` is there (tried once against the voice branch at
  `362a037b`: lengths exact). Without it a stand-in resamples, which is good for timing only.
- `key` of a song in a maqam with half-way notes is its tonic, minor when a note stands a minor third over it.
- The heavy readings are kept in the folder's `producer.json` (no words in it).

## Decisions taken
- Voice pitch: pYIN at 20-cent states (its default 10 cents needs about 28 s a minute of audio), then each frame refined on the YIN difference function.
- Instrument line: our own salience path at 33 cents with a parabola between; `music.melody.riff_steps` rounds to semitones, so it was not used.
- Quantising is half-way to the sixteenth or triplet place ("lightly"). Ornaments under 90 ms go into the note beside them.
- Tuning comes from voice and instruments together: on two songs the voice alone gave -24 and +18 cents while the instruments stood near 0, and the
  voice's notes hardly agreed with each other.
- A sung passage counts a return by how alike it is; an instrument line needs three returns.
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
- **The tunes as the producer gets them** (one clip, laid where the passage comes), within 50 cents of what is sung or played there:

| song | hook at its own place / at its other returns | verse | riff |
|---|---|---|---|
| 41 | 91 / 72 | 93 / 82 | 91 / 79 |
| 69 | 90 / 50 (2 bars only) | 89 / sung once | none given |
| 88 | 76 / 55 | 84 / 49 | 61 / 28 |
| 95 | 82 / 63 | 75 / 47 | 75 / 29 |
| 123 | 76 / 52 | 80 / 53 | 58 / 39 |

- **Time:** 26 to 54 s to read a song the first time (two at once, 2 threads each); after that it is read from `producer.json`.
- Not measured: whether the passage called the hook is the one a listener would hum; chords, sections, words and maqam name against a truth.

## What goes wrong
- The singer does not repeat himself exactly: at the other returns a clip fits much less well than at its own place.
- The instrument line under chords is the weakest reading: on 88, 95 and 123 the other returns hold the clip's pitch only 29 to 39 % of the time, and
  its notes show octave jumps. It seems to hop between instruments. Treat such a riff as a hint, whatever its `sure` says.
- A shouted or spoken chorus has no pitch (one song here): `text()` marks such phrases, and no tune is read from them.
- A song with no clear return gets a weak hook of two bars (69): `sure` says so.
- The section names come from the booth and are often "unsure"; the hook's chorus evidence is only as good as they are.
- Rap on one note reads as a long held note.

## Missing
- Nobody has heard a read tune. A by-ear check of hook choice on a handful of songs is the next thing this part needs.
- No split of the voice into lead and backing (parts `lead`, `backing` appear only if a folder holds `lead.npy` / `backing.npy`).
- Doubled or answering voices are read as one line.
- A consensus tune over all returns (instead of the most typical one) might fit the returns better; not tried.
