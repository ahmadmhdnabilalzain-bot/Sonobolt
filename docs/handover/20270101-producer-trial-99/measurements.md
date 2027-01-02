# Trial: the club style on a real song, by hand (store 99, 1 January 2027)

No model was asked and nothing was paid for. The score was written by hand under the club rules (`[rules]` in `club.toml`,
`producer/style_rules.py`), rendered by `producer.render` and measured by `producer.checks`. **Measured, not heard**: neither
the owner nor a listening model has judged it. Audio stays outside Git.

- `make_score.py` writes the score from the song folder: `PYTHONPATH=src python make_score.py SONG_FOLDER out.json`.
- `score.json` is that score with the bass notes left out (the repository holds no notes of a song's lines); `checks.json`
  is the check lines of the render of the full one. Numbers and chord names only.

## The song and the form
Store 99 (`booth.deck.make(..., mend=False)`): 124 BPM, 155 bars, D minor, +4 cents. Remix: 126 BPM (+1.6 %), 124 bars, 3:56.
The singer in the song's order, in four long passes: 91 % of the 22 distinct lines by words (52 % of the distinct sung bars
by sound: the song repeats itself).

| Remix bars | What | Voice (song bars) | Under it / leading | LUFS |
| --- | --- | --- | --- | --- |
| 1-9 | intro: beat, the song's recorded hook | none | recording (melody, song bars 77-81) | -8.2 |
| 9-25 | verse, no kick and no bass | 12.25-28.4 | the song's melody part, 9 dB under | -11.8 |
| 25-43 | the beat back, with the song's own bass line | 38.5-54.5 | the same | -8.5 |
| 43-47 | the one build: the chorus line, then cut to 2, 1 and 0.5 beats, one silent beat | from 46.625 | | -9.2 |
| 47-63 | drop 1 | none | the recorded hook, its bass line, stabs on the read chords | -7.9 |
| 63-78 | sung break, no kick | 62.16-76.5 | the song's melody part | -10.3 |
| 78-101 | the beat back | 90-111.5 | the same, with the bass line | -8.2 |
| 101-117 | drop 2: the singer's loop three times over the recording | the loop | the recorded hook | -8.0 |
| 117-125 | outro: beat, no bass | none | | -7.9 |

## The final render
0 rule faults. 40 check lines ok, 2 unsure, 2 not measured, 0 faults. Render about 70 s cold, checks about 70 s (2 threads).

- Loudness -8.7 LUFS of -8.5 asked; true peak -1.1 dBTP; the verse 3.9 dB under drop 1 with its own peaks (crest 14 dB).
- Unsure: **contrast** 3.7 LU against the original's 4.9 (every human remix measured was wider than its original);
  **voice time**: the build's loop starts off the bar line on purpose (the voice is within 4 ms of its place).
- Not measured: the drum-trace way is blind on this song; "tune" (no new instrument plays a tune, see below).
- No old drums heard in the voice takes; lead and chords stand over the voice in 0 of 77 sung bars.

## What is not right yet
- **No real instrument lies under the recorded hook.** The one instrumental figure the reader found ("riff", which is the
  "hook" too) was read on the **bass** part, F1 to A2, while the recording of the hook is on the melody part at the same bars.
  No tune of that melody is read, and notes of it may not be written into the repository. A real instrument playing it needs
  the material reader to read the figure on the melody part.
- The master's limiter works at its 8 dB ceiling in nearly every loud passage; it says attacks are not clean past 3 dB. More
  bus clipping and quieter claps did not cure it.
- The sung choruses measure within 0.6 dB of the drops: the master takes back level moves of 2 dB.
- Song bars 54.5-62 and 111.5-155 are left out, among them two lines.
- The chorus loop takes end inside words, as a cut build does; `voice.take` says so for each.

## The trial before this one
The first trial of the day (the same song, 125 BPM, 128 bars, 36 ok, 0 faults) had a new two-bar tune on a saw lead in the
first drop and new pads under the singer. Both break the owner's rules of later that day (DJAI-701, 702), so this one
replaces it; it is in this branch's history.
